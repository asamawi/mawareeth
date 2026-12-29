from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError

from public_api import keys


class Command(BaseCommand):
    help = ('Print the revoked API keys, one line each: key_hash, revoked_at and, once its details were erased, '
            'erased_at (tab separated).')

    def handle(self, *args, **options):
        try:
            lines = list(keys.export_lines())
        except DatabaseError as error:
            raise CommandError(f'database unreachable: {type(error).__name__}') from None
        if lines:
            self.stdout.write('\n'.join(lines))
