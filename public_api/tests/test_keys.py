"""API keys: admission and billing on the API and MCP, revocation and its replay, usage, and the owner's admin."""
import contextlib
import csv
import io
import json
import logging
import re
import sys
import threading
import uuid
from datetime import datetime, timedelta, timezone as dt_timezone
from unittest import skipUnless
from pathlib import Path
from unittest.mock import Mock, patch

from babel.messages import pofile
from django.conf import settings
from django.contrib.admin.models import LogEntry
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.management import CommandError, call_command
from django.db import DatabaseError, connection, transaction
from django.test import TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone, translation
from jsonschema import Draft202012Validator

import i18n
from metrics import admission as counter
from metrics.models import RateWindow
from public_api import admission, keys, lists
from public_api.models import ApiKey, UsageCounter
from public_api.tests.base import COMPARE, URL, body, heirs
from public_api.tests.test_admission import (BASES_URL, DOCUMENT_URL, IP, JAFARI, NO_SUCH_VERSION, RELATIONSHIPS_URL,
                                             AdmissionTestCase)
from public_api.tests.test_mcp import message, send
from public_api.tests.test_openapi import closed, committed
from support.deletion import export_lines
from support.models import Ticket, TicketDeletion

MCP_URL = '/api/public/v1/mcp/'


def bearer(secret, scheme='Bearer'):
    return {'HTTP_AUTHORIZATION': f'{scheme} {secret}'}


def make_key(quota=100, name='Heavy user'):
    return keys.issue(name, 'h@example.org', quota)


@contextlib.contextmanager
def every_log():
    """Everything any logger writes, propagating or not."""
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    loggers = [logging.getLogger(), *(logging.getLogger(name) for name in list(logging.root.manager.loggerDict))]
    for logger in loggers:
        logger.addHandler(handler)
    try:
        yield stream
    finally:
        for logger in loggers:
            logger.removeHandler(handler)


def every_row():
    """The text of every stored row of every table."""
    found = []
    with connection.cursor() as cursor:
        for table in connection.introspection.table_names(cursor):
            cursor.execute(f'SELECT * FROM {connection.ops.quote_name(table)}')
            found.extend(repr(row) for row in cursor.fetchall())
    return '\n'.join(found)


class KeyTestCase(AdmissionTestCase):
    def used(self, key):
        return sum(UsageCounter.objects.filter(api_key=key).values_list('count', flat=True))

    def bucket(self, ident):
        row = RateWindow.objects.filter(subject=counter.subject_hash(ident)).first()
        return 0 if row is None else row.count

    def mcp(self, data, secret=None, client=None, forwarded=IP):
        headers = {} if secret is None else {'Authorization': f'Bearer {secret}'}
        return send(client or self.client, data, headers, HTTP_X_FORWARDED_FOR=forwarded)

    def assert_rate_limited(self, data):
        schema = {'$ref': '#/components/schemas/RateLimited', 'components': closed(committed()['components'])}
        Draft202012Validator(schema).validate(data)
        self.assertEqual(data['key_request_url'], 'https://testserver/en/contact/?topic=api_access')
        self.assertEqual(data['api_page_url'], f'https://testserver/en/api/?retry_at={data["retry_at"]}')
        for url in (data['key_request_url'], data['api_page_url']):
            self.assertIn(url, data['detail'])


@override_settings(PUBLIC_API_FREE_PER_IP_PER_HOUR=1)
class ValidKeyTests(KeyTestCase):
    def test_it_uses_its_own_bucket_and_is_billed_once(self):
        key, secret = make_key()
        self.assertEqual(self.post(body(heirs('son'))).status_code, 200)
        self.assertEqual(self.post(body(heirs('son'))).status_code, 429)
        response = self.post(body(heirs('son')), **bearer(secret))
        self.assertEqual((response.status_code, response.json()['status']), (200, 'calculated'), response.content)
        self.assertEqual((self.bucket(key.key_hash), self.bucket(IP), self.used(key)), (1, 2, 1))
        # The scheme's case does not matter.
        self.assertEqual(self.post(body(heirs('son')), **bearer(secret, 'bearer')).status_code, 200)
        self.assertEqual((self.bucket(key.key_hash), self.used(key)), (2, 2))

    def test_lists_the_document_and_list_tools_use_the_quota_and_are_not_billed(self):
        key, secret = make_key()
        responses = [self.get(RELATIONSHIPS_URL, **bearer(secret)), self.get(BASES_URL, **bearer(secret)),
                     self.get(DOCUMENT_URL, **bearer(secret)),
                     self.mcp(message(name='list_bases', arguments={}), secret)]
        self.assertEqual([r.status_code for r in responses], [200] * 4)
        self.assertEqual((self.bucket(key.key_hash), self.bucket(IP), self.used(key)), (4, 0, 0))

    def test_refusals_are_billed(self):
        key, secret = make_key()
        for basis in (JAFARI, NO_SUCH_VERSION):
            response = self.post(body(heirs('son'), basis=basis), **bearer(secret))
            self.assertEqual(response.json()['status'], 'refused', response.content)
        self.assertEqual(self.used(key), 2)

    def test_invalid_requests_and_protocol_calls_are_free(self):
        key, secret = make_key()
        self.assertEqual(self.post(body(heirs('cousin')), **bearer(secret)).status_code, 400)
        self.assertEqual(self.mcp(message('tools/list'), secret).status_code, 200)
        self.assertEqual((self.window(), self.used(key)), ([], 0))

    def test_the_quota_is_named_when_it_is_used_up_and_a_change_applies_next_time(self):
        key, secret = make_key(quota=2)
        statuses = [self.post(body(heirs('son')), **bearer(secret)).status_code for _ in range(2)]
        response = self.post(body(heirs('son')), **bearer(secret))
        self.assertEqual((statuses, response.status_code), ([200, 200], 429))
        self.assertEqual(response['Retry-After'], str(response.json()['retry_after']))
        detail = response.json()['detail']
        self.assertIn("This API key's quota is 2 requests an hour", detail)
        self.assertNotIn('free limit', detail)
        self.assertEqual(self.used(key), 2)
        ApiKey.objects.filter(pk=key.pk).update(quota_per_hour=10)
        self.assertEqual(self.post(body(heirs('son')), **bearer(secret)).status_code, 200)
        ApiKey.objects.filter(pk=key.pk).update(quota_per_hour=1)
        self.assertEqual(self.post(body(heirs('son')), **bearer(secret)).status_code, 429)
        self.assertEqual(self.used(key), 3)

    def test_other_credentials_get_the_free_limit_with_no_signal(self):
        _, secret = make_key()
        unknown = keys.PREFIX + 'a' * 43
        plain = self.get(RELATIONSHIPS_URL, forwarded='203.0.113.20')
        for index, extra in enumerate((bearer('x'), bearer('x', 'Basic'), bearer(unknown), bearer(secret, 'Basic'),
                                       bearer(secret + 'a'), {'HTTP_AUTHORIZATION': 'Bearer'})):
            address = f'203.0.113.{30 + index}'
            with self.subTest(extra=extra):
                first = self.get(RELATIONSHIPS_URL, forwarded=address, **extra)
                self.assertEqual((first.status_code, first.content), (200, plain.content))
                self.assertEqual(sorted(first.headers), sorted(plain.headers))
                self.assertEqual(self.get(RELATIONSHIPS_URL, forwarded=address, **extra).status_code, 429)
        self.assertEqual(UsageCounter.objects.count(), 0)

    def test_a_failed_lookup_is_a_503_before_any_work(self):
        _, secret = make_key()
        unreached = self.no_work()
        with patch('public_api.keys.find', side_effect=DatabaseError(secret)), every_log() as logs:
            responses = [self.post(body(heirs('son')), **bearer(secret)), self.get(RELATIONSHIPS_URL, **bearer(secret)),
                         self.get(DOCUMENT_URL, **bearer(secret)), self.mcp(message(), secret)]
        self.assertEqual([r.status_code for r in responses], [503] * 4)
        self.assertEqual(self.window(), [])
        unreached.assert_not_called()
        self.assertNotIn(secret, logs.getvalue())

    def test_an_engine_failure_uses_the_quota_and_is_not_billed(self):
        key, secret = make_key()
        with patch('public_api.calculate.family_from_session', side_effect=RuntimeError), every_log():
            for count, send_one in enumerate((lambda: self.post(body(heirs('son')), **bearer(secret)),
                                              lambda: self.mcp(message(), secret)), start=1):
                self.assertEqual(send_one().status_code, 503)
                self.assertEqual((self.bucket(key.key_hash), self.used(key)), (count, 0))

    def test_the_api_and_mcp_share_one_keys_quota_from_any_address(self):
        key, secret = make_key(quota=2)
        other = '203.0.113.99'
        self.assertEqual(self.post(body(heirs('son')), **bearer(secret)).status_code, 200)
        self.assertEqual(self.mcp(message(), secret, forwarded=other).status_code, 200)
        api = self.post(body(heirs('son')), forwarded=other, **bearer(secret))
        mcp = self.mcp(message(), secret)
        self.assertEqual((api.status_code, mcp.status_code), (429, 429))
        self.assert_rate_limited(api.json())
        self.assert_rate_limited(mcp.json()['error']['data'])
        self.assertEqual((self.used(key), self.bucket(IP), self.bucket(other)), (2, 0, 0))

    def test_two_keys_from_one_address_have_their_own_quota_and_usage(self):
        (first, one), (second, two) = make_key(quota=1), make_key(quota=2)
        statuses = [self.post(body(heirs('son')), **bearer(secret)).status_code for secret in (one, one, two, two, two)]
        self.assertEqual(statuses, [200, 429, 200, 200, 429])
        self.assertEqual((self.used(first), self.used(second)), (1, 2))

    def test_every_kind_of_answer_is_one_unit(self):
        key, secret = make_key()
        differ = body(heirs('grandfather', 'brother'), basis=COMPARE)
        answers = [(self.post(differ, **bearer(secret)).json(), 'schools_differ')]
        for data, status in ((differ, 'schools_differ'), (body(heirs('son'), basis=JAFARI), 'refused')):
            shown = self.mcp(message(arguments=data), secret).json()['result']['structuredContent']
            answers.append((shown, status))
        for shown, status in answers:
            self.assertEqual(shown['status'], status)
        self.assertEqual(self.used(key), 3)

    def test_an_unknown_or_malformed_key_gets_the_free_limit_on_mcp_and_calculate(self):
        for index, secret in enumerate(('x', keys.PREFIX + 'a' * 43)):
            for way, send_one in enumerate((
                    lambda address: self.post(body(heirs('son')), forwarded=address, **bearer(secret)),
                    lambda address: self.mcp(message(), secret, forwarded=address))):
                address = f'203.0.113.{40 + 2 * index + way}'
                with self.subTest(secret=secret, way=way):
                    self.assertEqual([send_one(address).status_code for _ in range(2)], [200, 429])
        self.assertEqual(UsageCounter.objects.count(), 0)
    def test_a_usage_unit_that_cannot_be_stored_is_a_503(self):
        key, secret = make_key()
        with patch('public_api.keys.record_usage', side_effect=DatabaseError(secret)), every_log() as logs:
            responses = [self.post(body(heirs('son')), **bearer(secret)), self.mcp(message(), secret)]
        for response in responses:
            self.assertEqual(response.status_code, 503, response.content)
            self.assertNotIn(b'shares', response.content)
            self.assertNotIn(b'"heirs"', response.content)
        self.assertEqual(self.used(key), 0)
        self.assertNotIn(secret, logs.getvalue())

    def test_a_batch_is_billed_for_what_is_answered(self):
        key, secret = make_key(quota=2)
        response = self.mcp([message(request_id=i) for i in (1, 2, 3)], secret)
        self.assertEqual(response.status_code, 200, response.content)
        answers = response.json()
        self.assertEqual(['result' in item for item in answers], [True, True, False])
        self.assertEqual(answers[2]['error']['code'], 429)
        self.assertEqual(self.used(key), 2)

    def test_no_secret_reaches_a_log_or_a_stored_row(self):
        _, secret = make_key(quota=2)
        with every_log() as logs:
            for _ in range(3):
                self.post(body(heirs('son')), **bearer(secret))
                self.mcp(message(), secret)
        self.assertIn('outcome=', logs.getvalue())
        self.assertNotIn(secret, logs.getvalue())
        self.assertNotIn(secret[len(keys.PREFIX):], every_row())


class RevokedKeyTests(KeyTestCase):
    def setUp(self):
        super().setUp()
        self.key, self.secret = make_key()
        self.assertTrue(keys.revoke(self.key.pk))

    def assert_revoked(self, response, language='en', detail='API key revoked.'):
        self.assertEqual(response.status_code, 401, response.content)
        self.assertEqual(response.json(), {'error': 'key_revoked', 'detail': detail})
        self.assertEqual((response['Content-Language'], response['WWW-Authenticate']),
                         (language, 'Bearer error="invalid_token"'))

    def test_every_endpoint_refuses_it_and_nothing_is_used(self):
        self.no_work()
        self.assert_revoked(self.post(body(heirs('son'), locale='fr'), **bearer(self.secret)), 'fr',
                            'Clé API révoquée.')
        self.assert_revoked(self.post(body(heirs('son'), basis=NO_SUCH_VERSION), **bearer(self.secret)))
        self.assert_revoked(self.get(BASES_URL + '?locale=all', **bearer(self.secret)))
        self.assert_revoked(self.get(RELATIONSHIPS_URL + '?locale=tr', **bearer(self.secret)), 'tr',
                            'API anahtarı iptal edildi.')
        self.assert_revoked(self.get(DOCUMENT_URL, **bearer(self.secret)))
        self.assertEqual((self.window(), self.calls(), UsageCounter.objects.count()), ([], {}, 0))

    def test_an_invalid_request_is_answered_as_before(self):
        response = self.post(body(heirs('cousin')), **bearer(self.secret))
        self.assertEqual((response.status_code, response.json()['error']), (400, 'ambiguous_relationship'))

    def test_mcp_tool_calls_are_refused_and_the_protocol_is_not(self):
        for data in (message(arguments=body(heirs('son'), locale='fr')),
                     message(name='list_bases', arguments={'locale': 'fr'})):
            response = self.mcp(data, self.secret)
            shown = response.json()['error']
            self.assertEqual((response.status_code, shown['code'], response['Content-Language']), (401, 401, 'fr'))
            self.assertEqual(shown['message'], 'Clé API révoquée.')
            self.assertEqual(shown['data'], {'error': 'key_revoked', 'detail': 'Clé API révoquée.'})
            self.assertEqual(response['WWW-Authenticate'], 'Bearer error="invalid_token"')
        self.assertEqual(self.mcp(message('tools/list'), self.secret).status_code, 200)
        self.assertEqual((self.window(), UsageCounter.objects.count()), ([], 0))

    def test_every_published_locale_says_so_in_its_own_words(self):
        for code in i18n.published_codes():
            with self.subTest(locale=code):
                with (Path(settings.BASE_DIR) / 'locale' / code / 'LC_MESSAGES' / 'django.po').open('rb') as handle:
                    detail = pofile.read_po(handle).get('API key revoked.').string
                self.assertEqual(detail == 'API key revoked.', code == 'en')
                self.assert_revoked(self.post(body(heirs('son'), locale=code), **bearer(self.secret)), code, detail)

    def test_a_batch_of_revoked_calls(self):
        calls = [message(request_id=i, arguments=body(heirs('son'), locale=code)) for i, code in ((1, 'tr'), (2, 'fr'))]
        response = self.mcp(calls, self.secret)
        self.assertEqual((response.status_code, response['Content-Language']), (401, 'fr, tr'), response.content)
        self.assertEqual([(item['id'], item['error']['code']) for item in response.json()], [(1, 401), (2, 401)])
        mixed = [calls[1], message(request_id=3, arguments=body(heirs('cousin')))]
        response = self.mcp(mixed, self.secret)
        self.assertEqual((response.status_code, response['Content-Language']), (200, 'en, fr'), response.content)
        revoked, invalid = response.json()
        self.assertEqual((revoked['id'], revoked['error']['code'], invalid['id']), (2, 401, 3))
        self.assertEqual(invalid['result']['structuredContent']['error'], 'ambiguous_relationship')

    def test_revoking_again_does_not_move_the_time(self):
        at = ApiKey.objects.get().revoked_at
        self.assertFalse(keys.revoke(self.key.pk))
        self.assertEqual(ApiKey.objects.get().revoked_at, at)


@skipUnless(connection.vendor == 'postgresql', 'SQLite serialises writers by failing, not waiting')
class ConcurrentKeyTests(KeyTestCase):
    def run_together(self, count, work):
        barrier = threading.Barrier(count, timeout=30)
        found, errors = [], []

        def run():
            try:
                barrier.wait()
                found.append(work())
            except Exception as error:  # pragma: no cover - reported below
                errors.append(error)
            finally:
                connection.close()

        threads = [threading.Thread(target=run) for _ in range(count)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=60)
        self.assertEqual(errors, [])
        return found

    def test_exactly_the_quota_is_admitted_and_billed(self):
        key, secret = make_key(quota=4)
        lists.relationships()  # load the catalogs before the threads
        statuses = self.run_together(10, lambda: self.post(body(heirs('son')), client=self.client_class(),
                                                           **bearer(secret)).status_code)
        self.assertEqual(sorted(statuses), [200] * 4 + [429] * 6)
        self.assertEqual(self.used(key), 4)

    def test_no_unit_is_lost(self):
        key, _ = make_key()
        self.run_together(10, lambda: keys.record_usage(key.pk))
        self.assertEqual(UsageCounter.objects.get().count, 10)


class UsageTests(TransactionTestCase):
    def test_months_are_utc(self):
        key, _ = make_key()
        cairo = dt_timezone(timedelta(hours=2))
        keys.record_usage(key.pk, datetime(2026, 12, 1, 1, 0, tzinfo=cairo))  # still November in UTC
        keys.record_usage(key.pk, datetime(2026, 11, 30, 23, 59, tzinfo=dt_timezone.utc))
        keys.record_usage(key.pk, datetime(2026, 12, 1, 0, 0, tzinfo=dt_timezone.utc))
        self.assertEqual([(month, count) for _, _, month, count in keys.usage(key)],
                         [('2026-11', 2), ('2026-12', 1)])

    def test_old_months_are_purged_and_keys_are_kept(self):
        key, _ = make_key()
        for year, month in ((2024, 11), (2024, 12), (2026, 12)):
            UsageCounter.objects.create(api_key=key, month=datetime(year, month, 1).date(), count=1)
        self.assertEqual(keys.purge_usage(datetime(2026, 12, 27, tzinfo=dt_timezone.utc)), 1)
        self.assertEqual([month for _, _, month, _ in keys.usage()], ['2024-12', '2026-12'])
        out = io.StringIO()
        call_command('purge_api_usage', stdout=out)
        self.assertRegex(out.getvalue(), r'^api_usage_purge rows=\d+\n$')
        self.assertEqual(ApiKey.objects.count(), 1)


@override_settings(ROOT_URLCONF='public_api.tests.urls')
class KeyHourTests(TransactionTestCase):
    """The real window, with the counter's clock held."""

    def test_the_quota_is_renewed_on_the_hour(self):
        _, secret = make_key(quota=1)
        start = datetime(2026, 12, 27, 10, 0, tzinfo=dt_timezone.utc)
        found = []
        for minutes in (0, 59, 60):
            clock = Mock(wraps=datetime)
            clock.now.return_value = start + timedelta(minutes=minutes)
            with patch('metrics.admission.datetime', clock):
                response = self.client.get(DOCUMENT_URL, secure=True, **bearer(secret))
            found.append((response.status_code, response.headers.get('Retry-After')))
        self.assertEqual(found, [(200, None), (429, '60'), (200, None)])


class CommandTests(TransactionTestCase):
    def test_a_database_failure_is_named_by_class_only(self):
        for command, target in (('export_api_key_revocations', 'export_lines'),
                                ('replay_api_key_revocations', 'replay'), ('purge_api_usage', 'purge_usage')):
            with self.subTest(command=command), patch.object(sys, 'stdin', io.StringIO('')), \
                    patch(f'public_api.keys.{target}', side_effect=DatabaseError('sentinel')), \
                    self.assertRaises(CommandError) as raised:
                call_command(command, stdout=io.StringIO())
            self.assertEqual(str(raised.exception), 'database unreachable: DatabaseError')

    def test_the_purge_prints_how_many_it_deleted(self):
        key, _ = make_key()
        for month in (1, 2):
            UsageCounter.objects.create(api_key=key, month=datetime(2000, month, 1).date(), count=1)
        out = io.StringIO()
        call_command('purge_api_usage', stdout=out)
        self.assertEqual((out.getvalue(), UsageCounter.objects.count()), ('api_usage_purge rows=2\n', 0))


class ReplayTests(TransactionTestCase):
    def export(self):
        out = io.StringIO()
        call_command('export_api_key_revocations', stdout=out)
        return out.getvalue()

    def replay(self, text):
        out = io.StringIO()
        with patch.object(sys, 'stdin', io.StringIO(text)):
            call_command('replay_api_key_revocations', stdout=out)
        return out.getvalue().strip()

    def test_a_restored_key_is_revoked_again_and_a_missing_one_is_stored(self):
        restored, secret = make_key()
        keys.revoke(restored.pk)
        lost, lost_secret = make_key(name='Issued after the backup')
        keys.revoke(lost.pk)
        make_key(name='Active')
        exported = self.export()
        self.assertEqual(len(exported.splitlines()), 2)
        for hidden in (secret, lost_secret, 'h@example.org'):
            self.assertNotIn(hidden, exported)
        at = ApiKey.objects.get(pk=restored.pk).revoked_at
        ApiKey.objects.filter(pk=restored.pk).update(revoked_at=None)
        ApiKey.objects.filter(pk=lost.pk).delete()
        self.assertEqual(self.replay(exported), 'api_key_replay entries=2 revoked=1 created=1')
        self.assertEqual(ApiKey.objects.get(pk=restored.pk).revoked_at, at)
        self.assertIsNotNone(keys.find(lost_secret).revoked_at)
        with override_settings(ROOT_URLCONF='public_api.tests.urls'):
            for revoked in (secret, lost_secret):
                api = self.client.post(URL, json.dumps(body(heirs('son'))), content_type='application/json',
                                       secure=True, **bearer(revoked))
                mcp = send(self.client, message(), {'Authorization': f'Bearer {revoked}'})
                self.assertEqual((api.status_code, mcp.status_code), (401, 401))
        rows = list(ApiKey.objects.order_by('pk').values())
        self.assertEqual(self.replay(exported), 'api_key_replay entries=2 revoked=0 created=0')
        self.assertEqual(list(ApiKey.objects.order_by('pk').values()), rows)

    def test_the_export_and_the_sql_of_the_restore_runbook_print_the_line_the_host_accepts(self):
        # `monitor.sh` validates this format with a pattern of its own.
        for moment in (datetime(2026, 12, 4, 10, 20, 30, tzinfo=dt_timezone.utc),
                       datetime(2026, 7, 1, 0, 0, 5, tzinfo=dt_timezone.utc)):
            key, _ = make_key()
            ApiKey.objects.filter(pk=key.pk).update(revoked_at=moment)
        make_key()
        first, second = ApiKey.objects.filter(revoked_at__isnull=False).order_by('pk')
        exported = self.export()
        self.assertEqual(exported, f'{first.key_hash}\t2026-12-04T10:20:30Z\n{second.key_hash}\t2026-07-01T00:00:05Z\n')
        runbook = (settings.BASE_DIR / 'deploy' / 'README.md').read_text(encoding='utf-8')
        query, = re.findall(r'^ *COPY \((SELECT key_hash, .*)\) TO STDOUT;$', runbook, re.MULTILINE)
        with transaction.atomic(), connection.cursor() as cursor:
            cursor.execute("SET LOCAL TimeZone = 'Asia/Riyadh'")
            cursor.execute(query)
            self.assertEqual(''.join('\t'.join(row) + '\n' for row in cursor.fetchall()), exported)

    def test_the_sql_of_the_restore_runbook_prints_the_support_deletions_as_the_export_does(self):
        for number, reason in ((9, 'request'), (4, 'retention')):
            TicketDeletion.objects.create(token_hash=str(number) * 64, number=number, reason=reason,
                                          deleted_at=datetime(2026, 7, number, 0, 0, 5, tzinfo=dt_timezone.utc))
        runbook = (settings.BASE_DIR / 'deploy' / 'README.md').read_text(encoding='utf-8')
        query, = re.findall(r'^ *COPY \((SELECT token_hash, .*)\) TO STDOUT;$', runbook, re.MULTILINE)
        exported = list(export_lines())
        with transaction.atomic(), connection.cursor() as cursor:
            cursor.execute("SET LOCAL TimeZone = 'Asia/Riyadh'")
            cursor.execute(query)
            self.assertEqual(['\t'.join(map(str, row)) for row in cursor.fetchall()], exported)

    def test_a_malformed_line_changes_nothing_and_is_named_by_number_only(self):
        key, _ = make_key()
        good = f'{key.key_hash}\t2026-12-04T10:20:30Z'
        for bad in ('sentinel', f'{key.key_hash}\t2026-13-04T10:20:30Z', f'{key.key_hash} 2026-12-04T10:20:30Z', ''):
            with self.subTest(bad=bad), self.assertRaises(CommandError) as raised:
                self.replay(f'{good}\n{bad}\nx\n')
            self.assertEqual(str(raised.exception), 'malformed line 2')
        self.assertIsNone(ApiKey.objects.get().revoked_at)

    def test_no_revocation_exports_nothing(self):
        make_key()
        self.assertEqual(self.export(), '')
        self.assertEqual(self.replay(''), 'api_key_replay entries=0 revoked=0 created=0')

    def test_restore_check_counts_the_keys(self):
        key, _ = make_key()
        revoked, _ = make_key()
        keys.revoke(revoked.pk)
        keys.record_usage(key.pk)
        out = io.StringIO()
        call_command('restore_check', stdout=out)
        self.assertIn('api_keys active=1 revoked=1 usage_rows=1\n', out.getvalue())
        self.assertNotIn(key.key_hash, out.getvalue())


class AdminTests(TransactionTestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_superuser('owner', 'o@example.com', 'pw')
        self.client.force_login(self.owner)
        self.ticket = self.make_ticket('api_access')

    def make_ticket(self, topic):
        return Ticket.objects.create(topic=topic, email='v@example.org', locale='en', idempotency_key=uuid.uuid4())

    def url(self, name, *args):
        with translation.override('en'):
            return reverse(f'admin:{name}', args=args)

    def issue(self, ticket='', **changes):
        data = {'name': 'Heavy user', 'contact_reference': 'h@example.org', 'quota_per_hour': '500', 'ticket': ticket,
                **changes}
        return self.client.post(self.url('public_api_apikey_add'), data, secure=True)

    def change(self, key, **changes):
        data = {'name': key.name, 'contact_reference': key.contact_reference, 'quota_per_hour': key.quota_per_hour,
                **changes}
        return self.client.post(self.url('public_api_apikey_change', key.pk), data, secure=True)

    def get(self, url):
        return self.client.get(url, secure=True)

    def test_from_the_ticket_to_a_working_key_whose_secret_is_shown_once(self):
        ticket_url = self.url('support_ticket_change', self.ticket.pk)
        add_url = self.url('public_api_apikey_add')
        self.assertContains(self.get(ticket_url), f'{add_url}?ticket={self.ticket.number}')
        self.assertContains(self.get(f'{add_url}?ticket={self.ticket.number}'), f'value="{self.ticket.number}"')
        with every_log() as logs:
            response = self.issue(str(self.ticket.number))
            self.assertEqual(response.status_code, 200)
            self.assertIn('no-store', response['Cache-Control'])
            secret = response.context_data['secret']
            self.assertContains(response, secret, count=1)
            key = ApiKey.objects.get()
            self.assertEqual((key.key_hash, key.quota_per_hour), (keys.digest(secret), 500))
            self.assertRegex(secret, r'^mwr_[A-Za-z0-9_-]{43}$')
            self.assertEqual(Ticket.objects.get(pk=self.ticket.pk).api_key, key)
            later = [self.get(url) for url in (
                ticket_url, add_url, self.url('public_api_apikey_changelist'),
                self.url('public_api_apikey_change', key.pk), self.url('public_api_apikey_history', key.pk),
                self.url('public_api_apikey_usage', key.pk), self.url('public_api_apikey_usage_all'))]
        for page in later:
            self.assertEqual(page.status_code, 200)
            self.assertNotIn(secret, page.content.decode())
        self.assertContains(later[0], self.url('public_api_apikey_change', key.pk))
        self.assertContains(later[3], ticket_url)
        self.assertEqual(LogEntry.objects.get().object_repr, f'Heavy user (#{key.pk})')
        kept = ''.join([logs.getvalue(), every_row(), str(dict(self.client.session)), str(self.client.cookies),
                        str(response.cookies)])
        self.assertNotIn(secret[len(keys.PREFIX):], kept)
        with override_settings(ROOT_URLCONF='public_api.tests.urls'):
            api = self.client.post(URL, json.dumps(body(heirs('son'))), content_type='application/json', secure=True,
                                   **bearer(secret))
            mcp = send(self.client, message(), {'Authorization': f'Bearer {secret}'})
        self.assertEqual((api.status_code, mcp.status_code), (200, 200))
        self.assertEqual(UsageCounter.objects.get().count, 2)

    def test_the_ticket_is_optional_and_must_be_an_api_access_one(self):
        other = self.make_ticket('something_else')
        for number in (str(other.number), '999999', str(2 ** 70), 'x'):
            response = self.issue(number)
            self.assertNotIn('secret', response.context_data, number)
            self.assertIn('ticket', response.context_data['form'].errors)
        self.assertEqual(ApiKey.objects.count(), 0)
        self.assertIn('secret', self.issue().context_data)
        self.assertNotContains(self.get(self.url('support_ticket_change', other.pk)), 'Issue an API key')

    def test_name_and_contact_refuse_a_key_and_the_quota_is_at_least_one(self):
        secret = keys.PREFIX + 'b' * 43
        for field, value in (('name', f'x {secret}'), ('contact_reference', secret), ('quota_per_hour', '0')):
            response = self.issue(**{field: value})
            self.assertIn(field, response.context_data['form'].errors)
        self.assertEqual(ApiKey.objects.count(), 0)
        key, _ = make_key()
        self.assertEqual(self.change(key, name=secret).status_code, 200)
        self.assertEqual(ApiKey.objects.get().name, key.name)

    def test_change_revoke_and_a_stale_form(self):
        key, _ = make_key()
        stale = {'name': key.name, 'contact_reference': key.contact_reference, 'quota_per_hour': key.quota_per_hour}
        self.assertEqual(self.change(key, quota_per_hour=7).status_code, 302)
        self.assertEqual(ApiKey.objects.get().quota_per_hour, 7)
        self.assertEqual(self.change(key, revoke='on').status_code, 302)
        at = ApiKey.objects.get().revoked_at
        self.assertIsNotNone(at)
        url = self.url('public_api_apikey_change', key.pk)
        self.assertNotContains(self.get(url), 'name="revoke"')
        self.assertEqual(self.client.post(url, {**stale, 'name': 'Renamed'}, secure=True).status_code, 302)
        row = ApiKey.objects.get()
        self.assertEqual((row.name, row.revoked_at), ('Renamed', at))

    def test_a_key_revoked_in_the_admin_stops_working_at_once(self):
        key, secret = make_key()

        def calls():
            with override_settings(ROOT_URLCONF='public_api.tests.urls'):
                api = self.client.post(URL, json.dumps(body(heirs('son'))), content_type='application/json',
                                       secure=True, **bearer(secret))
                mcp = send(self.client, message(), {'Authorization': f'Bearer {secret}'})
            used = sum(UsageCounter.objects.values_list('count', flat=True))
            return api.status_code, mcp.status_code, used

        self.assertEqual(calls(), (200, 200, 2))
        self.assertEqual(self.change(key, revoke='on').status_code, 302)
        self.assertEqual(calls(), (401, 401, 2))

    def test_a_key_is_never_deleted(self):
        key, _ = make_key()
        response = self.client.post(self.url('public_api_apikey_delete', key.pk), {'post': 'yes'}, secure=True)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(ApiKey.objects.count(), 1)

    def test_usage_is_shown_by_month_and_exported(self):
        key, _ = make_key(name='=HYPERLINK("x")')
        other, _ = make_key(name='Other')
        keys.record_usage(key.pk, datetime(2026, 11, 3, tzinfo=dt_timezone.utc))
        for _ in range(2):
            keys.record_usage(key.pk, datetime(2026, 12, 3, tzinfo=dt_timezone.utc))
        keys.record_usage(other.pk, datetime(2026, 12, 3, tzinfo=dt_timezone.utc))
        page = self.get(self.url('public_api_apikey_change', key.pk))
        self.assertContains(page, '<tr><td>2026-11</td><td>1</td></tr><tr><td>2026-12</td><td>2</td></tr>')
        self.assertContains(page, self.url('public_api_apikey_usage', key.pk))
        self.assertContains(self.get(self.url('public_api_apikey_changelist')),
                            self.url('public_api_apikey_usage_all'))
        name = '\'=HYPERLINK("x")'
        rows = [['key_id', 'name', 'month', 'requests'], [str(key.pk), name, '2026-11', '1'],
                [str(key.pk), name, '2026-12', '2']]
        for url, expected in ((self.url('public_api_apikey_usage', key.pk), rows),
                              (self.url('public_api_apikey_usage_all'),
                               [*rows, [str(other.pk), 'Other', '2026-12', '1']])):
            response = self.get(url)
            self.assertEqual(response['Content-Type'], 'text/csv; charset=utf-8')
            self.assertIn('attachment', response['Content-Disposition'])
            self.assertEqual(list(csv.reader(io.StringIO(response.content.decode()))), expected)

    def test_only_the_owner_may_see_or_change_keys(self):
        key, _ = make_key()
        staff = get_user_model().objects.create_user('staff', 's@example.com', 'pw', is_staff=True)
        staff.user_permissions.add(*Permission.objects.filter(content_type__app_label='public_api'))
        self.client.force_login(staff)
        urls = [self.url('public_api_apikey_changelist'), self.url('public_api_apikey_add'),
                self.url('public_api_apikey_change', key.pk), self.url('public_api_apikey_history', key.pk),
                self.url('public_api_apikey_usage', key.pk), self.url('public_api_apikey_usage_all')]
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.get(url).status_code, 403)
        self.assertEqual(self.issue().status_code, 403)
        self.assertEqual(self.change(key, revoke='on').status_code, 403)
        self.assertEqual((ApiKey.objects.count(), ApiKey.objects.get().revoked_at), (1, None))

    def test_a_reply_that_holds_a_key_is_refused(self):
        _, secret = make_key()
        response = self.client.post(self.url('support_ticket_change', self.ticket.pk), {
            'state': 'open', 'reply': f'Your key: {secret}', 'messages-TOTAL_FORMS': '0',
            'messages-INITIAL_FORMS': '0', 'messages-MIN_NUM_FORMS': '0', 'messages-MAX_NUM_FORMS': '1000'},
            secure=True)
        self.assertContains(response, 'Never send a key by Ticket')
        self.assertFalse(self.ticket.messages.exists())
        self.assertNotIn(secret, every_row())

    def test_the_previous_release_can_still_create_a_ticket(self):
        with connection.cursor() as cursor:
            columns = {column.name: column for column in
                       connection.introspection.get_table_description(cursor, Ticket._meta.db_table)}
        self.assertTrue(columns['api_key_id'].null_ok)
        now = timezone.now()
        old = [field for field in Ticket._meta.concrete_fields if field.name not in ('api_key', 'number')]
        values = Ticket(topic='api_access', email='v@example.org', locale='en', idempotency_key=uuid.uuid4(),
                        created_at=now)
        with connection.cursor() as cursor:
            cursor.execute(
                f'INSERT INTO {Ticket._meta.db_table} ({", ".join(field.column for field in old)}) '
                f'VALUES ({", ".join(["%s"] * len(old))})',
                [field.get_db_prep_save(getattr(values, field.attname), connection) for field in old])
        self.assertEqual(Ticket.objects.filter(api_key__isnull=True).count(), 2)
