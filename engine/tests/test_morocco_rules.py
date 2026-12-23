"""The generic rule values the Moroccan law needs, and the corrected phase 1 of the two-phase bequest.

The values run here under inline Maliki-based rule sets, never the Morocco file, and are keyed only on the rule
value: `grandfather_with_siblings = shares_with_malikiyya`, `spouse_radd = included`, `distant_kin = excluded` and
`bequest_offsets = credit_and_top_up_with_approval`. Every expectation is derived from the Family Code of Morocco
(Law 70-03, arts. 349, 354-365 and 369-372) and its commentary, and is confirmed at the owner gate. They are
never School known answers."""
import copy
import random
import unittest
from fractions import Fraction as F

from engine import (calculate, contracts as c, evaluate, fact_questions, offset_questions, parse_preset, required_facts,
                    school_rule_set, thaw)
from engine.contracts import ContractError, codes, dump_result, parse_result
from engine.single import solve
from engine.tests.test_bequest import BASE, doc, filled, rules as bequest_rules
from engine.tests.test_core import SCHOOLS, answer_all, family
from engine.tests.test_country_rules import SA, preset

MA_RULES = dict(grandfather_with_siblings='shares_with_malikiyya', akdariyya=True, mushtaraka=True,
                malikiyya_disputed=False, spouse_radd='included', radd_position='radd', distant_kin='excluded')
MA = preset('maliki', **MA_RULES)
MALIKI = school_rule_set('maliki')
TWO_PHASE = dict(BASE, bequest_method='two_phase', bequest_lines='sons_and_daughters',
                 bequest_daughter_line_depth=1, bequest_offsets='credit_and_top_up_with_approval',
                 bequest_competing='proportional')


def run(rule_set, rels):
    result = calculate(answer_all(family(rels), rule_set), rule_set)
    assert result.status == 'calculated', result
    return [a.share for a in result.allocations], result


def refusal(rule_set, rels):
    return calculate(answer_all(family(rels), rule_set), rule_set).refusal


def reversed_same(test, rule_set, rels):
    """The reversed entry gives, per position, the same share, blocked_by, rule, condition, option and kind."""
    forward = run(rule_set, rels)[1].allocations
    backward = list(reversed(run(rule_set, list(reversed(rels)))[1].allocations))
    test.assertEqual([(a.share, a.blocked_by, a.rule, a.condition, a.option, a.kind) for a in forward],
                     [(a.share, a.blocked_by, a.rule, a.condition, a.option, a.kind) for a in backward])


def morocco_rules(**overrides):
    values = {**MA_RULES, **TWO_PHASE, **overrides}
    return parse_preset({
        'schema_version': 1, 'id': 'zz', 'version': '2026-01-01', 'default_school': 'maliki',
        'default_currency': 'MAD', 'settings': {}, 'rules': values,
        'citations': {key: {'statute_id': 'zz-law', 'article': '1', 'checked_on': '2026-01-01'} for key in values},
        'reviewed_by': None, 'reviewed_on': None})


def male(document, *ids):
    for row in document['persons']:
        if row['id'] in ids:
            row['gender'] = 'male'
    return document


class RuleValueTests(unittest.TestCase):
    def test_the_values_are_accepted_and_no_school_has_them(self):
        self.assertEqual(MA.rules['grandfather_with_siblings'], 'shares_with_malikiyya')
        self.assertEqual((MA.rules['spouse_radd'], MA.rules['distant_kin']), ('included', 'excluded'))
        self.assertEqual(morocco_rules().bequest['bequest_offsets'], 'credit_and_top_up_with_approval')
        for school in SCHOOLS:
            rules = school_rule_set(school).rules
            self.assertNotIn(rules['grandfather_with_siblings'], ('shares_with_malikiyya',))
            self.assertNotIn(rules['spouse_radd'], ('included',))
            self.assertNotIn(rules['distant_kin'], ('excluded',))

    def test_malikiyya_needs_akdariyya_and_an_undisputed_family(self):
        with self.assertRaises(ContractError):
            preset('maliki', **{**MA_RULES, 'akdariyya': False})
        with self.assertRaises(ContractError):
            preset('maliki', **{**MA_RULES, 'malikiyya_disputed': True})
        with self.assertRaises(ContractError):
            preset('maliki', **{**MA_RULES, 'spouse_radd': 'always'})


class SpouseRaddIncludedTests(unittest.TestCase):
    def test_art_349_the_spouse_shares_in_radd(self):
        # a wife 1/8, a grandmother 1/6, a daughter 1/2: the base 24 falls to 19 (art. 349)
        got, result = run(MA, ['wife', 'maternal_grandmother', 'daughter'])
        self.assertEqual(got, [F(3, 19), F(4, 19), F(12, 19)])
        self.assertEqual(result.unallocated, 0)
        self.assertEqual([a.school_rule for a in result.allocations], ['radd'] * 3)
        self.assertEqual(parse_result(dump_result(result)), result)
        reversed_same(self, MA, ['wife', 'maternal_grandmother', 'daughter'])

    def test_the_schools_leave_the_spouse_out(self):
        got, _result = run(MALIKI, ['wife', 'maternal_grandmother', 'daughter'])
        self.assertEqual(got[0], F(1, 8))

    def test_a_lone_spouse_takes_everything(self):
        self.assertEqual(run(MA, ['wife'])[0], [F(1)])
        self.assertEqual(run(MA, ['husband'])[0], [F(1)])

    def test_a_lone_fixed_share_heir_takes_everything(self):
        self.assertEqual(run(MA, ['mother'])[0], [F(1)])
        # 1/2 and 1/3 leave 1/6, which they share 3:2
        self.assertEqual(run(MA, ['husband', 'mother'])[0], [F(3, 5), F(2, 5)])

    def test_a_residuary_heir_takes_the_remainder_not_the_spouse(self):
        self.assertEqual(run(MA, ['wife', 'son'])[0], [F(1, 8), F(7, 8)])
        self.assertEqual(run(MA, ['wife', 'father'])[0], [F(1, 4), F(3, 4)])


class DistantKinExcludedTests(unittest.TestCase):
    def test_distant_kin_are_never_heirs(self):
        got, result = run(MA, ['daughter', 'maternal_grandfather'])
        self.assertEqual(got, [F(1), F(0)])
        self.assertEqual([a.blocked_by for a in result.allocations], [None, 'not_an_heir'])
        self.assertEqual(result.allocations[1].kind, 'blocked')
        reversed_same(self, MA, ['daughter', 'maternal_grandfather'])

    def test_a_spouse_with_distant_kin(self):
        got, result = run(MA, ['husband', 'maternal_aunt'])
        self.assertEqual(got, [F(1), F(0)])
        self.assertEqual(result.allocations[1].blocked_by, 'not_an_heir')

    def test_every_distant_relative_is_blocked_with_the_same_code(self):
        for rel in ('son_of_daughter', 'daughter_of_daughter', 'maternal_grandfather', 'paternal_aunt',
                    'maternal_uncle', 'maternal_aunt'):
            with self.subTest(rel=rel):
                _got, result = run(MA, ['wife', rel])
                self.assertEqual(result.allocations[1].blocked_by, 'not_an_heir')

    def test_only_distant_kin_leave_the_estate_unallocated(self):
        self.assertEqual(refusal(MA, ['maternal_uncle']), 'no_heirs_unsupported')
        self.assertEqual(refusal(MA, ['son_of_daughter', 'maternal_aunt']), 'no_heirs_unsupported')

    def test_a_default_rule_set_still_refuses_distant_kin(self):
        self.assertEqual(refusal(MALIKI, ['wife', 'maternal_aunt']), 'distant_kin_unsupported')
        with self.assertRaises(Exception):
            solve([('a', 'wife'), ('b', 'maternal_aunt')], MALIKI.rules)
        self.assertEqual(solve([('a', 'wife'), ('b', 'maternal_aunt')], MA.rules).final['b'], 0)


# (name, relationships, Morocco shares, the Maliki School's shares or its refusal)
MALIKIYYA = (
    ('art. 362 paternal brother',
     ['husband', 'mother', 'grandfather', 'paternal_brother', 'maternal_brother', 'maternal_sister'],
     [F(1, 2), F(1, 6), F(1, 3), F(0), F(0), F(0)], 'malikiyya_disputed'),
    ('art. 363 full brother',
     ['husband', 'mother', 'grandfather', 'brother', 'maternal_brother', 'maternal_sister'],
     [F(1, 2), F(1, 6), F(1, 3), F(0), F(0), F(0)], None),
    ('art. 362 with a grandmother',
     ['husband', 'maternal_grandmother', 'grandfather', 'paternal_brother', 'maternal_brother', 'maternal_brother'],
     [F(1, 2), F(1, 6), F(1, 3), F(0), F(0), F(0)], 'malikiyya_disputed'),
    ('art. 362 with their sisters',
     ['husband', 'mother', 'grandfather', 'paternal_brother', 'paternal_sister', 'maternal_brother',
      'maternal_sister'],
     [F(1, 2), F(1, 6), F(1, 3), F(0), F(0), F(0), F(0)], 'malikiyya_disputed'),
)
# the neighbouring families keep the ordinary Maliki positions (arts. 354-361, 364-365)
ORDINARY = (
    ('art. 361 akdariyya', ['husband', 'mother', 'grandfather', 'sister'], [F(1, 3), F(2, 9), F(8, 27), F(4, 27)]),
    ('art. 360 mu\'adda', ['grandfather', 'sister', 'paternal_brother', 'paternal_sister'],
     [F(1, 3), F(1, 2), F(1, 9), F(1, 18)]),
    ('art. 364', ['mother', 'grandfather', 'sister'], [F(1, 3), F(4, 9), F(2, 9)]),
    ('art. 365 mushtaraka', ['husband', 'mother', 'maternal_brother', 'maternal_sister', 'brother'],
     [F(1, 2), F(1, 6), F(1, 9), F(1, 9), F(1, 9)]),
    ('one maternal sibling is not the case',
     ['husband', 'mother', 'grandfather', 'paternal_brother', 'maternal_brother'],
     None),
    ('no husband is not the case',
     ['mother', 'grandfather', 'paternal_brother', 'maternal_brother', 'maternal_sister'], None),
    ('a wife is not the case',
     ['wife', 'mother', 'grandfather', 'paternal_brother', 'maternal_brother', 'maternal_sister'], None),
    ('no brother is not the case',
     ['husband', 'mother', 'grandfather', 'sister', 'maternal_brother', 'maternal_sister'], None),
)


class MalikiyyaCodifiedTests(unittest.TestCase):
    def test_arts_362_363(self):
        for name, rels, expected, maliki in MALIKIYYA:
            with self.subTest(name):
                got, result = run(MA, rels)
                self.assertEqual(got, expected)
                self.assertEqual(sum(got), 1)
                grandfather = result.allocations[rels.index('grandfather')]
                self.assertEqual((grandfather.rule, grandfather.option, grandfather.kind),
                                 ('grandfather_malikiyya', None, 'residue'))
                for allocation, rel in zip(result.allocations, rels):
                    if 'brother' in rel or 'sister' in rel:
                        self.assertEqual((allocation.kind, allocation.blocked_by), ('blocked', 'grandfather'))
                self.assertEqual(parse_result(dump_result(result)), result)
                reversed_same(self, MA, rels)
                self.assertEqual(refusal(MALIKI, rels), maliki)

    def test_an_excluded_distant_relative_does_not_change_the_codified_family(self):
        from engine import queries as q
        rels = ['husband', 'mother', 'grandfather', 'paternal_brother', 'maternal_brother', 'maternal_sister',
                'maternal_aunt']
        got, result = run(MA, rels)
        self.assertEqual(got, [F(1, 2), F(1, 6), F(1, 3), F(0), F(0), F(0), F(0)])
        self.assertEqual(result.allocations[2].rule, 'grandfather_malikiyya')
        self.assertEqual([a.blocked_by for a in result.allocations][3:], ['grandfather'] * 3 + ['not_an_heir'])
        # the Interview blocking agrees: a paternal brother added beside the aunt is blocked by the grandfather
        base = ['husband', 'mother', 'grandfather', 'maternal_brother', 'maternal_sister', 'maternal_aunt']
        self.assertIn('paternal_brother', q.relationship_options(family(base), MA).blocked)
        self.assertIn('maternal_aunt', q.relationship_options(family(base[:-1]), MA).blocked)

    def test_the_neighbouring_families_keep_the_ordinary_positions(self):
        for name, rels, expected in ORDINARY:
            with self.subTest(name):
                got, result = run(MA, rels)
                self.assertNotIn('grandfather_malikiyya', [a.rule for a in result.allocations])
                if expected is not None:
                    self.assertEqual(got, expected)
                # the same family under the plain `shares` position gives the same answer
                plain = preset('maliki', **{**MA_RULES, 'grandfather_with_siblings': 'shares'})
                self.assertEqual(got, run(plain, rels)[0])

    def test_the_value_is_the_same_as_shares_outside_the_codified_cases(self):
        plain = preset('maliki', **{**MA_RULES, 'grandfather_with_siblings': 'shares'})
        pool = ('grandfather', 'brother', 'sister', 'paternal_brother', 'paternal_sister', 'maternal_brother',
                'maternal_sister', 'husband', 'mother', 'wife', 'daughter', 'father', 'paternal_grandmother')
        rng = random.Random(155)
        for _ in range(400):
            rels = rng.choices(pool, k=rng.randint(1, 6))
            if len({'husband', 'wife'} & set(rels)) > 1 or rels.count('husband') > 1 or rels.count('mother') > 1:
                continue
            if rels.count('father') > 1 or rels.count('grandfather') > 1 or rels.count('paternal_grandmother') > 1:
                continue
            codified = (set(rels) <= {'husband', 'mother', 'paternal_grandmother', 'grandfather', 'brother', 'sister',
                                      'paternal_brother', 'paternal_sister', 'maternal_brother', 'maternal_sister'}
                        and rels.count('husband') == 1 and 'grandfather' in rels
                        and ({'mother', 'paternal_grandmother'} & set(rels))
                        and rels.count('maternal_brother') + rels.count('maternal_sister') >= 2
                        and ({'brother', 'paternal_brother'} & set(rels)))
            with self.subTest(rels=rels):
                if codified:
                    self.assertIn('grandfather_malikiyya',
                                  [a.rule for a in run(MA, rels)[1].allocations])
                else:
                    self.assertEqual([(a.share, a.blocked_by, a.rule) for a in run(MA, rels)[1].allocations],
                                     [(a.share, a.blocked_by, a.rule) for a in run(plain, rels)[1].allocations])

    def test_interview_blocking_matches_the_solver(self):
        from engine import queries as q
        from engine.proof import build
        rng = random.Random(156)
        pool = ('grandfather', 'brother', 'sister', 'paternal_brother', 'paternal_sister', 'maternal_brother',
                'maternal_sister', 'husband', 'mother', 'wife', 'daughter', 'son_of_daughter', 'maternal_aunt',
                'paternal_grandmother', 'son_of_brother')
        families = [()] + [(r,) for r in codes.RELATIONSHIPS]
        families += [('husband', 'mother', 'grandfather', 'maternal_brother', 'maternal_sister'),
                     ('husband', 'mother', 'grandfather', 'paternal_brother', 'maternal_brother'),
                     ('husband', 'maternal_grandmother', 'grandfather', 'brother', 'maternal_sister', 'maternal_brother')]
        families += [tuple(rng.choices(pool, k=n)) for n in range(2, 6) for _ in range(150)]
        plain = preset('maliki', **{**MA_RULES, 'grandfather_with_siblings': 'shares'})

        def disagreements(rule_set):
            found = set()
            for rels in families:
                options = q.relationship_options(family(rels), rule_set)
                for rel in codes.RELATIONSHIPS:
                    if rel in options.impossible:
                        continue
                    entries = [(f'h{i}', r) for i, r in enumerate(rels)] + [('candidate', rel)]
                    solved = solve(entries, rule_set.rules)
                    evidence = build('maliki', [(h.id, h.rel, h.basis, solved.final[h.id]) for h in solved.heirs],
                                     solved.steps)
                    heir = next(h for h in evidence['heirs'] if h['heir'] == 'candidate')
                    if (rel in options.blocked) != (heir['rule'] == 'blocked'):
                        found.add((rels, rel))
            return found
        # a sibling counted out by the sharing grandfather keeps its row in the solver (a pre-existing difference
        # of the plain `shares` value); the codified value must add none of its own
        self.assertLessEqual(disagreements(MA), disagreements(plain))


class RegressionTests(unittest.TestCase):
    def test_every_school_is_unchanged_for_the_same_families(self):
        families = (['wife', 'maternal_grandmother', 'daughter'], ['husband', 'mother', 'grandfather', 'sister'],
                    ['grandfather', 'brother'], ['wife'], ['husband', 'mother', 'grandfather', 'paternal_brother',
                                                          'maternal_brother', 'maternal_sister'])
        expected = {
            ('hanafi', 0): [F(1, 8), F(7, 32), F(21, 32)], ('hanafi', 1): [F(1, 2), F(1, 3), F(1, 6), F(0)],
            ('hanafi', 2): [F(1), F(0)], ('hanafi', 3): [F(1, 4)],
            ('maliki', 0): [F(1, 8), F(7, 32), F(21, 32)], ('maliki', 1): [F(1, 3), F(2, 9), F(8, 27), F(4, 27)],
            ('maliki', 2): [F(1, 2), F(1, 2)], ('maliki', 3): [F(1, 4)],
            ('shafii', 0): [F(1, 8), F(7, 32), F(21, 32)], ('shafii', 1): [F(1, 3), F(2, 9), F(8, 27), F(4, 27)],
            ('shafii', 2): [F(1, 2), F(1, 2)], ('shafii', 3): [F(1, 4)],
            ('hanbali', 0): [F(1, 8), F(7, 32), F(21, 32)], ('hanbali', 1): [F(1, 3), F(2, 9), F(8, 27), F(4, 27)],
            ('hanbali', 2): [F(1, 2), F(1, 2)], ('hanbali', 3): [F(1, 4)],
        }
        for (school, index), shares in expected.items():
            with self.subTest(school=school, family=index):
                rule_set = school_rule_set(school)
                result = calculate(answer_all(family(families[index]), rule_set), rule_set)
                self.assertEqual([a.share for a in result.allocations], shares)
        # the Saudi-shaped set (spouse-last radd) still keeps the spouse out of radd while others take it
        self.assertEqual(run(SA, ['wife', 'maternal_grandmother', 'daughter'])[0], [F(1, 8), F(7, 32), F(21, 32)])
        self.assertEqual(run(SA, ['wife'])[0], [F(1)])

    def test_the_eg_and_zz_presets_are_unchanged(self):
        import tomllib
        from pathlib import Path
        root = Path(__file__).resolve().parents[2] / 'presets'
        sets = {}
        for name, path in (('eg', 'eg/1946-08-01.toml'), ('zz', 'testing/zz/2026-01-01.toml')):
            data = tomllib.loads((root / path).read_text(encoding='utf-8'))
            sets[name] = parse_preset({'reviewed_by': None, 'reviewed_on': None, **data})
        families = (['wife', 'maternal_grandmother', 'daughter'], ['husband', 'mother', 'grandfather', 'sister'],
                    ['grandfather', 'brother'], ['wife'], ['husband', 'mother', 'grandfather', 'paternal_brother',
                                                          'maternal_brother', 'maternal_sister'])
        # pinned from the results these presets gave before the Morocco values existed
        pinned = {
            ('eg', 0): ['1/8', '7/32', '21/32'], ('eg', 1): ['1/3', '2/9', '1/9', '1/3'], ('eg', 2): ['1/2', '1/2'],
            ('eg', 3): ['1'], ('eg', 4): ['1/2', '1/6', '1/6', '1/6', '0', '0'],
            ('zz', 0): ['1/8', '7/32', '21/32'], ('zz', 1): ['1/3', '2/9', '8/27', '4/27'], ('zz', 2): ['1/2', '1/2'],
            ('zz', 3): 'no_heirs_unsupported', ('zz', 4): ['1/2', '1/6', '1/6', '1/6', '0', '0'],
        }
        for (name, index), expected in pinned.items():
            with self.subTest(preset=name, family=index):
                result = calculate(answer_all(family(families[index]), sets[name]), sets[name])
                got = result.refusal if result.status == 'refused' else [str(a.share) for a in result.allocations]
                self.assertEqual(got, expected)
                self.assertFalse({'grandfather_malikiyya', 'not_an_heir'} & (
                    {a.rule for a in result.allocations} | {a.blocked_by for a in result.allocations}))


# ---- phase 1 of the two-phase bequest -------------------------------------------------------------------------


def two_phase_family(female_deceased=False, wives=1, gift_to=None, bequest_to=None, amount=None, extra=()):
    """Commentary ex. 2 (a male deceased) or a variant of it: the wife, four sons, a daughter and a predeceased
    daughter D (husband alive) with two sons and a daughter."""
    persons = [(f'S{i}', 'son', 'alive') for i in range(1, 5)] + [
        ('T', 'daughter', 'alive'), ('D', 'daughter', 'died_before_or_with'), ('DH', 'spouse_f', 'alive'),
        ('N1', 'son_of_daughter', 'alive'), ('N2', 'son_of_daughter', 'alive'), ('M', 'daughter_of_daughter', 'alive')]
    persons = [('W', 'wife', 'alive')] + ([('W2', 'wife', 'alive')] if wives > 1 else []) + persons + list(extra)
    heirs = [row[0] for row in persons if row[0] not in ('D', 'DH')]
    document = doc(persons, heirs, [('parent_of', 'D', 'N1'), ('parent_of', 'D', 'N2'), ('parent_of', 'D', 'M'),
                                    ('spouse_of', 'DH', 'D')],
                   gifts=gift_to or (), bequests=bequest_to or (), amount=amount)
    return male(document, 'DH')


def solve_document(document, rule_set):
    document = filled(document, rule_set)
    return calculate(answer_all(c.parse_family(document), rule_set), rule_set)


def shares_of(result):
    return {a.person: a.share for a in result.allocations}


class PhaseOneTests(unittest.TestCase):
    RULES = morocco_rules()

    def test_commentary_ex_2_is_49_960(self):
        # the hypothetical estate of D: her mother (the deceased's wife) 1/6, her husband 1/4, her children 7/12; her
        # brothers and sister are blocked by her sons. D's own share in the deceased's estate is 7/80.
        result = solve_document(two_phase_family(), self.RULES)
        got = shares_of(result)
        self.assertEqual(got['N1'] + got['N2'] + got['M'], F(49, 960))
        self.assertEqual((got['N1'], got['M']), (F(49, 2400), F(49, 4800)))
        proof = thaw(evaluate(answer_all(c.parse_family(filled(two_phase_family(), self.RULES)), self.RULES),
                              self.RULES).proof)['obligatory_bequest']
        self.assertEqual(proof['branches'][0]['hypothetical'], {'numerator': 7, 'denominator': 80})
        self.assertEqual(proof['branches'][0]['factor'], {'numerator': 7, 'denominator': 12})

    def test_a_female_deceased_maps_the_parents_to_the_maternal_side(self):
        # commentary ex. 1: the husband is the son's father, the deceased's mother his maternal grandmother
        persons = [('H', 'husband', 'alive'), ('M', 'mother', 'alive'), ('S', 'son', 'alive'),
                   ('D1', 'daughter', 'alive'), ('D2', 'daughter', 'alive'), ('D3', 'daughter', 'alive'),
                   ('X', 'son', 'died_before_or_with'), ('XW', 'spouse_f', 'alive'), ('G1', 'son_of_son', 'alive'),
                   ('G2', 'son_of_son', 'alive'), ('H1', 'daughter_of_son', 'alive'),
                   ('H2', 'daughter_of_son', 'alive')]
        document = male(doc(persons, [r[0] for r in persons if r[0] not in ('X', 'XW')],
                            [('parent_of', 'X', g) for g in ('G1', 'G2', 'H1', 'H2')] + [('spouse_of', 'XW', 'X')]), 'H')
        proof = thaw(evaluate(answer_all(c.parse_family(filled(document, self.RULES)), self.RULES),
                              self.RULES).proof)['obligatory_bequest']
        # X's estate: father 1/6, maternal grandmother 1/6, wife 1/8, children 13/24
        self.assertEqual(proof['branches'][0]['factor'], {'numerator': 13, 'denominator': 24})
        self.assertEqual(proof['branches'][0]['hypothetical'], {'numerator': 1, 'denominator': 6})
        self.assertEqual(sum(shares_of(solve_document(document, self.RULES)).values()), 1)

    def test_the_deceased_parents_follow_the_gender_of_the_deceased(self):
        # a male deceased: his father is the root's paternal grandfather, his mother the paternal grandmother
        def factor(rel, extra):
            persons = [('W', 'wife', 'alive'), (extra, rel, 'alive'), ('L', 'son', 'alive'),
                       ('S', 'son', 'died_before_or_with'), ('G', 'son_of_son', 'alive')]
            document = doc(persons, ['W', extra, 'L', 'G'], [('parent_of', 'S', 'G')])
            return thaw(evaluate(answer_all(c.parse_family(filled(document, self.RULES)), self.RULES),
                                 self.RULES).proof)['obligatory_bequest']['branches'][0]['factor']
        # S's estate under a male deceased: mother (W) 1/6, grandfather 1/6 with a male descendant (blocked by none),
        # so the child takes the rest: 1 - 1/6 - 1/6 = 2/3; the grandmother is blocked by the mother
        self.assertEqual(factor('father', 'F'), {'numerator': 2, 'denominator': 3})
        self.assertEqual(factor('mother', 'MO'), {'numerator': 5, 'denominator': 6})

    def test_two_wives_are_refused(self):
        self.assertEqual(solve_document(two_phase_family(wives=2), self.RULES).refusal, 'bequest_family_unsupported')

    def test_the_parents_of_an_unknown_gender_are_refused(self):
        persons = [('F', 'father', 'alive'), ('L', 'son', 'alive'), ('S', 'son', 'died_before_or_with'),
                   ('G', 'son_of_son', 'alive')]
        document = doc(persons, ['F', 'L', 'G'], [('parent_of', 'S', 'G')])
        self.assertEqual(solve_document(document, self.RULES).refusal, 'bequest_family_unsupported')

    def test_unmapped_kin_are_refused_without_a_son_and_ignored_with_one(self):
        def family_of(child_relationship, child_gender):
            row = {'id': 'G', 'gender': child_gender, 'name': None, 'relationship': child_relationship,
                   'status': 'alive', 'death_order': None}
            document = doc([('L', 'son', 'alive'), ('S', 'son', 'died_before_or_with'), row, ('B', 'brother', 'alive')],
                           ['L', 'G', 'B'], [('parent_of', 'S', 'G')])
            return document
        refused = solve_document(family_of('daughter_of_son', 'female'), self.RULES)
        self.assertEqual(refused.refusal, 'bequest_family_unsupported')
        calculated = solve_document(family_of('son_of_son', 'male'), self.RULES)
        self.assertEqual(calculated.status, 'calculated')
        self.assertEqual(shares_of(calculated), {'L': F(2, 3), 'G': F(1, 3), 'B': F(0)})

    def test_a_brothers_daughter_and_a_sisters_child_are_ignored_when_distant_kin_do_not_inherit(self):
        # S has only a daughter, so no male child shuts the kin out. The deceased's other son has a daughter.
        persons = [('L', 'son', 'alive'), ('LD', 'daughter_of_son', 'alive'), ('S', 'son', 'died_before_or_with'),
                   ('G', 'daughter_of_son', 'alive')]
        document = doc(persons, ['L', 'LD', 'G'], [('parent_of', 'S', 'G'), ('parent_of', 'L', 'LD')])
        # LD is not in S's tree: under the default distant-kin value she cannot be placed
        self.assertEqual(solve_document(document, morocco_rules(distant_kin='refused')).refusal, 'bequest_family_unsupported')
        self.assertEqual(solve_document(document, self.RULES).status, 'calculated')

    def test_the_root_own_spouse_and_children_stay_as_before(self):
        # no parents, no siblings: the old heir set (the spouse and the children) is the whole estate
        persons = [('X', 'son', 'alive'), ('S', 'daughter', 'died_before_or_with'), ('SH', 'spouse_f', 'alive'),
                   ('N', 'son_of_daughter', 'alive')]
        document = male(doc(persons, ['X', 'N'], [('parent_of', 'S', 'N'), ('spouse_of', 'S', 'SH')]), 'SH')
        got = shares_of(solve_document(document, self.RULES))
        self.assertEqual((got['X'], got['N']), (F(3, 4), F(1, 4)))

    def test_entry_order_does_not_change_the_shares(self):
        document = two_phase_family()
        baseline = shares_of(solve_document(document, self.RULES))
        for seed in range(5):
            shuffled = copy.deepcopy(document)
            random.Random(seed).shuffle(shuffled['persons'])
            random.Random(seed).shuffle(shuffled['edges'])
            random.Random(seed).shuffle(shuffled['estates'][0]['heirs'])
            self.assertEqual(shares_of(solve_document(shuffled, self.RULES)), baseline)

    def test_the_cap_applies_after_phase_one(self):
        # with no children's estate to share, S's hypothetical is the factor times 7/16; both stay under or at 1/3
        result = solve_document(two_phase_family(), self.RULES)
        self.assertLessEqual(sum(a.share for a in result.allocations if a.kind == 'bequest'), F(1, 3))


class ChildFactsTests(unittest.TestCase):
    """What phase 1 asks about a dead child, whose own family the interview does not hold."""
    RULES = morocco_rules()

    def without_husband(self):
        document = two_phase_family()
        document['persons'] = [row for row in document['persons'] if row['id'] != 'DH']
        document['edges'] = [edge for edge in document['edges'] if edge['kind'] != 'spouse_of']
        return document

    def asked(self, document, rule_set=None):
        rule_set = rule_set or self.RULES
        return [(f.question, f.person) for f in fact_questions(c.parse_family(document), rule_set) if f.question.startswith('child_')]

    def answered(self, document, **answers):
        fam = c.parse_family(filled(document, self.RULES))
        return calculate(answer_all(fam, self.RULES, **answers), self.RULES)

    def bequest(self, document, **answers):
        return sum(a.share for a in self.answered(document, **answers).allocations if a.kind == 'bequest')

    def test_the_spouse_is_known_from_the_answer(self):
        document = self.without_husband()
        self.assertEqual(self.asked(document), [('child_spouse_alive', 'D'), ('child_other_parent', 'D')])
        self.assertEqual(self.bequest(document, child_spouse_alive=True), F(49, 960))
        self.assertEqual(self.bequest(document), F(7, 96))
        self.assertEqual(shares_of(self.answered(document, child_spouse_alive=True)),
                         shares_of(solve_document(two_phase_family(), self.RULES)))

    def test_a_dead_sons_wife_is_a_wife_however_many_there_were(self):
        def family_of(wives):
            persons = [('W', 'wife', 'alive'), ('L', 'son', 'alive'), ('S', 'son', 'died_before_or_with'),
                       ('G', 'son_of_son', 'alive')] + [(f'V{i}', 'spouse_f', 'alive') for i in range(wives)]
            return doc(persons, ['W', 'L', 'G'], [('parent_of', 'S', 'G')] + [('spouse_of', f'V{i}', 'S') for i in range(wives)])
        # S's estate: his mother 1/6, a wife or wives 1/8, his son 17/24; S would have taken 7/16
        expected = min(F(7, 16) * F(17, 24), F(1, 3))
        self.assertEqual(self.bequest(family_of(0), child_spouse_alive=True), expected)
        self.assertEqual([self.bequest(family_of(n)) for n in (1, 2)], [expected] * 2)

    def test_a_spouse_in_the_family_is_not_asked_about(self):
        self.assertEqual(self.asked(two_phase_family()), [('child_other_parent', 'D')])

    def test_each_refusing_answer_refuses_and_keeps_its_question_but_asks_no_offsets(self):
        with_wife = self.without_husband()
        no_spouse = doc([('L', 'son', 'alive'), ('D', 'daughter', 'died_before_or_with'), ('M', 'daughter_of_daughter', 'alive')],
                        ['L'], [('parent_of', 'D', 'M')])
        self.assertEqual([q for q, _p in self.asked(no_spouse)],
                         ['child_spouse_alive', 'child_parent_alive', 'child_half_siblings'])
        for document, question in ((with_wife, 'child_other_parent'), (no_spouse, 'child_parent_alive'),
                                   (no_spouse, 'child_half_siblings')):
            with self.subTest(question=question):
                result = self.answered(document, **{question: True})
                self.assertEqual((result.refusal, result.allocations), ('bequest_family_unsupported', ()))
                fam = answer_all(c.parse_family(document), self.RULES, **{question: True})
                self.assertIn(question, [f.question for f in fact_questions(fam, self.RULES)])
                self.assertEqual(offset_questions(fam, self.RULES), ())

    def test_half_siblings_are_asked_about_only_where_they_change_the_share(self):
        def family_of(grandchild, others, parent='daughter'):
            persons = [*others, ('D', parent, 'died_before_or_with'), ('M', grandchild, 'alive')]
            return doc(persons, [row[0] for row in others], [('parent_of', 'D', 'M')])
        son = ('L', 'son', 'alive')
        self.assertIn('child_half_siblings', dict(self.asked(family_of('daughter_of_daughter', [son]))))
        self.assertNotIn('child_half_siblings', dict(self.asked(family_of('son_of_daughter', [son]))))
        for spouse in ('husband', 'wife'):
            self.assertNotIn('child_half_siblings', dict(self.asked(family_of('daughter_of_daughter', [('P', spouse, 'alive'), son]))))

    def test_nothing_is_calculated_until_every_question_is_answered(self):
        fam = answer_all(c.parse_family(filled(self.without_husband(), self.RULES)), self.RULES)
        for question in ('child_spouse_alive', 'child_other_parent'):
            missing = c.parse_family({**c.dump_family(fam), 'answers': [
                a for a in c.dump_family(fam)['answers'] if a['question'] != question]})
            self.assertEqual(calculate(missing, self.RULES).refusal, 'facts_required')
            self.assertEqual([f.question for f in required_facts(missing, self.RULES)], [question])

    def test_a_family_that_cannot_be_placed_is_refused_at_once_and_asks_nothing_more(self):
        document = two_phase_family(wives=2)
        self.assertEqual(self.asked(document), [])
        self.assertEqual(offset_questions(c.parse_family(document), self.RULES), ())

    def test_other_methods_ask_nothing(self):
        two_pass = bequest_rules(bequest_lines='sons_and_daughters')
        self.assertEqual(self.asked(self.without_husband(), two_pass), [])
        self.assertEqual(self.asked(self.without_husband(), MALIKI), [])


class ApprovalTests(unittest.TestCase):
    RULES = morocco_rules()
    TOTAL = 345600  # the commentary's unit: the estate is 345,600 minor units

    def test_a_gift_below_the_part_is_credited_and_topped_up(self):
        # N1's part is 7056 of 345600; a gift of 1000 to him is credited and he is topped up by the shortfall
        document = two_phase_family(gift_to=[('N1', 1000)], amount=self.TOTAL)
        result = solve_document(document, self.RULES)
        proof = thaw(evaluate(answer_all(c.parse_family(filled(document, self.RULES)), self.RULES),
                              self.RULES).proof)['obligatory_bequest']
        row = next(item for item in proof['beneficiaries'] if item['person'] == 'N1')
        # credit 1000/345600 = 5/1728; top-up (7056 - 1000)/345600 = 757/43200, which is what he is paid
        self.assertEqual((row['credit'], row['top_up']), ({'numerator': 5, 'denominator': 1728},
                                                          {'numerator': 757, 'denominator': 43200}))
        got = shares_of(result)
        self.assertEqual(got['N1'], F(7056 - 1000, self.TOTAL))
        self.assertEqual((got['N2'], got['M']), (F(7056, self.TOTAL), F(3528, self.TOTAL)))

    def test_a_bequest_above_the_part_is_refused(self):
        document = two_phase_family(bequest_to=[('N1', 7057)], amount=self.TOTAL)
        self.assertEqual(solve_document(document, self.RULES).refusal, 'bequest_above_part_unsupported')

    def test_a_bequest_equal_to_the_part_keeps_the_total_and_adds_no_top_up(self):
        document = two_phase_family(bequest_to=[('N1', 7056)], amount=self.TOTAL)
        result = solve_document(document, self.RULES)
        self.assertEqual(result.status, 'calculated')
        got = shares_of(result)
        self.assertEqual(got['N1'] + got['N2'] + got['M'], F(49, 960))
        self.assertEqual(got['N1'], F(7056, self.TOTAL))

    def test_a_gift_raises_the_allowed_bequest_only_by_what_remains_of_the_part(self):
        # gift 6000 leaves 1056 of the part: a bequest of 1056 is allowed, 1057 is not
        ok = two_phase_family(gift_to=[('N1', 6000)], bequest_to=[('N1', 1056)], amount=self.TOTAL)
        self.assertEqual(solve_document(ok, self.RULES).status, 'calculated')
        over = two_phase_family(gift_to=[('N1', 6000)], bequest_to=[('N1', 1057)], amount=self.TOTAL)
        self.assertEqual(solve_document(over, self.RULES).refusal, 'bequest_above_part_unsupported')

    def test_the_plain_value_accepts_the_same_excess(self):
        plain = morocco_rules(bequest_offsets='credit_and_top_up')
        document = two_phase_family(bequest_to=[('N1', 7057)], amount=self.TOTAL)
        self.assertEqual(solve_document(document, plain).status, 'calculated')

    def test_unanswered_offsets_still_need_facts(self):
        document = two_phase_family(amount=self.TOTAL)
        result = calculate(answer_all(c.parse_family(document), self.RULES), self.RULES)
        self.assertEqual(result.refusal, 'facts_required')


class TwoPassUnchangedTests(unittest.TestCase):
    def test_two_pass_ignores_phase_one(self):
        two_pass = bequest_rules()
        document = two_phase_family()
        got = shares_of(solve_document(document, parse_preset({
            'schema_version': 1, 'id': 'zz', 'version': '2026-01-01', 'default_school': 'hanafi',
            'default_currency': 'SAR', 'settings': {}, 'rules': {**BASE, 'bequest_lines': 'sons_and_daughters'},
            'citations': {key: {'statute_id': 'zz-law', 'article': '1', 'checked_on': '2026-01-01'}
                          for key in {**BASE}}, 'reviewed_by': None, 'reviewed_on': None})))
        self.assertEqual(got['N1'] + got['N2'] + got['M'], F(7, 80))
        self.assertIsNotNone(two_pass.bequest)


if __name__ == '__main__':
    unittest.main()
