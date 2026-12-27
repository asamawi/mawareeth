from django.apps import AppConfig


class PublicApiConfig(AppConfig):
    """The public, stateless surface under /api/public/v1/. Its one model holds prefill tokens."""

    name = 'public_api'
