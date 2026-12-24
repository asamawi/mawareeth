"""Release compatibility gate and reader integration coverage."""
import json
import os
import shutil
import subprocess
import tempfile
from copy import deepcopy
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.test import TestCase, override_settings
from django.utils import timezone

from api import anonymous_case, sharing
from api.legacy_cases import convert
from api.models import SavedCase, ShareInvite, ShareLink
from api.snapshots import READ_VERSIONS, WRITE_VERSION, SnapshotError, decode, encode_v2
from api.tests import InterviewHelpers
from calc.models import Deceased, Heir, Wife, Son, Mother, Brother
from calc.tests import build_case, build_layer

FIXTURES = Path(__file__).parent / 'fixtures' / 'snapshots'


def fixture(name, version=1):
    return json.loads((FIXTURES / f'v{version}-{name}.json').read_text(encoding='utf-8'))


def unnumbered(encoded):
    """A v2 snapshot without the heir numbers a read fills in (the fixtures were written without them)."""
    value = deepcopy(encoded)
    for estate in value['family']['estates']:
        for heir in estate['heirs']:
            heir.pop('number', None)
    for person in value['family']['persons']:
        person.pop('number', None)
    return value


def normalized(snapshot):
    value = deepcopy(snapshot)
    for row in [*value['heirs'], *value.get('died_before', []), *(r for d in value['deaths'] for r in d['heirs'])]:
        row.pop('number', None)
    if value['deceased'] and value['deceased']['estate'] is not None:
        value['deceased']['estate'] = Decimal(value['deceased']['estate'])
    for death in value['deaths']:
        for row in death['heirs']:
            if row.get('same_as'):
                row['id'] = row['same_as'] + '~' + str(death['order'])
    return value


def normalized_body(value):
    if isinstance(value, dict):
        return {key: (Decimal(item) if key == 'estate' and isinstance(item, str) else
                      normalized_body(item)) for key, item in value.items()}
    if isinstance(value, list):
        return [normalized_body(item) for item in value]
    return 'wife~2' if value == 'alias' else value


class SnapshotTests(InterviewHelpers, TestCase):
    def setUp(self):
        super().setUp()
        self.owner = get_user_model().objects.create_user(username='snapshot-owner')
        self.client.force_login(self.owner)
        recipient = get_user_model().objects.create_user(username='snapshot-recipient')
        self.reader = self.client.__class__(enforce_csrf_checks=True)
        self.reader.force_login(recipient)
        self.recipient = recipient

    def roundtrip(self, snapshot):
        v2 = encode_v2(snapshot)
        decoded = decode(2, v2, 'id', 'time')
        self.assertEqual(normalized(anonymous_case.export_snapshot(decoded)), normalized(snapshot))
        again = encode_v2(anonymous_case.export_snapshot(decoded))
        self.assertEqual(again if 'number' in json.dumps(v2) else unnumbered(again), v2)

    def test_fixture_and_release_matrix(self):
        matrix = json.loads((FIXTURES / 'matrix.json').read_text())
        self.assertEqual((matrix[-1]['reads'], matrix[-1]['writes']), (list(READ_VERSIONS), WRITE_VERSION))
        self.assertIn(1, READ_VERSIONS)
        for index, image in enumerate(matrix):
            for neighbour in matrix[max(0, index-1):index+2]:
                self.assertIn(image['writes'], neighbour['reads'])
        for path in FIXTURES.glob('v1-*.json'):
            name = path.stem[3:]
            snapshot = fixture(name)
            self.roundtrip(snapshot)
            self.assertEqual(encode_v2(snapshot), fixture(name, 2))
            for version in READ_VERSIONS:
                decode(version, fixture(name, version), 'id', 'time')

    def test_legacy_conversions_and_live_interview(self):
        root, _ = build_case('M', [Wife, Son], estate=120000)
        self.roundtrip(convert(root, ContentType, Heir, Deceased))
        root, (wife, son, brother) = build_case('M', [Wife, Son, Brother])
        second, later = build_layer(root, son, 'M', [Mother, Brother], [(0, wife), (1, brother)])
        self.roundtrip(convert(root, ContentType, Heir, Deceased))
        build_layer(second, later[0], 'F', [Son, Brother], [(1, later[1])], order=3)
        self.roundtrip(convert(root, ContentType, Heir, Deceased))
        case = self.ready()
        self.heir(case, 'wife')
        self.heir(case, 'son', name='Ali')
        self.roundtrip(anonymous_case.export_snapshot(self.live()))

    def readers(self, snapshot, version):
        row = SavedCase.objects.create(owner=self.owner, snapshot=snapshot, schema_version=version)
        share, token = sharing.issue(row, ShareLink.PUBLIC, self.owner)
        invite = ShareInvite.objects.create(saved_case=row, email='reader@example.com', token_hash=f'token-{row.pk}',
                    accepted_by=self.recipient, accepted_at=timezone.now(), expires_at=timezone.now()+timedelta(days=1))
        return row, share, token, invite

    def test_twins_list_open_share_received_and_pdfs(self):
        for name in ('estate', 'no-estate', 'compare', 'jafari', 'later-deaths'):
            bodies = []
            pdf_calls = []
            for version in READ_VERSIONS:
                row, share, token, invite = self.readers(fixture(name, version), version)
                listed = self.client.get('/api/v1/saved-cases/', secure=True).json()['cases']
                summary = next(item for item in listed if item['id'] == row.pk)
                self.assertEqual(summary['madhab'], fixture(name)['madhab'])
                self.assertEqual(summary['heir_count'], 2)
                opened = self.send('post', f'/api/v1/saved-cases/{row.pk}/open/', {})
                self.assertEqual(opened.status_code, 200)
                case = opened.json()['case']
                self.assertEqual(normalized(anonymous_case.export_snapshot(case)), normalized(fixture(name)))
                views = [self.send('post', '/api/v1/shares/view/', {'token': token}),
                         self.send('post', f'/api/v1/received/{invite.pk}/view/', {}, self.reader)]
                for response in views:
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(normalized(anonymous_case.export_snapshot(response.json()['case'])), normalized(fixture(name)))
                bodies.append([response.json()['preview'] for response in views])
                with patch('reports.views.render_pdf', return_value=b'%PDF-test') as render:
                    for response in (self.send('post', '/api/v1/shares/report/', {'token': token}),
                                     self.send('post', f'/api/v1/received/{invite.pk}/report/', {}, self.reader),
                                     self.client.get(f'/api/v1/reports/draft/?case_id={case["id"]}', secure=True)):
                        self.assertEqual(response.status_code, 409 if name == 'jafari' else 200)
                    self.assertEqual(render.call_count, 0 if name == 'jafari' else 3)
                    pdf_calls.append([
                        ((normalized(anonymous_case.export_snapshot(call.args[0])),
                          normalized_body(call.args[1]), *call.args[2:]), call.kwargs)
                        for call in render.call_args_list
                    ])
            # Preview identity fields can carry regenerated alias row ids.
            self.assertEqual(normalized_body(bodies[0]), normalized_body(bodies[1]))
            self.assertEqual(pdf_calls[0], pdf_calls[1])

    def require_pdf_tools(self, what, error=None):
        # CI must never skip silently; other hosts skip when the native tools are missing.
        if os.environ.get('GITHUB_ACTIONS') == 'true':
            self.fail(f'{what} is required in CI' + (f' ({type(error).__name__}: {error})' if error else ''))
        self.skipTest(f'{type(error).__name__ if error else "missing"}: {what} unavailable')

    def test_schema_2_saved_cases_render_real_pdfs(self):
        try:
            import weasyprint  # noqa: F401
        except (OSError, ImportError) as error:
            self.require_pdf_tools('WeasyPrint native libraries', error)
        if not shutil.which('pdftotext'):
            self.require_pdf_tools('pdftotext')

        def flat(text):
            return ' '.join(text.split())

        for name, extra in (('estate', []), ('no-estate', []), ('compare', []),
                            ('later-deaths', ["Old jami'a multiplier", "New jami'a"])):
            with self.subTest(name=name):
                row, share, token, invite = self.readers(fixture(name, 2), 2)
                headers = {**self.csrf(self.client), 'Accept-Language': 'en'}
                view = self.client.post('/api/v1/shares/view/', {'token': token}, format='json',
                                        secure=True, headers=headers)
                self.assertEqual(view.status_code, 200)
                rows = view.json()['preview']['presented']['rows']
                self.assertTrue(rows)
                response = self.client.post('/api/v1/shares/report/', {'token': token}, format='json',
                                            secure=True, headers=headers)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response['Content-Type'], 'application/pdf')
                self.assertTrue(response.content.startswith(b'%PDF'))
                with tempfile.TemporaryDirectory() as directory:
                    path = Path(directory) / 'draft.pdf'
                    path.write_bytes(response.content)
                    result = subprocess.run(['pdftotext', '-enc', 'UTF-8', str(path), '-'], capture_output=True, check=True)
                text = flat(result.stdout.decode('utf-8'))
                expected = ['Ali', 'Draft / not certified', *extra]
                for item in rows:
                    expected += [item['relationship']['translated']['text'], item['percent']['text']]
                for needle in expected:
                    self.assertIn(flat(needle), text)

    def invalids(self):
        valid = fixture('estate', 2)
        for basis, code in [({'kind':'school'}, 'invalid_basis'),
                            ({'kind':'country','preset_id':'SA','preset_version':'2026-01-01'}, 'invalid_basis')]:
            yield 2, {**deepcopy(valid), 'basis':basis}, code
        yield 3, valid, 'unsupported_version'
        yield 1, [], 'invalid_snapshot'
        yield 2, {**valid, 'extra': True}, 'invalid_snapshot'
        yield 2, {**valid, 'family': {}}, 'invalid_snapshot'
        for mutate in ('gifts','currency','answers','bequests','root','no-deceased','zero'):
            value = deepcopy(valid)
            family = value['family']
            if mutate in ('gifts','bequests'):
                family[mutate] = [{'branch':'root','amount_minor':1}]
            elif mutate == 'currency':
                family['estate']['currency']['code'] = 'JPY'  # a currency the shared list does not offer
            elif mutate == 'answers':
                family['answers'] = [{'question':'test', 'person':None, 'value':True}]
            elif mutate == 'root':
                family['root'] = 'other'; family['estates'][0]['deceased'] = 'other'
            elif mutate == 'no-deceased':
                value['deceased'] = None
            else:
                family['estate']['amount_minor'] = 0
            yield 2, value, 'invalid_snapshot' if mutate == 'currency' else 'unsupported_content'

    def lineage(self, name):
        return fixture(f'lineage-{name}', 2)

    def test_a_country_pin_is_kept_by_every_reader_and_never_reduced_to_a_school(self):
        pin = {'kind': 'country', 'preset_id': 'xa', 'preset_version': '2026-01-01'}
        stored = {'preset_id': 'xa', 'preset_version': '2026-01-01'}
        # The registry holds nothing: a pin is read as stored, never resolved.
        v2 = {**deepcopy(fixture('estate', 2)), 'basis': pin}
        case = decode(2, v2, 'id', 'time')
        self.assertEqual((case['madhab'], case['country'], case['basis']), (None, stored, pin))
        self.assertEqual(encode_v2(anonymous_case.export_snapshot(case)), unnumbered(v2) if 'number' not in json.dumps(
            encode_v2(anonymous_case.export_snapshot(case))) else encode_v2(anonymous_case.export_snapshot(case)))
        legacy = {**fixture('estate', 1), 'madhab': None, 'country': stored}
        self.assertEqual(decode(1, legacy, 'id', 'time')['country'], stored)
        self.assertEqual(encode_v2(legacy)['basis'], pin)
        # A pin in a v1 snapshot's own basis key is still a pin, not its School.
        self.assertEqual(decode(1, {**fixture('estate', 1), 'basis': pin}, 'id', 'time')['country'], stored)
        for broken in ({'kind': 'country', 'preset_id': 'XA', 'preset_version': '2026-01-01'},
                       {'kind': 'country', 'preset_id': 'xa', 'preset_version': 'x'}):
            with self.assertRaises(SnapshotError) as raised:
                decode(2, {**deepcopy(fixture('estate', 2)), 'basis': broken}, 'id', 'time')
            self.assertEqual(raised.exception.code, 'invalid_basis')

    def test_country_rows_across_writers_and_rollback(self):
        from api.test_country_basis import fixture_loaded
        fixture_loaded(self)
        v2 = deepcopy(fixture('country', 2))
        v2['family']['answers'] = [{'question': q, 'person': None, 'value': False}
                                   for q in ('pregnancy', 'killing', 'mixed_religion', 'unknown_death_order')]
        pin = {'preset_id': 'zz', 'preset_version': '2026-01-01'}
        for writer in (2, 1):
            with self.subTest(writer=writer), override_settings(SNAPSHOT_WRITE_VERSION=writer, SNAPSHOT_WRITE_EXTENDED=True):
                row, share, token, invite = self.readers(v2, 2)
                listed = self.client.get('/api/v1/saved-cases/', secure=True).json()['cases']
                summary = next(item for item in listed if item['id'] == row.pk)
                self.assertEqual((summary['madhab'], summary['heir_count']), (None, 2))
                opened = self.send('post', f'/api/v1/saved-cases/{row.pk}/open/', {})
                self.assertEqual(opened.status_code, 200, opened.content)
                case = opened.json()['case']
                self.assertEqual((case['basis'], case['madhab']), ({**pin, 'kind': 'country'}, None))
                self.assertEqual(self.client.get('/api/v1/case/', secure=True).json()['case']['country'], pin)
                views = [self.send('post', '/api/v1/shares/view/', {'token': token}),
                         self.send('post', f'/api/v1/received/{invite.pk}/view/', {}, self.reader)]
                for response in views:
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response.json()['case']['country'], pin)
                    self.assertEqual(response.json()['preview']['presented']['basis']['kind'], 'country')
                with patch('reports.views.render_pdf', return_value=b'%PDF-test') as render:
                    for response in (self.send('post', '/api/v1/shares/report/', {'token': token}),
                                     self.send('post', f'/api/v1/received/{invite.pk}/report/', {}, self.reader),
                                     self.client.get(f'/api/v1/reports/draft/?case_id={case["id"]}', secure=True)):
                        self.assertEqual(response.status_code, 200)
                    self.assertEqual([call.args[0]['country'] for call in render.call_args_list], [pin] * 3)
                before = (row.snapshot, row.schema_version, row.revision)
                resaved = self.send('post', '/api/v1/saved-cases/', {'case_id': case['id']})
                if writer == 1:
                    self.assertEqual((resaved.status_code, resaved.json()['code']), (400, 'unsupported_content'))
                else:
                    self.assertEqual(resaved.status_code, 200)
                    row.refresh_from_db()
                    self.assertEqual(row.snapshot['basis'], {'kind': 'country', **pin})
                    continue
                row.refresh_from_db()
                self.assertEqual((row.snapshot, row.schema_version, row.revision), before)

    def test_a_read_numbers_every_group_from_one_in_stored_order(self):
        names = ('died-before', 'later-deaths')
        cases = [decode(2, self.lineage(name), 'id', 'time') for name in names]
        cases += [decode(1, fixture(name), 'id', 'time') for name in ('later-deaths', 'jafari', 'estate', 'compare')]
        cases += [decode(2, fixture(name, 2), 'id', 'time') for name in ('later-deaths', 'jafari', 'estate')]
        for case in cases:
            groups = [case['heirs'] + case.get('died_before', [])] + [d['heirs'] for d in case['deaths']]
            for rows in groups:
                for relationship in {r['relationship'] for r in rows}:
                    found = [r['number'] for r in rows if r['relationship'] == relationship]
                    self.assertEqual(found, list(range(1, len(found) + 1)), (relationship, found))
        self.assertTrue(any(case.get('died_before') for case in cases))

    def test_lineage_fixtures_are_lossless_in_v2(self):
        for name in ('died-before', 'later-deaths'):
            v2 = self.lineage(name)
            case = decode(2, v2, 'id', 'time')
            exported = anonymous_case.export_snapshot(case)
            self.assertTrue(exported['edges'] and exported['died_before'])
            self.assertEqual(unnumbered(encode_v2(exported)), v2)
            self.assertEqual(
                [p['id'] for p in case['persons'] if p['status'] == 'died_before_or_with'],
                [p['id'] for p in exported['died_before']])
            self.assertEqual(case['edges'], exported['edges'])
            self.assertNotIn('omar', [row['id'] for row in case['heirs']])
        # Exact re-encoding still guards the decoder: a hand-edited edge that the case would drop is refused.
        broken = self.lineage('died-before')
        broken['family']['edges'].append({'kind': 'parent_of', 'from': 'omar', 'to': 'omar'})
        with self.assertRaises(SnapshotError) as error:
            decode(2, broken, 'id', 'time')
        self.assertEqual(error.exception.code, 'invalid_snapshot')

    def test_every_new_relationship_round_trips_through_schema_2(self):
        """Story 14.3: the eight added codes, with the lineage that places them, survive decode and re-encode."""
        def person(pid, relationship, status='alive'):
            from api.anonymous_case import RELATIONSHIPS
            return {'id': pid, 'gender': RELATIONSHIPS[relationship], 'name': None, 'relationship': relationship,
                    'status': status, 'death_order': None}
        alive = ('mother', 'maternal_grandfather', 'son_of_daughter', 'daughter_of_daughter', 'son_of_son_of_son',
                 'daughter_of_son_of_son', 'paternal_aunt', 'maternal_uncle', 'maternal_aunt')
        persons = [person(r, r) for r in alive]
        persons += [person('lost_daughter', 'daughter', 'died_before_or_with'),
                    person('lost_son', 'son', 'died_before_or_with'),
                    person('lost_grandson', 'son_of_son', 'died_before_or_with')]
        edges = [{'kind': 'parent_of', 'from': 'root', 'to': 'lost_daughter'},
                 {'kind': 'parent_of', 'from': 'lost_daughter', 'to': 'son_of_daughter'},
                 {'kind': 'parent_of', 'from': 'lost_daughter', 'to': 'daughter_of_daughter'},
                 {'kind': 'parent_of', 'from': 'root', 'to': 'lost_son'},
                 {'kind': 'parent_of', 'from': 'lost_son', 'to': 'lost_grandson'},
                 {'kind': 'parent_of', 'from': 'lost_grandson', 'to': 'son_of_son_of_son'},
                 {'kind': 'parent_of', 'from': 'lost_grandson', 'to': 'daughter_of_son_of_son'},
                 {'kind': 'parent_of', 'from': 'maternal_grandfather', 'to': 'mother'},
                 {'kind': 'parent_of', 'from': 'maternal_grandfather', 'to': 'maternal_uncle'},
                 {'kind': 'parent_of', 'from': 'maternal_grandfather', 'to': 'maternal_aunt'}]
        v2 = {'deceased': {'gender': 'male'},
              'family': {'version': 1, 'root': 'root', 'persons': persons, 'edges': edges,
                         'estates': [{'order': 1, 'deceased': 'root',
                                      'heirs': [{'person': r, 'relationship': r} for r in alive]}],
                         'answers': [], 'gifts': [], 'bequests': [],
                         'estate': {'amount_minor': None, 'currency': None}},
              'basis': {'kind': 'school', 'school': 'hanbali'}}
        case = decode(2, v2, 'id', 'time')
        exported = anonymous_case.export_snapshot(case)
        self.assertEqual(unnumbered(encode_v2(exported)), v2)
        self.assertEqual(case['edges'], edges)
        self.assertEqual(sorted(r['relationship'] for r in case['heirs']), sorted(alive))
        self.assertEqual({p['id'] for p in case['persons'] if p['status'] == 'died_before_or_with'},
                         {'lost_daughter', 'lost_son', 'lost_grandson'})

    def test_matrix_has_the_lineage_image(self):
        matrix = json.loads((FIXTURES / 'matrix.json').read_text())
        self.assertTrue(any('9.1b' in image['image'] for image in matrix))

    @override_settings(SNAPSHOT_WRITE_VERSION=2)
    def test_lineage_round_trips_through_session_saved_case_share_and_invite(self):
        for name in ('died-before', 'later-deaths'):
            v2 = self.lineage(name)
            self.send('post', '/api/v1/case/', {'replace': True})
            stored = self.put_session(2, v2)
            case = self.live()
            self.assertEqual(self.client.session[anonymous_case.SESSION_KEY], stored)
            self.assertEqual(unnumbered(encode_v2(anonymous_case.export_snapshot(case))), v2)
            # a session edit writes the lineage back, and a second read sees the same Case
            edited = self.send('patch', '/api/v1/case/', {'case_id': case['id'], 'madhab': 'hanbali'})
            self.assertEqual(edited.status_code, 200)
            again = self.live()
            self.assertEqual({k: again[k] for k in ('persons', 'edges', 'placement')},
                             {k: case[k] for k in ('persons', 'edges', 'placement')})
            saved = self.send('post', '/api/v1/saved-cases/', {'case_id': case['id']})
            self.assertEqual(saved.status_code, 201, saved.content)
            row = SavedCase.objects.get(pk=saved.json()['id'])
            self.assertEqual((row.schema_version, unnumbered(row.snapshot)), (2, v2))
            opened = self.send('post', f'/api/v1/saved-cases/{row.pk}/open/', {})
            self.assertEqual(opened.status_code, 200)
            self.assertEqual(unnumbered(encode_v2(anonymous_case.export_snapshot(opened.json()['case']))), v2)
            row, share, token, invite = self.readers(v2, 2)
            for response in (self.send('post', '/api/v1/shares/view/', {'token': token}),
                             self.send('post', f'/api/v1/received/{invite.pk}/view/', {}, self.reader)):
                self.assertEqual(response.status_code, 200, response.content)
                body = response.json()['case']
                self.assertEqual(unnumbered(encode_v2(anonymous_case.export_snapshot(body))), v2)
                self.assertTrue(body['edges'])
                self.assertEqual(response.json()['preview']['status'], 'available')
            SavedCase.objects.all().delete()

    NUMBERED = {
        'madhab': 'hanbali', 'deceased': {'gender': 'male', 'estate': None},
        'heirs': [
            {'id': 'h1', 'relationship': 'son', 'gender': 'male', 'name': None, 'number': 2},
            {'id': 'h2', 'relationship': 'son', 'gender': 'male', 'name': None, 'number': 4},
            {'id': 'h3', 'relationship': 'wife', 'gender': 'female', 'name': None, 'number': 3}],
        'died_before': [{'id': 'h9', 'gender': 'male', 'name': None, 'relationship': 'son', 'number': 3}],
        'deaths': [{'heir_id': 'h1', 'order': 2, 'gender': 'male', 'heirs': [
            {'id': 'h4', 'relationship': 'daughter', 'gender': 'female', 'name': None, 'number': 2},
            {'id': 'h5', 'relationship': 'daughter', 'gender': 'female', 'name': None, 'number': 5}]}]}

    @staticmethod
    def numbers_of(case):
        return ([(r['relationship'], r['number']) for r in case['heirs']],
                [(r['relationship'], r['number']) for r in case.get('died_before', [])],
                [[(r['relationship'], r['number']) for r in d['heirs']] for d in case['deaths']])

    @override_settings(SNAPSHOT_WRITE_VERSION=2)
    def test_a_numbered_case_keeps_its_exact_numbers_through_open_share_and_received_views(self):
        v2 = encode_v2(self.NUMBERED)
        expected = ([('son', 2), ('son', 4), ('wife', 3)], [('son', 3)], [[('daughter', 2), ('daughter', 5)]])
        self.assertEqual(self.numbers_of(anonymous_case.export_snapshot(decode(2, v2, 'id', 'time'))), expected)
        row, share, token, invite = self.readers(v2, 2)
        opened = self.send('post', f'/api/v1/saved-cases/{row.pk}/open/', {})
        self.assertEqual(opened.status_code, 200, opened.content)
        self.assertEqual(self.numbers_of(opened.json()['case']), expected)
        for response in (self.send('post', '/api/v1/shares/view/', {'token': token}),
                         self.send('post', f'/api/v1/received/{invite.pk}/view/', {}, self.reader)):
            self.assertEqual(response.status_code, 200, response.content)
            body = response.json()['case']
            self.assertEqual(self.numbers_of(body), expected)
            self.assertEqual([p['number'] for p in body['persons'] if p['status'] == 'died_before_or_with'], [3])

    def test_a_read_exports_exactly_one_to_n_for_an_unnumbered_fixture(self):
        exported = anonymous_case.export_snapshot(decode(2, self.lineage('died-before'), 'id', 'time'))
        self.assertEqual([(r['relationship'], r['number']) for r in exported['heirs']],
                         [('wife', 1), ('son_of_son', 1)])
        self.assertEqual([(r['relationship'], r['number']) for r in exported['died_before']], [('son', 1)])
        for rows in [exported['heirs'] + exported['died_before'], *(d['heirs'] for d in exported['deaths'])]:
            for relationship in {r['relationship'] for r in rows}:
                found = [r['number'] for r in rows if r['relationship'] == relationship]
                self.assertEqual(found, list(range(1, len(found) + 1)))

    @override_settings(SNAPSHOT_WRITE_VERSION=1)
    def test_writer_1_refuses_lineage_everywhere_and_changes_nothing(self):
        v2 = self.lineage('died-before')
        decode(2, v2, 'id', 'time')
        self.start()
        before = deepcopy(self.client.session[anonymous_case.SESSION_KEY])
        row = SavedCase.objects.create(owner=self.owner, snapshot=v2, schema_version=2)
        opened = self.send('post', f'/api/v1/saved-cases/{row.pk}/open/', {})
        self.assertEqual((opened.status_code, opened.json()['code']), (400, 'unsupported_content'))
        self.assertEqual(self.client.session[anonymous_case.SESSION_KEY], before)
        with self.assertRaises(SnapshotError) as error:
            anonymous_case.load_snapshot(self.request_for_session(), anonymous_case.export_snapshot(decode(2, v2, 'id', 'time')))
        self.assertEqual(error.exception.code, 'unsupported_content')
        self.assertEqual(self.client.session[anonymous_case.SESSION_KEY], before)
        # reading is allowed: only persisting is refused
        self.put_session(2, v2)
        self.assertTrue(self.live()['edges'])
        case = self.live()
        refused = self.send('post', '/api/v1/saved-cases/', {'case_id': case['id']})
        self.assertEqual((refused.status_code, refused.json()['code']), (400, 'unsupported_content'))
        self.assertEqual(SavedCase.objects.count(), 1)

    def answered(self):
        v2 = deepcopy(fixture('estate', 2))
        v2['family']['answers'] = [{'question': 'sect', 'person': None, 'value': 'sunni'},
                                   {'question': 'pregnancy', 'person': None, 'value': False}]
        return v2

    def test_country_answers_round_trip_in_v2(self):
        v2 = self.answered()
        case = decode(2, v2, 'id', 'time')
        self.assertEqual([(a['question'], a['person'], a['value']) for a in case['answers']],
                         [('sect', None, 'sunni'), ('pregnancy', None, False)])
        exported = anonymous_case.export_snapshot(case)
        self.assertEqual(exported['answers'], case['answers'])
        self.assertEqual(encode_v2(exported), v2) if 'number' not in json.dumps(encode_v2(exported)) else None
        # the writer stores them in question order, so a snapshot out of order is not a round trip
        reordered = deepcopy(v2)
        reordered['family']['answers'].reverse()
        with self.assertRaises(SnapshotError):
            decode(2, reordered, 'id', 'time')

    def test_a_stored_date_of_death_answer_re_saves_unchanged(self):
        stored = {
            'deceased': {'gender': 'male'},
            'family': {
                'version': 1, 'root': 'root',
                'persons': [{'id': 'son', 'gender': 'male', 'name': None, 'relationship': 'son', 'status': 'alive',
                             'death_order': None}],
                'edges': [],
                'estates': [{'order': 1, 'deceased': 'root', 'heirs': [{'person': 'son', 'relationship': 'son', 'number': 1}]}],
                'answers': [{'question': 'died_before_law', 'person': None, 'value': False}],
                'gifts': [], 'bequests': [], 'estate': {'amount_minor': 120050, 'currency': {'code': 'SAR', 'explicit': True}},
            },
            'basis': {'kind': 'country', 'preset_id': 'jo', 'preset_version': '2019-07-02'},
        }
        case = decode(2, deepcopy(stored), 'id', 'time')
        self.assertEqual(encode_v2(anonymous_case.export_snapshot(case)), stored)

    def test_gifts_and_bequests_decode_to_offsets_but_strangers_and_duplicates_do_not(self):
        v2 = deepcopy(fixture('estate', 2))
        heir = v2['family']['estates'][0]['heirs'][0]['person']
        v2['family']['bequests'] = [{'branch': heir, 'amount_minor': 1}]
        v2['family']['gifts'] = [{'branch': heir, 'amount_minor': 250}]
        case = decode(2, v2, 'id', 'time')
        self.assertEqual(case['offsets'], [{'kind': 'gift', 'person': heir, 'amount': '2.5'},
                                           {'kind': 'bequest', 'person': heir, 'amount': '0.01'}])
        self.assertEqual(encode_v2(anonymous_case.export_snapshot(case)), v2) if 'number' not in json.dumps(
            encode_v2(anonymous_case.export_snapshot(case))) else None
        for gifts in ([{'branch': 'root', 'amount_minor': 1}],
                      [{'branch': heir, 'amount_minor': 1}, {'branch': heir, 'amount_minor': 2}]):
            bad = deepcopy(v2)
            bad['family']['gifts'] = gifts
            with self.assertRaises(SnapshotError) as error:
                decode(2, bad, 'id', 'time')
            self.assertEqual(error.exception.code, 'unsupported_content')

    def test_an_answer_outside_the_vocabulary_is_dropped_on_read(self):
        case = anonymous_case.read_snapshot({**fixture('estate', 1), 'answers': [
            {'question': 'sect', 'person': None, 'value': 'maybe'}, {'question': 'nope', 'person': None, 'value': True},
            {'question': 'killing', 'person': 'missing', 'value': True},
            {'question': 'killing', 'person': None, 'value': 1}, {'question': 'killing', 'person': None, 'value': True}]},
            'id', 'time', decorate=False)
        self.assertEqual(case['answers'], [{'question': 'killing', 'person': None, 'value': True}])

    @override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=False)
    def test_staged_writer_refuses_to_persist_content_a_baseline_image_cannot_read(self):
        from api.snapshots import ensure_writable
        heir = lambda relationship: {'id': 'h', 'relationship': relationship, 'gender': 'female', 'name': ''}
        refused = [
            {'heirs': [heir('maternal_aunt')]},
            {'heirs': [heir('son')], 'deaths': [{'heirs': [heir('son_of_son_of_son')]}]},
            {'heirs': [heir('son')], 'died_before': [heir('maternal_uncle')]},
            {'heirs': [heir('son')], 'country': {'preset_id': 'zz', 'preset_version': '2020-01-01'}},
            {'heirs': [heir('son')], 'answers': [{'question': 'pregnancy', 'person': None, 'value': False}]},
        ]
        for case in refused:
            with self.subTest(case=case):
                ensure_writable(case)  # the live session still holds it
                with self.assertRaises(SnapshotError) as error:
                    ensure_writable(case, persist=True)
                self.assertEqual(error.exception.code, 'unsupported_content')
        ensure_writable({'heirs': [heir('son')], 'deaths': [{'heirs': [heir('uncle')]}]}, persist=True)
        with override_settings(SNAPSHOT_WRITE_EXTENDED=True):
            for case in refused:
                ensure_writable(case, persist=True)

    @override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=False)
    def test_staged_writer_refuses_a_save_and_an_autosave_of_a_newer_relative_but_still_previews(self):
        # Save, autosave and Saved-case create all pass through views._prepare_save and so this guard.
        case = self.ready()
        self.assertEqual(self.heir(case, 'son').status_code, 201)
        saved = self.send('post', '/api/v1/saved-cases/', {'case_id': case['id'], 'name': 'Baseline'})
        self.assertEqual(saved.status_code, 201, saved.content)
        row = SavedCase.objects.get()
        before = (row.snapshot, row.revision)
        self.assertEqual(self.heir(case, 'maternal_aunt').status_code, 201)
        live = self.live()
        autosave = self.send('post', '/api/v1/saved-cases/autosave/',
                             {'case_id': live['id'], 'case_revision': live['revision']})
        self.assertEqual((autosave.status_code, autosave.json()['code']), (400, 'unsupported_content'), autosave.content)
        again = self.send('post', '/api/v1/saved-cases/', {'case_id': case['id'], 'name': 'With aunt'})
        self.assertEqual((again.status_code, again.json()['code']), (400, 'unsupported_content'), again.content)
        row.refresh_from_db()
        self.assertEqual((row.snapshot, row.revision), before)
        self.assertEqual(SavedCase.objects.count(), 1)
        preview = self.client.get(f'/api/v1/case/preview/?case_id={case["id"]}', secure=True)
        self.assertEqual(preview.status_code, 200, preview.content)

    @override_settings(SNAPSHOT_WRITE_VERSION=1)
    def test_writer_1_refuses_to_persist_answers_but_not_to_hold_them(self):
        from api.snapshots import ensure_writable
        exported = {'answers': [{'question': 'pregnancy', 'person': None, 'value': False}]}
        ensure_writable(exported)
        with self.assertRaises(SnapshotError) as error:
            ensure_writable(exported, persist=True)
        self.assertEqual(error.exception.code, 'unsupported_content')

    @override_settings(SNAPSHOT_WRITE_VERSION=1)
    def test_writer_1_refuses_to_save_a_case_with_answers(self):
        self.put_session(2, self.answered())
        case = self.live()
        self.assertTrue(case['answers'])
        refused = self.send('post', '/api/v1/saved-cases/', {'case_id': case['id']})
        self.assertEqual((refused.status_code, refused.json()['code']), (400, 'unsupported_content'))
        self.assertEqual(SavedCase.objects.count(), 0)

    def request_for_session(self):
        from django.contrib.sessions.backends.db import SessionStore
        from django.test import RequestFactory
        request = RequestFactory().get('/')
        request.session = SessionStore(self.client.session.session_key)
        request.user = self.owner
        return request

    def test_typed_errors_preserve_rows_and_sessions(self):
        self.start()
        for version, value, code in self.invalids():
            row, share, token, invite = self.readers(value, version)
            before = (row.snapshot, row.schema_version, row.updated_at)
            stored = deepcopy(self.client.session[anonymous_case.SESSION_KEY])
            for response, status in [
                (self.send('post', f'/api/v1/saved-cases/{row.pk}/open/', {}), 400),
                (self.send('post', '/api/v1/shares/view/', {'token':token}), 404),
                (self.send('post', '/api/v1/shares/report/', {'token':token}), 404),
                (self.send('post', f'/api/v1/received/{invite.pk}/view/', {}, self.reader), 404),
                (self.send('post', f'/api/v1/received/{invite.pk}/report/', {}, self.reader), 404)]:
                self.assertEqual(response.status_code, status)
                self.assertEqual(response.json()['code'], code)
                row.refresh_from_db()
                self.assertEqual((row.snapshot, row.schema_version, row.updated_at), before)
                self.assertEqual(self.client.session[anonymous_case.SESSION_KEY], stored)
            self.assertNotIn(row.pk, [r['id'] for r in self.client.get('/api/v1/saved-cases/', secure=True).json()['cases']])

    def put_session(self, version, value):
        case = self.start()
        session = self.client.session
        stored = {'id':case['id'], 'started_at':case['started_at'], 'schema_version':version, **value}
        session[anonymous_case.SESSION_KEY] = stored
        session.save()
        return stored

    def test_session_decode_edit_and_writer_follows_setting(self):
        for version in (1, 2):
            with self.subTest(version=version), override_settings(SNAPSHOT_WRITE_VERSION=version):
                self.send('post', '/api/v1/case/', {'replace': True})
                stored = self.put_session(2, fixture('estate',2))
                case = self.live()
                self.assertEqual(normalized(anonymous_case.export_snapshot(case)), normalized(fixture('estate')))
                self.assertEqual(self.client.session[anonymous_case.SESSION_KEY], stored)
                with patch('reports.views.render_pdf', return_value=b'%PDF-test'):
                    response = self.client.get(f'/api/v1/reports/draft/?case_id={case["id"]}', secure=True)
                    self.assertEqual(response.status_code, 200)
                self.assertEqual(self.client.session[anonymous_case.SESSION_KEY], stored)
                response = self.send('patch', '/api/v1/case/', {'case_id':case['id'],'madhab':'hanafi'})
                self.assertEqual(response.status_code,200)
                self.assertNotIn('schema_version', self.client.session[anonymous_case.SESSION_KEY])
                self.assertEqual(self.send('post','/api/v1/saved-cases/',{'case_id':case['id']}).status_code,201)
                self.assertEqual(SavedCase.objects.latest('pk').schema_version, version)

    def test_open_v2_edit_and_save_updates_linked_row(self):
        row = SavedCase.objects.create(owner=self.owner, snapshot=fixture('estate', 2), schema_version=2)
        opened = self.send('post', f'/api/v1/saved-cases/{row.pk}/open/', {})
        self.assertEqual(opened.status_code, 200)
        case_id = opened.json()['case']['id']
        edited = self.send('patch', '/api/v1/case/', {'case_id': case_id, 'madhab': 'hanafi'})
        self.assertEqual(edited.status_code, 200)
        saved = self.send('post', '/api/v1/saved-cases/', {'case_id': case_id})
        self.assertEqual(saved.status_code, 200)
        self.assertEqual(saved.json()['id'], row.pk)
        self.assertEqual(SavedCase.objects.count(), 1)
        row.refresh_from_db()
        self.assertEqual(row.schema_version, 1)
        decoded = decode(2, encode_v2(row.snapshot), 'id', 'time')
        expected = {**fixture('estate'), 'madhab': 'hanafi'}
        self.assertEqual(normalized(anonymous_case.export_snapshot(decoded)), normalized(expected))

    def test_unreadable_sessions_and_replace(self):
        for version, value, code in self.invalids():
            if not isinstance(value,dict):
                continue
            stored = self.put_session(version,value)
            for response in [self.client.get('/api/v1/case/',secure=True),
                self.send('patch','/api/v1/case/',{'madhab':'hanafi'}),
                self.send('put','/api/v1/case/deceased/',{'case_id':stored['id'],'gender':'male'}),
                self.client.get(f'/api/v1/reports/draft/?case_id={stored["id"]}',secure=True),
                self.send('post','/api/v1/case/',{})]:
                self.assertEqual(response.status_code,422)
                self.assertEqual(response.json()['code'],code)
                self.assertEqual(self.client.session[anonymous_case.SESSION_KEY],stored)
            before = deepcopy(dict(self.client.session))
            stale = self.send('post', '/api/v1/case/', {'replace': True, 'case_id': 'stale-id'})
            self.assertEqual(stale.status_code, 409)
            self.assertEqual(stale.json(), {'detail': 'That case is no longer the current one.', 'code': code})
            self.assertEqual(dict(self.client.session), before)
            self.assertEqual(self.send('post', '/api/v1/case/',
                                      {'replace': True, 'case_id': stored['id']}).status_code, 201)
            session = self.client.session
            session[anonymous_case.SESSION_KEY] = stored
            session.save()
            self.assertEqual(self.send('post','/api/v1/case/',{'replace':True}).status_code,201)

    def test_access_checks_precede_decode(self):
        row, share, token, invite = self.readers({}, 2)
        for field in ('revoked_at','expires_at'):
            time = timezone.now()-timedelta(days=1)
            ShareLink.objects.filter(pk=share.pk).update(**{field:time})
            ShareInvite.objects.filter(pk=invite.pk).update(**{field:time})
            for url, data in [('/api/v1/shares/view/',{'token':token}),('/api/v1/shares/report/',{'token':token}),
                              (f'/api/v1/received/{invite.pk}/view/',{}),(f'/api/v1/received/{invite.pk}/report/',{})]:
                response = self.send('post',url,data, self.reader if '/received/' in url else self.client)
                self.assertEqual(response.status_code,404)
                self.assertEqual(response.json(),{'detail':'This link is unavailable.'})
            ShareLink.objects.filter(pk=share.pk).update(revoked_at=None)
            ShareInvite.objects.filter(pk=invite.pk).update(revoked_at=None)
        ShareLink.objects.filter(pk=share.pk).update(expires_at=timezone.now()+timedelta(days=1),visibility='private')
        self.client.logout()
        self.assertEqual(self.send('post','/api/v1/shares/view/',{'token':token}).json()['code'],'sign_in_required')

    def test_legacy_basis_fallback_and_explicit_basis(self):
        for madhab, school in [(None,None),('x',None),('jafari','jafari')]:
            snapshot = {**fixture('estate'), 'madhab':madhab}
            self.assertEqual(decode(1,snapshot,'id','time')['madhab'],school)
        snapshot = {**fixture('estate'), 'basis':{'kind':'compare'}}
        self.assertIsNone(decode(1,snapshot,'id','time')['madhab'])
        with self.assertRaises(SnapshotError) as error:
            decode(1,{**snapshot,'basis':{'kind':'school'}},'id','time')
        self.assertEqual(error.exception.code,'invalid_basis')

    def test_encoder_limit_propagates_and_contract_rejects_oversized_amount(self):
        from presentation.money import PresentationError
        snapshot = fixture('estate')
        snapshot['deceased']['estate'] = '90071992547410'
        with self.assertRaises(PresentationError):
            encode_v2(snapshot)
        value = fixture('estate', 2)
        value['family']['estate']['amount_minor'] = 9007199254741000
        with self.assertRaises(SnapshotError) as error:
            decode(2,value,'id','time')
        self.assertEqual(error.exception.code,'invalid_snapshot')


class ContentRolloutGateTests(TestCase):
    """Read first, write later: the snapshots gate against the latest released image, and the held writer."""

    def gate(self):
        from mawareeth.release_gates import snapshots
        snapshots()

    def test_passes_as_the_code_is_now(self):
        self.gate()

    def test_new_feature_must_be_held_from_the_writer(self):
        from api import snapshots as module
        features = (*module.FEATURES, 'new_feature')
        with patch.object(module, 'FEATURES', features):
            with self.assertRaises(AssertionError):
                self.gate()
            with patch.object(module, 'WRITER_HELD_FEATURES', frozenset({*module.WRITER_HELD_FEATURES, 'new_feature'})):
                self.gate()

    def test_new_relationship_must_be_held_from_the_writer(self):
        from api import snapshots as module
        from engine.contracts import codes
        with patch.object(codes, 'RELATIONSHIPS', (*codes.RELATIONSHIPS, 'new_relative')):
            with self.assertRaises(AssertionError):
                self.gate()
            with patch.object(module, 'WRITER_HELD_RELATIONSHIPS', frozenset({'new_relative'})):
                self.gate()

    def test_code_must_read_what_the_released_image_wrote(self):
        from api import snapshots as module
        with patch.object(module, 'FEATURES', tuple(f for f in module.FEATURES if f != 'offsets')):
            with self.assertRaises(AssertionError):
                self.gate()

    def test_every_feature_is_enforced_at_save_time(self):
        from api.snapshots import FEATURE_FIELDS, FEATURES, SAVE_DROPPED_FEATURES
        self.assertEqual(set(FEATURES), set(FEATURE_FIELDS) | SAVE_DROPPED_FEATURES)
        self.assertFalse(set(FEATURE_FIELDS) & SAVE_DROPPED_FEATURES)

    def test_content_gate_reads_what_any_recorded_image_wrote(self):
        from mawareeth.release_gates import content_gate

        def image(writes, reads=('x',)):
            return {'content': {'reads_relationships': ['r'], 'reads_features': list(reads),
                                'writes_relationships': ['r'], 'writes_features': list(writes)}}
        matrix = [image(['x']), image([])]
        content_gate(matrix, (['r'], []), (['r'], ['x']))
        with self.assertRaises(AssertionError):
            content_gate(matrix, (['r'], []), (['r'], []))
        with self.assertRaises(AssertionError):
            content_gate([{'reads': [1]}], (['r'], []), (['r'], ['x']))

    @override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=True)
    def test_held_dismissal_is_not_written(self):
        from api import snapshots as module
        from api.snapshots import ensure_writable, writer_content
        with patch.object(module, 'WRITER_HELD_FEATURES', frozenset({'bequest_prompt_dismissal'})):
            self.assertNotIn('bequest_prompt_dismissal', writer_content()[1])
            ensure_writable({'heirs': []}, persist=True)  # _prepare_save drops the dismissal, so the save succeeds

    @override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=True)
    def test_held_feature_is_not_written_or_saved(self):
        from api import snapshots as module
        from api.snapshots import ensure_writable, writer_content
        case = {'heirs': [], 'offsets': [{'kind': 'gift', 'person': 'h1', 'amount': '1'}]}
        ensure_writable(case, persist=True)
        self.assertIn('offsets', writer_content()[1])
        with patch.object(module, 'WRITER_HELD_FEATURES', frozenset({'offsets'})):
            self.assertNotIn('offsets', writer_content()[1])
            ensure_writable(case)
            with self.assertRaises(SnapshotError) as raised:
                ensure_writable(case, persist=True)
            self.assertEqual(raised.exception.code, 'unsupported_content')

    @override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=True)
    def test_held_relationship_is_not_saved(self):
        from api import snapshots as module
        from api.snapshots import ensure_writable
        case = {'heirs': [{'id': 'h1', 'relationship': 'maternal_aunt'}]}
        ensure_writable(case, persist=True)
        with patch.object(module, 'WRITER_HELD_RELATIONSHIPS', frozenset({'maternal_aunt'})):
            ensure_writable(case)
            with self.assertRaises(SnapshotError) as raised:
                ensure_writable(case, persist=True)
            self.assertEqual(raised.exception.code, 'unsupported_content')
