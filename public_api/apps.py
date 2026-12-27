from django.apps import AppConfig


class PublicApiConfig(AppConfig):
    """The public, stateless surface under /api/public/v1/. Its models hold prefill tokens, API keys and their usage."""

    name = 'public_api'
