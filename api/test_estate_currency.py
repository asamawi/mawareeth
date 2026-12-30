"""Story 16.1: choose and retain the estate currency.

The feature is released, so `lifted` only sets the writer settings production uses; the dormant tests patch the hold
back into `WRITER_HELD_FEATURES`, which is also how an older image behaves after a rollback."""
import re
import uuid
from contextlib import contextmanager
from datetime import timedelta
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase, TransactionTestCase, override_settings
from django.utils import timezone

import i18n
from api import anonymous_case, sharing, snapshots
from api.models import SavedCase, ShareInvite, ShareLink
from api.snapshots import SnapshotError, decode, encode_v2, ensure_writable
from api.test_country_basis import PIN, fixture_loaded
from api.tests import CASE_URL, DECEASED_URL, InterviewHelpers
from presentation.money import currency_options, effective_currency, precision
from presets import registry

PREVIEW = '/api/v1/case/preview/'
SAVED = '/api/v1/saved-cases/'
LEBANON = {'default_currency': 'LBP'}
EXPECTED_LEGACY_HEADINGS = {'en': 'SAR1,234.50', 'ar': '\u200f1,234.50\xa0\u0631.\u0633.\u200f'}


@contextmanager
def lifted():
    """The writer as production runs it, without any hold on `estate_currency`."""
    with override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=True):
        with patch.object(snapshots, 'WRITER_HELD_FEATURES', frozenset(snapshots.WRITER_HELD_FEATURES - {'estate_currency'})):
            yield


def held():
    """The writer hold on `estate_currency`, applied by patching."""
    return patch.object(snapshots, 'WRITER_HELD_FEATURES', snapshots.WRITER_HELD_FEATURES | {'estate_currency'})


class CurrencyHelpers(InterviewHelpers):
    def language(self, code):
        self.client.credentials(HTTP_ACCEPT_LANGUAGE=code)

    def estate(self, case, estate, **extra):
        return self.deceased(case, estate=estate, **extra)

    def revision(self):
        return self.live()['revision']

    def amounts(self, case, language='en'):
        body = self.client.get(f'{PREVIEW}?case_id={case["id"]}', secure=True, headers={'Accept-Language': language}).json()
        self.assertEqual(body['status'], 'available', body)
        return body, [row['amount'] for row in body['presented']['rows']]

    def family(self):
        case = self.start()
        self.assertEqual(self.heir(case, 'wife').status_code, 201)
        self.assertEqual(self.heir(case, 'son').status_code, 201)
        return case


class SharedListTests(TestCase):
    def test_the_list_holds_the_sixteen_codes_in_order(self):
        self.assertEqual(list(i18n.currencies()), ['SAR', 'AED', 'EGP', 'JOD', 'MAD', 'DZD', 'LBP', 'USD', 'EUR', 'GBP',
                                                   'PKR', 'INR', 'TRY', 'IDR', 'MYR', 'CNY'])

    def test_every_locale_and_preset_default_is_offered(self):
        offered = set(i18n.currencies())
        for entry in i18n.registry()['locales']:
            self.assertIn(entry['default_currency'], offered)
        from pathlib import Path
        import tomllib
        for path in Path(__file__).resolve().parents[1].joinpath('presets').rglob('*.toml'):
            data = tomllib.loads(path.read_text(encoding='utf-8'))
            if 'default_currency' in data:
                self.assertIn(data['default_currency'], offered, path.name)

    def test_options_carry_babel_names_and_minor_digits(self):
        options = {o['code']: o for o in currency_options('en')}
        self.assertEqual([o['code'] for o in currency_options('en')], list(i18n.currencies()))
        self.assertEqual((options['LBP']['minor_digits'], options['JOD']['minor_digits'], options['SAR']['minor_digits']),
                         (0, 3, 2))
        self.assertEqual(options['EUR']['label'], 'Euro (EUR)')
        self.assertNotEqual(currency_options('ar')[0]['label'], options['SAR']['label'])

    def test_the_one_resolver(self):
        legacy = {'code': 'SAR', 'explicit': True}
        self.assertEqual(effective_currency(legacy, None, 'fr'), legacy)
        self.assertEqual(effective_currency(None, None, 'fr'), {'code': 'EUR', 'explicit': False})
        self.assertEqual(effective_currency(None, LEBANON, 'fr'), {'code': 'LBP', 'explicit': False})
        self.assertEqual(effective_currency({'code': 'GBP', 'explicit': True}, LEBANON, 'ar'),
                         {'code': 'GBP', 'explicit': True})
        self.assertEqual([precision(c) for c in ('LBP', 'JOD', 'SAR')], [0, 3, 2])


class ActiveTests(CurrencyHelpers, TestCase):
    def setUp(self):
        super().setUp()
        self.enter = lifted()
        self.enter.__enter__()
        self.addCleanup(self.enter.__exit__, None, None, None)
        self.language('en')

    def test_a_new_case_is_implicit_and_follows_the_request_locale(self):
        self.language('fr')
        case = self.start()
        self.assertEqual(case['currency'], {'code': 'EUR', 'explicit': False})
        self.assertTrue(case['currency_choice'])
        self.assertEqual([o['code'] for o in case['currency_options']], list(i18n.currencies()))
        self.assertIsNone(case['snapshot']['currency'])
        self.assertIsNone(self.stored()['currency'])
        self.assertEqual(self.estate(case, '1000').status_code, 200)
        self.family_heirs(case)
        body, amounts = self.amounts(self.live(), 'fr')
        self.assertEqual({a['currency'] for a in amounts}, {'EUR'})
        self.assertIn('€', amounts[0]['text'])
        # Another Locale re-defaults an implicit currency.
        self.language('ar')
        self.assertEqual(self.client.get(CASE_URL, secure=True).json()['case']['currency'], {'code': 'SAR', 'explicit': False})

    def test_a_new_case_follows_the_indonesian_and_malay_request_locale(self):
        for code, currency in (('id', 'IDR'), ('ms', 'MYR')):
            self.language(code)
            case = self.start()
            self.assertEqual(case['currency'], {'code': currency, 'explicit': False}, code)
            self.assertIsNone(case['snapshot']['currency'])

    def test_a_new_case_follows_the_turkish_request_locale(self):
        self.language('tr')
        case = self.start()
        self.assertEqual(case['currency'], {'code': 'TRY', 'explicit': False})
        self.assertIsNone(case['snapshot']['currency'])

    def test_a_german_case_defaults_to_eur_and_keeps_a_chosen_currency(self):
        self.language('de')
        case = self.start()
        self.assertEqual(case['currency'], {'code': 'EUR', 'explicit': False})
        self.assertIsNone(case['snapshot']['currency'])
        self.assertEqual(self.estate(case, '1000', currency='CNY').status_code, 200)
        self.assertEqual(self.client.get(CASE_URL, secure=True).json()['case']['currency'], {'code': 'CNY', 'explicit': True})

    def test_a_spanish_case_defaults_to_eur_and_keeps_a_chosen_currency(self):
        self.language('es')
        case = self.start()
        self.assertEqual(case['currency'], {'code': 'EUR', 'explicit': False})
        self.assertIsNone(case['snapshot']['currency'])
        self.assertEqual(self.estate(case, '1000', currency='CNY').status_code, 200)
        self.assertEqual(self.client.get(CASE_URL, secure=True).json()['case']['currency'], {'code': 'CNY', 'explicit': True})

    def test_an_italian_case_defaults_to_eur_and_keeps_a_chosen_currency(self):
        self.language('it')
        case = self.start()
        self.assertEqual(case['currency'], {'code': 'EUR', 'explicit': False})
        self.assertIsNone(case['snapshot']['currency'])
        self.assertEqual(self.estate(case, '1000', currency='CNY').status_code, 200)
        self.assertEqual(self.client.get(CASE_URL, secure=True).json()['case']['currency'], {'code': 'CNY', 'explicit': True})

    def test_a_chinese_case_defaults_to_cny_and_keeps_a_chosen_currency(self):
        self.language('zh')
        case = self.start()
        self.assertEqual(case['currency'], {'code': 'CNY', 'explicit': False})
        self.assertIsNone(case['snapshot']['currency'])
        self.assertEqual(self.estate(case, '1000', currency='EUR').status_code, 200)
        self.assertEqual(self.client.get(CASE_URL, secure=True).json()['case']['currency'], {'code': 'EUR', 'explicit': True})

    def family_heirs(self, case):
        self.assertEqual(self.heir(case, 'wife').status_code, 201)
        self.assertEqual(self.heir(case, 'son').status_code, 201)

    def test_an_explicit_choice_is_kept_in_three_decimals(self):
        case = self.start()
        response = self.estate(case, '12.345', currency='JOD')
        self.assertEqual(response.status_code, 200, response.content)
        live = response.json()['case']
        self.assertEqual(live['currency'], {'code': 'JOD', 'explicit': True})
        self.assertEqual(live['deceased']['estate'], '12.345')
        self.assertIn('12.345', live['estate_text'])
        self.family_heirs(case)
        body, amounts = self.amounts(self.live())
        self.assertTrue(all(a['currency'] == 'JOD' for a in amounts))
        self.assertTrue(all(re.search(r'\.\d{3}$', a['text']) for a in amounts if a['amount_minor']), amounts)

    def test_choosing_the_shown_default_makes_it_explicit_and_a_locale_change_keeps_it(self):
        case = self.start()
        self.assertEqual(case['currency'], {'code': 'USD', 'explicit': False})
        self.assertEqual(self.estate(case, '5', currency='USD').json()['case']['currency'], {'code': 'USD', 'explicit': True})
        self.language('fr')
        self.assertEqual(self.client.get(CASE_URL, secure=True).json()['case']['currency'], {'code': 'USD', 'explicit': True})
        self.language('en')
        # Editing the estate without picking again keeps the choice.
        self.assertEqual(self.estate(self.live(), '6').json()['case']['currency'], {'code': 'USD', 'explicit': True})

    def test_a_pick_too_fine_for_the_estate_or_an_offset_changes_nothing(self):
        case = self.start()
        self.assertEqual(self.estate(case, '12.5').status_code, 200)
        before, revision = self.stored(), self.revision()
        response = self.estate(self.live(), '12.5', currency='LBP')
        self.assertEqual((response.status_code, response.json()['errors']), (400, {'estate': 'currency_precision'}))
        self.assertEqual((self.stored(), self.revision()), (before, revision))
        self.assertEqual(self.estate(self.live(), '12', currency='LBP').status_code, 200)
        self.family_heirs(self.live())
        heir = self.live()['heirs'][0]['id']
        self.plant(offsets=[{'kind': 'gift', 'person': heir, 'amount': '10.25'}])
        response = self.estate(self.live(), '12', currency='JOD')
        self.assertEqual(response.status_code, 200, response.content)
        before, revision = self.stored(), self.revision()
        response = self.estate(self.live(), '12', currency='LBP')
        self.assertEqual((response.status_code, response.json()['errors']), (400, {'currency': 'offsets_precision'}))
        self.assertEqual((self.stored(), self.revision()), (before, revision))

    def test_more_than_three_decimals_is_refused_for_the_currency_not_as_two_places(self):
        case = self.start()
        for currency in ('JOD', 'LBP', 'EUR'):
            response = self.estate(case, '1.2345', currency=currency)
            self.assertEqual((response.status_code, response.json()['errors']), (400, {'estate': 'currency_precision'}))

    def test_an_estate_edit_must_fit_the_effective_currency(self):
        case = self.start()
        self.assertEqual(self.estate(case, '12.34', currency='EUR').status_code, 200)
        response = self.estate(self.live(), '12.345')
        self.assertEqual((response.status_code, response.json()['errors']), (400, {'estate': 'currency_precision'}))
        self.assertEqual(self.estate(self.live(), '12.345', currency='JOD').status_code, 200)

    def test_an_estate_too_large_to_calculate_is_refused_and_the_largest_one_previews(self):
        case = self.start()
        for currency, largest, over in (('USD', '90071992547409.91', '100000000000000'),
                                        ('JOD', '9007199254740.991', '9007199254740.992')):
            with self.subTest(currency=currency):
                response = self.estate(self.live(), over, currency=currency)
                self.assertEqual((response.status_code, response.json()['errors']), (400, {'estate': 'too_large'}))
                self.assertEqual(self.estate(self.live(), largest, currency=currency).status_code, 200)
        self.assertEqual(self.estate(case, '999999999999999', currency='LBP').status_code, 200)
        # A pick that makes the stored estate too large changes nothing.
        response = self.estate(self.live(), '999999999999999', currency='USD')
        self.assertEqual((response.status_code, response.json()['errors']), (400, {'estate': 'too_large'}))
        self.family_heirs(self.live())
        self.amounts(self.live())

    def test_a_stored_estate_too_large_to_calculate_can_still_be_corrected(self):
        case = self.start()
        self.estate(case, '5')
        self.plant(deceased={'gender': 'male', 'estate': '100000000000000'})
        self.assertEqual(self.client.get(CASE_URL, secure=True).status_code, 200)
        self.assertEqual(self.estate(self.live(), '90000000000000').status_code, 200)
        self.family_heirs(self.live())
        self.amounts(self.live())

    def test_an_unknown_code_is_refused(self):
        case = self.start()
        for code in ('XXX', 'JPY', 'sar', 5, ''):
            before, revision = self.stored(), self.revision()
            response = self.estate(case, '5', currency=code)
            self.assertEqual((response.status_code, response.json()['errors']), (400, {'currency': 'invalid_currency'}), code)
            self.assertEqual((self.stored(), self.revision()), (before, revision))

    def test_a_stale_revision_conflicts_without_a_partial_change(self):
        case = self.start()
        self.assertEqual(self.estate(case, '5').status_code, 200)
        response = self.send('put', DECEASED_URL, {'case_id': case['id'], 'gender': 'male', 'estate': '7',
                                                   'currency': 'EUR', 'expected_revision': 1})
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()['case']['currency'], {'code': 'USD', 'explicit': False})
        self.assertEqual(self.live()['deceased']['estate'], '5')

    def test_no_estate_still_persists_the_currency_on_save(self):
        case = self.start()
        self.assertEqual(self.deceased(case, currency='EUR').status_code, 200)
        self.family_heirs(case)
        snapshot, version, refused = self.prepare()
        self.assertIsNone(refused)
        self.assertEqual(snapshot['family']['estate'], {'amount_minor': None, 'currency': {'code': 'EUR', 'explicit': True}})

    def prepare(self):
        from api.views import _prepare_save
        return _prepare_save(anonymous_case.get(self.request()))

    def request(self):
        from django.test import RequestFactory
        from django.contrib.sessions.backends.db import SessionStore
        request = RequestFactory().get('/')
        request.session = SessionStore(self.client.cookies['sessionid'].value)
        request.user = type('Anonymous', (), {'is_authenticated': False})()
        return request

    def test_the_implicit_golden_snapshot_has_no_amount_and_the_effective_code(self):
        self.language('fr')
        case = self.start()
        self.assertEqual(self.deceased(case).status_code, 200)
        self.family_heirs(case)
        snapshot, _version, refused = self.prepare()
        self.assertIsNone(refused)
        self.assertEqual(snapshot['family']['estate'], {'amount_minor': None, 'currency': {'code': 'EUR', 'explicit': False}})
        decoded = decode(2, snapshot, 'id', 'time')
        self.assertIsNone(decoded['currency'])

    def test_a_basis_change_that_would_redefault_an_implicit_currency_is_refused(self):
        fixture_loaded(self)
        case = self.start()
        self.assertEqual(self.estate(case, '1000.5').status_code, 200)
        self.family_heirs(case)
        before, revision = self.stored(), self.revision()
        with patch('calc.adapters.pinned_preset', return_value=LEBANON):
            response = self.send('patch', CASE_URL, {'case_id': case['id'], 'basis': PIN})
        self.assertEqual((response.status_code, response.json()['errors']), (400, {'estate': 'currency_precision'}))
        self.assertEqual((self.stored(), self.revision()), (before, revision))
        self.assertEqual(self.live()['basis']['kind'], 'compare')

    def test_a_country_default_applies_to_an_implicit_currency_only(self):
        fixture_loaded(self)
        case = self.start()
        self.assertEqual(self.estate(case, '1000').status_code, 200)
        self.family_heirs(case)
        with patch('calc.adapters.pinned_preset', return_value=LEBANON):
            self.assertEqual(self.send('patch', CASE_URL, {'case_id': case['id'], 'basis': PIN}).status_code, 200)
            for question in ('pregnancy', 'killing', 'mixed_religion', 'unknown_death_order'):
                answered = self.send('patch', CASE_URL, {'case_id': case['id'], 'answer': {
                    'question': question, 'person': None, 'value': False}})
                self.assertEqual(answered.status_code, 200, answered.content)
            live = self.live()
            self.assertEqual(live['currency'], {'code': 'LBP', 'explicit': False})
            body = self.client.get(f'{PREVIEW}?case_id={case["id"]}', secure=True, headers={'Accept-Language': 'en'}).json()
            rows = [row['amount'] for row in body['presented']['rows']]
            self.assertEqual({a['currency'] for a in rows}, {'LBP'})
            self.assertTrue(all('.' not in a['text'] for a in rows))
            self.assertEqual(self.estate(live, '1000', currency='EUR').json()['case']['currency'], {'code': 'EUR', 'explicit': True})
            self.assertEqual(self.live()['currency'], {'code': 'EUR', 'explicit': True})

    def test_the_preview_basis_names_a_non_legacy_currency(self):
        self.language('fr')
        case = self.start()
        self.assertEqual(self.estate(case, '1000').status_code, 200)
        self.family_heirs(case)
        body, _amounts = self.amounts(self.live(), 'fr')
        self.assertEqual(body['basis']['currency'], 'EUR')
        self.assertEqual(self.estate(self.live(), '1000', currency='SAR').status_code, 200)
        body, _amounts = self.amounts(self.live(), 'fr')
        # SAR, explicit is the legacy case: the basis is exactly what it always was.
        self.assertNotIn('currency', body['basis'])

    def test_a_school_change_that_would_redefault_an_implicit_currency_is_refused(self):
        fixture_loaded(self)
        case = self.start()
        pinned = lambda pin: {'default_currency': 'JOD'} if pin else None
        with patch('calc.adapters.pinned_preset', side_effect=pinned):
            self.assertEqual(self.send('patch', CASE_URL, {'case_id': case['id'], 'basis': PIN}).status_code, 200)
            self.assertEqual(self.estate(self.live(), '12.345').status_code, 200)
            self.family_heirs(case)
            before, revision = self.stored(), self.revision()
            response = self.send('patch', CASE_URL, {'case_id': case['id'], 'madhab': 'hanafi'})
        self.assertEqual((response.status_code, response.json()['errors']), (400, {'estate': 'currency_precision'}))
        self.assertEqual((self.stored(), self.revision()), (before, revision))

    def test_undo_after_a_currency_choice_restores_the_previous_currency(self):
        case = self.start()
        self.assertEqual(self.estate(case, '12').status_code, 200)
        self.family_heirs(case)
        before = self.live()
        undo = before['snapshot']
        self.assertEqual(self.estate(before, '12.345', currency='JOD').json()['case']['currency'],
                         {'code': 'JOD', 'explicit': True})
        restored = self.send('post', '/api/v1/case/restore/', {'case_id': case['id'], 'snapshot': undo})
        self.assertEqual(restored.status_code, 200, restored.content)
        self.assertEqual(restored.json()['case']['currency'], {'code': 'USD', 'explicit': False})
        self.assertEqual(restored.json()['case']['deceased']['estate'], '12')

    def test_a_crafted_undo_snapshot_finer_than_its_currency_is_refused(self):
        case = self.start()
        self.assertEqual(self.deceased(case).status_code, 200)
        self.family_heirs(case)
        crafted = {**self.live()['snapshot'], 'deceased': {'gender': 'male', 'estate': '12.345'},
                   'currency': {'code': 'EUR', 'explicit': True}}
        before, revision = self.stored(), self.revision()
        response = self.send('post', '/api/v1/case/restore/', {'case_id': case['id'], 'snapshot': crafted})
        self.assertEqual((response.status_code, response.json()['errors']), (400, {'estate': 'currency_precision'}))
        self.assertEqual((self.stored(), self.revision()), (before, revision))
        heir = self.live()['heirs'][0]['id']
        crafted = {**self.live()['snapshot'], 'currency': {'code': 'LBP', 'explicit': True},
                   'offsets': [{'kind': 'gift', 'person': heir, 'amount': '10.25'}]}
        response = self.send('post', '/api/v1/case/restore/', {'case_id': case['id'], 'snapshot': crafted})
        self.assertEqual((response.status_code, response.json()['errors']), (400, {'currency': 'offsets_precision'}))
        self.assertEqual((self.stored(), self.revision()), (before, revision))

    def test_an_offset_finer_than_the_currency_is_refused_with_its_own_code(self):
        case = self.start()
        self.assertEqual(self.estate(case, '1000', currency='LBP').status_code, 200)
        self.family_heirs(case)
        heir = self.live()['heirs'][0]['id']
        offset = {'kind': 'gift', 'person': heir, 'amount': '5.5'}
        from types import SimpleNamespace
        asked = [SimpleNamespace(kind='gift', person=heir)]
        with patch('api.views.preview._resolved', return_value=SimpleNamespace(rule_set=None)), \
                patch('api.views.engine.offset_questions', return_value=asked):
            response = self.send('patch', CASE_URL, {'case_id': case['id'], 'offset': offset})
            self.assertEqual((response.status_code, response.json()['errors']), (400, {'amount': 'currency_precision'}))
            self.assertEqual(self.estate(self.live(), '1000', currency='JOD').status_code, 200)
            response = self.send('patch', CASE_URL, {'case_id': case['id'], 'offset': {**offset, 'amount': '5.125'}})
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()['case']['offsets'], [{'kind': 'gift', 'person': heir, 'amount': '5.125'}])

    def test_the_language_activation_stays_on_the_case_surface(self):
        # A support or auth endpoint keeps the language the middleware chose, whatever Accept-Language asks.
        from django.utils import translation
        self.language('fr')
        seen = []
        original = anonymous_case.get

        def spy(*args, **kwargs):
            seen.append(translation.get_language())
            return original(*args, **kwargs)

        with patch.object(anonymous_case, 'get', spy):
            self.client.get(CASE_URL, secure=True)
        self.assertEqual(seen[0], 'fr')
        from api.views import ApiView, AskedLanguageMixin, CaseView, CaseWriteView, PreviewView, SessionView
        self.assertFalse(issubclass(SessionView, AskedLanguageMixin))
        self.assertNotIn('initial', ApiView.__dict__)
        for view in (CaseView, CaseWriteView, PreviewView):
            self.assertTrue(issubclass(view, AskedLanguageMixin))


class RoundTripTests(CurrencyHelpers, TestCase):
    def setUp(self):
        super().setUp()
        self.enter = lifted()
        self.enter.__enter__()
        self.addCleanup(self.enter.__exit__, None, None, None)
        self.owner = get_user_model().objects.create_user(username='currency-owner')
        self.client.force_login(self.owner)

    def saved(self, estate, currency=None, language='en'):
        self.language(language)
        case = self.start()
        self.assertEqual(self.estate(case, estate, **({'currency': currency} if currency else {})).status_code, 200)
        self.assertEqual(self.heir(case, 'wife').status_code, 201)
        self.assertEqual(self.heir(case, 'son').status_code, 201)
        saved = self.send('post', SAVED, {'case_id': case['id'], 'name': 'x'})
        self.assertEqual(saved.status_code, 201, saved.content)
        return SavedCase.objects.get(pk=saved.json()['id'])

    def share(self, row):
        _share, token = sharing.issue(row, ShareLink.PUBLIC, self.owner)
        return token

    def view(self, token, language):
        response = self.send('post', '/api/v1/shares/view/', {'token': token},
                             self.client.__class__(enforce_csrf_checks=True, HTTP_ACCEPT_LANGUAGE=language))
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()

    def test_an_explicit_currency_survives_save_reopen_share_and_pdf(self):
        row = self.saved('1000', 'EGP')
        self.assertEqual(row.snapshot['family']['estate']['currency'], {'code': 'EGP', 'explicit': True})
        self.assertEqual(row.snapshot['family']['estate']['amount_minor'], 100000)
        shared = self.view(self.share(row), 'fr')
        self.assertEqual({r['amount']['currency'] for r in shared['preview']['presented']['rows']}, {'EGP'})
        opened = self.send('post', f'{SAVED}{row.pk}/open/', {})
        self.assertEqual(opened.status_code, 200, opened.content)
        self.assertEqual(opened.json()['case']['currency'], {'code': 'EGP', 'explicit': True})
        # The draft PDF's estate heading names the same currency as the shares.
        from reports.report import build_context
        case = decode(2, row.snapshot, 'id', 'time', frozen=True)
        from api import preview
        with self.settings(LANGUAGE_CODE='en'):
            body = preview.preview(case, offer_prompt=False)
        context = build_context(case, body)
        self.assertIn('EGP', context['estate'])
        self.assertIn('1,000.00', context['estate'])

    def test_an_implicit_currency_redefaults_on_reopen_but_a_share_keeps_what_was_saved(self):
        row = self.saved('1000', None, 'fr')
        self.assertEqual(row.snapshot['family']['estate']['currency'], {'code': 'EUR', 'explicit': False})
        shared = self.view(self.share(row), 'ar')
        self.assertEqual({r['amount']['currency'] for r in shared['preview']['presented']['rows']}, {'EUR'})
        self.language('ar')
        opened = self.send('post', f'{SAVED}{row.pk}/open/', {})
        self.assertEqual(opened.status_code, 200, opened.content)
        self.assertEqual(opened.json()['case']['currency'], {'code': 'SAR', 'explicit': False})

    def test_a_three_decimal_offset_round_trips_in_its_currency(self):
        case = self.start()
        self.assertEqual(self.estate(case, '1000', currency='JOD').status_code, 200)
        self.assertEqual(self.heir(case, 'son').status_code, 201)
        heir = self.live()['heirs'][0]['id']
        self.plant(offsets=[{'kind': 'gift', 'person': heir, 'amount': '10.125'}])
        exported = anonymous_case.export_snapshot(self.live())
        encoded = encode_v2(exported)
        self.assertEqual(encoded['family']['gifts'], [{'branch': heir, 'amount_minor': 10125}])
        back = decode(2, encoded, 'id', 'time')
        self.assertEqual(back['offsets'], [{'kind': 'gift', 'person': heir, 'amount': '10.125'}])
        self.assertEqual(back['deceased']['estate'], '1000')


    def heading(self, currency, language, estate):
        from django.utils import translation
        from api import preview
        from reports.report import build_context
        case = self.start()
        self.assertEqual(self.estate(case, estate, currency=currency).status_code, 200)
        self.assertEqual(self.heir(case, 'wife').status_code, 201)
        self.assertEqual(self.heir(case, 'son').status_code, 201)
        saved = decode(2, encode_v2(anonymous_case.export_snapshot(self.live())), 'id', 'time', frozen=True)
        with translation.override(language):
            body = preview.preview(saved, offer_prompt=False)
        self.assertEqual(body['basis']['currency'], currency)
        return build_context(saved, body)['estate']

    def test_the_pdf_heading_uses_the_currencys_own_digits_in_ar_and_fr(self):
        for currency, estate, expected in (('JOD', '1234.567', {'ar': '1,234.567', 'fr': '1234,567'}),
                                           ('LBP', '1234567', {'ar': '1,234,567', 'fr': '1234567'})):
            for language in ('ar', 'fr'):
                text = self.heading(currency, language, estate)
                shares = self.shares_text(currency, language)
                self.assertNotEqual(text, estate, (currency, language))
                number = re.sub(r'\s', '', re.search(r'[0-9][0-9.,\s]*[0-9]', text)[0])
                self.assertEqual(number, expected[language], (currency, language, text))
                self.assertTrue(shares, (currency, language))

    def shares_text(self, currency, language):
        body, amounts = self.amounts(self.live(), language)
        self.assertEqual({a['currency'] for a in amounts if a}, {currency})
        return [a['text'] for a in amounts if a]

    def test_saving_resolves_an_implicit_currency_from_the_page_language_not_the_cookie(self):
        self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = 'ar'
        self.language('fr')
        case = self.start()
        self.assertEqual(self.estate(case, '1000').status_code, 200)
        self.assertEqual(self.heir(case, 'son').status_code, 201)
        created = self.send('post', SAVED, {'case_id': case['id'], 'name': 'x'})
        self.assertEqual(created.status_code, 201, created.content)
        row = SavedCase.objects.get(pk=created.json()['id'])
        self.assertEqual(row.snapshot['family']['estate']['currency'], {'code': 'EUR', 'explicit': False})

    def test_autosave_copy_and_open_follow_the_page_language_not_the_cookie(self):
        self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = 'ar'
        euro = {'code': 'EUR', 'explicit': False}
        stored = lambda pk: SavedCase.objects.get(pk=pk).snapshot['family']['estate']['currency']
        row = self.saved('1000', None, 'fr')
        self.assertEqual(self.estate(self.live(), '1200').status_code, 200)
        live = self.live()
        done = self.send('post', f'{SAVED}autosave/', {'case_id': live['id'], 'case_revision': live['revision']})
        self.assertEqual(done.status_code, 200, done.content)
        row.refresh_from_db()
        self.assertEqual((stored(row.pk), row.snapshot['family']['estate']['amount_minor']), (euro, 120000))
        # Another device saves meanwhile, so this one keeps its work as a copy.
        SavedCase.objects.filter(pk=row.pk).update(revision=row.revision + 1)
        copied = self.send('post', f'{SAVED}create/', {
            'case_id': live['id'], 'expected_revision': live['revision'], 'saved_id': row.pk,
            'saved_revision': row.revision + 1, 'request_key': str(uuid.uuid4())})
        self.assertEqual(copied.status_code, 201, copied.content)
        self.assertEqual(stored(copied.json()['id']), euro)
        opened = self.send('post', f'{SAVED}{row.pk}/open/', {})
        self.assertEqual(opened.status_code, 200, opened.content)
        self.assertEqual(opened.json()['case']['currency'], euro)
        self.assertIn('\u20ac', opened.json()['case']['estate_text'])

    def test_a_received_case_keeps_the_stored_currency_and_carries_its_estate_text(self):
        recipient = get_user_model().objects.create_user('currency-recipient', 'recipient@example.com')
        for estate, currency, saved_in, code, text in (('1234.567', 'JOD', 'en', 'JOD', '234.567'),
                                                       ('1000', None, 'fr', 'EUR', '\u20ac')):
            with self.subTest(code=code):
                row = self.saved(estate, currency, saved_in)
                invite = ShareInvite.objects.create(saved_case=row, email='recipient@example.com', token_hash=uuid.uuid4().hex,
                                                    expires_at=timezone.now() + timedelta(days=1), accepted_by=recipient,
                                                    accepted_at=timezone.now())
                client = self.client.__class__(enforce_csrf_checks=True, HTTP_ACCEPT_LANGUAGE='ar')
                client.force_login(recipient)
                body = self.send('post', f'/api/v1/received/{invite.pk}/view/', {}, client).json()
                self.assertIn(text, body['case']['estate_text'])
                self.assertEqual(body['preview']['basis']['currency'], code)
                self.assertEqual({r['amount']['currency'] for r in body['preview']['presented']['rows']}, {code})
                self.send('post', CASE_URL, {'replace': True, 'case_id': self.live()['id']})

    def check_estate_text(self, estate, currency, expected, language='en', saved_in='en'):
        row = self.saved(estate, currency, saved_in)
        text = self.view(self.share(row), language)['case']['estate_text']
        self.assertIn(expected, text.replace('\u20ac', 'EUR'))
        return text

    def test_a_shared_jod_case_carries_the_estate_text_of_the_stored_currency(self):
        self.assertIn('JOD', self.check_estate_text('1234.567', 'JOD', '1,234.567'))

    def test_a_shared_egp_case_carries_the_estate_text_of_the_stored_currency(self):
        self.assertIn('EGP', self.check_estate_text('1000', 'EGP', '1,000.00'))

    def test_a_shared_implicit_case_keeps_the_saved_currency_in_another_locale(self):
        self.check_estate_text('1000', None, 'EUR', language='ar', saved_in='fr')

    def test_opening_a_saved_case_that_no_longer_fits_its_redefaulted_currency_is_refused(self):
        fixture_loaded(self)
        self.language('en')
        case = self.start()
        pinned = lambda pin: {'default_currency': 'JOD'} if pin else None
        with patch('calc.adapters.pinned_preset', side_effect=pinned):
            self.assertEqual(self.send('patch', CASE_URL, {'case_id': case['id'], 'basis': PIN}).status_code, 200)
            self.assertEqual(self.estate(self.live(), '12.345').status_code, 200)
            self.assertEqual(self.heir(case, 'son').status_code, 201)
            created = self.send('post', SAVED, {'case_id': case['id'], 'name': 'x'})
            self.assertEqual(created.status_code, 201, created.content)
            row = SavedCase.objects.get(pk=created.json()['id'])
            self.assertEqual(row.snapshot['family']['estate']['amount_minor'], 12345)
        # The version later re-defaults to a two-digit currency: the stored amount cannot be held.
        before, revision = self.stored(), self.revision()
        with patch('calc.adapters.pinned_preset', return_value={'default_currency': 'USD'}):
            opened = self.send('post', f'{SAVED}{row.pk}/open/', {})
        self.assertEqual((opened.status_code, opened.json()['errors']), (400, {'estate': 'currency_precision'}))
        self.assertEqual((self.stored(), self.revision()), (before, revision))


@override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=True)
class ReleasedTests(CurrencyHelpers, TestCase):
    """The default code, unpatched, with the writer settings production uses."""

    def test_the_chooser_is_offered_and_a_new_case_is_implicit(self):
        self.assertTrue(snapshots.currency_active())
        self.language('fr')
        case = self.start()
        self.assertTrue(case['currency_choice'])
        self.assertEqual(case['currency'], {'code': 'EUR', 'explicit': False})

    def test_a_case_in_progress_at_the_deploy_stays_sar_until_another_is_picked(self):
        self.language('fr')
        with held():
            case = self.start()
            self.assertEqual(self.estate(case, '1000').status_code, 200)
        self.assertNotIn('currency', self.stored())
        live = self.live()
        self.assertEqual((live['currency'], live['currency_choice']), ({'code': 'SAR', 'explicit': True}, True))
        self.assertEqual(self.estate(live, '1200').json()['case']['currency'], {'code': 'SAR', 'explicit': True})
        self.assertNotIn('currency', self.stored())
        self.assertEqual(self.estate(self.live(), '1200', currency='EUR').json()['case']['currency'],
                         {'code': 'EUR', 'explicit': True})

    def test_after_a_rollback_a_new_release_case_opens_but_is_not_saved(self):
        self.language('en')
        self.client.force_login(get_user_model().objects.create_user(username='rollback-owner'))

        def build(currency):
            if self.client.get(CASE_URL, secure=True).json()['case']:
                case = self.send('post', CASE_URL, {'replace': True, 'case_id': self.live()['id']}).json()['case']
            else:
                case = self.start()
            self.assertEqual(self.estate(case, '1000', **({'currency': currency} if currency else {})).status_code, 200)
            self.assertEqual(self.heir(case, 'wife').status_code, 201)
            self.assertEqual(self.heir(case, 'son').status_code, 201)
            return case

        for currency in (None, 'EGP'):
            with self.subTest(currency=currency):
                expected = currency or 'USD'
                case = build(currency)
                created = self.send('post', SAVED, {'case_id': case['id'], 'name': f'kept {expected}'})
                self.assertEqual(created.status_code, 201, created.content)
                row = SavedCase.objects.get(pk=created.json()['id'])
                stored = (row.snapshot, row.revision)
                build(currency)
                count = SavedCase.objects.count()
                with held():
                    live = self.live()
                    self.assertEqual(live['currency']['code'], expected)
                    _body, amounts = self.amounts(live)
                    self.assertEqual({a['currency'] for a in amounts}, {expected})
                    saved = self.send('post', SAVED, {'case_id': live['id'], 'name': 'x'})
                    self.assertEqual((saved.status_code, saved.json().get('code')), (400, 'unsupported_content'),
                                     saved.content)
                    self.assertEqual(SavedCase.objects.count(), count)
                    opened = self.send('post', f'{SAVED}{row.pk}/open/', {})
                    self.assertEqual(opened.status_code, 200, opened.content)
                    self.assertEqual(opened.json()['case']['currency']['code'], expected)
                    row.refresh_from_db()
                    self.assertEqual((row.snapshot, row.revision), stored)


class DormantTests(CurrencyHelpers, TestCase):
    def setUp(self):
        super().setUp()
        hold = held()
        hold.start()
        self.addCleanup(hold.stop)

    @override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=True)
    def test_the_default_build_is_legacy_sar_with_no_chooser(self):
        case = self.start()
        self.assertEqual(case['currency'], {'code': 'SAR', 'explicit': True})
        self.assertFalse(case['currency_choice'])
        self.assertNotIn('currency', self.stored())
        self.assertNotIn('currency', case['snapshot'])
        response = self.estate(case, '5', currency='EUR')
        self.assertEqual((response.status_code, response.json()['errors']), (400, {'currency': 'invalid_currency'}))
        # The legacy two-decimal rule is unchanged.
        response = self.estate(case, '5.123')
        self.assertEqual(response.json()['errors'], {'estate': 'decimals'})

    def test_a_save_carrying_non_legacy_currency_is_refused(self):
        with override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=True):
            self.assertNotIn('estate_currency', snapshots.writer_content()[1])
            ensure_writable({'heirs': []}, persist=True)
            ensure_writable({'heirs': [], 'currency': {'code': 'SAR', 'explicit': True}}, persist=True)
            for value in (None, {'code': 'EUR', 'explicit': True}, {'code': 'SAR', 'explicit': False}):
                with self.assertRaises(SnapshotError) as raised:
                    ensure_writable({'heirs': [], 'currency': value}, persist=True)
                self.assertEqual(raised.exception.code, 'unsupported_content')
            ensure_writable({'heirs': [], 'currency': None})  # a session case is not a save

    def test_a_reader_decodes_the_new_content_while_the_writer_is_held(self):
        with lifted():
            case = self.start()
            self.assertEqual(self.estate(case, '12.345', currency='JOD').status_code, 200)
            self.assertEqual(self.heir(case, 'son').status_code, 201)
            snapshot = encode_v2(anonymous_case.export_snapshot(self.live()))
        decoded = decode(2, snapshot, 'id', 'time')
        self.assertEqual((decoded['currency'], decoded['deceased']['estate']), ({'code': 'JOD', 'explicit': True}, '12.345'))
        with self.assertRaises(SnapshotError) as raised:
            ensure_writable(anonymous_case.export_snapshot(decoded), persist=True)
        self.assertEqual(raised.exception.code, 'unsupported_content')

    def test_an_unknown_stored_code_is_an_invalid_snapshot(self):
        snapshot = {'deceased': {'gender': 'male'}, 'basis': {'kind': 'school', 'school': 'hanbali'},
                    'family': {'version': 1, 'root': 'root', 'persons': [], 'edges': [], 'estates': [], 'answers': [],
                               'gifts': [], 'bequests': [],
                               'estate': {'amount_minor': None, 'currency': {'code': 'JPY', 'explicit': True}}}}
        with self.assertRaises(SnapshotError):
            decode(2, snapshot, 'id', 'time')

    def test_the_legacy_sar_pdf_heading_is_pinned_in_en_and_ar(self):
        from django.utils import translation
        from api import preview
        from reports.report import build_context
        case = self.start()
        self.assertEqual(self.estate(case, '1234.5').status_code, 200)
        self.assertEqual(self.heir(case, 'wife').status_code, 201)
        legacy = anonymous_case.get(self.request())
        self.assertNotIn('currency', legacy and self.stored())
        headings = {}
        for language in ('en', 'ar'):
            with translation.override(language):
                body = preview.preview(legacy, offer_prompt=False)
            self.assertNotIn('currency', body['basis'])
            headings[language] = build_context(legacy, body)['estate']
        self.assertEqual(headings, EXPECTED_LEGACY_HEADINGS)

    def request(self):
        from django.test import RequestFactory
        from django.contrib.sessions.backends.db import SessionStore
        request = RequestFactory().get('/')
        request.session = SessionStore(self.client.cookies['sessionid'].value)
        request.user = type('Anonymous', (), {'is_authenticated': False})()
        return request
