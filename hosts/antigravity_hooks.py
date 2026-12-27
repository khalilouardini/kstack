"""Print the native Antigravity hook bundle or merge it into hooks.json."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shlex
import tempfile


def bundle(root: Path) -> dict:
    result = {}
    for skill, matcher, decision in [('careful', 'run_command', 'ask'),
                                     ('freeze', 'edit_file|write_file', 'deny')]:
        script = root / 'core' / skill / 'bin' / f'check-{skill}.sh'
        # User/workspace hooks fail open on nonzero exit. Handle a missing
        # script or failed shell command with a valid exit-0 decision.
        fallback = json.dumps({'decision': decision, 'reason': f'[{skill}] Hook execution failed.'})
        command = (f'KSTACK_HOOK_FORMAT=antigravity bash {shlex.quote(str(script))}'
                   f' || printf "%s\\n" {shlex.quote(fallback)}')
        result[f'kstack-{skill}'] = {
            'PreToolUse': [{'matcher': matcher, 'hooks': [{'type': 'command', 'command': command}]}]
        }
    return result


def unique_keys(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f'duplicate key: {key}')
        obj[key] = value
    return obj


def read_hooks(path: Path) -> dict:
    if path.is_symlink():
        raise ValueError('refusing symlinked hooks.json')
    try:
        text = path.read_text(encoding='utf-8')
    except FileNotFoundError:
        return {}
    obj = json.loads(text, object_pairs_hook=unique_keys)
    if not isinstance(obj, dict):
        raise ValueError('expected a JSON object')
    return obj


def merge(path: Path, entries: dict, uninstall: bool, dry_run: bool) -> str:
    existing = read_hooks(path)
    if uninstall:
        # Registration names are shared across checkouts. Only remove our
        # own generated commands, preserving a foreign or edited bundle.
        if any(existing[key] != entries[key] for key in existing.keys() & entries.keys()):
            return 'skipped'
        updated = {key: value for key, value in existing.items() if key not in entries}
    else:
        updated = {**existing, **entries}
    if existing == updated:
        return 'absent' if uninstall else 'current'
    data = json.dumps(updated, indent=2, allow_nan=False) + '\n'
    if not dry_run:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path.parent, mode='w', encoding='utf-8',
                                         delete=False) as tmp:
            try:
                tmp.write(data)
                tmp.close()
                os.replace(tmp.name, path)
            finally:
                Path(tmp.name).unlink(missing_ok=True)
    return 'removed' if uninstall else 'wrote'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--path', type=Path)
    parser.add_argument('--uninstall', action='store_true')
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    entries = bundle(Path(__file__).resolve().parents[1])
    if args.path is None:
        print(json.dumps(entries, indent=2))
        return
    try:
        print(merge(args.path, entries, args.uninstall, args.dry_run))
    except (OSError, ValueError) as error:
        parser.error(f'{args.path}: {error}')


if __name__ == '__main__':
    main()
