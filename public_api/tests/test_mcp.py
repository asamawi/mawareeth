"""The MCP endpoint: the envelope, the three tools, and admission against the real counter and event tables."""
import base64
import json
import threading
from collections import Counter
from unittest import skipUnless
from unittest.mock import patch

from django.db import DatabaseError, connection
from django.test import override_settings
from django.test.utils import CaptureQueriesContext
from jsonschema import Draft202012Validator

from calc.adapters import family_from_session
from metrics import admission as counter
from metrics.models import DailyCount
from presets import registry
from public_api import lists, mcp, views
from public_api.models import PrefillToken
from public_api.tests.base import COMPARE, HANBALI, URL, PublicApiTestCase, body, heirs
from public_api.tests.test_admission import DOCUMENT_URL, IP, JAFARI, AdmissionTestCase
from public_api.tests.test_parity import answered, descendants_case, public_request

MCP_URL = '/api/public/v1/mcp/'
VERSION = '2026-07-28'
OLDER = ['2025-11-25', '2025-06-18', '2025-03-26']
META = {'io.modelcontextprotocol/protocolVersion': VERSION, 'io.modelcontextprotocol/clientCapabilities': {}}
TOOLS = ['list_relationships', 'list_bases', 'calculate_inheritance']
ABSENT = object()


def message(method='tools/call', name='calculate_inheritance', arguments=None, request_id=1, meta=None, **params):
    params = {'_meta': META if meta is None else meta, **params}
    if method == 'tools/call':
        params = {'name': name, 'arguments': body(heirs('son')) if arguments is None else arguments, **params}
    found = {'jsonrpc': '2.0', 'method': method, 'params': params}
    if request_id is not ABSENT:
        found['id'] = request_id
    return found


def headers_for(data):
    """The headers a client sends with a message, or with a batch's first."""
    first = data[0] if isinstance(data, list) and data else data
    if not isinstance(first, dict):
        first = {}
    params = first.get('params')
    found = {'MCP-Protocol-Version': VERSION, 'Mcp-Method': str(first.get('method'))}
    if isinstance(params, dict) and isinstance(params.get('name'), str):
        found['Mcp-Name'] = params['name']
    return found


def send(client, data, headers=None, **extra):
    raw = data if isinstance(data, (str, bytes)) else json.dumps(data)
    found = headers_for(None if isinstance(data, (str, bytes)) else data)
    found.update(headers or {})
    return client.post(MCP_URL, raw, content_type='application/json', secure=True,
                       headers={key: value for key, value in found.items() if value is not None},
                       HTTP_ACCEPT='application/json, text/event-stream', **extra)


def old(method='tools/call', name='calculate_inheritance', arguments=None, request_id=1, **params):
    """A message of an older revision: no `io.modelcontextprotocol/` key in `_meta`."""
    found = message(method, name, arguments, request_id, **params)
    del found['params']['_meta']
    return found


def initialize(version=OLDER[0], request_id=1):
    return old('initialize', request_id=request_id, protocolVersion=version, capabilities={},
               clientInfo={'name': 'client', 'version': '1'})


def old_headers(version=OLDER[0]):
    """What an older client sends: the version it was given, if any, and neither method nor name."""
    return {'MCP-Protocol-Version': version, 'Mcp-Method': None, 'Mcp-Name': None}


class MCPTestCase(PublicApiTestCase):
    def send(self, data, headers=None, **extra):
        return send(self.client, data, headers, **extra)

    def result(self, data, **kwargs):
        response = self.send(data, **kwargs)
        self.assertEqual(response.status_code, 200, response.content)
        result = response.json()['result']
        self.assertEqual((result['resultType'], result['_meta']['io.modelcontextprotocol/serverInfo']['name']),
                         ('complete', 'mawareeth'))
        return result

    def tool(self, name='calculate_inheritance', arguments=None):
        result = self.result(message(name=name, arguments=arguments))
        self.assertEqual([block['type'] for block in result['content']], ['text'])
        self.assertEqual(json.loads(result['content'][0]['text']), result['structuredContent'])
        return result

    def rejected(self, data, status, code, headers=None, request_id=ABSENT, **extra):
        with patch('public_api.mcp._call') as call:
            response = self.send(data, headers, **extra)
        call.assert_not_called()
        shown = response.json()
        self.assertEqual((response.status_code, shown['jsonrpc'], shown['error']['code']), (status, '2.0', code),
                         response.content)
        if request_id is not ABSENT:
            self.assertEqual(shown.get('id'), request_id)
        self.assertNotIn('result', shown)
        return shown


class DiscoveryTests(MCPTestCase):
    def test_discover(self):
        result = self.result(message('server/discover'))
        self.assertEqual(result['supportedVersions'], [VERSION])
        self.assertEqual(result['capabilities'], {'tools': {}})
        self.assertEqual((result['cacheScope'], result['ttlMs'] > 0), ('public', True))
        for words in ('list_relationships', 'ask the user', 'never guess', 'disclaimer', 'do not round',
                      'rulings', 'Case link', '"questions"', 'family.answers'):
            self.assertIn(words, result['instructions'])

    def test_the_tools_in_order_with_their_schemas_and_hints(self):
        result = self.result(message('tools/list'))
        self.assertEqual((result['cacheScope'], result['ttlMs'] > 0), ('public', True))
        tools = {tool['name']: tool for tool in result['tools']}
        self.assertEqual(list(tools), TOOLS)
        for name, tool in tools.items():
            with self.subTest(tool=name):
                Draft202012Validator.check_schema(tool['inputSchema'])
                self.assertEqual(tool['inputSchema']['type'], 'object')
                self.assertNotIn('#/components/', json.dumps(tool))
                self.assertNotIn('outputSchema', tool)
        for name in TOOLS[:2]:
            self.assertEqual(tools[name]['annotations'], {'readOnlyHint': True, 'openWorldHint': False})
        self.assertEqual(tools['calculate_inheritance']['annotations'],
                         {'destructiveHint': False, 'openWorldHint': False})
        for words in ('list_relationships', 'ask the user', 'never guess', 'disclaimer', 'round', 'rulings',
                      'Case link', '"questions"', 'family.answers'):
            self.assertIn(words, tools['calculate_inheritance']['description'])

    def test_the_schema_accepts_an_ambiguous_word_and_refuses_an_unknown_key(self):
        tools = {tool['name']: tool['inputSchema'] for tool in self.result(message('tools/list'))['tools']}
        calculation = Draft202012Validator(tools['calculate_inheritance'])
        self.assertTrue(calculation.is_valid(body(heirs('uncle'))))
        self.assertTrue(calculation.is_valid(body(heirs('wife', 'son'), basis=COMPARE, amount='10', currency='SAR')))
        self.assertFalse(calculation.is_valid({**body(heirs('son')), 'extra': 1}))
        self.assertTrue(Draft202012Validator(tools['list_bases']).is_valid({'locale': 'all'}))
        self.assertFalse(Draft202012Validator(tools['list_bases']).is_valid({'lang': 'en'}))


    def test_the_schema_accepts_every_part_of_a_family(self):
        tools = {tool['name']: tool['inputSchema'] for tool in self.result(message('tools/list'))['tools']}
        schema = Draft202012Validator(tools['calculate_inheritance'])
        item = next(item for item in registry.choices() if item.id == 'eg')
        pin = {'preset_id': item.id, 'preset_version': item.version}
        country = public_request({**answered(descendants_case(), item.rule_set, gift='100', bequest='1'),
                                  'country': pin}, {'kind': 'country', **pin})
        self.assertLessEqual({'answers', 'died_before', 'links', 'gifts', 'bequests'}, set(country['family']))
        later = body([{'id': 'w', 'relationship': 'wife'}, {'id': 's1', 'relationship': 'son'},
                      {'id': 's2', 'relationship': 'son'}], amount='900',
                     deaths=[{'person': 's1', 'heirs': [{'id': 'w', 'relationship': 'mother'},
                                                        {'id': 's2', 'relationship': 'brother'}]}])
        for data in (country, later, {**body(heirs('son')), 'include_case_link': False}):
            with self.subTest(data=data):
                self.assertEqual([error.message[:300] for error in schema.iter_errors(data)], [])
                self.assertNotIn('isError', self.tool(arguments=data))


class ToolTests(MCPTestCase):
    def api(self, data):
        return self.client.post(URL, json.dumps(data), content_type='application/json', secure=True).json()

    def test_a_calculation_is_the_api_body(self):
        for data in (body(heirs('wife', 'son', 'daughter'), amount='2400', currency='SAR', locale='fr'),
                     body(heirs('son', 'daughter'), basis=COMPARE),
                     body([{'relationship': 'son', 'name': 'Zebedee'}], basis={'kind': 'country', 'preset_id': 'eg'}),
                     body(heirs('son'), basis=JAFARI)):
            with self.subTest(data=data):
                result = self.tool(arguments=data)
                self.assertNotIn('isError', result)
                self.assertEqual(result['structuredContent'], self.api(data))

    def test_fractions_disclaimer_and_link(self):
        with patch('public_api.prefill.link', return_value={'url': 'https://x/#t', 'expires_at': 'then'}) as link:
            shown = self.tool(arguments=body(heirs('wife', 'son')))['structuredContent']
        link.assert_called_once()
        self.assertEqual(link.call_args.args[2], 'https://testserver/en/open/')
        share = shown['heirs'][0]['share']
        self.assertEqual(share['fraction'], {'numerator': 1, 'denominator': 8})
        self.assertIn('/', share['text'])
        self.assertTrue(shown['disclaimer'])
        self.assertEqual(shown['case_link'], {'url': 'https://x/#t', 'expires_at': 'then'})

    def test_a_refusal_is_a_result_without_shares(self):
        shown = self.tool(arguments=body(heirs('son'), basis=JAFARI))['structuredContent']
        self.assertEqual(shown['status'], 'refused')
        self.assertTrue(shown['reason'])
        self.assertNotIn('heirs', shown)

    def test_the_lists_are_the_api_bodies(self):
        for name, path in (('list_relationships', 'relationships/'), ('list_bases', 'bases/')):
            for arguments in ({}, {'locale': 'ar'}, {'locale': 'all'}):
                with self.subTest(name=name, arguments=arguments):
                    expected = self.client.get(f'/api/public/v1/{path}', arguments, secure=True).json()
                    self.assertEqual(self.tool(name, arguments)['structuredContent'], expected)

    def test_arguments_may_be_left_out(self):
        data = message(name='list_bases')
        del data['params']['arguments']
        self.assertEqual(self.result(data)['structuredContent'], lists.bases())

    def test_input_errors_are_tool_errors_and_use_no_unit(self):
        cases = [
            ('calculate_inheritance', body(heirs('uncle')), 'ambiguous_relationship'),
            ('calculate_inheritance', {**body(heirs('son')), 'extra': 1}, 'unknown_key'),
            ('calculate_inheritance', body(heirs('son'), locale='de'), 'unsupported_locale'),
            ('calculate_inheritance', body(heirs('son'), amount='1.001', currency='SAR'), 'invalid_amount'),
            ('calculate_inheritance', {}, 'invalid_request'),
            ('list_bases', {'locale': 'de'}, 'unsupported_locale'),
            ('list_bases', {'locale': ['en']}, 'unsupported_locale'),
            ('list_relationships', {'lang\ud800': 'en'}, 'unknown_key'),
        ]
        with patch('public_api.admission.admit') as admit:
            for name, arguments, error in cases:
                with self.subTest(name=name, error=error):
                    result = self.tool(name, arguments)
                    self.assertIs(result['isError'], True)
                    self.assertEqual(result['structuredContent']['error'], error)
                    self.assertTrue(result['structuredContent']['detail'])
        admit.assert_not_called()

    def test_an_ambiguous_relative_lists_the_candidates(self):
        shown = self.tool(arguments=body(heirs('uncle')))['structuredContent']
        self.assertIn('full_paternal_uncle', shown['candidates'])
        self.assertIn('maternal_uncle', shown['candidates'])

    def test_an_unexpected_failure_is_a_503_logged_by_type_only(self):
        with patch('public_api.mcp.calculate', side_effect=RuntimeError('Hiddenmessage')), \
                self.assertLogs('mawareeth.public_api', 'INFO') as logs:
            response = self.send(message())
        shown = response.json()
        self.assertEqual((response.status_code, shown['id'], shown['error']['code']), (503, 1, -32603))
        self.assertEqual(shown['error']['data'], {'error': 'unavailable', 'detail': 'try again later'})
        self.assertIn('type=RuntimeError', logs.output[0])
        self.assertNotIn('Hiddenmessage', '\n'.join(logs.output) + response.content.decode())

    def test_a_failure_outside_a_tool_is_a_503_with_the_id(self):
        with patch('public_api.mcp._tools', side_effect=OSError), self.assertLogs('mawareeth.public_api', 'ERROR'):
            response = self.send(message('tools/list', request_id='t'))
        shown = response.json()
        self.assertEqual((response.status_code, shown['id'], shown['error']['code']), (503, 't', -32603))

    def test_a_failure_before_any_request_is_a_503_logged_by_type_only(self):
        with patch('public_api.mcp._envelope', side_effect=RuntimeError('Hiddenmessage')), \
                self.assertLogs('mawareeth.public_api', 'INFO') as logs:
            shown = self.rejected(message(), 503, -32603)
        self.assertNotIn('id', shown)
        self.assertEqual(shown['error']['data'], {'error': 'unavailable', 'detail': 'try again later'})
        self.assertIn('outcome=unavailable status=503', logs.output[-1])
        self.assertNotIn('Hiddenmessage', '\n'.join(logs.output) + json.dumps(shown))

    def test_a_one_message_array_is_answered_with_an_array(self):
        shown = self.send([message(request_id=7)]).json()
        self.assertEqual([item['id'] for item in shown], [7])


class EnvelopeTests(MCPTestCase):
    def test_a_bad_origin_is_refused_before_the_body_is_read(self):
        with patch('public_api.views._read') as read:
            for origin in ('https://evil.example', 'null', 'http://testserver', 'https://claude.ai.evil.example', ''):
                with self.subTest(origin=origin):
                    shown = self.rejected(message(), 403, -32600, {'Origin': origin})
                    self.assertNotIn('id', shown)
        read.assert_not_called()

    def test_allowed_origins(self):
        for origin in (None, 'https://testserver', 'https://claude.ai', 'https://claude.com', 'https://chatgpt.com'):
            with self.subTest(origin=origin):
                self.result(message('server/discover'), headers={'Origin': origin})

    def test_a_header_that_is_missing_or_differs_from_the_body(self):
        for name, value in (('MCP-Protocol-Version', None), ('MCP-Protocol-Version', '2025-11-25'),
                            ('Mcp-Method', None), ('Mcp-Method', 'tools/list'), ('Mcp-Name', None),
                            ('Mcp-Name', 'list_bases'), ('Mcp-Name', '=?base64?***?=')):
            with self.subTest(header=name, value=value):
                shown = self.rejected(message(), 400, -32020, {name: value}, request_id=1)
                self.assertIn(VERSION, shown['error']['message'])
                self.assertIn(name, shown['error']['message'])

    def test_the_name_header_may_be_base64(self):
        encoded = base64.b64encode(b'calculate_inheritance').decode()
        self.result(message(), headers={'Mcp-Name': f'=?base64?{encoded}?='})

    def test_another_version(self):
        meta = {**META, 'io.modelcontextprotocol/protocolVersion': '2025-11-25'}
        shown = self.rejected(message(meta=meta), 400, -32022, {'MCP-Protocol-Version': '2025-11-25'}, request_id=1)
        self.assertEqual(shown['error']['data'], {'supported': [VERSION, *OLDER], 'requested': '2025-11-25'})

    def test_meta_without_the_version_or_the_capabilities(self):
        for meta in ({}, {'io.modelcontextprotocol/protocolVersion': VERSION},
                     {'io.modelcontextprotocol/clientCapabilities': {}},
                     {**META, 'io.modelcontextprotocol/clientCapabilities': None}, []):
            with self.subTest(meta=meta):
                self.rejected(message(meta=meta), 400, -32602, request_id=1)

    def test_unknown_method_unknown_tool_and_arguments_that_are_no_object(self):
        for method in ('initialize', 'ping', 'prompts/list', 'resources/list', 'subscriptions/listen',
                       'notifications/cancelled'):
            with self.subTest(method=method):
                self.rejected(message(method), 404, -32601, request_id=1)
        self.rejected(message(name='secret_tool'), 400, -32602, request_id=1)
        self.rejected(message(name=7), 400, -32602, {'Mcp-Name': 'x'}, request_id=1)
        for arguments in ([], 'text', 3, False):
            with self.subTest(arguments=arguments):
                self.rejected(message(arguments=arguments), 400, -32602, request_id=1)
        data = message()
        data['params']['arguments'] = None
        self.rejected(data, 400, -32602, request_id=1)

    def test_protocol_messages_are_labelled_english(self):
        for data in (message('server/discover'), message('ping')):
            with self.subTest(method=data['method']):
                self.assertEqual(self.send(data, HTTP_ACCEPT_LANGUAGE='ar')['Content-Language'], 'en')

    def test_what_is_not_a_request(self):
        for request_id in (None, True, 1.5, 1.0, {}, [], 'a\ud800'):
            with self.subTest(id=request_id):
                shown = self.rejected(message(request_id=request_id), 400, -32600)
                self.assertNotIn('id', shown)
        for data in ({'jsonrpc': '2.0', 'id': 1, 'result': {}}, {'jsonrpc': '2.0', 'id': 1, 'error': {}},
                     message(request_id=ABSENT), {**message(), 'jsonrpc': '1.0'}, {**message(), 'method': 5},
                     [], [1], 'null', '"text"', [message(), message()],
                     [message(), message(request_id=ABSENT)], [[message()]]):
            with self.subTest(data=data):
                self.rejected(data, 400, -32600)

    def test_a_malformed_or_repeating_body_and_a_large_one(self):
        for raw in ('{', '{"a": NaN}', '{"jsonrpc": "2.0", "jsonrpc": "2.0"}', b'\xff', '[' * 60000):
            with self.subTest(raw=raw[:40]):
                self.assertNotIn('id', self.rejected(raw, 400, -32700))
        self.rejected(' ' * (views.MAX_BODY_BYTES + 1), 413, -32600)

    def test_notifications_are_accepted_and_nothing_is_done(self):
        note = {'jsonrpc': '2.0', 'method': 'notifications/cancelled', 'params': {'requestId': 1}}
        with patch('public_api.mcp._answer') as answer:
            for data in (note, [note, note]):
                response = self.send(data, {'MCP-Protocol-Version': None, 'Mcp-Method': None})
                self.assertEqual((response.status_code, response.content), (202, b''))
        answer.assert_not_called()

    def test_get_and_delete(self):
        for method in (self.client.get, self.client.delete, self.client.put, self.client.options):
            response = method(MCP_URL, secure=True, HTTP_ACCEPT='text/event-stream')
            self.assertEqual((response.status_code, response['Allow']), (405, 'POST'), response.content)

    def test_session_headers_are_ignored_and_none_is_given(self):
        response = self.send(message('server/discover'), {'Mcp-Session-Id': 'abc', 'Last-Event-ID': '5'})
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('Mcp-Session-Id', response.headers)
        self.assertEqual(response['Content-Type'], 'application/json')

    def test_a_batch_over_five(self):
        with patch('public_api.admission.admit') as admit:
            self.rejected([message(request_id=i) for i in range(6)], 400, -32600)
        admit.assert_not_called()

    def test_one_bad_message_rejects_the_batch(self):
        for bad, status, code in ((message(request_id=2, name='list_bases'), 400, -32020),
                                  (message('tools/list', request_id=2), 400, -32020),
                                  (message(request_id=2, arguments=5), 400, -32602)):
            with self.subTest(bad=bad):
                with patch('public_api.admission.admit') as admit:
                    self.rejected([message(request_id=1), bad], status, code, request_id=2)
                admit.assert_not_called()


class OlderClientTests(MCPTestCase):
    def old(self, data, version=OLDER[0], **kwargs):
        return self.send(data, old_headers(version), **kwargs)

    def answer(self, data, version=OLDER[0]):
        response = self.old(data, version)
        self.assertEqual(response.status_code, 200, response.content)
        shown = response.json()
        self.assertEqual(set(shown), {'jsonrpc', 'id', 'result'}, response.content)
        self.assertEqual((shown['jsonrpc'], type(shown['id']), shown['id']), ('2.0', type(data['id']), data['id']))
        return shown['result']

    def test_initialize_answers_a_served_revision(self):
        for requested in OLDER:
            for header in (None, requested, VERSION, 'unknown'):
                with self.subTest(requested=requested, header=header):
                    result = self.answer(initialize(requested), header)
                    self.assertEqual(result, {'protocolVersion': requested, 'capabilities': {'tools': {}},
                                              'serverInfo': mcp.SERVER_INFO, 'instructions': mcp.INSTRUCTIONS})

    def test_initialize_with_another_revision_offers_the_latest_older_one(self):
        for requested in ('2024-11-05', VERSION, 'text', ''):
            with self.subTest(requested=requested):
                self.assertEqual(self.answer(initialize(requested), None)['protocolVersion'], '2025-11-25')

    def test_initialize_without_a_version_string(self):
        for params in (None, [], 'text', {}, {'protocolVersion': 1}, {'protocolVersion': None}):
            with self.subTest(params=params):
                data = {'jsonrpc': '2.0', 'id': 0, 'method': 'initialize', 'params': params}
                self.rejected(data, 200, -32602, old_headers(None), request_id=0)
        self.rejected({'jsonrpc': '2.0', 'id': 0, 'method': 'initialize'}, 200, -32602, old_headers(None))

    def test_initialize_cannot_be_part_of_a_batch(self):
        for batch in ([initialize()], [old('tools/list', request_id=2), initialize()]):
            with self.subTest(batch=batch), patch('public_api.mcp._answer') as answer:
                self.rejected(batch, 400, -32600, old_headers(None))
                answer.assert_not_called()

    def test_initialize_with_the_meta_of_2026_07_28_is_an_unknown_method(self):
        self.rejected(message('initialize', protocolVersion=OLDER[0]), 404, -32601, request_id=1)

    def test_notifications(self):
        note = {'jsonrpc': '2.0', 'method': 'notifications/initialized'}
        for version in (None, *OLDER, VERSION):
            with self.subTest(version=version):
                response = self.old(note, version)
                self.assertEqual((response.status_code, response.content), (202, b''))
        for data in (note, [note], [note, old('tools/list')]):
            with self.subTest(data=data), patch('public_api.mcp._answer') as answer:
                shown = self.rejected(data, 400, -32602, old_headers('2024-11-05'))
                self.assertNotIn('id', shown)
                answer.assert_not_called()

    def test_ping_and_the_tool_list(self):
        tools = self.result(message('tools/list'))['tools']
        for version in (None, *OLDER):
            with self.subTest(version=version):
                self.assertEqual(self.answer(old('ping'), version), {})
                self.assertEqual(self.answer({'jsonrpc': '2.0', 'id': 1, 'method': 'ping'}, version), {})
                self.assertEqual(self.answer(old('tools/list'), version), {'tools': tools})
                bare = {'jsonrpc': '2.0', 'id': 1, 'method': 'tools/list'}
                self.assertEqual(self.answer(bare, version), {'tools': tools})
        for request_id in (0, 'a'):
            self.assertEqual(self.answer(old('ping', request_id=request_id)), {})

    def test_one_meta_key_alone_is_2026_07_28_whatever_the_header(self):
        with patch('public_api.admission.admit') as admit:
            for key, value in META.items():
                for version in (None, OLDER[0]):
                    with self.subTest(key=key, version=version):
                        self.rejected(message(meta={key: value}), 400, -32602, old_headers(version), request_id=1)
        admit.assert_not_called()

    def test_other_meta_and_stray_headers_change_nothing(self):
        data = old('tools/list')
        data['params']['_meta'] = {'progressToken': 1}
        response = self.send(data, {'MCP-Protocol-Version': OLDER[0], 'Mcp-Method': 'ping', 'Mcp-Session-Id': 'abc'})
        self.assertEqual(response.status_code, 200, response.content)
        self.assertIn('tools', response.json()['result'])
        self.assertNotIn('Mcp-Session-Id', response.headers)
        self.assertFalse(response.cookies)

    def test_a_tool_answers_as_for_2026_07_28(self):
        for name, arguments in (
                ('calculate_inheritance', {**body(heirs('wife', 'son')), 'include_case_link': False}),
                ('calculate_inheritance', {**body(heirs('son'), basis=JAFARI), 'include_case_link': False}),
                ('calculate_inheritance', body(heirs('uncle'))), ('list_relationships', {'locale': 'ar'}),
                ('list_bases', {})):
            modern = self.result(message(name=name, arguments=arguments))
            del modern['resultType'], modern['_meta']
            for version in (None, *OLDER):
                with self.subTest(name=name, arguments=arguments, version=version):
                    self.assertEqual(self.answer(old(name=name, arguments=arguments), version), modern)

    def test_unknown_method_unknown_tool_and_arguments_that_are_no_object(self):
        cases = [(old(method), -32601, 404) for method in
                 ('server/discover', 'prompts/list', 'resources/list', 'logging/setLevel', 'notifications/cancelled')]
        cases += [(old(name='secret_tool'), -32602, 400), (old(name=7), -32602, 400)]
        cases += [(old(arguments=arguments), -32602, 400) for arguments in ([], 'text', 3, False)]
        cases += [({'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call', 'params': ['list_bases']}, -32602, 400),
                  ({'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call'}, -32602, 400)]
        with patch('public_api.admission.admit') as admit:
            for data, code, in_a_batch in cases:
                for version in (None, OLDER[1]):
                    with self.subTest(data=data, version=version):
                        self.rejected(data, 200, code, old_headers(version), request_id=1)
                        self.rejected([data], in_a_batch, code, old_headers(version), request_id=1)
                        first = old(name='list_bases', arguments={}, request_id=2)
                        self.rejected([first, data], in_a_batch, code, old_headers(version), request_id=1)
        admit.assert_not_called()

    def test_another_version_header_without_meta(self):
        for version in ('2024-11-05', '2026-01-01', 'text', ''):
            for data in (old(), old('tools/list'), old('ping')):
                with self.subTest(version=version, method=data['method']), \
                        self.assertLogs('mawareeth.public_api', 'INFO') as logs:
                    shown = self.rejected(data, 400, -32602, old_headers(version), request_id=1)
                    self.assertEqual(shown['error']['data'], {'supported': OLDER, 'requested': version})
                    self.assertIn('outcome=unsupported_version status=400', logs.output[-1])

    def test_the_header_of_2026_07_28_without_meta(self):
        for data in (old(), old('ping'), old('tools/list')):
            with self.subTest(method=data['method']):
                shown = self.rejected(data, 400, -32602, request_id=1)
                self.assertIn('_meta', shown['error']['message'])
                self.assertNotIn('data', shown['error'])

    def test_a_bad_origin(self):
        for data in (initialize(), old()):
            self.rejected(data, 403, -32600, {**old_headers(), 'Origin': 'https://evil.example'})


@override_settings(PUBLIC_API_FREE_PER_IP_PER_HOUR=60)
class MCPAdmissionTests(AdmissionTestCase):
    def send(self, data, client=None, headers=None):
        return send(client or self.client, data, headers, HTTP_X_FORWARDED_FOR=IP)

    def counted(self, event='mcp_call'):
        found = Counter()
        for row in DailyCount.objects.filter(event=event):
            found[row.locale] += row.count
        return dict(found)

    def test_each_valid_call_is_one_unit_and_an_mcp_call(self):
        for times, (build, headers) in enumerate(((message, None), (old, old_headers())), start=1):
            with self.subTest(build=build.__name__):
                calls = [build(arguments=body(heirs('son'), locale='fr')), build(arguments=body(heirs('son'), JAFARI)),
                         build(name='list_relationships', arguments={}),
                         build(name='list_bases', arguments={'locale': 'all'})]
                self.assertEqual([self.send(data, headers=headers).status_code for data in calls], [200] * 4)
                self.assertEqual(self.window(), [('public_api', 4 * times)])
                self.assertEqual((self.counted(), self.counted('api_call')),
                                 ({'en': 2 * times, 'fr': times, 'unknown': times}, {}))

    def test_protocol_notifications_and_invalid_calls_are_free(self):
        for data in (message('server/discover'), message('tools/list'),
                     {'jsonrpc': '2.0', 'method': 'notifications/initialized'},
                     message(arguments=body(heirs('cousin'))), message(name='nothing'), '{'):
            self.send(data)
        self.assertEqual((self.window(), self.counted()), ([], {}))

    def test_an_older_client_connects_lists_and_calls_for_one_unit_and_no_session(self):
        client = self.client_class(enforce_csrf_checks=True)
        client.cookies['sessionid'] = 'a' * 32
        note = {'jsonrpc': '2.0', 'method': 'notifications/initialized'}
        with CaptureQueriesContext(connection) as queries, self.assertLogs('mawareeth', 'INFO') as logs:
            responses = [self.send(initialize(), client, old_headers(None))]
            responses += [self.send(data, client, old_headers()) for data in
                          (note, old('ping'), old('tools/list'), old(arguments=body(heirs('cousin'))))]
            self.assertEqual((self.window(), self.counted()), ([], {}))
            responses.append(self.send(old(), client, old_headers()))
        self.assertEqual([response.status_code for response in responses], [200, 202, 200, 200, 200, 200])
        self.assertEqual(responses[-1].json()['result']['structuredContent']['status'], 'calculated')
        self.assertFalse(any(response.cookies or 'Mcp-Session-Id' in response.headers for response in responses))
        self.assertNotIn('django_session', ' '.join(q['sql'] for q in queries.captured_queries))
        self.assertEqual((self.window(), self.counted()), ([('public_api', 1)], {'en': 1}))
        written = '\n'.join(logs.output)
        for line in ('tool=- outcome=initialized status=200', 'tool=- outcome=notification status=202',
                     'tool=- outcome=pong status=200', 'tool=- outcome=tools_listed status=200',
                     'tool=calculate_inheritance outcome=calculated status=200'):
            self.assertIn(line, written)
        for absent in (*OLDER, IP):
            self.assertNotIn(absent, written)

    def test_nothing_an_older_client_says_of_itself_is_logged(self):
        hello = old('initialize', request_id='Sentinelid', protocolVersion=OLDER[0],
                    capabilities={'experimental': {'Sentinelcapability': {}}},
                    clientInfo={'name': 'Sentinelclient', 'version': 'Sentinelversion'})
        with self.assertLogs('mawareeth', 'INFO') as logs:
            accepted = self.send(hello, headers=old_headers(None))
            refused = self.send([hello], headers=old_headers(None))
        self.assertEqual((accepted.status_code, refused.status_code), (200, 400))
        self.assertNotIn('sentinel', '\n'.join(logs.output).lower())

    def test_an_older_batch_over_five_admits_nothing(self):
        batch = [old(request_id=i) for i in range(5)] + [{'jsonrpc': '2.0', 'method': 'notifications/progress'}]
        response = self.send(batch, headers=old_headers())
        self.assertEqual((response.status_code, response.json()['error']['code']), (400, -32600))
        self.assertEqual((self.window(), self.counted()), ([], {}))

    @override_settings(PUBLIC_API_FREE_PER_IP_PER_HOUR=1)
    def test_an_older_client_over_the_limit_or_with_the_store_down(self):
        self.send(old(), headers=old_headers())
        response = self.send(old(request_id='r'), headers=old_headers())
        shown = response.json()
        data = shown['error']['data']
        self.assertEqual((response.status_code, shown['id'], shown['error']['code']), (429, 'r', 429))
        self.assertEqual((shown['error']['message'], response['Retry-After']),
                         (data['detail'], str(data['retry_after'])))
        with patch('metrics.admission.admit', side_effect=counter.AdmissionUnavailable):
            response = self.send(old(), headers=old_headers(None))
        self.assertEqual((response.status_code, response.json()['error']['code']), (503, -32603))

    @override_settings(PUBLIC_API_FREE_PER_IP_PER_HOUR=2)
    def test_an_older_batch_pays_for_each_call_in_order(self):
        batch = [old(request_id=1), {'jsonrpc': '2.0', 'method': 'notifications/progress'},
                 old(request_id=2), old('ping', request_id=3), old(request_id=4)]
        response = self.send(batch, headers=old_headers(None))
        shown = response.json()
        self.assertEqual((response.status_code, [item['id'] for item in shown]), (200, [1, 2, 3, 4]))
        self.assertEqual(['result' in item for item in shown], [True, True, True, False])
        self.assertEqual(shown[2]['result'], {})
        self.assertFalse({'resultType', '_meta'} & set(shown[0]['result']))
        self.assertEqual(shown[3]['error']['code'], mcp.RATE_LIMITED)
        self.assertIn('Retry-After', response.headers)
        self.assertEqual((self.window(), self.counted()), ([('public_api', 3)], {'en': 2}))

    def test_a_session_cookie_is_never_read_and_none_is_set(self):
        client = self.client_class(enforce_csrf_checks=True)
        client.cookies['sessionid'] = 'a' * 32
        with CaptureQueriesContext(connection) as queries:
            response = self.send(message(), client=client)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()['result']['structuredContent']['status'], 'calculated')
        self.assertFalse(response.cookies)
        self.assertNotIn('django_session', ' '.join(q['sql'] for q in queries.captured_queries))

    @override_settings(PUBLIC_API_FREE_PER_IP_PER_HOUR=4)
    def test_the_api_and_mcp_of_every_revision_share_one_bucket(self):
        def answers():
            return [self.send(message()).status_code, self.send(old(), headers=old_headers()).status_code,
                    self.send(old(), headers=old_headers(None)).status_code]

        self.assertEqual(self.post(body(heirs('son'))).status_code, 200)
        self.assertEqual(answers(), [200] * 3)
        self.assertEqual(self.get(DOCUMENT_URL).status_code, 429)
        self.assertEqual(answers(), [429] * 3)
        self.assertEqual(self.window(), [('public_api', 8)])
        self.assertEqual((self.counted(), self.counted('api_call')), ({'en': 3}, {'en': 1}))

    @override_settings(PUBLIC_API_FREE_PER_IP_PER_HOUR=1)
    def test_over_the_limit(self):
        self.send(message())
        expected = self.post(body(heirs('son'))).json()
        with patch('public_api.calculate.family_from_session') as engine, \
                patch('public_api.lists.relationships') as listing:
            responses = [self.send(message(request_id='r')),
                         self.send(message(name='list_relationships', arguments={}, request_id='r'))]
        engine.assert_not_called()
        listing.assert_not_called()
        for response in responses:
            shown = response.json()
            self.assertEqual((response.status_code, shown['id']), (429, 'r'), response.content)
            data = shown['error']['data']
            self.assertEqual(shown['error']['message'], data['detail'])
            self.assertEqual((data['error'], response['Retry-After']), ('rate_limited', str(data['retry_after'])))
            self.assertEqual(set(data), set(expected))
            self.assertEqual(data['key_request_url'], expected['key_request_url'])
            self.assertEqual(data['api_page_url'], f'https://testserver/en/api/?retry_at={data["retry_at"]}')
            for url in (data['key_request_url'], data['api_page_url']):
                self.assertIn(url, data['detail'])

    def test_the_counter_store_down(self):
        with patch('metrics.admission.admit', side_effect=counter.AdmissionUnavailable), \
                patch('public_api.calculate.family_from_session') as engine:
            response = self.send(message())
        engine.assert_not_called()
        shown = response.json()
        self.assertEqual((response.status_code, shown['error']['code'], shown['error']['data']),
                         (503, -32603, {'error': 'unavailable', 'detail': 'try again later'}))

    @override_settings(PUBLIC_API_FREE_PER_IP_PER_HOUR=2)
    def test_a_batch_pays_for_each_call_in_order(self):
        response = self.send([message(request_id=i) for i in (3, 1, 2)])
        self.assertEqual(response.status_code, 200, response.content)
        shown = response.json()
        self.assertEqual([item['id'] for item in shown], [3, 1, 2])
        self.assertEqual(['result' in item for item in shown], [True, True, False])
        self.assertEqual(shown[2]['error']['code'], mcp.RATE_LIMITED)
        data = shown[2]['error']['data']
        self.assertEqual(response['Retry-After'], str(data['retry_after']))
        self.assertEqual(data['key_request_url'], 'https://testserver/en/contact/?topic=api_access')
        self.assertEqual(data['api_page_url'], f'https://testserver/en/api/?retry_at={data["retry_at"]}')
        self.assertEqual((self.window(), self.counted()), ([('public_api', 3)], {'en': 2}))

    def test_a_batch_of_five_with_a_notification_and_an_input_error(self):
        note = {'jsonrpc': '2.0', 'method': 'notifications/progress'}
        batch = [message(request_id=1), note, message(request_id='1', arguments=body(heirs('uncle'))),
                 message(request_id=2), message(request_id=3)]
        shown = self.send(batch).json()
        self.assertEqual([item['id'] for item in shown], [1, '1', 2, 3])
        self.assertIs(shown[1]['result']['isError'], True)
        self.assertEqual(self.window(), [('public_api', 3)])

    @override_settings(PUBLIC_API_FREE_PER_IP_PER_HOUR=1)
    def test_a_batch_that_all_failed_alike_has_that_status(self):
        self.send(message())
        batch = [message(request_id=1), message(request_id=2)]
        response = self.send(batch)
        self.assertEqual((response.status_code, len(response.json())), (429, 2))
        self.assertIn('Retry-After', response.headers)
        with patch('metrics.admission.admit', side_effect=counter.AdmissionUnavailable):
            self.assertEqual(self.send(batch).status_code, 503)

    def test_a_call_that_fails_in_a_batch_leaves_the_others_their_answers(self):
        calls = []

        def build(*args, **kwargs):
            calls.append(None)
            if len(calls) == 2:
                raise RuntimeError
            return family_from_session(*args, **kwargs)

        with patch('public_api.calculate.family_from_session', build), \
                self.assertLogs('mawareeth.public_api', 'INFO') as logs:
            response = self.send([message(request_id=i) for i in (1, 2, 3)])
        self.assertEqual(response.status_code, 200, response.content)
        shown = response.json()
        self.assertEqual([(item['id'], 'result' in item) for item in shown], [(1, True), (2, False), (3, True)])
        self.assertEqual((shown[1]['error']['code'], shown[1]['error']['data']),
                         (-32603, {'error': 'unavailable', 'detail': 'try again later'}))
        self.assertEqual(self.window(), [('public_api', 3)])
        lines = [record.getMessage() for record in logs.records if 'public_api mcp ' in record.getMessage()]
        self.assertEqual([line.split(' latency_ms')[0].partition('outcome=')[2] for line in lines],
                         ['calculated status=200', 'unavailable status=503', 'calculated status=200'])

    def test_a_batch_refused_in_two_ways_is_a_200_with_retry_after(self):
        refusals = [counter.Admission(False, 60), counter.AdmissionUnavailable()]
        with patch('metrics.admission.admit', side_effect=refusals):
            response = self.send([message(request_id=1), message(request_id=2)])
        self.assertEqual((response.status_code, response['Retry-After']), (200, '60'))
        self.assertEqual([item['error']['code'] for item in response.json()], [429, -32603])

    def test_no_link_asked_stores_nothing_and_a_failed_store_gives_null(self):
        def shown(data):
            response = self.send(message(arguments=data))
            self.assertEqual(response.status_code, 200, response.content)
            return response.json()['result']['structuredContent']

        self.assertNotIn('case_link', shown({**body(heirs('son')), 'include_case_link': False}))
        self.assertFalse(PrefillToken.objects.exists())
        with patch.object(PrefillToken.objects, 'create', side_effect=DatabaseError), \
                self.assertLogs('mawareeth.public_api', 'WARNING'):
            failed = shown(body(heirs('son')))
        self.assertEqual((failed['status'], failed['case_link']), ('calculated', None))

    @override_settings(PUBLIC_API_FREE_PER_IP_PER_HOUR=3)
    def test_nothing_recognisable_is_logged(self):
        named = body([{'id': 'Hiddenid', 'relationship': 'son', 'name': 'Zebedee'}])
        meta = {**META, 'io.modelcontextprotocol/clientInfo': {'name': 'Hiddenclient', 'version': '1'}}
        with self.assertLogs('mawareeth', 'INFO') as logs:
            self.send(message(arguments=named, request_id='Hiddenrequest', meta=meta))
            self.send(message(arguments={**named, 'Hiddenkey': 1}))
            self.send(message(arguments=body(heirs('Hiddenword'))))
            self.send(message(name='Hiddentool'))
            self.send(message('Hiddenmethod'))
            self.send(message(), headers={'Mcp-Method': 'Hiddenheader'})
            self.send(message(), headers={'Origin': 'https://hiddenorigin.example'})
            self.send(message(arguments=named))
            self.send(message(arguments=named))
            self.send(message(arguments=named))  # over the limit
            with patch('public_api.mcp.calculate', side_effect=RuntimeError('Hiddenmessage')):
                self.send(message(arguments=named))
        written = '\n'.join(logs.output)
        self.assertNotIn('hidden', written.lower())
        self.assertNotIn('Zebedee', written)
        self.assertNotIn(IP, written)
        for line in ('tool=calculate_inheritance outcome=calculated status=200', 'outcome=unknown_tool status=400',
                     'outcome=rate_limited status=429', 'outcome=bad_origin status=403', 'heirs=1'):
            self.assertIn(line, written)


@skipUnless(connection.vendor == 'postgresql', 'SQLite serialises writers by failing, not waiting')
@override_settings(PUBLIC_API_FREE_PER_IP_PER_HOUR=4)
class ConcurrentBatchTests(AdmissionTestCase):
    def test_exactly_the_limit_is_admitted(self):
        count = 4
        barrier = threading.Barrier(count, timeout=30)
        answers, errors = [], []

        def run():
            try:
                client = self.client_class()
                barrier.wait()
                data = [message(request_id=i, arguments=body(heirs('son'), basis=HANBALI)) for i in range(3)]
                answers.append(send(client, data, HTTP_X_FORWARDED_FOR=IP).json())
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
        self.assertFalse([thread for thread in threads if thread.is_alive()])
        self.assertEqual(errors, [])
        self.assertEqual([[item['id'] for item in batch] for batch in answers], [[0, 1, 2]] * count)
        items = [item for batch in answers for item in batch]
        self.assertEqual(Counter(item['result']['structuredContent']['status'] for item in items if 'result' in item),
                         {'calculated': 4})
        self.assertEqual(Counter(item['error']['code'] for item in items if 'error' in item), {429: 8})
        self.assertEqual(self.window(), [('public_api', 12)])
        self.assertEqual(sum(DailyCount.objects.filter(event='mcp_call').values_list('count', flat=True)), 4)
