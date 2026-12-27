"""Every row of the code lists' input and outcome matrix, and that `calculate` accepts whatever they list."""
import datetime
import shutil
import tempfile
from pathlib import Path
from unittest.mock import patch

from django.conf import settings
from django.test import Client

import i18n
from engine.contracts.codes import SCHOOLS
from presets import registry
from public_api import codes, lists
from public_api.tests.base import PublicApiTestCase, body, heirs

RELATIONSHIPS_URL = '/api/public/v1/relationships/'
BASES_URL = '/api/public/v1/bases/'
URLS = (RELATIONSHIPS_URL, BASES_URL)


def mixed_registry(case):
    """A registry holding, beside a live Saudi version, unchecked, future-dated and blocked ones."""
    root = Path(tempfile.mkdtemp())
    case.addCleanup(shutil.rmtree, root)
    source = Path(settings.BASE_DIR) / 'presets'
    (root / 'sa').mkdir()

    def copy(version, name=None, checklist=lambda text: text):
        name = name or version
        text = (source / 'sa' / f'{version}.toml').read_text(encoding='utf-8')
        (root / 'sa' / f'{name}.toml').write_text(text.replace(f'"{version}"', f'"{name}"'), encoding='utf-8')
        if checklist is not None:
            text = (source / 'sa' / f'{version}.checklist.toml').read_text(encoding='utf-8')
            (root / 'sa' / f'{name}.checklist.toml').write_text(checklist(text.replace(version, name)),
                                                                encoding='utf-8')

    copy('2025-02-21')
    future = (datetime.date.today() + datetime.timedelta(days=400)).isoformat()
    copy('2025-02-21', future)
    copy('2025-02-21', '2025-02-22', checklist=None)  # no owner checklist
    copy('2025-02-21', '2025-02-23', checklist=lambda text: text + '\n[[blockers]]\nid = "x"\nstatus = "open"\n')
    shutil.copytree(source / 'testing', root / 'testing')
    held = registry.Registry(root, allow_unchecked=True)
    case.assertIn('zz', [item.id for item in held.choices(datetime.date.today())])
    return held


class RelationshipListTests(PublicApiTestCase):
    def test_every_code_once_in_engine_order_with_french_names(self):
        response = self.client.get(RELATIONSHIPS_URL, {'locale': 'fr'}, secure=True)
        self.assertEqual(response.status_code, 200)
        shown = response.json()
        self.assertEqual(shown['locales'], ['fr'])
        self.assertEqual([row['code'] for row in shown['relationships']], list(codes.PUBLIC_RELATIONSHIPS))
        uncle = next(row for row in shown['relationships'] if row['code'] == 'full_paternal_uncle')
        self.assertEqual((uncle['gender'], uncle['names']),
                         ('male', {'fr': i18n.catalog('fr').terms['relationship.uncle'].text}))


class BasisListTests(PublicApiTestCase):
    def get(self, **query):
        response = self.client.get(BASES_URL, query, secure=True)
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()

    def test_compare_the_schools_and_the_live_presets(self):
        shown = self.get(locale='ar')
        self.assertEqual(shown['compare']['basis'], {'kind': 'compare'})
        self.assertEqual([(s['code'], s['supported']) for s in shown['schools']],
                         [(school, school != 'jafari') for school in SCHOOLS])
        live = [item for item in registry.choices() if not item.fixture]
        self.assertTrue(live)
        self.assertEqual([(c['code'], c['preset_version'], c['beta']) for c in shown['countries']],
                         [(item.id, item.version, item.beta) for item in live])
        self.assertEqual(shown['countries'][0]['names'].keys(), {'ar'})
        saudi = next(c for c in shown['countries'] if c['code'] == 'sa')
        self.assertIn('2022-06-17', [v['preset_version'] for v in saudi['versions']])
        self.assertEqual([v['preset_version'] for v in saudi['versions'] if v['current']], [saudi['preset_version']])

    def test_every_locale(self):
        live = i18n.published_codes()
        for url in URLS:
            shown = self.client.get(url, {'locale': 'all'}, secure=True).json()
            self.assertEqual(shown['locales'], live)
        # The build fails here when a live Locale has no name for a code.
        for entry in lists.relationships('all')['relationships']:
            self.assertEqual(list(entry['names']), live)
        shown = lists.bases('all')
        for entry in [shown['compare'], *shown['schools'], *shown['countries']]:
            self.assertEqual(list(entry['names']), live)

    def test_no_locale_is_english_whatever_the_headers_ask(self):
        for url in URLS:
            response = self.client.get(url, secure=True, HTTP_ACCEPT_LANGUAGE='ar')
            self.assertEqual((response.json()['locales'], response['Content-Language']), (['en'], 'en'))

    def test_no_live_preset(self):
        with patch('presets.registry.basis_presets', return_value={}):
            self.assertEqual(self.get()['countries'], [])

    def test_unchecked_future_and_blocked_versions_never_appear(self):
        held = mixed_registry(self)
        with patch('presets.registry.default_registry', return_value=held):
            shown = self.get()
        self.assertEqual([(c['code'], [v['preset_version'] for v in c['versions']]) for c in shown['countries']],
                         [('sa', ['2025-02-21'])])


class AcceptedByCalculateTests(PublicApiTestCase):
    def test_every_relationship_is_accepted(self):
        for row in lists.relationships()['relationships']:
            with self.subTest(code=row['code']):
                self.answer(body(heirs(row['code'])))

    def test_every_basis_is_accepted(self):
        shown = lists.bases()
        entries = [shown['compare'], *shown['schools'], *shown['countries']]
        for country in shown['countries']:
            entries += [{'basis': {**country['basis'], 'preset_version': v['preset_version']}}
                        for v in country['versions']]
        for entry in entries:
            with self.subTest(basis=entry['basis']):
                result = self.answer(body(heirs('son'), basis=entry['basis']))
                reason = result.get('reason')
                if entry.get('supported') is False:
                    self.assertEqual(reason, 'school_not_supported')
                else:
                    self.assertNotIn(reason, ('school_not_supported', 'preset_unavailable'))


class ListErrorTests(PublicApiTestCase):
    def check(self, response, status, error):
        self.assertEqual((response.status_code, response.json()['error']), (status, error), response.content)
        self.assertEqual(response['Content-Language'], 'en')
        return response.json()

    def test_a_locale_that_is_not_live(self):
        for url in URLS:
            for locale in ('de', ''):
                with self.subTest(url=url, locale=locale):
                    shown = self.check(self.client.get(url, {'locale': locale}, secure=True), 400, 'unsupported_locale')
                    self.assertEqual(shown['candidates'], i18n.published_codes())

    def test_unknown_or_repeated_parameters(self):
        for url in URLS:
            for query, error in (('lang=fr', 'unknown_key'), ('format=xml', 'unknown_key'),
                                 ('format=json', 'unknown_key'), ('locale=fr&locale=en', 'invalid_request')):
                with self.subTest(url=url, query=query):
                    self.check(self.client.get(f'{url}?{query}', secure=True), 400, error)

    def test_wrong_method(self):
        for url in (*URLS, '/api/public/v1/openapi.json'):
            with self.subTest(url=url):
                response = self.client.post(url, {}, secure=True)
                shown = self.check(response, 405, 'method_not_allowed')
                self.assertEqual(shown['detail'], 'only GET is allowed')
                self.assertIn('GET', response['Allow'])

    def test_a_missing_name_gives_no_partial_list(self):
        for url, key in ((RELATIONSHIPS_URL, 'relationship.maternal_aunt'), (BASES_URL, 'school.jafari')):
            for missing in (True, False):
                real = i18n.catalog('fr')
                terms = dict(real.terms)
                if missing:
                    del terms[key]
                else:
                    terms[key] = type(real.terms[key])('  ', 'pending', {})
                broken = type(real)(real.schema_version, real.locale, terms)
                with self.subTest(url=url, missing=missing), \
                        patch('i18n.catalog', side_effect=lambda code: broken), \
                        self.assertLogs('mawareeth.public_api', 'ERROR'):
                    self.check(self.client.get(url, {'locale': 'fr'}, secure=True), 503, 'unavailable')

    def test_a_missing_territory_gives_no_partial_list(self):
        with patch('public_api.lists.Locale') as locale, self.assertLogs('mawareeth.public_api', 'ERROR'):
            locale.parse.return_value.territories = {}
            self.check(self.client.get(BASES_URL, secure=True), 503, 'unavailable')


class StatelessTests(PublicApiTestCase):
    def test_a_session_cookie_is_neither_read_nor_answered(self):
        client = Client(enforce_csrf_checks=True)
        client.cookies[settings.SESSION_COOKIE_NAME] = 'abcdefghijklmnopqrstuvwxyz012345'
        # SimpleTestCase fails the request on any query.
        for url in (*URLS, '/api/public/v1/openapi.json'):
            with self.subTest(url=url):
                response = client.get(url, secure=True)
                self.assertEqual(response.status_code, 200)
                self.assertFalse(response.cookies)
                self.assertIn('no-store', response['Cache-Control'])

    def test_the_log_holds_only_outcome_status_and_latency(self):
        for url, query in ((RELATIONSHIPS_URL, 'locale=fr'), (BASES_URL, 'secretparameter=Qadir')):
            with self.assertLogs('mawareeth.public_api', 'INFO') as logs:
                self.client.get(f'{url}?{query}', secure=True)
            self.assertRegex(logs.output[0], r'^INFO:mawareeth.public_api:public_api endpoint=(relationships|bases) '
                                             r'outcome=[a-z_]+ status=\d+ latency_ms=\d+$')
