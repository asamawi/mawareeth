"""Story 15.6: the live bequest laws a School or compare result offers when it omits eligible descendants.

The registry is a temp one: the real `eg` file with a synthetic passing checklist (`presets.test_egypt` helpers),
and `zy` (unchecked, synthetic bequest rules) loaded with PRESETS_ALLOW_UNCHECKED."""
import logging
import time
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TransactionTestCase, override_settings

import i18n
from api import anonymous_case, preview as preview_module
from api.models import SavedCase
from api.tests import CASE_URL, DECEASED_URL, HEIRS_URL, InterviewHelpers
from calc.adapters import basis_from_madhab, family_from_session
from engine import calculate, contracts as c
from presentation import outcome as evaluate_outcome
from presets import registry
from presets.registry import Registry
from presets.test_egypt import CaptureLogs, ROOT, VERSION, VERSION_PATH, passing_checklist

import datetime
import shutil
import tempfile
from pathlib import Path

EG = {'kind': 'country', 'preset_id': 'eg', 'preset_version': VERSION}
EG_PIN = {'preset_id': 'eg', 'preset_version': VERSION}
ZY_PIN = {'preset_id': 'zy', 'preset_version': '2026-01-01'}
QUESTIONS = ('pregnancy', 'killing', 'mixed_religion', 'unknown_death_order')
OFFSETS = (('gift', 'G'), ('bequest', 'G'), ('gift', 'H'), ('bequest', 'H'))
RESTORE_URL = '/api/v1/case/restore/'
SAVED_URL = '/api/v1/saved-cases/'
PREVIEW_URL = '/api/v1/case/preview/'
NAME = 'Qadir Hiddenname'


def registry_of(test, with_eg=True, unchecked=False):
    """Make the default registry a temp one: the real Egypt file (synthetic checklist) and/or the unchecked fixtures."""
    directory = tempfile.TemporaryDirectory()
    test.addCleanup(directory.cleanup)
    if with_eg:
        folder = Path(directory.name) / 'eg'
        folder.mkdir()
        shutil.copy(VERSION_PATH, folder / f'{VERSION}.toml')
        (folder / f'{VERSION}.checklist.toml').write_text(passing_checklist(), encoding='utf-8')
    built = Registry(directory.name, testing_root=ROOT / 'testing', allow_unchecked=unchecked)
    test.assertEqual(built.problems_on(datetime.date.today()), ())
    patcher = patch('presets.registry.default_registry', return_value=built)
    patcher.start()
    test.addCleanup(patcher.stop)
    return built


class Base(InterviewHelpers, TransactionTestCase):
    def setUp(self):
        super().setUp()
        registry._build.cache_clear()
        self.addCleanup(registry._build.cache_clear)
        self.owner = get_user_model().objects.create_user('prompt-owner', password='pw-for-test-only')
        self.client.force_login(self.owner)

    def uj1(self, madhab=None, estate='36000', kind='full', answered=False):
        """UJ-1 ('full'): male deceased; wife, daughter, son, and a predeceased son K with a son and a daughter.
        'plain' is wife and son only; 'grandson' is wife and K with only a son G (no living son)."""
        case = self.ready()
        self.assertEqual(self.deceased(case, estate=estate).status_code, 200)
        relationships = {'full': ('wife', 'son', 'daughter', 'son'), 'plain': ('wife', 'son'),
                         'grandson': ('wife', 'son')}[kind]
        for relationship in relationships:
            self.assertEqual(self.heir(case, relationship, **({'name': NAME} if relationship == 'wife' else {})
                                       ).status_code, 201)
        self.ids = {}
        if kind != 'plain':
            karim = [h for h in self.live()['heirs'] if h['relationship'] == 'son'][-1]['id']
            edit = self.send('put', f'{HEIRS_URL}{karim}/', {
                'case_id': case['id'], 'relationship': 'son', 'status': 'died_before_or_with'})
            self.assertEqual(edit.status_code, 200, edit.content)
            for relationship in ('son_of_son',) if kind == 'grandson' else ('son_of_son', 'daughter_of_son'):
                added = self.heir(self.live(), relationship, anchor=karim)
                self.assertEqual(added.status_code, 201, added.content)
            live = self.live()
            self.ids = {'K': karim}
            for key, relationship in (('G', 'son_of_son'), ('H', 'daughter_of_son')):
                found = [h['id'] for h in live['heirs'] if h['relationship'] == relationship]
                if found:
                    self.ids[key] = found[0]
        if answered:
            # an unanswered fact is taken as its non-refusing answer, so answering is optional
            for question in QUESTIONS:
                response = self.send('patch', CASE_URL, {'case_id': case['id'], 'answer': {
                    'question': question, 'person': None, 'value': False}})
                self.assertEqual(response.status_code, 200, response.content)
        if madhab:
            self.assertEqual(self.send('patch', CASE_URL, {'case_id': case['id'], 'madhab': madhab}).status_code, 200)
        return self.live()

    def preview(self, case=None, locale='en'):
        case = case or self.live()
        return self.client.get(f'{PREVIEW_URL}?case_id={case["id"]}', secure=True,
                               headers={'Accept-Language': locale})

    def body(self, case=None, locale='en'):
        response = self.preview(case, locale)
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()

    def dismiss(self, case=None, **extra):
        case = case or self.live()
        return self.send('patch', CASE_URL, {'case_id': case['id'], 'dismiss_bequest_prompt': True, **extra})

    def codes(self, body):
        return [n['code'] for n in body['presented']['notices']]

    def offsets(self, amounts):
        for kind, who, amount in amounts:
            response = self.send('patch', CASE_URL, {'case_id': self.live()['id'], 'offset': {
                'kind': kind, 'person': self.ids[who], 'amount': amount}})
            self.assertEqual(response.status_code, 200, response.content)

    def amounts(self, values):
        """Store offsets the way the family does: under the Country law that asks for them, then back to compare."""
        case = self.live()
        self.assertEqual(self.send('patch', CASE_URL, {'case_id': case['id'], 'basis': EG}).status_code, 200)
        self.offsets(values)
        self.assertEqual(self.send('patch', CASE_URL, {'case_id': case['id'], 'basis': {'kind': 'compare'}}
                                   ).status_code, 200)

    def assertNoPrompt(self, body):
        self.assertNotIn('bequest_prompt', body)
        self.assertNotIn('obligatory_bequest_prompt', self.codes(body))

    def assertPrompt(self, body, pins=(EG_PIN,)):
        prompt = body['bequest_prompt']
        self.assertEqual([{k: ch[k] for k in ('preset_id', 'preset_version')} for ch in prompt['choices']],
                         list(pins))
        self.assertEqual(self.codes(body).count('obligatory_bequest_prompt'), 1)
        notice = [n for n in body['presented']['notices'] if n['code'] == 'obligatory_bequest_prompt'][0]
        self.assertTrue(notice['text'])


@override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=True)
class PromptPreviewTests(Base):
    def setUp(self):
        super().setUp()
        registry_of(self)

    def test_compare_offers_egypt_and_leaves_the_shares_untouched(self):
        self.uj1()
        body = self.body()
        self.assertEqual(body['status'], 'available', body)
        self.assertPrompt(body)
        choice = body['bequest_prompt']['choices'][0]
        self.assertEqual(set(choice), {'preset_id', 'preset_version', 'name', 'version_label', 'beta'})
        self.assertEqual((choice['name'], choice['version_label'], choice['beta']), ('Egypt', 'December 31, 2017', True))
        plain = self.without_registry()
        self.assertNoPrompt(plain)
        shown = {k: v for k, v in body['presented'].items() if k != 'notices'}
        self.assertEqual(shown, {k: v for k, v in plain['presented'].items() if k != 'notices'})
        self.assertEqual([n for n in body['presented']['notices'] if n['code'] != 'obligatory_bequest_prompt'],
                         plain['presented']['notices'])
        c.parse_presented_result(body['presented'])

    def without_registry(self):
        with patch('presets.registry.choices', return_value=[]):
            return self.body()

    def test_the_prompt_comes_with_the_choose_school_body(self):
        case = self.ready()
        self.assertEqual(self.deceased(case, estate='36000').status_code, 200)
        for relationship in ('grandfather', 'brother', 'daughter'):
            self.assertEqual(self.heir(case, relationship).status_code, 201)
        live = self.live()
        mona = [h['id'] for h in live['heirs'] if h['relationship'] == 'daughter'][0]
        edit = self.send('put', f'{HEIRS_URL}{mona}/', {
            'case_id': case['id'], 'relationship': 'daughter', 'status': 'died_before_or_with'})
        self.assertEqual(edit.status_code, 200, edit.content)
        added = self.heir(self.live(), 'son_of_daughter', anchor=mona)
        self.assertEqual(added.status_code, 201, added.content)
        body = self.body()
        self.assertEqual(body['status'], 'choose_school', body)
        self.assertPrompt(body)
        self.assertEqual([x['preset_id'] for x in body['bequest_prompt']['choices']], ['eg'])
        c.parse_presented_result(body['presented'])

    def test_a_school_shows_the_prompt_in_every_locale(self):
        self.uj1(madhab='hanafi')
        for locale in i18n.published_codes():
            with self.subTest(locale=locale):
                body = self.body(locale=locale)
                self.assertPrompt(body)
                notice = [n for n in body['presented']['notices'] if n['code'] == 'obligatory_bequest_prompt'][0]
                self.assertEqual(notice['text'], i18n.term('notice.obligatory_bequest_prompt', locale))

    def test_the_draft_pdf_save_check_and_shared_view_never_offer_it(self):
        case = self.uj1()
        self.assertPrompt(self.body())
        with patch('api.views.preview.preview', wraps=preview_module.preview) as served:
            self.send('post', SAVED_URL, {'case_id': case['id'], 'name': 'Shared'})
        self.assertTrue(served.call_args_list)
        self.assertTrue(all(call.kwargs.get('offer_prompt') is False for call in served.call_args_list))
        plain = preview_module.preview(self.sessioned(), offer_prompt=False)
        self.assertNoPrompt(plain)

    @override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=True,
                       EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
    def test_the_real_pdf_shared_and_received_routes_never_carry_the_prompt_or_the_dismissal(self):
        from django.core import mail
        from rest_framework.test import APIClient
        case = self.uj1()
        self.assertPrompt(self.body())  # the owner is offered it
        saved = self.send('post', SAVED_URL, {'case_id': case['id'], 'name': 'Eligible'})
        self.assertEqual(saved.status_code, 201, saved.content)
        pk = SavedCase.objects.get().pk
        share = self.send('post', f'{SAVED_URL}{pk}/shares/', {}).json()
        guest = get_user_model().objects.create_user(username='prompt-guest', email='guest@example.com')
        self.send('post', f'{SAVED_URL}{pk}/invites/', {'email': 'guest@example.com'})
        token = mail.outbox[-1].body.rsplit('#', 1)[1].strip()
        recipient = APIClient(enforce_csrf_checks=True)
        recipient.force_login(guest)
        accepted = self.send('post', '/api/v1/invites/accept/', {'token': token}, recipient)
        self.assertEqual(accepted.status_code, 200, accepted.content)
        invite_id = accepted.json()['id']

        def check(dismissed):
            views = [self.send('post', '/api/v1/shares/view/', {'token': share['token']}),
                     self.send('post', f'/api/v1/received/{invite_id}/view/', {}, recipient)]
            for response in views:
                self.assertEqual(response.status_code, 200, response.content)
                body = response.json()
                self.assertNoPrompt(body['preview'])
                self.assertNotIn('bequest_prompt', response.content.decode())
                self.assertNotIn('bequest_prompt_dismissed', body['case'])
                self.assertNotIn('obligatory_bequest_prompt', response.content.decode())
            with patch('reports.views.render_pdf', return_value=b'%PDF-test') as render:
                response = self.client.get(f'/api/v1/reports/draft/?case_id={self.live()["id"]}', secure=True)
                self.assertEqual(response.status_code, 200)
                for call in render.call_args_list:
                    self.assertNotIn('bequest_prompt', repr(call.args[1]))
                    self.assertNotIn('obligatory_bequest_prompt', repr(call.args[1]))

        with self.subTest(dismissed=False):
            check(False)
        self.assertEqual(self.dismiss().status_code, 200)
        updated = self.send('post', f'{SAVED_URL}autosave/', {
            'case_id': self.live()['id'], 'case_revision': self.live()['revision']})
        self.assertEqual(updated.status_code, 200, updated.content)
        self.assertEqual(SavedCase.objects.get().snapshot['prompts'], {'bequest_dismissed': [EG_PIN]})
        with self.subTest(dismissed=True):
            check(True)

    def sessioned(self):
        """The case a shared or received view builds from a stored snapshot: the same inputs, no dismissal."""
        return anonymous_case.read_snapshot(anonymous_case.export_snapshot(self.live()), 'x', '', decorate=False)

    def test_no_branch_no_prompt(self):
        self.uj1(kind='plain')
        self.assertNoPrompt(self.body())

    def test_an_inheriting_grandchild_gets_no_prompt(self):
        self.uj1(kind='grandson')
        self.assertNoPrompt(self.body())

    def test_a_country_basis_has_no_prompt(self):
        case = self.uj1()
        self.assertEqual(self.send('patch', CASE_URL, {'case_id': case['id'], 'basis': EG}).status_code, 200)
        body = self.body()
        self.assertNoPrompt(body)
        self.assertEqual(preview_module.bequest_choices(self.live()), [])

    def test_choosing_the_law_from_the_prompt_pins_it_and_hides_the_prompt(self):
        case = self.uj1()
        self.amounts([(kind, who, '0') for kind, who in OFFSETS])  # the law asks for them once it is chosen
        choice = self.body()['bequest_prompt']['choices'][0]
        chosen = self.send('patch', CASE_URL, {'case_id': case['id'], 'basis': {
            'kind': 'country', 'preset_id': choice['preset_id'], 'preset_version': choice['preset_version']}})
        self.assertEqual(chosen.status_code, 200, chosen.content)
        self.assertEqual(chosen.json()['case']['country'], EG_PIN)
        for question in QUESTIONS:  # the Country facts panel asks them before any numbers show
            response = self.send('patch', CASE_URL, {'case_id': case['id'], 'answer': {
                'question': question, 'person': None, 'value': False}})
            self.assertEqual(response.status_code, 200, response.content)
        body = self.body()
        self.assertNoPrompt(body)
        self.assertIsNotNone(body['presented'].get('bequest'))
        self.assertIn('bequest', [r['kind'] for r in body['presented']['rows']])

    def test_covering_offsets_remove_the_prompt(self):
        self.uj1()
        self.amounts([('gift', 'G', '36000'), ('bequest', 'G', '0'),
                      ('gift', 'H', '36000'), ('bequest', 'H', '0')])
        self.assertNoPrompt(self.body())
        self.amounts([('gift', 'G', '0'), ('gift', 'H', '0')])
        self.assertPrompt(self.body())

    def test_a_nonzero_gift_without_an_estate_means_no_prompt(self):
        self.uj1(estate=None)
        self.assertPrompt(self.body())
        self.amounts([('gift', 'G', '100')])
        self.assertNoPrompt(self.body())

    def test_unanswered_country_facts_still_give_the_prompt(self):
        self.uj1()
        self.assertPrompt(self.body())

    def test_an_answered_refusing_fact_means_no_prompt(self):
        case = self.uj1()
        response = self.send('patch', CASE_URL, {'case_id': case['id'], 'answer': {
            'question': 'killing', 'person': None, 'value': True}})
        self.assertEqual(response.status_code, 200, response.content)
        self.assertNoPrompt(self.body())

    def test_unanswered_offsets_count_as_zero_for_eligibility_only(self):
        self.uj1(madhab='shafii')
        self.assertEqual(self.live().get('offsets'), None)
        self.assertPrompt(self.body())

    def test_the_prompt_reuses_the_school_answers_and_decides_the_same(self):
        for madhab in (None, 'shafii'):
            self.uj1(madhab=madhab)
            case = self.live()
            family, _currency = family_from_session(case, names=False)
            out = evaluate_outcome(family, basis_from_madhab(madhab))
            alone = preview_module.bequest_choices(case)
            with patch('engine.queries.calculate', wraps=calculate) as counted:
                reused = preview_module.bequest_choices(case, out)
            with self.subTest(madhab=madhab):
                self.assertEqual([x['preset_id'] for x in alone], ['eg'])
                self.assertEqual(reused, alone)
                self.assertEqual(counted.call_count, 1)  # Egypt only: no School is calculated again

    def test_a_pin_less_case_without_a_ready_family_has_no_prompt(self):
        case = self.start()
        self.assertEqual(preview_module.bequest_choices(self.live()), [])
        self.assertEqual(self.body(case)['status'], 'not_ready')


@override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=True)
class UnregisteredTests(Base):
    def test_the_production_registry_offers_only_the_live_bequest_laws(self):
        self.uj1()
        self.assertEqual([(c['preset_id'], c['preset_version']) for c in self.body()['bequest_prompt']['choices']],
                         [('ae', '2024-10-14'), ('dz', '2005-06-22'), ('eg', '2017-12-31'), ('jo', '2019-07-02'), ('ma', '2021-07-29')])

    def test_a_registry_without_a_bequest_law_serves_no_prompt(self):
        self.uj1()
        with patch('presets.registry.choices', return_value=[c for c in registry.choices() if c.id == 'sa']):
            self.assertNoPrompt(self.body())
            self.assertEqual(self.dismiss().status_code, 400)

    def test_a_non_bequest_preset_gives_no_prompt_though_shares_change(self):
        with override_settings(PRESETS_ALLOW_UNCHECKED=True):
            registry._build.cache_clear()
            only_zz = [item for item in registry.choices() if item.id == 'zz']
            self.assertEqual(len(only_zz), 1)
            self.uj1(madhab='hanafi')
            with patch('presets.registry.choices', return_value=only_zz):
                self.assertNoPrompt(self.body())


@override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=True, PRESETS_ALLOW_UNCHECKED=True)
class DismissalTests(Base):
    def setUp(self):
        super().setUp()
        self.registry = registry_of(self, unchecked=True)
        self.logs = CaptureLogs()
        logging.getLogger().addHandler(self.logs)
        self.addCleanup(logging.getLogger().removeHandler, self.logs)

    def only(self, *ids):
        """Make the registry list just these ids (a subset of eg, zy), in registry order."""
        everything = self.registry.choices(datetime.date.today())
        chosen = [item for item in everything if item.id in ids]
        patcher = patch('presets.registry.choices', return_value=chosen)
        patcher.start()
        self.addCleanup(patcher.stop)
        return patcher

    def test_dismiss_stores_the_set_and_bumps_the_revision_once(self):
        with patch('presets.registry.choices', return_value=[i for i in self.registry.choices(datetime.date.today())
                                                             if i.id == 'eg']):
            case = self.uj1()
            self.assertPrompt(self.body())
            response = self.dismiss()
            self.assertEqual(response.status_code, 200, response.content)
            stored = response.json()['case']
            self.assertEqual(stored['revision'], case['revision'] + 1)
            self.assertEqual(stored['bequest_prompt_dismissed'], [EG_PIN])
            self.assertEqual(stored['snapshot']['bequest_prompt_dismissed'], [EG_PIN])
            self.assertNoPrompt(self.body())
            # still hidden on another read
            self.assertNoPrompt(self.body())
            # a repeat dismissal of the hidden prompt is refused and writes nothing
            before = self.stored()
            repeat = self.dismiss()
            self.assertEqual(repeat.status_code, 400)
            self.assertEqual(repeat.json()['code'], 'prompt_not_shown')
            self.assertEqual(self.stored(), before)
            self.assertEqual(self.live()['revision'], stored['revision'])

    def test_a_stale_revision_is_a_409_and_writes_nothing(self):
        with self.eg_only():
            case = self.uj1()
            before = self.stored()
            response = self.dismiss(expected_revision=case['revision'] - 1)
            self.assertEqual(response.status_code, 409)
            self.assertEqual(self.stored(), before)
            self.assertPrompt(self.body())

    def eg_only(self):
        return patch('presets.registry.choices', return_value=[
            i for i in self.registry.choices(datetime.date.today()) if i.id == 'eg'])

    def test_nothing_shown_is_a_400_with_a_code(self):
        with self.eg_only():
            self.uj1(kind='plain')
            before = self.stored()
            response = self.dismiss()
            self.assertEqual(response.status_code, 400)
            self.assertEqual(response.json()['code'], 'prompt_not_shown')
            self.assertEqual(self.stored(), before)

    def test_the_command_is_strict(self):
        with self.eg_only():
            case = self.uj1()
            before = self.stored()
            for extra in ({'basis': EG}, {'madhab': 'hanafi'}, {'answer': {}}, {'offset': {}}):
                self.assertEqual(self.dismiss(**extra).status_code, 400, extra)
            for value in (False, 'true', 1, None):
                response = self.send('patch', CASE_URL, {'case_id': case['id'], 'dismiss_bequest_prompt': value})
                self.assertEqual(response.status_code, 400, value)
            self.assertEqual(self.stored(), before)

    def test_another_case_is_unaffected(self):
        with self.eg_only():
            case = self.uj1()
            self.assertEqual(self.dismiss().status_code, 200)
            fresh = self.send('post', CASE_URL, {'replace': True, 'case_id': case['id']}).json()['case']
            self.assertNotIn('bequest_prompt_dismissed', fresh)
            self.assertNotIn('bequest_prompt_dismissed', fresh['snapshot'])

    def test_the_prompt_returns_only_when_the_qualifying_set_changes(self):
        with self.eg_only():
            self.uj1()
            self.assertEqual(self.dismiss().status_code, 200)
            self.assertNoPrompt(self.body())
        both = [i for i in self.registry.choices(datetime.date.today()) if i.id in ('eg', 'zy')]
        with patch('presets.registry.choices', return_value=both):
            self.assertPrompt(self.body(), (EG_PIN, ZY_PIN))
            self.assertEqual(self.dismiss().status_code, 200)
            self.assertNoPrompt(self.body())
            self.assertEqual(self.live()['bequest_prompt_dismissed'], [EG_PIN, ZY_PIN])

    def test_an_edit_then_undo_restores_the_dismissal(self):
        with self.eg_only():
            case = self.uj1()
            self.assertEqual(self.dismiss().status_code, 200)
            before = self.live()
            snapshot = before['snapshot']
            removed = self.send('delete', f'{HEIRS_URL}{self.ids["K"]}/', {
                'case_id': case['id'], 'confirm_cascade': True})
            self.assertEqual(removed.status_code, 200, removed.content)
            self.assertNoPrompt(self.body())
            self.assertEqual(self.live()['bequest_prompt_dismissed'], [EG_PIN])  # an edit never clears it
            restored = self.send('post', RESTORE_URL, {'case_id': case['id'], 'snapshot': snapshot})
            self.assertEqual(restored.status_code, 200, restored.content)
            self.assertEqual(restored.json()['case']['bequest_prompt_dismissed'], [EG_PIN])
            self.assertNoPrompt(self.body())
            self.assertTrue(preview_module.bequest_choices(self.live()), 'Undo restored the qualifying branch')

    def test_save_and_reopen_keep_the_dismissal_under_the_extended_writer(self):
        with self.eg_only():
            case = self.uj1()
            self.assertEqual(self.dismiss().status_code, 200)
            saved = self.send('post', SAVED_URL, {'case_id': case['id'], 'name': 'Prompt'})
            self.assertEqual(saved.status_code, 201, saved.content)
            row = SavedCase.objects.get()
            self.assertEqual(row.snapshot['prompts'], {'bequest_dismissed': [EG_PIN]})
            self.send('post', CASE_URL, {'replace': True, 'case_id': case['id']})
            opened = self.send('post', f'{SAVED_URL}{row.pk}/open/', {})
            self.assertEqual(opened.status_code, 200, opened.content)
            self.assertEqual(opened.json()['case']['bequest_prompt_dismissed'], [EG_PIN])
            self.assertNoPrompt(self.body())
            # an autosave keeps it too
            self.assertEqual(self.send('post', f'{SAVED_URL}autosave/', {
                'case_id': self.live()['id'], 'case_revision': self.live()['revision']}).status_code, 200)
            self.assertEqual(SavedCase.objects.get().snapshot['prompts'], {'bequest_dismissed': [EG_PIN]})

    def test_an_autosave_after_a_new_dismissal_keeps_it_across_reopen(self):
        with self.eg_only():
            case = self.uj1()
            saved = self.send('post', SAVED_URL, {'case_id': case['id'], 'name': 'Later'})
            self.assertEqual(saved.status_code, 201, saved.content)
            self.assertNotIn('prompts', SavedCase.objects.get().snapshot)
            self.assertEqual(self.dismiss().status_code, 200)
            live = self.live()
            self.assertEqual(self.send('post', f'{SAVED_URL}autosave/', {
                'case_id': live['id'], 'case_revision': live['revision']}).status_code, 200)
            row = SavedCase.objects.get()
            self.assertEqual(row.snapshot['prompts'], {'bequest_dismissed': [EG_PIN]})
            self.send('post', CASE_URL, {'replace': True, 'case_id': live['id']})
            opened = self.send('post', f'{SAVED_URL}{row.pk}/open/', {})
            self.assertEqual(opened.status_code, 200, opened.content)
            self.assertNoPrompt(self.body())

    def test_a_saved_case_without_a_dismissal_encodes_exactly_as_before(self):
        with self.eg_only():
            case = self.uj1()
            saved = self.send('post', SAVED_URL, {'case_id': case['id'], 'name': 'Plain'})
            self.assertEqual(saved.status_code, 201, saved.content)
            self.assertEqual(set(SavedCase.objects.get().snapshot), {'deceased', 'family', 'basis'})

    def stale_dismissal_case(self):
        """UJ-1, dismissed, then the branch deleted: the stored field stays while no lineage is left."""
        case = self.uj1()
        self.assertEqual(self.dismiss().status_code, 200)
        removed = self.send('delete', f'{HEIRS_URL}{self.ids["K"]}/', {'case_id': case['id'], 'confirm_cascade': True})
        self.assertEqual(removed.status_code, 200, removed.content)
        self.assertEqual(self.live()['bequest_prompt_dismissed'], [EG_PIN])
        for question in QUESTIONS:  # a baseline writer refuses answers: leave only the dismissal
            self.send('patch', CASE_URL, {'case_id': case['id'], 'answer': {
                'question': question, 'person': None, 'value': None}})
        return case

    def legacy_currency(self, case):
        """SAR, the one currency an older writer can save, so only the dismissal is at stake."""
        live = self.live()
        response = self.send('put', DECEASED_URL, {'case_id': case['id'], 'gender': live['deceased']['gender'],
                                                   'estate': live['deceased']['estate'], 'currency': 'SAR',
                                                   'expected_revision': live['revision']})
        self.assertEqual(response.status_code, 200, response.content)
        self.assertNotIn('currency', self.stored())
        self.assertEqual(self.live()['bequest_prompt_dismissed'], [EG_PIN])

    def test_the_baseline_writer_saves_and_drops_the_dismissal(self):
        with self.eg_only():
            case = self.stale_dismissal_case()
            self.legacy_currency(case)
            with override_settings(SNAPSHOT_WRITE_EXTENDED=False):
                saved = self.send('post', SAVED_URL, {'case_id': case['id'], 'name': 'Baseline'})
            self.assertEqual(saved.status_code, 201, saved.content)
            self.assertEqual(set(SavedCase.objects.get().snapshot), {'deceased', 'family', 'basis'})

    def test_the_version_one_writer_saves_and_drops_the_dismissal(self):
        with self.eg_only():
            case = self.stale_dismissal_case()
            self.legacy_currency(case)
            with override_settings(SNAPSHOT_WRITE_VERSION=1):
                saved = self.send('post', SAVED_URL, {'case_id': case['id'], 'name': 'V1'})
            self.assertEqual(saved.status_code, 201, saved.content)
            self.assertNotIn('bequest_prompt_dismissed', SavedCase.objects.get().snapshot)

    def test_the_command_logs_no_family_data(self):
        with self.eg_only():
            case = self.uj1()
            self.logs.lines.clear()
            self.assertEqual(self.dismiss().status_code, 200)
            text = '\n'.join(self.logs.lines)
            for secret in (NAME, '36000', case['id'], *self.ids.values()):
                self.assertNotIn(secret, text)

    def test_malformed_stored_dismissals_are_dropped_on_read(self):
        with self.eg_only():
            self.uj1()
            for bad in ('x', [{'preset_id': 'eg'}], [{'preset_id': 'eg', 'preset_version': 'no', 'x': 1}],
                        [EG_PIN, 5]):
                self.plant(bequest_prompt_dismissed=bad)
                self.assertNotIn('bequest_prompt_dismissed', self.live())
                self.assertPrompt(self.body())
            self.plant(bequest_prompt_dismissed=[ZY_PIN, EG_PIN, EG_PIN])
            self.assertEqual(self.live()['bequest_prompt_dismissed'], [EG_PIN, ZY_PIN])


@override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=True)
class SnapshotKeyTests(TransactionTestCase):
    def test_the_prompts_key_is_strict(self):
        from api.snapshots import SnapshotError, decode, encode_v2
        base = {'deceased': {'gender': 'male'}, 'madhab': None, 'heirs': [], 'deaths': []}
        encoded = encode_v2({**base, 'deceased': {'gender': 'male', 'estate': None},
                             'heirs': [{'id': 'a', 'relationship': 'son', 'gender': 'male', 'name': None}]})
        self.assertEqual(set(encoded), {'deceased', 'family', 'basis'})
        marked = {**encoded, 'prompts': {'bequest_dismissed': [EG_PIN]}}
        self.assertEqual(decode(2, marked, 'x', '')['bequest_prompt_dismissed'], [EG_PIN])
        for bad in ({'bequest_dismissed': []}, {'bequest_dismissed': [ZY_PIN, EG_PIN]},
                    {'bequest_dismissed': [EG_PIN, EG_PIN]}, {'bequest_dismissed': [{'preset_id': 'eg'}]},
                    {'other': [EG_PIN]}, {'bequest_dismissed': [EG_PIN], 'x': 1}, [EG_PIN], None):
            with self.subTest(bad=bad), self.assertRaises(SnapshotError):
                decode(2, {**encoded, 'prompts': bad}, 'x', '')

    def test_the_feature_is_advertised(self):
        from api.snapshots import reader_content, writer_content
        self.assertIn('bequest_prompt_dismissal', reader_content()[1])
        self.assertIn('bequest_prompt_dismissal', writer_content()[1])
        with override_settings(SNAPSHOT_WRITE_EXTENDED=False):
            self.assertNotIn('bequest_prompt_dismissal', writer_content()[1])


@override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=True)
class FiftyHeirPromptBudgetTests(InterviewHelpers, TransactionTestCase):
    def test_a_fifty_heir_compare_preview_with_a_prompt_is_under_a_second_at_p95(self):
        from api.capacity import Harness, marker
        from api.throttling import CasePreviewThrottle, CaseWriteThrottle
        registry._build.cache_clear()
        self.addCleanup(registry._build.cache_clear)
        registry_of(self)
        for cls in (CaseWriteThrottle, CasePreviewThrottle):
            original = cls.allow_request
            patcher = patch.object(cls, 'allow_request', lambda throttle, request, view, original=original:
                                   True if request.META.get('HTTP_X_CAPACITY_CHECK') == marker
                                   else original(throttle, request, view))
            patcher.start()
            self.addCleanup(patcher.stop)
        harness = Harness()
        client = harness.client()
        case = harness.write(client, None, 'POST', '', {})
        case = harness.write(client, case, 'PUT', 'deceased/', dict(gender='male', estate='120000'))
        for relationship in ['wife'] + ['son'] * 24 + ['daughter'] * 24:
            case = harness.write(client, case, 'POST', 'heirs/', dict(relationship=relationship))
        karim = next(h['id'] for h in case['heirs'] if h['relationship'] == 'son')
        case = harness.write(client, case, 'PUT', f'heirs/{karim}/', dict(
            relationship='son', status='died_before_or_with'))
        for relationship in ('son_of_son', 'daughter_of_son'):
            case = harness.write(client, case, 'POST', 'heirs/', dict(relationship=relationship, anchor=karim))
        self.assertEqual(len(case['heirs']), 50)
        durations = []
        for _ in range(20):
            started = time.perf_counter()
            response, _, _ = harness.request(client, 'GET', f'/api/v1/case/preview/?case_id={case["id"]}')
            body = response.json()
            c.parse_presented_result(body['presented'])
            durations.append((time.perf_counter() - started) * 1000)
            self.assertEqual(response.status_code, 200)
            self.assertEqual([x['preset_id'] for x in body['bequest_prompt']['choices']], ['eg'], body)
        durations.sort()
        self.assertLess(durations[18], 1000)
        from calc.adapters import basis_from_madhab, family_from_session
        from presentation import outcome as evaluate_outcome
        started = time.perf_counter()
        family, _currency = family_from_session(case, names=False)
        evaluate_outcome(family, basis_from_madhab(case['madhab']))
        self.assertEqual([x['preset_id'] for x in preview_module.bequest_choices(case)], ['eg'])
        self.assertLess((time.perf_counter() - started) * 1000, 200)
