"""Story 14.4: a live session Case can pin a Country version, and the preview and presets endpoint follow it.

The fixture is `zz@2026-01-01` (Beta, Hanbali default), loaded only with PRESETS_ALLOW_UNCHECKED."""
from dataclasses import replace
from unittest.mock import patch

from django.test import TransactionTestCase, override_settings

from api import anonymous_case
from api.tests import CASE_URL, DEATHS_URL, HEIRS_URL, InterviewHelpers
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

    def family(self, answered=True):
        case = self.ready()
        self.assertEqual(self.heir(case, 'wife').status_code, 201)
        self.assertEqual(self.heir(case, 'son').status_code, 201)
        if answered:
            self.answer_all(case)
        return case

    def answer(self, case, question, value, person=None):
        return self.send('patch', CASE_URL, {'case_id': case['id'],
                                             'answer': {'question': question, 'person': person, 'value': value}})

    def answer_all(self, case, person=None, **overrides):
        """Answer the four yes/no questions of an estate (no by default), plus any `overrides`."""
        for question in ('pregnancy', 'killing', 'mixed_religion', 'unknown_death_order'):
            response = self.answer(case, question, overrides.get(question, False), person)
            self.assertEqual(response.status_code, 200, response.content)

    def preview(self, case, **extra):
        return self.client.get(f'{PREVIEW_URL}?case_id={case["id"]}', secure=True, **extra)


class PresetsEndpointTests(CountryBase):
    def test_lists_the_loaded_fixture_with_a_localized_name_and_date(self):
        response = self.client.get(PRESETS_URL, secure=True, headers={'Accept-Language': 'en'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Cache-Control'], 'max-age=0, no-cache, no-store, must-revalidate, private')
        choices = [c for c in response.json()['choices'] if c['preset_id'] == 'zz']
        self.assertEqual({c['preset_id'] for c in response.json()['choices']},
                         {'ae', 'dz', 'eg', 'jo', 'lb', 'ma', 'sa', 'zy', 'zz'})  # zy, zz: fixtures
        self.assertEqual(len(choices), 1)
        self.assertEqual({k: choices[0][k] for k in ('preset_id', 'preset_version', 'beta')},
                         {'preset_id': 'zz', 'preset_version': '2026-01-01', 'beta': True})
        self.assertEqual(choices[0]['version_label'], 'January 1, 2026')
        self.assertTrue(choices[0]['name'])
        arabic = [c for c in self.client.get(PRESETS_URL, secure=True, headers={'Accept-Language': 'ar'}).json()['choices']
                  if c['preset_id'] == 'zz'][0]
        self.assertNotEqual(arabic['version_label'], choices[0]['version_label'])

    def test_production_lists_only_the_registered_versions(self):
        with override_settings(PRESETS_ALLOW_UNCHECKED=False):
            registry._build.cache_clear()
            response = self.client.get(PRESETS_URL, secure=True)
        self.assertEqual([(c['preset_id'], c['preset_version'], c['beta']) for c in response.json()['choices']],
                         [('ae', '2024-10-14', True), ('dz', '2005-06-22', True), ('eg', '2017-12-31', True), ('jo', '2019-07-02', True),
                          ('lb', '2025-05-01', True), ('ma', '2021-07-29', True), ('sa', '2025-02-21', True)])

    def test_an_empty_registry_lists_nothing(self):
        from unittest.mock import patch
        with patch('api.views.registry.choices', return_value=[]):
            response = self.client.get(PRESETS_URL, secure=True)
        self.assertEqual(response.json(), {'choices': []})

    def test_an_unexpected_error_is_a_503_without_choices(self):
        from unittest.mock import patch
        with patch('api.views.registry.choices', side_effect=RuntimeError('boom')):
            response = self.client.get(PRESETS_URL, secure=True)
        self.assertEqual(response.status_code, 503)
        self.assertNotIn('choices', response.json())


class AppliesFromTests(CountryBase):
    def test_the_served_date_is_applies_from_not_the_version_date(self):
        case = self.family()
        self.assertEqual(self.basis(case, PIN).status_code, 200)
        item = registry.resolve('zz', '2026-01-01')
        rule_set = replace(item.rule_set, settings={**item.rule_set.settings, 'applies_from': '2019-07-02'})
        with patch('api.preview.registry.resolve', return_value=replace(item, rule_set=rule_set)):
            fact = self.preview(case).json()['country_facts'][0]
        self.assertEqual((fact['question'], fact['date']), ('died_before_law', '2019-07-02'))


A_DATE, B_DATE = '1984-06-14', '2019-07-02'
# Temporary fixture versions: A, A2 with A's date, B with another one, N without any; then another country with A's
# date and with B's.
DATED = {('zz', '2026-01-01'): A_DATE, ('zz', '2026-02-01'): A_DATE, ('zz', '2026-03-01'): B_DATE,
         ('zz', '2026-04-01'): None, ('zy', '2026-01-01'): A_DATE, ('zy', '2026-03-01'): B_DATE}
A, A2, B, N, OTHER_A, OTHER_B = ({**PIN, 'preset_id': iso2, 'preset_version': version} for iso2, version in DATED)
COMPARE, SCHOOL = {'kind': 'compare'}, {'kind': 'school', 'school': 'hanafi'}


@override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=True)
class DateOfDeathAnswerTests(CountryBase):
    def setUp(self):
        super().setUp()
        registry_with_versions(self, tuple(DATED), DATED)

    def switch(self, case, basis):
        response = self.basis(case, basis)
        self.assertEqual(response.status_code, 200, response.content)

    def dated(self, case, value=False, **extra):
        return self.send('patch', CASE_URL, {'case_id': case['id'], 'answer': {
            'question': 'died_before_law', 'person': None, 'value': value, **extra}})

    def answered_under(self, basis, date):
        case = self.family()
        self.switch(case, basis)
        response = self.dated(case, date=date)
        self.assertEqual(response.status_code, 200, response.content)
        return case

    def stored_date_answers(self):
        return [a for a in self.stored().get('answers', []) if a['question'] == 'died_before_law']

    def assert_asked_again(self, case, date):
        self.assertEqual(self.stored_date_answers(), [])
        body = self.preview(case).json()
        self.assertEqual((body['status'], body['reason']), ('unavailable', 'facts_required'))
        self.assertEqual(body['presented']['rows'], [])
        fact = body['country_facts'][0]
        self.assertEqual((fact['question'], fact['value'], fact['date']), ('died_before_law', None, date))

    def test_another_date_is_asked_again_in_either_direction(self):
        for first, first_date, second, second_date in ((A, A_DATE, B, B_DATE), (B, B_DATE, A, A_DATE)):
            with self.subTest(first=first['preset_version']):
                case = self.answered_under(first, first_date)
                self.assertEqual(self.preview(case).json()['status'], 'available')
                self.switch(case, second)
                self.assert_asked_again(case, second_date)

    def test_the_same_date_keeps_the_answer(self):
        case = self.answered_under(A, A_DATE)
        for basis in (A, A2, A):
            self.switch(case, basis)
            self.assertEqual(self.stored_date_answers(),
                             [{'question': 'died_before_law', 'person': None, 'value': False}])
            self.assertEqual(self.preview(case).json()['status'], 'available')

    def test_another_country_keeps_the_answer_only_for_the_same_date(self):
        case = self.answered_under(A, A_DATE)
        self.switch(case, OTHER_A)
        self.assertEqual(self.stored_date_answers(), [{'question': 'died_before_law', 'person': None, 'value': False}])
        self.assertEqual(self.preview(case).json()['status'], 'available')
        self.switch(case, OTHER_B)
        self.assert_asked_again(case, B_DATE)

    def test_a_yes_is_kept_and_dropped_like_a_no(self):
        case = self.family()
        self.switch(case, A)
        self.assertEqual(self.dated(case, True, date=A_DATE).status_code, 200)
        yes = [{'question': 'died_before_law', 'person': None, 'value': True}]
        for same in (A2, OTHER_A):
            self.switch(case, same)
            self.assertEqual(self.stored_date_answers(), yes)
            self.assertEqual(self.preview(case).json()['reason'], 'death_before_law_unsupported')
        self.switch(case, OTHER_B)
        self.assert_asked_again(case, B_DATE)

    def test_clearing_needs_the_matching_date(self):
        case = self.answered_under(A, A_DATE)
        before = (self.stored(), self.live()['revision'])
        for extra in ({}, {'date': B_DATE}):
            with self.subTest(extra=extra):
                self.refused(case, self.dated(case, None, **extra), {'date': 'invalid'})
                self.assertEqual((self.stored(), self.live()['revision']), before)
        response = self.dated(case, None, date=A_DATE)
        self.assertEqual(response.status_code, 200, response.content)
        self.assert_asked_again(case, A_DATE)

    def test_another_basis_in_between_asks_again(self):
        case = self.answered_under(A, A_DATE)
        for between in (SCHOOL, COMPARE, N, 'madhab'):
            with self.subTest(between=between):
                if between == 'madhab':
                    response = self.send('patch', CASE_URL, {'case_id': case['id'], 'madhab': 'hanafi'})
                    self.assertEqual(response.status_code, 200, response.content)
                else:
                    self.switch(case, between)
                self.assertEqual(self.stored_date_answers(), [])
                self.switch(case, A)
                self.assert_asked_again(case, A_DATE)
                self.assertEqual(self.dated(case, date=A_DATE).status_code, 200)

    def test_an_old_version_that_no_longer_resolves_counts_as_another_date(self):
        case = self.answered_under(A, A_DATE)
        self.plant(country={'preset_id': 'qq', 'preset_version': '2020-01-01'})
        self.switch(case, A)
        self.assert_asked_again(case, A_DATE)

    def test_every_other_answer_is_kept(self):
        case = self.answered_under(A, A_DATE)
        others = [a for a in self.stored()['answers'] if a['question'] != 'died_before_law']
        self.assertIn('killing', [a['question'] for a in others])
        for basis in (B, SCHOOL, COMPARE):
            self.switch(case, basis)
            self.assertEqual(self.stored()['answers'], others)

    def refused(self, case, response, errors):
        self.assertEqual(response.status_code, 400, response.content)
        self.assertEqual(response.json()['errors'], errors)

    def test_a_wrong_or_missing_date_writes_nothing(self):
        case = self.family()
        self.switch(case, B)
        before = (self.stored(), self.live()['revision'])
        for extra in ({'date': A_DATE}, {}, {'date': None}, {'date': 20190702}):
            with self.subTest(extra=extra):
                self.refused(case, self.dated(case, **extra), {'date': 'invalid'})
                self.assertEqual((self.stored(), self.live()['revision']), before)

    def test_a_basis_without_a_dated_question_stores_no_date_answer(self):
        case = self.family()
        for basis in (N, SCHOOL, COMPARE):
            self.switch(case, basis)
            before = (self.stored(), self.live()['revision'])
            for extra in ({'date': A_DATE}, {}):
                with self.subTest(basis=basis, extra=extra):
                    self.refused(case, self.dated(case, **extra), {'date': 'invalid'})
                    self.assertEqual((self.stored(), self.live()['revision']), before)

    def test_no_other_question_accepts_a_date(self):
        case = self.family()
        self.switch(case, A)
        before = (self.stored(), self.live()['revision'])
        for date in (A_DATE, None):
            response = self.send('patch', CASE_URL, {'case_id': case['id'], 'answer': {
                'question': 'killing', 'person': None, 'value': True, 'date': date}})
            self.refused(case, response, {'answer': 'invalid'})
        self.assertEqual((self.stored(), self.live()['revision']), before)

    def test_a_saved_case_reopens_with_its_answer(self):
        from django.contrib.auth import get_user_model
        self.client.force_login(get_user_model().objects.create_user('date-owner', password='pw-for-test-only'))
        case = self.answered_under(A, A_DATE)
        answers = self.stored()['answers']
        saved = self.send('post', SAVED_URL, {'case_id': case['id'], 'name': 'Dated'})
        self.assertEqual(saved.status_code, 201, saved.content)
        self.send('post', CASE_URL, {'replace': True, 'case_id': case['id']})
        opened = self.send('post', f'{SAVED_URL}{saved.json()["id"]}/open/', {})
        self.assertEqual(opened.status_code, 200, opened.content)
        self.assertEqual(self.stored()['answers'], answers)
        self.assertEqual(self.preview(opened.json()['case']).json()['status'], 'available')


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
        self.answer_all(case)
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
        self.answer_all(case)
        self.basis(case, PIN)
        before = self.live()
        with patch('api.preview.registry.resolve', return_value=self.uncited('grandfather_with_siblings')):
            response = self.client.get('/api/v1/reports/draft/', {'case_id': case['id']}, secure=True)
        self.assertEqual(response.status_code, 409, response.content)
        self.assertEqual(response.json(), {'status': 'unavailable', 'reason': 'citation_missing'})
        self.assertEqual(self.live(), before)

    @override_settings(SNAPSHOT_WRITE_VERSION=1)
    def test_a_pinned_case_is_not_saved_or_autosaved_under_writer_1(self):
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

    @override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=True)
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
        self.assertEqual(response.status_code, 409, response.content)
        self.assertEqual(response.json()['code'], 'pin_changed')
        row.refresh_from_db()
        self.assertEqual((row.snapshot, row.revision), before)

    def test_admissibility_follows_the_presets_rules(self):
        case = self.start()
        self.deceased(case)
        self.basis(case, PIN)
        self.assertIs(anonymous_case.case_rules(self.live()), registry.resolve('zz', '2026-01-01').rule_set)

    def test_a_country_override_drives_the_blocked_labels(self):
        # Saudi law (art. 212): the grandfather excludes the full siblings; its default School, Hanbali, lets them share.
        case = self.start()
        self.deceased(case)
        for relationship in ('mother', 'grandfather', 'brother'):  # sisters are offered at the mother
            self.assertEqual(self.heir(case, relationship).status_code, 201)

        def labels():
            live = self.live()
            brother = next(h for h in live['heirs'] if h['relationship'] == 'brother')
            offered = {o['blocked'] for entries in live['placement'].values() for o in entries
                       if o['relationship'] == 'sister'}
            return ('sister' in live['heir_options']['blocked'], 'sister' in brother['edit_options']['blocked'], offered)

        self.basis(case, {'kind': 'school', 'school': 'hanbali'})
        self.assertEqual(labels(), (False, False, {False}))
        self.assertEqual(self.basis(case, {'kind': 'country', 'preset_id': 'sa', 'preset_version': '2025-02-21'}).status_code, 200)
        self.assertEqual(labels(), (True, True, {True}))

    def test_a_version_no_longer_resolved_blocks_nothing(self):
        case = {'country': {'preset_id': 'sa', 'preset_version': '1999-01-01'}}
        self.assertIsNone(anonymous_case.case_rules(case))


def registry_with_versions(test, versions=('2026-01-01', '2026-06-01'), dates=None):
    """Make the default registry hold the fixture under each of `versions` (a temp copy; no merged file changes).
    A version is a date of `zz`, or an (id, date) pair. `dates` gives a version an `applies_from`."""
    import tempfile
    from pathlib import Path
    from django.conf import settings
    source = (Path(settings.BASE_DIR) / 'presets' / 'testing' / 'zz' / '2026-01-01.toml').read_text(encoding='utf-8')
    directory = tempfile.TemporaryDirectory()
    test.addCleanup(directory.cleanup)
    for key in versions:
        iso2, version = key if isinstance(key, tuple) else ('zz', key)
        folder = Path(directory.name) / 'testing' / iso2
        folder.mkdir(parents=True, exist_ok=True)
        text = source.replace('id = "zz"', f'id = "{iso2}"').replace('version = "2026-01-01"', f'version = "{version}"')
        date = (dates or {}).get(key)
        if date:
            text = text.replace('[settings]', f'[settings]\napplies_from = "{date}"')
        (folder / f'{version}.toml').write_text(text, encoding='utf-8')
    built = registry.Registry(Path(directory.name) / 'none', testing_root=Path(directory.name) / 'testing',
                              allow_unchecked=True)
    patcher = patch('presets.registry.default_registry', return_value=built)
    patcher.start()
    test.addCleanup(patcher.stop)


@override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=True)
class PinnedSavedCaseTests(CountryBase):
    def setUp(self):
        super().setUp()
        from django.contrib.auth import get_user_model
        self.owner = get_user_model().objects.create_user('pin-owner', password='pw-for-test-only')
        self.client.force_login(self.owner)

    def save(self, case, **extra):
        return self.send('post', SAVED_URL, {'case_id': case['id'], **extra})

    def pinned_row(self):
        from api.models import SavedCase
        case = self.family()
        self.assertEqual(self.basis(case, PIN).status_code, 200)
        self.assertEqual(self.save(case, name='Pinned').status_code, 201)
        return case, SavedCase.objects.get()

    def test_a_pin_is_saved_in_schema_2_as_a_country_basis(self):
        case, row = self.pinned_row()
        self.assertEqual(row.schema_version, 2)
        self.assertEqual(row.snapshot['basis'], PIN)
        self.assertEqual(set(row.snapshot), {'deceased', 'family', 'basis'})

    @override_settings(SNAPSHOT_WRITE_VERSION=1)
    def test_writer_1_refuses_and_writes_nothing(self):
        from api.models import SavedCase
        case = self.family()
        self.assertEqual(self.basis(case, PIN).status_code, 200)
        response = self.save(case)
        self.assertEqual((response.status_code, response.json()['code']), (400, 'unsupported_content'))
        self.assertEqual(SavedCase.objects.count(), 0)

    def test_reopening_restores_the_pin(self):
        case, row = self.pinned_row()
        self.send('post', CASE_URL, {'replace': True, 'case_id': case['id']})
        opened = self.send('post', f'{SAVED_URL}{row.pk}/open/', {})
        self.assertEqual(opened.status_code, 200, opened.content)
        self.assertEqual(opened.json()['case']['basis'], PIN)
        self.assertEqual(self.live()['country'], {'preset_id': 'zz', 'preset_version': '2026-01-01'})
        body = self.preview(opened.json()['case']).json()
        self.assertEqual(body['status'], 'available')

    def test_the_list_carries_the_pin_and_null_for_a_school_row(self):
        school = self.family()
        self.assertEqual(self.send('patch', CASE_URL, {'case_id': school['id'], 'basis': {'kind': 'school', 'school': 'hanafi'}}).status_code, 200)
        self.assertEqual(self.save(school, name='School').status_code, 201)
        self.assertEqual(self.send('post', CASE_URL, {'replace': True, 'case_id': school['id']}).status_code, 201)
        pinned = self.family()
        self.assertEqual(self.basis(pinned, PIN).status_code, 200)
        self.assertEqual(self.save(pinned, name='Pinned').status_code, 201)
        listed = self.client.get(SAVED_URL, secure=True, headers={'Accept-Language': 'en'}).json()['cases']
        by_name = {item['name']: item for item in listed}
        self.assertEqual(by_name['Pinned']['country'], {'preset_id': 'zz', 'preset_version': '2026-01-01', 'version_label': 'January 1, 2026'})
        self.assertIsNone(by_name['School']['country'])
        self.assertEqual(by_name['School']['madhab'], 'hanafi')

    def test_no_newer_version_means_no_offer(self):
        case = self.family()
        self.basis(case, PIN)
        update = self.preview(case, headers={'Accept-Language': 'en'}).json()['country_update']
        self.assertIsNone(update['newer'])
        self.assertEqual(update['pinned'], {'preset_id': 'zz', 'preset_version': '2026-01-01',
                                            'version_label': 'January 1, 2026'})

    def test_a_school_case_has_no_country_update(self):
        case = self.family()
        self.assertNotIn('country_update', self.preview(case).json())

    def test_a_newer_eligible_version_is_offered_but_never_used(self):
        registry_with_versions(self)
        case = self.family()
        self.basis(case, PIN)
        body = self.preview(case, headers={'Accept-Language': 'en'}).json()
        self.assertEqual(body['country_update']['newer']['preset_version'], '2026-06-01')
        self.assertEqual(body['presented']['basis']['preset_version'], '2026-01-01')
        self.assertEqual(self.live()['country']['preset_version'], '2026-01-01')

    def test_a_future_dated_version_never_counts(self):
        registry_with_versions(self, ('2026-01-01', '2099-01-01'))
        case = self.family()
        self.basis(case, PIN)
        self.assertIsNone(self.preview(case).json()['country_update']['newer'])

    def test_registry_newer_ignores_ineligible_and_older(self):
        registry_with_versions(self)
        self.assertEqual(registry.newer('zz', '2026-01-01').version, '2026-06-01')
        self.assertIsNone(registry.newer('zz', '2026-06-01'))
        self.assertIsNone(registry.newer('qq', '2026-01-01'))

    def test_recalculate_then_autosave_waits_for_an_explicit_save(self):
        registry_with_versions(self)
        case, row = self.pinned_row()
        revision = self.live()['revision']
        newer = {**PIN, 'preset_version': '2026-06-01'}
        response = self.basis(case, newer)
        self.assertEqual(response.status_code, 200, response.content)
        live = self.live()
        self.assertEqual(live['revision'], revision + 1)
        self.assertEqual(self.preview(case).json()['presented']['basis']['preset_version'], '2026-06-01')
        row.refresh_from_db()
        before = (row.snapshot, row.revision)
        self.assertEqual(before[0]['basis'], PIN)
        autosave = self.send('post', SAVED_URL + 'autosave/', {'case_id': live['id'], 'case_revision': live['revision']})
        self.assertEqual((autosave.status_code, autosave.json()['code']), (409, 'pin_changed'))
        row.refresh_from_db()
        self.assertEqual((row.snapshot, row.revision), before)
        saved = self.save(case)
        self.assertEqual(saved.status_code, 200, saved.content)
        row.refresh_from_db()
        self.assertEqual(row.snapshot['basis'], newer)
        self.assertEqual(row.revision, before[1] + 1)
        live = self.live()
        again = self.send('post', SAVED_URL + 'autosave/', {'case_id': live['id'], 'case_revision': live['revision']})
        self.assertEqual(again.status_code, 200, again.content)

    def test_autosave_without_a_pin_change_still_works(self):
        case, row = self.pinned_row()
        self.assertEqual(self.heir(case, 'mother').status_code, 201)
        live = self.live()
        response = self.send('post', SAVED_URL + 'autosave/', {'case_id': live['id'], 'case_revision': live['revision']})
        self.assertEqual(response.status_code, 200, response.content)

    def test_an_unavailable_pin_opens_and_substitutes_nothing(self):
        case, row = self.pinned_row()
        self.send('post', CASE_URL, {'replace': True, 'case_id': case['id']})
        with override_settings(PRESETS_ALLOW_UNCHECKED=False):
            registry._build.cache_clear()
            opened = self.send('post', f'{SAVED_URL}{row.pk}/open/', {})
            self.assertEqual(opened.status_code, 200, opened.content)
            body = self.preview(opened.json()['case']).json()
        self.assertEqual((body['status'], body['reason'], body['presented']), ('unavailable', 'preset_unavailable', None))
        self.assertEqual(body['country_update']['pinned']['preset_version'], '2026-01-01')
        self.assertIsNone(body['country_update']['newer'])
        self.assertEqual(self.live()['country']['preset_version'], '2026-01-01')

    def test_shared_view_and_pdf_carry_the_pin_and_the_newer_version(self):
        from api import sharing
        from api.models import ShareLink
        from reports.report import render_html
        registry_with_versions(self)
        case, row = self.pinned_row()
        share, token = sharing.issue(row, ShareLink.PUBLIC, self.owner)
        view = self.send('post', '/api/v1/shares/view/', {'token': token})
        self.assertEqual(view.status_code, 200, view.content)
        body = view.json()['preview']
        self.assertEqual(body['country_update']['newer']['preset_version'], '2026-06-01')
        self.assertEqual(view.json()['case']['country']['preset_version'], '2026-01-01')
        row.refresh_from_db()
        self.assertEqual(row.snapshot['basis'], PIN)
        with patch('reports.views.render_pdf', side_effect=lambda c, b: render_html(c, b).encode()) as render:
            response = self.client.post('/api/v1/shares/report/', {'token': token}, format='json', secure=True,
                                        headers={**self.csrf(self.client), 'Accept-Language': 'en'})
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertIn('Version: zz 2026-01-01', html)
        self.assertIn('A newer version exists:', html)
        self.assertEqual(render.call_count, 1)


YES_NO = ('pregnancy', 'killing', 'mixed_religion', 'unknown_death_order')
ZY_PIN = {'kind': 'country', 'preset_id': 'zy', 'preset_version': '2026-01-01'}


def registry_with_sect(test):
    """Make the default registry hold the fixture and a copy that asks the Lebanon sect question (`zy`)."""
    import tempfile
    from pathlib import Path
    from django.conf import settings
    source = (Path(settings.BASE_DIR) / 'presets' / 'testing' / 'zz' / '2026-01-01.toml').read_text(encoding='utf-8')
    directory = tempfile.TemporaryDirectory()
    test.addCleanup(directory.cleanup)
    for preset_id, text in (('zz', source),
                            ('zy', source.replace('id = "zz"', 'id = "zy"').replace('default_school = "hanbali"', 'default_school = "hanafi"')
                                   .replace('[settings]\n', '[settings]\nsect = "sunni_only"\n'))):
        folder = Path(directory.name) / 'testing' / preset_id
        folder.mkdir(parents=True)
        (folder / '2026-01-01.toml').write_text(text, encoding='utf-8')
    built = registry.Registry(Path(directory.name) / 'none', testing_root=Path(directory.name) / 'testing',
                              allow_unchecked=True)
    patcher = patch('presets.registry.default_registry', return_value=built)
    patcher.start()
    test.addCleanup(patcher.stop)


class CountryFactsTests(CountryBase):
    """Story 14.7: a Country asks the facts its law needs and refuses what it does not cover."""

    def pinned(self, answered=False, pin=PIN):
        case = self.family(answered=answered)
        self.assertEqual(self.basis(case, pin).status_code, 200)
        return case

    def body(self, case):
        return self.preview(case, headers={'Accept-Language': 'en'}).json()

    def assertNoShares(self, body):
        self.assertEqual(body['status'], 'unavailable')
        presented = body['presented']
        self.assertEqual(presented['state'], 'refused')
        self.assertEqual(presented['rows'], [])
        self.assertIsNone(presented.get('totals'))
        self.assertEqual([r['reason'] for r in presented['refusals']], [body['reason']])
        self.assertTrue(presented['refusals'][0]['text'])

    def test_missing_facts_refuse_and_list_the_questions(self):
        case = self.pinned()
        body = self.body(case)
        self.assertEqual(body['reason'], 'facts_required')
        self.assertNoShares(body)
        self.assertEqual(body['country_facts'], [{'question': q, 'person': None, 'options': [True, False], 'value': None}
                                                 for q in YES_NO])
        self.assertNotIn('shares', body)

    def test_all_false_gives_the_same_shares_as_before(self):
        case = self.pinned(answered=True)
        body = self.body(case)
        self.assertEqual(body['status'], 'available')
        self.assertEqual([row['share']['fraction'] for row in body['presented']['rows']],
                         [{'numerator': 1, 'denominator': 8}, {'numerator': 7, 'denominator': 8}])
        self.assertEqual([f['value'] for f in body['country_facts']], [False] * 4)

    def test_each_situation_refuses_and_a_change_back_calculates_again(self):
        case = self.pinned(answered=True)
        for question in YES_NO:
            with self.subTest(question=question):
                self.assertEqual(self.answer(case, question, True).status_code, 200)
                body = self.body(case)
                self.assertEqual(body['reason'], f'{question}_unsupported')
                self.assertNoShares(body)
                self.assertEqual(self.answer(case, question, False).status_code, 200)
                self.assertEqual(self.body(case)['status'], 'available')

    def test_clearing_an_answer_asks_again(self):
        case = self.pinned(answered=True)
        revision = self.live()['revision']
        response = self.answer(case, 'killing', None)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['case']['revision'], revision + 1)
        self.assertEqual(self.body(case)['reason'], 'facts_required')
        self.assertEqual(len(self.live()['answers']), 3)

    def test_a_lone_wife_leaves_part_with_no_heir(self):
        case = self.ready()
        self.assertEqual(self.heir(case, 'wife').status_code, 201)
        self.answer_all(case)
        self.basis(case, PIN)
        body = self.body(case)
        self.assertEqual(body['reason'], 'no_heirs_unsupported')
        self.assertNoShares(body)

    def test_the_sect_question_comes_first_and_every_answer_is_handled(self):
        registry_with_sect(self)
        case = self.pinned(answered=True, pin=ZY_PIN)
        body = self.body(case)
        self.assertEqual(body['reason'], 'facts_required')
        self.assertEqual([f['question'] for f in body['country_facts']], ['sect', *YES_NO])
        self.assertEqual(body['country_facts'][0]['options'], ['sunni', 'shia', 'other_religion', 'unknown'])
        revision = self.live()['revision']
        for value, reason in (('shia', 'sect_shia_unsupported'), ('other_religion', 'sect_other_religion'),
                              ('unknown', 'sect_unknown'), ('sunni', None)):
            with self.subTest(value=value):
                self.assertEqual(self.answer(case, 'sect', value).status_code, 200)
                body = self.body(case)
                if reason:
                    self.assertEqual(body['reason'], reason)
                    self.assertNoShares(body)
                else:
                    self.assertEqual(body['status'], 'available')
        self.assertEqual(self.live()['revision'], revision + 4)

    def test_a_later_estate_is_asked_its_own_questions_and_a_gap_refuses_the_whole_case(self):
        case = self.ready()
        for relationship in ('wife', 'son', 'son'):
            self.assertEqual(self.heir(case, relationship).status_code, 201)
        self.answer_all(case)
        son = self.live()['heirs'][1]['id']
        self.assertEqual(self.send('post', DEATHS_URL, {'case_id': case['id'], 'heir_id': son}).status_code, 201)
        self.basis(case, PIN)
        body = self.body(case)
        self.assertEqual(body['reason'], 'facts_required')
        self.assertNoShares(body)
        later = [f for f in body['country_facts'] if f['person'] is not None]
        self.assertEqual([(f['question'], f['person'], f['value']) for f in later], [(q, son, None) for q in YES_NO])
        self.answer_all(case, person=son)
        self.assertEqual(self.body(case)['status'], 'available')
        self.assertEqual(self.answer(case, 'killing', True, son).status_code, 200)
        self.assertEqual(self.body(case)['reason'], 'killing_unsupported')

    def test_removing_a_later_estate_drops_its_answers_and_keeps_the_root_ones(self):
        case = self.ready()
        for relationship in ('wife', 'son', 'son'):
            self.assertEqual(self.heir(case, relationship).status_code, 201)
        self.answer_all(case)
        son = self.live()['heirs'][1]['id']
        self.assertEqual(self.send('post', DEATHS_URL, {'case_id': case['id'], 'heir_id': son}).status_code, 201)
        self.answer_all(case, person=son)
        self.assertEqual(len(self.live()['answers']), 8)
        done = self.send('delete', f'{DEATHS_URL}{son}/', {'case_id': case['id'], 'confirm_cascade': 'true'})
        self.assertEqual(done.status_code, 200, done.content)
        self.assertEqual([a['person'] for a in self.live()['answers']], [None] * 4)

    def test_removing_the_deceased_heir_drops_its_answers(self):
        case = self.ready()
        for relationship in ('wife', 'son', 'son'):
            self.assertEqual(self.heir(case, relationship).status_code, 201)
        son = self.live()['heirs'][1]['id']
        self.assertEqual(self.send('post', DEATHS_URL, {'case_id': case['id'], 'heir_id': son}).status_code, 201)
        self.answer_all(case, person=son)
        removed = self.send('delete', f'{HEIRS_URL}{son}/', {'case_id': case['id'], 'confirm_cascade': 'true'})
        self.assertEqual(removed.status_code, 200, removed.content)
        self.assertNotIn('answers', self.live())

    def test_answers_are_sorted_by_estate_then_question(self):
        case = self.family(answered=False)
        for question in reversed(YES_NO):
            self.answer(case, question, False)
        self.assertEqual([a['question'] for a in self.live()['answers']], list(YES_NO))

    def test_invalid_input_is_a_400_and_writes_nothing(self):
        case = self.family()
        before = (self.stored(), self.live()['revision'])
        for answer, field in (({'question': 'sect', 'person': None, 'value': 'maybe'}, 'value'),
                              ({'question': 'pregnancy', 'person': None, 'value': 'yes'}, 'value'),
                              ({'question': 'pregnancy', 'person': None, 'value': 1}, 'value'),
                              ({'question': 'nope', 'person': None, 'value': True}, 'question'),
                              ({'question': 'killing', 'person': 'nobody', 'value': True}, 'person'),
                              ({'question': 'killing', 'person': ['x'], 'value': True}, 'person')):
            with self.subTest(answer=answer):
                response = self.send('patch', CASE_URL, {'case_id': case['id'], 'answer': answer})
                self.assertEqual(response.status_code, 400, response.content)
                self.assertEqual(response.json()['errors'], {field: 'invalid'})
                self.assertEqual((self.stored(), self.live()['revision']), before)
        for answer in ('x', {'question': 'killing'}, {'question': 'killing', 'person': None, 'value': True, 'x': 1}):
            response = self.send('patch', CASE_URL, {'case_id': case['id'], 'answer': answer})
            self.assertEqual((response.status_code, response.json()['errors']), (400, {'answer': 'invalid'}))
            self.assertEqual((self.stored(), self.live()['revision']), before)

    def test_a_basis_and_an_answer_together_are_refused_and_write_nothing(self):
        case = self.family()
        before = (self.stored(), self.live()['revision'])
        response = self.send('patch', CASE_URL, {
            'case_id': case['id'], 'basis': PIN, 'answer': {'question': 'killing', 'person': None, 'value': True}})
        self.assertEqual((response.status_code, response.json()['code']), (400, 'invalid_basis'))
        self.assertEqual((self.stored(), self.live()['revision']), before)

    def test_a_stale_revision_conflicts_and_writes_nothing(self):
        case = self.family()
        before = self.stored()
        response = self.send('patch', CASE_URL, {
            'case_id': case['id'], 'expected_revision': 1,
            'answer': {'question': 'killing', 'person': None, 'value': True}})
        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.stored(), before)

    def test_a_missing_case_is_a_404_and_another_case_conflicts(self):
        response = self.send('patch', CASE_URL, {'case_id': 'x', 'expected_revision': 1,
                                                 'answer': {'question': 'killing', 'person': None, 'value': True}})
        self.assertEqual(response.status_code, 404)
        case = self.family()
        response = self.send('patch', CASE_URL, {'case_id': 'other', 'expected_revision': self.live()['revision'],
                                                 'answer': {'question': 'killing', 'person': None, 'value': True}})
        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.live()['id'], case['id'])

    def test_a_school_or_compare_case_has_no_facts_and_ignores_stored_answers(self):
        case = self.family(answered=False)
        plain = self.preview(case).json()
        self.assertNotIn('country_facts', plain)
        self.answer_all(case, killing=True)
        again = self.preview(case).json()
        self.assertEqual({k: v for k, v in again.items() if k != 'revision'}, {k: v for k, v in plain.items() if k != 'revision'})
        self.send('patch', CASE_URL, {'case_id': case['id'], 'madhab': 'hanafi'})
        school = self.preview(case).json()
        self.assertNotIn('country_facts', school)
        self.assertEqual(school['status'], 'available')

    def test_answers_are_kept_whatever_the_basis_is(self):
        case = self.pinned(answered=True)
        self.basis(case, {'kind': 'compare'})
        self.assertEqual(len(self.live()['answers']), 4)
        self.basis(case, PIN)
        self.assertEqual(self.body(case)['status'], 'available')

    def test_restore_replaces_the_answers_wholesale(self):
        from api.test_case_commands import RESTORE_URL
        case = self.family(answered=False)
        snapshot = anonymous_case.export_snapshot(anonymous_case.read_snapshot(
            {k: v for k, v in self.stored().items()}, 'x', 'y'))
        self.assertNotIn('answers', snapshot)
        self.answer_all(case)
        self.assertEqual(len(self.live()['answers']), 4)
        response = self.send('post', RESTORE_URL, {'case_id': case['id'], 'snapshot': snapshot})
        self.assertEqual(response.status_code, 200, response.content)
        self.assertNotIn('answers', response.json()['case'])
        self.answer_all(case)
        withs = anonymous_case.export_snapshot(self.live())
        self.assertEqual(len(withs['answers']), 4)
        self.send('post', RESTORE_URL, {'case_id': case['id'], 'snapshot': snapshot})
        response = self.send('post', RESTORE_URL, {'case_id': case['id'], 'snapshot': withs})
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(len(response.json()['case']['answers']), 4)

    def test_no_answer_value_is_logged(self):
        registry_with_sect(self)
        case = self.pinned(answered=True, pin=ZY_PIN)
        with self.assertLogs(level='DEBUG') as logs:
            self.assertEqual(self.answer(case, 'sect', 'other_religion').status_code, 200)
            self.assertEqual(self.answer(case, 'killing', True).status_code, 200)
            self.body(case)
        text = '\n'.join(record.getMessage() for record in logs.records)
        self.assertNotIn('other_religion', text)
        self.assertNotIn('killing', text)

    def test_the_draft_pdf_of_a_facts_required_case_is_a_409(self):
        case = self.pinned()
        response = self.client.get('/api/v1/reports/draft/', {'case_id': case['id']}, secure=True)
        self.assertEqual(response.status_code, 409, response.content)
        self.assertEqual(response.json(), {'status': 'unavailable', 'reason': 'facts_required'})


@override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=True)
class SavedAnswersTests(CountryBase):
    def setUp(self):
        super().setUp()
        from django.contrib.auth import get_user_model
        self.owner = get_user_model().objects.create_user('facts-owner', password='pw-for-test-only')
        self.client.force_login(self.owner)

    def test_answers_round_trip_through_save_reopen_and_share(self):
        from api import sharing
        from api.models import SavedCase, ShareLink
        case = self.family()
        self.basis(case, PIN)
        self.assertEqual(self.answer(case, 'pregnancy', True).status_code, 200)
        saved = self.send('post', SAVED_URL, {'case_id': case['id'], 'name': 'Answers'})
        self.assertEqual(saved.status_code, 201, saved.content)
        row = SavedCase.objects.get()
        self.assertEqual(row.snapshot['family']['answers'][0], {'question': 'pregnancy', 'person': None, 'value': True})
        self.send('post', CASE_URL, {'replace': True, 'case_id': case['id']})
        opened = self.send('post', f'{SAVED_URL}{row.pk}/open/', {})
        self.assertEqual(opened.status_code, 200, opened.content)
        self.assertEqual(len(self.live()['answers']), 4)
        self.assertEqual(self.body_of(opened.json()['case'])['reason'], 'pregnancy_unsupported')
        share, token = sharing.issue(row, ShareLink.PUBLIC, self.owner)
        view = self.send('post', '/api/v1/shares/view/', {'token': token})
        self.assertEqual(view.status_code, 200, view.content)
        shown = view.json()['preview']
        self.assertEqual((shown['status'], shown['reason']), ('unavailable', 'pregnancy_unsupported'))
        self.assertEqual(shown['presented']['rows'], [])

    def body_of(self, case):
        return self.preview(case, headers={'Accept-Language': 'en'}).json()

    @override_settings(SNAPSHOT_WRITE_VERSION=1)
    def test_writer_1_refuses_to_save_answers_and_writes_nothing(self):
        from api.models import SavedCase
        case = self.family()
        response = self.send('post', SAVED_URL, {'case_id': case['id'], 'name': 'Answers'})
        self.assertEqual((response.status_code, response.json()['code']), (400, 'unsupported_content'))
        self.assertEqual(SavedCase.objects.count(), 0)
        self.assertEqual(len(self.live()['answers']), 4)
