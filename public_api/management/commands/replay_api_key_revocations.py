import sys

from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError

from public_api import keys


class Command(BaseCommand):
    help = ('Read an export_api_key_revocations listing from stdin and revoke every listed key again, and erase '
            'again the details of those listed as erased (after a restore).')

    def handle(self, *args, **options):
        lines = sys.stdin.read().splitlines()
        try:
            entries, revoked, created, erased = keys.replay(lines)
        except keys.MalformedLine as error:
            raise CommandError(str(error)) from None
        except DatabaseError as error:
            raise CommandError(f'database unreachable: {type(error).__name__}') from None
        self.stdout.write(f'api_key_replay entries={entries} revoked={revoked} created={created} erased={erased}')
