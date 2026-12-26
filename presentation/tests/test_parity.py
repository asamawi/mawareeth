"""Parity of the presented answer with the engine, over the whole corpus of families.

For every family, under each School and under compare, the presented rows, evidence codes and comparison outcome equal
what the engine evaluation holds and what the `api.preview` signature rule decides. A mismatch is a presentation bug.
The engine's own answers are held to hand-checked and frozen ones in engine/tests.
Formatting differences are not asserted here: they live in fixtures/display-changes.json.
"""
from fractions import Fraction as F

from django.test import SimpleTestCase

import engine
import presentation
from api import preview
from engine import contracts
from engine.proof import CITATION_KEYS
from engine.tests.corpus import ALL_SCHOOLS, RULES, build_family, core_families, families, fixture_families
from engine.tests.test_layered import layered_cases

SUNNI = contracts.codes.SUNNI_SCHOOLS


def fraction_of(value):
    return F(value['numerator'], value['denominator'])


def expected_answer(family, school):
    """('refused', reason) or ('ok', {person: final share}), from the engine alone."""
    result = engine.calculate(family, RULES[school])
    return ('refused', result.refusal) if result.status == 'refused' else ('ok', engine.final_shares(result))


def preview_body(finals):
    """The shape `api.preview._signature` reads, from {person: fraction}."""
    shares = [{'heir_id': pid, 'blocked': fraction == 0, **preview._fraction(fraction)}
              for pid, fraction in finals.items()]
    left = 1 - sum(finals.values(), F(0))
    return {'status': 'available', 'shares': shares, 'unallocated': preview._fraction(left) if left > 0 else None}


def expected_decision(by_school):
    """What `api.preview.preview` decides for a case with no School, as the comparison outcome.
    Every School refused is `all_refused` whatever the reasons (the spec's rule)."""
    bodies = [by_school[s] for s in SUNNI]
    if all(b['status'] == 'available' for b in bodies) and len({repr(preview._signature(b)) for b in bodies}) == 1:
        return 'agreement'
    if all(b['status'] == 'unavailable' for b in bodies):
        return 'all_refused'
    return 'difference'


def proof_layers(evaluation):
    proof = engine.thaw(evaluation.proof)
    return [proof] if proof['version'] == 1 else [layer['proof'] for layer in proof['layers']]


class PresentedParity:
    """Assertions shared by the single-estate and the layered corpus."""

    def present(self, family, basis, locale='en'):
        resolved = contracts.resolve_basis(basis, {})
        out = presentation.outcome(family, resolved)
        result = presentation.present(out, resolved, locale, None)
        self.assertEqual(contracts.parse_presented_result(contracts.dump_presented_result(result)), result)
        return out, result

    def assert_evidence(self, presented, evaluation):
        layers = proof_layers(evaluation)
        self.assertEqual(len(presented.evidence), len(layers))
        for entry, proof in zip(presented.evidence, layers):
            heirs = {h['heir']: h for h in proof['heirs']}
            self.assertEqual(sorted(h['person'] for h in entry['heirs']), sorted(heirs))
            steps = proof['steps']
            integer = [s for s in steps if s['step'] != 'unallocated']
            stage = (integer[-1]['step'], integer[-1]['value']) if integer and integer[-1]['value'] else None
            for heir in entry['heirs']:
                want = heirs[heir['person']]
                code = lambda label: None if label is None else label['code']
                self.assertEqual((heir['rule']['code'], code(heir['condition']), code(heir['blocked_by']),
                                  code(heir['school_rule']), code(heir['option'])),
                                 (want['rule'], want['condition'], want['blocked_by'], want['school_rule'],
                                  want['option']))
                self.assertEqual([v['code'] for v in heir['verses']],
                                 [] if want['verse'] is None else [CITATION_KEYS[want['verse']]])
                self.assertEqual(heir['stage'], None if want['rule'] == 'blocked' or stage is None else
                                 {'step': stage[0], 'base': stage[1]})
            self.assertEqual([r['code'] for r in entry['school_rules']], proof['school_rules'])
            if steps[0]['value'] == 0:
                steps = steps[:1]
            want_steps = [(s['step'], {'rest': {'type': 'fraction', 'value': s['value']}} if s['step'] == 'unallocated'
                           else {'base': {'type': 'int', 'value': s['value']}}) for s in steps]
            self.assertEqual([(s['step'], s['params']) for s in entry['steps']], want_steps)

    def assert_answer(self, family, evaluation, presented, expected):
        """`expected` is what `expected_answer` gives."""
        if expected[0] == 'refused':
            self.assertEqual((presented.state, presented.rows, presented.rounding, presented.unallocated),
                             ('refused', (), None, None))
            self.assertEqual([r['reason'] for r in presented.refusals], [expected[1]])
            self.assertEqual(evaluation.result.refusal, expected[1])
            return
        self.assertEqual(presented.state, 'answer')
        final = engine.final_shares(evaluation.result)
        order = [p.id for p in family.persons if p.id in final]
        self.assertEqual([r['person'] for r in presented.rows], order)
        self.assertEqual({r['person'] for r in presented.rows}, set(expected[1]))
        for row in presented.rows:
            share = fraction_of(row['share']['fraction'])
            fraction = expected[1][row['person']]
            self.assertEqual((share, share == final[row['person']]), (fraction, True))
            self.assertEqual(row['blocked'], share == 0)
            self.assertIs(row['amount'], None)
        self.assert_evidence(presented, evaluation)

    def check_family(self, family):
        by_school = {school: expected_answer(family, school) for school in ALL_SCHOOLS}
        for school in ALL_SCHOOLS:
            with self.subTest(school=school):
                out, presented = self.present(family, {'kind': 'school', 'school': school})
                self.assert_answer(family, out.evaluations[0][1], presented, by_school[school])
        bodies = {}
        for school in SUNNI:
            kind, value = by_school[school]
            bodies[school] = ({'status': 'unavailable', 'reason': value} if kind == 'refused'
                              else preview_body(value))
        out, presented = self.present(family, {'kind': 'compare'})
        decision = expected_decision(bodies)
        self.assertEqual(presented.comparison_outcome, decision)
        self.assertEqual(presentation.compare(out).outcome, decision)
        expected_state = {'agreement': 'answer', 'difference': 'selection_required', 'all_refused': 'refused'}
        self.assertEqual(presented.state, expected_state[decision])
        if decision == 'agreement':
            # the preview shows the Hanbali answer when the Schools agree
            self.assertEqual(presented.school_line['code'], 'same_in_all_schools')
            self.assert_answer(family, out.evaluations[-1][1], presented, by_school['hanbali'])


class SingleEstateParity(PresentedParity):
    def sweep(self, corpus):
        for sex, types in corpus:
            if not types:
                continue  # no heirs yet: the preview is not ready and there is nothing to present
            with self.subTest(f'{sex}: {types}'):
                self.check_family(build_family(sex, types))


class FixtureParityTests(SingleEstateParity, SimpleTestCase):
    def test_fixture_families_present_as_the_engine_answers(self):
        self.sweep(fixture_families())


class SweepParityTests(SingleEstateParity, SimpleTestCase):
    def test_every_family_of_the_sweeps(self):
        self.sweep(families())


class CoreFamilyParityTests(SingleEstateParity, SimpleTestCase):
    def test_every_core_family(self):
        self.sweep(core_families())


class LayeredParityTests(PresentedParity, SimpleTestCase):
    def test_layered_families_present_as_the_engine_answers(self):
        for name, document in layered_cases().items():
            family = contracts.parse_family(document)
            with self.subTest(name=name):
                self.check_family(family)
            with self.subTest(name=name, part='rows'):
                for school in ALL_SCHOOLS:
                    out, presented = self.present(family, {'kind': 'school', 'school': school})
                    if presented.state == 'answer':
                        result = out.evaluations[0][1].result
                        self.assertEqual([e['order'] for e in presented.evidence],
                                         [1] + [layer.order for layer in result.layers])
                        for entry, layer in zip(presented.evidence[1:], result.layers):
                            self.assertEqual(fraction_of(entry['inherited']['fraction']), layer.inherited)
                            self.assertEqual(entry['deceased'], layer.deceased)
