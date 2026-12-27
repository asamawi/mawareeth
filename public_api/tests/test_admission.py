"""Admission of the public endpoints against the real counter and event tables."""
import json
import threading
from collections import Counter
from datetime import datetime, timedelta, timezone as dt_timezone
from unittest import skipUnless
from unittest.mock import Mock, patch

from django.db import DatabaseError, connection
from django.test import TransactionTestCase, override_settings
from django.test.utils import CaptureQueriesContext
from jsonschema import Draft202012Validator

from metrics import admission as counter
from metrics.models import DailyCount, RateWindow
from public_api import admission, lists, views
from public_api.models import PrefillToken
from public_api.tests.base import URL, body, heirs
from public_api.tests.test_openapi import closed, committed

RELATIONSHIPS_URL = '/api/public/v1/relationships/'
BASES_URL = '/api/public/v1/bases/'
DOCUMENT_URL = '/api/public/v1/openapi.json'
IP = '203.0.113.7'
CLOUDFLARE = '198.51.100.1'
# One window for the whole test run, so that no test can straddle two.
WINDOW = 10 ** 9
JAFARI = {'kind': 'school', 'school': 'jafari'}
NO_SUCH_VERSION = {'kind': 'country', 'preset_id': 'eg', 'preset_version': '1900-01-01'}


@override_settings(ROOT_URLCONF='public_api.tests.urls', PUBLIC_API_FREE_PER_IP_PER_HOUR=60)
class AdmissionTestCase(TransactionTestCase):
    def setUp(self):
        patcher = patch.object(admission, 'WINDOW_SECONDS', WINDOW)
        patcher.start()
        self.addCleanup(patcher.stop)

    def post(self, data, forwarded=IP, client=None, **extra):
        raw = data if isinstance(data, str) else json.dumps(data)
        return (client or self.client).post(URL, raw, content_type='application/json', secure=True,
                                            HTTP_X_FORWARDED_FOR=forwarded, **extra)

    def get(self, url, forwarded=IP, **extra):
        return self.client.get(url, secure=True, HTTP_X_FORWARDED_FOR=forwarded, **extra)

    def every_endpoint(self):
        return [lambda: self.post(body(heirs('son'))), lambda: self.get(RELATIONSHIPS_URL),
                lambda: self.get(BASES_URL), lambda: self.get(DOCUMENT_URL)]

    def window(self):
        return sorted(RateWindow.objects.values_list('scope', 'count'))

    def calls(self):
        found = Counter()
        for row in DailyCount.objects.filter(event='api_call'):
            found[row.locale] += row.count
        return dict(found)

    def no_work(self):
        """Patches that fail the request if the engine, a list or the document is reached."""
        unreached = Mock(side_effect=AssertionError('reached'))
        for patcher in (patch('public_api.calculate.family_from_session', unreached),
                        patch.object(views.RelationshipsView, 'listing', unreached),
                        patch.object(views.BasesView, 'listing', unreached),
                        patch.object(views, 'DOCUMENT', Mock(read_bytes=unreached))):
            patcher.start()
            self.addCleanup(patcher.stop)
        return unreached


class WithinTheLimitTests(AdmissionTestCase):
    def test_results_refusals_lists_and_the_document_share_one_bucket_and_are_counted(self):
        responses = [
            self.post(body(heirs('son'), locale='fr')),
            self.post(body(heirs('son'), basis=JAFARI)),
            self.post(body(heirs('son'), basis=NO_SUCH_VERSION)),
            self.get(RELATIONSHIPS_URL),
            self.get(BASES_URL + '?locale=all'),
            self.get(BASES_URL + '?locale=ar'),
            self.get(DOCUMENT_URL),
        ]
        self.assertEqual([r.status_code for r in responses], [200] * 7)
        self.assertEqual([r.json().get('status') for r in responses[:3]], ['calculated', 'refused', 'refused'])
        self.assertEqual(self.window(), [('public_api', 7)])
        self.assertEqual(self.calls(), {'en': 4, 'fr': 1, 'ar': 1, 'unknown': 1})

    def test_the_only_queries_are_the_counter_the_count_and_the_link_and_no_cookie_is_set(self):
        self.client.cookies['sessionid'] = 'a' * 32
        for send, writes in (
                (lambda: self.post(body(heirs('son')), HTTP_AUTHORIZATION='Bearer unknown-key'), 3),
                (lambda: self.post({**body(heirs('son')), 'include_case_link': False}), 2),
                (lambda: self.get(RELATIONSHIPS_URL, HTTP_AUTHORIZATION='Basic x'), 2)):
            with CaptureQueriesContext(connection) as queries:
                response = send()
            self.assertEqual(response.status_code, 200)
            self.assertFalse(response.cookies)
            statements = [q['sql'] for q in queries.captured_queries]
            tables = [s for s in statements if s.startswith(('SELECT', 'INSERT', 'UPDATE', 'DELETE'))]
            self.assertEqual(len(tables), writes, statements)
            self.assertIn(RateWindow._meta.db_table, tables[0])
            self.assertIn(DailyCount._meta.db_table, tables[1])
            for insert in tables[2:]:
                self.assertTrue(insert.startswith(f'INSERT INTO "{PrefillToken._meta.db_table}"'), insert)

    def test_the_count_holds_the_country_caddy_vouched_for(self):
        for country in ({'HTTP_X_MAWAREETH_COUNTRY': 'FR'}, {'HTTP_X_MAWAREETH_COUNTRY': 'xx'}, {}):
            self.assertEqual(self.get(DOCUMENT_URL, **country).status_code, 200)
        self.assertEqual(sorted(DailyCount.objects.values_list('event', 'locale', 'country', 'count')),
                         [('api_call', 'en', 'FR', 1), ('api_call', 'en', 'unknown', 2)])

    def test_a_failed_event_count_does_not_change_the_answer(self):
        with patch('metrics.record._upsert', side_effect=DatabaseError(IP)), \
                self.assertLogs('mawareeth.metrics', 'WARNING') as logs:
            responses = [send() for send in self.every_endpoint()]
        self.assertEqual([r.status_code for r in responses], [200] * 4)
        self.assertNotIn(IP, '\n'.join(logs.output))


class OverTheLimitTests(AdmissionTestCase):
    def test_request_61_is_refused(self):
        for _ in range(60):
            self.assertEqual(self.get(DOCUMENT_URL).status_code, 200)
        self.assertEqual(self.get(DOCUMENT_URL).status_code, 429)

    @override_settings(PUBLIC_API_FREE_PER_IP_PER_HOUR=1)
    def test_every_endpoint_says_when_to_retry_and_how_to_get_a_key(self):
        self.assertEqual(self.get(DOCUMENT_URL).status_code, 200)
        schema = {'$ref': '#/components/schemas/RateLimited', 'components': closed(committed()['components'])}
        self.no_work()
        self.client.cookies['sessionid'] = 'a' * 32
        sends = [*self.every_endpoint(),
                 lambda: self.post(body(heirs('son'), basis=JAFARI, locale='ar')),
                 lambda: self.post(body([{'relationship': 'son', 'name': 'Zebedee'}], basis=NO_SUCH_VERSION))]
        with self.assertLogs('mawareeth.public_api', 'INFO') as logs:
            responses = [send() for send in sends]
        for response in responses:
            self.assertEqual(response.status_code, 429, response.content)
            self.assertFalse(response.cookies)
            shown = response.json()
            Draft202012Validator(schema).validate(shown)
            self.assertEqual(set(shown), {'error', 'detail', 'retry_after', 'retry_at', 'key_request_url',
                                          'api_page_url'})
            self.assertEqual((shown['error'], response['Retry-After'], response['Content-Language']),
                             ('rate_limited', str(shown['retry_after']), 'en'))
            retry_at = datetime.strptime(shown['retry_at'], '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=dt_timezone.utc)
            self.assertAlmostEqual((retry_at - datetime.now(dt_timezone.utc)).total_seconds(), shown['retry_after'],
                                   delta=5)
            self.assertEqual(shown['key_request_url'], 'https://testserver/en/contact/?topic=api_access')
            self.assertEqual(shown['api_page_url'], f'https://testserver/en/api/?retry_at={shown["retry_at"]}')
            for text in (shown['retry_at'], 'limit is 1 ', '"API access"', 'Ticket', shown['key_request_url'],
                         shown['api_page_url']):
                self.assertIn(text, shown['detail'])
            for hidden in (IP, 'Zebedee'):
                self.assertNotIn(hidden, response.content.decode())
        written = '\n'.join(logs.output)
        self.assertEqual(written.count('outcome=rate_limited status=429'), len(sends))
        for hidden in (IP, 'Zebedee'):
            self.assertNotIn(hidden, written)
        self.assertEqual(self.calls(), {'en': 1})

    @override_settings(PUBLIC_API_FREE_PER_IP_PER_HOUR=1)
    def test_an_invalid_request_is_answered_as_before_and_never_counted(self):
        invalid = [
            (lambda: self.post('{'), 400, 'malformed_json'),
            (lambda: self.post(body(heirs('cousin'))), 400, 'ambiguous_relationship'),
            (lambda: self.post(body(heirs('son'), amount='1.001', currency='SAR')), 400, 'invalid_amount'),
            (lambda: self.post(' ' * (views.MAX_BODY_BYTES + 1)), 413, 'too_large'),
            (lambda: self.get(URL), 405, 'method_not_allowed'),
            (lambda: self.get(RELATIONSHIPS_URL + '?locale=de'), 400, 'unsupported_locale'),
            (lambda: self.get(BASES_URL + '?lang=en'), 400, 'unknown_key'),
            (lambda: self.get(DOCUMENT_URL, HTTP_ACCEPT='text/html'), 406, 'not_acceptable'),
            (lambda: self.client.post(URL + '?format=xml', '{}', content_type='application/json', secure=True,
                                      HTTP_X_FORWARDED_FOR=IP), 404, 'not_found'),
        ]

        def check():
            for send, status, error in invalid:
                response = send()
                self.assertEqual((response.status_code, response.json()['error']), (status, error), response.content)

        check()
        self.assertEqual((self.window(), self.calls()), ([], {}))
        self.assertEqual([self.get(DOCUMENT_URL).status_code for _ in range(2)], [200, 429])
        check()
        self.assertEqual((self.window(), self.calls()), ([('public_api', 2)], {'en': 1}))

    def test_a_window_stored_earlier_or_elsewhere_still_counts(self):
        start = counter._window_start(datetime.now(dt_timezone.utc), WINDOW)
        RateWindow.objects.create(scope='public_api', subject=counter.subject_hash(IP), window_start=start, count=60)
        self.assertEqual(self.get(RELATIONSHIPS_URL).status_code, 429)
        self.assertEqual(RateWindow.objects.get().count, 61)


@override_settings(ROOT_URLCONF='public_api.tests.urls', PUBLIC_API_FREE_PER_IP_PER_HOUR=1)
class HourTests(TransactionTestCase):
    """The real window, with the counter's clock held."""

    def test_the_limit_is_renewed_on_the_hour(self):
        start = datetime(2026, 12, 27, 10, 0, tzinfo=dt_timezone.utc)
        found = []
        for minutes in (0, 59, 60):
            clock = Mock(wraps=datetime)
            clock.now.return_value = start + timedelta(minutes=minutes)
            with patch('metrics.admission.datetime', clock):
                response = self.client.get(DOCUMENT_URL, secure=True, HTTP_X_FORWARDED_FOR=IP)
            found.append((response.status_code, response.headers.get('Retry-After')))
        self.assertEqual(found, [(200, None), (429, '60'), (200, None)])


class StoreDownTests(AdmissionTestCase):
    def test_nothing_is_served(self):
        self.no_work()
        self.client.cookies['sessionid'] = 'a' * 32
        with patch('metrics.admission.admit', side_effect=counter.AdmissionUnavailable), \
                self.assertLogs('mawareeth.public_api', 'INFO') as logs:
            responses = [send() for send in self.every_endpoint()]
        for response in responses:
            self.assertEqual((response.status_code, response['Content-Language'], response.json()),
                             (503, 'en', {'error': 'unavailable', 'detail': 'try again later'}))
            self.assertFalse(response.cookies)
        self.assertEqual('\n'.join(logs.output).count('outcome=admission_unavailable status=503'), 4)
        self.assertNotIn(IP, '\n'.join(logs.output))
        self.assertEqual(self.calls(), {})


@override_settings(PUBLIC_API_FREE_PER_IP_PER_HOUR=1)
class ClientAddressTests(AdmissionTestCase):
    def statuses(self, *forwarded):
        return [self.get(DOCUMENT_URL, forwarded=value).status_code for value in forwarded]

    def test_entries_a_client_can_write_do_not_change_the_bucket(self):
        self.assertEqual(self.statuses(f'{IP}, {CLOUDFLARE}', f'1.2.3.4, {IP}, {CLOUDFLARE}',
                                       f'5.6.7.8, 9.9.9.9, {IP}, {CLOUDFLARE}'), [200, 429, 429])
        self.assertEqual(RateWindow.objects.get().subject, counter.subject_hash(IP))

    def test_two_addresses_have_two_buckets_and_one_ipv6_network_has_one(self):
        self.assertEqual(self.statuses(IP, '203.0.113.8'), [200, 200])
        self.assertEqual(self.statuses('2001:db8:1:2::1', '2001:db8:1:2:ffff::2', '2001:db8:1:3::1'), [200, 429, 200])


@skipUnless(connection.vendor == 'postgresql', 'SQLite serialises writers by failing, not waiting')
@override_settings(PUBLIC_API_FREE_PER_IP_PER_HOUR=4)
class ConcurrentTests(AdmissionTestCase):
    def test_exactly_the_limit_is_admitted(self):
        count = 10
        barrier = threading.Barrier(count, timeout=30)
        statuses, errors = [], []

        def run():
            try:
                client = self.client_class()
                barrier.wait()
                statuses.append(self.post(body(heirs('son')), client=client).status_code)
            except Exception as error:  # pragma: no cover - reported below
                errors.append(error)
            finally:
                connection.close()

        lists.relationships()  # load the catalogs before the threads
        threads = [threading.Thread(target=run) for _ in range(count)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=60)
        self.assertEqual(errors, [])
        self.assertEqual(sorted(statuses), [200] * 4 + [429] * 6)
        self.assertEqual((self.window(), self.calls()), ([('public_api', 10)], {'en': 4}))
