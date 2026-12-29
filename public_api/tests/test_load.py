"""The load run against two live servers on the test database, with a few samples."""
import io
import json
import os
import tempfile
import threading
import time
from collections import Counter
from contextlib import contextmanager
from datetime import timedelta
from unittest import skipUnless
from unittest.mock import patch

from django.conf import settings
from django.core.management import call_command
from django.db import connection, transaction
from django.test import LiveServerTestCase, SimpleTestCase, TransactionTestCase, override_settings
from django.utils import timezone

from metrics.admission import subject_hash
from metrics.models import DailyCount, RateWindow
from public_api import admission, keys, load
from public_api.management.commands.public_api_scan_logs import scan
from public_api.models import ApiKey, PrefillToken, UsageCounter
from public_api.tests.test_store_limits import locked, row

ROWS = (RateWindow, DailyCount, ApiKey, UsageCounter, PrefillToken)


@skipUnless(connection.vendor == 'postgresql', 'the load run needs PostgreSQL')
@override_settings(PUBLIC_API_ENABLED=True, PUBLIC_API_FREE_PER_IP_PER_HOUR=10)
class LoadRunTests(LiveServerTestCase):
    host = '127.0.0.1'

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        second = cls._create_server_thread({})
        second.daemon = True
        second.start()
        cls.addClassCleanup(second.terminate)
        second.is_ready.wait()
        if second.error:
            raise second.error
        cls.targets = [cls.live_server_url, f'http://{cls.host}:{second.port}']

    def setUp(self):
        # One window for the whole run; the latency budget of a test runner is not the one measured.
        for patcher in (patch.object(admission, 'WINDOW_SECONDS', 10 ** 9),
                        patch.object(load, 'LATENCY_LIMIT_MS', 60_000)):
            patcher.start()
            self.addCleanup(patcher.stop)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = os.path.join(folder.name, 'result.json')

    def run_load(self, targets=None):
        out, err, code = io.StringIO(), io.StringIO(), 0
        args = [item for target in (targets or self.targets) for item in ('--target', target)]
        try:
            call_command('public_api_load', *args, '--label', 'test', '--samples', '2', '--json', self.path,
                         stdout=out, stderr=err)
        except SystemExit as error:
            code = error.code
        return code, out.getvalue(), err.getvalue()

    def assert_no_rows(self):
        self.assertEqual({model.__name__: model.objects.count() for model in ROWS},
                         {model.__name__: 0 for model in ROWS})

    def test_all_gates_pass_and_only_its_own_rows_are_removed(self):
        other, _secret = keys.issue('Someone', 'someone@example.org', 5)
        UsageCounter.objects.create(api_key=other, month=timezone.now().date().replace(day=1), count=3)
        RateWindow.objects.create(scope='public_api', subject=subject_hash('203.0.113.9'), window_start=timezone.now(),
                                  count=2)
        DailyCount.objects.create(day=timezone.now().date(), event='api_call', locale='en', country='FR', count=4)
        PrefillToken.objects.create(token_hash='a' * 64, family_and_basis={}, locale='en', created_at=timezone.now(),
                                    expires_at=timezone.now() + timedelta(days=1))
        before = {model: list(model.objects.values()) for model in ROWS}
        sent, real = Counter(), load._send

        def counted(call):
            sent[call.group, call.target] += 1
            return real(call)

        with patch.object(load, '_send', counted):
            code, out, err = self.run_load()
        with open(self.path, encoding='utf-8') as handle:
            result = json.load(handle)
        self.assertEqual(code, 0, (out, err, result['gates']))
        self.assertEqual((result['passed'], result['label'], len(result['targets'])), (True, 'test', 2))
        self.assertEqual(sorted(result['gates']),
                         ['admission', 'database_scan', 'latency', 'lock_wait', 'stall', 'usage'])
        self.assertEqual({(probe['target'], probe['channel'], probe['locked'])
                          for probe in result['gates']['stall']['probes']},
                         {(target, channel, what) for target in self.targets for channel in ('api', 'mcp')
                          for what in ('window', 'usage')})
        latency = result['gates']['latency']['groups']
        self.assertEqual(set(latency), {name for name, *_rest in load.groups()})
        self.assertEqual({(group['n'], group['answered']) for group in latency.values()}, {(2, 2)})
        # Both servers get half of every group and of each burst: 10 + 20 for the address, 10 + 20 for the key.
        self.assertEqual({key: number for key, number in sent.items() if key[0]},
                         {**{(name, target): 1 for name in latency for target in self.targets},
                          **{(name, target): 15 for name in ('address', 'key') for target in self.targets}})
        self.assertEqual({model: list(model.objects.values()) for model in ROWS}, before)

    def test_a_value_left_in_the_database_or_a_long_lock_wait_misses_its_gate(self):
        @contextmanager
        def waited():
            yield {'longest_ms': longest, 'samples': 1, 'failure': None}

        for longest, hits, failed in ((499.9, {}, []), (500.0, {}, ['gate lock_wait: FAILED']),
                                      (0.0, {'a_table': 1}, ['gate database_scan: FAILED'])):
            with self.subTest(longest=longest, hits=hits), patch.object(load, 'sampled_lock_waits', waited), \
                    patch.object(load, 'scan_database', return_value=hits):
                code, out, err = self.run_load()
                self.assertEqual(code, 1 if failed else 0, err)
                self.assertEqual([text for text in out.splitlines() if 'FAILED' in text], failed)
        self.assert_no_rows()

    def test_a_slow_group_or_one_answered_429_misses_the_latency_gate(self):
        real = load.Run.timed

        def limited(state, chosen):
            found = real(state, chosen)
            call, _status, ms = found[0]
            return [(call, 429, ms), *found[1:]]

        with patch.object(load.Run, 'timed', limited):
            code, out, err = self.run_load()
        self.assertEqual(code, 1, err)
        self.assertEqual([text for text in out.splitlines() if 'FAILED' in text], ['gate latency: FAILED'])

    def test_the_hashes_file_finds_each_token_in_a_log_and_a_link_without_a_row_is_not_trusted(self):
        tokens, secrets = [], []

        def kept(state):
            tokens.extend(state.tokens)
            secrets.extend(secret for _row, secret in state.keys.values())

        with patch.object(load.Run, 'check_links', kept):
            self.assertEqual(self.run_load()[0], 0)
        # The file the run wrote finds each of its tokens in a log, bare or inside a longer value.
        self.assertTrue(tokens)
        with open(self.path + '.hashes', encoding='ascii') as handle:
            hashes = set(handle.read().split())
        self.assertEqual(len(secrets), 2)
        self.assertEqual(hashes, {load.digest(value) for value in tokens + secrets})
        for text in (tokens[0], f'aa{tokens[-1]}bb'):
            self.assertEqual(scan([text], hashes)[0]['listed_hash'], [1])
        state = load.Run(self.targets, 1, 1, self.path)
        state.tokens = {'q' * 43}
        with self.assertRaises(load.SetupError):
            state.check_links()

    def test_a_missed_gate_exits_1_names_it_and_removes_the_rows(self):
        with patch.object(load, 'LATENCY_LIMIT_MS', 0):
            code, out, _err = self.run_load()
        self.assertEqual(code, 1)
        self.assertIn('gate latency: FAILED', out)
        with open(self.path, encoding='utf-8') as handle:
            self.assertFalse(json.load(handle)['passed'])
        self.assert_no_rows()

    @contextmanager
    def assert_untrusted(self, cause, targets=None):
        with open(self.path, 'w', encoding='utf-8') as handle:
            handle.write('{"passed": true}')  # an earlier run's
        yield
        code, _out, err = self.run_load(targets)
        self.assertEqual(code, 2, err)
        self.assertIn(cause, err)
        self.assertFalse(os.path.exists(self.path))
        self.assert_no_rows()

    def test_a_run_that_cannot_be_trusted_writes_no_result(self):
        with self.subTest('unreachable'), \
                self.assert_untrusted('did not answer', [self.targets[0], 'http://127.0.0.1:1']):
            pass
        with self.subTest('one target'), self.assert_untrusted('at least two', self.targets[:1]):
            pass
        with self.subTest('path'), \
                self.assert_untrusted('only a scheme', [self.targets[0], self.targets[0] + '/other']):
            pass
        with self.subTest('off'), override_settings(PUBLIC_API_ENABLED=False), \
                self.assert_untrusted('the public API is off'):
            pass
        real = load._request

        def other_release(target, method, path, headers, body=None):
            answer = real(target, method, path, headers, body)
            if path == '/health/release/' and target == self.targets[1]:
                answer.data = json.dumps({**json.loads(answer.data), 'release': 'another'}).encode()
            return answer

        with self.subTest('releases'), patch.object(load, '_request', other_release), \
                self.assert_untrusted('another release'):
            pass

        def unexpected(target, method, path, headers, body=None):
            answer = real(target, method, path, headers, body)
            if path == load.MCP_PATH:
                answer.status = 500
            return answer

        with self.subTest('status'), patch.object(load, '_request', unexpected), self.assert_untrusted('answered 500'):
            pass

        def wrong(target, method, path, headers, body=None):
            answer = real(target, method, path, headers, body)
            if path == load.CALCULATE_PATH:
                answer.data = answer.data.replace(b'"calculated"', b'"other"')
            return answer

        for written in (0, 2):  # the disk fills up at the first key, and at the first token
            values = []

            def full(state, value):
                values.append(value)
                if len(values) > written:
                    raise OSError

            with self.subTest('hashes file', written=written), patch.object(load.Run, 'remember', full), \
                    self.assert_untrusted('OSError'):
                pass

        with self.subTest('body'), patch.object(load, '_request', wrong), \
                self.assert_untrusted('did not answer what this release calculates'):
            pass

    def test_what_a_killed_run_left_is_removed_and_the_database_scan_finds_what_must_not_be_stored(self):
        key, secret = keys.issue(load.MARK, load.MARK, 5)
        RateWindow.objects.create(scope='public_api', subject=subject_hash(load.address(7)),
                                  window_start=timezone.now(), count=1)
        DailyCount.objects.create(day=timezone.now().date(), event='mcp_call', locale='en', country=load.COUNTRY,
                                  count=1)
        token = 'z' * 43
        PrefillToken.objects.create(token_hash=load.digest(token), family_and_basis={'name': load.SENTINEL},
                                    locale='en', created_at=timezone.now(),
                                    expires_at=timezone.now() + timedelta(days=1))
        self.assertEqual(load.scan_database({token}, {secret}, set()), {'public_api_prefilltoken': 1})
        with open(self.path + '.hashes', 'w', encoding='ascii') as handle:
            handle.write(load.digest(token) + '\n')
        load.remove_leftovers(self.path + '.hashes')
        self.assert_no_rows()


class GroupTests(SimpleTestCase):
    def test_every_family_channel_basis_and_live_preset(self):
        live = [item for item in load.registry.choices() if not item.fixture]
        largest = max(live, key=lambda item: len(json.dumps(item.preset, default=str)))
        found = {name: (channel, keyed, body, expected) for name, channel, keyed, body, expected in load.groups()}
        bases = ('compare', 'school', f'preset_{largest.id}')
        self.assertEqual(set(found), {
            f'{kind}/{family}/{basis}' for kind in ('keyless_api', 'keyed_api', 'keyless_mcp')
            for family in ('heirs50', 'later_deaths') for basis in bases}
            | {f'keyless_api/heirs50/preset_{item.id}' for item in live if item is not largest})
        for name, (channel, keyed, body, expected) in found.items():
            with self.subTest(name):
                self.assertEqual((channel, keyed), ('mcp' if 'mcp' in name else 'api', name.startswith('keyed')))
                deaths = body['family'].get('deaths', [])
                self.assertEqual(len(deaths), 2 if 'later_deaths' in name else 0)
                self.assertEqual(len(body['family']['heirs']) + sum(len(death['heirs']) for death in deaths), 50)
                self.assertNotEqual(expected['status'], 'refused')
                self.assertIn('case_link', expected)

    def test_a_part_waits_for_the_next_window_when_less_than_a_minute_is_left(self):
        for left, slept in ((61, []), (60, []), (59, [60]), (1, [2])):
            with self.subTest(left=left), patch.object(load.time, 'time', return_value=7200 - left), \
                    patch.object(load.time, 'sleep') as sleep:
                load._wait_for_window()
                self.assertEqual([call.args[0] for call in sleep.call_args_list], slept)

    def test_the_limits_are_the_ones_the_story_names(self):
        self.assertEqual((load.LATENCY_LIMIT_MS, load.STALL_LIMIT_MS, settings.PUBLIC_API_STORE_TIMEOUT_MS),
                         (1000, 1000, 500))
        self.assertTrue(load.stats([999.9] * 19 + [5000], budget=1000)['passed'])
        self.assertFalse(load.stats([10] * 18 + [1000, 1000], budget=1000)['passed'])


@skipUnless(connection.vendor == 'postgresql', 'the load run needs PostgreSQL')
class GateTests(TransactionTestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.state = load.Run(['http://a', 'http://b'], 1, 1, os.path.join(folder.name, 'hashes'))

    def test_each_wrong_total_misses_its_gate(self):
        state = self.state
        state.make_key('small', 5)
        row_, _secret = state.keys['small']
        client = state.new_address()
        window = RateWindow.objects.create(scope='public_api', subject=subject_hash(client),
                                           window_start=timezone.now(), count=3)
        event = DailyCount.objects.create(day=state.first_day, event='api_call', locale='en', country=load.COUNTRY,
                                          count=3)
        usage = UsageCounter.objects.create(api_key=row_, month=state.first_day.replace(day=1), count=3)
        state.windows[client], state.events['api_call'], state.billed[row_.pk] = 3, 3, 3
        burst = {'address': {'limit': 3, 'admitted': 3, 'over_limit': load.OVER_LIMIT}}

        def passed(shown=burst):
            return state.admission_gate(shown, Counter())['passed'], state.usage_gate()['passed']

        self.assertEqual(passed(), (True, True))
        for item, expected in ((window, (False, True)), (event, (False, True)), (usage, (True, False))):
            for count in (2, 4):
                with self.subTest(type(item).__name__, count=count):
                    type(item).objects.filter(pk=item.pk).update(count=count)
                    self.assertEqual(passed(), expected)
            type(item).objects.filter(pk=item.pk).update(count=3)
        for field, count in (('admitted', 4), ('over_limit', load.OVER_LIMIT - 1)):
            with self.subTest(field):
                self.assertEqual(passed({'address': {**burst['address'], field: count}}), (False, True))

    @override_settings(PUBLIC_API_FREE_PER_IP_PER_HOUR=10)
    def test_each_failed_stall_condition_misses_the_probe(self):
        state = self.state
        state.make_key('timed', 5)
        for name, during, after, held, expected in (
                ('all well', (503, 10), 200, True, True), ('slow', (503, 1000), 200, True, False),
                ('answered', (200, 10), 200, True, False), ('no recovery', (503, 10), 503, True, False),
                ('nothing locked', (503, 10), 200, False, False)):
            # Of each channel: the call that makes the row, then two of a locked and a released row.
            pair = [load.Answer(during[0], b'', during[1]), load.Answer(after, b'', 1)]
            answers = iter(([load.Answer(200, b'', 1)] + pair * 2) * 2)
            key = state.keys['timed'][0]
            UsageCounter.objects.all().delete()
            RateWindow.objects.all().delete()
            if held:
                UsageCounter.objects.create(api_key=key, month=state.first_day.replace(day=1), count=1)
                for number in range(20):
                    RateWindow.objects.create(scope='public_api', subject=subject_hash(load.address(number)),
                                              window_start=timezone.now(), count=1)
            with self.subTest(name), patch.object(state, 'targets', ['http://a']), \
                    patch.object(load, '_wait_for_window'), \
                    patch.object(state, 'send', side_effect=answers), \
                    patch.object(state, 'checked', side_effect=lambda call, answer: answer.status):
                self.assertEqual({probe['passed'] for probe in state.stall()}, {expected})

    def test_the_sampler_sees_a_wait_for_a_counter_row(self):
        window = RateWindow.objects.create(scope='public_api', subject='s', window_start=timezone.now(), count=1)
        rows = RateWindow.objects.filter(pk=window.pk)

        def wait():
            try:
                with transaction.atomic():
                    list(rows.select_for_update())
            finally:
                connection.close()

        with load.sampled_lock_waits() as waits:
            waiter = threading.Thread(target=wait)
            with locked(row(rows)):
                waiter.start()
                deadline = time.monotonic() + 10
                while waits['longest_ms'] < 200 and time.monotonic() < deadline:
                    time.sleep(0.01)
            waiter.join()
        self.assertGreaterEqual(waits['longest_ms'], 200)
        self.assertIsNone(waits['failure'])

    def test_the_database_scan_finds_each_forbidden_value_on_its_own(self):
        token, secret, client = 'z' * 43, 'mwr_' + 'y' * 43, load.address(5)
        row_ = PrefillToken.objects.create(token_hash=load.digest(token), family_and_basis={}, locale='en',
                                           created_at=timezone.now(), expires_at=timezone.now() + timedelta(days=1))
        for value, hits in ((load.digest(token), {}), ('198.18.0.6', {}), ('mwr_' + 'x' * 43, {}),
                            (load.SENTINEL, {'public_api_prefilltoken': 1}), (token, {'public_api_prefilltoken': 1}),
                            (secret, {'public_api_prefilltoken': 1}), (client, {'public_api_prefilltoken': 1})):
            with self.subTest(value):
                PrefillToken.objects.filter(pk=row_.pk).update(family_and_basis={'x': value})
                self.assertEqual(load.scan_database({token}, {secret}, {client}), hits)
