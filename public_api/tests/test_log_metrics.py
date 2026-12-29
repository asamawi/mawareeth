"""The counts read from the public endpoints' log lines, and the search of logs for what they must never hold."""
import hashlib
import io
import logging
from unittest.mock import patch

from django.conf import settings
from django.core.management import call_command
from django.test import SimpleTestCase

from public_api import log_metrics
from public_api.tests.base import PublicApiTestCase, body, heirs
from public_api.tests.test_admission import JAFARI
from public_api.tests.test_mcp import ABSENT, initialize, message, old, old_headers, send

TOKEN = 'T' * 43
KEY = 'mwr_' + 'k' * 43


def line(message, name='mawareeth.public_api', level=logging.INFO):
    """`message` as the console handler of settings.LOGGING writes it."""
    style = settings.LOGGING['formatters']['verbose']
    record = logging.LogRecord(name, level, __file__, 1, message, None, None)
    return logging.Formatter(style['format'], style=style['style']).format(record)


def request(endpoint, outcome, status, latency):
    return line(f'public_api endpoint={endpoint} outcome={outcome} status={status} latency_ms={latency}')


def mcp(tool, outcome, status, latency):
    return line(f'public_api mcp tool={tool} outcome={outcome} status={status} latency_ms={latency} heirs=None')


def seen(counts):
    return {name: number for name, number in counts.items() if number}


class CountTests(SimpleTestCase):
    def test_every_endpoint_and_outcome_class(self):
        lines = [request('calculate', 'calculated', 200, 100) + ' heirs=2', request('calculate', 'refused', 200, 101),
                 request('calculate', 'invalid_request', 400, 500), request('bases', 'listed', 200, 501),
                 request('relationships', 'rate_limited', 429, 1000), request('openapi', 'key_revoked', 401, 1001),
                 mcp('calculate_inheritance', 'unavailable', 503, 7), mcp('-', 'discovered', 200, 7),
                 mcp('list_bases', 'invalid_params', 200, 7)]
        requests, latency = log_metrics.count(text + '\n' for text in lines)
        self.assertEqual(seen(requests), {
            ('calculate', 'ok'): 1, ('calculate', 'refused'): 1, ('calculate', 'invalid'): 1, ('bases', 'ok'): 1,
            ('relationships', 'limited'): 1, ('openapi', 'revoked'): 1, ('mcp', 'unavailable'): 1, ('mcp', 'ok'): 1,
            ('mcp', 'invalid'): 1})
        self.assertEqual(seen(latency), {
            ('calculate', 'le_100'): 1, ('calculate', 'le_250'): 1, ('calculate', 'le_500'): 1,
            ('bases', 'le_1000'): 1, ('relationships', 'le_1000'): 1, ('openapi', 'gt_1000'): 1, ('mcp', 'le_100'): 3})

    def test_text_that_only_looks_like_a_line_is_not_counted(self):
        real = request('calculate', 'calculated', 200, 5)
        forged = [f'172.18.0.1 - - "GET /?q={real} HTTP/1.1" 404 9', real + ' trailing', 'x' + real,
                  line('public_api outcome=calculated status=200 latency_ms=5'),
                  line('public_api endpoint=admin outcome=calculated status=200 latency_ms=5'),
                  line('public_api endpoint=calculate outcome=calculated status=200 latency_ms=5', 'django.server'),
                  line('public_api failure type=ValueError frames=a:1')]
        self.assertEqual([seen(found) for found in log_metrics.count(forged)], [{}, {}])

    def test_every_series_is_present_with_zero_and_holds_only_fixed_names(self):
        rendered = log_metrics.render([])
        series = [text for text in rendered.splitlines() if not text.startswith('#')]
        self.assertEqual(len(series), 5 * 6 + 5 * 5)
        self.assertTrue(all(text.endswith(' 0') for text in series))
        # The same text as `api_metrics_output` of deploy/tests/test_monitor.sh, which monitor.sh accepts.
        expected = []
        for name, help_text, label, values in (
                ('requests', 'Public API and MCP requests in the last 15 minutes.', 'outcome',
                 'ok refused invalid limited revoked unavailable'),
                ('latency', 'Public API and MCP requests in the last 15 minutes by latency bucket.', 'bucket',
                 'le_100 le_250 le_500 le_1000 gt_1000')):
            metric = f'mawareeth_public_api_{name}_last_15m'
            expected += [f'# HELP {metric} {help_text}', f'# TYPE {metric} gauge']
            expected += [f'{metric}{{endpoint="{endpoint}",{label}="{value}"}} 0'
                         for endpoint in 'calculate relationships bases openapi mcp'.split() for value in values.split()]
        self.assertEqual(rendered.splitlines(), expected)

    def test_the_command_reads_stdin_of_any_bytes(self):
        raw = b'\xff\xfe noise\n' + request('bases', 'listed', 200, 5).encode() + b'\r\n'
        out = io.StringIO()
        with patch('sys.stdin', io.TextIOWrapper(io.BytesIO(raw))):
            call_command('public_api_metrics', stdout=out)
        self.assertIn('mawareeth_public_api_requests_last_15m{endpoint="bases",outcome="ok"} 1\n', out.getvalue())


class EndpointTests(PublicApiTestCase):
    def test_the_line_each_endpoint_writes_is_counted_under_its_name(self):
        for endpoint, request_, outcome in (
                ('calculate', lambda: self.post(body(heirs('son'))), 'ok'),
                ('calculate', lambda: self.post('{'), 'invalid'),
                ('relationships', lambda: self.client.get('/api/public/v1/relationships/', secure=True), 'ok'),
                ('bases', lambda: self.client.get('/api/public/v1/bases/', secure=True), 'ok'),
                ('openapi', lambda: self.client.get('/api/public/v1/openapi.json', secure=True), 'ok'),
                ('mcp', lambda: send(self.client, message()), 'ok'),
                ('mcp', lambda: send(self.client, message('server/discover')), 'ok'),
                ('mcp', lambda: send(self.client, message('tools/list')), 'ok'),
                ('mcp', lambda: send(self.client, message(name='list_bases', arguments={})), 'ok'),
                ('mcp', lambda: send(self.client, message('notifications/progress', request_id=ABSENT)), 'ok'),
                ('mcp', lambda: send(self.client, message(arguments=body(heirs('son'), basis=JAFARI))), 'refused'),
                ('mcp', lambda: send(self.client, message(arguments=body(heirs('uncle')))), 'invalid'),
                ('mcp', lambda: send(self.client, message('initialize')), 'invalid'),
                ('mcp', lambda: send(self.client, initialize(), old_headers(None)), 'ok'),
                ('mcp', lambda: send(self.client, old('ping'), old_headers()), 'ok'),
                ('mcp', lambda: send(self.client, old('tools/list'), old_headers()), 'ok'),
                ('mcp', lambda: send(self.client, old(), old_headers()), 'ok'),
                ('mcp', lambda: send(self.client, old('prompts/list'), old_headers()), 'invalid'),
                ('mcp', lambda: send(self.client, initialize(5), old_headers(None)), 'invalid')):
            with self.subTest(endpoint, outcome=outcome):
                with self.assertLogs('mawareeth.public_api', 'INFO') as logs:
                    request_()
                requests, latency = log_metrics.count(line(record.getMessage()) for record in logs.records)
                self.assertEqual(seen(requests), {(endpoint, outcome): 1})
                self.assertEqual([name for name, _bucket in seen(latency)], [endpoint])


class ScanLogsTests(SimpleTestCase):
    def scan(self, lines, hashes=None):
        path = 'listed.hashes'
        listed = hashlib.sha256(TOKEN.encode()).hexdigest() + '\n' if hashes is None else hashes
        out, err = io.StringIO(), io.StringIO()
        stdin = io.TextIOWrapper(io.BytesIO('\n'.join(lines).encode()))
        opened = io.open

        def fake(name, *args, **kwargs):
            return io.StringIO(listed) if name == path else opened(name, *args, **kwargs)

        code = 0
        with patch('sys.stdin', stdin), patch('builtins.open', fake):
            try:
                call_command('public_api_scan_logs', hashes=path, stdout=out, stderr=err)
            except SystemExit as error:
                code = error.code
        return code, out.getvalue(), err.getvalue()

    def test_clean_logs_pass_and_every_kind_of_hit_is_counted_without_its_text(self):
        clean = request('bases', 'listed', 200, 5)
        code, out, _err = self.scan([clean])
        self.assertEqual(code, 0)
        self.assertEqual(out.split(), ['log_scan', 'sentinel=0', 'log_scan', 'key=0', 'log_scan', 'prefill_url=0',
                                       'log_scan', 'listed_hash=0'])
        code, out, err = self.scan([clean, 'name zzloadsentinel 3', f'Bearer {KEY}', f'GET /en/open/#{TOKEN}'])
        self.assertEqual(code, 1)
        for expected in ('sentinel=1 lines=2', 'key=1 lines=3', 'prefill_url=1 lines=4', 'listed_hash=1 lines=4'):
            self.assertIn(expected, out)
        for secret in (TOKEN, KEY, 'zzloadsentinel'):
            self.assertNotIn(secret, out + err)

    def test_logs_without_a_public_line_prove_nothing(self):
        code, _out, err = self.scan(['an unrelated line'])
        self.assertEqual(code, 2)
        self.assertIn('no public API line', err)

    def test_missing_hashes_cannot_be_trusted(self):
        with self.assertRaises(SystemExit) as error:
            call_command('public_api_scan_logs', hashes='no-such-file', stderr=io.StringIO())
        self.assertEqual(error.exception.code, 2)
        for hashes in ('', 'not a hash\n', 'a' * 64 + '\nshort\n'):
            with self.subTest(hashes):
                code, _out, err = self.scan([request('bases', 'listed', 200, 5)], hashes)
                self.assertEqual((code, err.strip()), (2, 'the hashes file cannot be read'))
