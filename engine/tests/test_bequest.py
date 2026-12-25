"""The shared Obligatory bequest step, through synthetic rule sets only: no country, no preset id."""
import copy
import itertools
import random
import unittest
import unittest.mock
from dataclasses import replace
from fractions import Fraction as F

from engine import (RuleSet, calculate, evaluate, fact_questions, final_shares, offset_questions, parse_preset, required_offsets,
                    school_rule_set, thaw)
from engine.bequest import OffsetFact
from engine import contracts as c
from engine.contracts.family import Answer
from engine.contracts.result import dump_result, parse_result
from engine.tests.test_core import FEMALE, answer_all

CITE = {'statute_id': 'zz-law', 'article': '1', 'checked_on': '2026-01-01'}
BASE = {'bequest_method': 'two_pass', 'bequest_lines': 'sons', 'bequest_son_line_depth': 'unlimited',
        'bequest_daughter_line_depth': 1, 'bequest_ancestor_blocking': 'own_descendants',
        'bequest_excluded_if_heir': True, 'bequest_cap': 'one_third', 'bequest_split': 'male_double',
        'bequest_offsets': 'credit_and_top_up', 'bequest_competing': 'proportional'}


def rules(school='hanafi', **overrides):
    values = {**BASE, **overrides}
    return parse_preset({
        'schema_version': 1, 'id': 'zz', 'version': '2026-01-01', 'default_school': school,
        'default_currency': 'SAR', 'settings': {}, 'rules': values,
        'citations': {key: CITE for key in values}, 'reviewed_by': None, 'reviewed_on': None})


def p(pid, relationship, status='alive', order=None):
    gender = 'female' if relationship in FEMALE or relationship in ('wife', 'spouse_f') else 'male'
    return {'id': pid, 'gender': gender, 'name': None, 'relationship': None if relationship == 'spouse_f' else relationship,
            'status': status, 'death_order': order}


def doc(persons, heirs, edges=(), gifts=(), bequests=(), amount=None, later=()):
    """A Family document: `persons` as (id, relationship, status), `heirs` as ids of the first estate."""
    rows = [row if isinstance(row, dict) else p(*row) for row in persons]
    rel = {r['id']: r['relationship'] for r in rows}
    estates = [{'order': 1, 'deceased': 'root', 'heirs': [{'person': h, 'relationship': rel[h]} for h in heirs]}]
    estates += list(later)
    return {'version': 1, 'root': 'root', 'persons': rows,
            'edges': [{'kind': k, 'from': a, 'to': b} for k, a, b in edges],
            'estates': estates, 'answers': [],
            'gifts': [{'branch': b, 'amount_minor': a} for b, a in gifts],
            'bequests': [{'branch': b, 'amount_minor': a} for b, a in bequests],
            'estate': {'amount_minor': amount, 'currency': None}}


def cap_split(**kw):
    """wife + son; predeceased son S with grandson G and granddaughter H."""
    return doc([('W', 'wife', 'alive'), ('X', 'son', 'alive'), ('S', 'son', 'died_before_or_with'),
                ('G', 'son_of_son', 'alive'), ('H', 'daughter_of_son', 'alive')],
               ['W', 'X', 'G', 'H'], [('parent_of', 'S', 'G'), ('parent_of', 'S', 'H')], **kw)


def filled(document, rule_set):
    """The document with every asked offset not yet answered set to a confirmed 0 (an absent entry is unknown)."""
    family = c.parse_family(document)
    document = copy.deepcopy(document)
    for fact in offset_questions(family, rule_set):
        key = 'gifts' if fact.kind == 'gift' else 'bequests'
        if all(item['branch'] != fact.person for item in document[key]):
            document[key].append({'branch': fact.person, 'amount_minor': 0})
    return document


def run(document, rule_set, fill=True):
    document = filled(document, rule_set) if fill else document
    return calculate(answer_all(c.parse_family(document), rule_set), rule_set)


def ev(document, rule_set):
    return evaluate(answer_all(c.parse_family(filled(document, rule_set)), rule_set), rule_set)


def evidence(document, rule_set):
    return thaw(ev(document, rule_set).proof)['obligatory_bequest']


def shares(result):
    return {a.person: a.share for a in result.allocations}


def refusal(document, rule_set, fill=True):
    result = run(document, rule_set, fill)
    assert result.status == 'refused', result
    assert not result.allocations and result.unallocated is None
    return result.refusal


class CapAndSplitTests(unittest.TestCase):
    def test_worked_example(self):
        result = run(cap_split(amount=900), rules())
        self.assertEqual(shares(result), {'W': F(1, 12), 'X': F(7, 12), 'G': F(2, 9), 'H': F(1, 9)})
        self.assertEqual(result.unallocated, 0)
        byid = {a.person: a for a in result.allocations}
        self.assertEqual(byid['G'].kind, 'bequest')
        self.assertEqual(byid['G'].rule, 'obligatory_bequest')
        self.assertEqual((byid['G'].condition, byid['G'].blocked_by, byid['G'].school_rule, byid['G'].option),
                         (None, None, None, None))
        self.assertEqual(byid['G'].citations, ())
        step = result.steps[0]
        self.assertEqual(step.step, 'obligatory_bequest')
        self.assertEqual({k: v.value for k, v in step.params.items()}, {'base': 36, 'bequest': F(1, 3), 'remainder': F(2, 3)})
        self.assertEqual({a.stage.base for a in result.allocations if a.stage}, {36})
        self.assertEqual({a.stage.step for a in result.allocations}, {'obligatory_bequest'})
        # 200/100 of 900, 75 and 525
        self.assertEqual({k: int(v * 900) for k, v in shares(result).items()}, {'W': 75, 'X': 525, 'G': 200, 'H': 100})

    def test_branch_entitlement_of_exactly_a_half(self):
        document = doc([('X', 'son', 'alive'), ('S', 'son', 'died_before_or_with'), ('G', 'son_of_son', 'alive'),
                        ('H', 'daughter_of_son', 'alive')], ['X', 'G', 'H'],
                       [('parent_of', 'S', 'G'), ('parent_of', 'S', 'H')], amount=900)
        result = run(document, rules())
        self.assertEqual(shares(result), {'X': F(2, 3), 'G': F(2, 9), 'H': F(1, 9)})
        params = {k: v.value for k, v in result.steps[0].params.items()}
        self.assertEqual((params['bequest'], params['remainder']), (F(1, 3), F(2, 3)))

    def test_roundtrip_and_conservation(self):
        result = run(cap_split(), rules())
        self.assertEqual(parse_result(dump_result(result)), result)
        self.assertEqual(sum(shares(result).values()) + result.unallocated, 1)
        for a in result.allocations:
            if a.kind != 'blocked':
                self.assertEqual((a.share * a.stage.base).denominator, 1)

    def test_proof_evidence(self):
        proof = evidence(cap_split(), rules())
        self.assertEqual(proof['method'], 'two_pass')
        self.assertEqual(proof['bequest'], {'numerator': 1, 'denominator': 3})
        self.assertEqual(proof['branches'][0]['root'], 'S')
        self.assertEqual(proof['branches'][0]['hypothetical'], {'numerator': 7, 'denominator': 16})
        self.assertIsNone(proof['branches'][0]['factor'])
        self.assertEqual([b['person'] for b in proof['beneficiaries']], ['G', 'H'])
        self.assertEqual([k['key'] for k in proof['proof']],
                         ['eligibility', 'hypothetical_share', 'cap', 'offset', 'split', 'remainder'])
        self.assertTrue(all(k['citation'].startswith('bequest_') for k in proof['proof']))

    def test_equal_split(self):
        self.assertEqual(shares(run(cap_split(), rules(bequest_split='equal')))['G'], F(1, 6))

    def test_a_daughter_line_branch_inside_the_cap(self):
        # a living son and a predeceased daughter: she would have had 1/3, exactly the cap
        document = doc([('X', 'son', 'alive'), ('D', 'daughter', 'died_before_or_with'), ('N', 'son_of_daughter', 'alive')],
                       ['X'], [('parent_of', 'D', 'N')])
        result = run(document, rules(bequest_lines='sons_and_daughters'))
        self.assertEqual(shares(result), {'X': F(2, 3), 'N': F(1, 3)})

    def test_several_branches_share_one_aggregate_third(self):
        document = doc([('X', 'son', 'alive'), ('S1', 'son', 'died_before_or_with'), ('S2', 'son', 'died_before_or_with'),
                        ('G1', 'son_of_son', 'alive'), ('G2', 'son_of_son', 'alive')],
                       ['X'], [('parent_of', 'S1', 'G1'), ('parent_of', 'S2', 'G2')])
        result = run(document, rules())
        self.assertEqual(shares(result), {'X': F(2, 3), 'G1': F(1, 6), 'G2': F(1, 6)})

    def test_unequal_branches_split_in_proportion(self):
        # S1 is a son, S2 a daughter: hypothetical 2/5 and 1/5, scaled to one third in all
        document = doc([('X', 'son', 'alive'), ('S1', 'son', 'died_before_or_with'), ('S2', 'daughter', 'died_before_or_with'),
                        ('G1', 'son_of_son', 'alive'), ('G2', 'son_of_daughter', 'alive')],
                       ['X'], [('parent_of', 'S1', 'G1'), ('parent_of', 'S2', 'G2')])
        result = run(document, rules(bequest_lines='sons_and_daughters'))
        # hypothetical: X 2/5, S1 2/5, S2 1/5; sum 3/5 > 1/3 -> factor 5/9
        self.assertEqual(shares(result)['G1'], F(2, 5) * F(5, 9))
        self.assertEqual(shares(result)['G2'], F(1, 5) * F(5, 9))
        self.assertEqual(sum(shares(result).values()), 1)


class BranchTests(unittest.TestCase):
    def test_own_branch_blocking(self):
        document = doc([('X', 'son', 'alive'), ('S', 'son', 'died_before_or_with'),
                        ('A', 'son_of_son', 'alive'), ('P', 'daughter_of_son', 'died_before_or_with'),
                        ('A1', 'son_of_son_of_son', 'alive'), ('P1', 'son_of_son_of_son', 'alive')],
                       ['X'], [('parent_of', 'S', 'A'), ('parent_of', 'S', 'P'), ('parent_of', 'A', 'A1')])
        # P is a daughter_of_son: her children have no valid code
        self.assertEqual(refusal({**document, 'edges': document['edges'] + [
            {'kind': 'parent_of', 'from': 'P', 'to': 'P1'}]}, rules()), 'invalid_family')
        document = doc([('X', 'son', 'alive'), ('S', 'son', 'died_before_or_with'),
                        ('A', 'son_of_son', 'alive'), ('P', 'son_of_son', 'died_before_or_with'),
                        ('A1', 'son_of_son_of_son', 'alive'), ('P1', 'son_of_son_of_son', 'alive')],
                       ['X'], [('parent_of', 'S', 'A'), ('parent_of', 'S', 'P'), ('parent_of', 'A', 'A1'),
                               ('parent_of', 'P', 'P1')])
        proof = evidence(document, rules())
        self.assertEqual([b['person'] for b in proof['beneficiaries']], ['A', 'P1'])
        self.assertEqual(proof['excluded'], [{'person': 'A1', 'branch': 'S', 'reason': 'ancestor'}])
        result = run(document, rules())
        self.assertNotIn('A1', shares(result))
        self.assertEqual(shares(result)['A'], shares(result)['P1'])
        self.assertEqual(shares(result)['A'] + shares(result)['P1'], F(1, 3))

    def test_depth(self):
        document = doc([('X', 'son', 'alive'), ('S', 'son', 'died_before_or_with'),
                        ('P', 'son_of_son', 'died_before_or_with'), ('GG', 'son_of_son_of_son', 'alive')],
                       ['X'], [('parent_of', 'S', 'P'), ('parent_of', 'P', 'GG')])
        deep = run(document, rules(bequest_son_line_depth=2))
        self.assertEqual(shares(deep)['GG'], F(1, 3))
        result = run(document, rules(bequest_son_line_depth=1))
        self.assertEqual(shares(result), {'X': F(1)})
        self.assertNotIn('obligatory_bequest', [s.step for s in result.steps])
        proof = evidence(document, rules(bequest_son_line_depth=1))
        self.assertEqual(proof['excluded'], [{'person': 'GG', 'branch': 'S', 'reason': 'depth'}])
        self.assertEqual(proof['beneficiaries'], [])

    def test_daughter_line(self):
        document = doc([('X', 'son', 'alive'), ('D', 'daughter', 'died_before_or_with'), ('N', 'son_of_daughter', 'alive')],
                       ['X'], [('parent_of', 'D', 'N')])
        self.assertEqual(shares(run(document, rules(bequest_lines='sons')))['X'], 1)
        self.assertEqual(shares(run(document, rules(bequest_lines='sons_and_daughters')))['N'], F(1, 3))

    def test_excluded_heir(self):
        document = doc([('S', 'son', 'died_before_or_with'), ('G', 'son_of_son', 'alive'), ('D', 'daughter', 'alive')],
                       ['G', 'D'], [('parent_of', 'S', 'G')])
        result = run(document, rules())
        self.assertEqual(shares(result), shares(run(document, school_rule_set('hanafi'))))
        self.assertNotIn('obligatory_bequest', [s.step for s in result.steps])
        proof = evidence(document, rules())
        self.assertEqual(proof['excluded'], [{'person': 'G', 'branch': 'S', 'reason': 'heir'}])

    def test_a_zero_share_residuary_heir_still_counts_as_an_heir(self):
        document = doc([('HU', 'husband', 'alive'), ('M', 'mother', 'alive'), ('D1', 'daughter', 'alive'),
                        ('D2', 'daughter', 'alive'), ('S', 'son', 'died_before_or_with'), ('G', 'son_of_son', 'alive')],
                       ['HU', 'M', 'D1', 'D2', 'G'], [('parent_of', 'S', 'G')])
        result = run(document, rules())
        self.assertEqual(shares(result)['G'], 0)
        self.assertNotIn('obligatory_bequest', [s.step for s in result.steps])
        self.assertEqual(evidence(document, rules())['excluded'],
                         [{'person': 'G', 'branch': 'S', 'reason': 'heir'}])

    def test_excluded_heir_false_is_refused(self):
        document = doc([('S', 'son', 'died_before_or_with'), ('G', 'son_of_son', 'alive'), ('D', 'daughter', 'alive')],
                       ['G', 'D'], [('parent_of', 'S', 'G')])
        self.assertEqual(refusal(document, rules(bequest_excluded_if_heir=False)), 'invalid_family')

    def test_no_branch_is_the_ordinary_answer(self):
        document = doc([('W', 'wife', 'alive'), ('X', 'son', 'alive')], ['W', 'X'])
        self.assertEqual(shares(run(document, rules())), shares(run(document, school_rule_set('hanafi'))))
        self.assertEqual(shares(run(document, rules())), {'W': F(1, 8), 'X': F(7, 8)})

    def test_non_heir_beneficiary_gets_a_row_after_the_heirs(self):
        document = doc([('W', 'wife', 'alive'), ('X', 'son', 'alive'), ('S', 'son', 'died_before_or_with'),
                        ('G', 'son_of_son', 'alive')], ['W', 'X'], [('parent_of', 'S', 'G')])
        result = run(document, rules())
        self.assertEqual([a.person for a in result.allocations], ['W', 'X', 'G'])
        self.assertEqual(shares(result)['G'], F(1, 3))


class TwoPhaseTests(unittest.TestCase):
    def family(self):
        return doc([('W', 'wife', 'alive'), ('X', 'son', 'alive'), ('S', 'son', 'died_before_or_with'),
                    ('SW', 'spouse_f', 'alive'), ('G', 'son_of_son', 'alive')],
                   ['W', 'X'], [('parent_of', 'S', 'G'), ('spouse_of', 'SW', 'S')])

    def test_the_spouse_lowers_the_bequest(self):
        # a living son X and a predeceased daughter S: she would have had 1/3. Her husband and child divide her
        # own estate 1/4 and 3/4, so the two-phase bequest is 1/3 * 3/4.
        document = doc([('X', 'son', 'alive'), ('S', 'daughter', 'died_before_or_with'), ('SH', 'spouse_f', 'alive'),
                        ('N', 'son_of_daughter', 'alive')], ['X'], [('parent_of', 'S', 'N'), ('spouse_of', 'S', 'SH')])
        document['persons'][2]['gender'] = 'male'
        lines = {'bequest_lines': 'sons_and_daughters'}
        passes = shares(run(document, rules(**lines)))['N']
        phase = shares(run(document, rules(bequest_method='two_phase', **lines)))['N']
        self.assertEqual((passes, phase), (F(1, 3), F(1, 4)))
        self.assertEqual(phase, passes * (1 - F(1, 4)))
        self.assertEqual(shares(run(document, rules(bequest_method='two_phase', **lines)))['X'], F(3, 4))

    def test_the_cap_applies_after_phase_two(self):
        passes = shares(run(self.family(), rules()))['G']
        phase = shares(run(self.family(), rules(bequest_method='two_phase')))['G']
        # Two-pass: S's hypothetical 7/16 exceeds the cap, so 1/3. Two-phase: S's own estate holds the deceased's wife
        # as his mother (1/6), his wife SW (1/8) and the child G, with the brother X blocked by G, so G takes
        # 1 - 1/6 - 1/8 = 17/24 and the bequest is 7/16 * 17/24 = 119/384, under the cap 1/3 = 128/384.
        self.assertEqual((passes, phase), (F(1, 3), F(119, 384)))

    def test_a_spouse_of_the_wrong_sex_is_refused(self):
        document = self.family()
        document['persons'][3]['gender'] = 'male'
        self.assertEqual(refusal(document, rules(bequest_method='two_phase')), 'invalid_family')

    def test_a_spouse_who_died_before_does_not_lower_the_bequest(self):
        document = doc([('X', 'son', 'alive'), ('S', 'daughter', 'died_before_or_with'),
                        ('SH', 'husband', 'died_before_or_with'), ('N', 'son_of_daughter', 'alive')], ['X'],
                       [('parent_of', 'S', 'N'), ('spouse_of', 'S', 'SH')])
        lines = {'bequest_lines': 'sons_and_daughters'}
        self.assertEqual(shares(run(document, rules(bequest_method='two_phase', **lines)))['N'], F(1, 3))

    def test_two_phase_factor_in_evidence(self):
        proof = evidence(self.family(), rules(bequest_method='two_phase'))
        self.assertEqual(proof['branches'][0]['factor'], {'numerator': 17, 'denominator': 24})  # 1 - 1/6 - 1/8

    def test_spouse_relationship_relaxation_in_family(self):
        family = c.parse_family(self.family())
        self.assertIsNone({x.id: x for x in family.persons}['SW'].relationship)
        # a spouse of someone who is alive still needs a relationship
        bad = self.family()
        bad['edges'] = [{'kind': 'spouse_of', 'from': 'SW', 'to': 'X'}]
        with self.assertRaises(c.ContractError):
            c.parse_family(bad)
        self.assertEqual(c.dump_family(family), self.family())


class OffsetTests(unittest.TestCase):
    def test_gifts_and_top_ups(self):
        # entitlements G 200, H 100 of 900; G was given 300 in life (> 200), H 40, a voluntary bequest of 30 to H
        result = run(cap_split(amount=900, gifts=[('G', 300), ('H', 40)], bequests=[('H', 30)]), rules())
        got = {k: v * 900 for k, v in shares(result).items()}
        self.assertEqual(got['G'], 0)
        self.assertEqual(got['H'], 30 + 30)   # voluntary 30 plus a top-up of 100 - 70
        self.assertEqual(sum(got.values()), 900)

    def test_gift_to_the_root_reduces_the_branch(self):
        result = run(cap_split(amount=900, gifts=[('S', 150)]), rules())
        got = {k: v * 900 for k, v in shares(result).items()}
        self.assertEqual((got['G'], got['H']), (100, 50))

    def test_gift_larger_than_the_branch_never_goes_negative(self):
        result = run(cap_split(amount=900, gifts=[('S', 9000)]), rules())
        self.assertEqual((shares(result)['G'], shares(result)['H']), (0, 0))
        self.assertEqual(sum(shares(result).values()), 1)

    def test_equal_gift_is_a_zero_top_up(self):
        result = run(cap_split(amount=900, gifts=[('G', 200), ('H', 100)]), rules())
        self.assertEqual((shares(result)['G'], shares(result)['H']), (0, 0))

    def test_an_untouched_sibling_keeps_their_share(self):
        result = run(cap_split(amount=900, gifts=[('G', 50)]), rules())
        self.assertEqual(shares(result)['H'], F(1, 9))
        self.assertEqual(shares(result)['G'], F(150, 900))

    def test_competing_bequests(self):
        # voluntary bequests of 400 to G and 200 to H: payments 600 > the cap of 300
        kw = dict(amount=900, bequests=[('G', 400), ('H', 200)])
        self.assertEqual(refusal(cap_split(**kw), rules(bequest_competing='refused')), 'facts_required')
        proportional = run(cap_split(**kw), rules(bequest_competing='proportional'))
        self.assertEqual((shares(proportional)['G'], shares(proportional)['H']), (F(400, 900) / 2, F(200, 900) / 2))
        # obligatory first: G and H are owed 200 and 100 (300 in all); the excess 300 shrinks to nothing
        first = run(cap_split(**kw), rules(bequest_competing='obligatory_first'))
        self.assertEqual((shares(first)['G'], shares(first)['H']), (F(200, 900), F(100, 900)))
        self.assertEqual(sum(shares(first).values()), 1)

    def test_obligatory_first_pays_the_obligatory_part_in_full(self):
        # G gets 250 voluntary (over his 200), H is owed 100: 250 + 100 = 350 > 300
        result = run(cap_split(amount=900, bequests=[('G', 250)]), rules(bequest_competing='obligatory_first'))
        self.assertEqual(shares(result)['H'], F(100, 900))
        self.assertEqual(shares(result)['G'], F(200, 900))
        proportional = run(cap_split(amount=900, bequests=[('G', 250)]), rules(bequest_competing='proportional'))
        self.assertEqual(shares(proportional)['G'], F(250, 900) * F(300, 350))

    def test_obligatory_first_scales_a_remaining_excess(self):
        result = run(cap_split(amount=900, gifts=[('G', 100)], bequests=[('G', 300)]),
                     rules(bequest_competing='obligatory_first'))
        self.assertEqual((shares(result)['G'], shares(result)['H']), (F(2, 9), F(1, 9)))

    def test_a_gift_with_no_kept_branch_is_refused(self):
        document = doc([('X', 'son', 'alive'), ('S', 'son', 'died_before_or_with')], ['X'], amount=900,
                       gifts=[('X', 10)])
        self.assertEqual(refusal(document, rules()), 'invalid_family')
        document['gifts'] = []
        document['bequests'] = [{'branch': 'X', 'amount_minor': 10}]
        self.assertEqual(refusal(document, rules(bequest_offsets='none')), 'invalid_family')

    def test_missing_estate_amount(self):
        self.assertEqual(refusal(cap_split(gifts=[('G', 10)]), rules()), 'facts_required')

    def test_zero_amounts_need_no_estate(self):
        result = run(cap_split(gifts=[('G', 0)], bequests=[('H', 0)]), rules())
        self.assertEqual(shares(result)['G'], F(2, 9))

    def test_invalid_offsets(self):
        self.assertEqual(refusal(cap_split(amount=900, gifts=[('G', 10)]), rules(bequest_offsets='none')), 'invalid_family')
        self.assertEqual(refusal(cap_split(amount=0, gifts=[('G', 10)]), rules()), 'invalid_family')
        self.assertEqual(refusal(cap_split(amount=900, gifts=[('W', 10)]), rules()), 'invalid_family')
        self.assertEqual(refusal(cap_split(amount=900, bequests=[('S', 10)]), rules()), 'invalid_family')
        self.assertEqual(refusal(cap_split(amount=900, gifts=[('root', 10)]), rules()), 'invalid_family')


class UnsafeOffsetTests(unittest.TestCase):
    KW = dict(amount=90000001, gifts=[('G', 1)], bequests=[('G', 40000001), ('H', 20000002)])
    COMPETING = 'obligatory_first'

    def numbers(self, result, found):
        out = [n for a in result.allocations for n in (a.share.numerator, a.share.denominator)]
        out += [result.unallocated.numerator, result.unallocated.denominator]
        out += [p.value for p in result.steps[0].params.values() if isinstance(p.value, int)]

        def walk(node):
            if isinstance(node, dict):
                if set(node) == {'numerator', 'denominator'}:
                    out.extend(node.values())
                else:
                    for value in node.values():
                        walk(value)
            elif isinstance(node, list):
                for value in node:
                    walk(value)
        walk(found)
        return out

    def test_the_review_example_is_rounded_to_safe_numbers(self):
        rule_set = rules(bequest_competing=self.COMPETING)
        found = evidence(cap_split(**self.KW), rule_set)
        result = run(cap_split(**self.KW), rule_set)
        self.assertEqual(found['offsets_rounded'], {'numerator': 1, 'denominator': 10000})
        self.assertTrue(all(abs(n) <= c.values.MAX_SAFE for n in self.numbers(result, found)))
        for person in found['beneficiaries']:
            for key in ('credit', 'voluntary'):
                self.assertEqual((F(person[key]['numerator'], person[key]['denominator']) * 10000).denominator, 1)

    def test_a_gift_that_rounds_to_zero_credits_nothing(self):
        found = evidence(cap_split(**self.KW), rules(bequest_competing=self.COMPETING))
        g = next(p for p in found['beneficiaries'] if p['person'] == 'G')
        # the gift of 1 minor unit is 0; the voluntary bequest 40000001/90000001 rounds to 4444/10000
        self.assertEqual(F(g['voluntary']['numerator'], g['voluntary']['denominator']), F(4444, 10000))
        self.assertEqual(F(g['credit']['numerator'], g['credit']['denominator']), F(4444, 10000))

    def test_a_safe_family_is_not_rounded(self):
        found = evidence(cap_split(amount=900, gifts=[('G', 300)]), rules())
        self.assertNotIn('offsets_rounded', found)

    def test_still_unsafe_after_rounding_raises(self):
        from engine import bequest
        with unittest.mock.patch.object(bequest, 'MAX_SAFE', 1000):
            with self.assertRaises(bequest.UnsafeBequestFraction):
                run(cap_split(**self.KW), rules(bequest_competing=self.COMPETING))
        with unittest.mock.patch.object(bequest, 'MAX_SAFE', 5):  # no offsets: nothing to round
            with self.assertRaises(bequest.UnsafeBequestFraction):
                run(cap_split(), rules())


class OffsetFactTests(unittest.TestCase):
    def family(self):
        """wife + son X; predeceased son S with grandson G and granddaughter H."""
        return doc([('X', 'son', 'alive'), ('S', 'son', 'died_before_or_with'), ('G', 'son_of_son', 'alive'),
                    ('H', 'daughter_of_son', 'alive')], ['X', 'G', 'H'],
                   [('parent_of', 'S', 'G'), ('parent_of', 'S', 'H')])

    def asked(self, document, rule_set):
        return [(f.kind, f.person) for f in offset_questions(c.parse_family(document), rule_set)]

    def test_asked_in_a_fixed_order(self):
        document = self.family()
        order = [('gift', 'S'), ('gift', 'G'), ('bequest', 'G'), ('gift', 'H'), ('bequest', 'H')]
        self.assertEqual(self.asked(document, rules()), order)
        document['persons'].reverse()
        document['edges'].reverse()
        self.assertEqual(self.asked(document, rules()), order)
        self.assertIsInstance(offset_questions(c.parse_family(document), rules())[0], OffsetFact)

    def test_unknown_offsets_need_facts(self):
        family = c.parse_family(self.family())
        self.assertEqual(len(required_offsets(family, rules())), 5)
        self.assertEqual(refusal(self.family(), rules(), fill=False), 'facts_required')

    def test_each_entry_answers_its_own_fact(self):
        document = self.family()
        document['gifts'] = [{'branch': 'S', 'amount_minor': 0}, {'branch': 'G', 'amount_minor': 0},
                             {'branch': 'H', 'amount_minor': 0}]
        document['bequests'] = [{'branch': 'G', 'amount_minor': 0}]
        left = required_offsets(c.parse_family(document), rules())
        self.assertEqual([(f.kind, f.person) for f in left], [('bequest', 'H')])
        self.assertEqual(refusal(document, rules(), fill=False), 'facts_required')

    def test_confirmed_none_needs_no_estate(self):
        document = filled(self.family(), rules())
        self.assertEqual(required_offsets(c.parse_family(document), rules()), ())
        result = run(document, rules(), fill=False)
        self.assertEqual((shares(result)['G'], shares(result)['H']), (F(2, 9), F(1, 9)))

    def test_a_nonzero_gift_needs_the_estate(self):
        document = filled(self.family(), rules())
        document['gifts'] = [{'branch': 'G', 'amount_minor': 100}] + [
            item for item in document['gifts'] if item['branch'] != 'G']
        self.assertEqual(refusal(document, rules(), fill=False), 'facts_required')
        document['estate']['amount_minor'] = 900
        self.assertEqual(run(document, rules(), fill=False).status, 'calculated')

    def test_offsets_none_asks_nothing(self):
        document = self.family()
        self.assertEqual(self.asked(document, rules(bequest_offsets='none')), [])
        result = run(document, rules(bequest_offsets='none'), fill=False)
        self.assertEqual(shares(result)['G'], F(2, 9))

    def test_nothing_asked_without_bequest_rules_branches_or_a_valid_family(self):
        self.assertEqual(self.asked(self.family(), school_rule_set('hanafi')), [])
        plain = doc([('W', 'wife', 'alive'), ('X', 'son', 'alive')], ['W', 'X'])
        self.assertEqual(self.asked(plain, rules()), [])
        broken = self.family()
        broken['edges'].append({'kind': 'parent_of', 'from': 'S', 'to': 'X'})
        self.assertEqual(self.asked(broken, rules()), [])

    def test_a_family_refused_by_an_answered_fact_asks_no_offsets(self):
        family = c.parse_family(self.family())
        self.assertEqual(len(offset_questions(answer_all(family, rules()), rules())), 5)
        self.assertEqual(offset_questions(answer_all(family, rules(), pregnancy=True), rules()), ())

    def test_a_dropped_branch_asks_nothing(self):
        document = doc([('X', 'son', 'alive'), ('S', 'son', 'died_before_or_with'), ('GG', 'son_of_son_of_son', 'alive'),
                        ('P', 'son_of_son', 'died_before_or_with')], ['X'],
                       [('parent_of', 'S', 'P'), ('parent_of', 'P', 'GG')])
        self.assertEqual(self.asked(document, rules(bequest_son_line_depth=1)), [])


class LineageTests(unittest.TestCase):
    def test_impossible_lineage(self):
        wrong = doc([('X', 'son', 'alive'), ('S', 'son', 'died_before_or_with'), ('N', 'son_of_daughter', 'alive')],
                    ['X'], [('parent_of', 'S', 'N')])
        self.assertEqual(refusal(wrong, rules()), 'invalid_family')
        none = doc([('X', 'son', 'alive'), ('S', 'son', 'died_before_or_with'), ('N', 'spouse_f', 'alive')],
                   ['X'], [('parent_of', 'S', 'N'), ('spouse_of', 'N', 'S')])
        self.assertEqual(refusal(none, rules()), 'invalid_family')

    def test_an_impossible_edge_below_a_living_leaf(self):
        document = doc([('X', 'son', 'alive'), ('S', 'son', 'died_before_or_with'), ('G', 'son_of_son', 'alive'),
                        ('B', 'brother', 'alive')], ['X'], [('parent_of', 'S', 'G'), ('parent_of', 'G', 'B')])
        self.assertEqual(refusal(document, rules()), 'invalid_family')

    def test_two_paths(self):
        document = doc([('X', 'son', 'alive'), ('S1', 'son', 'died_before_or_with'), ('S2', 'son', 'died_before_or_with'),
                        ('G', 'son_of_son', 'alive')], ['X'], [('parent_of', 'S1', 'G'), ('parent_of', 'S2', 'G')])
        self.assertEqual(refusal(document, rules()), 'invalid_family')

    def test_a_repeated_edge_is_one_path(self):
        document = cap_split()
        document['edges'] = document['edges'] + document['edges']
        self.assertEqual(shares(run(document, rules()))['G'], F(2, 9))


class DeathOrderTests(unittest.TestCase):
    def test_died_later_beneficiary_passes_the_bequest_on(self):
        document = cap_split()
        document['persons'][3]['status'], document['persons'][3]['death_order'] = 'died_later', 2
        document['persons'].append(p('K', 'son'))
        document['persons'][-1]['relationship'] = 'son'
        document['estates'].append({'order': 2, 'deceased': 'G', 'heirs': [{'person': 'K', 'relationship': 'son'}]})
        result = run(document, rules())
        layer = result.layers[0]
        self.assertEqual(layer.inherited, F(2, 9))
        final = final_shares(result)
        self.assertEqual(final['K'], F(2, 9))
        self.assertEqual(sum(final.values()) + result.unallocated, 1)
        self.assertNotIn('G', final)

    def test_a_non_heir_beneficiary_may_have_a_later_estate(self):
        document = doc([('X', 'son', 'alive'), ('S', 'son', 'died_before_or_with'), ('G', 'son_of_son', 'died_later', 2),
                        ('K', 'son', 'alive')], ['X'], [('parent_of', 'S', 'G')],
                       later=[{'order': 2, 'deceased': 'G', 'heirs': [{'person': 'K', 'relationship': 'son'}]}])
        result = run(document, rules())
        self.assertEqual(result.layers[0].inherited, F(1, 3))
        self.assertEqual(final_shares(result)['K'], F(1, 3))

    def test_a_later_estate_of_a_stranger_is_still_refused(self):
        document = doc([('X', 'son', 'alive'), ('S', 'son', 'died_before_or_with'), ('G', 'son_of_son', 'alive'),
                        ('Z', 'brother', 'died_later', 2), ('K', 'son', 'alive')], ['X'], [('parent_of', 'S', 'G')],
                       later=[{'order': 2, 'deceased': 'Z', 'heirs': [{'person': 'K', 'relationship': 'son'}]}])
        self.assertEqual(refusal(document, rules()), 'manasikhat_unsupported')


class RuleSetTests(unittest.TestCase):
    def test_all_or_none(self):
        values = dict(BASE)
        del values['bequest_cap']
        with self.assertRaises(c.ContractError):
            parse_preset({'schema_version': 1, 'id': 'zz', 'version': '2026-01-01', 'default_school': 'hanafi',
                          'default_currency': 'SAR', 'settings': {}, 'rules': values,
                          'citations': {k: CITE for k in values}, 'reviewed_by': None, 'reviewed_on': None})

    def test_the_inherited_rule_is_optional_but_needs_the_others(self):
        self.assertIsNone(rules().bequest['bequest_excluded_if_inherited'])
        self.assertEqual(rules(bequest_excluded_if_inherited='at_least_share').bequest['bequest_excluded_if_inherited'],
                         'at_least_share')
        with self.assertRaises(c.ContractError):
            rules(bequest_excluded_if_inherited='any')
        with self.assertRaises(c.ContractError):
            RuleSet('hanafi', {**school_rule_set('hanafi').rules, 'bequest_excluded_if_inherited': 'at_least_share'}, {})

    def test_an_excluded_root_is_asked_no_other_child_question_under_two_phase(self):
        rule_set = rules(bequest_method='two_phase', bequest_excluded_if_inherited='at_least_share')
        family = c.parse_family(doc(
            [('X', 'son', 'alive'), ('S', 'son', 'died_before_or_with'), ('G', 'son_of_son', 'alive')],
            ['X', 'G'], [('parent_of', 'S', 'G')]))

        def asked(*answers):
            return [f.question for f in fact_questions(replace(family, answers=answers), rule_set)
                    if f.question.startswith('child_')]

        self.assertEqual(asked(), ['child_spouse_alive', 'child_parent_alive', 'child_already_inherited'])
        said = Answer('child_already_inherited', 'S', True)
        self.assertEqual(asked(said), ['child_already_inherited'])
        # a stored refusing answer is kept but no longer read
        estate_facts = tuple(a for a in answer_all(family, rule_set).answers if not a.question.startswith('child_'))
        answers = (*estate_facts, Answer('child_parent_alive', 'S', True), said)
        self.assertEqual(calculate(replace(family, answers=answers), rule_set).status, 'calculated')

    def test_values_are_checked(self):
        for key, bad in (('bequest_son_line_depth', 0), ('bequest_son_line_depth', True), ('bequest_son_line_depth', 'deep'),
                         ('bequest_method', 'three_pass'), ('bequest_excluded_if_heir', 'yes'), ('bequest_cap', 'half')):
            with self.subTest(key=key, bad=bad), self.assertRaises(c.ContractError):
                rules(**{key: bad})

    def test_schools_have_no_bequest(self):
        for school in ('hanafi', 'maliki', 'shafii', 'hanbali'):
            self.assertIsNone(school_rule_set(school).bequest)
        self.assertEqual(rules().bequest['bequest_cap'], 'one_third')
        self.assertIsInstance(rules(), RuleSet)

    def test_gifts_under_a_school_are_still_refused(self):
        for rule_set in (school_rule_set('hanafi'), parse_preset({
                'schema_version': 1, 'id': 'zz', 'version': '2026-01-01', 'default_school': 'hanbali',
                'default_currency': 'SAR', 'settings': {}, 'rules': {'spouse_radd': 'last'},
                'citations': {'spouse_radd': CITE}, 'reviewed_by': None, 'reviewed_on': None})):
            self.assertEqual(refusal(cap_split(amount=900, gifts=[('G', 1)]), rule_set), 'invalid_family')

    def test_bequest_family_under_a_school_gives_the_ordinary_answer(self):
        document = cap_split()
        result = run(document, school_rule_set('hanafi'))
        self.assertEqual(shares(result), {'W': F(1, 8), 'X': F(7, 8), 'G': 0, 'H': 0})
        self.assertNotIn('obligatory_bequest', repr(result))


class PropertyTests(unittest.TestCase):
    def test_permutations_change_no_share(self):
        document = doc([('W', 'wife', 'alive'), ('X', 'son', 'alive'), ('S', 'son', 'died_before_or_with'),
                        ('A', 'son_of_son', 'alive'), ('P', 'son_of_son', 'died_before_or_with'),
                        ('A1', 'son_of_son_of_son', 'alive'), ('P1', 'daughter_of_son_of_son', 'alive'),
                        ('S2', 'son', 'died_before_or_with'), ('G2', 'daughter_of_son', 'alive')],
                       ['W', 'X', 'A', 'G2'],
                       [('parent_of', 'S', 'A'), ('parent_of', 'S', 'P'), ('parent_of', 'A', 'A1'),
                        ('parent_of', 'P', 'P1'), ('parent_of', 'S2', 'G2')],
                       gifts=[('S', 5), ('P1', 7)], bequests=[('G2', 3)], amount=720)
        for method, split in itertools.product(('two_pass', 'two_phase'), ('male_double', 'equal')):
            rule_set = rules(bequest_method=method, bequest_split=split)
            expected = run(document, rule_set)
            self.assertEqual(expected.status, 'calculated')
            self.assertEqual(sum(shares(expected).values()) + expected.unallocated, 1)
            base = expected.steps[0].params['base'].value
            for a in expected.allocations:
                if a.kind != 'blocked':
                    self.assertEqual((a.share * base).denominator, 1)
            self.assertEqual(parse_result(dump_result(expected)), expected)
            generator = random.Random(7)
            for _ in range(8):
                shuffled = copy.deepcopy(document)
                for key in ('persons', 'edges'):
                    generator.shuffle(shuffled[key])
                generator.shuffle(shuffled['estates'][0]['heirs'])
                self.assertEqual(shares(run(shuffled, rule_set)), shares(expected))


class PurityTests(unittest.TestCase):
    def test_the_step_names_no_country(self):
        from pathlib import Path
        text = (Path(__file__).resolve().parent.parent / 'bequest.py').read_text(encoding='utf-8').lower()
        for word in ('egypt', 'morocco', 'saudi', 'lebanon', "'eg'", "'ma'", "'sa'", "'lb'"):
            self.assertNotIn(word, text)


if __name__ == '__main__':
    unittest.main()
