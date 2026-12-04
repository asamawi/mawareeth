from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError

from support import deletion


class Command(BaseCommand):
    help = 'Print the deletion ledger, one line per row: token_hash, number, reason, deleted_at (tab separated).'

    def handle(self, *args, **options):
        try:
            lines = list(deletion.export_lines())
        except DatabaseError as error:
            raise CommandError(f'database unreachable: {type(error).__name__}') from None
        if lines:
            self.stdout.write('\n'.join(lines))
