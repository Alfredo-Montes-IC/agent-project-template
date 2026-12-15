"""Check and optionally upload a committed Apps Script bundle to an explicit target."""
import argparse
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

TARGETS = ('test', 'production')
FIELDS = ('scriptId', 'spreadsheetId')
CONFIG = '.apps-script-targets.local.json'
CLASP_VERSION = '3.5.0'
ANSI_CSI_RE = re.compile(r'\x1b\[[0-9;?]*[ -/]*[@-~]')
SECRET_KEYS = r'(?:access_token|refresh_token|id_token|client_secret)'
TOKEN_PATTERNS = (
    (re.compile(r'\b(Bearer|Basic)\s+\S+', re.IGNORECASE), r'\1 [REDACTED]'),
    (re.compile(r'\b(?:ya29\.[A-Za-z0-9._~%-]+|1(?://|%2[fF]%2[fF])[A-Za-z0-9._~%-]+|GOCSPX-[A-Za-z0-9_-]+)'),
     '[REDACTED]'),
    (re.compile(r'\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]*\b'), '[REDACTED]'),
    (re.compile(rf'(\b{SECRET_KEYS}(?:\\?["\'])?\s*:\s*\\?)(["\'])[^"\'\\]*(?:\\?\2)', re.IGNORECASE),
     r'\1\2[REDACTED]\2'),
    (re.compile(rf'(\b{SECRET_KEYS}=)[^\s&"\'\\]+', re.IGNORECASE), r'\1[REDACTED]'),
)


def load_targets(path):
    try:
        targets = json.loads(path.read_text(encoding='utf-8-sig'))
    except (OSError, ValueError):
        raise ValueError(f'Provide a valid private {CONFIG} file.') from None
    if not isinstance(targets, dict) or set(targets) != set(TARGETS):
        raise ValueError('Configure exactly the test and production targets.')
    for name, target in targets.items():
        if not isinstance(target, dict) or set(target) != set(FIELDS):
            raise ValueError(f'{name} requires scriptId and spreadsheetId.')
        if any(not isinstance(target[field], str) or not re.fullmatch(
            r'[A-Za-z0-9_-]{16,}', target[field]
        ) for field in FIELDS):
            raise ValueError(f'{name} has a missing or invalid Google resource ID.')
    if len({target[field] for target in targets.values() for field in FIELDS}) != 4:
        raise ValueError('Use distinct script and spreadsheet IDs in both environments.')
    return targets


def verify_clasp_targets(root, targets):
    for name, target in targets.items():
        path = root / f'.clasp.{name}.local.json'
        try:
            config = json.loads(path.read_text(encoding='utf-8-sig'))
        except (OSError, ValueError):
            raise ValueError(f'Provide the independently verified project ID in {path.name}.') from None
        if not isinstance(config, dict) or config.get('scriptId') != target['scriptId']:
            raise ValueError(f'{name} script ID does not match its verified clasp configuration.')


def git(root, *args):
    result = subprocess.run(['git', '--no-replace-objects', *args], cwd=root, capture_output=True)
    if result.returncode:
        raise ValueError(f'Git {args[0]} failed. Check the checkout and remote access.')
    return result.stdout


def copy_committed_sources(root, revision, output):
    entries = git(root, 'ls-tree', '-z', f'{revision}:apps-script').decode('utf-8')
    # Script files (.gs/.js) share one Apps Script namespace, separate from .html files.
    seen = {('script', 'releasetarget')}
    for entry in entries.split('\0'):
        if not entry:
            continue
        metadata, name = entry.split('\t', 1)
        mode, kind, blob = metadata.split()
        if mode not in ('100644', '100755') or kind != 'blob' or not (
            name == 'appsscript.json' or re.fullmatch(r'[A-Za-z0-9_-]+\.(gs|js|html)', name)
        ):
            raise ValueError('apps-script/ must contain only flat Apps Script source files and its manifest.')
        stem = Path(name).stem.casefold()
        if re.fullmatch(r'con|prn|aux|nul|com[0-9]|lpt[0-9]', stem):
            raise ValueError('A source filename is reserved on Windows.')
        namespace = 'manifest' if name == 'appsscript.json' else ('html' if name.endswith('.html') else 'script')
        if (namespace, stem) in seen:
            raise ValueError('Conflicting or reserved filename in apps-script/.')
        seen.add((namespace, stem))
        (output / name).write_bytes(git(root, 'cat-file', 'blob', blob))
    if not all((output / name).is_file() for name in ('appsscript.json', 'SheetTarget.gs')):
        raise ValueError('The committed source needs appsscript.json and SheetTarget.gs.')
    manifest = json.loads((output / 'appsscript.json').read_text(encoding='utf-8-sig'))
    if not isinstance(manifest, dict) or manifest.get('runtimeVersion') != 'V8':
        raise ValueError('The Apps Script manifest must select the V8 runtime.')


def prepare_bundle(root, revision, output, name, target):
    copy_committed_sources(root, revision, output)
    config = output / '.clasp.json'
    config.write_text(json.dumps({'scriptId': target['scriptId']}), encoding='utf-8')
    (output / '.claspignore').write_text('.*\n', encoding='utf-8')
    binding = json.dumps({'environment': name, 'revision': revision, **target})
    (output / 'ReleaseTarget.gs').write_text(
        f'const RELEASE_TARGET = Object.freeze({binding});\n', encoding='utf-8'
    )
    return config


def sanitize_clasp_error(stderr, stdout):
    """Extract a bounded, token-redacted diagnostic from failed clasp output."""
    parts = [chunk.decode('utf-8', errors='replace') if isinstance(chunk, bytes) else chunk
             for chunk in (stderr, stdout) if chunk]
    text = ANSI_CSI_RE.sub(' ', ' '.join(parts))
    text = re.sub(r'[\x00-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]+', ' ', text).strip()
    for pattern, replacement in TOKEN_PATTERNS:
        text = pattern.sub(replacement, text)
    text = re.sub(r'\s+', ' ', text).strip()
    return text[:237] + '...' if len(text) > 240 else text


def push_bundle(root, config, name):
    package = root / 'node_modules' / '@google' / 'clasp'
    entry = package / 'build' / 'src' / 'index.js'
    if not entry.is_file():
        raise ValueError('Install the pinned local clasp package before uploading.')
    metadata = json.loads((package / 'package.json').read_text(encoding='utf-8'))
    if not isinstance(metadata, dict) or (
        metadata.get('name') != '@google/clasp' or metadata.get('version') != CLASP_VERSION
    ):
        raise ValueError(f'Install @google/clasp@{CLASP_VERSION} before uploading.')
    command = ['node', str(entry), '--project', str(config), '--ignore',
               str(config.parent / '.claspignore'), '--user', name, 'push', '--force']
    # Use the bundle and the named profile from clasp's default credential store.
    environment = {key: value for key, value in os.environ.items()
                   if not key.casefold().startswith('clasp_config_')}
    result = subprocess.run(command, cwd=config.parent, env=environment,
                            stdin=subprocess.DEVNULL, capture_output=True)
    if result.returncode:
        message = 'clasp push failed. Verify the named profile, Apps Script API, and project access.'
        detail = sanitize_clasp_error(result.stderr, result.stdout)
        if detail:
            message = f'{message} Details: {detail}'
        raise ValueError(message)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target', choices=TARGETS)
    parser.add_argument('--push', action='store_true', help='Replace code at the selected project head.')
    parser.add_argument('--confirm-production', action='store_true', help='Authorize a production head upload.')
    args = parser.parse_args(argv)
    if args.target == 'production' and args.push and not args.confirm_production:
        parser.error('production upload requires --confirm-production')
    if args.confirm_production and (args.target != 'production' or not args.push):
        parser.error('--confirm-production is only for production --push')
    try:
        root = Path(git(Path.cwd(), 'rev-parse', '--show-toplevel').decode('utf-8').strip())
        targets = load_targets(root / CONFIG)
        verify_clasp_targets(root, targets)
        target = targets[args.target]
        revision = git(root, 'rev-parse', 'HEAD').decode().strip()
        if args.push and args.target == 'production':
            main_ref = git(root, 'ls-remote', '--exit-code', 'origin', 'refs/heads/main')
            if main_ref.decode().split() != [revision, 'refs/heads/main']:
                raise ValueError('Production requires HEAD to match the current origin main revision.')
        with tempfile.TemporaryDirectory(prefix='apps-script-release-') as folder:
            config = prepare_bundle(root, revision, Path(folder).resolve(), args.target, target)
            if args.push:
                push_bundle(root, config, args.target)
                print(f'clasp push completed for {args.target} at {revision[:12]}.')
            else:
                print(f'Offline checks passed for {args.target} at {revision[:12]}.')
    except (OSError, UnicodeError, json.JSONDecodeError):
        parser.exit(1, 'ERROR: Could not read the release files, run Git, or start Node.\n')
    except ValueError as error:
        parser.exit(1, f'ERROR: {error}\n')


if __name__ == '__main__':
    main()
