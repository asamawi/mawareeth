"""The one place a product count is written: `record()`.

A count is written after the surrounding transaction commits, inside its own savepoint, so a
rolled-back action never counts and a failed write never changes the user's response.
"""
import logging
import re
import uuid
from datetime import datetime, timezone as dt_timezone

from django.conf import settings
from django.db import DatabaseError, connection, transaction

from metrics.admission import bounded
from metrics.countries import ISO_COUNTRIES, UNKNOWN
from metrics.events import BASIS_KINDS, DEDUP_CASE, DEDUP_CASE_LOCALE, DEDUP_NONE, EVENTS, WIRED
from metrics.models import CaseMarker, DailyCount

logger = logging.getLogger('mawareeth.metrics')

COUNTRY_HEADER = 'HTTP_X_MAWAREETH_COUNTRY'
STARTED = 'started'
_BASIS_ID_RE = re.compile(r'^[a-z0-9_-]{1,40}$')


def country_of(request):
    """The upper-case ISO country Caddy vouched for, else 'unknown'."""
    value = request.META.get(COUNTRY_HEADER, '')
    return value if isinstance(value, str) and value in ISO_COUNTRIES else UNKNOWN


def counted(request):
    """Whether this request's events count. Always, outside the deploy capacity check: while it runs it
    patches this for its own requests only (api/capacity.py), so its synthetic Cases never count."""
    return True


def locale_of(locale):
    return locale if isinstance(locale, str) and locale in dict(settings.LANGUAGES) else UNKNOWN


def _marker_name(event, locale):
    scope = EVENTS[event]['dedup']
    if event == 'case_started':
        return STARTED
    if scope == DEDUP_CASE:
        return 'first_preview'
    if scope == DEDUP_CASE_LOCALE:
        return f'locale:{locale}'
    return None


def _today():
    return datetime.now(dt_timezone.utc).date()


def _upsert(day, event, locale, country, basis_kind, basis_id):
    table = connection.ops.quote_name(DailyCount._meta.db_table)
    with connection.cursor() as cursor:
        cursor.execute(
            f'INSERT INTO {table} (day, event, locale, country, basis_kind, basis_id, count) '
            'VALUES (%s, %s, %s, %s, %s, %s, 1) '
            'ON CONFLICT (day, event, locale, country, basis_kind, basis_id) '
            f'DO UPDATE SET count = {table}.count + 1',
            [day, event, locale, country, basis_kind, basis_id])


def _insert_marker(case_uuid, marker):
    """True when this call inserted the marker (so it is the first)."""
    table = connection.ops.quote_name(CaseMarker._meta.db_table)
    value = CaseMarker._meta.get_field('case_id').get_db_prep_value(case_uuid, connection)
    with connection.cursor() as cursor:
        cursor.execute(
            f'INSERT INTO {table} (case_id, marker, created_on) VALUES (%s, %s, %s) '
            'ON CONFLICT (case_id, marker) DO NOTHING',
            [value, marker, _today()])
        return cursor.rowcount == 1


def _write(event, locale, country, basis_kind, basis_id, case_uuid, marker, timeout_ms=None):
    try:
        with bounded(timeout_ms):
            if marker is not None:
                if marker != STARTED and not CaseMarker.objects.filter(case_id=case_uuid, marker=STARTED).exists():
                    return
                if not _insert_marker(case_uuid, marker):
                    return
            _upsert(_today(), event, locale, country, basis_kind, basis_id)
    except DatabaseError as error:
        logger.warning('metrics write failed event=%s error=%s', event, type(error).__name__)


def record(event, *, locale, request, basis_kind='', basis_id='', case_id=None, timeout_ms=None):
    """Count one occurrence of a wired event once the surrounding transaction commits.

    `case_id` (the Case's hex id) is used only for the once-per-Case marker and is never stored in
    an aggregate row or logged. `timeout_ms` bounds the write (`metrics.admission.bounded`).
    """
    entry = EVENTS.get(event)
    if entry is None or entry['status'] != WIRED:
        raise ValueError(f'{event!r} is not a wired event.')
    if 'basis_kind' in entry['dimensions']:
        if basis_kind not in BASIS_KINDS:
            raise ValueError('Invalid basis dimensions.')
        if basis_kind == 'compare':
            valid = basis_id == ''
        else:
            valid = isinstance(basis_id, str) and _BASIS_ID_RE.fullmatch(basis_id) is not None
        if not valid:
            raise ValueError('Invalid basis dimensions.')
    elif basis_kind or basis_id:
        raise ValueError(f'{event!r} has no basis dimensions.')
    if not counted(request):
        return
    locale = locale_of(locale)
    country = country_of(request)
    marker = None
    case_uuid = None
    if entry['dedup'] != DEDUP_NONE:
        if not isinstance(case_id, str):
            raise ValueError(f'{event!r} needs a case_id for its dedup marker.')
        try:
            case_uuid = uuid.UUID(case_id)
        except ValueError:
            # Not a Case this app started (its ids are uuid hex): it can never pass the started marker.
            return
        marker = _marker_name(event, locale)
    transaction.on_commit(
        lambda: _write(event, locale, country, basis_kind, basis_id, case_uuid, marker, timeout_ms))
