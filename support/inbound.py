"""The Brevo inbound-parsing webhook: a visitor's email reply lands in the Ticket named by its reply token.

The path secret is the only authentication. The Ticket is chosen from the Recipients token alone, never from the
subject, threading headers or sender. Each email is stored once, keyed by its MessageId, and acknowledged (200)
only after it has committed. Logs carry fixed outcome codes only: never a body, address, token, MessageId or secret.
"""
import hashlib
import hmac
import io
import json
import logging
import re
import string
from email.utils import parseaddr

from django.conf import settings
from django.core.exceptions import SuspiciousOperation
from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils.html import strip_tags
from rest_framework.exceptions import MethodNotAllowed
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from api.views import ApiView
from support import signals
from support.models import Ticket, TicketMessage
from support.replies import queue_attachment_notice, queue_staff_notice
from support.views import UNAVAILABLE_RETRY_SECONDS, _TooLarge, _UnparsedBody

logger = logging.getLogger('mawareeth.support')

MAX_BODY_BYTES = 2 * 1024 * 1024
MAX_MESSAGE_ID_CHARS = 998
MAX_RECIPIENTS = 50
MAX_BODY_CHARS = 20000

STORED, DUPLICATE, REJECTED = 'stored', 'duplicate', 'rejected'


class Rejected(Exception):
    """An item that can never be stored: dropped with a fixed reason code."""

    def __init__(self, reason):
        super().__init__(reason)
        self.reason = reason


class _NotFound(Exception):
    pass


class _Invalid(Exception):
    pass


def _clean_text(value):
    """Text PostgreSQL and UTF-8 accept: no NUL characters, no lone surrogates."""
    return value.replace('\x00', '').encode('utf-8', 'replace').decode('utf-8')


def normalize_message_id(value):
    if not isinstance(value, str):
        raise Rejected('missing_message_id')
    normalized = value.strip(string.whitespace + '<>')
    if not normalized or len(normalized) > MAX_MESSAGE_ID_CHARS:
        raise Rejected('missing_message_id')
    return normalized


def inbound_key(message_id):
    return hashlib.sha256(message_id.encode('utf-8', 'surrogatepass')).hexdigest()


def reply_tokens(recipients, domain):
    """The distinct reply tokens named by the Recipients list (pure)."""
    if not isinstance(recipients, list) or len(recipients) > MAX_RECIPIENTS \
            or not all(isinstance(entry, str) for entry in recipients):
        raise Rejected('invalid_recipients')
    pattern = re.compile(r't-([0-9a-f]{32})@' + re.escape(domain.lower()))
    tokens = set()
    for entry in recipients:
        match = pattern.fullmatch(parseaddr(entry)[1].lower())
        if match:
            tokens.add(match.group(1))
    if not tokens:
        raise Rejected('unknown_recipient')
    if len(tokens) > 1:
        raise Rejected('ambiguous_recipient')
    return tokens.pop()


def _usable(value):
    """Cleaned, stripped text of a string candidate, or '' when it has none."""
    return _clean_text(value).strip() if isinstance(value, str) else ''


def extract_body(item):
    for value in (item.get('ExtractedMarkdownMessage'), item.get('RawTextBody')):
        text = _usable(value)
        if text:
            return text[:MAX_BODY_CHARS]
    html = item.get('RawHtmlBody')
    if isinstance(html, str):
        try:
            text = _usable(strip_tags(html))
        except SuspiciousOperation:
            text = ''
        return text[:MAX_BODY_CHARS]
    return ''


def parse_item(item, domain):
    """Validate one Brevo item. Returns (token, key, body, has_attachments) or raises Rejected."""
    if not isinstance(item, dict):
        raise Rejected('invalid_item')
    key = inbound_key(normalize_message_id(item.get('MessageId')))
    token = reply_tokens(item.get('Recipients'), domain)
    attachments = item.get('Attachments')
    return token, key, extract_body(item), isinstance(attachments, list) and bool(attachments)


def store_item(token, key, body, has_attachments, admin_url):
    """Store one parsed item atomically. Returns (outcome, reason, ticket number or None)."""
    with transaction.atomic():
        ticket = Ticket.objects.select_for_update().filter(reply_token=token).first()
        if ticket is None:
            return REJECTED, 'unknown_recipient', None
        try:
            with transaction.atomic():
                TicketMessage.objects.create(
                    ticket=ticket, kind=TicketMessage.VISITOR_EMAIL, body=body, inbound_key=key)
        except IntegrityError:
            return DUPLICATE, 'duplicate', ticket.number
        reopened = ticket.state == Ticket.CLOSED
        if reopened:
            Ticket.objects.filter(pk=ticket.pk).update(state=Ticket.OPEN, closed_at=None)
        if has_attachments:
            queue_attachment_notice(ticket)
        queue_staff_notice(ticket, 'reply_reopened' if reopened else 'reply',
                           admin_url(ticket.number))
        return STORED, 'ok', ticket.number


def _log(outcome, reason, number):
    signals.record('inbound_item', 'dropped' if outcome == REJECTED else outcome)
    logger.info('support inbound outcome=%s reason=%s ticket=%s', outcome, reason, number if number else '-')


def secret_ok(candidate):
    """Constant-time against every configured secret, with no early exit."""
    given = str(candidate).encode('utf-8', 'replace')
    matched = False
    for secret in settings.SUPPORT_INBOUND_SECRETS:
        matched |= hmac.compare_digest(given, secret.encode('utf-8'))
    return matched


class InboundEmailView(ApiView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = []
    parser_classes = [_UnparsedBody]
    http_method_names = ['post']

    def perform_content_negotiation(self, request, force=False):
        renderer = self.get_renderers()[0]
        return renderer, renderer.media_type

    def initial(self, request, *args, **kwargs):
        # Authentication first: nothing is read or queried before the path secret is proven.
        if not secret_ok(kwargs.get('secret', '')):
            raise _NotFound()
        if request.method != 'POST':
            raise MethodNotAllowed(request.method)
        http = request._request
        try:
            declared = int(http.META.get('CONTENT_LENGTH') or 0)
        except ValueError:
            declared = 0
        if declared > MAX_BODY_BYTES:
            raise _TooLarge()
        raw = http.read(MAX_BODY_BYTES + 1)
        if len(raw) > MAX_BODY_BYTES:
            raise _TooLarge()
        http._body = raw
        http._stream = io.BytesIO(raw)
        super().initial(request, *args, **kwargs)

    def handle_exception(self, exc):
        if isinstance(exc, _NotFound):
            signals.record('inbound', 'not_found')
            return Response({'error': 'not_found'}, status=404)
        if isinstance(exc, _TooLarge):
            signals.record('inbound', 'too_large')
            return Response({'error': 'too_large'}, status=413)
        if isinstance(exc, _Invalid):
            signals.record('inbound', 'invalid')
            return Response({'error': 'invalid'}, status=400)
        if isinstance(exc, MethodNotAllowed):
            return super().handle_exception(exc)
        signals.record('inbound', 'unavailable')
        logger.warning('support inbound outcome=unavailable error=%s', type(exc).__name__)
        response = Response({'error': 'unavailable'}, status=503)
        response['Retry-After'] = str(UNAVAILABLE_RETRY_SECONDS)
        return response

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        # The path holds the secret: django.request must never log it.
        response._has_been_logged = True
        return response

    def post(self, request, secret):
        try:
            data = json.loads(request._request._body.decode('utf-8'))
        except (ValueError, UnicodeDecodeError, RecursionError):
            raise _Invalid()
        items = data.get('items') if isinstance(data, dict) else None
        if not isinstance(items, list) or not items or not all(isinstance(i, dict) for i in items):
            raise _Invalid()
        for item in items:
            try:
                parsed = parse_item(item, settings.SUPPORT_REPLY_DOMAIN)
            except Rejected as dropped:
                _log(REJECTED, dropped.reason, None)
                continue
            outcome, reason, number = store_item(*parsed, admin_url=lambda number: request.build_absolute_uri(
                reverse('admin:support_ticket_change', args=[number])))
            _log(outcome, reason, number)
        signals.record('inbound', 'accepted')
        return Response({})
