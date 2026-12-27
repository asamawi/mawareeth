from django.db import models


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
