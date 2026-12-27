"""The one path that deletes a Ticket, and the retention, link-confirmation, export and replay built on it.

A deletion writes an opaque ledger row (sha256 of the reply token, the Ticket number, a reason and times: no email,
body, topic or locale) and then deletes the Ticket, which cascades to its messages and outbox rows. The ledger lets a
restore from backup delete the same Tickets again. Logs carry the outcome code, reason and Ticket number only.
"""
import calendar
import hashlib
import logging
import re
import secrets
import time
from datetime import datetime, timedelta, timezone as dt_timezone

from django.conf import settings
from django.db import connection, transaction
from django.utils import timezone

from metrics.models import RateWindow
from public_api.admission import SCOPE as PUBLIC_API_SCOPE
from support.models import Outbox, SupportSignal, Ticket, TicketDeletion

logger = logging.getLogger('mawareeth.support')

LINE_RE = re.compile(
    r'^(?P<hash>[0-9a-f]{64})\t(?P<number>[1-9][0-9]{0,18})\t(?P<reason>retention|request)\t'
    r'(?P<at>[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z)$')
TOKEN_RE = re.compile(r'[A-Za-z0-9_-]{1,200}')
MAX_NUMBER = 2 ** 63 - 1
TIME_FORMAT = '%Y-%m-%dT%H:%M:%SZ'
SIGNAL_DAYS = 2


class MalformedLine(ValueError):
    pass


def sha256_hex(value):
    return hashlib.sha256(value.encode('utf-8')).hexdigest()


def months_before(now, months):
    """The same moment `months` calendar months earlier; a day that does not exist there becomes its last day."""
    index = now.year * 12 + (now.month - 1) - months
    year, month = divmod(index, 12)
    month += 1
    day = min(now.day, calendar.monthrange(year, month)[1])
    return now.replace(year=year, month=month, day=day)


def delete_ticket(pk, reason, requested_at=None, recheck=None):
    """Delete one Ticket and everything that cascades from it, in one transaction.

    Returns False when the Ticket is gone, or when `recheck(ticket)` (run under the row lock) says it must stay.
    """
    with transaction.atomic():
        ticket = Ticket.objects.select_for_update().filter(pk=pk).first()
        if ticket is None or (recheck is not None and not recheck(ticket)):
            return False
        TicketDeletion.objects.get_or_create(
            token_hash=sha256_hex(ticket.reply_token),
            defaults={'number': ticket.number, 'reason': reason, 'requested_at': requested_at,
                      'deleted_at': timezone.now()})
        number = ticket.number
        ticket.delete()
    logger.info('support deletion outcome=deleted reason=%s ticket=%s', reason, number)
    return True


def _due(ticket, cutoff):
    return ticket.state == Ticket.CLOSED and ticket.closed_at is not None and ticket.closed_at <= cutoff


def purge(limit=500, deadline=None, now=None):
    """The scheduled cleanup. Returns counts of tickets, payloads, windows, ledger and links."""
    now = now or timezone.now()
    cutoff = months_before(now, settings.SUPPORT_CLOSED_TICKET_RETENTION_MONTHS)
    tickets = 0
    due = Ticket.objects.filter(state=Ticket.CLOSED, closed_at__lte=cutoff).order_by('closed_at', 'pk')
    for pk in list(due.values_list('pk', flat=True)[:limit]):
        if deadline is not None and time.monotonic() >= deadline:
            break
        if delete_ticket(pk, TicketDeletion.RETENTION, recheck=lambda t: _due(t, cutoff)):
            tickets += 1
    payloads = Outbox.objects.filter(
        status=Outbox.SENT, sent_at__lte=now - timedelta(days=settings.SUPPORT_SENT_PAYLOAD_DAYS)
    ).exclude(body='').update(body='')
    windows = RateWindow.objects.filter(
        scope__in=('contact', PUBLIC_API_SCOPE),  # both windows are one hour long
        window_start__lt=now - timedelta(hours=settings.SUPPORT_CONTACT_WINDOW_HOURS)
    ).delete()[0]
    ledger = TicketDeletion.objects.filter(
        deleted_at__lt=now - timedelta(days=settings.SUPPORT_DELETION_LEDGER_DAYS)).delete()[0]
    links = Ticket.objects.filter(
        deletion_request=Ticket.LINK_SENT, deletion_link_expires_at__lte=now
    ).update(deletion_request=Ticket.UNVERIFIED, deletion_token_hash=None)
    stale = SupportSignal.objects.filter(window_start__lt=now - timedelta(days=SIGNAL_DAYS)).delete()[0]
    return {'tickets': tickets, 'payloads': payloads, 'windows': windows, 'ledger': ledger, 'links': links,
            'signals': stale}


# ---- deletion requests -------------------------------------------------------------------------------------------

def record_unverified(pk):
    """Note a request that has not been verified. Nothing is deleted. The first request time is kept."""
    with transaction.atomic():
        ticket = Ticket.objects.select_for_update().filter(pk=pk).first()
        if ticket is None:
            return False
        ticket.deletion_request = Ticket.UNVERIFIED
        ticket.deletion_requested_at = ticket.deletion_requested_at or timezone.now()
        ticket.deletion_token_hash = None
        ticket.deletion_link_expires_at = None
        ticket.save(update_fields=['deletion_request', 'deletion_requested_at', 'deletion_token_hash',
                                   'deletion_link_expires_at'])
    return True


def issue_link(pk, base_url):
    """Email the Ticket's address a confirmation link. Only the token's hash is stored on the Ticket, and the stored
    message shows [link]: the raw token lives in the outbox body until it is cleared after delivery."""
    from support.replies import queue_deletion_link  # late import: replies pulls in views

    with transaction.atomic():
        ticket = Ticket.objects.select_for_update().filter(pk=pk).first()
        if ticket is None:
            return False
        now = timezone.now()
        token = secrets.token_urlsafe(32)
        ticket.deletion_request = Ticket.LINK_SENT
        ticket.deletion_requested_at = ticket.deletion_requested_at or now
        ticket.deletion_token_hash = sha256_hex(token)
        ticket.deletion_link_expires_at = now + timedelta(days=settings.SUPPORT_DELETION_LINK_DAYS)
        ticket.save(update_fields=['deletion_request', 'deletion_requested_at', 'deletion_token_hash',
                                   'deletion_link_expires_at'])
        queue_deletion_link(ticket, base_url + '#' + token)
    return True


def confirm_link(token):
    """Delete the Ticket whose live confirmation link this token is. False for every other case."""
    if not isinstance(token, str) or TOKEN_RE.fullmatch(token) is None:
        return False
    ticket = Ticket.objects.filter(
        deletion_token_hash=sha256_hex(token), deletion_request=Ticket.LINK_SENT,
        deletion_link_expires_at__gt=timezone.now()).first()
    if ticket is None:
        return False
    return delete_ticket(
        ticket.pk, TicketDeletion.REQUEST, requested_at=ticket.deletion_requested_at,
        recheck=lambda t: (t.deletion_request == Ticket.LINK_SENT and t.deletion_token_hash == sha256_hex(token)
                           and t.deletion_link_expires_at is not None and t.deletion_link_expires_at > timezone.now()))


# ---- export and replay -------------------------------------------------------------------------------------------

def export_lines():
    for row in TicketDeletion.objects.order_by('pk').iterator():
        yield '\t'.join([row.token_hash, str(row.number), row.reason,
                         row.deleted_at.astimezone(dt_timezone.utc).strftime(TIME_FORMAT)])


def parse_lines(lines):
    """Validate every line before anything is acted on. Raises MalformedLine naming only the line number."""
    entries = []
    for index, line in enumerate(lines, start=1):
        match = LINE_RE.match(line)
        if match is None or int(match['number']) > MAX_NUMBER:
            raise MalformedLine(f'malformed line {index}')
        try:
            at = datetime.strptime(match['at'], TIME_FORMAT).replace(tzinfo=dt_timezone.utc)
        except ValueError:
            raise MalformedLine(f'malformed line {index}') from None
        entries.append((match['hash'], int(match['number']), match['reason'], at))
    return entries


def replay(lines):
    """Apply an export: reinsert missing ledger rows and delete every listed Ticket. Safe to run again."""
    entries = parse_lines(lines)
    TicketDeletion.objects.bulk_create(
        [TicketDeletion(token_hash=h, number=n, reason=r, deleted_at=at) for h, n, r, at in entries],
        ignore_conflicts=True)
    # Hashed here, not in SQL: Django's SHA256 on PostgreSQL needs the pgcrypto extension, which is not installed.
    wanted = {e[0] for e in entries}
    deleted = 0
    if wanted:
        matches = [pk for pk, token in Ticket.objects.values_list('pk', 'reply_token').iterator()
                   if sha256_hex(token) in wanted]
        for pk in matches:
            if delete_ticket(pk, TicketDeletion.REQUEST):
                deleted += 1
    advance_sequence()
    return len(entries), deleted


def advance_sequence():
    """Move the Ticket number sequence past every Ticket and ledger number (never backwards), so a restore never
    reissues a number."""
    if connection.vendor != 'postgresql':
        return
    quote = connection.ops.quote_name
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_get_serial_sequence(%s, 'number')", [Ticket._meta.db_table])
        sequence = cursor.fetchone()[0]
        # One statement, so the target is never lower than the sequence itself and a Ticket allocated
        # concurrently is not overwritten.
        cursor.execute(
            'SELECT setval(%s::regclass, GREATEST('
            f'(SELECT COALESCE(MAX(number), 0) FROM {quote(Ticket._meta.db_table)}), '
            f'(SELECT COALESCE(MAX(number), 0) FROM {quote(TicketDeletion._meta.db_table)}), '
            f'(SELECT last_value FROM {sequence}), 1))', [sequence])
