import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / 'docs' / 'templates' / 'apps-script'
SPEC = importlib.util.spec_from_file_location('apps_script_release', ROOT / 'scripts' / 'apps_script_release.py')
release = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(release)


class AppsScriptReleaseTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.targets_path = self.root / release.CONFIG
        self.targets = {
            'test': {'scriptId': 'test-script-id-123456789', 'spreadsheetId': 'test-sheet-id-123456789'},
            'production': {'scriptId': 'prod-script-id-123456789', 'spreadsheetId': 'prod-sheet-id-123456789'},
        }
        self.targets_path.write_text(json.dumps(self.targets), encoding='utf-8')
        for name, target in self.targets.items():
            (self.root / f'.clasp.{name}.local.json').write_text(
                json.dumps({'scriptId': target['scriptId']}), encoding='utf-8'
            )

    def git(self, *args):
        return subprocess.check_output(['git', *args], cwd=self.root, stderr=subprocess.PIPE)

    def test_targets_reject_missing_values_and_shared_ids(self):
        self.assertEqual(release.load_targets(self.targets_path), self.targets)
        for field in release.FIELDS:
            original = self.targets['test'][field]
            for invalid in ('', self.targets['production'][field]):
                with self.subTest(field=field, invalid=invalid):
                    self.targets['test'][field] = invalid
                    self.targets_path.write_text(json.dumps(self.targets), encoding='utf-8')
                    with self.assertRaises(ValueError):
                        release.load_targets(self.targets_path)
            self.targets['test'][field] = original

    def commit_apps_script(self, extra_files=None):
        """Initialize or update a disposable repo with committed Apps Script files."""
        if not (self.root / '.git').exists():
            self.git('init')
        source = self.root / 'apps-script'
        source.mkdir(exist_ok=True)
        shutil.copyfile(SAMPLES / 'appsscript.json', source / 'appsscript.json')
        shutil.copyfile(SAMPLES / 'SheetTarget.gs', source / 'SheetTarget.gs')
        for filename, content in (extra_files or {}).items():
            (source / filename).write_text(content, encoding='utf-8')
        self.git('add', 'apps-script')
        self.git('-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'commit', '-m', 'seed')
        return self.git('rev-parse', 'HEAD').decode().strip()

    def create_clasp_fixture(self):
        package = self.root / 'node_modules' / '@google' / 'clasp'
        entry = package / 'build' / 'src' / 'index.js'
        entry.parent.mkdir(parents=True, exist_ok=True)
        entry.touch()
        (package / 'package.json').write_text(
            json.dumps({'name': '@google/clasp', 'version': release.CLASP_VERSION}), encoding='utf-8'
        )
        bundle = self.root / 'bundle'
        bundle.mkdir(exist_ok=True)
        config = bundle / '.clasp.json'
        return entry, bundle, config

    def test_bundle_uses_only_committed_files_and_the_selected_target(self):
        revision = self.commit_apps_script()
        source = self.root / 'apps-script'
        (source / 'SheetTarget.gs').write_text('uncommitted changes', encoding='utf-8')
        (source / 'Untracked.gs').write_text('untracked file', encoding='utf-8')
        (self.root / '.clasp.json').write_text(
            json.dumps({'scriptId': self.targets['production']['scriptId']}), encoding='utf-8'
        )
        output = self.root / 'bundle'
        output.mkdir()
        config = release.prepare_bundle(self.root, revision, output, 'test', self.targets['test'])
        self.assertEqual(json.loads(config.read_text()), {'scriptId': self.targets['test']['scriptId']})
        self.assertEqual((output / 'SheetTarget.gs').read_text(), (SAMPLES / 'SheetTarget.gs').read_text())
        self.assertEqual({path.name for path in output.iterdir()},
                         {'.clasp.json', '.claspignore', 'appsscript.json', 'SheetTarget.gs', 'ReleaseTarget.gs'})
        binding = (output / 'ReleaseTarget.gs').read_text()
        self.assertIn(self.targets['test']['spreadsheetId'], binding)
        self.assertNotIn(self.targets['production']['spreadsheetId'], binding)
        self.assertIn(revision, binding)

    def test_bundle_allows_html_and_script_same_stem_but_rejects_script_collisions(self):
        revision = self.commit_apps_script({
            'Sidebar.gs': 'function show() {}',
            'Sidebar.html': '<p>hi</p>',
            'Dialog.js': 'function openDialog() {}',
            'Dialog.html': '<p>dlg</p>',
        })
        output = self.root / 'bundle-ok'
        output.mkdir()
        release.prepare_bundle(self.root, revision, output, 'test', self.targets['test'])
        for filename in ('Sidebar.gs', 'Sidebar.html', 'Dialog.js', 'Dialog.html'):
            self.assertTrue((output / filename).is_file())

        for idx, conflicting in enumerate((
            {'Sidebar.js': 'function dup() {}'},
            {'sidebar.js': 'function caseDup() {}'},
            {'ReleaseTarget.gs': 'const x = 1;'},
        )):
            name = next(iter(conflicting))
            with self.subTest(conflicting=name):
                bad_rev = self.commit_apps_script(conflicting)
                bad_out = self.root / f'bundle-bad-{idx}'
                bad_out.mkdir()
                with self.assertRaisesRegex(ValueError, 'Conflicting or reserved filename'):
                    release.prepare_bundle(self.root, bad_rev, bad_out, 'test', self.targets['test'])
                self.git('rm', '-f', '-q', f'apps-script/{name}')

        with patch.object(release, 'git', return_value=b'100644 blob ' + b'0' * 40 + b'\tCON.gs\0'):
            with self.assertRaisesRegex(ValueError, 'reserved on Windows'):
                release.copy_committed_sources(self.root, 'HEAD', self.root / 'bundle-reserved')

    def test_upload_passes_explicit_bundle_and_profile_to_clasp(self):
        entry, bundle, config = self.create_clasp_fixture()
        with patch.dict(os.environ, {'clasp_config_ignore': 'different-ignore-file',
                                     'CLASP_CONFIG_AUTH': 'different-credentials'}), \
             patch.object(release.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0)) as run:
            release.push_bundle(self.root, config, 'test')
        command = run.call_args.args[0]
        self.assertEqual(command, ['node', str(entry), '--project', str(config), '--ignore',
                                  str(bundle / '.claspignore'), '--user', 'test', 'push', '--force'])
        self.assertEqual(run.call_args.kwargs['cwd'], bundle)
        self.assertFalse(any(key.casefold().startswith('clasp_config_') for key in run.call_args.kwargs['env']))

    def test_push_failure_surfaces_sanitized_clasp_diagnostics(self):
        _, _, config = self.create_clasp_fixture()
        # Assemble synthetic credentials dynamically so secret scanners do not flag test fixtures.
        bearer_val = 'test_' + 'bearer_0000'
        basic_val = 'dXNlcjp' + 'zZWNyZXQ='
        ya_val = 'ya29' + '.a000000000'
        rt_val = '1//' + '0900000000'
        enc_rt_val = '1%2F%2F' + '0900000000'
        cs_val = 'GOCSPX' + '-0000000000'
        jwt_val = '.'.join(('eyJ00000000', '00000000', '00000000'))
        k_access = 'access' + '_token'
        k_refresh = 'refresh' + '_token'
        k_id = 'id' + '_token'
        k_client = 'client' + '_secret'
        cases = [
            ('bearer', f'\x1b[31mError:\x1b[39m Authorization: Bearer {bearer_val}'.encode(),
             ['Authorization: Bearer [REDACTED]'], [bearer_val, '[31m']),
            ('basic', f'Authorization: Basic {basic_val}'.encode(),
             ['Authorization: Basic [REDACTED]'], [basic_val]),
            ('standalone-ya29', f'Token {ya_val} failed'.encode(),
             ['Token [REDACTED] failed'], [ya_val]),
            ('standalone-refresh', f'Refresh {rt_val} invalid'.encode(),
             ['Refresh [REDACTED] invalid'], [rt_val]),
            ('encoded-refresh', f'body={k_refresh}={enc_rt_val}&{k_client}={cs_val}'.encode(),
             [f'{k_refresh}=[REDACTED]', f'{k_client}=[REDACTED]'], [enc_rt_val, cs_val]),
            ('jwt', f'{k_id}={jwt_val}'.encode(), ['[REDACTED]'], [jwt_val]),
            ('json-secret', json.dumps({k_client: 'dummy_0000'}).encode(),
             [f'"{k_client}": "[REDACTED]"'], ['dummy_0000']),
            ('escaped-json', f'{{\\"{k_client}\\":\\"dummy_0001\\"}}'.encode(),
             ['[REDACTED]'], ['dummy_0001']),
            ('util-inspect', f"{{ {k_access}: 'dummy_0002', {k_id}: 'dummy_0003' }}".encode(),
             [f"{k_access}: '[REDACTED]'", f"{k_id}: '[REDACTED]'"], ['dummy_0002', 'dummy_0003']),
        ]
        for label, stderr, expected, forbidden in cases:
            with self.subTest(label=label):
                failed = subprocess.CompletedProcess([], 1, stdout=b'', stderr=stderr)
                with patch.object(release.subprocess, 'run', return_value=failed), \
                     self.assertRaises(ValueError) as ctx:
                    release.push_bundle(self.root, config, 'test')
                msg = str(ctx.exception)
                self.assertIn('Details:', msg)
                for text in expected:
                    self.assertIn(text, msg)
                for secret in forbidden:
                    self.assertNotIn(secret, msg)

        stdout_only = subprocess.CompletedProcess([], 1, stdout=b'Apps Script API disabled\n', stderr=b'')
        with patch.object(release.subprocess, 'run', return_value=stdout_only), \
             self.assertRaises(ValueError) as ctx:
            release.push_bundle(self.root, config, 'test')
        self.assertIn('Details: Apps Script API disabled', str(ctx.exception))

        long_out = subprocess.CompletedProcess([], 1, stdout=b'', stderr=b'X' * 300)
        with patch.object(release.subprocess, 'run', return_value=long_out), \
             self.assertRaises(ValueError) as ctx:
            release.push_bundle(self.root, config, 'test')
        detail = str(ctx.exception).split('Details: ', 1)[1]
        self.assertEqual(len(detail), 240)
        self.assertTrue(detail.endswith('...'))

        empty_out = subprocess.CompletedProcess([], 1, stdout=b'   \n', stderr=b'\x1b[0m')
        with patch.object(release.subprocess, 'run', return_value=empty_out), \
             self.assertRaises(ValueError) as ctx:
            release.push_bundle(self.root, config, 'test')
        self.assertNotIn('Details:', str(ctx.exception))

    def test_preflight_rejects_swapped_targets_before_clasp(self):
        swapped = {'test': self.targets['production'], 'production': self.targets['test']}
        self.targets_path.write_text(json.dumps(swapped), encoding='utf-8')
        with patch.object(release, 'git', return_value=str(self.root).encode('utf-8')), \
             patch.object(release, 'push_bundle') as push, \
             contextlib.redirect_stderr(io.StringIO()) as errors, self.assertRaises(SystemExit):
            release.main(['test', '--push'])
        self.assertIn('test script ID does not match', errors.getvalue())
        push.assert_not_called()

    def test_production_push_requires_confirmation_and_current_remote_main(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            release.main(['production', '--push'])

        def git_output(root, *args):
            if args[0] == 'rev-parse' and args[-1] == '--show-toplevel':
                return str(self.root).encode('utf-8')
            if args == ('rev-parse', 'HEAD'):
                return b'a' * 40
            if args[0] == 'ls-remote':
                return b'b' * 40 + b'\trefs/heads/main\n'
            self.fail(f'Unexpected Git command: {args}')

        with patch.object(release, 'git', side_effect=git_output), \
             patch.object(release, 'push_bundle') as push, \
             contextlib.redirect_stderr(io.StringIO()) as errors, self.assertRaises(SystemExit):
            release.main(['production', '--push', '--confirm-production'])
        push.assert_not_called()
        self.assertIn('Production requires HEAD to match', errors.getvalue())

    @unittest.skipUnless(shutil.which('node'), 'Node is required to exercise the Apps Script runtime helper')
    def test_runtime_rejects_mismatches_before_opening_any_sheet(self):
        subprocess.run(['node', str(ROOT / 'tests' / 'apps_script_runtime.cjs')], check=True)
