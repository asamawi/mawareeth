"""The Case link of a result and the two web endpoints that open it, against PostgreSQL."""
import contextlib
import hashlib
import io
import json
import logging
import threading
from datetime import timedelta
from unittest import skipUnless
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.sessions.models import Session
from django.core.cache import cache
from django.core.management import CommandError, call_command
from django.db import DatabaseError, connection, connections, transaction
from django.test import TransactionTestCase, override_settings
from django.utils import timezone
from jsonschema import Draft202012Validator
from rest_framework.test import APIClient

from api import anonymous_case
from api.models import SavedCase
from api.test_preview_corpus import layered_case, session_case
from api.tests import CASE_URL, InterviewHelpers
from engine import contracts
from engine.tests.test_layered import layered_cases
from metrics.models import DailyCount
from presentation.money import PresentationError
from presets import registry
from public_api import prefill
from public_api.models import PrefillToken
from public_api.tests.base import COMPARE, HANBALI, URL, body, heirs
from public_api.tests.test_mcp import message, send
from public_api.tests.test_openapi import closed, committed
from public_api.tests.test_parity import answered, descendants_case, public_request, without_codes

CHECK_URL = '/api/v1/case/prefill/'
REDEEM_URL = '/api/v1/case/prefill/redeem/'
PREVIEW_URL = '/api/v1/case/preview/'


@override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=True)
class PrefillTestCase(InterviewHelpers, TransactionTestCase):
    def setUp(self):
        super().setUp()
        patcher = patch('public_api.admission.admit', return_value=None)  # no API key
        patcher.start()
        self.addCleanup(patcher.stop)

    def calculate(self, data):
        response = APIClient().post(URL, json.dumps(data), content_type='application/json', secure=True)
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()

    def token(self, data=None):
        return self.calculate(data or body(heirs('wife', 'son'), amount='800'))['case_link']['url'].split('#')[1]

    def post(self, url, data, client=None, language=None):
        client = client or self.client
        headers = self.csrf(client)
        if language:
            headers['Accept-Language'] = language
        return client.post(url, data, format='json', secure=True, headers=headers)

    def check(self, token, client=None):
        return self.post(CHECK_URL, {'token': token}, client)

    def redeem(self, token, client=None, **extra):
        return self.post(REDEEM_URL, {'token': token, **extra}, client)

    def opened(self):
        return sum(DailyCount.objects.filter(event='prefill_opened').values_list('count', flat=True))

    def row(self):
        return PrefillToken.objects.get()

    def assert_unredeemed(self):
        row = self.row()
        self.assertIsNone(row.redeemed_at)
        self.assertIsNotNone(row.family_and_basis)


class LinkTests(PrefillTestCase):
    def test_a_result_carries_a_link_that_expires_in_seven_days(self):
        shown = self.calculate(body(heirs('son'), locale='ar'))
        link = shown['case_link']
        self.assertEqual(set(link), {'url', 'expires_at'})
        self.assertRegex(link['url'], r'^https://testserver/ar/open/#[A-Za-z0-9_-]{43}$')
        row = self.row()
        self.assertEqual(row.token_hash, hashlib.sha256(link['url'].split('#')[1].encode()).hexdigest())
        self.assertEqual((row.locale, row.expires_at - row.created_at), ('ar', timedelta(days=7)))
        self.assertEqual(link['expires_at'], prefill.stamp(row.expires_at))

    def test_a_refusal_carries_a_link_and_an_unavailable_version_carries_null(self):
        refused = self.calculate(body(heirs('son'), basis={'kind': 'school', 'school': 'jafari'}))
        self.assertEqual(refused['status'], 'refused')
        self.assertTrue(refused['case_link']['url'])
        gone = self.calculate(body(heirs('son'), basis={'kind': 'country', 'preset_id': 'eg',
                                                        'preset_version': '1900-01-01'}))
        self.assertEqual((gone['reason'], gone['case_link']), ('preset_unavailable', None))
        self.assertEqual(PrefillToken.objects.count(), 1)

    def test_every_kind_of_result_matches_the_document_with_a_link_without_one_and_when_storing_fails(self):
        schema = {'$ref': '#/components/schemas/CalculationResult', 'components': closed(committed()['components'])}
        egypt = {'kind': 'country', 'preset_id': 'eg'}
        uncited = patch('public_api.calculate.present', side_effect=PresentationError('citation_missing', 'key'))
        for status, reason, data, context in (
                ('calculated', None, body(heirs('son')), None),
                ('schools_differ', None, body(heirs('grandfather', 'brother'), basis=COMPARE), None),
                ('refused', None, body(heirs('son'), basis={'kind': 'school', 'school': 'jafari'}), None),
                ('refused', 'facts_required', body(heirs('wife', 'son'), basis=egypt), None),
                ('refused', 'citation_missing', body(heirs('son'), basis=egypt), uncited),
                ('refused', 'preset_unavailable',
                 body(heirs('son'), basis={**egypt, 'preset_version': '1900-01-01'}), None)):
            with self.subTest(status=status, reason=reason), context or contextlib.nullcontext():
                stores = reason != 'preset_unavailable'
                PrefillToken.objects.all().delete()
                linked = self.calculate({**data, 'include_case_link': True})
                self.assertEqual(linked['status'], status)
                if reason:
                    self.assertEqual(linked['reason'], reason)
                self.assertEqual(linked['case_link'] is not None, stores)
                self.assertEqual(PrefillToken.objects.count(), int(stores))
                without = self.calculate({**data, 'include_case_link': False})
                self.assertNotIn('case_link', without)
                self.assertEqual(PrefillToken.objects.count(), int(stores))
                with patch.object(PrefillToken.objects, 'create', side_effect=DatabaseError()):
                    failed = self.calculate(data)
                self.assertIsNone(failed['case_link'])
                for shown in (linked, without, failed):
                    self.assertEqual([e.message[:300] for e in Draft202012Validator(schema).iter_errors(shown)], [])
                    self.assertEqual({k: v for k, v in shown.items() if k != 'case_link'}, without)

    def test_a_family_the_session_writer_refuses_gets_no_link(self):
        with override_settings(SNAPSHOT_WRITE_VERSION=1):
            self.assertIsNone(self.calculate(public_request(descendants_case(), COMPARE))['case_link'])
            self.assertFalse(PrefillToken.objects.exists())
            self.assertEqual(self.redeem(self.token()).status_code, 200)

    def test_a_value_that_is_not_a_boolean_is_refused(self):
        for value in ('false', 0, None):
            response = APIClient().post(URL, json.dumps({**body(heirs('son')), 'include_case_link': value}),
                                        content_type='application/json', secure=True)
            self.assertEqual((response.status_code, response.json()['error']), (400, 'invalid_request'))

    def test_a_token_that_cannot_be_stored_gives_null_and_logs_the_type_only(self):
        with patch.object(PrefillToken.objects, 'create', side_effect=DatabaseError('Zebedee')), \
                self.assertLogs('mawareeth.public_api', 'WARNING') as logs:
            shown = self.calculate(body(heirs('son')))
        self.assertEqual((shown['status'], shown['case_link']), ('calculated', None))
        self.assertIn('type=DatabaseError', logs.output[0])
        self.assertNotIn('Zebedee', '\n'.join(logs.output))

    def test_no_name_or_client_id_reaches_the_url_the_logs_or_the_row(self):
        data = body([{'id': 'ZebedeeWife', 'relationship': 'wife', 'name': 'Quillon'},
                     {'id': 'ZebedeeSon', 'relationship': 'son', 'name': 'Barnaby'}],
                    died_before=[{'id': 'ZebedeeLost', 'relationship': 'daughter', 'name': 'Orsolya'}],
                    links=[{'kind': 'spouse_of', 'from': 'ZebedeeWife', 'to': 'root'}],
                    gifts=[{'person': 'ZebedeeSon', 'amount': '1'}], amount='800',
                    deaths=[{'person': 'ZebedeeSon', 'heirs': [
                        {'id': 'ZebedeeWife', 'relationship': 'mother', 'name': 'Quillon'},
                        {'id': 'ZebedeeGrandson', 'relationship': 'son', 'name': 'Thaddeus'}]}])
        with self.assertLogs(level='INFO') as logs:
            link = self.calculate(data)['case_link']
            token = link['url'].split('#')[1]
            stored = PrefillToken.objects.values().get()  # before the payload is deleted
            self.assertEqual({p['id'] for p in stored['family_and_basis']['family']['persons']}, {'p1', 'p2', 'p3', 'p4'})
            self.assertEqual(self.check(token).status_code, 200)
            self.assertEqual(self.redeem(token).status_code, 200)
        for secret in (token, self.row().token_hash):
            self.assertNotIn(secret, '\n'.join(logs.output))
        routes = [(r.route, r.outcome) for r in logs.records if r.name == 'mawareeth.foundation']
        self.assertEqual(routes, [('case-prefill', 'ok'), ('case-prefill-redeem', 'ok')])
        for word in ('Zebedee', 'Quillon', 'Barnaby', 'Orsolya', 'Thaddeus'):
            self.assertNotIn(word, link['url'] + '\n'.join(logs.output) + str(stored))


class CheckTests(PrefillTestCase):
    def test_checking_consumes_nothing_and_counts_the_link_once(self):
        token = self.token(body(heirs('son'), locale='fr'))
        for client in (self.client, self.client, APIClient(enforce_csrf_checks=True)):
            response = self.check(token, client)
            self.assertEqual(response.json(),
                             {'status': 'ready', 'locale': 'fr', 'expires_at': prefill.stamp(self.row().expires_at)})
            self.assertNotIn(settings.SESSION_COOKIE_NAME, response.cookies)
        self.assert_unredeemed()
        self.assertEqual(self.opened(), 1)
        self.assertEqual(self.redeem(token).status_code, 200)
        self.assertEqual(self.opened(), 1)

    @skipUnless(connection.vendor == 'postgresql', 'needs row locks')
    def test_two_first_checks_at_once_count_once_with_the_locale_of_the_link_and_the_country_of_the_visitor(self):
        token = self.token(body(heirs('son'), locale='fr'))
        clients = [APIClient(enforce_csrf_checks=True) for _ in range(2)]
        headers = [{**self.csrf(client), 'X-Mawareeth-Country': 'MA'} for client in clients]
        barrier, statuses = threading.Barrier(2), []

        def send(i):
            try:
                barrier.wait(10)
                statuses.append(clients[i].post(CHECK_URL, {'token': token}, format='json', secure=True,
                                                headers=headers[i]).status_code)
            finally:
                connections.close_all()

        with override_settings(CASE_LOCK_TIMEOUT_MS=10_000):
            threads = [threading.Thread(target=send, args=(i,)) for i in range(2)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(30)
        self.assertEqual(statuses, [200, 200])
        self.assertEqual(list(DailyCount.objects.filter(event='prefill_opened')
                              .values_list('locale', 'country', 'count')), [('fr', 'MA', 1)])

    def test_unusable_tokens(self):
        for token in ('x' * 43, 'short', None, 7, 'é' * 43):
            for url in (CHECK_URL, REDEEM_URL):
                response = self.post(url, {'token': token})
                self.assertEqual((response.status_code, response.json()), (404, {'error': 'unknown'}))
        token = self.token()
        PrefillToken.objects.update(expires_at=timezone.now())
        for send in (self.check, self.redeem):
            response = send(token)
            self.assertEqual((response.status_code, response.json()), (410, {'error': 'expired'}))
        self.assertEqual(self.opened(), 0)

    def test_a_link_stops_at_its_expiry_and_is_purged_from_then_on(self):
        token = self.token()
        expires_at = self.row().expires_at
        with patch('public_api.prefill.timezone.now', return_value=expires_at - timedelta(microseconds=1)):
            self.assertEqual(self.check(token).status_code, 200)
            self.assertEqual(prefill.purge(), 0)
        with patch('public_api.prefill.timezone.now', return_value=expires_at):
            self.assertEqual(self.check(token).json(), {'error': 'expired'})
            self.assertEqual(prefill.purge(), 1)

    def test_both_endpoints_share_the_limit_of_case_writes(self):
        token = self.token()
        for _ in range(119):
            self.assertEqual(self.post(CHECK_URL, {'token': 'short'}).status_code, 404)
        self.assertEqual(self.check(token).status_code, 200)
        for send in (self.check, self.redeem):
            self.assertEqual(send(token).status_code, 429)
        self.assert_unredeemed()

    @skipUnless(connection.vendor == 'postgresql', 'lock limits are PostgreSQL settings')
    def test_a_canceled_statement_keeps_the_hash_out_of_the_database_log(self):
        token, shown, claim = self.token(), [], prefill.claim

        def spy(value):
            with connection.cursor() as cursor:
                cursor.execute("SELECT current_setting('lock_timeout'), current_setting('is_superuser'), "
                               "current_setting('log_min_error_statement')")
                shown.append(cursor.fetchone())
            return claim(value)

        with patch('public_api.prefill.claim', side_effect=spy):
            self.assertEqual(self.check(token).status_code, 200)
            self.assertEqual(self.redeem(token).status_code, 200)
        for timeout, superuser, level in shown:
            self.assertEqual(timeout, f'{settings.CASE_LOCK_TIMEOUT_MS}ms')
            if superuser == 'on':
                self.assertEqual(level, 'panic')
        self.assertEqual(len(shown), 2)

    def test_the_writes_need_a_csrf_token(self):
        token = self.token()
        for url in (CHECK_URL, REDEEM_URL):
            response = APIClient(enforce_csrf_checks=True).post(url, {'token': token}, format='json', secure=True)
            self.assertEqual(response.status_code, 403)
        self.assert_unredeemed()


class RedeemTests(PrefillTestCase):
    def test_a_visitor_without_a_cookie_gets_a_new_case_at_revision_two(self):
        token = self.token(body(heirs('wife', 'son'), amount='800', locale='ar'))
        self.assertNotIn(settings.SESSION_COOKIE_NAME, self.client.cookies)
        response = self.redeem(token)
        self.assertEqual(response.status_code, 200, response.content)
        case = response.json()['case']
        self.assertEqual((response.json()['locale'], case['revision'], case['saved']), ('ar', 2, None))
        self.assertEqual([heir['relationship'] for heir in case['heirs']], ['wife', 'son'])
        self.assertEqual(self.live()['id'], case['id'])
        self.assertEqual(self.stored()['revision'], 2)
        row = self.row()
        self.assertIsNone(row.family_and_basis)
        self.assertIsNotNone(row.redeemed_at)
        self.assertEqual(self.opened(), 1)
        self.assertFalse(DailyCount.objects.filter(event='case_started').exists())
        for send in (self.check, self.redeem):
            again = send(token, APIClient(enforce_csrf_checks=True))
            self.assertEqual((again.status_code, again.json()), (410, {'error': 'used'}))

    def test_an_unsaved_case_is_replaced_only_when_the_visitor_agrees_to_that_case(self):
        token = self.token()
        case = self.ready()
        before = Session.objects.get().session_data
        for extra in ({}, {'replace': True}, {'replace': True, 'case_id': 'other', 'revision': 2},
                      {'replace': True, 'case_id': case['id'], 'revision': 1},
                      {'replace': True, 'case_id': case['id'], 'revision': 2.0},
                      {'replace': 'yes', 'case_id': case['id'], 'revision': 2}):
            response = self.redeem(token, **extra)
            self.assertEqual(response.status_code, 409, response.content)
            self.assertEqual(response.json(), {'error': 'case_exists', 'case_id': case['id'], 'revision': 2})
            self.assertEqual(Session.objects.get().session_data, before)
        self.assert_unredeemed()
        response = self.redeem(token, replace=True, case_id=case['id'], revision=2)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertNotEqual(response.json()['case']['id'], case['id'])

    def test_an_unreadable_case_is_asked_about_without_an_id(self):
        token = self.token()
        self.ready()
        self.plant(schema_version=99)
        response = self.redeem(token)
        self.assertEqual((response.status_code, response.json()),
                         (409, {'error': 'case_exists', 'case_id': None, 'revision': None}))
        self.assertEqual(self.redeem(token, replace=True, case_id=None, revision=None).status_code, 200)

    def saved_case(self, case_revision=2):
        """A signed-in visitor's live Case, linked to a Saved case that holds `case_revision` of it."""
        owner = get_user_model().objects.create_user('owner', password='x')
        self.client.force_login(owner)
        case = self.ready()
        row = SavedCase.objects.create(owner=owner, schema_version=1, snapshot={}, name='n')
        self.link_saved(case, row, case_revision)
        return case, row

    def link_saved(self, case, row, case_revision):
        session = self.client.session
        anonymous_case.set_saved_link(type('R', (), {'session': session})(), case['id'], row.pk, 1, case_revision)
        session.save()

    def test_a_case_whose_saved_copy_changed_elsewhere_or_is_gone_is_asked_about(self):
        case, row = self.saved_case()
        token = self.token()
        SavedCase.objects.filter(pk=row.pk).update(revision=2)  # another device saved over it
        self.assertEqual(self.redeem(token).status_code, 409)
        other = get_user_model().objects.create_user('other', password='x')
        SavedCase.objects.filter(pk=row.pk).update(revision=1, owner=other)
        self.assertEqual(self.redeem(token).status_code, 409)
        SavedCase.objects.all().delete()
        self.assertEqual(self.redeem(token).status_code, 409)
        self.assertEqual(self.live()['id'], case['id'])

    def test_a_fully_saved_case_is_replaced_without_asking_and_one_behind_is_not(self):
        case, row = self.saved_case(case_revision=1)
        token = self.token()
        self.assertEqual(self.redeem(token).status_code, 409)
        self.link_saved(case, row, 2)
        response = self.redeem(token)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertIsNone(response.json()['case']['saved'])

    def test_any_failure_leaves_the_case_the_saved_link_and_the_token(self):
        token = self.token()
        case, _ = self.saved_case()
        before = Session.objects.get().session_data
        # Before the token is spent, after it, while the answer is built, and at the last step.
        for target in ('public_api.prefill.consume', 'api.case_commands.record', 'api.views._with_snapshot',
                       'django.contrib.sessions.backends.db.SessionStore.save'):
            with patch(target, side_effect=DatabaseError('secret')), self.assertLogs('api.views', 'ERROR') as logs:
                response = self.redeem(token, replace=True, case_id=case['id'], revision=2)
            self.assertEqual(response.status_code, 503, response.content)
            self.assertNotIn('secret', '\n'.join(logs.output))
            self.assertEqual(Session.objects.get().session_data, before)
            self.assertEqual(self.live()['saved']['revision'], 2)
            self.assert_unredeemed()
        self.assertEqual(self.opened(), 0)

    def test_a_failure_for_a_visitor_without_a_cookie_creates_no_session(self):
        token = self.token()
        with patch('public_api.prefill.consume', side_effect=DatabaseError()), self.assertLogs('api.views', 'ERROR'):
            response = self.redeem(token)
        self.assertEqual(response.status_code, 503)
        self.assertFalse(Session.objects.exists())
        self.assert_unredeemed()

    @skipUnless(connection.vendor == 'postgresql', 'needs row locks')
    def test_two_redeems_at_once_open_exactly_one_case(self):
        token = self.token()
        clients = [APIClient(enforce_csrf_checks=True) for _ in range(2)]
        headers = [self.csrf(client) for client in clients]
        barrier, responses = threading.Barrier(2), [None, None]

        def send(i):
            try:
                barrier.wait(10)
                responses[i] = clients[i].post(REDEEM_URL, {'token': token}, format='json', secure=True,
                                               headers=headers[i])
            finally:
                connections.close_all()

        with override_settings(CASE_LOCK_TIMEOUT_MS=10_000):
            threads = [threading.Thread(target=send, args=(i,)) for i in range(2)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(30)
        self.assertEqual(sorted(r.status_code for r in responses), [200, 410])
        self.assertEqual([r.json()['error'] for r in responses if r.status_code == 410], ['used'])
        self.assertEqual(Session.objects.count(), 1)

    @skipUnless(connection.vendor == 'postgresql', 'needs row locks')
    def test_a_locked_token_or_session_row_answers_busy_and_changes_nothing(self):
        token = self.token()
        self.ready()
        before = Session.objects.get().session_data
        for rows in (PrefillToken.objects.all(), Session.objects.all()):
            held, release = threading.Event(), threading.Event()

            def hold():
                try:
                    with transaction.atomic():
                        list(rows.select_for_update())
                        held.set()
                        release.wait(20)
                finally:
                    connections.close_all()

            thread = threading.Thread(target=hold)
            thread.start()
            try:
                self.assertTrue(held.wait(10))
                response = self.redeem(token, replace=True, case_id='x', revision=2)
                self.assertEqual((response.status_code, response.json()['error']), (503, 'busy'), response.content)
            finally:
                release.set()
                thread.join(20)
            self.assertEqual(Session.objects.get().session_data, before)
            self.assert_unredeemed()


class ParityTests(PrefillTestCase):
    """The preview of the redeemed Case gives what the answer gave."""

    def test_a_link_issued_through_mcp(self):
        data = body(heirs('wife', 'son', 'daughter'), amount='800')
        response = send(APIClient(), message(arguments=data))
        self.assertEqual(response.status_code, 200, response.content)
        self.assert_parity(data, response.json()['result']['structuredContent'])

    def assert_parity(self, data, shown=None):
        shown = shown or self.calculate(data)
        client = APIClient(enforce_csrf_checks=True)
        response = self.redeem(shown['case_link']['url'].split('#')[1], client)
        self.assertEqual(response.status_code, 200, response.content)
        case_id = response.json()['case']['id']
        preview = client.get(f'{PREVIEW_URL}?case_id={case_id}', secure=True, headers={'Accept-Language': shown['locale']}).json()
        presented = preview['presented']

        # Person by person: the answer, with each id the client sent swapped for the one the Case has.
        ids = {}
        family = data['family']
        for row in (*family['heirs'], *family.get('died_before', ()),
                    *(row for death in family.get('deaths', ()) for row in death['heirs'])):
            ids.setdefault(row['id'], f'p{len(ids) + 1}')

        def renamed(value):
            if isinstance(value, dict):
                return {key: renamed(item) for key, item in value.items()}
            if isinstance(value, list):
                return [renamed(item) for item in value]
            person, mark, order = value.partition('~') if isinstance(value, str) else (None, '', '')
            return ids[person] + mark + order if person in ids else value

        expected = renamed(shown)
        self.assertEqual(expected['notices'], presented['notices'])
        if shown['status'] == 'calculated':
            self.assertEqual(without_codes(expected['heirs']), presented['rows'])
            self.assertEqual(expected['proof'], presented['evidence'])
            for key in ('unallocated', 'rounding', 'school_line', 'bequest'):
                self.assertEqual(expected[key], presented[key], key)
        elif shown['status'] == 'schools_differ':
            self.assertEqual(
                [{**school, 'shares': [{k: v for k, v in share.items() if k not in ('relationship', 'name')}
                                       for share in school['shares']]} for school in expected['schools']],
                presented['comparison']['schools'])
        else:
            self.assertEqual(presented['state'], 'refused')
            self.assertEqual([r['reason'] for r in presented['refusals']], [r['reason'] for r in shown['refusals']])
        return shown, client

    def pinned(self, case, item, **answers):
        pin = {'preset_id': item.id, 'preset_version': item.version}
        return public_request({**answered(case, item.rule_set, **answers), 'country': pin},
                              {'kind': 'country', **pin})

    def test_a_school_compare_and_amounts_in_another_currency_and_locale(self):
        family = heirs('wife', 'mother', 'son', 'daughter')
        for basis in (HANBALI, COMPARE, {'kind': 'school', 'school': 'jafari'}):
            with self.subTest(basis=basis):
                self.assert_parity(body(family, basis=basis, amount='1000.125', currency='JOD'))
        self.assert_parity(body(family, amount='100', locale='ar'))
        self.assert_parity(body(heirs('grandfather', 'brother'), basis=COMPARE, amount='100'))

    def test_later_deaths_links_and_impossible_families(self):
        for name, document in layered_cases().items():
            family = contracts.parse_family(document)
            if all(estate.heirs for estate in family.estates):
                with self.subTest(name=name):
                    self.assert_parity(public_request(layered_case(family), COMPARE))
        self.assert_parity(public_request(descendants_case(), COMPARE))
        self.assert_parity(body(heirs('husband'), gender='male'))

    def test_countries_with_facts_and_offsets(self):
        for item in registry.choices():
            with self.subTest(preset=item.id):
                self.assert_parity(self.pinned(descendants_case(), item, gift='100'))
                self.assert_parity(self.pinned(session_case('M', ['wife', 'mother', 'son']), item))

    def test_a_default_currency_that_no_longer_applies_is_kept_as_explicit(self):
        token = self.token(body(heirs('son'), amount='10'))
        row = self.row()
        row.family_and_basis['family']['estate']['currency'] = {'code': 'EUR', 'explicit': False}
        row.save()
        case = self.redeem(token).json()['case']
        self.assertEqual(case['currency'], {'code': 'EUR', 'explicit': True})

    def test_a_preset_that_is_gone_opens_without_numbers(self):
        item = next(item for item in registry.choices() if item.id == 'eg')
        token = self.token(self.pinned(session_case('M', ['wife', 'son']), item))
        row = self.row()
        row.family_and_basis['basis']['preset_version'] = '1900-01-01'
        row.save()
        response = self.redeem(token)
        self.assertEqual(response.status_code, 200, response.content)
        case_id = response.json()['case']['id']
        self.assertEqual(response.json()['case']['country'],
                         {'preset_id': 'eg', 'preset_version': '1900-01-01'})
        preview = self.client.get(f'{PREVIEW_URL}?case_id={case_id}', secure=True).json()
        self.assertEqual((preview['status'], preview['reason'], preview['presented']),
                         ('unavailable', 'preset_unavailable', None))


class PurgeTests(PrefillTestCase):
    def test_only_expired_rows_are_deleted(self):
        for _ in range(3):
            self.token()
        first, second, third = PrefillToken.objects.order_by('pk')
        PrefillToken.objects.filter(pk=first.pk).update(expires_at=timezone.now())
        PrefillToken.objects.filter(pk=second.pk).update(redeemed_at=timezone.now(), family_and_basis=None)
        out = io.StringIO()
        call_command('purge_prefill_tokens', stdout=out)
        self.assertEqual(out.getvalue(), 'prefill_purge tokens=1\n')
        self.assertEqual(set(PrefillToken.objects.values_list('pk', flat=True)), {second.pk, third.pk})

    def test_a_database_failure_fails_the_command(self):
        with patch('public_api.prefill.purge', side_effect=DatabaseError('secret')), \
                self.assertRaisesMessage(CommandError, 'database unreachable: DatabaseError'):
            call_command('purge_prefill_tokens')
