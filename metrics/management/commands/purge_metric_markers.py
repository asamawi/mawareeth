from datetime import datetime, timedelta, timezone as dt_timezone

from django.core.management.base import BaseCommand

from metrics.models import CaseMarker

RETENTION_DAYS = 30


class Command(BaseCommand):
    help = 'Delete once-per-Case dedup markers older than 30 days. Aggregate counts are kept.'

    def handle(self, *args, **options):
        cutoff = datetime.now(dt_timezone.utc).date() - timedelta(days=RETENTION_DAYS)
        deleted, _ = CaseMarker.objects.filter(created_on__lt=cutoff).delete()
        self.stdout.write(f'Deleted {deleted} markers.')
