"""The preview body over the whole corpus of families: what it serves is the engine's answer, under every School.

The engine's own answers are held to hand-checked and frozen ones in engine/tests.
"""
from decimal import ROUND_HALF_UP, Decimal

from django.test import SimpleTestCase

import engine
from api import heir_rules, preview
from engine import contracts
from engine.contracts.codes import SUNNI_SCHOOLS
from engine.tests.corpus import (ALL_SCHOOLS, HEIR_SEX, RULES, build_family, core_families, families,
                                 fixture_families)
from engine.tests.test_layered import layered_cases

ESTATE = 7000
GENDER = {'M': 'male', 'F': 'female'}


def session_case(sex, types):
    return {'madhab': None, 'deceased': {'gender': GENDER[sex], 'estate': str(ESTATE)}, 'deaths': [],
            'heirs': [{'id': f'h{i}', 'relationship': r, 'gender': GENDER[HEIR_SEX[r]], 'name': ''}
                      for i, r in enumerate(types)]}


def layered_case(family):
    """The session case of a Family with later deaths. A person already entered is a new row, `same_as` the first."""
    people = {p.id: p for p in family.persons}
    seen, estates = set(), []
    for estate in family.estates:
        rows = []
        for heir in estate.heirs:
            alias = heir.person in seen
            seen.add(heir.person)
            rows.append({'id': f'{heir.person}-{estate.order}' if alias else heir.person,
                         'relationship': heir.relationship, 'gender': people[heir.person].gender, 'name': '',
                         **({'same_as': heir.person} if alias else {})})
        estates.append(rows)
    female = any(h.relationship == 'husband' for h in family.estates[0].heirs)
    return {'madhab': None, 'deceased': {'gender': 'female' if female else 'male', 'estate': str(ESTATE)},
            'heirs': estates[0],
            'deaths': [{'heir_id': estate.deceased, 'order': estate.order, 'gender': people[estate.deceased].gender,
                        'heirs': rows} for estate, rows in zip(family.estates[1:], estates[1:])]}


def fraction_body(value):
    return {'numerator': value.numerator, 'denominator': value.denominator}


def without_labels(value):
    if isinstance(value, dict):
        return {k: without_labels(v) for k, v in value.items() if k not in ('label', 'labels', 'school_rule_labels')}
    return [without_labels(v) for v in value] if isinstance(value, list) else value


class PreviewCorpus:
    def assert_body(self, body, evaluation, school, case):
        """One School's body against the engine's evaluation."""
        self.assertEqual(body['madhab'], school)
        result = evaluation.result
        if result.status == 'refused':
            self.assertEqual((body['status'], body['reason']), ('unavailable', result.refusal))
            self.assertNotIn('shares', body)
            return
        final = engine.final_shares(result)
        self.assertEqual(body['status'], 'available')
        self.assertEqual({s['heir_id']: {k: s[k] for k in ('numerator', 'denominator', 'blocked', 'amount')}
                          for s in body['shares']},
                         {person: {**fraction_body(share), 'blocked': share == 0, 'amount': str(
                             (Decimal(ESTATE) * share.numerator / share.denominator).quantize(
                                 Decimal('0.01'), ROUND_HALF_UP))} for person, share in final.items()})
        left = 1 - sum(final.values())
        self.assertEqual(body['unallocated'], fraction_body(left) if left else None)
        self.assert_evidence(body, evaluation, case)

    def assert_evidence(self, body, evaluation, case):
        """The proof and table are the engine's own, but for labels and the session's row ids."""
        rows = [*case['heirs'], *(row for death in case['deaths'] for row in death['heirs'])]
        person = {row['id']: row.get('same_as', row['id']) for row in rows}

        def by_person(value):
            if isinstance(value, dict):
                return {k: person[v] if k == 'heir' and v is not None else by_person(v) for k, v in value.items()}
            return [by_person(v) for v in value] if isinstance(value, list) else value

        proof, expected = by_person(without_labels(body['proof'])), engine.thaw(evaluation.proof)
        if expected['version'] == 2:
            # The preview also lists each repeated row, and names no deceased for the first estate.
            self.assertEqual(proof['people'], [{'row': row, 'person': who} for row, who in person.items() if row != who])
            self.assertIsNone(proof['layers'][0]['deceased'])
            for value in (proof, expected):
                value.pop('people')
                value['layers'][0].pop('deceased')
        self.assertEqual(proof, expected)
        self.assertEqual(by_person(without_labels(body['table'])), engine.thaw(evaluation.table))

    def check(self, case, family, gender_refused=False):
        evaluations = {school: engine.evaluate(family, RULES[school]) for school in ALL_SCHOOLS}
        for school in ALL_SCHOOLS:
            with self.subTest(school=school):
                body = preview.full_preview({**case, 'madhab': school})
                contracts.parse_presented_result(body['presented'])
                if gender_refused:
                    self.assertEqual((body['status'], body['reason'], body['presented']['state']),
                                     ('unavailable', 'invalid_family', 'refused'))
                    continue
                self.assert_body(body, evaluations[school], school, case)
                self.assertEqual(body['presented']['state'], 'answer' if body['status'] == 'available' else 'refused')
        with self.subTest(school=None):
            body = preview.full_preview(case)
            sunni = [evaluations[school].result for school in SUNNI_SCHOOLS]
            if gender_refused or all(r.status == 'refused' for r in sunni):
                self.assertEqual((body['status'], body['madhab'], body['presented']['state']), ('unavailable', None, 'refused'))
                self.assertEqual(body['reason'], 'invalid_family' if gender_refused else sunni[-1].refusal)
            elif all(r.status == 'calculated' for r in sunni) and all(
                    engine.final_shares(r) == engine.final_shares(sunni[0]) for r in sunni):
                self.assertEqual((body['agreement'], body['presented']['state']), ('all', 'answer'))
                self.assert_body({**body, 'madhab': 'hanbali'}, evaluations['hanbali'], 'hanbali', case)
            else:
                self.assertEqual((body['status'], body['presented']['state']), ('choose_school', 'selection_required'))
                self.assertEqual(set(body['schools']), set(SUNNI_SCHOOLS))
                for school in SUNNI_SCHOOLS:
                    self.assert_body(body['schools'][school], evaluations[school], school, case)
                self.assertTrue(body['rules'])

    def sweep(self, corpus):
        for sex, types in corpus:
            if not types:
                self.assertEqual(preview.full_preview(session_case(sex, types)), {'status': 'not_ready'})
                continue
            with self.subTest(sex=sex, heirs=types):
                # A Family has no sex for the deceased, so a spouse of the wrong sex is refused by the preview.
                counts = heir_rules.counts([{'relationship': r} for r in types])
                refused = bool(counts.get('husband') if sex == 'M' else counts.get('wife'))
                self.check(session_case(sex, types), build_family(sex, types), refused)


class FixturePreviewTests(PreviewCorpus, SimpleTestCase):
    def test_hand_checked_families(self):
        self.sweep(fixture_families())


class SweepPreviewTests(PreviewCorpus, SimpleTestCase):
    def test_relationship_and_random_families(self):
        self.sweep(families())


class CorePreviewTests(PreviewCorpus, SimpleTestCase):
    def test_core_families(self):
        self.sweep(core_families())


class LayeredPreviewTests(PreviewCorpus, SimpleTestCase):
    def test_later_deaths(self):
        for name, document in layered_cases().items():
            family = contracts.parse_family(document)
            if any(not estate.heirs for estate in family.estates):
                self.assertEqual(preview.full_preview(layered_case(family)), {'status': 'not_ready'})
                continue
            with self.subTest(name=name):
                self.check(layered_case(family), family)
