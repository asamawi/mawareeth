"""Redacted, low-cardinality support outcomes in a per-minute PostgreSQL counter (operational, not product events).

Labels come from the fixed vocabularies below, so nothing a visitor typed can reach a signal. A write is a separate
savepoint with a short lock timeout and every error is swallowed: a signal never changes a request's answer.
"""
import logging
from datetime import datetime, timedelta, timezone as dt_timezone

from django.db import connection, transaction
from django.db.models import Count, Max, Min, Sum
from django.utils import timezone

from support.models import Outbox, SupportSignal

logger = logging.getLogger('mawareeth.support')

SOURCES = ('contact', 'inbound', 'inbound_item', 'outbox', 'admin_reply', 'deletion')
OUTCOMES = ('created', 'replayed', 'invalid', 'rejected', 'rate_limited', 'unavailable', 'too_large', 'not_found',
            'accepted', 'stored', 'duplicate', 'dropped', 'sent', 'retry', 'failed', 'skipped', 'queued', 'deleted')
DURATION_SOURCES = ('contact', 'outbox')
WINDOW_MINUTES = 60


def _minute(now):
    return now.astimezone(dt_timezone.utc).replace(second=0, microsecond=0)


def record(source, outcome, seconds=None, now=None):
    if source not in SOURCES or outcome not in OUTCOMES:
        raise ValueError('unknown support signal code')
    try:
        millis = max(0, int(round(seconds * 1000))) if seconds is not None else 0
        table = connection.ops.quote_name(SupportSignal._meta.db_table)
        with transaction.atomic():
            with connection.cursor() as cursor:
                previous = None
                if connection.vendor == 'postgresql':
                    cursor.execute("SELECT current_setting('lock_timeout')")
                    previous = cursor.fetchone()[0]
                    cursor.execute("SELECT set_config('lock_timeout', '200ms', true)")
                cursor.execute(
                    f'INSERT INTO {table} (window_start, source, outcome, count, duration_ms_total, duration_ms_max) '
                    'VALUES (%s, %s, %s, 1, %s, %s) '
                    'ON CONFLICT (window_start, source, outcome) DO UPDATE SET '
                    f'count = {table}.count + 1, '
                    f'duration_ms_total = {table}.duration_ms_total + EXCLUDED.duration_ms_total, '
                    f'duration_ms_max = CASE WHEN EXCLUDED.duration_ms_max > {table}.duration_ms_max '
                    f'THEN EXCLUDED.duration_ms_max ELSE {table}.duration_ms_max END',
                    [_minute(now or datetime.now(dt_timezone.utc)), source, outcome, millis, millis])
                if previous is not None:
                    # The setting is transaction-local and outlives the savepoint: give the caller its own back.
                    cursor.execute("SELECT set_config('lock_timeout', %s, true)", [previous])
    except Exception as error:
        logger.warning('support signal outcome=unrecorded error=%s', type(error).__name__)


def snapshot(now=None):
    """Last-60-minute aggregates plus the outbox backlog. Raises DatabaseError when the database is unreachable."""
    now = now or timezone.now()
    since = _minute(now) - timedelta(minutes=WINDOW_MINUTES - 1)
    events = {}
    for row in SupportSignal.objects.filter(window_start__gte=since).values('source', 'outcome').annotate(
            n=Sum('count'), total=Sum('duration_ms_total'), top=Max('duration_ms_max')):
        events[(row['source'], row['outcome'])] = (row['n'], row['total'], row['top'])
    waiting = Outbox.objects.filter(status__in=[Outbox.PENDING, Outbox.SENDING]).aggregate(
        n=Count('pk'), oldest=Min('created_at'))
    pending, oldest = waiting['n'], waiting['oldest']
    age = max(0, int((now - oldest).total_seconds())) if oldest is not None else 0
    return {'events': events, 'pending': pending, 'oldest_pending_age_seconds': age}
