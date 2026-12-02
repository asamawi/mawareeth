import time

from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError

from support import outbox
from support.models import Outbox


class Command(BaseCommand):
    help = 'Send due support emails, retry failed ones with backoff, and fail rows older than 24 hours.'

    def add_arguments(self, parser):
        parser.add_argument('--limit', type=int, default=50)
        parser.add_argument('--max-seconds', type=float, default=240)

    def handle(self, *args, **options):
        deadline = time.monotonic() + options['max_seconds']
        try:
            counts = outbox.process(limit=options['limit'], deadline=deadline)
            failed_total = Outbox.objects.filter(status=Outbox.FAILED).count()
        except DatabaseError as error:
            raise CommandError(f'database unreachable: {type(error).__name__}') from None
        self.stdout.write(
            f'support_outbox sent={counts[outbox.SENT]} retried={counts[outbox.RETRY]} failed_total={failed_total}')
