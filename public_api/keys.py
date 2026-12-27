"""API keys: their format, the lookup, the monthly usage, revocation and its replay after a restore.

A key is `mwr_` and 256 random bits, and only its SHA-256 is stored, so a lost key cannot be recovered. Nothing here
logs a key or a hash. A revocation is final, and its time is kept to the second so that an export holds it exactly.
"""
import hashlib
import re
import secrets
from datetime import datetime, timezone as dt_timezone

from django.conf import settings
from django.db import connection, transaction
from django.db.models import Sum
from django.utils import timezone

from metrics.admission import bounded
from public_api.models import ApiKey, UsageCounter

PREFIX = 'mwr_'
TOKEN_BYTES = 32
_KEY = re.compile(r'mwr_[A-Za-z0-9_-]{43}')
TIME_FORMAT = '%Y-%m-%dT%H:%M:%SZ'
_LINE = re.compile(r'([0-9a-f]{64})\t([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z)')
# What a key restored from the revocation export is called: the backup did not hold its name.
RESTORED_NAME = 'Restored revocation'


class MalformedLine(ValueError):
    pass


def holds_key(text):
    """Whether `text` has anything shaped like a key in it: such text is refused wherever it would be stored or sent."""
    return _KEY.search(text or '') is not None


def digest(secret):
    return hashlib.sha256(secret.encode('ascii')).hexdigest()


def from_header(request):
    """The key in `Authorization: Bearer <key>`, or None for no header, another scheme or another shape."""
    parts = request.headers.get('Authorization', '').split()
    if len(parts) != 2 or parts[0].lower() != 'bearer' or not _KEY.fullmatch(parts[1]):
        return None
    return parts[1]


def find(secret):
    """The row of a key, revoked or not, or None for one that is not known. Never cached."""
    with bounded(settings.PUBLIC_API_STORE_TIMEOUT_MS):
        return ApiKey.objects.filter(key_hash=digest(secret)).first()


def issue(name, contact_reference, quota_per_hour):
    """Create a key and return `(row, secret)`. This is the only time the secret exists here."""
    secret = PREFIX + secrets.token_urlsafe(TOKEN_BYTES)
    row = ApiKey.objects.create(name=name, contact_reference=contact_reference, key_hash=digest(secret),
                                quota_per_hour=quota_per_hour)
    return row, secret


def revoke(pk):
    """Revoke a key; False when it already was, whose time is left as it is."""
    now = timezone.now().replace(microsecond=0)
    return ApiKey.objects.filter(pk=pk, revoked_at__isnull=True).update(revoked_at=now) == 1


# ---- usage -----------------------------------------------------------------------------------------------------------

def _month(moment):
    return moment.astimezone(dt_timezone.utc).date().replace(day=1)


def record_usage(key_id, now=None):
    """Add one unit to the key's current UTC month, in one atomic upsert."""
    table = connection.ops.quote_name(UsageCounter._meta.db_table)
    with bounded(settings.PUBLIC_API_STORE_TIMEOUT_MS):
        with connection.cursor() as cursor:
            cursor.execute(
                f'INSERT INTO {table} (api_key_id, month, count) VALUES (%s, %s, 1) '
                f'ON CONFLICT (api_key_id, month) DO UPDATE SET count = {table}.count + 1',
                [key_id, _month(now or timezone.now())])


def usage(key=None):
    """`(key id, name, 'YYYY-MM', requests)` for one key, or for every key, by key and month."""
    rows = UsageCounter.objects.all() if key is None else UsageCounter.objects.filter(api_key=key)
    found = rows.values_list('api_key_id', 'api_key__name', 'month').annotate(requests=Sum('count'))
    return [(key_id, name, month.strftime('%Y-%m'), requests)
            for key_id, name, month, requests in found.order_by('api_key_id', 'month')]


def purge_usage(now=None):
    """Delete the months that ended more than the retention period ago; the number of rows deleted."""
    month = _month(now or timezone.now())
    index = month.year * 12 + month.month - 1 - settings.PUBLIC_API_USAGE_RETENTION_MONTHS
    cutoff = month.replace(year=index // 12, month=index % 12 + 1)
    return UsageCounter.objects.filter(month__lt=cutoff).delete()[0]


# ---- export and replay of revocations --------------------------------------------------------------------------------

def export_lines():
    for key_hash, at in ApiKey.objects.filter(revoked_at__isnull=False).order_by('pk').values_list(
            'key_hash', 'revoked_at').iterator():
        yield f'{key_hash}\t{at.astimezone(dt_timezone.utc).strftime(TIME_FORMAT)}'


def parse_lines(lines):
    """Validate every line before anything is changed. Raises MalformedLine naming only the line number."""
    entries = []
    for index, line in enumerate(lines, start=1):
        match = _LINE.fullmatch(line)
        try:
            if match is None:
                raise ValueError
            at = datetime.strptime(match[2], TIME_FORMAT).replace(tzinfo=dt_timezone.utc)
        except ValueError:
            raise MalformedLine(f'malformed line {index}') from None
        entries.append((match[1], at))
    return entries


def replay(lines):
    """Apply an export: `(entries, revoked, created)`. A key the database holds as active is revoked at the listed
    time, one it does not hold is stored as revoked, and a revocation that is there is left alone."""
    entries = parse_lines(lines)
    revoked = created = 0
    with transaction.atomic():
        for key_hash, at in entries:
            row, new = ApiKey.objects.get_or_create(
                key_hash=key_hash, defaults={'name': RESTORED_NAME, 'contact_reference': '', 'quota_per_hour': 1,
                                             'created_at': at, 'revoked_at': at})
            if new:
                created += 1
            else:
                revoked += ApiKey.objects.filter(pk=row.pk, revoked_at__isnull=True).update(revoked_at=at)
    return len(entries), revoked, created
