"""The flag that decides whether the route exists."""
import importlib

from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase, override_settings
from django.urls import Resolver404, resolve

import mawareeth.urls
from mawareeth.tests import load_settings_module


class PublicApiSettingsTests(SimpleTestCase):
    def test_off_in_production_and_cannot_be_turned_on(self):
        self.assertIs(load_settings_module({}).PUBLIC_API_ENABLED, False)
        with self.assertRaisesRegex(ImproperlyConfigured, 'PUBLIC_API_ENABLED'):
            load_settings_module({'PUBLIC_API_ENABLED': 'True'})

    def test_on_by_default_outside_production(self):
        self.assertIs(load_settings_module({'DJANGO_ENV': 'development'}).PUBLIC_API_ENABLED, True)
        self.assertIs(load_settings_module({'DJANGO_ENV': 'development',
                                            'PUBLIC_API_ENABLED': 'False'}).PUBLIC_API_ENABLED, False)

    def test_the_route_exists_only_when_enabled(self):
        self.addCleanup(importlib.reload, mawareeth.urls)
        for enabled in (False, True):
            with self.subTest(enabled=enabled), override_settings(PUBLIC_API_ENABLED=enabled):
                patterns = importlib.reload(mawareeth.urls).urlpatterns
                urlconf = type('UrlConf', (), {'urlpatterns': patterns})
                if enabled:
                    self.assertEqual(resolve('/api/public/v1/calculate/', urlconf).url_name, 'calculate')
                else:
                    with self.assertRaises(Resolver404):
                        resolve('/api/public/v1/calculate/', urlconf)
