"""Fail when a merged preset version file was edited or deleted.

Usage: python scripts/check_preset_immutability.py <base-ref> [--root <repo>]

Every `presets/<iso2>/<YYYY-MM-DD>.toml` present at <base-ref> must still exist and must parse to the same data,
except that `reviewed_by` and `reviewed_on` may change together. New files, checklists and `presets/testing/` are
free, except that a checklist registered at <base-ref> must stay registered. Exit 1 and name each violation, otherwise exit 0.
"""
import re
import subprocess
import sys
import tomllib
from pathlib import Path

VERSION_PATH = re.compile(r'^presets/[a-z]{2}/\d{4}-\d{2}-\d{2}\.toml$')
CHECKLIST_PATH = re.compile(r'^presets/[a-z]{2}/\d{4}-\d{2}-\d{2}\.checklist\.toml$')
REVIEW = ('reviewed_by', 'reviewed_on')


def git(root, *args):
    return subprocess.run(['git', *args], cwd=root, check=True, capture_output=True).stdout


def checklist_violations(base, root, name):
    """A checklist registered at base must stay registered: dropping it makes once-eligible pins unresolvable."""
    try:
        old = tomllib.loads(git(root, 'show', f'{base}:{name}').decode('utf-8'))
    except (ValueError, UnicodeDecodeError):
        return []
    if old.get('registered') is not True:
        return []
    head = root / name
    if not head.is_file():
        return [f'{name}: registered checklist deleted']
    try:
        new = tomllib.loads(head.read_text(encoding='utf-8'))
    except (ValueError, UnicodeDecodeError) as error:
        return [f'{name}: unreadable ({error})']
    return [] if new.get('registered') is True else [f'{name}: registered checklist is no longer registered']


def violations(base, root):
    found = []
    for name in git(root, 'ls-tree', '-r', '--name-only', base).decode().splitlines():
        if CHECKLIST_PATH.fullmatch(name):
            found.extend(checklist_violations(base, root, name))
            continue
        if not VERSION_PATH.fullmatch(name):
            continue
        head = root / name
        if not head.is_file():
            found.append(f'{name}: deleted')
            continue
        try:
            old = tomllib.loads(git(root, 'show', f'{base}:{name}').decode('utf-8'))
            new = tomllib.loads(head.read_text(encoding='utf-8'))
        except (ValueError, UnicodeDecodeError) as error:
            found.append(f'{name}: unreadable ({error})')
            continue
        if {k: v for k, v in old.items() if k not in REVIEW} != {k: v for k, v in new.items() if k not in REVIEW}:
            found.append(f'{name}: edited (only reviewed_by and reviewed_on may change)')
        elif (new.get(REVIEW[0]) is None) != (new.get(REVIEW[1]) is None):
            found.append(f'{name}: reviewed_by and reviewed_on must be set or removed together')
    return found


def main(argv):
    args = list(argv)
    root = Path(__file__).resolve().parent.parent
    if '--root' in args:
        i = args.index('--root')
        root = Path(args[i + 1]).resolve()
        del args[i:i + 2]
    if len(args) != 1:
        print(__doc__)
        return 2
    found = violations(args[0], root)
    for line in found:
        print(line)
    return 1 if found else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
