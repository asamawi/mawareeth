"""The committed document is current, is valid OpenAPI 3.1, and describes what the endpoints really take and give."""
import ast
import copy
import io
import json
import shutil
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

from django.conf import settings
from django.core.management import CommandError, call_command
from jsonschema import Draft202012Validator
from openapi_spec_validator import OpenAPIV31SpecValidator, validate

import i18n
from engine.contracts.codes import SCHOOLS
from presentation.money import PresentationError
from presets import registry
from public_api import codes, openapi, views
from public_api.tests.base import COMPARE, HANBALI, PublicApiTestCase, body, heirs
from public_api.tests.test_lists import mixed_registry

URL = '/api/public/v1/openapi.json'


def committed():
    return json.loads(views.DOCUMENT.read_text(encoding='utf-8'))


def closed(node):
    """A copy of a schema in which every object with listed properties refuses any other key."""
    if isinstance(node, list):
        return [closed(item) for item in node]
    if not isinstance(node, dict):
        return node
    found = {key: closed(value) for key, value in node.items()}
    if isinstance(found.get('properties'), dict):
        found.setdefault('additionalProperties', False)
    return found


class CurrentTests(PublicApiTestCase):
    def test_the_committed_document_is_current(self):
        self.assertEqual(openapi.differences(committed()), [],
                         'run `uv run python manage.py public_api_openapi`')
        self.assertEqual(views.DOCUMENT.read_bytes(), openapi.render(openapi.build()).encode('utf-8'))
        call_command('public_api_openapi', check=True, stdout=io.StringIO())

    def test_it_is_served_as_it_is_committed(self):
        response = self.client.get(URL, secure=True)
        self.assertEqual((response.status_code, response['Content-Type']), (200, 'application/json'))
        self.assertEqual(response.content, views.DOCUMENT.read_bytes())

    def assert_out_of_date(self, *expected):
        lines = '\n'.join(openapi.differences(committed()))
        for text in expected:
            self.assertIn(text, lines)
        with self.assertRaisesRegex(CommandError, 'out of date') as raised:
            call_command('public_api_openapi', check=True, stdout=io.StringIO())
        for text in expected:
            self.assertIn(text, str(raised.exception))

    def test_a_changed_relationship_is_named(self):
        with patch.object(codes, 'PUBLIC_RELATIONSHIPS', (*codes.PUBLIC_RELATIONSHIPS[1:], 'step_son')):
            self.assert_out_of_date('RelationshipCode: added step_son; removed father')

    def test_a_changed_school_is_named(self):
        with patch('engine.contracts.codes.SCHOOLS', (*SCHOOLS[:-1], 'zahiri')):
            self.assert_out_of_date('School: added zahiri; removed jafari')

    def test_a_changed_preset_version_or_country_is_named(self):
        real = registry.basis_presets()
        with patch('presets.registry.basis_presets',
                   return_value={key: school for key, school in real.items() if key != ('sa', '2022-06-17')}):
            self.assert_out_of_date('preset versions: added none; removed sa@2022-06-17')
        with patch('presets.registry.basis_presets',
                   return_value={key: school for key, school in real.items() if key[0] != 'eg'}):
            self.assert_out_of_date('PresetId: added none; removed eg', 'eg@')
        newer = registry.resolve('sa', '2025-02-21')
        newer = type(newer)('sa', '2026-01-01', newer.rule_set, newer.preset, False, False)
        resolve = registry.resolve
        with patch('presets.registry.basis_presets', return_value={**real, ('sa', '2026-01-01'): 'hanbali'}), \
                patch('presets.registry.resolve',
                      side_effect=lambda i, v: newer if v == '2026-01-01' else resolve(i, v)):
            self.assert_out_of_date('preset versions: added sa@2026-01-01; removed none')

    def test_a_changed_code_inside_a_schema_is_named(self):
        with patch.object(openapi, 'NOTICE_CODES', (*openapi.NOTICE_CODES[1:], 'new_notice')):
            self.assert_out_of_date('CalculatedResult: added new_notice; removed disclaimer',
                                    'RefusedResult: added new_notice; removed disclaimer')

    def test_any_other_difference_counts(self):
        with patch.object(openapi, 'DESCRIPTION', 'other'):
            self.assert_out_of_date('differs outside its code lists')

    def test_unchecked_future_and_blocked_versions_are_left_out(self):
        with patch('presets.registry.default_registry', return_value=mixed_registry(self)):
            schemas = openapi.build()['components']['schemas']
        self.assertEqual(schemas['PresetId']['enum'], ['sa'])
        self.assertEqual(schemas['CountryBasis']['x-live-presets'],
                         [{'preset_id': 'sa', 'preset_version': '2025-02-21', 'versions': ['2025-02-21']}])

    def test_the_fixtures_are_never_in_it(self):
        held = registry.Registry(Path(settings.BASE_DIR) / 'presets', allow_unchecked=True)
        with patch('presets.registry.default_registry', return_value=held):
            self.assertEqual(openapi.differences(committed()), [])


class CommandTests(PublicApiTestCase):
    def setUp(self):
        directory = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, directory)
        self.path = directory / 'openapi.json'
        patcher = patch.object(views, 'DOCUMENT', self.path)
        patcher.start()
        self.addCleanup(patcher.stop)

    def assert_fails(self, message):
        with self.assertRaisesRegex(CommandError, message):
            call_command('public_api_openapi', check=True, stdout=io.StringIO())

    def test_it_writes_the_render(self):
        call_command('public_api_openapi', stdout=io.StringIO())
        self.assertEqual(self.path.read_bytes(), openapi.render(openapi.build()).encode('utf-8'))

    def test_the_check_fails_on_a_missing_non_json_or_reformatted_file(self):
        self.assert_fails('missing or is not UTF-8 JSON')
        self.assertFalse(self.path.exists())
        self.path.write_bytes(b'not JSON')
        self.assert_fails('missing or is not UTF-8 JSON')
        self.path.write_bytes(json.dumps(openapi.build()).encode('utf-8'))
        self.assert_fails('not written as the command writes it')


class DocumentTests(PublicApiTestCase):
    def test_it_is_valid_openapi_3_1(self):
        document = committed()
        self.assertEqual(document['openapi'], '3.1.0')
        validate(document, cls=OpenAPIV31SpecValidator)
        for name, schema in document['components']['schemas'].items():
            with self.subTest(name=name):
                Draft202012Validator.check_schema(schema)

    def test_paths_bounds_key_and_statuses(self):
        document = committed()
        paths = document['paths']
        self.assertEqual(set(paths), {'/calculate/', '/relationships/', '/bases/', '/openapi.json'})
        calculate = paths['/calculate/']['post']
        self.assertEqual(calculate['security'], [{}, {'apiKey': []}])
        for path in paths.values():
            for operation in path.values():
                self.assertEqual(operation['security'], [{}, {'apiKey': []}])
                self.assertIn('WWW-Authenticate', operation['responses']['401']['headers'])
        self.assertEqual(document['components']['securitySchemes']['apiKey']['scheme'], 'bearer')
        self.assertLessEqual({'400', '401', '404', '405', '413', '429', '503'}, set(calculate['responses']))
        for path in paths.values():
            for operation in path.values():
                limited = operation['responses']['429']
                self.assertEqual(limited['headers']['Retry-After']['schema'], {'type': 'integer', 'minimum': 1})
                self.assertEqual(limited['content']['application/json']['schema'],
                                 {'$ref': '#/components/schemas/RateLimited'})
        for path in ('/relationships/', '/bases/'):
            self.assertLessEqual({'200', '400', '405', '503'}, set(paths[path]['get']['responses']))
        self.assertLessEqual({'200', '405', '503'}, set(paths['/openapi.json']['get']['responses']))
        self.assertEqual(document['x-limits'],
                         {'max_body_bytes': 65536, 'max_heirs': 50, 'max_died_before': 50, 'max_deaths': 2,
                          'max_parent_links_in_one_line': 6, 'max_amount_decimals': 3, 'max_name_length': 100})
        family = document['components']['schemas']['CalculationRequest']['properties']['family']
        self.assertEqual((family['properties']['heirs']['maxItems'], family['properties']['deaths']['maxItems']),
                         (50, 2))
        self.assertIn('ignore response keys', document['info']['description'])

    def test_the_error_codes_are_the_ones_the_code_raises(self):
        raised = set(views._DETAILS)
        for path in (Path(settings.BASE_DIR) / 'public_api').rglob('*.py'):
            if 'tests' in path.parts:
                continue
            for node in ast.walk(ast.parse(path.read_text(encoding='utf-8'))):
                if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                        and node.func.id in ('RequestError', 'RelationshipError')
                        and isinstance(node.args[0], ast.Constant)):
                    raised.add(node.args[0].value)
                elif isinstance(node, ast.Dict):
                    raised.update(value.value for key, value in zip(node.keys, node.values)
                                  if isinstance(key, ast.Constant) and key.value == 'error'
                                  and isinstance(value, ast.Constant))
        self.assertEqual(set(committed()['components']['schemas']['ErrorCode']['enum']), raised)


def family_with_a_dead_son():
    return {'died_before': [{'id': 'k', 'relationship': 'son'}],
            'links': [{'kind': 'parent_of', 'from': 'k', 'to': 'h2'}, {'kind': 'parent_of', 'from': 'k', 'to': 'h3'}]}


class RealResponseTests(PublicApiTestCase):
    """Real requests and responses against the document, with undocumented response keys refused."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.document = committed()
        cls.strict = closed(cls.document['components'])

    def assert_valid(self, value, name, components=None):
        schema = {'$ref': f'#/components/schemas/{name}', 'components': components or self.strict}
        errors = [f'{error.json_path}: {error.message[:300]}'
                  for error in Draft202012Validator(schema).iter_errors(value)]
        for error in Draft202012Validator(schema).iter_errors(value):
            errors += [f'  {sub.json_path}: {sub.message[:300]}' for sub in error.context]
        self.assertEqual(errors, [], json.dumps(value)[:500])

    def assert_described(self, response):
        """The body matches the schema the document gives its own path and status, not one this test names."""
        path = response.request['PATH_INFO'].removeprefix('/api/public/v1')
        (operation,) = self.document['paths'][path].values()  # a refused method has none of its own
        schema = operation['responses'][str(response.status_code)]['content']['application/json']['schema']
        self.assert_valid(response.json(), schema['$ref'].rpartition('/')[2])

    def check(self, request, status='calculated'):
        self.assert_valid(request, 'CalculationRequest', self.document['components'])
        response = self.post(request)
        self.assertEqual(response.status_code, 200, response.content)
        shown = response.json()
        self.assertEqual(shown['status'], status, shown.get('reason'))
        self.assert_described(response)
        return shown

    def test_school_and_compare(self):
        self.check(body(heirs('wife', 'son', 'daughter'), amount='2400', currency='SAR', locale='fr'))
        self.check(body([{'relationship': 'mother', 'name': 'A'}, {'relationship': 'full_paternal_uncle'}]))
        self.check(body(heirs('son', 'daughter'), basis=COMPARE, amount='100.01', locale='ur'))
        shown = self.check(body(heirs('grandfather', 'brother'), basis=COMPARE), 'schools_differ')
        self.assertTrue(shown['schools'])
        malikiyya = heirs('husband', 'mother', 'grandfather', 'maternal_brother', 'maternal_brother',
                          'paternal_brother')
        shown = self.check(body(malikiyya, basis=COMPARE, gender='female'), 'schools_differ')
        self.assertTrue(shown['refusals'])

    def test_schools_that_differ_over_named_heirs_with_the_bequest_prompt(self):
        rows = [{**row, 'name': f'N{i}'} for i, row in enumerate(heirs('grandfather', 'brother', 'son_of_daughter'))]
        shown = self.check(body(rows, basis=COMPARE, died_before=[{'id': 'k', 'relationship': 'daughter'}],
                                links=[{'kind': 'parent_of', 'from': 'k', 'to': 'h2'}]), 'schools_differ')
        self.assertTrue(shown['bequest_prompt']['choices'])
        self.assertTrue(shown['schools'][0]['shares'][0]['name'])

    def test_a_gift_without_an_estate_asks_for_the_estate(self):
        request = body(heirs('wife', 'son', 'son_of_son', 'daughter_of_son'),
                       basis={'kind': 'country', 'preset_id': 'eg'}, gifts=[{'person': 'h2', 'amount': '50'}],
                       **family_with_a_dead_son())
        shown = self.check(request, 'refused')
        self.assertTrue(shown['offsets']['estate_required'])
        self.assertIn({'kind': 'gift', 'person': 'h2', 'amount': '50'}, shown['offsets']['items'])

    def test_later_deaths(self):
        self.check(body(
            [{'id': 'w', 'relationship': 'wife'}, {'id': 's1', 'relationship': 'son'},
             {'id': 's2', 'relationship': 'son'}], amount='900',
            deaths=[{'person': 's1', 'heirs': [{'id': 'w', 'relationship': 'mother'},
                                               {'id': 's2', 'relationship': 'brother'}]}]))

    def test_country_with_an_estate_a_bequest_and_offsets(self):
        rows = heirs('wife', 'son', 'son_of_son', 'daughter_of_son')
        prompted = self.check(body(rows, amount='7000', currency='SAR', **family_with_a_dead_son()))
        self.assertTrue(prompted['bequest_prompt']['choices'])
        awarded, asked_offsets = 0, 0
        for choice in prompted['bequest_prompt']['choices']:
            basis = {key: choice[key] for key in ('preset_id', 'preset_version')}
            basis['kind'] = 'country'
            with self.subTest(preset=basis['preset_id']):
                request = body(rows, basis=basis, amount='7000', currency='SAR', **family_with_a_dead_son())
                first = self.check(request, 'refused')
                self.assertEqual(first['reason'], 'facts_required')
                questions = first['questions']
                request['family']['answers'] = [
                    {'question': q['question'], 'person': q['person'],
                     'value': q['options'][0] if q['question'] in ('sect', 'religion') else False} for q in questions]
                items = first.get('offsets', {}).get('items', [])
                for key in ('gift', 'bequest'):
                    found = [{'person': o['person'], 'amount': '1' if key == 'bequest' else '0'}
                             for o in items if o['kind'] == key]
                    if found:
                        asked_offsets += 1
                        request['family'][f'{key}s' if key == 'gift' else 'bequests'] = found
                self.assert_valid(request, 'CalculationRequest', self.document['components'])
                shown = self.answer(request)
                self.assert_valid(shown, 'CalculationResult')
                awarded += bool(shown.get('bequest'))
        self.assertTrue(awarded)
        self.assertTrue(asked_offsets)

    def test_every_current_preset(self):
        for item in registry.choices():
            basis = {'kind': 'country', 'preset_id': item.id}
            with self.subTest(preset=item.id):
                first = self.answer(body(heirs('wife', 'mother', 'son'), basis=basis, amount='100'))
                self.assert_valid(first, 'CalculationResult')
                answers = [{'question': q['question'], 'person': q['person'],
                            'value': q['options'][0] if q['question'] in ('sect', 'religion') else False}
                           for q in first.get('questions', [])]
                self.check(body(heirs('wife', 'mother', 'son'), basis=basis, amount='100', answers=answers))

    def test_refusals(self):
        for request in (
            body(heirs('son'), basis={'kind': 'school', 'school': 'jafari'}),
            body(heirs('father', 'father')),
            body(heirs('husband'), basis=COMPARE),
            body(heirs('son'), basis={'kind': 'country', 'preset_id': 'eg', 'preset_version': '1900-01-01'}),
        ):
            with self.subTest(basis=request['basis']):
                self.check(request, 'refused')
        # An unknown preset is not one the request schema lists, but its refusal is still described.
        shown = self.answer(body(heirs('son'), basis={'kind': 'country', 'preset_id': 'qq'}))
        self.assert_valid(shown, 'CalculationResult')

    def test_input_errors(self):
        for request in (body(heirs('cousin')), body(heirs('son'), locale='xx'), {}):
            response = self.post(request)
            self.assertEqual(response.status_code, 400)
            self.assert_described(response)
        for response, status in ((self.client.get('/api/public/v1/calculate/', secure=True), 405),
                                 (self.post(' ' * (views.MAX_BODY_BYTES + 1)), 413)):
            self.assertEqual(response.status_code, status)
            self.assert_described(response)

    def assert_error(self, response, status, error):
        self.assertEqual((response.status_code, response.json()['error']), (status, error), response.content)
        self.assertEqual(response['Content-Language'], 'en')
        self.assert_described(response)

    def test_an_uncited_refusal(self):
        with patch('public_api.calculate.present', side_effect=PresentationError('citation_missing', 'key')):
            shown = self.check(body(heirs('son'), basis={'kind': 'country', 'preset_id': 'eg'}), 'refused')
        self.assertEqual(shown['reason'], 'citation_missing')

    def test_a_voluntary_bequest(self):
        rows = heirs('wife', 'son', 'son', 'son', 'son', 'son_of_son')
        family = {'died_before': [{'id': 'k', 'relationship': 'son'}],
                  'links': [{'kind': 'parent_of', 'from': 'k', 'to': 'h5'}]}
        request = body(rows, basis={'kind': 'country', 'preset_id': 'eg'}, amount='10000', **family)
        first = self.answer(request)
        request['family']['answers'] = [
            {'question': q['question'], 'person': q['person'],
             'value': q['options'][0] if q['question'] in ('sect', 'religion') else False} for q in first['questions']]
        for item in first['offsets']['items']:
            key, amount = ('bequests', '2500') if item['kind'] == 'bequest' else ('gifts', '0')
            request['family'].setdefault(key, []).append({'person': item['person'], 'amount': amount})
        self.assertIn('voluntary', self.check(request)['bequest'])

    def test_questions_with_a_date_and_a_share(self):
        request = body(heirs('wife', 'son', 'son_of_son'),
                       basis={'kind': 'country', 'preset_id': 'dz', 'preset_version': '2005-06-22'},
                       died_before=[{'id': 'k', 'relationship': 'son'}],
                       links=[{'kind': 'parent_of', 'from': 'k', 'to': 'h2'}])
        shown = self.answer(request)
        self.assert_valid(shown, 'CalculationResult')
        questions = {q['question']: q for q in shown['questions']}
        self.assertEqual([code for code, q in questions.items() if 'date' in q], ['died_before_law'])
        self.assertEqual(questions['died_before_law']['date'], '1984-06-14')
        self.assertEqual([code for code, q in questions.items() if 'share' in q], ['child_already_inherited'])
        inherited = questions['child_already_inherited']
        # beside the wife's 1/8, a living second son would take half of the rest
        self.assertEqual((inherited['person'], inherited['options'], inherited['share']),
                         ('k', [True, False], {'numerator': 7, 'denominator': 16}))

    def test_bases_with_no_live_preset(self):
        with patch('presets.registry.basis_presets', return_value={}):
            shown = self.client.get('/api/public/v1/bases/', secure=True).json()
            document = openapi.build()
        self.assertEqual(shown['countries'], [])
        self.assert_valid(shown, 'BasisList')
        validate(document, cls=OpenAPIV31SpecValidator)
        self.assertEqual(document['components']['schemas']['PresetId']['enum'], [])
        self.assert_valid(body(heirs('son')), 'CalculationRequest', document['components'])
        self.assert_valid(shown, 'BasisList', closed(document['components']))

    def test_calculate_failures(self):
        response = self.client.post('/api/public/v1/calculate/?format=xml', json.dumps(body(heirs('son'))),
                                    content_type='application/json', secure=True)
        self.assert_error(response, 404, 'not_found')
        response = self.client.post('/api/public/v1/calculate/', json.dumps(body(heirs('son'))),
                                    content_type='application/json', secure=True, HTTP_ACCEPT='text/html')
        self.assert_error(response, 406, 'not_acceptable')
        with patch('public_api.views.calculate', side_effect=RuntimeError), \
                self.assertLogs('mawareeth.public_api', 'ERROR'):
            self.assert_error(self.post(body(heirs('son'))), 503, 'unavailable')

    def test_list_failures(self):
        for path, view in (('relationships/', views.RelationshipsView), ('bases/', views.BasesView)):
            url = f'/api/public/v1/{path}'
            with self.subTest(url=url):
                self.assert_error(self.client.get(f'{url}?lang=fr', secure=True), 400, 'unknown_key')
                self.assert_error(self.client.get(f'{url}?locale=fr&locale=en', secure=True), 400, 'invalid_request')
                self.assert_error(self.client.post(url, secure=True), 405, 'method_not_allowed')
                self.assert_error(self.client.get(url, secure=True, HTTP_ACCEPT='text/html'), 406, 'not_acceptable')
                with patch.object(view, 'listing', Mock(side_effect=RuntimeError)), \
                        self.assertLogs('mawareeth.public_api', 'ERROR'):
                    self.assert_error(self.client.get(url, secure=True), 503, 'unavailable')

    def test_document_failures(self):
        self.assert_error(self.client.post(URL, secure=True), 405, 'method_not_allowed')
        self.assert_error(self.client.get(URL, secure=True, HTTP_ACCEPT='text/html'), 406, 'not_acceptable')
        unreadable = Mock()
        unreadable.read_bytes.side_effect = OSError('Hiddenmessage')
        with patch.object(views, 'DOCUMENT', unreadable), self.assertLogs('mawareeth.public_api', 'INFO') as logs:
            self.assert_error(self.client.get(URL, secure=True), 503, 'unavailable')
        self.assertIn('type=OSError', logs.output[0])
        self.assertNotIn('Hiddenmessage', '\n'.join(logs.output))

    def test_the_request_schema_refuses_what_the_endpoint_does(self):
        schema = {'$ref': '#/components/schemas/CalculationRequest', 'components': self.document['components']}
        for request in ({**body(heirs('son')), 'extra': 1}, body(heirs('cousin')), body([]),
                        body(heirs('son'), basis={**HANBALI, 'extra': 1}), body([{'id': 'root', 'relationship': 'son'}])):
            with self.subTest(request=request):
                self.assertFalse(Draft202012Validator(schema).is_valid(request))
                self.assertEqual(self.post(request).status_code, 400)

    def test_lists(self):
        for url, key in (('relationships/', 'relationships'), ('bases/', 'countries')):
            for locale in ('all', *i18n.published_codes()[:2]):
                with self.subTest(url=url, locale=locale):
                    response = self.client.get(f'/api/public/v1/{url}', {'locale': locale}, secure=True)
                    self.assertTrue(response.json()[key])
                    self.assert_described(response)
            self.assert_described(self.client.get(f'/api/public/v1/{url}', {'locale': 'xx'}, secure=True))

    def test_the_strict_copy_does_refuse_an_undocumented_key(self):
        shown = self.answer(body(heirs('son')))
        changed = copy.deepcopy(shown)
        changed['heirs'][0]['extra'] = 1
        schema = {'$ref': '#/components/schemas/CalculationResult', 'components': self.strict}
        self.assertTrue(Draft202012Validator(schema).is_valid(shown))
        self.assertFalse(Draft202012Validator(schema).is_valid(changed))
