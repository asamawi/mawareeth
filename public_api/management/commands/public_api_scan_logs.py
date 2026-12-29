"""Search logs for what they must never hold. It prints counts and line numbers, never the text.

Exit 0: nothing found. Exit 1: a hit. Exit 2: the input holds no public API line, so it proves nothing, or the hashes
are missing or not hashes.
"""
import hashlib
import io
import re
import sys

from django.core.management.base import BaseCommand

from public_api import keys
from public_api.load import SENTINEL

_PREFILL_URL = re.compile(r'/open/?(?:#|%23)[A-Za-z0-9_-]{43}')
_RUN = re.compile(r'[A-Za-z0-9_-]{43,}')
_APP_LINE = 'mawareeth.public_api: public_api '
# A token, and a key with its prefix.
_LENGTHS = (43, len(keys.PREFIX) + 43)
_SHOWN = 20


def scan(lines, hashes):
    """`({kind: [line numbers]}, whether a public API line was seen)`."""
    hits = {'sentinel': [], 'key': [], 'prefill_url': [], 'listed_hash': []}
    seen = False
    for number, line in enumerate(lines, start=1):
        seen = seen or _APP_LINE in line
        if SENTINEL in line:
            hits['sentinel'].append(number)
        if keys.holds_key(line):
            hits['key'].append(number)
        if _PREFILL_URL.search(line):
            hits['prefill_url'].append(number)
        if any(hashlib.sha256(run[start:start + length].encode()).hexdigest() in hashes
               for run in _RUN.findall(line) for length in _LENGTHS for start in range(len(run) - length + 1)):
            hits['listed_hash'].append(number)
    return hits, seen


class Command(BaseCommand):
    help = 'Read logs from stdin and report lines that hold a load sentinel, a key, a prefill link or a listed value.'
    requires_system_checks = []

    def add_arguments(self, parser):
        parser.add_argument('--hashes', required=True, help='the PATH.hashes a load run wrote')

    def handle(self, **options):
        try:
            with open(options['hashes'], encoding='ascii') as handle:
                hashes = set(handle.read().split())
            if not hashes or not all(re.fullmatch('[0-9a-f]{64}', value) for value in hashes):
                raise ValueError
        except (OSError, ValueError):
            self.stderr.write('the hashes file cannot be read')
            raise SystemExit(2) from None
        lines = io.TextIOWrapper(sys.stdin.buffer, encoding='utf-8', errors='replace', newline='\n')
        try:
            hits, seen = scan(lines, hashes)
        finally:
            lines.detach()
        for kind, numbers in hits.items():
            shown = ','.join(map(str, numbers[:_SHOWN]))
            self.stdout.write(f'log_scan {kind}={len(numbers)}' + (f' lines={shown}' if numbers else ''))
        if any(hits.values()):
            raise SystemExit(1)
        if not seen:
            self.stderr.write('the input holds no public API line')
            raise SystemExit(2)
