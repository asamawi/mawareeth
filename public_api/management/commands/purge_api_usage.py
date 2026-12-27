from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError

from public_api import keys


class Command(BaseCommand):
    help = 'Delete the API usage counts older than PUBLIC_API_USAGE_RETENTION_MONTHS.'

    def handle(self, *args, **options):
        try:
            rows = keys.purge_usage()
        except DatabaseError as error:
            raise CommandError(f'database unreachable: {type(error).__name__}') from None
        self.stdout.write(f'api_usage_purge rows={rows}')
