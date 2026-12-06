"""Story 14.4: a live session Case can pin a Country version, and the preview and presets endpoint follow it.

The fixture is `zz@2026-01-01` (Beta, Hanbali default), loaded only with PRESETS_ALLOW_UNCHECKED."""
from dataclasses import replace
from unittest.mock import patch

from django.test import TransactionTestCase, override_settings

from api import anonymous_case
from api.tests import CASE_URL, InterviewHelpers
from presets import registry

PRESETS_URL = '/api/v1/presets/'
PREVIEW_URL = '/api/v1/case/preview/'
SAVED_URL = '/api/v1/saved-cases/'
PIN = {'kind': 'country', 'preset_id': 'zz', 'preset_version': '2026-01-01'}


def fixture_loaded(test):
    """Load the unchecked fixture for one test, and clear the registry's cache around it."""
    override = override_settings(PRESETS_ALLOW_UNCHECKED=True)
    override.enable()
    registry._build.cache_clear()
    test.addCleanup(registry._build.cache_clear)
    test.addCleanup(override.disable)


class CountryBase(InterviewHelpers, TransactionTestCase):
    def setUp(self):
        super().setUp()
        fixture_loaded(self)

    def basis(self, case, basis, **extra):
        return self.send('patch', CASE_URL, {'case_id': case['id'], 'basis': basis, **extra})

    def family(self):
        case = self.ready()
        self.assertEqual(self.heir(case, 'wife').status_code, 201)
        self.assertEqual(self.heir(case, 'son').status_code, 201)
        return case

    def preview(self, case, **extra):
        return self.client.get(f'{PREVIEW_URL}?case_id={case["id"]}', secure=True, **extra)


class PresetsEndpointTests(CountryBase):
    def test_lists_the_loaded_fixture_with_a_localized_name_and_date(self):
        response = self.client.get(PRESETS_URL, secure=True, headers={'Accept-Language': 'en'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Cache-Control'], 'max-age=0, no-cache, no-store, must-revalidate, private')
        choices = response.json()['choices']
        self.assertEqual(len(choices), 1)
        self.assertEqual({k: choices[0][k] for k in ('preset_id', 'preset_version', 'beta')},
                         {'preset_id': 'zz', 'preset_version': '2026-01-01', 'beta': True})
        self.assertEqual(choices[0]['version_label'], 'January 1, 2026')
        self.assertTrue(choices[0]['name'])
        arabic = self.client.get(PRESETS_URL, secure=True, headers={'Accept-Language': 'ar'}).json()['choices'][0]
        self.assertNotEqual(arabic['version_label'], choices[0]['version_label'])

    def test_an_empty_registry_lists_nothing(self):
        with override_settings(PRESETS_ALLOW_UNCHECKED=False):
            registry._build.cache_clear()
            response = self.client.get(PRESETS_URL, secure=True)
        self.assertEqual(response.json(), {'choices': []})

    def test_an_unexpected_error_is_a_503_without_choices(self):
        from unittest.mock import patch
        with patch('api.views.registry.choices', side_effect=RuntimeError('boom')):
            response = self.client.get(PRESETS_URL, secure=True)
        self.assertEqual(response.status_code, 503)
        self.assertNotIn('choices', response.json())


class SetBasisTests(CountryBase):
    def test_pin_then_back_to_compare_then_school(self):
        case = self.family()
        revision = self.live()['revision']
        pinned = self.basis(case, PIN)
        self.assertEqual(pinned.status_code, 200, pinned.content)
        body = pinned.json()['case']
        self.assertEqual(body['revision'], revision + 1)
        self.assertEqual(body['basis'], PIN)
        self.assertIsNone(body['madhab'])
        self.assertEqual(body['snapshot']['country'], {'preset_id': 'zz', 'preset_version': '2026-01-01'})
        self.assertEqual(self.stored()['country'], {'preset_id': 'zz', 'preset_version': '2026-01-01'})
        self.assertNotIn('basis', self.stored())
        back = self.basis(case, {'kind': 'compare'}).json()['case']
        self.assertEqual(back['basis'], {'kind': 'compare'})
        self.assertNotIn('country', back['snapshot'])
        self.assertNotIn('country', self.stored())
        self.basis(case, PIN)
        school = self.send('patch', CASE_URL, {'case_id': case['id'], 'madhab': 'hanafi'}).json()['case']
        self.assertEqual((school['madhab'], school['basis']), ('hanafi', {'kind': 'school', 'school': 'hanafi'}))
        self.assertNotIn('country', school)
        self.assertNotIn('country', self.stored())

    def test_a_school_basis_body_sets_the_school_and_clears_the_pin(self):
        case = self.family()
        self.basis(case, PIN)
        body = self.basis(case, {'kind': 'school', 'school': 'shafii'}).json()['case']
        self.assertEqual((body['madhab'], body['basis']['kind']), ('shafii', 'school'))
        self.assertNotIn('country', body)

    def refused(self, case, body, code=None):
        before = (self.stored(), self.live()['revision'])
        response = self.send('patch', CASE_URL, {'case_id': case['id'], **body})
        self.assertEqual(response.status_code, 400, response.content)
        if code:
            self.assertEqual(response.json()['code'], code)
        self.assertEqual((self.stored(), self.live()['revision']), before)

    def test_refusals_write_nothing(self):
        case = self.family()
        self.refused(case, {'basis': {**PIN, 'preset_version': '2025-01-01'}}, 'preset_unavailable')
        self.refused(case, {'basis': {**PIN, 'preset_id': 'qq'}}, 'preset_unavailable')
        self.refused(case, {'basis': {'kind': 'x'}}, 'invalid_basis')
        self.refused(case, {'basis': 'compare'}, 'invalid_basis')
        self.refused(case, {'basis': {'kind': 'compare'}, 'madhab': 'hanafi'}, 'invalid_basis')
        self.refused(case, {'basis': {'kind': 'school', 'school': 'ibadi'}}, 'invalid_basis')
        with override_settings(PRESETS_ALLOW_UNCHECKED=False):
            registry._build.cache_clear()
            self.refused(case, {'basis': PIN}, 'preset_unavailable')

    def test_a_stale_revision_conflicts_and_writes_nothing(self):
        case = self.family()
        before = self.stored()
        response = self.send('patch', CASE_URL, {'case_id': case['id'], 'basis': PIN, 'expected_revision': 1})
        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.stored(), before)

    def test_new_cases_start_on_compare_and_old_sessions_export_as_before(self):
        case = self.start()
        self.assertEqual(case['basis'], {'kind': 'compare'})
        self.assertNotIn('country', case['snapshot'])
        self.assertEqual(set(case['snapshot']), {'madhab', 'deceased', 'heirs', 'deaths'})

    def test_a_malformed_stored_pin_is_dropped_and_a_well_formed_one_kept(self):
        case = self.family()
        self.plant(country={'preset_id': 'ZZ', 'preset_version': 'x'})
        self.assertNotIn('country', self.live())
        self.plant(country={'preset_id': 'qq', 'preset_version': '2020-01-01'}, madhab='hanafi')
        live = self.live()
        self.assertEqual((live['madhab'], live['country']['preset_id']), (None, 'qq'))

    def test_metrics_record_kind_and_id_without_family_data(self):
        from metrics.models import DailyCount
        case = self.family()
        self.basis(case, PIN)
        self.basis(case, {'kind': 'compare'})
        rows = {(c.event, c.basis_kind, c.basis_id) for c in DailyCount.objects.filter(event='basis_chosen')}
        self.assertEqual(rows, {('basis_chosen', 'country', 'zz'), ('basis_chosen', 'compare', '')})


class CountryPreviewTests(CountryBase):
    def test_a_pinned_case_previews_under_the_preset_with_a_country_line_and_beta(self):
        case = self.family()
        self.basis(case, PIN)
        body = self.preview(case, headers={'Accept-Language': 'en'}).json()
        self.assertEqual((body['status'], body['madhab']), ('available', None))
        self.assertEqual(body['basis']['country'], {'preset_id': 'zz', 'preset_version': '2026-01-01'})
        presented = body['presented']
        self.assertEqual(presented['basis'], PIN)
        self.assertEqual(presented['school_line']['code'], 'country')
        self.assertIn('January 1, 2026', presented['school_line']['text'])
        self.assertEqual([n['code'] for n in presented['notices']], ['disclaimer', 'country_beta'])
        self.assertTrue(all(n['text'] for n in presented['notices']))
        self.assertNotIn('agreement', body)

    def test_country_result_shows_the_line_even_when_every_school_agrees(self):
        case = self.family()
        compare = self.preview(case).json()
        self.assertEqual(compare['presented']['school_line']['code'], 'same_in_all_schools')
        self.basis(case, PIN)
        self.assertEqual(self.preview(case).json()['presented']['school_line']['code'], 'country')

    def test_back_to_compare_restores_the_comparison(self):
        case = self.family()
        self.basis(case, PIN)
        self.basis(case, {'kind': 'compare'})
        body = self.preview(case).json()
        self.assertEqual(body['presented']['school_line']['code'], 'same_in_all_schools')
        self.assertEqual(body['basis'].get('country'), None)

    def test_a_pin_the_registry_no_longer_holds_is_unavailable_and_never_substituted(self):
        case = self.family()
        self.basis(case, PIN)
        with override_settings(PRESETS_ALLOW_UNCHECKED=False):
            registry._build.cache_clear()
            body = self.preview(case).json()
            self.assertEqual(self.live()['country']['preset_id'], 'zz')
        self.assertEqual({k: body[k] for k in ('status', 'reason', 'madhab', 'presented')},
                         {'status': 'unavailable', 'reason': 'preset_unavailable', 'madhab': None, 'presented': None})
        self.assertEqual(body['basis']['country']['preset_version'], '2026-01-01')

    def test_every_heir_of_a_pinned_answer_cites_the_default_school(self):
        case = self.family()
        self.basis(case, PIN)
        presented = self.preview(case, headers={'Accept-Language': 'en'}).json()['presented']
        heirs = [h for e in presented['evidence'] for h in e['heirs']]
        self.assertEqual(len(heirs), 2)
        for heir in heirs:
            self.assertEqual(heir['sources'], [{'key': None, 'kind': 'gap', 'text': 'Default School for gaps: Hanbali',
                                                'context': None}])

    def uncited(self, key):
        """The fixture's resolved version with `key` left out of its citations (the registry's own file is untouched)."""
        item = registry.resolve('zz', '2026-01-01')
        citations = {k: v for k, v in item.preset['citations'].items() if k != key}
        return replace(item, preset={**item.preset, 'citations': citations})

    def test_a_used_rule_without_a_citation_is_unavailable_and_logs_only_ids(self):
        # A grandfather with a brother is decided by the grandfather-with-siblings rule.
        case = self.start()
        self.deceased(case)
        for relationship in ('grandfather', 'brother'):
            self.assertEqual(self.heir(case, relationship).status_code, 201)
        self.basis(case, PIN)
        before = self.live()
        with patch('api.preview.registry.resolve', return_value=self.uncited('grandfather_with_siblings')) as resolved,                 self.assertLogs('api.preview', 'WARNING') as logged:
            response = self.preview(case)
        self.assertEqual(resolved.call_count, 1)
        body = response.json()
        self.assertEqual({k: body[k] for k in ('status', 'reason', 'madhab', 'presented')},
                         {'status': 'unavailable', 'reason': 'citation_missing', 'madhab': None, 'presented': None})
        self.assertEqual(body['basis']['country']['preset_id'], 'zz')
        self.assertEqual(logged.records[0].getMessage(), 'citation_missing preset=zz version=2026-01-01 key=grandfather_with_siblings')
        self.assertEqual(self.live(), before)

    def test_the_draft_pdf_of_an_uncited_case_is_a_409_and_the_case_is_untouched(self):
        case = self.start()
        self.deceased(case)
        for relationship in ('grandfather', 'brother'):
            self.assertEqual(self.heir(case, relationship).status_code, 201)
        self.basis(case, PIN)
        before = self.live()
        with patch('api.preview.registry.resolve', return_value=self.uncited('grandfather_with_siblings')):
            response = self.client.get('/api/v1/reports/draft/', {'case_id': case['id']}, secure=True)
        self.assertEqual(response.status_code, 409, response.content)
        self.assertEqual(response.json(), {'status': 'unavailable', 'reason': 'citation_missing'})
        self.assertEqual(self.live(), before)

    def test_a_pinned_case_is_not_saved_or_autosaved(self):
        from django.contrib.auth import get_user_model
        from api.models import SavedCase
        user = get_user_model().objects.create_user('owner', password='pw-for-test-only')
        self.client.force_login(user)
        case = self.family()
        self.basis(case, PIN)
        response = self.send('post', SAVED_URL, {'case_id': case['id'], 'name': 'Pinned'})
        self.assertEqual(response.status_code, 400, response.content)
        self.assertEqual(response.json()['code'], 'unsupported_content')
        self.assertEqual(SavedCase.objects.count(), 0)
        self.assertEqual(self.live()['country']['preset_id'], 'zz')

    def test_a_linked_case_pinned_later_is_not_autosaved(self):
        from django.contrib.auth import get_user_model
        from api.models import SavedCase
        user = get_user_model().objects.create_user('owner', password='pw-for-test-only')
        self.client.force_login(user)
        case = self.family()
        saved = self.send('post', SAVED_URL, {'case_id': case['id'], 'name': 'Linked'})
        self.assertIn(saved.status_code, (200, 201), saved.content)
        row = SavedCase.objects.get()
        before = (row.snapshot, row.revision)
        self.assertEqual(self.basis(case, PIN).status_code, 200)
        live = self.live()
        response = self.send('post', SAVED_URL + 'autosave/', {'case_id': live['id'], 'case_revision': live['revision']})
        self.assertEqual(response.status_code, 400, response.content)
        self.assertEqual(response.json()['code'], 'unsupported_content')
        row.refresh_from_db()
        self.assertEqual((row.snapshot, row.revision), before)

    def test_admissibility_follows_the_presets_school(self):
        case = self.start()
        self.deceased(case)
        self.basis(case, PIN)
        self.assertEqual(anonymous_case.case_school(self.live()), 'hanbali')
