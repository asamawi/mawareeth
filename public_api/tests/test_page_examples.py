"""The examples the API page shows (`/{locale}/api/`) are posted here as they are written there."""
import json
from pathlib import Path

from django.conf import settings

from public_api import mcp
from public_api.tests.base import PublicApiTestCase

EXAMPLES = Path(settings.BASE_DIR) / 'web' / 'src' / 'app' / '[locale]' / 'api' / 'examples.json'
PUBLIC = '/api/public/v1/'


class PageExampleTests(PublicApiTestCase):
    def setUp(self):
        self.examples = json.loads(EXAMPLES.read_text(encoding='utf-8'))

    def send(self, example, headers=None):
        return self.client.post(PUBLIC + example['path'], json.dumps(example['body']), secure=True,
                                content_type='application/json', headers=headers or {})

    def test_the_calculation_is_calculated(self):
        response = self.send(self.examples['calculate'])
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()['status'], 'calculated', response.content)

    def test_the_relationship_list_is_listed(self):
        response = self.client.get(PUBLIC + self.examples['relationships']['path'], secure=True)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertIn('wife', [row['code'] for row in response.json()['relationships']])

    def test_the_mcp_message_lists_the_three_tools(self):
        example = self.examples['mcp']
        response = self.send(example, example['headers'])
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual({tool['name'] for tool in response.json()['result']['tools']},
                         {'calculate_inheritance', 'list_relationships', 'list_bases'})

    def test_the_revisions_named_are_the_served_ones(self):
        self.assertEqual(self.examples['mcp']['revisions'], [mcp.PROTOCOL_VERSION, *mcp.OLDER_VERSIONS])
