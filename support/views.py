"""The two Contact endpoints. They sit on the session boundary: anonymous, CSRF-checked, no state kept about the visitor."""
import io
import json
import logging
import time
from datetime import datetime, timedelta, timezone as dt_timezone

from django.conf import settings
from django.db import DatabaseError, IntegrityError, transaction
from django.core.mail import make_msgid
from django.urls import reverse
from django.utils import translation
from django.utils.decorators import method_decorator
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework.parsers import BaseParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from api.permissions import CsrfProtectedWrites
from api.throttling import ClientThrottle
from api.views import ApiView
from i18n import resolve_locale
from metrics.admission import AdmissionUnavailable, admit
from support import forms, outbox, signals, topics
from support.models import Outbox, Ticket, TicketMessage

logger = logging.getLogger('mawareeth.support')

MAX_BODY_BYTES = 64 * 1024
WINDOW_SECONDS = 3600
UNAVAILABLE_RETRY_SECONDS = 30


class _TooLarge(Exception):
    pass


class _UnparsedBody(BaseParser):
    """DRF must not parse this view's body (CSRF enforcement would trigger it): `post` parses it, bounded."""

    media_type = '*/*'

    def parse(self, stream, media_type=None, parser_context=None):
        return {}


class _ClientIdent(ClientThrottle):
    """Only for `get_ident`: the trusted client address, with IPv6 grouped by /64. It throttles nothing."""

    scope = 'support_contact'
    rate = '1/s'


@method_decorator([ensure_csrf_cookie, never_cache], name='dispatch')
class ContactFormView(ApiView):
    permission_classes = [AllowAny]

    def get(self, request):
        locale = resolve_locale(request.query_params.get('locale'))
        with translation.override(locale):
            listing = topics.listing()
        return Response({'topics': listing, 'form_token': forms.issue_form_token(),
                         'limits': {'message_max': settings.SUPPORT_MESSAGE_MAX_CHARS}})


def _email_status(ticket):
    row = Outbox.objects.filter(ticket_message__ticket=ticket, ticket_message__kind=TicketMessage.ACKNOWLEDGEMENT).first()
    return 'sent' if row is not None and row.status == Outbox.SENT else 'pending'


def _answer(ticket, status):
    return Response({'ticket': {'number': ticket.number}, 'email': _email_status(ticket)}, status=status)


def _unavailable():
    response = Response({'error': 'unavailable'}, status=503)
    response['Retry-After'] = str(UNAVAILABLE_RETRY_SECONDS)
    return response


def _compose(ticket, locale):
    """The acknowledgement, rendered once in the submission Locale. It never echoes the visitor's message."""
    with translation.override(locale):
        subject = _('Mawareeth support: your request, Ticket %(number)s') % {'number': ticket.number}
        body = _('Thank you for contacting Mawareeth.\n\nYour Ticket number is %(number)s.\n\n'
                 'You can reply to this email to add to your request.') % {'number': ticket.number}
    return subject, body


class TicketCreateView(ApiView):
    permission_classes = [CsrfProtectedWrites]
    parser_classes = [_UnparsedBody]

    def initial(self, request, *args, **kwargs):
        # The size limit runs before authentication, permissions and CSRF, so nothing parses a large body.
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
        if isinstance(exc, _TooLarge):
            signals.record('contact', 'too_large')
            return Response({'error': 'too_large'}, status=413)
        return super().handle_exception(exc)

    def post(self, request):
        started = time.monotonic()
        try:
            response, outcome = self._submit(request)
        except Exception:
            signals.record('contact', 'unavailable', time.monotonic() - started)
            raise
        signals.record('contact', outcome, time.monotonic() - started)
        return response

    def _submit(self, request):
        try:
            data = json.loads(request._request._body.decode('utf-8'))
        except (ValueError, UnicodeDecodeError):
            data = None
        if not isinstance(data, dict):
            return Response({'error': 'invalid', 'fields': {}}, status=400), 'invalid'
        cleaned, errors = forms.validate(data)
        if errors:
            return Response({'error': 'invalid', 'fields': errors}, status=400), 'invalid'
        honeypot = data.get('website')
        if (honeypot not in (None, '')) or not forms.form_token_ok(data.get('form_token')):
            logger.info('support submission outcome=rejected')
            return Response({'error': 'rejected'}, status=400), 'rejected'
        try:
            existing = Ticket.objects.filter(idempotency_key=cleaned['idempotency_key']).first()
        except DatabaseError as error:
            logger.warning('support submission outcome=unavailable error=%s', type(error).__name__)
            return _unavailable(), 'unavailable'
        if existing is not None:
            return _answer(existing, 200), 'replayed'
        limit = settings.SUPPORT_CONTACT_PER_IP_PER_HOUR
        try:
            admission = admit('contact', _ClientIdent().get_ident(request), limit, WINDOW_SECONDS)
        except AdmissionUnavailable:
            return _unavailable(), 'unavailable'
        if not admission.allowed:
            retry_at = datetime.now(dt_timezone.utc) + timedelta(seconds=admission.retry_after_seconds)
            response = Response({'error': 'rate_limited', 'retry_after': admission.retry_after_seconds,
                                 'retry_at': retry_at.strftime('%Y-%m-%dT%H:%M:%SZ')}, status=429)
            response['Retry-After'] = str(admission.retry_after_seconds)
            logger.info('support submission outcome=rate_limited')
            return response, 'rate_limited'
        try:
            with transaction.atomic():
                ticket = Ticket.objects.create(
                    topic=cleaned['topic'], email=cleaned['email'], locale=cleaned['locale'],
                    case_link=cleaned['case_link'], idempotency_key=cleaned['idempotency_key'])
                TicketMessage.objects.create(ticket=ticket, kind=TicketMessage.VISITOR, body=cleaned['message'])
                subject, body = _compose(ticket, cleaned['locale'])
                acknowledgement = TicketMessage.objects.create(
                    ticket=ticket, kind=TicketMessage.ACKNOWLEDGEMENT, body=body)
                row = Outbox.objects.create(
                    ticket_message=acknowledgement, to=ticket.email,
                    reply_to=f't-{ticket.reply_token}@{settings.SUPPORT_REPLY_DOMAIN}',
                    subject=subject, body=body, message_id=make_msgid(domain=settings.SUPPORT_REPLY_DOMAIN))
                transaction.on_commit(lambda: outbox.deliver(row.pk))
                from support.replies import queue_staff_notice  # late import: replies imports views
                queue_staff_notice(ticket, 'new', request.build_absolute_uri(
                    reverse('admin:support_ticket_change', args=[ticket.number])))
        except IntegrityError:
            # A concurrent request with the same key committed first: answer with its Ticket.
            winner = Ticket.objects.filter(idempotency_key=cleaned['idempotency_key']).first()
            if winner is None:
                raise
            return _answer(winner, 200), 'replayed'
        logger.info('support submission outcome=created ticket=%s outbox=%s', ticket.number, row.pk)
        return _answer(ticket, 201), 'created'
