"""The flag that decides whether the route exists."""
import importlib

from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase, override_settings
from django.urls import Resolver404, resolve

import mawareeth.urls
from mawareeth.tests import load_settings_module

ENDPOINTS = ('calculate/', 'relationships/', 'bases/', 'openapi.json', 'mcp/')


class PublicApiSettingsTests(SimpleTestCase):
    def test_on_by_default_everywhere_and_can_be_turned_off(self):
        for environment in ({}, {'DJANGO_ENV': 'development'}):
            with self.subTest(environment=environment):
                self.assertIs(load_settings_module(environment).PUBLIC_API_ENABLED, True)
                off = load_settings_module({**environment, 'PUBLIC_API_ENABLED': 'False'})
                self.assertIs(off.PUBLIC_API_ENABLED, False)

    def test_the_free_limit(self):
        self.assertEqual(load_settings_module({}).PUBLIC_API_FREE_PER_IP_PER_HOUR, 60)
        self.assertEqual(load_settings_module({'PUBLIC_API_FREE_PER_IP_PER_HOUR': '1'}).PUBLIC_API_FREE_PER_IP_PER_HOUR,
                         1)
        for value in ('0', '-1', 'many', '1.5', ''):
            with self.subTest(value=value), \
                    self.assertRaisesRegex(ImproperlyConfigured, 'PUBLIC_API_FREE_PER_IP_PER_HOUR'):
                load_settings_module({'PUBLIC_API_FREE_PER_IP_PER_HOUR': value})

    def test_production_routes_the_five_endpoints(self):
        self.addCleanup(importlib.reload, mawareeth.urls)
        with override_settings(PUBLIC_API_ENABLED=load_settings_module({}).PUBLIC_API_ENABLED):
            urlconf = type('UrlConf', (), {'urlpatterns': importlib.reload(mawareeth.urls).urlpatterns})
            for path in ENDPOINTS:
                self.assertEqual(resolve(f'/api/public/v1/{path}', urlconf).namespace, 'public_api')

    def test_the_route_exists_only_when_enabled(self):
        self.addCleanup(importlib.reload, mawareeth.urls)
        for enabled in (False, True):
            with self.subTest(enabled=enabled), override_settings(PUBLIC_API_ENABLED=enabled):
                patterns = importlib.reload(mawareeth.urls).urlpatterns
                urlconf = type('UrlConf', (), {'urlpatterns': patterns})
                for path in ENDPOINTS:
                    if enabled:
                        self.assertEqual(resolve(f'/api/public/v1/{path}', urlconf).namespace, 'public_api')
                    else:
                        with self.assertRaises(Resolver404):
                            resolve(f'/api/public/v1/{path}', urlconf)
