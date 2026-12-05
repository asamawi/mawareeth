"""The one path that turns an owner's reply into a message and an outbox row (call inside a transaction)."""
from email.utils import make_msgid

from django.conf import settings
from django.db import transaction
from django.utils import translation
from django.utils.translation import gettext as _

from support import outbox
from support.models import Outbox, Ticket, TicketMessage


def queue_message(ticket, text, kind, stored_text=None):
    from support.views import _compose  # late import: views is a heavier module

    # Serialise concurrent outbound queuing for this Ticket so each message threads onto the previous one.
    Ticket.objects.select_for_update().filter(pk=ticket.pk).exists()
    earlier = list(Outbox.objects.filter(ticket_message__ticket=ticket).select_related('ticket_message')
                   .exclude(ticket_message__kind=TicketMessage.STAFF_NOTICE).order_by('created_at', 'pk'))
    acknowledgement = next((r for r in earlier if r.ticket_message.kind == TicketMessage.ACKNOWLEDGEMENT), None)
    subject = acknowledgement.subject if acknowledgement is not None else _compose(ticket, ticket.locale)[0]
    ids = [r.message_id for r in earlier]
    message = TicketMessage.objects.create(ticket=ticket, kind=kind, body=text if stored_text is None else stored_text)
    row = Outbox.objects.create(
        ticket_message=message, to=ticket.email,
        reply_to=f't-{ticket.reply_token}@{settings.SUPPORT_REPLY_DOMAIN}',
        subject=('Re: ' + subject)[:200], body=text, message_id=make_msgid(domain=settings.SUPPORT_REPLY_DOMAIN),
        in_reply_to=ids[-1] if ids else '', references=' '.join(ids))
    transaction.on_commit(lambda: outbox.deliver(row.pk))
    return row


STAFF_EVENTS = {'new': 'New Ticket', 'reply': 'Visitor reply', 'reply_reopened': 'Visitor reply (Ticket reopened)'}


def queue_staff_notice(ticket, event, admin_url):
    """A content-free, English-only email to staff. Never threaded, never sent to the visitor's reply address."""
    Ticket.objects.select_for_update().filter(pk=ticket.pk).exists()
    subject = 'Mawareeth support: ' + (
        f'new Ticket {ticket.number}' if event == 'new' else f'visitor reply on Ticket {ticket.number}')
    body = (f'{STAFF_EVENTS[event]}: Ticket {ticket.number}\n'
            f'Topic: {ticket.topic}\n'
            f'Admin: {admin_url}\n\n'
            'Do not reply; answer in the admin.')
    message = TicketMessage.objects.create(ticket=ticket, kind=TicketMessage.STAFF_NOTICE, body=body)
    row = Outbox.objects.create(
        ticket_message=message, to=settings.SUPPORT_STAFF_EMAIL, reply_to=settings.DEFAULT_FROM_EMAIL,
        subject=subject, body=body, message_id=make_msgid(domain=settings.SUPPORT_REPLY_DOMAIN))
    # No on_commit deliver: the outbox timer sends it, so no request pays for a second SMTP send.
    return row


def queue_reply(ticket, text):
    return queue_message(ticket, text, TicketMessage.REPLY)


def queue_attachment_notice(ticket):
    with translation.override(ticket.locale):
        text = _('We received your email about Ticket %(number)s. Attachments are not accepted, so any files you '
                 'attached were not kept. Please write the details in the text of your email.') % {
                     'number': ticket.number}
    return queue_message(ticket, text, TicketMessage.NOTICE)


def queue_deletion_link(ticket, link):
    """The confirmation email. The stored message never holds the link: only the outbox body does."""
    with translation.override(ticket.locale):
        template = _('We received a request to delete Ticket %(number)s and all its messages. To confirm, open this '
                     'link and press the button: %(link)s\n\nThe link works for 7 days. If you did not ask for this, '
                     'ignore this email and nothing will be deleted.')
        text = template % {'number': ticket.number, 'link': link}
        stored = template % {'number': ticket.number, 'link': '[link]'}
    return queue_message(ticket, text, TicketMessage.NOTICE, stored_text=stored)
