from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError

from support import signals


class Command(BaseCommand):
    help = 'Print support outbox backlog and last-hour outcome series as Prometheus text (for the host textfile).'

    def handle(self, *args, **options):
        try:
            data = signals.snapshot()
        except DatabaseError as error:
            raise CommandError(f'database unreachable: {type(error).__name__}') from None
        out = self.stdout.write
        out('# HELP mawareeth_support_outbox_pending Support emails waiting to be sent.')
        out('# TYPE mawareeth_support_outbox_pending gauge')
        out(f'mawareeth_support_outbox_pending {data["pending"]}')
        out('# HELP mawareeth_support_outbox_oldest_pending_age_seconds Age of the oldest unsent support email.')
        out('# TYPE mawareeth_support_outbox_oldest_pending_age_seconds gauge')
        out(f'mawareeth_support_outbox_oldest_pending_age_seconds {data["oldest_pending_age_seconds"]}')
        events = data['events']
        out('# HELP mawareeth_support_events_last_hour Support outcomes in the last hour.')
        out('# TYPE mawareeth_support_events_last_hour gauge')
        for (source, outcome), (n, _total, _top) in sorted(events.items()):
            out(f'mawareeth_support_events_last_hour{{source="{source}",outcome="{outcome}"}} {n}')
        durations = {}
        for (source, _outcome), (n, total, top) in events.items():
            if source in signals.DURATION_SOURCES:
                current = durations.get(source, (0, 0, 0))
                durations[source] = (current[0] + total, current[1] + n, max(current[2], top))
        for suffix, index, text in (('sum', 0, 'Total'), ('count', 1, 'Count of'), ('max', 2, 'Slowest')):
            name = f'mawareeth_support_duration_seconds_last_hour_{suffix}'
            out(f'# HELP {name} {text} support operation durations in the last hour, in seconds.')
            out(f'# TYPE {name} gauge')
            for source, values in sorted(durations.items()):
                value = values[index] if suffix == 'count' else f'{values[index] / 1000:.3f}'
                out(f'{name}{{source="{source}"}} {value}')
