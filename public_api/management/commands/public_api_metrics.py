import io
import sys

from django.core.management.base import BaseCommand

from public_api import log_metrics


class Command(BaseCommand):
    help = 'Read container log lines from stdin and print the public API counts as Prometheus text. No database.'
    requires_system_checks = []

    def handle(self, **options):
        # A log can hold bytes of any kind.
        lines = io.TextIOWrapper(sys.stdin.buffer, encoding='utf-8', errors='replace', newline='\n')
        try:
            self.stdout.write(log_metrics.render(lines))
        finally:
            lines.detach()
