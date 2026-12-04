from django.db import models


class DailyCount(models.Model):
    """One privacy-safe daily aggregate. It holds dimensions and a count, never anything about a person."""

    day = models.DateField()
    event = models.CharField(max_length=40)
    locale = models.CharField(max_length=16)
    country = models.CharField(max_length=7)
    basis_kind = models.CharField(max_length=16, blank=True, default='')
    basis_id = models.CharField(max_length=40, blank=True, default='')
    count = models.PositiveBigIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['day', 'event', 'locale', 'country', 'basis_kind', 'basis_id'], name='metrics_dailycount_dims'),
        ]


class CaseMarker(models.Model):
    """A once-per-Case dedup marker. Never joined to DailyCount, never logged, purged after 30 days."""

    case_id = models.UUIDField()
    marker = models.CharField(max_length=40)
    created_on = models.DateField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['case_id', 'marker'], name='metrics_casemarker_unique'),
        ]
        indexes = [models.Index(fields=['created_on'], name='metrics_marker_created_idx')]


class RateWindow(models.Model):
    """One fixed-window admission counter. `subject` is an HMAC of the caller's identifier, never the raw value."""

    scope = models.CharField(max_length=40)
    subject = models.CharField(max_length=64)
    window_start = models.DateTimeField()
    count = models.PositiveBigIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['scope', 'subject', 'window_start'], name='metrics_ratewindow_unique'),
        ]
