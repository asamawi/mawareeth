"""Shared per-caller admission counters in PostgreSQL (AD-23).

One atomic upsert per call, so it holds across workers and deployment slots. The identifier is stored only
as an HMAC. A store error raises AdmissionUnavailable: callers fail closed.
"""
import hashlib
import hmac
import logging
from collections import namedtuple
from datetime import datetime, timedelta, timezone as dt_timezone

from django.conf import settings
from django.db import DatabaseError, connection, transaction

from metrics.models import RateWindow

logger = logging.getLogger('mawareeth.metrics')

Admission = namedtuple('Admission', ['allowed', 'retry_after_seconds'])


class AdmissionUnavailable(Exception):
    pass


def subject_hash(ident):
    return hmac.new(settings.SECRET_KEY.encode(), str(ident).encode(), hashlib.sha256).hexdigest()


def _window_start(now, window_seconds):
    epoch = int(now.timestamp())
    return datetime.fromtimestamp(epoch - epoch % window_seconds, dt_timezone.utc)


def admit(scope, ident, limit, window_seconds, now=None):
    now = now or datetime.now(dt_timezone.utc)
    start = _window_start(now, window_seconds)
    table = connection.ops.quote_name(RateWindow._meta.db_table)
    try:
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    f'INSERT INTO {table} (scope, subject, window_start, count) VALUES (%s, %s, %s, 1) '
                    'ON CONFLICT (scope, subject, window_start) '
                    f'DO UPDATE SET count = {table}.count + 1 RETURNING count',
                    [scope, subject_hash(ident), start])
                count = cursor.fetchone()[0]
    except DatabaseError as error:
        logger.warning('admission store failed scope=%s error=%s', scope, type(error).__name__)
        raise AdmissionUnavailable() from None
    if count <= limit:
        return Admission(True, 0)
    remaining = (start + timedelta(seconds=window_seconds) - now).total_seconds()
    return Admission(False, max(1, int(remaining + 0.999)))
