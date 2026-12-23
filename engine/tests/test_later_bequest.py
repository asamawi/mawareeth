"""A later estate that may owe an Obligatory bequest is refused, and the rule values Egypt and Morocco added. Synthetic rules."""
import unittest
from fractions import Fraction as F

from engine import offset_questions, parse_preset, school_rule_set
from engine import contracts as c
from engine.tests.test_bequest import BASE, CITE, doc, evidence, filled, refusal, rules, run, shares

BOTH = {'bequest_lines': 'sons_and_daughters'}


def later(deceased, heirs, order=2):
    return {'order': order, 'deceased': deceased,
            'heirs': [{'person': person, 'relationship': relationship} for person, relationship in heirs]}


def widow(estate, extra=(), edges=(), persons=None):
    """A wife, a son X, a daughter D and a dead son S with a son G; then the wife dies."""
    rows = persons or [('W', 'wife', 'died_later', 2), ('X', 'son', 'alive'), ('D', 'daughter', 'alive'),
                       ('S', 'son', 'died_before_or_with'), ('G', 'son_of_son', 'alive')]
    return doc([*rows, *extra], ['W', 'X', 'D'], [('parent_of', 'S', 'G'), *edges], later=[later('W', estate)])


class LaterEstateTests(unittest.TestCase):
    def test_a_widow_with_a_dead_sons_child_is_refused_listed_or_not(self):
        for heirs in ([('X', 'son'), ('D', 'daughter')], [('X', 'son'), ('D', 'daughter'), ('G', 'son_of_son')]):
            with self.subTest(heirs=heirs):
                self.assertEqual(refusal(widow(heirs), rules()), 'manasikhat_unsupported')

    def test_a_school_still_divides_the_later_estate(self):
        self.assertEqual(run(widow([('X', 'son'), ('D', 'daughter')]), school_rule_set('hanafi')).status, 'calculated')

    def test_a_dead_son_known_to_have_another_mother_owes_nothing(self):
        document = widow([('X', 'son'), ('D', 'daughter')], extra=[('V', 'wife', 'alive')], edges=[('parent_of', 'V', 'S')])
        document['estates'][0]['heirs'].append({'person': 'V', 'relationship': 'wife'})
        self.assertEqual(run(document, rules()).status, 'calculated')

    def test_a_grandchild_who_inherits_in_the_later_estate_is_owed_nothing(self):
        document = doc([('W', 'wife', 'died_later', 2), ('S', 'son', 'died_before_or_with'), ('G', 'son_of_son', 'alive')],
                       ['W', 'G'], [('parent_of', 'S', 'G')], later=[later('W', [('G', 'son_of_son')])])
        self.assertEqual(run(document, rules()).status, 'calculated')

    def test_the_first_deceased_is_a_dead_child_in_a_parents_later_estate(self):
        persons = [('F', 'father', 'died_later', 2), ('X', 'son', 'alive'), ('B', 'brother', 'alive')]
        blocked = doc(persons, ['F', 'X', 'B'], later=[later('F', [('B', 'son'), ('X', 'son_of_son')])])
        self.assertEqual(refusal(blocked, rules()), 'manasikhat_unsupported')
        # the same family with the grandson left out of the father's heirs
        unlisted = doc(persons, ['F', 'X', 'B'], later=[later('F', [('B', 'son')])])
        self.assertEqual(refusal(unlisted, rules()), 'manasikhat_unsupported')
        # without another son the grandson inherits from the father
        alone = doc(persons[:2], ['F', 'X'], later=[later('F', [('X', 'son_of_son')])])
        self.assertEqual(run(alone, rules()).status, 'calculated')

    def test_an_heir_who_died_later_leaves_children_the_next_estate_may_owe(self):
        document = doc([('W', 'wife', 'died_later', 3), ('X', 'son', 'alive'), ('Y', 'son', 'died_later', 2),
                        ('G', 'son_of_son', 'alive')], ['W', 'X', 'Y', 'G'], [('parent_of', 'Y', 'G')],
                       later=[later('Y', [('W', 'mother'), ('G', 'son')]), later('W', [('X', 'son')], 3)])
        self.assertEqual(refusal(document, rules()), 'manasikhat_unsupported')

    def test_a_daughters_child_counts_only_when_the_law_covers_the_daughters_line(self):
        document = doc([('W', 'wife', 'died_later', 2), ('X', 'son', 'alive'), ('S', 'daughter', 'died_before_or_with'),
                        ('G', 'son_of_daughter', 'alive')], ['W', 'X'], [('parent_of', 'S', 'G')],
                       later=[later('W', [('X', 'son')])])
        self.assertEqual(run(document, rules()).status, 'calculated')
        self.assertEqual(refusal(document, rules(**BOTH)), 'manasikhat_unsupported')

    def test_a_blocked_grandchild_with_a_living_parent_is_owed_nothing(self):
        def family(edges):
            return doc([('W', 'wife', 'died_later', 2), ('X', 'son', 'alive'), ('G', 'son_of_son', 'alive')],
                       ['W', 'X', 'G'], edges, later=[later('W', [('X', 'son'), ('G', 'son_of_son')])])
        self.assertEqual(run(family([('parent_of', 'X', 'G')]), rules()).status, 'calculated')
        # nobody says whose child G is: the parent may be dead
        self.assertEqual(refusal(family([]), rules()), 'manasikhat_unsupported')

    def test_an_unrelated_later_estate_is_still_divided_and_nothing_is_asked_when_it_refuses(self):
        document = doc([('W', 'wife', 'alive'), ('X', 'son', 'died_later', 2), ('S', 'son', 'died_before_or_with'),
                        ('G', 'son_of_son', 'alive'), ('K', None, 'alive')], ['W', 'X'], [('parent_of', 'S', 'G')],
                       later=[later('X', [('W', 'mother'), ('K', 'son')])])
        self.assertEqual(run(document, rules()).status, 'calculated')
        asked = c.parse_family(widow([('X', 'son'), ('D', 'daughter')]))
        self.assertEqual(offset_questions(asked, rules()), ())


def zero_residue(grandchild='son_of_son'):
    """Dar al-Ifta fatwa 3228: a husband, both parents, two daughters and a dead son's child."""
    return doc([('H', 'husband', 'alive'), ('F', 'father', 'alive'), ('M', 'mother', 'alive'), ('A', 'daughter', 'alive'),
                ('B', 'daughter', 'alive'), ('S', 'son', 'died_before_or_with'), ('G', grandchild, 'alive')],
               ['H', 'F', 'M', 'A', 'B', 'G'], [('parent_of', 'S', 'G')])


class IfShareTests(unittest.TestCase):
    EXPECTED = {'H': F(19, 120), 'F': F(19, 180), 'M': F(19, 180), 'A': F(19, 90), 'B': F(19, 90), 'G': F(5, 24)}

    def test_an_heir_left_with_nothing_takes_the_bequest(self):
        for grandchild in ('son_of_son', 'daughter_of_son'):
            with self.subTest(grandchild=grandchild):
                result = run(zero_residue(grandchild), rules(bequest_excluded_if_heir='if_share'))
                self.assertEqual((shares(result), result.unallocated), (self.EXPECTED, 0))
                self.assertEqual([a.kind for a in result.allocations if a.person == 'G'], ['bequest'])

    def test_true_still_excludes_every_unblocked_heir(self):
        self.assertEqual(shares(run(zero_residue(), rules()))['G'], 0)

    def test_an_heir_with_a_share_is_still_excluded(self):
        document = doc([('S', 'son', 'died_before_or_with'), ('D', 'daughter', 'alive'), ('G', 'son_of_son', 'alive')],
                       ['D', 'G'], [('parent_of', 'S', 'G')])
        if_share = rules(bequest_excluded_if_heir='if_share')
        self.assertEqual(shares(run(document, if_share)), {'D': F(1, 2), 'G': F(1, 2)})
        self.assertEqual(evidence(document, if_share)['excluded'], [{'person': 'G', 'branch': 'S', 'reason': 'heir'}])


class RefusedIfNoShareTests(unittest.TestCase):
    RULES = rules(bequest_excluded_if_heir='refused_if_no_share')
    REASON = 'heir_without_share_unsupported'

    def test_a_grandchild_heir_left_with_nothing_refuses_the_family_and_nothing_is_asked(self):
        for grandchild in ('son_of_son', 'daughter_of_son'):
            document = zero_residue(grandchild)
            if grandchild == 'daughter_of_son':  # an heir only beside a grandson: two daughters exclude her alone
                document['persons'].append({**document['persons'][-1], 'id': 'G2', 'gender': 'male', 'relationship': 'son_of_son'})
                document['estates'][0]['heirs'].append({'person': 'G2', 'relationship': 'son_of_son'})
                document['edges'].append({'kind': 'parent_of', 'from': 'S', 'to': 'G2'})
            with self.subTest(grandchild=grandchild):
                self.assertEqual(refusal(document, self.RULES), self.REASON)
                self.assertEqual(offset_questions(c.parse_family(document), self.RULES), ())

    def test_a_grandson_whose_dead_father_is_not_entered_is_refused_too(self):
        document = zero_residue()
        document['persons'] = [row for row in document['persons'] if row['id'] != 'S']
        document['edges'] = []
        self.assertEqual(refusal(document, self.RULES), self.REASON)

    def test_every_other_family_is_the_same_as_with_true(self):
        inherits = doc([('S', 'son', 'died_before_or_with'), ('D', 'daughter', 'alive'), ('G', 'son_of_son', 'alive')],
                       ['D', 'G'], [('parent_of', 'S', 'G')])
        blocked_by_a_son = doc([('X', 'son', 'alive'), ('S', 'son', 'died_before_or_with'), ('G', 'son_of_son', 'alive')],
                               ['X', 'G'], [('parent_of', 'S', 'G')])
        # two daughters exclude a son's daughter: she is not an heir, so she takes the bequest under both values
        for document in (inherits, blocked_by_a_son, zero_residue('daughter_of_son')):
            self.assertEqual(run(document, self.RULES), run(document, rules()))
        # a brother left with nothing is no grandchild: no question of a bequest arises
        brother = doc([('H', 'husband', 'alive'), ('M', 'mother', 'alive'), ('A', 'daughter', 'alive'),
                       ('B', 'daughter', 'alive'), ('R', 'brother', 'alive')], ['H', 'M', 'A', 'B', 'R'])
        self.assertEqual(shares(run(brother, self.RULES))['R'], 0)


class OwnGiftsTests(unittest.TestCase):
    OWN = {'bequest_offsets': 'credit_own_and_top_up'}

    def family(self, gifts=()):
        return doc([('X', 'son', 'alive'), ('S', 'son', 'died_before_or_with'), ('G', 'son_of_son', 'alive')], ['X'],
                   [('parent_of', 'S', 'G')], gifts=gifts, amount=900)

    def test_a_gift_to_the_dead_parent_is_not_asked_and_not_accepted(self):
        asked = [(f.kind, f.person) for f in offset_questions(c.parse_family(self.family()), rules(**self.OWN))]
        self.assertEqual(asked, [('gift', 'G'), ('bequest', 'G')])
        self.assertEqual(refusal(self.family([('S', 90)]), rules(**self.OWN)), 'invalid_family')

    def test_a_gift_to_the_grandchild_is_still_credited(self):
        self.assertEqual(shares(run(self.family([('G', 90)]), rules(**self.OWN)))['G'], F(1, 3) - F(1, 10))
        self.assertEqual(filled(self.family([('G', 90)]), rules(**self.OWN))['gifts'], [{'branch': 'G', 'amount_minor': 90}])

    def test_with_approval_a_bequest_above_the_part_is_refused_and_the_dead_parents_gift_still_is_not_asked(self):
        approval = rules(bequest_offsets='credit_own_and_top_up_with_approval')
        asked = [(f.kind, f.person) for f in offset_questions(c.parse_family(self.family()), approval)]
        self.assertEqual(asked, [('gift', 'G'), ('bequest', 'G')])
        self.assertEqual(refusal(self.family([('S', 90)]), approval), 'invalid_family')
        # G's part is 300 of 900; a gift of 90 leaves 210 for a bequest without the heirs' approval
        for amount, status in ((210, 'calculated'), (211, 'refused')):
            document = {**self.family([('G', 90)]), 'bequests': [{'branch': 'G', 'amount_minor': amount}]}
            with self.subTest(amount=amount):
                self.assertEqual(run(document, approval).status, status)
                self.assertEqual(run(document, rules(**self.OWN)).status, 'calculated')

    def test_only_the_listed_values_are_accepted(self):
        for key, value in (('bequest_excluded_if_heir', 1), ('bequest_excluded_if_heir', 'yes'),
                           ('bequest_offsets', 'credit_own')):
            with self.subTest(key=key, value=value), self.assertRaises(c.ContractError):
                values = {**BASE, key: value}
                parse_preset({'schema_version': 1, 'id': 'zz', 'version': '2026-01-01', 'default_school': 'hanafi',
                              'default_currency': 'SAR', 'settings': {}, 'rules': values,
                              'citations': {k: CITE for k in values}, 'reviewed_by': None, 'reviewed_on': None})


if __name__ == '__main__':
    unittest.main()
