from django.apps import AppConfig


class PublicApiConfig(AppConfig):
    """The public, stateless surface under /api/public/v1/. It has no models."""

    name = 'public_api'
