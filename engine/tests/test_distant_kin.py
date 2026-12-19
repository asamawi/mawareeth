"""The relationships reached by descendants and distant-kin rules (story 14.3).

Every Saudi-shaped expectation is a derived fixture: derived from research [8] arts. 232-236; membership
[TO CONFIRM] at the owner gate. They are never School known answers. A School refuses distant kin."""
import copy
import random
import unittest
from fractions import Fraction as F

from engine import (RuleSet, calculate as _calculate, evaluate as _evaluate, school_rule_set, parse_preset)
from engine import contracts as c
from engine import queries as q
from engine.contracts import codes, dump_result, parse_result
from engine.kinship import RELATIONSHIP_GENDERS, SECOND_OF
from engine.single import Refused, solve
from engine.tests.test_core import SCHOOLS, answering, family, family_document, person
from engine.tests.test_country_rules import CITE, preset
from engine.tests.test_layered import layered_document

SUNNI = codes.SUNNI_SCHOOLS
NEW = ('maternal_grandfather', 'son_of_daughter', 'daughter_of_daughter', 'son_of_son_of_son',
       'daughter_of_son_of_son', 'paternal_aunt', 'maternal_uncle', 'maternal_aunt')
DISTANT = ('son_of_daughter', 'daughter_of_daughter', 'maternal_grandfather', 'paternal_aunt', 'maternal_uncle',
           'maternal_aunt')

# derived from research [8] arts. 232-236; membership [TO CONFIRM] at the owner gate
calculate, evaluate = answering(_calculate), answering(_evaluate)
SA = preset(grandfather_with_siblings='blocks', mushtaraka=False, akdariyya=False, spouse_radd='last',
            distant_kin='tanzil_equal')
# a Hanafi-default (Lebanon-shaped) rule set: every arithmetic override off, distant kin as the School has them
LB = preset('hanafi', distant_kin='refused')
JO = preset('hanafi', spouse_radd='before_distant_kin', distant_kin='ranked_classes')


def shares(rule_set, rels):
    result = calculate(family(rels), rule_set)
    assert result.status == 'calculated', result
    return [a.share for a in result.allocations], result


def refusal(rule_set, rels):
    return calculate(family(rels), rule_set)


def linked_document(rels, parents):
    """A family whose daughters died before the deceased: `parents` maps a heir index to the dead daughter's id."""
    doc = family_document(rels)
    for pid in sorted(set(parents.values())):
        doc['persons'].append({'id': pid, 'gender': 'female', 'name': None, 'relationship': 'daughter',
                               'status': 'died_before_or_with', 'death_order': None})
    for index, pid in parents.items():
        doc['edges'].append({'kind': 'parent_of', 'from': pid, 'to': f'h{index}'})
    return doc


class VocabularyTests(unittest.TestCase):
    def test_new_codes_are_appended_in_order(self):
        self.assertEqual(codes.RELATIONSHIPS[-8:], NEW)
        self.assertEqual(tuple(RELATIONSHIP_GENDERS), codes.RELATIONSHIPS)
        self.assertEqual(SECOND_OF['maternal_grandfather'], 'second_maternal_grandfather')

    def test_distant_kin_rule_key(self):
        for school in SCHOOLS:
            self.assertEqual(school_rule_set(school).rules['distant_kin'], 'refused')
        self.assertEqual(SA.rules['distant_kin'], 'tanzil_equal')
        with self.assertRaises(c.ContractError):
            RuleSet('hanbali', {**school_rule_set('hanbali').rules, 'distant_kin': 'ranked'}, {})
        with self.assertRaises(c.ContractError):
            preset(distant_kin='computed')

    def test_a_second_maternal_grandfather_is_impossible(self):
        options = q.relationship_options(family(['maternal_grandfather']), school_rule_set('hanbali'))
        self.assertEqual(options.impossible['maternal_grandfather'], 'second_maternal_grandfather')
        refused = calculate(family(['maternal_grandfather', 'maternal_grandfather']), SA)
        self.assertEqual(refused.refusal, 'invalid_family')


class DistantKinTests(unittest.TestCase):
    def test_wife_and_daughters_son(self):
        got, result = shares(SA, ['wife', 'son_of_daughter'])
        self.assertEqual(got, [F(1, 4), F(3, 4)])
        self.assertEqual([a.rule for a in result.allocations], ['fixed', 'distant_kin'])
        self.assertEqual(result.allocations[1].condition, 'in_place_of_daughter')
        self.assertEqual(result.allocations[1].kind, 'residue')
        self.assertEqual(result.unallocated, 0)
        self.assertEqual(parse_result(dump_result(result)), result)
        evaluation = evaluate(family(['wife', 'son_of_daughter']), SA)
        self.assertIsNone(evaluation.table)

    def test_schools_refuse_distant_kin(self):
        for school in SUNNI:
            with self.subTest(school=school):
                result = refusal(school_rule_set(school), ['wife', 'son_of_daughter'])
                self.assertEqual((result.status, result.refusal, result.allocations),
                                 ('refused', 'distant_kin_unsupported', ()))
        self.assertEqual(refusal(LB, ['wife', 'son_of_daughter']).refusal, 'distant_kin_unsupported')
        self.assertEqual(refusal(school_rule_set('jafari'), ['son_of_daughter']).refusal, 'school_not_supported')
        for rel in NEW:
            self.assertEqual(refusal(school_rule_set('jafari'), [rel]).refusal, 'school_not_supported')

    def test_children_of_one_daughter_unlinked(self):
        self.assertEqual(shares(SA, ['son_of_daughter', 'daughter_of_daughter'])[0], [F(1, 2), F(1, 2)])

    def test_children_of_two_daughters(self):
        doc = linked_document(['son_of_daughter', 'daughter_of_daughter', 'daughter_of_daughter'],
                              {0: 'd1', 1: 'd2', 2: 'd2'})
        result = calculate(c.parse_family(doc), SA)
        self.assertEqual([a.share for a in result.allocations], [F(1, 2), F(1, 4), F(1, 4)])
        # the same children under one daughter share equally
        doc = linked_document(['son_of_daughter', 'daughter_of_daughter', 'daughter_of_daughter'],
                              {0: 'd1', 1: 'd1', 2: 'd1'})
        self.assertEqual([a.share for a in calculate(c.parse_family(doc), SA).allocations], [F(1, 3)] * 3)

    def test_children_of_two_daughters_with_a_spouse(self):
        doc = linked_document(['husband', 'son_of_daughter', 'son_of_daughter'], {1: 'd1', 2: 'd2'})
        self.assertEqual([a.share for a in calculate(c.parse_family(doc), SA).allocations],
                         [F(1, 2), F(1, 4), F(1, 4)])

    def test_cross_class(self):
        self.assertEqual(shares(SA, ['daughter_of_daughter', 'maternal_grandfather'])[0], [F(3, 4), F(1, 4)])
        self.assertEqual(shares(SA, ['paternal_aunt', 'maternal_uncle'])[0], [F(2, 3), F(1, 3)])

    def test_nearer_in_class(self):
        got, result = shares(SA, ['maternal_grandfather', 'maternal_uncle', 'maternal_aunt'])
        self.assertEqual(got, [F(1), F(0), F(0)])
        self.assertEqual([a.blocked_by for a in result.allocations], [None, 'nearer_distant_kin', 'nearer_distant_kin'])
        self.assertEqual([a.kind for a in result.allocations], ['residue', 'blocked', 'blocked'])
        self.assertEqual(shares(SA, ['maternal_uncle', 'maternal_aunt'])[0], [F(1, 2), F(1, 2)])

    def test_no_radd_to_a_spouse_after_distant_kin(self):
        self.assertEqual(shares(SA, ['husband', 'paternal_aunt'])[0], [F(1, 2), F(1, 2)])
        self.assertEqual(shares(SA, ['wife', 'wife', 'maternal_aunt'])[0], [F(1, 8), F(1, 8), F(3, 4)])
        # without distant kin the spouse-last radd still applies
        self.assertEqual(shares(SA, ['husband'])[0], [F(1)])

    def test_distant_kin_blocked_by_ordinary_heirs(self):
        for rule_set in (SA, LB, *(school_rule_set(s) for s in SUNNI)):
            for rels, expected in ((['mother', 'maternal_uncle'], [F(1), F(0)]),
                                   (['daughter', 'son_of_daughter'], [F(1), F(0)]),
                                   (['son', 'son_of_daughter', 'paternal_aunt'], [F(1), F(0), F(0)])):
                with self.subTest(rule_set=rule_set.school, rels=rels):
                    got, result = shares(rule_set, rels)
                    self.assertEqual(got, expected)
                    self.assertEqual(result.allocations[1].blocked_by, 'heirs')
        # a spouse does not block them
        self.assertEqual(shares(SA, ['wife', 'maternal_uncle'])[0], [F(1, 4), F(3, 4)])

    def test_blocked_ordinary_relative_does_not_count(self):
        # the brother is blocked by the son, and the son by nobody: the distant relative stays blocked
        got, _result = shares(SA, ['son', 'brother', 'maternal_uncle'])
        self.assertEqual(got, [F(1), F(0), F(0)])

    def test_a_refusal_in_a_later_estate_refuses_the_whole_result(self):
        doc = layered_document([('W', 'wife'), ('S', 'son')], [('S', [('V', 'wife'), ('X', 'son_of_daughter')])])
        for school in SUNNI:
            result = calculate(c.parse_family(doc), school_rule_set(school))
            self.assertEqual((result.status, result.refusal, result.allocations, result.layers),
                             ('refused', 'distant_kin_unsupported', (), ()))
        result = calculate(c.parse_family(doc), SA)
        self.assertEqual(result.status, 'calculated')
        self.assertEqual([a.share for a in result.layers[0].allocations], [F(1, 4), F(3, 4)])
        self.assertEqual(parse_result(dump_result(result)), result)

    def test_later_estate_places_follow_the_later_deceaseds_own_daughters(self):
        doc = layered_document([('S', 'son')], [('S', [('K1', 'son_of_daughter'), ('K2', 'daughter_of_daughter'),
                                                       ('K3', 'daughter_of_daughter')])])
        # the later deceased's daughters carry root codes of their own, not `daughter`
        for pid in ('D1', 'D2'):
            doc['persons'].append({'id': pid, 'gender': 'female', 'name': None, 'relationship': 'daughter_of_son',
                                   'status': 'died_before_or_with', 'death_order': None})
        doc['edges'] = [{'kind': 'parent_of', 'from': a, 'to': b} for a, b in (
            ('S', 'D1'), ('S', 'D2'), ('D1', 'K1'), ('D2', 'K2'), ('D2', 'K3'))]
        result = calculate(c.parse_family(doc), SA)
        self.assertEqual(result.status, 'calculated')
        self.assertEqual([a.share for a in result.layers[0].allocations], [F(1, 2), F(1, 4), F(1, 4)])

    def test_predeceased_daughter_gets_no_share(self):
        doc = linked_document(['wife', 'son_of_daughter'], {1: 'd1'})
        result = calculate(c.parse_family(doc), SA)
        self.assertEqual({a.person for a in result.allocations}, {'h0', 'h1'})

    def test_evidence_is_deterministic(self):
        self.assertEqual(evaluate(family(['wife', 'son_of_daughter']), SA).proof,
                         evaluate(family(['wife', 'son_of_daughter']), SA).proof)


class SonsLineTests(unittest.TestCase):
    def test_every_sunni_school(self):
        cases = (
            (['son_of_son_of_son', 'daughter'], [F(1, 2), F(1, 2)]),
            (['son_of_son', 'son_of_son_of_son', 'daughter_of_son_of_son'], [F(1), F(0), F(0)]),
            (['son', 'son_of_son_of_son', 'daughter_of_son_of_son'], [F(1), F(0), F(0)]),
            (['daughter', 'daughter_of_son_of_son', 'father'], [F(1, 2), F(1, 6), F(1, 3)]),
            (['daughter', 'daughter', 'daughter_of_son_of_son', 'brother'], [F(1, 3), F(1, 3), F(0), F(1, 3)]),
            (['daughter', 'daughter', 'daughter_of_son', 'son_of_son_of_son'], [F(1, 3), F(1, 3), F(1, 9), F(2, 9)]),
        )
        rule_sets = {**{school: school_rule_set(school) for school in SUNNI}, 'SA': SA, 'LB': LB}
        for name, rule_set in rule_sets.items():
            for rels, expected in cases:
                with self.subTest(rules=name, rels=rels):
                    self.assertEqual(shares(rule_set, rels)[0], expected)

    def test_great_granddaughters(self):
        rule_set = school_rule_set('hanbali')
        # alone, the great-granddaughter takes 1/2 and the rest comes back to her by radd
        self.assertEqual(shares(rule_set, ['daughter_of_son_of_son'])[0], [F(1)])
        self.assertEqual(shares(rule_set, ['daughter_of_son_of_son'] * 2)[0], [F(1, 2)] * 2)
        self.assertEqual(shares(rule_set, ['daughter_of_son', 'daughter_of_son_of_son'])[0], [F(3, 4), F(1, 4)])
        self.assertEqual(shares(rule_set, ['daughter_of_son', 'daughter_of_son', 'daughter_of_son_of_son'])[0],
                         [F(1, 2), F(1, 2), F(0)])
        self.assertEqual(shares(rule_set, ['daughter_of_son_of_son', 'father', 'husband'])[0],
                         [F(1, 2), F(1, 4), F(1, 4)])
        self.assertEqual(shares(rule_set, ['son_of_son_of_son', 'daughter_of_son_of_son'])[0], [F(2, 3), F(1, 3)])

    def test_descendants_count_for_other_heirs(self):
        rule_set = school_rule_set('hanafi')
        self.assertEqual(shares(rule_set, ['mother', 'brother', 'son_of_son_of_son'])[0], [F(1, 6), F(0), F(5, 6)])
        self.assertEqual(shares(rule_set, ['wife', 'son_of_son_of_son'])[0], [F(1, 8), F(7, 8)])
        self.assertEqual(shares(rule_set, ['wife', 'daughter_of_son_of_son'])[0], [F(1, 8), F(7, 8)])


class KinshipMirrorTests(unittest.TestCase):
    def test_solver_consistency_under_both_distant_kin_rules(self):
        rng = random.Random(143)
        pool = codes.RELATIONSHIPS
        families = [(r,) for r in pool] + [tuple(rng.choices(pool, k=n)) for n in range(2, 5) for _ in range(250)]
        families += [tuple(rng.choices(DISTANT + ('wife', 'husband', 'mother', 'daughter'), k=n))
                     for n in range(1, 5) for _ in range(120)]
        for rules in (school_rule_set('hanbali'), school_rule_set('hanafi'), SA, LB, JO):
            for rels in families:
                options = q.relationship_options(family(rels), rules)
                for rel in pool:
                    if rel in options.impossible or rel not in DISTANT + ('son_of_son_of_son', 'daughter_of_son_of_son'):
                        continue
                    entries = [(f'h{i}', r) for i, r in enumerate(rels)] + [('candidate', rel)]
                    try:
                        solved = solve(entries, rules.rules)
                    except Refused as refusal:
                        self.assertEqual(refusal.reason, 'distant_kin_unsupported')
                        self.assertNotIn(rel, options.blocked)
                        continue
                    heir = next(h for h in solved.heirs if h.id == 'candidate')
                    self.assertEqual(rel in options.blocked, heir.blocked, (rules.school, rels, rel))

    def test_blocked_flags(self):
        sa = q.relationship_options(family(['maternal_grandfather']), SA)
        self.assertEqual({'maternal_uncle', 'maternal_aunt'} & set(sa.blocked), {'maternal_uncle', 'maternal_aunt'})
        self.assertNotIn('paternal_aunt', sa.blocked)
        hanbali = q.relationship_options(family(['maternal_grandfather']), school_rule_set('hanbali'))
        self.assertFalse(set(DISTANT) & set(hanbali.blocked))
        mother = q.relationship_options(family(['mother']), school_rule_set('hanbali'))
        self.assertTrue(set(DISTANT) <= set(mother.blocked))
        jafari = q.relationship_options(family(['mother']), school_rule_set('jafari'))
        self.assertEqual(jafari.blocked, ())

    def test_placement_anchors(self):
        doc = linked_document(['wife'], {})
        doc['persons'].append({'id': 'd1', 'gender': 'female', 'name': None, 'relationship': 'daughter',
                               'status': 'died_before_or_with', 'death_order': None})
        found = q.placement_options(c.parse_family(doc), SA, deceased_gender='male')
        self.assertEqual([(p.relationship, p.link) for p in found['d1']],
                         [('son_of_daughter', 'child'), ('daughter_of_daughter', 'child')])
        mother = q.placement_options(family(['mother']), SA, deceased_gender='male')['h0']
        self.assertIn(('maternal_grandfather', 'parent'), [(p.relationship, p.link) for p in mother])
        grandfather = q.placement_options(family(['grandfather']), SA, deceased_gender='male')['h0']
        self.assertIn(('paternal_aunt', 'child'), [(p.relationship, p.link) for p in grandfather])
        for anchor in ('maternal_grandfather', 'maternal_grandmother'):
            found = q.placement_options(family([anchor]), SA, deceased_gender='male')['h0']
            self.assertEqual([(p.relationship, p.link) for p in found],
                             [('maternal_uncle', 'child'), ('maternal_aunt', 'child')])
        son_of_son = q.placement_options(family(['son_of_son']), SA, deceased_gender='male')['h0']
        self.assertEqual([p.relationship for p in son_of_son], ['son_of_son_of_son', 'daughter_of_son_of_son'])


class PersonStatusTests(unittest.TestCase):
    def test_gender_must_match(self):
        doc = family_document(['son_of_daughter'])
        doc['persons'][0]['gender'] = 'female'
        self.assertEqual(calculate(c.parse_family(doc), SA).refusal, 'invalid_family')
        for rel in NEW:
            self.assertEqual(person('x', rel)['gender'], RELATIONSHIP_GENDERS[rel])


if __name__ == '__main__':
    unittest.main()
