from django.apps import AppConfig

from mawareeth.django_messages import install


class MawareethConfig(AppConfig):
    name = 'mawareeth'

    def ready(self):
        install()
