"""The data files a restored database must be served with: `python -m mawareeth.release_files`.

It prints the number of preset versions, checklists, `i18n` data files and compiled catalogs, and one SHA-256 over
them. Two containers of one image print the same line, so the restore runbook compares the running slot's with a
fresh container of the release manifest's image. Standard library only, and no setting is read.
"""
import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_VERSION = r'[0-9]{4}-[0-9]{2}-[0-9]{2}'


def files(root=ROOT):
    """`{kind: [paths]}`, each sorted by its path under `root`. Test fixtures of presets are left out."""
    def found(pattern, name=None):
        matches = (path for path in root.glob(pattern)
                   if path.is_file() and (name is None or re.fullmatch(name, path.name)))
        return sorted(matches, key=lambda path: path.relative_to(root).as_posix())

    return {'presets': found('presets/[a-z][a-z]/*.toml', _VERSION + r'\.toml'),
            'checklists': found('presets/[a-z][a-z]/*.toml', _VERSION + r'\.checklist\.toml'),
            'i18n': found('i18n/**/*.json'),
            'locale': found('locale/*/LC_MESSAGES/*.mo')}


def line(root=ROOT):
    whole = hashlib.sha256()
    counts = []
    for kind, paths in files(root).items():
        counts.append(f'{kind}={len(paths)}')
        for path in paths:
            content = hashlib.sha256(path.read_bytes()).hexdigest()
            whole.update(f'{path.relative_to(root).as_posix()}\0{content}\n'.encode())
    return f'release_files {" ".join(counts)} sha256={whole.hexdigest()}'


if __name__ == '__main__':
    print(line())
