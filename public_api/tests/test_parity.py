"""The public answer is the web app's: the same families through `api.preview` give the same fractions, statuses and
proof codes."""
from django.utils import translation

import engine
from api import preview
from api.test_preview_corpus import GENDER, layered_case, session_case
from calc.adapters import family_from_session
from engine import contracts
from engine.contracts.codes import SCHOOLS
from engine.facts import passing_answer
from engine.tests.corpus import families, fixture_families
from engine.tests.test_layered import layered_cases
from presets import registry
from public_api.codes import public_code
from public_api.tests.base import COMPARE, PublicApiTestCase, body

ESTATE = '7000'


def rows_of(rows):
    return [{'id': row.get('same_as', row['id']), 'relationship': public_code(row['relationship'])} for row in rows]


def public_request(case, basis):
    """The public request for a session case of the preview tests."""
    family = {}
    if case['deaths']:
        family['deaths'] = [{'person': d['heir_id'], 'heirs': rows_of(d['heirs'])} for d in case['deaths']]
    if case.get('died_before'):
        family['died_before'] = [{'id': p['id'], 'relationship': public_code(p['relationship'])}
                                 for p in case['died_before']]
    if case.get('edges'):
        family['links'] = case['edges']
    if case.get('answers'):
        family['answers'] = case['answers']
    for kind, key in (('gift', 'gifts'), ('bequest', 'bequests')):
        found = [{'person': o['person'], 'amount': o['amount']} for o in case.get('offsets') or ()
                 if o['kind'] == kind]
        if found:
            family[key] = found
    return body(rows_of(case['heirs']), basis=basis, gender=case['deceased']['gender'], amount=ESTATE,
                currency='SAR', **family)


def without_codes(rows):
    return [{**row, 'relationship': {k: v for k, v in row['relationship'].items() if k != 'code'}} for row in rows]


class Parity(PublicApiTestCase):
    def assert_same(self, case, basis):
        with translation.override('en'):
            web = preview.full_preview(case)
        shown = self.answer(public_request(case, basis))
        presented = web['presented']
        self.assertEqual(shown['notices'], presented['notices'])
        if presented['state'] == 'refused':
            self.assertEqual((shown['status'], shown['refusals']), ('refused', presented['refusals']))
            self.assertEqual((shown['reason'], shown['text']),
                             (presented['refusals'][0]['reason'], presented['refusals'][0]['text']))
            if basis['kind'] != 'compare':
                self.assertEqual(shown['reason'], web['reason'])
        elif presented['state'] == 'selection_required':
            self.assertEqual(shown['status'], 'schools_differ')
            self.assertEqual((shown['comparison_outcome'], shown['refusals']),
                             (presented['comparison_outcome'], presented['refusals']))
            stripped = [{**school, 'shares': [{k: v for k, v in share.items() if k not in ('relationship', 'name')}
                                              for share in school['shares']]} for school in shown['schools']]
            self.assertEqual((stripped, shown['differing_persons']),
                             (presented['comparison']['schools'], presented['comparison']['differing_persons']))
        else:
            self.assertEqual(shown['status'], 'calculated')
            self.assertEqual(without_codes(shown['heirs']), presented['rows'])
            self.assertEqual(shown['proof'], presented['evidence'])
            for key in ('school_line', 'unallocated', 'rounding', 'bequest', 'comparison_outcome'):
                self.assertEqual(shown[key], presented[key], key)
        self.assertEqual(shown.get('bequest_prompt'), web.get('bequest_prompt'))
        return shown

    def sweep_schools(self, case):
        if not case['heirs']:
            self.refused(public_request(case, COMPARE), 'no_heirs')
            return
        self.assert_same(case, COMPARE)
        for school in SCHOOLS:
            with self.subTest(school=school):
                self.assert_same({**case, 'madhab': school}, {'kind': 'school', 'school': school})


class FixtureParityTests(Parity):
    def test_hand_checked_families(self):
        for sex, types in fixture_families():
            with self.subTest(sex=sex, heirs=types):
                self.sweep_schools(session_case(sex, types))


class SweepParityTests(Parity):
    def test_relationship_and_random_families(self):
        for sex, types in families():
            with self.subTest(sex=sex, heirs=types):
                self.sweep_schools(session_case(sex, types))


class LayeredParityTests(Parity):
    def test_later_deaths(self):
        for name, document in layered_cases().items():
            family = contracts.parse_family(document)
            case = layered_case(family)
            with self.subTest(name=name):
                if any(not estate.heirs for estate in family.estates):
                    self.refused(public_request(case, COMPARE), 'no_heirs')
                    continue
                self.sweep_schools(case)


def descendants_case():
    """Wife, son, and a son who died before the deceased, leaving a son and a daughter."""
    case = session_case('M', ['wife', 'son', 'son_of_son', 'daughter_of_son'])
    case['died_before'] = [{'id': 'k', 'relationship': 'son', 'gender': GENDER['M'], 'name': None}]
    case['edges'] = [{'kind': 'parent_of', 'from': 'k', 'to': 'h2'}, {'kind': 'parent_of', 'from': 'k', 'to': 'h3'}]
    return case


def answered(case, rule_set, gift=None, bequest=None):
    """The case with every fact and offset the preset asks answered: the passing answer, and `gift` and `bequest`
    for what `h2` was given and left."""
    family, _currency = family_from_session(case, names=False)
    case = {**case, 'answers': [{'question': f.question, 'person': f.person, 'value': passing_answer(f.question)}
                                for f in engine.fact_questions(family, rule_set)]}
    family, _currency = family_from_session(case, names=False)
    amounts = {('gift', 'h2'): gift, ('bequest', 'h2'): bequest}
    case['offsets'] = [{'kind': o.kind, 'person': o.person, 'amount': amounts.get((o.kind, o.person)) or '0'}
                       for o in engine.offset_questions(family, rule_set)]
    return case


class CountryParityTests(Parity):
    def pinned(self, case, item, **answers):
        pin = {'preset_id': item.id, 'preset_version': item.version}
        return self.assert_same({**answered(case, item.rule_set, **answers), 'country': pin},
                                {'kind': 'country', **pin})

    def test_each_live_preset_with_its_facts_answered(self):
        items = registry.choices()
        self.assertTrue(items)
        corpus = [(sex, types) for sex, types in fixture_families() if types]
        for item in items:
            for sex, types in corpus:
                with self.subTest(preset=item.id, heirs=types):
                    self.pinned(session_case(sex, types), item)
            for name, document in layered_cases().items():
                family = contracts.parse_family(document)
                if all(estate.heirs for estate in family.estates):
                    with self.subTest(preset=item.id, name=name):
                        self.pinned(layered_case(family), item)

    def test_the_obligatory_bequest_matches(self):
        awarded = 0
        for item in registry.choices():
            for gift in (None, '100'):
                with self.subTest(preset=item.id, gift=gift):
                    shown = self.pinned(descendants_case(), item, gift=gift)
                    awarded += bool(shown.get('bequest'))
        self.assertTrue(awarded)

    def test_the_school_answer_carries_the_bequest_prompt(self):
        for basis, madhab in ((COMPARE, None), ({'kind': 'school', 'school': 'hanbali'}, 'hanbali')):
            shown = self.assert_same({**descendants_case(), 'madhab': madhab}, basis)
            self.assertTrue(shown['bequest_prompt']['choices'])

    def test_a_superseded_version_that_still_resolves_can_be_pinned(self):
        item = registry.resolve('sa', '2022-06-17')
        self.assertNotIn(item.version, [current.version for current in registry.choices() if current.id == 'sa'])
        shown = self.pinned(session_case('M', ['wife', 'mother', 'son']), item)
        self.assertEqual((shown['status'], shown['basis']['preset_version']), ('calculated', '2022-06-17'))

    def test_voluntary_bequests_within_and_above_what_the_law_allows(self):
        shown = {}
        for item in registry.choices():
            for amount in ('1', '6000'):
                with self.subTest(preset=item.id, amount=amount):
                    shown[item.id, amount] = self.pinned(descendants_case(), item, bequest=amount)
        self.assertEqual(shown['ma', '1']['status'], 'calculated')
        self.assertTrue(shown['ma', '1']['bequest'])
        self.assertEqual(shown['ma', '6000']['reason'], 'bequest_above_part_unsupported')

    def test_schools_that_differ_carry_the_bequest_prompt(self):
        case = session_case('M', ['grandfather', 'brother'])
        case['heirs'].append({'id': 'h2', 'relationship': 'son_of_daughter', 'gender': GENDER['M'], 'name': ''})
        case['died_before'] = [{'id': 'mona', 'relationship': 'daughter', 'gender': GENDER['F'], 'name': None}]
        case['edges'] = [{'kind': 'parent_of', 'from': 'mona', 'to': 'h2'}]
        shown = self.assert_same(case, COMPARE)
        self.assertEqual(shown['status'], 'schools_differ')
        self.assertIn('eg', [choice['preset_id'] for choice in shown['bequest_prompt']['choices']])
