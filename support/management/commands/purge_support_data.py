import time

from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError

from support import deletion


class Command(BaseCommand):
    help = ('Delete closed Tickets past retention, clear sent-mail payloads, expire old Contact windows, '
            'prune the deletion ledger and expire stale deletion links.')

    def add_arguments(self, parser):
        parser.add_argument('--limit', type=int, default=500)
        parser.add_argument('--max-seconds', type=float, default=240)

    def handle(self, *args, **options):
        deadline = time.monotonic() + options['max_seconds']
        try:
            counts = deletion.purge(limit=options['limit'], deadline=deadline)
        except DatabaseError as error:
            raise CommandError(f'database unreachable: {type(error).__name__}') from None
        self.stdout.write('support_purge tickets={tickets} payloads={payloads} windows={windows} '
                          'ledger={ledger} links={links} signals={signals}'.format(**counts))
