"""The public endpoints: bounded, stateless and anonymous.

They have no authentication class and never read the session, so they set no cookie, and their only queries are the
admission counter, the event count (`public_api.admission`), for a request with an API key the key row and, for a
calculation answered for it, its usage counter, and, for a result with a Case link, one prefill token
(`public_api.prefill`). A request is validated first, then admitted, so an invalid one is never counted. A log
line holds the endpoint's fixed name, a fixed outcome code, the status, the latency and, for a calculation, the Heir
count: never the body, the
query, a name, a relationship, an amount or an exception message.
"""
import json
import logging
import time
import traceback
from datetime import datetime, timedelta, timezone as dt_timezone
from pathlib import Path
from types import SimpleNamespace

from django.conf import settings
from django.contrib.auth.decorators import login_not_required
from django.http import Http404, HttpResponse
from django.utils import translation
from django.utils.decorators import method_decorator
from django.utils.translation import gettext
from django.views.decorators.cache import never_cache
from rest_framework.negotiation import DefaultContentNegotiation
from rest_framework.parsers import BaseParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from public_api import admission, lists, prefill
from public_api.calculate import calculate
from public_api.request import DEFAULT_LOCALE, RequestError, parse_request

logger = logging.getLogger('mawareeth.public_api')

MAX_BODY_BYTES = 64 * 1024
# The generated document; `manage.py public_api_openapi` writes it.
DOCUMENT = Path(__file__).with_name('openapi.json')
# The words of the errors DRF raises before the handler, which it would otherwise write in the request's language.
_DETAILS = {'method_not_allowed': 'only {method} is allowed', 'not_acceptable': 'only JSON can be returned',
            'not_found': 'there is nothing here'}


class _Unparsed(BaseParser):
    """DRF must not parse the body: `post` reads it, bounded."""

    media_type = '*/*'

    def parse(self, stream, media_type=None, parser_context=None):
        return {}


def _unique_keys(pairs):
    value = dict(pairs)
    if len(value) != len(pairs):
        raise RequestError('duplicate_key', 'an object repeats a key')
    return value


def _no_constant(_text):
    raise ValueError('not a JSON number')


def _read(request):
    """The decoded JSON body, refused unread when it says it is too large."""
    too_large = RequestError('too_large', f'the body is over {MAX_BODY_BYTES} bytes', status=413)
    try:
        declared = int(request.META.get('CONTENT_LENGTH') or 0)
    except ValueError:
        declared = 0
    if declared > MAX_BODY_BYTES:
        raise too_large
    raw = request.read(MAX_BODY_BYTES + 1)
    if len(raw) > MAX_BODY_BYTES:
        raise too_large
    try:
        return json.loads(raw.decode('utf-8'), object_pairs_hook=_unique_keys, parse_constant=_no_constant)
    except (ValueError, RecursionError):
        raise RequestError('malformed_json', 'the body is not UTF-8 JSON') from None


def _unavailable(error):
    """`(status, outcome, body)` of an unexpected failure, logged without its message or locals: either can hold
    family data."""
    frames = [f'{frame.filename}:{frame.lineno}:{frame.name}' for frame in traceback.extract_tb(error.__traceback__)]
    logger.error('public_api failure type=%s frames=%s', type(error).__name__, ' '.join(frames))
    return 503, 'unavailable', {'error': 'unavailable', 'detail': 'try again later'}


def _not_admitted(error, request):
    """`(status, outcome, body, headers)` for a request that admission did not let through."""
    if isinstance(error, admission.Unavailable):
        return 503, 'admission_unavailable', {'error': 'unavailable', 'detail': 'try again later'}, {}
    if isinstance(error, admission.KeyRevoked):
        with translation.override(error.language):
            detail = gettext('API key revoked.')
        headers = {'WWW-Authenticate': 'Bearer error="invalid_token"', 'Content-Language': error.language}
        return 401, 'key_revoked', {'error': 'key_revoked', 'detail': detail}, headers
    retry_at = datetime.now(dt_timezone.utc) + timedelta(seconds=error.retry_after)
    retry_at = retry_at.strftime('%Y-%m-%dT%H:%M:%SZ')
    url = request.build_absolute_uri('/en/contact/?topic=api_access')
    page = request.build_absolute_uri(f'/en/api/?retry_at={retry_at}')
    if error.quota is None:
        limit = (f'The free limit is {settings.PUBLIC_API_FREE_PER_IP_PER_HOUR} requests an hour for each IP address. '
                 'For an API key with a higher limit')
    else:
        limit = f"This API key's quota is {error.quota} requests an hour. For a higher quota"
    detail = (f'Too many requests; try again after {retry_at}. {limit}, open a Ticket with the topic "API access" at '
              f'{url} and read about the limit and the terms at {page}')
    body = {'error': 'rate_limited', 'detail': detail, 'retry_after': error.retry_after, 'retry_at': retry_at,
            'key_request_url': url, 'api_page_url': page}
    return 429, 'rate_limited', body, {'Retry-After': str(error.retry_after)}


def _error_body(error):
    body = {'error': error.error, 'detail': error.detail}
    if error.candidates is not None:
        body['candidates'] = error.candidates
    return body


@method_decorator([login_not_required, never_cache], name='dispatch')
class PublicView(APIView):
    sessionless = True  # see public_api.middleware
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = []
    parser_classes = [_Unparsed]
    method = 'GET'  # the one this view answers

    def handle_exception(self, exc):
        response = super().handle_exception(exc)  # keeps the status and headers such as Allow
        code = 'not_found' if isinstance(exc, Http404) else getattr(exc, 'default_code', 'error')
        response.data = {'error': code,
                         'detail': _DETAILS.get(code, 'the request was refused').format(method=self.method)}
        response['Content-Language'] = 'en'
        return response


class CalculateView(PublicView):
    method = 'POST'

    def post(self, request):
        started = time.monotonic()
        heirs = language = None
        headers = {}
        admitted = []
        try:
            parsed = parse_request(_read(request._request))
            heirs = parsed.heir_count
            body = calculate(
                parsed, lambda: admitted.append(admission.admit(request._request, parsed.locale)),
                lambda case: prefill.link(case, parsed.locale,
                                          request._request.build_absolute_uri(f'/{parsed.locale}/open/')))
            admission.bill(*admitted)  # a result or a refusal is billed, before it is sent
            status, outcome, language = 200, body['status'], parsed.locale
        except admission.NOT_ADMITTED as error:
            status, outcome, body, headers = _not_admitted(error, request._request)
        except RequestError as error:
            status, outcome = error.status, error.error
            body = _error_body(error)
        except Exception as error:
            status, outcome, body = _unavailable(error)
        logger.info('public_api endpoint=calculate outcome=%s status=%d latency_ms=%d heirs=%s', outcome, status,
                    int((time.monotonic() - started) * 1000), heirs)
        # Errors are in English, whatever language the request's headers ask the rest of the site for.
        return Response(body, status=status, headers={'Content-Language': language or 'en', **headers})


class _AnyFormat(DefaultContentNegotiation):
    """Without DRF's `?format=`: it is an unknown parameter like any other."""

    settings = SimpleNamespace(URL_FORMAT_OVERRIDE=None)


def _locale(query):
    """The `locale` parameter, or None. Any other parameter, or a second `locale`, is an error."""
    extra = sorted(set(query) - {'locale'})
    if extra:
        raise RequestError('unknown_key', f'the query has an unknown parameter: {extra[0][:64]}')
    values = query.getlist('locale')
    if len(values) > 1:
        raise RequestError('invalid_request', 'locale is repeated')
    return values[0] if values else None


def _log(endpoint, outcome, status, started):
    logger.info('public_api endpoint=%s outcome=%s status=%d latency_ms=%d', endpoint, outcome, status,
                int((time.monotonic() - started) * 1000))


class _ListView(PublicView):
    content_negotiation_class = _AnyFormat
    listing = None  # the function of `public_api.lists` this view serves
    endpoint = None  # its name in the log

    def get(self, request):
        started = time.monotonic()
        language = 'en'
        headers = {}
        try:
            locale = _locale(request._request.GET)
            lists.requested_locales(locale)  # an unknown Locale is refused before it could count
            admission.admit(request._request, locale or DEFAULT_LOCALE)  # `all` is counted as an unknown Locale
            body = self.listing(locale)
            status, outcome, language = 200, 'listed', ', '.join(body['locales'])
        except admission.NOT_ADMITTED as error:
            status, outcome, body, headers = _not_admitted(error, request._request)
        except RequestError as error:
            status, outcome, body = error.status, error.error, _error_body(error)
        except Exception as error:
            status, outcome, body = _unavailable(error)
        _log(self.endpoint, outcome, status, started)
        return Response(body, status=status, headers={'Content-Language': language, **headers})


class RelationshipsView(_ListView):
    listing = staticmethod(lists.relationships)
    endpoint = 'relationships'


class BasesView(_ListView):
    listing = staticmethod(lists.bases)
    endpoint = 'bases'


class OpenAPIView(PublicView):
    content_negotiation_class = _AnyFormat

    def get(self, request):
        started = time.monotonic()
        try:
            admission.admit(request._request, DEFAULT_LOCALE)
            response = HttpResponse(DOCUMENT.read_bytes(), content_type='application/json')
            outcome = 'described'
        except admission.NOT_ADMITTED as error:
            status, outcome, body, headers = _not_admitted(error, request._request)
            response = Response(body, status=status, headers=headers)
        except Exception as error:
            status, outcome, body = _unavailable(error)
            response = Response(body, status=status)
        response['Content-Language'] = 'en'
        _log('openapi', outcome, response.status_code, started)
        return response
