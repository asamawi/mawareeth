from django import forms
from django.contrib import admin
from django.contrib import messages
from django.core.exceptions import ObjectDoesNotExist, PermissionDenied
from django.http import HttpResponseRedirect
from django.urls import reverse
from django.utils import timezone
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

from metrics.admin import is_owner
from public_api import keys
from support import deletion, signals
from support.models import Ticket, TicketDeletion, TicketMessage
from support.replies import queue_reply

REPLY_MAX_CHARS = 20000


class TicketAdminForm(forms.ModelForm):
    reply = forms.CharField(
        label=_('Reply to the visitor'), help_text=_('Sent by email when you save.'), required=False,
        strip=True, max_length=REPLY_MAX_CHARS, widget=forms.Textarea(attrs={'rows': 8}))

    deletion = forms.ChoiceField(
        label=_('Deletion request'), required=False,
        choices=[('', _('No deletion action')),
                 ('record_unverified', _('Record a request that is not verified (nothing is deleted)')),
                 ('send_link', _('Email a confirmation link to the Ticket address')),
                 ('delete_verified', _('Delete now: the request came from the email address on this Ticket'))])

    # The state this form was rendered with: a stale form must not undo a reopen made meanwhile.
    opened_state = forms.CharField(required=False, widget=forms.HiddenInput)

    class Meta:
        model = Ticket
        fields = ('state',)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['opened_state'].initial = self.instance.state

    def clean(self):
        cleaned = super().clean()
        if keys.holds_key(cleaned.get('reply')):
            raise forms.ValidationError('The reply holds an API key. Never send a key by Ticket.')
        if cleaned.get('deletion') and (cleaned.get('reply') or '').strip():
            raise forms.ValidationError(_('Choose either a reply or a deletion action, not both.'))
        return cleaned

    def state_changed(self):
        opened = self.cleaned_data.get('opened_state')
        return self.cleaned_data.get('state') != opened if opened else 'state' in self.changed_data


class TicketMessageInline(admin.TabularInline):
    model = TicketMessage
    extra = 0
    can_delete = False
    ordering = ('created_at', 'pk')
    fields = ('kind', 'created_at', 'body', 'delivery', 'sent_at')
    readonly_fields = fields

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('outbox')

    @staticmethod
    def _row(obj):
        try:
            return obj.outbox
        except ObjectDoesNotExist:
            return None

    @admin.display(description=_('Delivery'))
    def delivery(self, obj):
        row = self._row(obj)
        return row.status if row is not None else '-'

    @admin.display(description=_('Sent at'))
    def sent_at(self, obj):
        row = self._row(obj)
        return row.sent_at if row is not None and row.sent_at else '-'

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_view_permission(self, request, obj=None):
        return is_owner(request)


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    form = TicketAdminForm
    inlines = [TicketMessageInline]
    list_display = ('number', 'topic', 'locale', 'state', 'created_at', 'first_reply_at', 'closed_at',
                    'deletion_request', 'deletion_requested_at')
    list_filter = ('state', 'topic', 'locale', 'deletion_request', 'deletion_requested_at')
    search_fields = ('=number',)
    ordering = ('-created_at', '-number')
    actions = None
    readonly_fields = ('number', 'topic', 'email', 'locale', 'case_link', 'closed_at', 'first_reply_at',
                       'created_at', 'deletion_request', 'deletion_requested_at', 'deletion_link_expires_at', 'api_key_link')

    def get_fields(self, request, obj=None):
        key = ['api_key_link'] if obj and (obj.api_key_id or obj.topic == 'api_access') else []
        return ['number', 'topic', 'email', 'locale', 'case_link', 'created_at', 'first_reply_at', 'closed_at',
                'state', 'opened_state', 'deletion_request', 'deletion_requested_at', 'deletion_link_expires_at',
                *key, 'reply', 'deletion']

    @admin.display(description='API key')
    def api_key_link(self, obj):
        """The key issued for this Ticket, and for an API access Ticket the way to issue one."""
        links = []
        if obj.api_key_id:
            links.append(format_html('<a href="{}">{}</a>',
                                     reverse('admin:public_api_apikey_change', args=[obj.api_key_id]), obj.api_key))
        if obj.topic == 'api_access':
            links.append(format_html('<a href="{}?ticket={}">Issue {} API key</a>',
                                     reverse('admin:public_api_apikey_add'), obj.number,
                                     'another' if obj.api_key_id else 'an'))
        return format_html(' &middot; '.join(['{}'] * len(links)), *links)

    def has_module_permission(self, request):
        return is_owner(request)

    def has_view_permission(self, request, obj=None):
        return is_owner(request)

    def has_change_permission(self, request, obj=None):
        return is_owner(request)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def history_view(self, request, object_id, extra_context=None):
        if not is_owner(request):
            raise PermissionDenied
        return super().history_view(request, object_id, extra_context)

    def save_model(self, request, obj, form, change):
        changed = form.state_changed()
        if changed:
            obj.closed_at = timezone.now() if obj.state == Ticket.CLOSED else None
        if change:
            # Never rewrite first_reply_at: the sender may have stamped it since this Ticket was loaded.
            # State is written only when the owner changed it, so a stale form cannot undo an inbound reopen.
            if changed:
                obj.save(update_fields=['state', 'closed_at'])
        else:
            super().save_model(request, obj, form, change)
        text = (form.cleaned_data.get('reply') or '').strip()
        if text:
            queue_reply(obj, text)
            signals.record('admin_reply', 'queued')
        action = form.cleaned_data.get('deletion')
        if action == 'record_unverified':
            deletion.record_unverified(obj.pk)
        elif action == 'send_link':
            base = request.build_absolute_uri(f'/{obj.locale}/support/delete/')
            deletion.issue_link(obj.pk, base)

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        if form.cleaned_data.get('deletion') == 'delete_verified':
            deletion.delete_ticket(form.instance.pk, TicketDeletion.REQUEST,
                                   form.instance.deletion_requested_at or timezone.now())
            form.instance._support_deleted = True

    def response_change(self, request, obj):
        if getattr(obj, '_support_deleted', False):
            self.message_user(request, _('The Ticket and all its messages were deleted.'), messages.SUCCESS)
            return HttpResponseRedirect(reverse('admin:support_ticket_changelist'))
        return super().response_change(request, obj)


@admin.register(TicketDeletion)
class TicketDeletionAdmin(admin.ModelAdmin):
    list_display = ('number', 'reason', 'requested_at', 'deleted_at')
    list_filter = ('reason',)
    ordering = ('-deleted_at', '-number')
    fields = ('number', 'reason', 'requested_at', 'deleted_at')
    readonly_fields = fields
    actions = None

    def has_module_permission(self, request):
        return is_owner(request)

    def has_view_permission(self, request, obj=None):
        return is_owner(request)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
