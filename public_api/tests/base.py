import json
from unittest.mock import patch

from django.test import SimpleTestCase, override_settings

URL = '/api/public/v1/calculate/'
HANBALI = {'kind': 'school', 'school': 'hanbali'}
COMPARE = {'kind': 'compare'}


def heirs(*relationships, prefix='h'):
    return [{'id': f'{prefix}{i}', 'relationship': r} for i, r in enumerate(relationships)]


def body(rows, basis=HANBALI, gender='male', amount=None, locale=None, currency=None, **family):
    request = {'family': {'deceased': {'gender': gender}, 'heirs': rows, **family}, 'basis': basis}
    estate = {key: value for key, value in (('amount', amount), ('currency', currency)) if value is not None}
    if estate:
        request['estate'] = estate
    if locale is not None:
        request['locale'] = locale
    return request


# SimpleTestCase forbids database access, so apart from admission and the Case link (patched out here;
# test_admission.py and test_prefill.py run them against PostgreSQL) every request these tests make is held to zero queries.
@override_settings(ROOT_URLCONF='public_api.tests.urls', PRESETS_ALLOW_UNCHECKED=False)
class PublicApiTestCase(SimpleTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.enterClassContext(patch('public_api.admission.admit', return_value=None))  # no API key, so no billing
        cls.enterClassContext(patch('public_api.prefill.link', return_value=None))  # test_prefill.py runs it

    def post(self, data):
        raw = data if isinstance(data, (str, bytes)) else json.dumps(data)
        return self.client.post(URL, raw, content_type='application/json', secure=True)

    def answer(self, data):
        response = self.post(data)
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()

    def refused(self, data, error, status=400):
        response = self.post(data)
        self.assertEqual((response.status_code, response.json()['error']), (status, error), response.content)
        return response.json()
