"""The two generic rule values the Egyptian law needs: `grandfather_with_siblings = by_siblings_present` and
`distant_kin = ranked_classes`. They run here under an inline rule set (Hanafi defaults plus the value), never
the Egypt file, and are keyed only on the rule value.

Every expectation is derived from the Egypt research (Law 77/1943 arts. 22 and 30-31); the art. 22 case
reading is an owner decision and is confirmed at the owner gate. They are never School known answers."""
import tomllib
import unittest
from pathlib import Path
from fractions import Fraction as F

from engine import calculate, parse_preset, school_rule_set
from engine.contracts import ContractError, codes, dump_result, parse_result
from engine.single import Refused, solve
from engine.tests.test_core import SCHOOLS, answer_all, family
from engine.tests.test_country_rules import SA, preset

def _zz():
    path = Path(__file__).resolve().parents[2] / 'presets' / 'testing' / 'zz' / '2026-01-01.toml'
    data = tomllib.loads(path.read_text(encoding='utf-8'))
    return parse_preset({'reviewed_by': None, 'reviewed_on': None, **data})


ZZ = _zz()
EG = preset('hanafi', grandfather_with_siblings='by_siblings_present', akdariyya=False, mushtaraka=False,
            spouse_radd='last', radd_position='radd', distant_kin='ranked_classes')
GF = preset('hanafi', grandfather_with_siblings='by_siblings_present')
RANKED = preset('hanafi', distant_kin='ranked_classes', spouse_radd='last')
TANZIL = preset('hanbali', distant_kin='tanzil_equal')


def run(rule_set, rels):
    result = calculate(answer_all(family(rels), rule_set), rule_set)
    assert result.status == 'calculated', result
    return [a.share for a in result.allocations], result


def shares(rule_set, rels):
    return run(rule_set, rels)[0]


def reversed_shares(rule_set, rels):
    """The same shares with the relationships entered in the opposite order, listed in the original order."""
    return list(reversed(shares(rule_set, list(reversed(rels)))))


# What every School, the Saudi-shaped set and the zz fixture gave for these families before the two values existed.
BASELINE = {
    ('hanafi', ('daughter', 'grandfather', 'sister')): ['1/2', '1/2', '0'],
    ('hanafi', ('grandfather', 'brother')): ['1', '0'],
    ('hanafi', ('grandfather', 'brother', 'paternal_brother')): ['1', '0', '0'],
    ('hanafi', ('grandfather', 'paternal_sister')): ['1', '0'],
    ('hanafi', ('grandfather', 'sister')): ['1', '0'],
    ('hanafi', ('grandfather', 'sister', 'paternal_brother')): ['1', '0', '0'],
    ('hanafi', ('grandfather', 'sister', 'paternal_sister')): ['1', '0', '0'],
    ('hanafi', ('grandfather', 'sister', 'sister')): ['1', '0', '0'],
    ('hanafi', ('husband', 'mother', 'grandfather', 'brother', 'brother')): ['1/2', '1/6', '1/3', '0', '0'],
    ('hanafi', ('husband', 'mother', 'grandfather', 'sister')): ['1/2', '1/3', '1/6', '0'],
    ('hanafi', ('husband', 'paternal_aunt', 'maternal_uncle')): 'distant_kin_unsupported',
    ('hanafi', ('maternal_grandfather', 'paternal_aunt')): 'distant_kin_unsupported',
    ('hanafi', ('maternal_grandfather', 'son_of_daughter')): 'distant_kin_unsupported',
    ('hanafi', ('paternal_aunt', 'maternal_uncle', 'maternal_aunt')): 'distant_kin_unsupported',
    ('hanafi', ('son_of_daughter', 'daughter_of_daughter')): 'distant_kin_unsupported',
    ('hanafi', ('wife',)): ['1/4'],
    ('hanafi', ('wife', 'son_of_daughter')): 'distant_kin_unsupported',
    ('hanbali', ('daughter', 'grandfather', 'sister')): ['1/2', '1/3', '1/6'],
    ('hanbali', ('grandfather', 'brother')): ['1/2', '1/2'],
    ('hanbali', ('grandfather', 'brother', 'paternal_brother')): ['1/3', '2/3', '0'],
    ('hanbali', ('grandfather', 'paternal_sister')): ['2/3', '1/3'],
    ('hanbali', ('grandfather', 'sister')): ['2/3', '1/3'],
    ('hanbali', ('grandfather', 'sister', 'paternal_brother')): ['2/5', '1/2', '1/10'],
    ('hanbali', ('grandfather', 'sister', 'paternal_sister')): ['1/2', '1/2', '0'],
    ('hanbali', ('grandfather', 'sister', 'sister')): ['1/2', '1/4', '1/4'],
    ('hanbali', ('husband', 'mother', 'grandfather', 'brother', 'brother')): ['1/2', '1/6', '1/6', '1/12', '1/12'],
    ('hanbali', ('husband', 'mother', 'grandfather', 'sister')): ['1/3', '2/9', '8/27', '4/27'],
    ('hanbali', ('husband', 'paternal_aunt', 'maternal_uncle')): 'distant_kin_unsupported',
    ('hanbali', ('maternal_grandfather', 'paternal_aunt')): 'distant_kin_unsupported',
    ('hanbali', ('maternal_grandfather', 'son_of_daughter')): 'distant_kin_unsupported',
    ('hanbali', ('paternal_aunt', 'maternal_uncle', 'maternal_aunt')): 'distant_kin_unsupported',
    ('hanbali', ('son_of_daughter', 'daughter_of_daughter')): 'distant_kin_unsupported',
    ('hanbali', ('wife',)): ['1/4'],
    ('hanbali', ('wife', 'son_of_daughter')): 'distant_kin_unsupported',
    ('maliki', ('daughter', 'grandfather', 'sister')): ['1/2', '1/3', '1/6'],
    ('maliki', ('grandfather', 'brother')): ['1/2', '1/2'],
    ('maliki', ('grandfather', 'brother', 'paternal_brother')): ['1/3', '2/3', '0'],
    ('maliki', ('grandfather', 'paternal_sister')): ['2/3', '1/3'],
    ('maliki', ('grandfather', 'sister')): ['2/3', '1/3'],
    ('maliki', ('grandfather', 'sister', 'paternal_brother')): ['2/5', '1/2', '1/10'],
    ('maliki', ('grandfather', 'sister', 'paternal_sister')): ['1/2', '1/2', '0'],
    ('maliki', ('grandfather', 'sister', 'sister')): ['1/2', '1/4', '1/4'],
    ('maliki', ('husband', 'mother', 'grandfather', 'brother', 'brother')): ['1/2', '1/6', '1/6', '1/12', '1/12'],
    ('maliki', ('husband', 'mother', 'grandfather', 'sister')): ['1/3', '2/9', '8/27', '4/27'],
    ('maliki', ('husband', 'paternal_aunt', 'maternal_uncle')): 'distant_kin_unsupported',
    ('maliki', ('maternal_grandfather', 'paternal_aunt')): 'distant_kin_unsupported',
    ('maliki', ('maternal_grandfather', 'son_of_daughter')): 'distant_kin_unsupported',
    ('maliki', ('paternal_aunt', 'maternal_uncle', 'maternal_aunt')): 'distant_kin_unsupported',
    ('maliki', ('son_of_daughter', 'daughter_of_daughter')): 'distant_kin_unsupported',
    ('maliki', ('wife',)): ['1/4'],
    ('maliki', ('wife', 'son_of_daughter')): 'distant_kin_unsupported',
    ('sa', ('daughter', 'grandfather', 'sister')): ['1/2', '1/2', '0'],
    ('sa', ('grandfather', 'brother')): ['1', '0'],
    ('sa', ('grandfather', 'brother', 'paternal_brother')): ['1', '0', '0'],
    ('sa', ('grandfather', 'paternal_sister')): ['1', '0'],
    ('sa', ('grandfather', 'sister')): ['1', '0'],
    ('sa', ('grandfather', 'sister', 'paternal_brother')): ['1', '0', '0'],
    ('sa', ('grandfather', 'sister', 'paternal_sister')): ['1', '0', '0'],
    ('sa', ('grandfather', 'sister', 'sister')): ['1', '0', '0'],
    ('sa', ('husband', 'mother', 'grandfather', 'brother', 'brother')): ['1/2', '1/6', '1/3', '0', '0'],
    ('sa', ('husband', 'mother', 'grandfather', 'sister')): ['1/2', '1/3', '1/6', '0'],
    ('sa', ('husband', 'paternal_aunt', 'maternal_uncle')): 'distant_kin_unsupported',
    ('sa', ('maternal_grandfather', 'paternal_aunt')): 'distant_kin_unsupported',
    ('sa', ('maternal_grandfather', 'son_of_daughter')): 'distant_kin_unsupported',
    ('sa', ('paternal_aunt', 'maternal_uncle', 'maternal_aunt')): 'distant_kin_unsupported',
    ('sa', ('son_of_daughter', 'daughter_of_daughter')): 'distant_kin_unsupported',
    ('sa', ('wife',)): ['1'],
    ('sa', ('wife', 'son_of_daughter')): 'distant_kin_unsupported',
    ('shafii', ('daughter', 'grandfather', 'sister')): ['1/2', '1/3', '1/6'],
    ('shafii', ('grandfather', 'brother')): ['1/2', '1/2'],
    ('shafii', ('grandfather', 'brother', 'paternal_brother')): ['1/3', '2/3', '0'],
    ('shafii', ('grandfather', 'paternal_sister')): ['2/3', '1/3'],
    ('shafii', ('grandfather', 'sister')): ['2/3', '1/3'],
    ('shafii', ('grandfather', 'sister', 'paternal_brother')): ['2/5', '1/2', '1/10'],
    ('shafii', ('grandfather', 'sister', 'paternal_sister')): ['1/2', '1/2', '0'],
    ('shafii', ('grandfather', 'sister', 'sister')): ['1/2', '1/4', '1/4'],
    ('shafii', ('husband', 'mother', 'grandfather', 'brother', 'brother')): ['1/2', '1/6', '1/6', '1/12', '1/12'],
    ('shafii', ('husband', 'mother', 'grandfather', 'sister')): ['1/3', '2/9', '8/27', '4/27'],
    ('shafii', ('husband', 'paternal_aunt', 'maternal_uncle')): 'distant_kin_unsupported',
    ('shafii', ('maternal_grandfather', 'paternal_aunt')): 'distant_kin_unsupported',
    ('shafii', ('maternal_grandfather', 'son_of_daughter')): 'distant_kin_unsupported',
    ('shafii', ('paternal_aunt', 'maternal_uncle', 'maternal_aunt')): 'distant_kin_unsupported',
    ('shafii', ('son_of_daughter', 'daughter_of_daughter')): 'distant_kin_unsupported',
    ('shafii', ('wife',)): ['1/4'],
    ('shafii', ('wife', 'son_of_daughter')): 'distant_kin_unsupported',
    ('zz', ('daughter', 'grandfather', 'sister')): ['1/2', '1/3', '1/6'],
    ('zz', ('grandfather', 'brother')): ['1/2', '1/2'],
    ('zz', ('grandfather', 'brother', 'paternal_brother')): ['1/3', '2/3', '0'],
    ('zz', ('grandfather', 'paternal_sister')): ['2/3', '1/3'],
    ('zz', ('grandfather', 'sister')): ['2/3', '1/3'],
    ('zz', ('grandfather', 'sister', 'paternal_brother')): ['2/5', '1/2', '1/10'],
    ('zz', ('grandfather', 'sister', 'paternal_sister')): ['1/2', '1/2', '0'],
    ('zz', ('grandfather', 'sister', 'sister')): ['1/2', '1/4', '1/4'],
    ('zz', ('husband', 'mother', 'grandfather', 'brother', 'brother')): ['1/2', '1/6', '1/6', '1/12', '1/12'],
    ('zz', ('husband', 'mother', 'grandfather', 'sister')): ['1/3', '2/9', '8/27', '4/27'],
    ('zz', ('husband', 'paternal_aunt', 'maternal_uncle')): 'distant_kin_unsupported',
    ('zz', ('maternal_grandfather', 'paternal_aunt')): 'distant_kin_unsupported',
    ('zz', ('maternal_grandfather', 'son_of_daughter')): 'distant_kin_unsupported',
    ('zz', ('paternal_aunt', 'maternal_uncle', 'maternal_aunt')): 'distant_kin_unsupported',
    ('zz', ('son_of_daughter', 'daughter_of_daughter')): 'distant_kin_unsupported',
    ('zz', ('wife',)): 'no_heirs_unsupported',
    ('zz', ('wife', 'son_of_daughter')): 'distant_kin_unsupported',
}


def same_when_reversed(test, rule_set, rels):
    """The reversed entry gives, per relationship position, the same share, blocked_by, rule, condition and option."""
    forward = run(rule_set, rels)[1].allocations
    backward = list(reversed(run(rule_set, list(reversed(rels)))[1].allocations))
    test.assertEqual([(a.share, a.blocked_by, a.rule, a.condition, a.option, a.kind) for a in forward],
                     [(a.share, a.blocked_by, a.rule, a.condition, a.option, a.kind) for a in backward])


ART_22 = (
    # (family, shares, the grandfather's option)
    (['grandfather', 'brother'], [F(1, 2), F(1, 2)], 'muqasama'),
    (['grandfather', 'sister'], [F(1, 2), F(1, 2)], 'residue_after_shares'),
    (['grandfather', 'sister', 'sister'], [F(1, 3), F(1, 3), F(1, 3)], 'residue_after_shares'),
    (['daughter', 'grandfather', 'sister'], [F(1, 2), F(1, 3), F(1, 6)], 'muqasama'),
    (['husband', 'mother', 'grandfather', 'brother', 'brother'], [F(1, 2), F(1, 6), F(1, 6), F(1, 12), F(1, 12)],
     'sixth_of_estate'),
    (['husband', 'mother', 'grandfather', 'sister'], [F(1, 3), F(2, 9), F(1, 9), F(1, 3)], 'sixth_of_estate'),
    (['grandfather', 'brother', 'paternal_brother'], [F(1, 2), F(1, 2), F(0)], 'muqasama'),
)


class GrandfatherBySiblingsPresentTests(unittest.TestCase):
    def test_the_value_is_accepted_and_needs_no_akdariyya(self):
        self.assertEqual(GF.rules['grandfather_with_siblings'], 'by_siblings_present')
        with self.assertRaises(ContractError):
            preset('hanafi', grandfather_with_siblings='by_sibling')
        for school in SCHOOLS:
            self.assertNotEqual(school_rule_set(school).rules['grandfather_with_siblings'], 'by_siblings_present')

    def test_art_22_rows(self):
        for rels, expected, option in ART_22:
            with self.subTest(rels=rels):
                got, result = run(EG, rels)
                self.assertEqual(got, expected)
                self.assertEqual(sum(got), 1)
                gf = result.allocations[rels.index('grandfather')]
                self.assertEqual((gf.rule, gf.condition, gf.option), ('grandfather_by_siblings_present', 'with_siblings', option))
                self.assertEqual(gf.kind, 'residue')
                self.assertEqual(parse_result(dump_result(result)), result)

    def test_entry_order_does_not_change_the_shares(self):
        for rels, expected, _option in ART_22:
            with self.subTest(rels=rels):
                self.assertEqual(reversed_shares(EG, rels), expected)
                same_when_reversed(self, EG, rels)

    def test_no_mu_adda_and_blocked_by(self):
        _got, result = run(EG, ['grandfather', 'brother', 'paternal_brother'])
        self.assertEqual([a.blocked_by for a in result.allocations], [None, None, 'brother'])
        self.assertEqual([a.kind for a in result.allocations], ['residue', 'residue', 'blocked'])

    def test_no_school_rule_tag_and_no_akdariyya(self):
        _got, result = run(EG, ['husband', 'mother', 'grandfather', 'sister'])
        self.assertNotIn('akdariyya', repr(result))
        self.assertEqual({a.school_rule for a in result.allocations}, {None})
        self.assertEqual(result.unallocated, 0)
        self.assertIn('awl', [step.step for step in result.steps])

    def test_paternal_siblings(self):
        # a full sister keeps a half and the paternal brother is residuary: the grandfather joins him
        got, _result = run(EG, ['grandfather', 'sister', 'paternal_brother'])
        self.assertEqual(got, [F(1, 4), F(1, 2), F(1, 4)])
        # a lone paternal sister has a fixed half, the grandfather the rest
        self.assertEqual(shares(EG, ['grandfather', 'paternal_sister']), [F(1, 2), F(1, 2)])
        # a full sister (half) and a paternal sister (a sixth): the grandfather has what is left
        self.assertEqual(shares(EG, ['grandfather', 'sister', 'paternal_sister']), [F(1, 3), F(1, 2), F(1, 6)])

    def test_the_floor_in_a_residuary_group_can_leave_the_siblings_nothing(self):
        got, result = run(EG, ['husband', 'mother', 'daughter', 'daughter', 'grandfather', 'sister'])
        # husband 1/4, mother 1/6, daughters 2/3: awl, the grandfather's sixth, the sister (residuary) nothing
        self.assertEqual(sum(got), 1)
        self.assertEqual(got[-1], F(0))
        sister = result.allocations[-1]
        self.assertEqual((sister.rule, sister.condition), ('residuary', 'estate_exhausted'))

    def test_a_father_or_male_descendant_keeps_the_ordinary_rules(self):
        self.assertEqual(shares(EG, ['father', 'grandfather', 'brother']), shares(school_rule_set('hanafi'),
                                                                                  ['father', 'grandfather', 'brother']))
        self.assertEqual(shares(EG, ['son', 'grandfather', 'brother']), shares(school_rule_set('hanafi'),
                                                                               ['son', 'grandfather', 'brother']))

    def test_a_grandfather_without_siblings_is_unchanged(self):
        for rels in (['grandfather'], ['daughter', 'grandfather'], ['wife', 'grandfather', 'maternal_brother']):
            with self.subTest(rels=rels):
                self.assertEqual(shares(EG, rels), shares(school_rule_set('hanafi'), rels))

    def test_the_other_values_are_unchanged(self):
        for rels in (['grandfather', 'brother'], ['husband', 'mother', 'grandfather', 'sister']):
            self.assertEqual(shares(SA, rels), shares(preset('hanafi', grandfather_with_siblings='blocks'), rels))

    def test_every_school_and_the_other_rule_sets_are_unchanged(self):
        sets = {school: school_rule_set(school) for school in ('hanafi', 'maliki', 'shafii', 'hanbali')}
        sets['sa'] = SA
        sets['zz'] = ZZ
        for (name, rels), expected in BASELINE.items():
            with self.subTest(rule_set=name, rels=rels):
                result = calculate(answer_all(family(list(rels)), sets[name]), sets[name])
                got = result.refusal if result.status == 'refused' else [str(a.share) for a in result.allocations]
                self.assertEqual(got, expected)



DISTANT_ROWS = (
    (['wife'], [F(1)], None),
    (['wife', 'son_of_daughter'], [F(1, 4), F(3, 4)], 'distant_class_1'),
    (['son_of_daughter', 'daughter_of_daughter'], [F(2, 3), F(1, 3)], 'distant_class_1'),
    (['maternal_grandfather', 'son_of_daughter'], [F(0), F(1)], 'distant_class_1'),
    (['maternal_grandfather', 'paternal_aunt'], [F(1), F(0)], 'distant_class_2'),
    (['paternal_aunt', 'maternal_uncle', 'maternal_aunt'], [F(2, 3), F(2, 9), F(1, 9)], 'distant_class_4'),
    (['husband', 'paternal_aunt', 'maternal_uncle'], [F(1, 2), F(1, 3), F(1, 6)], 'distant_class_4'),
    (['paternal_aunt', 'paternal_aunt'], [F(1, 2), F(1, 2)], 'distant_class_4'),
    (['maternal_uncle', 'maternal_aunt'], [F(2, 3), F(1, 3)], 'distant_class_4'),
    (['paternal_aunt'], [F(1)], 'distant_class_4'),
    (['wife', 'wife', 'maternal_aunt'], [F(1, 8), F(1, 8), F(3, 4)], 'distant_class_4'),
)


class RankedClassesTests(unittest.TestCase):
    def test_the_value_is_accepted(self):
        self.assertEqual(RANKED.rules['distant_kin'], 'ranked_classes')
        for school in SCHOOLS:
            self.assertEqual(school_rule_set(school).rules['distant_kin'], 'refused')

    def test_rows(self):
        for rels, expected, condition in DISTANT_ROWS:
            with self.subTest(rels=rels):
                got, result = run(RANKED, rels)
                self.assertEqual(got, expected)
                self.assertEqual(result.unallocated, 0)
                kin = [a for a in result.allocations if a.rule == 'distant_kin_ranked']
                for a in kin:
                    self.assertEqual((a.kind, a.condition), ('residue', condition))
                self.assertEqual(parse_result(dump_result(result)), result)

    def test_entry_order_does_not_change_the_shares(self):
        for rels, expected, _condition in DISTANT_ROWS:
            with self.subTest(rels=rels):
                self.assertEqual(reversed_shares(RANKED, rels), expected)
                same_when_reversed(self, RANKED, rels)

    def test_the_lowest_class_excludes_the_others(self):
        _got, result = run(RANKED, ['maternal_grandfather', 'son_of_daughter', 'paternal_aunt'])
        self.assertEqual([a.blocked_by for a in result.allocations], ['nearer_distant_kin', None, 'nearer_distant_kin'])
        self.assertEqual([a.kind for a in result.allocations], ['blocked', 'residue', 'blocked'])
        self.assertEqual([a.rule for a in result.allocations], ['blocked', 'distant_kin_ranked', 'blocked'])

    def test_ordinary_heirs_block_distant_kin(self):
        for rels in (['mother', 'maternal_uncle'], ['daughter', 'son_of_daughter'], ['brother', 'paternal_aunt']):
            with self.subTest(rels=rels):
                got, result = run(RANKED, rels)
                self.assertEqual(got[-1], 0)
                self.assertEqual(result.allocations[-1].blocked_by, 'heirs')

    def test_schools_and_the_other_value_still_refuse_or_differ(self):
        for school in ('hanafi', 'maliki', 'shafii', 'hanbali'):
            result = calculate(answer_all(family(['wife', 'son_of_daughter']), school_rule_set(school)),
                               school_rule_set(school))
            self.assertEqual(result.refusal, 'distant_kin_unsupported')
        # equal-treatment tanzil keeps its answer: 1/2, 1/2 where the ranked classes give 2/3, 1/3
        self.assertEqual(shares(TANZIL, ['son_of_daughter', 'daughter_of_daughter']), [F(1, 2), F(1, 2)])
        self.assertEqual(run(TANZIL, ['son_of_daughter'])[1].allocations[0].rule, 'distant_kin')

    def test_interview_blocking_follows_the_value(self):
        from engine import queries as q
        options = q.relationship_options(family(['maternal_grandfather']), RANKED)
        self.assertEqual({'son_of_daughter'} & set(options.blocked), set())
        self.assertTrue({'paternal_aunt', 'maternal_uncle', 'maternal_aunt'} <= set(options.blocked))
        self.assertTrue({'son_of_daughter', 'maternal_grandfather'} <= set(q.relationship_options(
            family(['daughter']), RANKED).blocked))
        # the other value gives no class order: a maternal grandfather does not block an aunt
        self.assertNotIn('paternal_aunt', q.relationship_options(family(['maternal_grandfather']), TANZIL).blocked)

    def test_unsupported_value_still_refuses(self):
        with self.assertRaises(Refused):
            solve([('a', 'wife'), ('b', 'son_of_daughter')], school_rule_set('hanafi').rules)


class SolverConsistencyTests(unittest.TestCase):
    def test_interview_blocking_matches_the_solver(self):
        import random
        from engine import queries as q
        from engine.proof import build
        rng = random.Random(154)
        pool = ('grandfather', 'brother', 'sister', 'paternal_brother', 'paternal_sister', 'maternal_brother',
                'daughter', 'son', 'wife', 'husband', 'mother', 'father', 'son_of_daughter', 'daughter_of_daughter',
                'maternal_grandfather', 'paternal_aunt', 'maternal_uncle', 'maternal_aunt', 'son_of_brother')
        families = [()] + [(r,) for r in codes.RELATIONSHIPS]
        families += [tuple(rng.choices(pool, k=n)) for n in range(2, 5) for _ in range(150)]
        rules = EG
        for rels in families:
            options = q.relationship_options(family(rels), rules)
            for rel in codes.RELATIONSHIPS:
                if rel in options.impossible:
                    continue
                entries = [(f'h{i}', r) for i, r in enumerate(rels)] + [('candidate', rel)]
                solved = solve(entries, rules.rules)
                evidence = build('hanafi', [(h.id, h.rel, h.basis, solved.final[h.id]) for h in solved.heirs],
                                 solved.steps)
                heir = next(h for h in evidence['heirs'] if h['heir'] == 'candidate')
                self.assertEqual(rel in options.blocked, heir['rule'] == 'blocked', (rels, rel, heir))


if __name__ == '__main__':
    unittest.main()
