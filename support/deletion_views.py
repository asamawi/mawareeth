"""The deletion-link confirmation endpoint. A valid, unexpired token deletes its Ticket; every other case is the same 404."""
import json
import logging

from django.db import DatabaseError
from rest_framework.response import Response

from api.permissions import CsrfProtectedWrites
from api.throttling import SupportDeletionThrottle
from api.views import ApiView
from support import deletion, signals
from support.views import UNAVAILABLE_RETRY_SECONDS, _UnparsedBody

logger = logging.getLogger('mawareeth.support')

MAX_BODY_BYTES = 1024


def _invalid():
    return Response({'error': 'invalid'}, status=404)


class DeletionConfirmView(ApiView):
    permission_classes = [CsrfProtectedWrites]
    throttle_classes = [SupportDeletionThrottle]
    parser_classes = [_UnparsedBody]

    def post(self, request):
        response, outcome = self._confirm(request)
        signals.record('deletion', outcome)
        return response

    def _confirm(self, request):
        raw = request._request.read(MAX_BODY_BYTES + 1)
        if len(raw) > MAX_BODY_BYTES:
            return _invalid(), 'invalid'
        try:
            data = json.loads(raw.decode('utf-8'))
        except (ValueError, UnicodeDecodeError):
            return _invalid(), 'invalid'
        token = data.get('token') if isinstance(data, dict) else None
        try:
            deleted = deletion.confirm_link(token)
        except DatabaseError as error:
            logger.warning('support deletion outcome=unavailable error=%s', type(error).__name__)
            response = Response({'error': 'unavailable'}, status=503)
            response['Retry-After'] = str(UNAVAILABLE_RETRY_SECONDS)
            return response, 'unavailable'
        return (Response({'deleted': True}), 'deleted') if deleted else (_invalid(), 'invalid')
