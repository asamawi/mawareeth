from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError

from public_api import prefill


class Command(BaseCommand):
    help = 'Delete the prefill tokens that have expired.'

    def handle(self, **options):
        try:
            deleted = prefill.purge()
        except DatabaseError as error:
            raise CommandError(f'database unreachable: {type(error).__name__}') from None
        self.stdout.write(f'prefill_purge tokens={deleted}')
