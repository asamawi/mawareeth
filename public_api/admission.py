"""The one admission call of the public surface: a free limit for each client address, shared by every endpoint.

The window lives in the shared PostgreSQL table (`metrics.admission`), so it is exact across workers and slots and
survives a deploy. Only an HMAC of the address is stored. An admitted call is counted as `api_call`, an MCP tool call
as `mcp_call`.
"""
from django.conf import settings

from api.throttling import ClientIdent
from metrics import admission
from metrics.record import record

SCOPE = 'public_api'  # one bucket, the MCP server's too
WINDOW_SECONDS = 3600


class OverLimit(Exception):
    """The window is full; `retry_after` is the seconds until it ends."""

    def __init__(self, retry_after):
        super().__init__()
        self.retry_after = retry_after


class Unavailable(Exception):
    """The counter store failed, so nothing may be served."""


def admit(request, locale, event='api_call'):
    """Consume one call for this request's client, once for each external invocation. Raises OverLimit or
    Unavailable. An admitted call is counted as `event`; a failed count is logged by `record` and changes nothing."""
    try:
        result = admission.admit(SCOPE, ClientIdent().get_ident(request), settings.PUBLIC_API_FREE_PER_IP_PER_HOUR,
                                 WINDOW_SECONDS)
    except admission.AdmissionUnavailable:
        raise Unavailable() from None
    if not result.allowed:
        raise OverLimit(result.retry_after_seconds)
    record(event, locale=locale, request=request)
