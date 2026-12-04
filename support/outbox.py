"""Sending the outbox: a short claim, a send outside any transaction, then a guarded mark.

Delivery is at-least-once. If SMTP accepts a message and the process dies before the row is marked sent, the
lease expires and the row is sent again with the same Message-ID. That ambiguity is documented, not hidden.
"""
import logging
import secrets
import time
from datetime import timedelta

from django.conf import settings
from django.core.mail import EmailMessage
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from support import signals
from support.models import Outbox, Ticket, TicketMessage

logger = logging.getLogger('mawareeth.support')

LEASE = timedelta(seconds=120)
BACKOFF_SECONDS = (60, 300, 900, 3600)
LATER_BACKOFF_SECONDS = 3 * 3600
GIVE_UP_AFTER = timedelta(hours=24)

SENT, RETRY, FAILED, SKIPPED = 'sent', 'retry', 'failed', 'skipped'


def backoff(attempts):
    index = max(attempts, 1) - 1
    return timedelta(seconds=BACKOFF_SECONDS[index] if index < len(BACKOFF_SECONDS) else LATER_BACKOFF_SECONDS)


def expire(now=None):
    """Give up on every unsent row older than 24 hours (a row whose send is in flight is judged when it ends)."""
    now = now or timezone.now()
    return Outbox.objects.filter(created_at__lte=now - GIVE_UP_AFTER).filter(
        Q(status=Outbox.PENDING) | Q(status=Outbox.SENDING, claimed_until__lt=now)).update(status=Outbox.FAILED)


def claim(outbox_id=None, now=None):
    """Claim one due row (or the given one if it is due). Returns the row with its claim token, or None."""
    now = now or timezone.now()
    with transaction.atomic():
        rows = Outbox.objects.select_for_update(skip_locked=True).filter(
            Q(status=Outbox.PENDING, next_attempt_at__lte=now)
            | Q(status=Outbox.SENDING, claimed_until__lt=now))
        if outbox_id is not None:
            rows = rows.filter(pk=outbox_id)
        row = rows.order_by('next_attempt_at', 'pk').first()
        if row is None:
            return None
        row.status = Outbox.SENDING
        row.claim_token = secrets.token_hex(16)
        row.claimed_until = now + LEASE
        row.attempts += 1
        row.save(update_fields=['status', 'claim_token', 'claimed_until', 'attempts'])
        return row


def _send(row):
    headers = {'Message-ID': row.message_id}
    if row.in_reply_to:
        headers['In-Reply-To'] = row.in_reply_to
    if row.references:
        headers['References'] = row.references
    message = EmailMessage(
        subject=row.subject, body=row.body, to=[row.to], reply_to=[row.reply_to], headers=headers)
    message.from_email = settings.DEFAULT_FROM_EMAIL
    if message.send(fail_silently=False) != 1:
        raise RuntimeError('not accepted')


def _finish(row, error=None):
    now = timezone.now()
    held = Outbox.objects.filter(pk=row.pk, status=Outbox.SENDING, claim_token=row.claim_token)
    if error is None:
        with transaction.atomic():
            done = held.update(status=Outbox.SENT, sent_at=now, claim_token='', claimed_until=None, last_error='')
            if done:
                message = TicketMessage.objects.filter(pk=row.ticket_message_id).values('kind', 'ticket_id').first()
                if message is not None and message['kind'] == TicketMessage.REPLY:
                    Ticket.objects.filter(pk=message['ticket_id'], first_reply_at__isnull=True).update(
                        first_reply_at=now)
        return SENT if done else SKIPPED
    if now - row.created_at >= GIVE_UP_AFTER:
        done = held.update(status=Outbox.FAILED, claim_token='', claimed_until=None, last_error=error)
        return FAILED if done else SKIPPED
    done = held.update(status=Outbox.PENDING, claim_token='', claimed_until=None, last_error=error,
                       next_attempt_at=now + backoff(row.attempts))
    return RETRY if done else SKIPPED


def send_claimed(row):
    # The Ticket may have been deleted since the claim: never send from a stale in-memory row.
    if not Outbox.objects.filter(pk=row.pk, claim_token=row.claim_token, status=Outbox.SENDING).exists():
        logger.info('support outbox outcome=%s outbox=%s error=-', SKIPPED, row.pk)
        signals.record('outbox', SKIPPED)
        return SKIPPED
    error = None
    started = time.monotonic()
    try:
        _send(row)
    except Exception as exc:
        error = type(exc).__name__
    elapsed = time.monotonic() - started
    outcome = _finish(row, error)
    signals.record('outbox', outcome, elapsed)
    logger.info('support outbox outcome=%s outbox=%s error=%s', outcome, row.pk, error or '-')
    return outcome


def deliver(outbox_id):
    """The bounded after-commit send of one row. Never raises."""
    try:
        row = claim(outbox_id)
        if row is None:
            return SKIPPED
        return send_claimed(row)
    except Exception as exc:
        logger.warning('support outbox outcome=error outbox=%s error=%s', outbox_id, type(exc).__name__)
        return SKIPPED


def process(limit=50, deadline=None):
    """Send due rows until `limit` rows or the monotonic `deadline`. Returns counts."""
    counts = {SENT: 0, RETRY: 0, FAILED: 0, SKIPPED: 0}
    expired = expire()
    counts[FAILED] += expired
    for _ in range(limit):
        if deadline is not None and time.monotonic() >= deadline:
            break
        row = claim()
        if row is None:
            break
        counts[send_claimed(row)] += 1
    return counts
