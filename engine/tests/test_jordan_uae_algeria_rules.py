"""Value matrix for the Jordan, UAE and Algeria presets against the shared engine (story 17.1).

Every expectation here is DERIVED from the addendum section A digests. None is a published worked example.
`before_distant_kin` is the older value, which the superseded jo 2019-06-02 uses (a lone spouse takes the remainder
ahead of distant kin, research [11][12]); Jordan's 2019-07-02 rules are `JordanCorrectedValueTests`. The owner decided the UAE class order, the 2:1 treatment, the
spouse-radd interaction and the art. 240 mushtaraka split; only reading the UAE official gazette text is open."""
import copy
import itertools
import random
import unittest
from fractions import Fraction as F

from engine import calculate, school_rule_set, thaw
from engine import contracts as c
from engine import queries as q
from engine.contracts import ContractError
from engine.rule_set import SETTING_SCHEMA
from engine.tests.test_bequest import cap_split, doc, filled, rules as bequest_rules, run, shares as bequest_shares
from engine.tests.test_core import answer_all, family
from engine.tests.test_country_rules import CITE, preset

BEFORE_DISTANT_KIN = preset('hanafi', spouse_radd='before_distant_kin', distant_kin='ranked_classes')
SA = preset(grandfather_with_siblings='blocks', mushtaraka=False, akdariyya=False, spouse_radd='last',
            distant_kin='tanzil_equal')
UAE = preset('maliki', spouse_radd='excluded', distant_kin='tanzil_equal', father_blocks_his_mother=False,
             grandfather_with_siblings='refused_except_akdariyya')
DZ = preset('maliki', spouse_radd='last', distant_kin='first_class_equal')

SUPPORTED, NEW, OPEN = 'supported', 'new', 'open'
# (country, rule key, value, status)
VALUE_MATRIX = (
    ('jo', 'bequest_lines', 'sons', SUPPORTED),
    ('jo', 'bequest_son_line_depth', 'unlimited', SUPPORTED),
    ('ae', 'bequest_lines', 'sons_and_daughters', SUPPORTED),
    ('ae', 'bequest_daughter_line_depth', 'unlimited', SUPPORTED),
    ('dz', 'bequest_lines', 'sons_and_daughters', SUPPORTED),
    ('dz', 'bequest_daughter_line_depth', 1, SUPPORTED),
    ('all', 'person_status', 'died_before_or_with', SUPPORTED),
    ('all', 'bequest_cap', 'one_third', SUPPORTED),
    ('all', 'bequest_split', 'male_double', SUPPORTED),
    ('ae', 'bequest_offsets', 'credit_own_and_top_up', SUPPORTED),
    ('dz', 'bequest_offsets', 'credit_own_and_top_up', SUPPORTED),
    ('ae', 'bequest_excluded_if_heir', 'if_share', SUPPORTED),
    ('dz', 'bequest_excluded_if_heir', 'refused_if_no_share', SUPPORTED),
    ('dz', 'bequest_excluded_if_inherited', 'at_least_share', SUPPORTED),
    ('all', 'bequest_competing', 'obligatory_first', SUPPORTED),
    ('dz', 'bequest_method', 'two_pass', SUPPORTED),
    ('ae', 'bequest_method', 'two_phase', SUPPORTED),
    ('jo', 'distant_kin', 'ranked_classes_equal', NEW),
    ('dz', 'distant_kin', 'first_class_equal', NEW),
    ('ae', 'distant_kin', 'tanzil_equal', SUPPORTED),
    ('ae', 'spouse_radd', 'excluded', SUPPORTED),
    ('dz', 'spouse_radd', 'last', SUPPORTED),
    ('dz', 'grandfather_with_siblings', 'shares', SUPPORTED),
    ('dz', 'akdariyya', True, SUPPORTED),
    ('dz', 'mushtaraka', True, SUPPORTED),
    ('dz', 'father_blocks_his_mother', True, SUPPORTED),
    ('dz', 'no_heirs', 'refused', SUPPORTED),
    ('dz', 'pregnancy', 'refused', SUPPORTED),
    ('dz', 'unknown_death_order', 'refused', SUPPORTED),
    ('jo', 'grandfather_with_siblings', 'by_siblings_present', SUPPORTED),
    ('jo', 'mushtaraka', True, SUPPORTED),
    ('jo', 'spouse_radd', 'included_before_distant_kin', NEW),
    ('jo', 'bequest_method', 'two_phase', SUPPORTED),
    ('jo', 'bequest_excluded_if_heir', 'if_share', SUPPORTED),
    ('jo', 'bequest_offsets', 'credit_own_and_top_up', SUPPORTED),
    ('ae', 'grandfather_with_siblings', 'refused_except_akdariyya', NEW),
    ('ae', 'father_blocks_his_mother', False, SUPPORTED),
    ('ae', 'mushtaraka', True, SUPPORTED),
    ('ae', 'religion', 'sunni_muslim_only', NEW),
    ('ae', 'other_law', 'refused', NEW),
    ('ae', 'official_gazette_text', None, OPEN),
)


def by_rel(rule_set, rels):
    result = calculate(answer_all(family(rels), rule_set), rule_set)
    assert result.status == 'calculated', result
    return result


def share_of(result, index):
    return next(a.share for a in result.allocations if a.person == f'h{index}')


def conserved(test, result):
    test.assertEqual(sum(a.share for a in result.allocations) + result.unallocated, 1)


class ValueMatrixTests(unittest.TestCase):
    def test_supported_and_new_values_parse(self):
        for country, key, value, status in VALUE_MATRIX:
            if status == OPEN:
                continue
            if key == 'person_status':
                continue  # Family document status, not a rule key.
            if key.startswith('bequest_'):
                values = {'bequest_method': 'two_pass', 'bequest_lines': 'sons', 'bequest_son_line_depth': 'unlimited',
                          'bequest_daughter_line_depth': 1, 'bequest_ancestor_blocking': 'own_descendants',
                          'bequest_excluded_if_heir': True, 'bequest_cap': 'one_third',
                          'bequest_split': 'male_double', 'bequest_offsets': 'credit_and_top_up',
                          'bequest_competing': 'obligatory_first', key: value}
                bequest_rules('hanafi', **values)
            elif key in SETTING_SCHEMA:
                self.assertIn(value, SETTING_SCHEMA[key])
            else:
                extra = {'akdariyya': True} if value in ('shares', 'refused_except_akdariyya') else {}
                preset('hanafi', **{key: value}, **extra)

    def test_open_items_are_recorded_only(self):
        self.assertEqual({key for _, key, _, status in VALUE_MATRIX if status == OPEN}, {'official_gazette_text'})

    def test_unknown_value_is_invalid(self):
        with self.assertRaises(ContractError):
            preset('hanafi', spouse_radd='lone_first')


class BeforeDistantKinOrderingTests(unittest.TestCase):
    """The older `before_distant_kin` value, derived from addendum A."""

    def test_lone_wife_beats_distant_kin(self):
        result = by_rel(BEFORE_DISTANT_KIN, ['wife', 'son_of_daughter'])
        self.assertEqual([a.share for a in result.allocations], [F(1), F(0)])
        wife, kin = result.allocations
        self.assertEqual(wife.school_rule, 'radd')
        self.assertEqual(kin.blocked_by, 'heirs')
        conserved(self, result)
        self.assertEqual([a.share for a in by_rel(SA, ['wife', 'son_of_daughter']).allocations], [F(1, 4), F(3, 4)])

    def test_school_refuses_where_the_older_value_answers(self):
        hanafi = school_rule_set('hanafi')
        result = calculate(answer_all(family(['wife', 'son_of_daughter']), hanafi), hanafi)
        self.assertEqual(result.status, 'refused')
        self.assertEqual(result.refusal, 'distant_kin_unsupported')

    def test_lone_husband(self):
        result = by_rel(BEFORE_DISTANT_KIN, ['husband', 'paternal_aunt'])
        self.assertEqual([a.share for a in result.allocations], [F(1), F(0)])
        self.assertEqual(result.allocations[0].school_rule, 'radd')
        self.assertEqual(result.allocations[1].blocked_by, 'heirs')
        conserved(self, result)

    def test_multiple_wives_before_distant_kin(self):
        rels = ['wife', 'wife', 'son_of_daughter']
        order = [0, 1, 2]
        rng = random.Random(171)
        for _ in range(6):
            result = by_rel(BEFORE_DISTANT_KIN, [rels[i] for i in order])
            allocations = {a.person: a for a in result.allocations}
            for original, expected in enumerate((F(1, 2), F(1, 2), F(0))):
                position = order.index(original)
                self.assertEqual(share_of(result, position), expected)
                allocation = allocations[f'h{position}']
                if original < 2:
                    self.assertEqual(allocation.school_rule, 'radd')
                else:
                    self.assertEqual(allocation.blocked_by, 'heirs')
            conserved(self, result)
            rng.shuffle(order)

    def test_spouse_with_fixed_heir(self):
        result = by_rel(BEFORE_DISTANT_KIN, ['wife', 'daughter'])
        conserved(self, result)
        self.assertEqual([a.share for a in result.allocations], [F(1, 8), F(7, 8)])
        self.assertEqual([a.share for a in by_rel(SA, ['wife', 'daughter']).allocations], [F(1, 8), F(7, 8)])

    def test_without_spouse_same_as_ranked_classes(self):
        plain = preset('hanafi', distant_kin='ranked_classes')
        rels = ['son_of_daughter', 'paternal_aunt']
        self.assertEqual([a.share for a in by_rel(BEFORE_DISTANT_KIN, rels).allocations],
                         [a.share for a in by_rel(plain, rels).allocations])

    def test_entry_order_independence(self):
        rng = random.Random(171)
        for rels in (['wife', 'son_of_daughter'], ['husband', 'paternal_aunt'], ['wife', 'daughter'],
                     ['son_of_daughter', 'paternal_aunt']):
            base = {r: share_of(by_rel(BEFORE_DISTANT_KIN, rels), i) for i, r in enumerate(rels)}
            for _ in range(5):
                shuffled = rels[:]
                rng.shuffle(shuffled)
                result = by_rel(BEFORE_DISTANT_KIN, shuffled)
                self.assertEqual({r: share_of(result, i) for i, r in enumerate(shuffled)}, base)

    def test_kinship_mirror_agrees(self):
        from engine.single import Refused, solve
        options = q.relationship_options(family(['wife']), BEFORE_DISTANT_KIN)
        self.assertTrue({'son_of_daughter', 'daughter_of_daughter', 'maternal_grandfather', 'paternal_aunt',
                         'maternal_uncle', 'maternal_aunt'} <= set(options.blocked))
        for rels in (['wife'], ['husband'], ['wife', 'mother'], ['daughter'], ['son_of_daughter']):
            options = q.relationship_options(family(rels), BEFORE_DISTANT_KIN)
            for rel in ('son_of_daughter', 'paternal_aunt', 'maternal_uncle'):
                entries = [(f'h{i}', r) for i, r in enumerate(rels)] + [('candidate', rel)]
                try:
                    solved = solve(entries, BEFORE_DISTANT_KIN.rules)
                except Refused as refusal:
                    self.fail((rels, rel, refusal.reason))
                heir = next(h for h in solved.heirs if h.id == 'candidate')
                self.assertEqual(rel in options.blocked, heir.blocked, (rels, rel))


class JordanCorrectedValueTests(unittest.TestCase):
    """The two 2019 rules (arts. 312 and 310), from the owner's review sheet."""
    RULES = preset('hanafi', spouse_radd='included_before_distant_kin', distant_kin='ranked_classes_equal')

    def test_the_spouse_shares_the_surplus_and_distant_kin_are_equal(self):
        for rels, expected in ((['wife', 'daughter'], [F(1, 5), F(4, 5)]),
                               (['husband', 'mother'], [F(3, 5), F(2, 5)]),
                               (['wife', 'son_of_daughter'], [F(1), F(0)]),
                               (['son_of_daughter', 'daughter_of_daughter'], [F(1, 2), F(1, 2)])):
            with self.subTest(rels=rels):
                result = by_rel(self.RULES, rels)
                self.assertEqual([a.share for a in result.allocations], expected)
                conserved(self, result)

    def test_the_labels_mirror_the_engine(self):
        blocked = q.relationship_options(family(['wife']), self.RULES).blocked
        self.assertTrue({'son_of_daughter', 'paternal_aunt', 'maternal_uncle'} <= set(blocked))
        blocked = q.relationship_options(family(['son_of_daughter']), self.RULES).blocked
        self.assertIn('maternal_grandfather', blocked)
        self.assertNotIn('daughter_of_daughter', blocked)


class FirstClassEqualTests(unittest.TestCase):
    """Algeria art. 168, from items 10 and 11 of the owner's review sheet: only the first class of distant kin
    inherits, in equal shares."""
    RULES = preset('maliki', spouse_radd='last', distant_kin='first_class_equal')
    CALCULATED = (
        (['son_of_daughter', 'daughter_of_daughter'], [F(1, 2), F(1, 2)], [None, None]),
        (['wife', 'son_of_daughter', 'daughter_of_daughter'], [F(1, 4), F(3, 8), F(3, 8)], [None, None, None]),
        (['son_of_daughter', 'son_of_daughter', 'daughter_of_daughter'], [F(1, 3)] * 3, [None] * 3),
        (['wife', 'wife', 'son_of_daughter', 'daughter_of_daughter'],
         [F(1, 8), F(1, 8), F(3, 8), F(3, 8)], [None] * 4),
        (['son_of_daughter', 'maternal_grandfather', 'paternal_aunt'], [F(1), F(0), F(0)],
         [None, 'nearer_distant_kin', 'nearer_distant_kin']),
        (['daughter', 'paternal_aunt'], [F(1), F(0)], [None, 'heirs']),
        (['wife'], [F(1)], [None]),
    )
    REFUSED = (
        ['paternal_aunt'], ['maternal_grandfather'], ['maternal_uncle', 'maternal_aunt'], ['wife', 'paternal_aunt'],
        ['husband', 'maternal_grandfather'], ['maternal_grandfather', 'paternal_aunt'],
    )

    def orders(self, rels):
        return sorted(set(itertools.permutations(rels)))

    def test_calculated_families_in_every_entry_order(self):
        for rels, shares, blockers in self.CALCULATED:
            expected = sorted(zip(rels, shares, blockers), key=repr)
            for order in self.orders(rels):
                with self.subTest(rels=order):
                    result = by_rel(self.RULES, list(order))
                    found = {a.person: a for a in result.allocations}
                    got = [(rel, found[f'h{i}'].share, found[f'h{i}'].blocked_by) for i, rel in enumerate(order)]
                    self.assertEqual(sorted(got, key=repr), expected)
                    for i, rel in enumerate(order):
                        a = found[f'h{i}']
                        if rel in ('son_of_daughter', 'daughter_of_daughter') and a.blocked_by is None:
                            self.assertEqual((a.rule, a.condition), ('distant_kin_ranked', 'distant_class_1'))
                    conserved(self, result)

    def test_only_other_distant_kin_is_refused_with_no_shares(self):
        for rels in self.REFUSED:
            for order in self.orders(rels):
                with self.subTest(rels=order):
                    result = calculate(answer_all(family(list(order)), self.RULES), self.RULES)
                    self.assertEqual((result.status, result.refusal, result.allocations),
                                     ('refused', 'distant_kin_unsupported', ()))

    def test_the_labels_mirror_the_engine(self):
        from engine.single import Case, Heir
        kin = ('son_of_daughter', 'daughter_of_daughter', 'maternal_grandfather', 'paternal_aunt', 'maternal_uncle',
               'maternal_aunt')
        families = [[], ['wife'], ['husband'], ['daughter'], ['mother'], ['son'], ['brother']]
        families += [[rel] for rel in kin] + [['wife', rel] for rel in kin]
        for rels in families:
            blocked = q.relationship_options(family(rels), self.RULES).blocked
            for rel in kin:
                if rel in rels and rel == 'maternal_grandfather':
                    continue  # there is only one
                with self.subTest(rels=rels, candidate=rel):
                    case = Case([Heir(f'h{i}', r) for i, r in enumerate(rels)] + [Heir('candidate', rel)],
                                self.RULES.rules, None)
                    heir = next(h for h in case.classify() if h.id == 'candidate')
                    self.assertEqual(rel in blocked, heir.blocked)


class UaeAlgeriaTests(unittest.TestCase):
    def test_uae_sole_spouse_with_distant_kin(self):
        result = by_rel(UAE, ['husband', 'son_of_daughter'])
        self.assertEqual([a.share for a in result.allocations], [F(1, 2), F(1, 2)])
        conserved(self, result)

    def test_algeria_spouse_radd_last(self):
        result = by_rel(DZ, ['wife', 'son_of_daughter'])
        self.assertEqual([a.share for a in result.allocations], [F(1, 4), F(3, 4)])
        conserved(self, result)
        result = by_rel(DZ, ['wife'])
        self.assertEqual([a.share for a in result.allocations], [F(1)])
        conserved(self, result)


class ParentsShareTests(unittest.TestCase):
    """The parent's-share reading is what two_pass computes (derived by hand, not published)."""

    def test_two_pass_parents_share(self):
        document = cap_split()
        result = run(document, bequest_rules(bequest_competing='obligatory_first'))
        self.assertEqual(bequest_shares(result), {'W': F(1, 12), 'X': F(7, 12), 'G': F(2, 9), 'H': F(1, 9)})
        conserved(self, result)

    def test_two_phase_has_its_own_numbers(self):
        # the cap binds here, so two_phase gives the same capped answer on identical input
        result = run(cap_split(), bequest_rules(bequest_method='two_phase', bequest_competing='obligatory_first'))
        self.assertEqual(bequest_shares(result), {'W': F(1, 12), 'X': F(7, 12), 'G': F(2, 9), 'H': F(1, 9)})
        conserved(self, result)

    def three_sons(self):
        return doc([('W', 'wife', 'alive'), ('X', 'son', 'alive'), ('Y', 'son', 'alive'), ('Z', 'son', 'alive'),
                    ('S', 'son', 'died_before_or_with'), ('G', 'son_of_son', 'alive'),
                    ('H', 'daughter_of_son', 'alive')], ['W', 'X', 'Y', 'Z', 'G', 'H'],
                   [('parent_of', 'S', 'G'), ('parent_of', 'S', 'H')])

    def test_uncapped_parents_share_equals_two_pass_not_two_phase(self):
        # wife, three living sons, predeceased son S with G and H. Hand reading: S's share as if alive is
        # 7/8 / 4 = 7/32 (under the cap), split 2:1 (G 7/48, H 7/96), and the remainder 25/32 divided normally.
        two_pass = run(self.three_sons(), bequest_rules(bequest_competing='obligatory_first'))
        self.assertEqual(bequest_shares(two_pass), {'W': F(25, 256), 'X': F(175, 768), 'Y': F(175, 768),
                                                    'Z': F(175, 768), 'G': F(7, 48), 'H': F(7, 96)})
        conserved(self, two_pass)
        two_phase = run(self.three_sons(), bequest_rules(bequest_method='two_phase', bequest_competing='obligatory_first'))
        self.assertEqual(bequest_shares(two_phase), {'W': F(157, 1536), 'X': F(1099, 4608), 'Y': F(1099, 4608),
                                                     'Z': F(1099, 4608), 'G': F(35, 288), 'H': F(35, 576)})
        conserved(self, two_phase)

    def two_branches(self):
        return doc([('X', 'son', 'alive'), ('S1', 'son', 'died_before_or_with'),
                    ('S2', 'son', 'died_before_or_with'), ('G1', 'son_of_son', 'alive'),
                    ('G2', 'son_of_son', 'alive')], ['X', 'G1', 'G2'],
                   [('parent_of', 'S1', 'G1'), ('parent_of', 'S2', 'G2')])

    def test_aggregate_cap_across_branches(self):
        document = self.two_branches()
        result = run(document, bequest_rules(bequest_competing='obligatory_first'))
        self.assertEqual(bequest_shares(result), {'X': F(2, 3), 'G1': F(1, 6), 'G2': F(1, 6)})
        conserved(self, result)

    def test_input_document_unchanged(self):
        rule_set = bequest_rules(bequest_competing='obligatory_first')
        for fixture in (cap_split, self.three_sons, self.two_branches):
            document = filled(fixture(), rule_set)
            before = copy.deepcopy(document)
            calculate(answer_all(c.parse_family(document), rule_set), rule_set)
            self.assertEqual(document, before)
