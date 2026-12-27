"""The owner's API keys: issue, change and revoke them, erase a holder's details, and read and export their usage.
A key is never deleted.

The secret exists only in the response to the form that issued it: it is not stored, logged, or put in a message,
the session or a URL.
"""
import csv

from django import forms
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.db import connection, transaction
from django.http import HttpResponse, HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils.decorators import method_decorator
from django.utils.html import format_html, format_html_join
from django.views.decorators.debug import sensitive_variables

from metrics.admin import is_owner
from public_api import keys
from public_api.models import ApiKey

TICKET_TOPIC = 'api_access'
_FORMULA_START = ('=', '+', '-', '@', '\t', '\r', '\n')


class _NoKeyText(forms.ModelForm):
    """A name or a contact reference is shown and exported, so neither may hold a key."""

    def _without_key(self, field):
        value = self.cleaned_data[field]
        if keys.holds_key(value):
            raise forms.ValidationError('This looks like an API key. A key is never stored.')
        return value

    def clean_name(self):
        return self._without_key('name')

    def clean_contact_reference(self):
        return self._without_key('contact_reference')


class IssueForm(_NoKeyText):
    ticket = forms.IntegerField(
        label='Ticket number', required=False, min_value=1, max_value=2 ** 63 - 1,
        help_text='Optional. An "API access" Ticket, which will point to the new key.')

    class Meta:
        model = ApiKey
        fields = ('name', 'contact_reference', 'quota_per_hour')

    def clean_ticket(self):
        from support.models import Ticket  # support imports public_api, so not at module level

        number = self.cleaned_data.get('ticket')
        if number is not None and not Ticket.objects.filter(pk=number, topic=TICKET_TOPIC).exists():
            raise forms.ValidationError('There is no "API access" Ticket with this number.')
        return number


class ChangeForm(_NoKeyText):
    revoke = forms.BooleanField(
        label='Revoke this key', required=False,
        help_text='At once and for good: requests with it are answered 401. To restore access, issue a new key.')

    class Meta:
        model = ApiKey
        fields = ('name', 'contact_reference', 'quota_per_hour')


def _cell(value):
    """A CSV cell that a spreadsheet will not read as a formula."""
    text = str(value)
    return "'" + text if text.startswith(_FORMULA_START) or text.lstrip().startswith(_FORMULA_START) else text


def _csv_response(rows, filename):
    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    writer = csv.writer(response)
    writer.writerow(['key_id', 'name', 'month', 'requests'])
    writer.writerows([_cell(value) for value in row] for row in rows)
    return response


@admin.register(ApiKey)
class ApiKeyAdmin(admin.ModelAdmin):
    form = ChangeForm
    list_display = ('name', 'id', 'contact_reference', 'quota_per_hour', 'created_at', 'revoked_at', 'erased_at')
    ordering = ('-created_at', '-pk')
    actions = None
    readonly_fields = ('id', 'created_at', 'revoked_at', 'erased_at', 'erasure', 'ticket_links', 'monthly_usage')

    def get_fields(self, request, obj=None):
        revoke = [] if obj is None or obj.revoked_at else ['revoke']
        return ['id', 'name', 'contact_reference', 'quota_per_hour', 'created_at', 'revoked_at', 'erased_at', *revoke,
                'erasure', 'ticket_links', 'monthly_usage']

    def get_readonly_fields(self, request, obj=None):
        erased = ('name', 'contact_reference') if obj is not None and obj.erased_at else ()
        return (*self.readonly_fields, *erased)

    def get_object(self, request, object_id, from_field=None):
        obj = super().get_object(request, object_id, from_field)
        # A change is posted inside a transaction: read the row again under its lock, so an erasure made meanwhile is
        # seen, and one made now waits for this save and its log entry.
        if obj is not None and request.method == 'POST' and connection.in_atomic_block:
            obj.refresh_from_db(from_queryset=ApiKey.objects.select_for_update(no_key=True))
        return obj

    def has_module_permission(self, request):
        return is_owner(request)

    def has_view_permission(self, request, obj=None):
        return is_owner(request)

    def has_add_permission(self, request):
        return is_owner(request)

    def has_change_permission(self, request, obj=None):
        return is_owner(request)

    def has_delete_permission(self, request, obj=None):
        return False

    def history_view(self, request, object_id, extra_context=None):
        if not is_owner(request):
            raise PermissionDenied
        return super().history_view(request, object_id, extra_context)

    def save_model(self, request, obj, form, change):
        # What differs from the row as it is now (so a stale form writes its older name or quota back), and never
        # `revoked_at`: a stale form cannot undo a revocation.
        changed = [field for field in form.changed_data if field in ChangeForm.Meta.fields]
        if changed:
            obj.save(update_fields=changed)
        if form.cleaned_data.get('revoke'):
            keys.revoke(obj.pk)

    @admin.display(description='Erasure')
    def erasure(self, obj):
        return format_html('<a href="{}">Erase the holder&#x27;s details</a>',
                           reverse('admin:public_api_apikey_erase', args=[obj.pk]))

    @admin.display(description='Tickets')
    def ticket_links(self, obj):
        return format_html_join(', ', '<a href="{}">Ticket {}</a>', (
            (reverse('admin:support_ticket_change', args=[number]), number)
            for number in obj.tickets.order_by('number').values_list('number', flat=True))) or '-'

    @admin.display(description='Billable requests by UTC month')
    def monthly_usage(self, obj):
        rows = keys.usage(obj)
        if not rows:
            return 'None yet.'
        return format_html(
            '<table><thead><tr><th>Month</th><th>Requests</th></tr></thead><tbody>{}</tbody></table>'
            '<a href="{}">Export as CSV</a>',
            format_html_join('', '<tr><td>{}</td><td>{}</td></tr>', ((month, count) for _, _, month, count in rows)),
            reverse('admin:public_api_apikey_usage', args=[obj.pk]))

    # ---- issuing: its own page, because the secret is shown in the response and nowhere else -----------------------

    @method_decorator(sensitive_variables('secret', 'context'))
    def add_view(self, request, form_url='', extra_context=None):
        if not self.has_add_permission(request):
            raise PermissionDenied
        context = {**self.admin_site.each_context(request), 'opts': self.model._meta, 'title': 'Issue an API key'}
        if request.method == 'POST':
            form = IssueForm(request.POST)
            if form.is_valid():
                key, secret = self._issue(request, form)
                response = TemplateResponse(request, 'admin/public_api/apikey/secret.html',
                                            {**context, 'title': 'API key issued', 'key': key, 'secret': secret})
                response['Cache-Control'] = 'no-store'
                return response
        else:
            form = IssueForm(initial={'ticket': request.GET.get('ticket')})
        return TemplateResponse(request, 'admin/public_api/apikey/issue.html', {**context, 'form': form})

    @sensitive_variables('secret')
    def _issue(self, request, form):
        from support.models import Ticket

        with transaction.atomic():
            data = form.cleaned_data
            key, secret = keys.issue(data['name'], data['contact_reference'], data['quota_per_hour'])
            if data['ticket'] is not None:
                Ticket.objects.filter(pk=data['ticket'], topic=TICKET_TOPIC).update(api_key=key)
            self.log_addition(request, key, [{'added': {}}])
        return key, secret

    # ---- erasing the holder's details -----------------------------------------------------------------------------

    def erase_view(self, request, pk):
        if not is_owner(request):
            raise PermissionDenied
        key = get_object_or_404(ApiKey, pk=pk)
        if request.method == 'POST':
            with transaction.atomic():
                changed = keys.erase(key.pk)
                if changed:
                    key.refresh_from_db()
                    self.log_change(request, key, 'Details erased.')
            done = 'erased and it is revoked' if changed else 'already erased'
            self.message_user(request, (
                f'The details of key #{key.pk} were {done}. Its Tickets were not deleted. Copy the erasure off-site '
                'now: sudo deploy/monitor.sh clear-sessions && sudo deploy/backup.sh backup'
            ), messages.SUCCESS if changed else messages.INFO)
            return HttpResponseRedirect(reverse('admin:public_api_apikey_change', args=[key.pk]))
        context = {**self.admin_site.each_context(request), 'opts': self.model._meta, 'key': key,
                   'title': "Erase the holder's details", 'tickets': key.tickets.order_by('number')}
        return TemplateResponse(request, 'admin/public_api/apikey/erase.html', context)

    # ---- exports --------------------------------------------------------------------------------------------------

    def get_urls(self):
        return [
            path('usage.csv', self.admin_site.admin_view(self.export_all), name='public_api_apikey_usage_all'),
            path('<int:pk>/usage.csv', self.admin_site.admin_view(self.export_one), name='public_api_apikey_usage'),
            path('<int:pk>/erase/', self.admin_site.admin_view(self.erase_view), name='public_api_apikey_erase'),
            *super().get_urls(),
        ]

    def export_all(self, request):
        if not is_owner(request):
            raise PermissionDenied
        return _csv_response(keys.usage(), 'api-usage.csv')

    def export_one(self, request, pk):
        if not is_owner(request):
            raise PermissionDenied
        key = get_object_or_404(ApiKey, pk=pk)
        return _csv_response(keys.usage(key), f'api-usage-key-{key.pk}.csv')
