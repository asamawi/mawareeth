"""The one admission call of the public surface: a quota for each API key and a free limit for each client address,
each shared by every endpoint.

A request with a known key (`public_api.keys`) uses that key's quota and leaves the address's bucket alone; a revoked
key is refused; any other request uses the free limit of its address. The window lives in the shared PostgreSQL table
(`metrics.admission`), so it is exact across workers and slots and survives a deploy. Only an HMAC of the address, or
of the key's hash, is stored there. An admitted call is counted as `api_call`, an MCP tool call as `mcp_call`, and a
calculation answered for a key is billed by `bill`. Each store call waits at most
`PUBLIC_API_STORE_TIMEOUT_MS`.
"""
from django.conf import settings
from django.db import DatabaseError

import i18n
from api.throttling import ClientIdent
from metrics import admission
from metrics.record import record
from public_api import keys

SCOPE = 'public_api'  # the MCP server's too
WINDOW_SECONDS = 3600


class OverLimit(Exception):
    """The window is full; `retry_after` is the seconds until it ends, `quota` the key's limit or None."""

    def __init__(self, retry_after, quota=None):
        super().__init__()
        self.retry_after = retry_after
        self.quota = quota


class Unavailable(Exception):
    """A store this call needs failed, so nothing may be served."""


class KeyRevoked(Exception):
    """The request's key is revoked; `language` is the Locale to say so in."""

    def __init__(self, locale):
        super().__init__()
        self.language = locale if locale in i18n.published_codes() else 'en'


# What `admit` and `bill` raise.
NOT_ADMITTED = (OverLimit, Unavailable, KeyRevoked)


def _key(request):
    secret = keys.from_header(request)
    if secret is None:
        return None
    try:
        return keys.find(secret)
    except DatabaseError:
        raise Unavailable() from None


def admit(request, locale, event='api_call'):
    """Consume one call for this request's key or client, once for each external invocation, and return the key's
    row or None. Raises KeyRevoked (nothing is consumed), OverLimit or Unavailable. An admitted call is counted as
    `event`; a failed count is logged by `record` and changes nothing."""
    key = _key(request)
    if key is None:
        ident, limit = ClientIdent().get_ident(request), settings.PUBLIC_API_FREE_PER_IP_PER_HOUR
    elif key.revoked_at is not None:
        raise KeyRevoked(locale)
    else:
        # 64 hex characters, never an address.
        ident, limit = key.key_hash, key.quota_per_hour
    try:
        result = admission.admit(SCOPE, ident, limit, WINDOW_SECONDS,
                                 timeout_ms=settings.PUBLIC_API_STORE_TIMEOUT_MS)
    except admission.AdmissionUnavailable:
        raise Unavailable() from None
    if not result.allowed:
        raise OverLimit(result.retry_after_seconds, None if key is None else key.quota_per_hour)
    record(event, locale=locale, request=request, timeout_ms=settings.PUBLIC_API_STORE_TIMEOUT_MS)
    return key


def bill(key=None):
    """Add one billable unit for the key `admit` returned, once its calculation is answered; nothing without a key.
    Raises Unavailable, and then the answer must not be sent."""
    if key is None:
        return
    try:
        keys.record_usage(key.pk)
    except DatabaseError:
        raise Unavailable() from None
