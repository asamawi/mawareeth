from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class PrefillToken(models.Model):
    """A calculated family, without names, waiting behind a single-use link (`public_api.prefill`)."""

    # SHA-256 of the token; the token itself is never stored.
    token_hash = models.CharField(max_length=64, unique=True)
    # The schema 2 snapshot, with no name and no id the client sent; null once the link is redeemed.
    family_and_basis = models.JSONField(null=True)
    locale = models.CharField(max_length=10)
    created_at = models.DateTimeField()
    expires_at = models.DateTimeField(db_index=True)
    opened_at = models.DateTimeField(null=True)
    redeemed_at = models.DateTimeField(null=True)


class ApiKey(models.Model):
    """A billable key the owner issued (`public_api.keys`). It is revoked, never deleted; its holder's details can be
    erased."""

    name = models.CharField(max_length=100)
    contact_reference = models.CharField(max_length=200)
    # SHA-256 of the key; the key itself is never stored.
    key_hash = models.CharField(max_length=64, unique=True, editable=False)
    quota_per_hour = models.PositiveIntegerField('quota (requests per hour)', validators=[MinValueValidator(1)])
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    revoked_at = models.DateTimeField(null=True, blank=True, editable=False)
    erased_at = models.DateTimeField(null=True, blank=True, editable=False)

    class Meta:
        verbose_name = 'API key'
        constraints = [
            models.CheckConstraint(condition=models.Q(quota_per_hour__gte=1), name='public_api_apikey_quota'),
        ]

    def __str__(self):
        return f'{self.name} (#{self.pk})'


class UsageCounter(models.Model):
    """The calculations answered for one key in one UTC month. It holds nothing about them."""

    api_key = models.ForeignKey(ApiKey, on_delete=models.PROTECT, related_name='usage')
    month = models.DateField()  # its first day
    count = models.PositiveBigIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['api_key', 'month'], name='public_api_usage_unique'),
        ]
