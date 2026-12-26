"""The public calculation endpoint: bounded, stateless and anonymous.

It has no authentication class and never reads the session, so it touches no database and sets no cookie. The log
line holds a fixed outcome code, the status, the latency and the Heir count: never the body, a name, a relationship,
an amount or an exception message.
"""
import json
import logging
import time
import traceback

from django.contrib.auth.decorators import login_not_required
from django.http import Http404
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework.parsers import BaseParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from public_api.calculate import calculate
from public_api.request import RequestError, parse_request

logger = logging.getLogger('mawareeth.public_api')

MAX_BODY_BYTES = 64 * 1024
# The words of the errors DRF raises before `post`, which it would otherwise write in the request's language.
_DETAILS = {'method_not_allowed': 'only POST is allowed', 'not_acceptable': 'only JSON can be returned',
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


@method_decorator([login_not_required, never_cache], name='dispatch')
class CalculateView(APIView):
    sessionless = True  # see public_api.middleware
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = []
    parser_classes = [_Unparsed]

    def handle_exception(self, exc):
        response = super().handle_exception(exc)  # keeps the status and headers such as Allow
        code = 'not_found' if isinstance(exc, Http404) else getattr(exc, 'default_code', 'error')
        response.data = {'error': code, 'detail': _DETAILS.get(code, 'the request was refused')}
        response['Content-Language'] = 'en'
        return response

    def post(self, request):
        started = time.monotonic()
        heirs = language = None
        try:
            parsed = parse_request(_read(request._request))
            heirs = parsed.heir_count
            body = calculate(parsed)
            status, outcome, language = 200, body['status'], parsed.locale
        except RequestError as error:
            status, outcome = error.status, error.error
            body = {'error': error.error, 'detail': error.detail}
            if error.candidates is not None:
                body['candidates'] = error.candidates
        except Exception as error:
            # Never the message or locals: either can hold family data.
            frames = [f'{frame.filename}:{frame.lineno}:{frame.name}'
                      for frame in traceback.extract_tb(error.__traceback__)]
            logger.error('public_api failure type=%s frames=%s', type(error).__name__, ' '.join(frames))
            status, outcome, body = 503, 'unavailable', {'error': 'unavailable', 'detail': 'try again later'}
        logger.info('public_api outcome=%s status=%d latency_ms=%d heirs=%s', outcome, status,
                    int((time.monotonic() - started) * 1000), heirs)
        # Errors are in English, whatever language the request's headers ask the rest of the site for.
        return Response(body, status=status, headers={'Content-Language': language or 'en'})
