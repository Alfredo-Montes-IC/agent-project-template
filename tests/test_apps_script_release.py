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

    def test_bundle_uses_only_committed_files_and_the_selected_target(self):
        self.git('init')
        source = self.root / 'apps-script'
        source.mkdir()
        shutil.copyfile(SAMPLES / 'appsscript.json', source / 'appsscript.json')
        shutil.copyfile(SAMPLES / 'SheetTarget.gs', source / 'SheetTarget.gs')
        self.git('add', 'apps-script')
        self.git('-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'commit', '-m', 'seed')
        revision = self.git('rev-parse', 'HEAD').decode().strip()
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

    def test_upload_passes_explicit_bundle_and_profile_to_clasp(self):
        package = self.root / 'node_modules' / '@google' / 'clasp'
        entry = package / 'build' / 'src' / 'index.js'
        entry.parent.mkdir(parents=True)
        entry.touch()
        (package / 'package.json').write_text(
            json.dumps({'name': '@google/clasp', 'version': release.CLASP_VERSION}), encoding='utf-8'
        )
        bundle = self.root / 'bundle'
        bundle.mkdir()
        config = bundle / '.clasp.json'
        with patch.dict(os.environ, {'clasp_config_ignore': 'different-ignore-file',
                                     'CLASP_CONFIG_AUTH': 'different-credentials'}), \
             patch.object(release.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0)) as run:
            release.push_bundle(self.root, config, 'test')
        command = run.call_args.args[0]
        self.assertEqual(command, ['node', str(entry), '--project', str(config), '--ignore',
                                  str(bundle / '.claspignore'), '--user', 'test', 'push', '--force'])
        self.assertEqual(run.call_args.kwargs['cwd'], bundle)
        self.assertFalse(any(key.casefold().startswith('clasp_config_') for key in run.call_args.kwargs['env']))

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
