"""Story 15.2: the gifts and voluntary bequests a bequest-enabled Country version asks for.

The fixture is `zy@2026-01-01` (unchecked, synthetic bequest rules), loaded only with PRESETS_ALLOW_UNCHECKED."""
from dataclasses import replace
from fractions import Fraction
from unittest.mock import patch

from django.test import override_settings

import i18n
from api import anonymous_case
from api.snapshots import SnapshotError, decode, encode_v2, ensure_writable
from api.test_country_basis import CASE_URL, CountryBase, SAVED_URL
from api.tests import HEIRS_URL
from engine import contracts as c
from presets import registry
from presentation.formatting import formatter

RESTORE_URL = '/api/v1/case/restore/'

ZY = {'kind': 'country', 'preset_id': 'zy', 'preset_version': '2026-01-01'}
ZZ = {'kind': 'country', 'preset_id': 'zz', 'preset_version': '2026-01-01'}
FIVE = [('gift', 'S'), ('gift', 'G'), ('bequest', 'G'), ('gift', 'H'), ('bequest', 'H')]


@override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=True)
class OffsetBase(CountryBase):
    def lineage(self):
        """A son X; a son S who died before the Deceased, with a grandson G and a granddaughter H. Pinned to zy."""
        case = self.ready()
        self.assertEqual(self.heir(case, 'son').status_code, 201)
        self.assertEqual(self.heir(case, 'son').status_code, 201)
        heirs = self.live()['heirs']
        self.s = heirs[1]['id']
        edit = self.send('put', f'{HEIRS_URL}{self.s}/', {
            'case_id': case['id'], 'relationship': 'son', 'status': 'died_before_or_with'})
        self.assertEqual(edit.status_code, 200, edit.content)
        grandson = self.heir(self.live(), 'son_of_son', anchor=self.s)
        self.assertEqual(grandson.status_code, 201, grandson.content)
        granddaughter = self.heir(self.live(), 'daughter_of_son', anchor=self.s)
        self.assertEqual(granddaughter.status_code, 201, granddaughter.content)
        live = self.live()
        self.g = next(h['id'] for h in live['heirs'] if h['relationship'] == 'son_of_son')
        self.h = next(h['id'] for h in live['heirs'] if h['relationship'] == 'daughter_of_son')
        self.answer_all(live)
        self.assertEqual(self.basis(live, ZY).status_code, 200)
        return self.live()

    def who(self):
        return {'S': self.s, 'G': self.g, 'H': self.h}

    def offset(self, case, kind, person, amount, **extra):
        person = self.who().get(person, person)
        return self.send('patch', CASE_URL, {'case_id': case['id'],
                                             'offset': {'kind': kind, 'person': person, 'amount': amount}, **extra})

    def all_none(self, case):
        for kind, person in FIVE:
            self.assertEqual(self.offset(case, kind, person, '0').status_code, 200)

    def body(self, case=None):
        return self.client.get(f'/api/v1/case/preview/?case_id={(case or self.live())["id"]}', secure=True,
                               headers={'Accept-Language': 'en'}).json()


class OffsetPreviewTests(OffsetBase):
    def test_unknown_offsets_are_requested_and_no_shares_are_given(self):
        case = self.lineage()
        body = self.body(case)
        self.assertEqual((body['status'], body['reason']), ('unavailable', 'facts_required'))
        offsets = body['country_offsets']
        leaves = sorted((self.g, self.h))  # the root first, then each leaf by id: its gift, then its bequest
        self.assertEqual([(i['kind'], i['person']) for i in offsets['items']],
                         [('gift', self.s)] + [(k, leaf) for leaf in leaves for k in ('gift', 'bequest')])
        self.assertTrue(all(i['amount'] is None for i in offsets['items']))
        self.assertFalse(offsets['estate_required'])

    def test_every_none_completes_the_shares_without_an_estate(self):
        case = self.lineage()
        self.all_none(case)
        body = self.body()
        self.assertEqual(body['status'], 'available', body)
        self.assertTrue(all(i['amount'] == '0' for i in body['country_offsets']['items']))

    def test_a_nonzero_gift_needs_the_estate(self):
        case = self.lineage()
        self.all_none(case)
        self.assertEqual(self.offset(self.live(), 'gift', 'G', '100').status_code, 200)
        body = self.body()
        self.assertEqual((body['status'], body['reason']), ('unavailable', 'facts_required'))
        self.assertTrue(body['country_offsets']['estate_required'])
        self.assertEqual(self.deceased(self.live(), estate='900').status_code, 200)
        body = self.body()
        self.assertEqual(body['status'], 'available', body)
        self.assertFalse(body['country_offsets']['estate_required'])


class PositiveOffsetTests(OffsetBase):
    def test_a_positive_gift_changes_the_served_recipient_allocation(self):
        case = self.lineage()
        self.all_none(case)
        self.assertEqual(self.deceased(self.live(), estate='900').status_code, 200)
        zero = self.body()
        self.assertEqual(zero['status'], 'available', zero)
        self.assertEqual(self.offset(self.live(), 'gift', 'G', '100').status_code, 200)
        gifted = self.body()
        self.assertEqual(gifted['status'], 'available', gifted)

        rows_zero, rows_gift = zero['presented']['rows'], gifted['presented']['rows']
        self.assertNotEqual(rows_zero, rows_gift)
        by = lambda rows: {r['person']: r for r in rows}
        g_zero, g_gift = by(rows_zero)[self.g], by(rows_gift)[self.g]
        self.assertEqual((g_zero['share']['fraction']['numerator'], g_zero['share']['fraction']['denominator'], g_zero['amount']['amount_minor']), (2, 9, 20000))
        self.assertEqual((g_gift['share']['fraction']['numerator'], g_gift['share']['fraction']['denominator'], g_gift['amount']['amount_minor']), (1, 9, 10000))
        # H's entitlement (100) has no gift against it, so her share is untouched.
        self.assertEqual(by(rows_zero)[self.h]['share'], by(rows_gift)[self.h]['share'])


    def test_unsafe_exact_amounts_are_rounded_and_served_safely(self):
        case = self.lineage()
        self.all_none(case)
        self.assertEqual(self.deceased(self.live(), estate='900000.01').status_code, 200)
        self.assertEqual(self.offset(self.live(), 'gift', 'G', '0.01').status_code, 200)
        self.assertEqual(self.offset(self.live(), 'bequest', 'G', '400000.01').status_code, 200)
        self.assertEqual(self.offset(self.live(), 'bequest', 'H', '200000.02').status_code, 200)
        body = self.body()
        self.assertEqual(body['status'], 'available', body)
        presented = c.parse_presented_result(body['presented'])
        steps = presented.bequest['steps']
        unit = formatter('en').fraction(Fraction(1, 10000))
        expected = i18n.term('bequest.step.offsets_rounded', 'en').format(unit=unit)
        self.assertTrue(any(s['key'] == 'offset' and s['text'] == expected for s in steps), steps)

        def walk(node):
            if isinstance(node, dict):
                if set(node) == {'numerator', 'denominator'}:
                    self.assertLessEqual(abs(node['numerator']), 2 ** 53 - 1)
                    self.assertLessEqual(abs(node['denominator']), 2 ** 53 - 1)
                for value in node.values():
                    walk(value)
            elif isinstance(node, list):
                for value in node:
                    walk(value)
        walk(body)


class SchoolIsolationTests(OffsetBase):
    @staticmethod
    def school_part(body):
        """The School's own answer: the Obligatory-bequest prompt (and its notice) may follow the stored offsets,
        because a law that offsets cover has no bequest to offer (Story 15.6)."""
        body = {k: v for k, v in body.items() if k != 'bequest_prompt'}
        body['presented'] = {**body['presented'], 'notices': [
            n for n in body['presented']['notices'] if n['code'] != 'obligatory_bequest_prompt']}
        return body

    def test_offsets_do_not_change_a_school_preview_and_come_back_with_the_pin(self):
        case = self.lineage()
        self.all_none(case)
        self.assertEqual(self.offset(self.live(), 'gift', 'G', '100').status_code, 200)
        for basis in ({'kind': 'school', 'school': 'hanafi'}, {'kind': 'compare'}):
            self.assertEqual(self.basis(self.live(), basis).status_code, 200)
            with_offsets = self.school_part(self.body())
            self.assertEqual(len(self.live()['offsets']), 5)
            stripped = self.live()
            self.plant(offsets=[])
            self.assertEqual(self.school_part(self.body()), with_offsets)
            self.plant(offsets=stripped['offsets'])
        self.assertEqual(self.basis(self.live(), ZY).status_code, 200)
        self.assertEqual(len(self.live()['offsets']), 5)
        self.assertEqual(next(i for i in self.body()['country_offsets']['items'] if i['kind'] == 'gift'
                              and i['person'] == self.g)['amount'], '100')

    def test_a_version_that_asks_nothing_receives_none(self):
        case = self.lineage()
        self.all_none(case)
        self.assertEqual(self.basis(self.live(), ZZ).status_code, 200)
        body = self.body()
        self.assertNotIn('country_offsets', body)
        self.assertNotEqual(body['status'], 'unavailable', body)  # no invalid_family from stored offsets
        self.assertEqual(len(self.live()['offsets']), 5)


class RefusedFamilyTests(OffsetBase):
    def test_a_family_refused_whatever_the_amounts_are_is_asked_for_none(self):
        self.lineage()
        self.assertIn('country_offsets', self.body())
        with patch('api.preview._impossible', return_value=True):
            self.assertNotIn('country_offsets', self.body())
        with patch('api.preview._country_preview', return_value={'status': 'unavailable',
                                                                 'reason': 'manasikhat_unsupported'}):
            self.assertNotIn('country_offsets', self.body())

    def test_a_refusal_the_amounts_can_cure_still_asks(self):
        self.lineage()
        body = self.body()
        self.assertEqual((body['status'], body['reason']), ('unavailable', 'facts_required'))
        self.assertIn('country_offsets', body)


class SetOffsetTests(OffsetBase):
    def test_stores_a_canonical_amount_and_bumps_the_revision_once(self):
        case = self.lineage()
        before = self.live()['revision']
        response = self.offset(case, 'gift', 'G', '1,250.5')
        self.assertEqual(response.status_code, 200, response.content)
        stored = response.json()['case']
        self.assertEqual(stored['revision'], before + 1)
        self.assertEqual(stored['offsets'], [{'kind': 'gift', 'person': self.g, 'amount': '1250.5'}])
        self.assertEqual(self.offset(self.live(), 'gift', 'G', '007.50').json()['case']['offsets'][0]['amount'], '7.5')

    def test_a_null_amount_clears_and_entries_are_sorted(self):
        case = self.lineage()
        self.offset(case, 'bequest', 'H', '5')
        self.offset(self.live(), 'gift', 'H', '4')
        self.offset(self.live(), 'bequest', 'G', '3')
        self.offset(self.live(), 'gift', 'G', '2')
        order = [(o['person'], o['kind']) for o in self.live()['offsets']]
        self.assertEqual(order, sorted(order, key=lambda t: (t[0], ('gift', 'bequest').index(t[1]))))
        self.assertEqual(len(order), 4)
        cleared = self.offset(self.live(), 'gift', 'G', None)
        self.assertEqual(cleared.status_code, 200)
        self.assertEqual(len(cleared.json()['case']['offsets']), 3)
        for kind, person in (('gift', 'H'), ('bequest', 'G'), ('bequest', 'H')):
            last = self.offset(self.live(), kind, person, None)
        self.assertNotIn('offsets', last.json()['case'])

    def test_bad_input_is_refused_and_nothing_is_written(self):
        case = self.lineage()
        before = (self.stored(), self.live()['revision'])
        for kind, person, amount, errors in (
                ('gift', 'G', '-5', {'amount': 'invalid'}), ('gift', 'G', '1.234', {'amount': 'currency_precision'}),
                ('gift', 'G', '1' * 16, {'amount': 'too_large'}), ('gift', 'G', 'abc', {'amount': 'invalid'}),
                ('gift', 'G', '', {'amount': 'invalid'}), ('gift', 'G', 5, {'amount': 'invalid'}),
                ('loan', 'G', '5', {'kind': 'invalid'}), ('gift', 'X', '5', {'person': 'invalid'}),
                ('bequest', 'S', '5', {'person': 'invalid'}), ('gift', 'root', '5', {'person': 'invalid'})):
            with self.subTest(kind=kind, person=person, amount=amount):
                response = self.offset(self.live(), kind, person, amount)
                self.assertEqual(response.status_code, 400, response.content)
                self.assertEqual(response.json()['errors'], errors)
                self.assertEqual((self.stored(), self.live()['revision']), before)

    def test_a_stale_revision_gives_the_live_case(self):
        case = self.lineage()
        revision = self.live()['revision']
        self.assertEqual(self.offset(case, 'gift', 'G', '5').status_code, 200)
        stale = self.offset(case, 'gift', 'H', '5', expected_revision=revision)
        self.assertEqual(stale.status_code, 409)
        self.assertEqual(stale.json()['case']['revision'], revision + 1)
        self.assertEqual(len(self.live()['offsets']), 1)

    def test_no_pin_or_a_school_refuses_the_person(self):
        case = self.lineage()
        self.assertEqual(self.basis(self.live(), {'kind': 'school', 'school': 'hanafi'}).status_code, 200)
        response = self.offset(self.live(), 'gift', 'G', '5')
        self.assertEqual((response.status_code, response.json()['errors']), (400, {'person': 'invalid'}))
        self.assertEqual(self.basis(self.live(), ZZ).status_code, 200)
        response = self.offset(self.live(), 'gift', 'G', '5')
        self.assertEqual((response.status_code, response.json()['errors']), (400, {'person': 'invalid'}))

    def test_an_offset_cannot_travel_with_another_command(self):
        case = self.lineage()
        before = self.stored()
        for extra in ({'answer': {'question': 'pregnancy', 'person': None, 'value': True}},
                      {'basis': {'kind': 'compare'}}, {'madhab': 'hanafi'}):
            response = self.offset(case, 'gift', 'G', '5', **extra)
            self.assertEqual(response.status_code, 400, response.content)
        self.assertEqual(self.stored(), before)

    def test_a_malformed_offset_body_is_refused(self):
        case = self.lineage()
        for body in ('x', {'kind': 'gift'}, {'kind': 'gift', 'person': self.g, 'amount': '1', 'extra': 1}):
            response = self.send('patch', CASE_URL, {'case_id': case['id'], 'offset': body})
            self.assertEqual(response.status_code, 400, response.content)
            self.assertEqual(response.json()['errors'], {'offset': 'invalid'})

    def test_a_stored_entry_nobody_asks_any_more_is_kept(self):
        case = self.lineage()
        self.offset(case, 'gift', 'G', '5')
        self.assertEqual(self.basis(self.live(), ZZ).status_code, 200)
        self.assertEqual(len(self.live()['offsets']), 1)

    def test_removing_the_person_drops_the_offset(self):
        case = self.lineage()
        self.offset(case, 'gift', 'G', '5')
        self.offset(self.live(), 'gift', 'H', '5')
        removed = self.send('delete', f'{HEIRS_URL}{self.g}/', {'case_id': case['id'], 'confirm_cascade': True})
        self.assertEqual(removed.status_code, 200, removed.content)
        self.assertEqual([o['person'] for o in self.live()['offsets']], [self.h])


class OffsetSnapshotTests(OffsetBase):
    def test_the_v2_snapshot_holds_gifts_and_bequests_in_minor_units_and_round_trips(self):
        case = self.lineage()
        self.offset(case, 'gift', 'G', '1250.5')
        self.offset(self.live(), 'bequest', 'H', '0')
        self.offset(self.live(), 'gift', 'S', '3')
        exported = anonymous_case.export_snapshot(self.live())
        encoded = encode_v2(exported)
        family = encoded['family']
        self.assertEqual(sorted((g['branch'], g['amount_minor']) for g in family['gifts']),
                         sorted([(self.g, 125050), (self.s, 300)]))
        self.assertEqual(family['bequests'], [{'branch': self.h, 'amount_minor': 0}])
        decoded = decode(2, encoded, 'x', '', backfill=False)
        self.assertEqual(decoded['offsets'], self.live()['offsets'])
        self.assertEqual(encode_v2(anonymous_case.export_snapshot(decoded)), encoded)

    def test_duplicates_and_strangers_are_unsupported_content(self):
        case = self.lineage()
        self.offset(case, 'gift', 'G', '5')
        encoded = encode_v2(anonymous_case.export_snapshot(self.live()))
        duplicate = {**encoded, 'family': {**encoded['family'], 'gifts': encoded['family']['gifts'] * 2}}
        stranger = {**encoded, 'family': {**encoded['family'], 'gifts': [{'branch': 'root', 'amount_minor': 5}]}}
        for snapshot in (duplicate, stranger):
            with self.assertRaises(SnapshotError) as raised:
                decode(2, snapshot, 'x', '')
            self.assertEqual(raised.exception.code, 'unsupported_content')

    def test_offsets_save_reopen_and_restore(self):
        from django.contrib.auth import get_user_model
        from api.models import SavedCase
        owner = get_user_model().objects.create_user('offset-owner', password='pw-for-test-only')
        self.client.force_login(owner)
        case = self.lineage()
        self.offset(case, 'gift', 'G', '12.25')
        self.offset(self.live(), 'bequest', 'G', '0')
        offsets = self.live()['offsets']
        saved = self.send('post', SAVED_URL, {'case_id': case['id'], 'name': 'Offsets'})
        self.assertEqual(saved.status_code, 201, saved.content)
        row = SavedCase.objects.get()
        self.assertEqual({g['amount_minor'] for g in row.snapshot['family']['gifts']}, {1225})
        before = self.live()
        self.send('post', CASE_URL, {'replace': True, 'case_id': case['id']})
        opened = self.send('post', f'{SAVED_URL}{row.pk}/open/', {})
        self.assertEqual(opened.status_code, 200, opened.content)
        self.assertEqual(self.live()['offsets'], offsets)
        # restore (the undo backup) takes the exported snapshot, offsets included
        live = self.live()
        self.offset(live, 'gift', 'G', None)
        restored = self.send('post', RESTORE_URL, {
            'case_id': live['id'], 'snapshot': anonymous_case.export_snapshot(before)})
        self.assertEqual(restored.status_code, 200, restored.content)
        self.assertEqual(restored.json()['case']['offsets'], offsets)

    def test_the_writers_gate_offsets_like_answers(self):
        case = {'offsets': [{'kind': 'gift', 'person': 'a', 'amount': '1'}], 'heirs': []}
        ensure_writable(case)
        with override_settings(SNAPSHOT_WRITE_VERSION=1):
            ensure_writable(case)
            with self.assertRaises(SnapshotError):
                ensure_writable(case, persist=True)
        with override_settings(SNAPSHOT_WRITE_EXTENDED=False):
            ensure_writable(case)
            with self.assertRaises(SnapshotError):
                ensure_writable(case, persist=True)
        ensure_writable(case, persist=True)

    def test_the_offsets_feature_is_advertised(self):
        from api.snapshots import reader_content, writer_content
        self.assertIn('offsets', reader_content()[1])
        self.assertIn('offsets', writer_content()[1])
        with override_settings(SNAPSHOT_WRITE_EXTENDED=False):
            self.assertEqual(writer_content()[1], ())
        with override_settings(SNAPSHOT_WRITE_VERSION=1):
            self.assertEqual(writer_content()[1], ())


class BequestPresentationTests(OffsetBase):
    """Story 15.3: the served preview, the draft PDF and a School switch of the 900 case under zy."""

    def served(self):
        case = self.lineage()
        self.all_none(case)
        self.assertEqual(self.deceased(self.live(), estate='900').status_code, 200)
        body = self.body()
        self.assertEqual(body['status'], 'available', body)
        return case, body

    def test_the_preview_carries_the_v7_block_with_money_that_reconciles(self):
        _case, body = self.served()
        presented = body['presented']
        self.assertEqual(presented['version'], 7)
        block = presented['bequest']
        frac = lambda value: (value['fraction']['numerator'], value['fraction']['denominator'])
        self.assertEqual((frac(block['share']), block['amount']['amount_minor']), ((1, 3), 30000))
        self.assertEqual(sorted(block['beneficiaries']), sorted((self.g, self.h)))
        self.assertEqual((frac(block['remainder']['share']), block['remainder']['amount']['amount_minor']), ((2, 3), 60000))
        rows = {r['person']: r for r in presented['rows']}
        self.assertNotIn(self.s, rows)
        self.assertEqual((rows[self.g]['kind'], rows[self.g]['amount']['amount_minor']), ('bequest', 20000))
        self.assertEqual((rows[self.h]['kind'], rows[self.h]['amount']['amount_minor']), ('bequest', 10000))
        rounding = presented['rounding']['amount_minor'] if presented['rounding'] else 0
        self.assertEqual(sum(r['amount']['amount_minor'] for r in presented['rows']) + rounding, 90000)
        self.assertEqual([s['key'] for s in block['steps']],
                         ['eligibility', 'hypothetical_share', 'cap', 'offset', 'split', 'remainder'])
        self.assertTrue(all(s['sources'] and s['sources'][0]['kind'] == 'statute' for s in block['steps']))
        self.assertEqual(block['steps'][1]['persons'], [self.s])
        heirs = {h['person']: h for h in presented['evidence'][0]['heirs']}
        self.assertEqual([x['key'] for x in heirs[self.g]['sources']], ['bequest_lines', 'bequest_cap', 'bequest_split'])

    def test_the_draft_pdf_shows_the_same_group_row_remainder_note_and_steps(self):
        from reports.report import render_html
        case, body = self.served()
        block = body['presented']['bequest']
        with patch('reports.views.render_pdf', side_effect=lambda c, b: render_html(c, b).encode()):
            response = self.client.get('/api/v1/reports/draft/', {'case_id': case['id']}, secure=True,
                                       headers={'Accept-Language': 'en'})
        self.assertEqual(response.status_code, 200, response.content)
        html = response.content.decode()
        for text in (block['label'], block['share']['text'], block['amount']['text'], block['remainder']['text'],
                     block['remainder']['amount']['text'], block['sources'][0]['text']):
            self.assertIn(text.replace("'", '&#x27;'), html)
        for step in block['steps']:
            self.assertIn(step['text'].replace("'", '&#x27;'), html)
        self.assertIn('data-bequest-group', html)
        self.assertIn('data-bequest-table-note', html)
        self.assertEqual(html.count('data-bequest-steps'), 1)
        for row in body['presented']['rows']:
            for field in ('share', 'amount'):
                self.assertIn(row[field]['text'], html)

    def test_a_missing_bequest_citation_gives_no_numbers_and_a_409_pdf(self):
        case, _body = self.served()
        item = registry.resolve('zy', '2026-01-01')
        citations = {k: v for k, v in item.preset['citations'].items() if k != 'bequest_cap'}
        with patch('api.preview.registry.resolve', return_value=replace(item, preset={**item.preset, 'citations': citations})):
            body = self.body(case)
            pdf = self.client.get('/api/v1/reports/draft/', {'case_id': case['id']}, secure=True)
        self.assertEqual((body['status'], body['reason'], body['presented']), ('unavailable', 'citation_missing', None))
        self.assertEqual(pdf.status_code, 409)

    def test_switching_to_a_school_gives_no_block(self):
        self.served()
        self.assertEqual(self.basis(self.live(), {'kind': 'school', 'school': 'hanafi'}).status_code, 200)
        body = self.body()
        self.assertEqual(body['presented']['version'], 7)
        self.assertIsNone(body['presented']['bequest'])
