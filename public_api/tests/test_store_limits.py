"""A stalled store of the public surface: each call gives up in time, and nothing is billed or left half counted."""
import threading
import time
from contextlib import contextmanager
from unittest import skipUnless
from unittest.mock import patch

from django.db import connection, transaction
from django.test import override_settings
from django.test.utils import CaptureQueriesContext

from metrics import admission as counter
from metrics.models import DailyCount, RateWindow
from public_api.models import ApiKey, PrefillToken, UsageCounter
from public_api.tests.base import body, heirs
from public_api.tests.test_admission import IP, AdmissionTestCase
from public_api.tests.test_keys import bearer, make_key
from public_api.tests.test_mcp import message, send

# Well over the 500 ms limit, and well under a request that waits for the lock to end.
QUICK = 1.0


@contextmanager
def locked(take):
    """While the block runs, a second connection holds what `take` locked."""
    ready, release, failed = threading.Event(), threading.Event(), []

    def hold():
        try:
            with transaction.atomic():
                take()
                ready.set()
                release.wait(20)
        except Exception as error:
            failed.append(error)
        finally:
            ready.set()
            connection.close()

    thread = threading.Thread(target=hold)
    thread.start()
    ready.wait(10)
    try:
        if failed:
            raise failed[0]
        yield
    finally:
        release.set()
        thread.join()


def table(model, mode):
    def take():
        with connection.cursor() as cursor:
            cursor.execute(f'LOCK TABLE {connection.ops.quote_name(model._meta.db_table)} IN {mode} MODE')

    return take


def row(queryset):
    def take():
        assert list(queryset.select_for_update()), 'there is no row to lock'

    return take


@skipUnless(connection.vendor == 'postgresql', 'lock and statement limits are PostgreSQL settings')
@override_settings(PUBLIC_API_STORE_TIMEOUT_MS=500)
class StalledStoreTests(AdmissionTestCase):
    def mcp(self, secret=None):
        headers = {} if secret is None else {'Authorization': f'Bearer {secret}'}
        return send(self.client, message(), headers, HTTP_X_FORWARDED_FOR=IP)

    def calculate(self, secret=None):
        return self.post(body(heirs('son')), **({} if secret is None else bearer(secret)))

    def timed(self, request):
        started = time.monotonic()
        response = request()
        return response, time.monotonic() - started

    def assert_unavailable(self, request):
        response, took = self.timed(request)
        self.assertEqual(response.status_code, 503, response.content)
        self.assertIn(b'unavailable', response.content)
        self.assertLess(took, QUICK)

    def state(self):
        return (self.window(), sorted(DailyCount.objects.values_list('event', 'count')),
                sorted(UsageCounter.objects.values_list('count', flat=True)))

    def test_a_locked_admission_row_is_unavailable_without_engine_work(self):
        for name, request in (('api', self.calculate), ('mcp', self.mcp)):
            with self.subTest(name):
                self.assertEqual(request().status_code, 200)
                before = self.state()
                with locked(row(RateWindow.objects.filter(subject=counter.subject_hash(IP)))), \
                        patch('public_api.calculate.family_from_session') as engine, \
                        self.assertLogs('mawareeth.metrics', 'WARNING'):
                    self.assert_unavailable(request)
                engine.assert_not_called()
                self.assertEqual(self.state(), before)
                self.assertEqual(request().status_code, 200)

    def test_a_stalled_key_lookup_is_unavailable(self):
        _key, secret = make_key()
        for name, request in (('api', self.calculate), ('mcp', self.mcp)):
            with self.subTest(name):
                with locked(table(ApiKey, 'ACCESS EXCLUSIVE')):
                    self.assert_unavailable(lambda: request(secret))
                self.assertEqual(self.state(), ([], [], []))

    def test_a_stalled_usage_row_is_unavailable_and_not_billed(self):
        key, secret = make_key()
        for name, request in (('api', self.calculate), ('mcp', self.mcp)):
            with self.subTest(name):
                self.assertEqual(request(secret).status_code, 200)
                used = UsageCounter.objects.get(api_key=key).count
                with locked(row(UsageCounter.objects.filter(api_key=key))):
                    self.assert_unavailable(lambda: request(secret))
                self.assertEqual(UsageCounter.objects.get(api_key=key).count, used)
                self.assertEqual(request(secret).status_code, 200)

    def test_a_stalled_event_count_keeps_the_answer(self):
        with locked(table(DailyCount, 'EXCLUSIVE')), self.assertLogs('mawareeth.metrics', 'WARNING') as logs:
            response, took = self.timed(self.calculate)
        self.assertEqual(response.status_code, 200)
        self.assertLess(took, QUICK)
        self.assertEqual(self.calls(), {})
        self.assertIn('OperationalError', '\n'.join(logs.output))
        self.assertNotIn(IP, '\n'.join(logs.output))

    def test_a_stalled_token_insert_answers_without_a_link(self):
        with locked(table(PrefillToken, 'EXCLUSIVE')), self.assertLogs('mawareeth.public_api', 'WARNING') as logs:
            response, took = self.timed(self.calculate)
        self.assertEqual((response.status_code, response.json()['case_link']), (200, None))
        self.assertLess(took, QUICK)
        self.assertIn('prefill token not stored type=OperationalError', '\n'.join(logs.output))
        self.assertNotIn('INSERT', '\n'.join(logs.output))
        self.assertEqual(PrefillToken.objects.count(), 0)


@skipUnless(connection.vendor == 'postgresql', 'lock and statement limits are PostgreSQL settings')
class BoundedTests(AdmissionTestCase):
    def shown(self):
        with connection.cursor() as cursor:
            cursor.execute("SELECT current_setting('lock_timeout'), current_setting('statement_timeout'), "
                           "current_setting('log_min_error_statement'), current_setting('is_superuser')")
            return cursor.fetchone()

    def test_the_limits_last_for_one_transaction_and_keep_statement_text_out_of_the_log(self):
        before = self.shown()
        with counter.bounded(500):
            inside = self.shown()
        self.assertEqual(inside[:2], ('500ms', '500ms'))
        if before[3] == 'on':
            self.assertEqual(inside[2], 'panic')
        self.assertEqual(self.shown(), before)

    def test_no_limit_inside_an_outer_transaction_or_without_one_asked(self):
        before = self.shown()
        with transaction.atomic(), counter.bounded(500):
            self.assertEqual(self.shown(), before)
        with counter.bounded(None):
            self.assertEqual(self.shown(), before)

    def test_a_role_that_is_no_superuser_is_limited_without_failing(self):
        with connection.cursor() as cursor:
            cursor.execute('CREATE ROLE bounded_plain NOLOGIN')
            try:
                cursor.execute('SET ROLE bounded_plain')
                before = self.shown()
                with counter.bounded(500):
                    inside = self.shown()
            finally:
                cursor.execute('RESET ROLE')
                cursor.execute('DROP ROLE bounded_plain')
        self.assertEqual(before[3], 'off')
        self.assertEqual(inside, ('500ms', '500ms', *before[2:]))

    def test_the_contact_forms_admission_is_not_limited(self):
        with CaptureQueriesContext(connection) as queries:
            counter.admit('contact', IP, 5, 3600)
        self.assertNotIn('lock_timeout', ' '.join(query['sql'] for query in queries.captured_queries))
