import secrets

from django.db import models
from django.utils import timezone


def new_reply_token():
    return secrets.token_hex(16)


class Ticket(models.Model):
    """What a visitor deliberately typed, plus system fields. Nothing here comes from the session, a Case or a user."""

    OPEN = 'open'
    CLOSED = 'closed'
    STATES = [(OPEN, 'open'), (CLOSED, 'closed')]

    number = models.BigAutoField(primary_key=True)
    topic = models.CharField(max_length=40)
    email = models.CharField(max_length=254)
    locale = models.CharField(max_length=16)
    case_link = models.CharField(max_length=500, blank=True, default='')
    state = models.CharField(max_length=8, choices=STATES, default=OPEN)
    closed_at = models.DateTimeField(null=True, blank=True)
    first_reply_at = models.DateTimeField(null=True, blank=True)
    reply_token = models.CharField(max_length=32, unique=True, default=new_reply_token)
    idempotency_key = models.UUIDField(unique=True)
    created_at = models.DateTimeField(default=timezone.now)
    # Deletion request workflow (Story 13.5). Only the hash of the confirmation token is stored.
    UNVERIFIED = 'unverified'
    LINK_SENT = 'link_sent'
    DELETION_REQUESTS = [('', 'none'), (UNVERIFIED, 'unverified'), (LINK_SENT, 'link sent')]
    deletion_request = models.CharField(max_length=10, choices=DELETION_REQUESTS, blank=True, default='')
    deletion_requested_at = models.DateTimeField(null=True, blank=True)
    deletion_token_hash = models.CharField(max_length=64, null=True, blank=True, unique=True, editable=False)
    deletion_link_expires_at = models.DateTimeField(null=True, blank=True)
    # The API key issued for this Ticket (Story 20.6); the Ticket holds no part of the key itself.
    api_key = models.ForeignKey('public_api.ApiKey', null=True, blank=True, on_delete=models.SET_NULL,
                                related_name='tickets', editable=False)


class TicketMessage(models.Model):
    VISITOR = 'visitor'
    ACKNOWLEDGEMENT = 'acknowledgement'
    REPLY = 'reply'
    VISITOR_EMAIL = 'visitor_email'
    NOTICE = 'notice'
    STAFF_NOTICE = 'staff_notice'
    KINDS = [(VISITOR, 'visitor'), (ACKNOWLEDGEMENT, 'acknowledgement'), (REPLY, 'reply'),
             (VISITOR_EMAIL, 'visitor_email'), (NOTICE, 'notice'),
             (STAFF_NOTICE, 'staff_notice')]

    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name='messages')
    kind = models.CharField(max_length=16, choices=KINDS)
    body = models.TextField()
    # sha256 of the inbound MessageId; unique, so one email is stored once whatever retries.
    inbound_key = models.CharField(max_length=64, null=True, blank=True, unique=True, editable=False)
    created_at = models.DateTimeField(default=timezone.now)


class Outbox(models.Model):
    PENDING = 'pending'
    SENDING = 'sending'
    SENT = 'sent'
    FAILED = 'failed'
    STATUSES = [(PENDING, 'pending'), (SENDING, 'sending'), (SENT, 'sent'), (FAILED, 'failed')]

    ticket_message = models.OneToOneField(TicketMessage, on_delete=models.CASCADE, related_name='outbox')
    to = models.CharField(max_length=254)
    reply_to = models.CharField(max_length=254)
    subject = models.CharField(max_length=200)
    body = models.TextField()
    message_id = models.CharField(max_length=255, unique=True)
    in_reply_to = models.CharField(max_length=255, blank=True, default='')
    references = models.TextField(blank=True, default='')
    status = models.CharField(max_length=8, choices=STATUSES, default=PENDING)
    attempts = models.PositiveIntegerField(default=0)
    next_attempt_at = models.DateTimeField(default=timezone.now)
    claimed_until = models.DateTimeField(null=True, blank=True)
    claim_token = models.CharField(max_length=32, blank=True, default='')
    sent_at = models.DateTimeField(null=True, blank=True)
    last_error = models.CharField(max_length=100, blank=True, default='')
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        indexes = [
            models.Index(fields=['status', 'next_attempt_at'], name='support_outbox_due_idx'),
            models.Index(fields=['status', 'claimed_until'], name='support_outbox_lease_idx'),
        ]


class TicketDeletion(models.Model):
    """An opaque record that a Ticket was deleted, so a backup restore can delete it again. No content is kept."""

    RETENTION = 'retention'
    REQUEST = 'request'
    REASONS = [(RETENTION, 'retention'), (REQUEST, 'request')]

    token_hash = models.CharField(max_length=64, unique=True)
    number = models.BigIntegerField()
    reason = models.CharField(max_length=9, choices=REASONS)
    requested_at = models.DateTimeField(null=True, blank=True)
    deleted_at = models.DateTimeField()


class SupportSignal(models.Model):
    """An operational counter: one row per minute, source and outcome. Fixed code vocabulary only, never content."""

    window_start = models.DateTimeField()
    source = models.CharField(max_length=16)
    outcome = models.CharField(max_length=16)
    count = models.PositiveIntegerField(default=0)
    duration_ms_total = models.BigIntegerField(default=0)
    duration_ms_max = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['window_start', 'source', 'outcome'], name='support_signal_unique'),
        ]
