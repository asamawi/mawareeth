from django import forms
from django.contrib import admin
from django.core.exceptions import ObjectDoesNotExist, PermissionDenied
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from metrics.admin import is_owner
from support.models import Ticket, TicketMessage
from support.replies import queue_reply

REPLY_MAX_CHARS = 20000


class TicketAdminForm(forms.ModelForm):
    reply = forms.CharField(
        label=_('Reply to the visitor'), help_text=_('Sent by email when you save.'), required=False,
        strip=True, max_length=REPLY_MAX_CHARS, widget=forms.Textarea(attrs={'rows': 8}))

    class Meta:
        model = Ticket
        fields = ('state',)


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
    list_display = ('number', 'topic', 'locale', 'state', 'created_at', 'first_reply_at', 'closed_at')
    list_filter = ('state', 'topic', 'locale')
    search_fields = ('=number',)
    ordering = ('-created_at', '-number')
    actions = None
    readonly_fields = ('number', 'topic', 'email', 'locale', 'case_link', 'closed_at', 'first_reply_at',
                       'created_at')

    def get_fields(self, request, obj=None):
        return ['number', 'topic', 'email', 'locale', 'case_link', 'created_at', 'first_reply_at', 'closed_at',
                'state', 'reply']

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
        if 'state' in form.changed_data:
            obj.closed_at = timezone.now() if obj.state == Ticket.CLOSED else None
        if change:
            # Never rewrite first_reply_at: the sender may have stamped it since this Ticket was loaded.
            obj.save(update_fields=['state', 'closed_at'])
        else:
            super().save_model(request, obj, form, change)
        text = (form.cleaned_data.get('reply') or '').strip()
        if text:
            queue_reply(obj, text)
