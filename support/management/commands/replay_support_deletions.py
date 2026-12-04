import sys

from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError

from support import deletion


class Command(BaseCommand):
    help = 'Read an export_support_deletions listing from stdin and delete every listed Ticket again (after a restore).'

    def handle(self, *args, **options):
        lines = sys.stdin.read().splitlines()
        try:
            entries, deleted = deletion.replay(lines)
        except deletion.MalformedLine as error:
            raise CommandError(str(error)) from None
        except DatabaseError as error:
            raise CommandError(f'database unreachable: {type(error).__name__}') from None
        self.stdout.write(f'support_replay entries={entries} deleted={deleted}')
