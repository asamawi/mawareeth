import datetime

from django.contrib import admin
from django.core.exceptions import PermissionDenied
from django.db.models import Sum
from django.utils import timezone

from .models import DailyCount


def is_owner(request):
    """The owner is an active superuser; the project has no narrower owner role."""
    user = request.user
    return bool(user.is_active and user.is_superuser)


class UTCDateFieldListFilter(admin.DateFieldListFilter):
    """Today, past 7 days and so on are computed in UTC, because DailyCount.day is a UTC date."""

    def __init__(self, *args, **kwargs):
        with timezone.override(datetime.timezone.utc):
            super().__init__(*args, **kwargs)


@admin.register(DailyCount)
class DailyCountAdmin(admin.ModelAdmin):
    """Read-only, owner-only view of the daily aggregates. CaseMarker is never registered (it holds Case ids)."""

    list_display = ('day', 'event', 'locale', 'country', 'basis_kind', 'basis_id', 'count')
    list_display_links = None
    list_filter = ('event', 'locale', 'country', 'basis_kind', 'basis_id', ('day', UTCDateFieldListFilter))
    date_hierarchy = 'day'
    ordering = ('-day', 'event')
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

    def changeform_view(self, request, object_id=None, form_url='', extra_context=None):
        raise PermissionDenied

    def history_view(self, request, object_id, extra_context=None):
        raise PermissionDenied

    def changelist_view(self, request, extra_context=None):
        response = super().changelist_view(request, extra_context)
        cl = getattr(response, 'context_data', {}).get('cl')
        if cl is not None:
            response.context_data['metrics_total'] = cl.queryset.aggregate(t=Sum('count'))['t'] or 0
        return response
