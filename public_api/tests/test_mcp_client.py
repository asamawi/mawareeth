"""The official MCP Python SDK client, with its defaults and in legacy mode (it opens with `initialize`), against a
live server: it gets what the public API gives."""
import asyncio
import json
from unittest.mock import patch

import httpx2
from django.test import LiveServerTestCase, override_settings
from mcp import Client, MCPError
from mcp.client.streamable_http import streamable_http_client

from public_api import admission, keys, mcp
from public_api.tests.base import COMPARE, HANBALI, body, heirs
from public_api.tests.test_admission import JAFARI, WINDOW

EGYPT = {'kind': 'country', 'preset_id': 'eg'}


def without_link(result):
    """A result with the parts of its Case link that differ from one call to the next left out."""
    link = result.get('case_link')
    if link is None:
        return result
    page, token = link['url'].split('#')
    assert token and link['expires_at']
    return {**result, 'case_link': page}


@override_settings(ROOT_URLCONF='public_api.tests.urls', SECURE_SSL_REDIRECT=False,
                   PUBLIC_API_FREE_PER_IP_PER_HOUR=60, SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=True)
class OfficialClientTests(LiveServerTestCase):
    options = {}  # the client's own defaults, which speak 2026-07-28
    version = mcp.PROTOCOL_VERSION

    def setUp(self):
        patcher = patch.object(admission, 'WINDOW_SECONDS', WINDOW)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.api_url = f'{self.live_server_url}/api/public/v1/'
        self.url = f'{self.api_url}mcp/'

    def connected(self, use):
        """What `use(client)` returns, for a client that was given the URL and nothing else."""
        async def run():
            async with Client(self.url, **self.options) as client:
                return await use(client)
        return asyncio.run(run())

    def call(self, name, arguments=None):
        return self.connected(lambda client: client.call_tool(name, arguments))

    def calculate(self, data):
        response = httpx2.post(f'{self.api_url}calculate/', json=data)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_it_connects_and_lists_the_three_tools(self):
        async def use(client):
            return client.protocol_version, client.server_info.name, client.instructions, await client.list_tools()

        version, name, instructions, listed = self.connected(use)
        self.assertEqual((version, name, instructions), (self.version, 'mawareeth', mcp.INSTRUCTIONS))
        self.assertEqual([tool.name for tool in listed.tools],
                         ['list_relationships', 'list_bases', 'calculate_inheritance'])

    def test_the_lists_are_the_api_lists(self):
        for name, path in (('list_relationships', 'relationships/'), ('list_bases', 'bases/')):
            for arguments in (None, {'locale': 'ar'}):
                with self.subTest(name=name, arguments=arguments):
                    result = self.call(name, arguments)
                    self.assertFalse(result.is_error)
                    expected = httpx2.get(f'{self.api_url}{path}', params=arguments).json()
                    self.assertEqual(result.structured_content, expected)
                    self.assertEqual(json.loads(result.content[0].text), expected)

    def test_calculations_are_the_api_results(self):
        family = heirs('wife', 'mother', 'son')
        questions = self.calculate(body(family, basis=EGYPT, amount='100')).get('questions', [])
        answers = [{'question': q['question'], 'person': q['person'],
                    'value': q['options'][0] if q['question'] in ('sect', 'religion') else False} for q in questions]
        for data, status in (
                (body(family, basis=HANBALI, amount='2400', currency='SAR', locale='fr'), 'calculated'),
                (body(heirs('grandfather', 'brother'), basis=COMPARE), 'schools_differ'),
                (body(family, basis=EGYPT, amount='100', answers=answers), 'calculated'),
                (body(family, basis=JAFARI), 'refused')):
            with self.subTest(basis=data['basis'], status=status):
                result = self.call('calculate_inheritance', data)
                expected = self.calculate(data)
                self.assertFalse(result.is_error)
                self.assertEqual(expected['status'], status, expected.get('reason'))
                self.assertEqual(without_link(result.structured_content), without_link(expected))
                self.assertEqual(json.loads(result.content[0].text), result.structured_content)
                if status != 'refused':
                    link = result.structured_content['case_link']
                    self.assertTrue(link['url'].startswith(f'{self.live_server_url}/{expected["locale"]}/open/#'))

    def test_an_input_error_reaches_the_client_as_a_tool_error(self):
        data = body(heirs('uncle'))
        result = self.call('calculate_inheritance', data)
        self.assertTrue(result.is_error)
        self.assertIn('full_paternal_uncle', result.structured_content['candidates'])
        self.assertEqual(result.structured_content, httpx2.post(f'{self.api_url}calculate/', json=data).json())

    @override_settings(PUBLIC_API_FREE_PER_IP_PER_HOUR=1)
    def test_over_the_limit(self):
        async def use(client):
            await client.call_tool('list_relationships')
            try:
                await client.call_tool('calculate_inheritance', body(heirs('son')))
            except MCPError as error:  # caught here: leaving the client would wrap it in an exception group
                return error.error

        error = self.connected(use)
        self.assertEqual((error.code, error.data['error']), (mcp.RATE_LIMITED, 'rate_limited'))
        self.assertEqual(error.message, error.data['detail'])
        for link in ('key_request_url', 'api_page_url'):
            self.assertIn(error.data[link], error.message)

    def test_a_revoked_key(self):
        key, secret = keys.issue('Revoked', 'r@example.org', 10)
        keys.revoke(key.pk)

        async def run():
            async with httpx2.AsyncClient(headers={'Authorization': f'Bearer {secret}'}) as http:
                async with Client(streamable_http_client(self.url, http_client=http), **self.options) as client:
                    try:
                        await client.call_tool('calculate_inheritance', body(heirs('son'), locale='fr'))
                    except MCPError as error:
                        return error.error

        error = asyncio.run(run())
        self.assertEqual((error.code, error.message), (mcp.UNAUTHORIZED, 'Clé API révoquée.'))

    def test_get_and_delete_are_not_allowed(self):
        for method in ('GET', 'DELETE'):
            response = httpx2.request(method, self.url, headers={'Accept': 'text/event-stream'})
            self.assertEqual((response.status_code, response.headers['Allow']), (405, 'POST'))


class LegacyClientTests(OfficialClientTests):
    options = {'mode': 'legacy'}
    version = mcp.OLDER_VERSIONS[0]

    def test_each_older_revision_is_usable(self):
        async def use(client):
            listed = await client.list_tools()
            await client.send_ping()
            bases = await client.call_tool('list_bases')
            try:
                await client.call_tool('secret_tool')
            except MCPError as error:
                return client.protocol_version, listed, bases, error.error.code

        for version in mcp.OLDER_VERSIONS:
            with self.subTest(version=version), patch('mcp.client.session.LATEST_HANDSHAKE_VERSION', version):
                negotiated, listed, bases, code = self.connected(use)
                self.assertEqual((negotiated, code), (version, mcp.INVALID_PARAMS))
                self.assertEqual(len(listed.tools), 3)
                self.assertFalse(bases.is_error)
                self.assertEqual(bases.structured_content, httpx2.get(f'{self.api_url}bases/').json())
