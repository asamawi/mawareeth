"""Prefilled Interview links: issue, check, claim and purge.

The token is 256 random bits and only its SHA-256 is stored. What is stored behind it is the family and Basis with
no name and with every person id replaced, because an id the client sent can itself be a name. Nothing here logs a
token, a hash or family data.
"""
import hashlib
import logging
import re
import secrets
from datetime import timedelta, timezone as dt_timezone

from django.conf import settings
from django.db import connection
from django.utils import timezone

from api import anonymous_case
from api.snapshots import encode_v2, ensure_writable
from metrics.admission import bounded
from public_api.models import PrefillToken

logger = logging.getLogger('mawareeth.public_api')

LIFETIME = timedelta(days=7)
TOKEN_BYTES = 32
_TOKEN = re.compile(r'[A-Za-z0-9_-]{43}')


class Unusable(Exception):
    """The link cannot be used; `code` is `unknown`, `expired` or `used`."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


def _anonymous(case):
    """A copy of a calculated case with no name and with new person ids, numbered in family order."""
    ids = {}

    def new(person):
        return ids.setdefault(person, f'p{len(ids) + 1}')

    def row(item, order):
        if item.get('same_as'):
            person = new(item['same_as'])
            return {**item, 'id': f'{person}~{order}', 'same_as': person, 'name': None}
        return {**item, 'id': new(item['id']), 'name': None}

    heirs = [row(item, 1) for item in case['heirs']]
    died_before = [row(item, 1) for item in case['died_before']]
    deaths = [{**death, 'heir_id': new(death['heir_id']), 'heirs': [row(item, death['order']) for item in death['heirs']]}
              for death in case['deaths']]

    def end(person):
        return person if person in (None, 'root') else ids[person]

    return {**case, 'heirs': heirs, 'died_before': died_before, 'deaths': deaths,
            'edges': [{**edge, 'from': end(edge['from']), 'to': end(edge['to'])} for edge in case['edges']],
            'answers': [{**answer, 'person': end(answer['person'])} for answer in case['answers']],
            'offsets': [{**offset, 'person': ids[offset['person']]} for offset in case['offsets']]}


def issue(case, locale):
    """Store a calculated case (`public_api.calculate`) and return `(token, expires_at)`."""
    value = _anonymous(case)
    ensure_writable(value)  # a family the session writer refuses could never be opened: no link
    snapshot = encode_v2(anonymous_case.export_snapshot(value), currency=value['currency'])
    token = secrets.token_urlsafe(TOKEN_BYTES)
    now = timezone.now()
    with bounded(settings.PUBLIC_API_STORE_TIMEOUT_MS):
        PrefillToken.objects.create(token_hash=_digest(token), family_and_basis=snapshot, locale=locale,
                                    created_at=now, expires_at=now + LIFETIME)
    return token, now + LIFETIME


def stamp(moment):
    return moment.astimezone(dt_timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def link(case, locale, page_url):
    """The `case_link` of a result, or None when the token could not be stored: the result is still answered."""
    try:
        token, expires_at = issue(case, locale)
    except Exception as error:
        # The type only: a message or a traceback can hold family data.
        logger.warning('prefill token not stored type=%s', type(error).__name__)
        return None
    return {'url': f'{page_url}#{token}', 'expires_at': stamp(expires_at)}


def _digest(token):
    return hashlib.sha256(token.encode('ascii')).hexdigest()


def limit_lock_wait():
    """Bound the lock waits of the surrounding transaction. A canceled statement holds the token's hash, so where the
    role may set it (a superuser), PostgreSQL is also told not to write its text to its log (as `metrics.admission.bounded`)."""
    if connection.vendor == 'postgresql':
        with connection.cursor() as cursor:
            cursor.execute(
                "SET LOCAL lock_timeout = %s; SELECT set_config('log_min_error_statement', 'panic', true) "
                "WHERE current_setting('is_superuser') = 'on'", [int(settings.CASE_LOCK_TIMEOUT_MS)])


def claim(token):
    """The row of a usable token, locked until the surrounding transaction ends, or Unusable. Nothing is consumed."""
    if not isinstance(token, str) or not _TOKEN.fullmatch(token):
        raise Unusable('unknown')
    row = PrefillToken.objects.select_for_update().filter(token_hash=_digest(token)).first()
    if row is None:
        raise Unusable('unknown')
    if row.expires_at <= timezone.now():
        raise Unusable('expired')
    if row.redeemed_at is not None:
        raise Unusable('used')
    return row


def mark_opened(row):
    """True the first time for a link, so that it is counted once."""
    return PrefillToken.objects.filter(pk=row.pk, opened_at__isnull=True).update(opened_at=timezone.now()) == 1


def consume(row):
    """Spend a claimed token and delete its payload. The row stays until it expires, to answer `used`."""
    now = timezone.now()
    row.family_and_basis = None
    row.redeemed_at = now
    row.opened_at = row.opened_at or now
    row.save(update_fields=['family_and_basis', 'redeemed_at', 'opened_at'])


def expired():
    return PrefillToken.objects.filter(expires_at__lte=timezone.now())


def purge():
    """Delete the tokens at or past their expiry; the number deleted."""
    return expired().delete()[0]
