"""Country-shaped rule sets through the shared engine: no preset-id or country branches, rule values only.

Saudi-shaped expectations are research-derived fixtures (derived from research [8] art. N; checked at
the owner gate). They are never School known answers."""
import unittest
from fractions import Fraction as F

from engine.contracts import ContractError
from engine import RuleSet, calculate, evaluate, thaw, parse_preset, school_rule_set
from engine.tests.test_core import SCHOOLS, answer_all, family
from engine.tests.test_layered import layered_document

CITE = {'statute_id': 'zz-law', 'article': '1', 'checked_on': '2026-01-01'}


def preset(default_school='hanbali', **rules):
    return parse_preset({
        'schema_version': 1, 'id': 'zz', 'version': '2026-01-01', 'default_school': default_school,
        'default_currency': 'SAR', 'settings': {}, 'rules': rules,
        'citations': {key: CITE for key in rules}, 'reviewed_by': None, 'reviewed_on': None})


# derived from research [8] arts. 231-235 (grandfather excludes siblings, no akdariyya), no mushtaraka sharing,
# spouse-last radd; checked at the owner gate
SA = preset(grandfather_with_siblings='blocks', mushtaraka=False, akdariyya=False, spouse_radd='last')


def by(rule_set, rels):
    result = calculate(answer_all(family(rels), rule_set), rule_set)
    assert result.status == 'calculated', result
    return {a.person: a.share for a in result.allocations}, result


def values(rule_set, rels):
    return list(by(rule_set, rels)[0].values())


class SchoolValueTests(unittest.TestCase):
    def test_school_values(self):
        for school in SCHOOLS:
            rules = school_rule_set(school).rules
            self.assertEqual(rules['akdariyya'], school != 'hanafi', school)
            self.assertEqual(rules['spouse_radd'], 'excluded', school)

    def test_akdariyya_family_keeps_the_school_answer(self):
        rels = ['husband', 'mother', 'grandfather', 'sister']
        for school in ('hanbali', 'maliki', 'shafii'):
            shares, result = by(school_rule_set(school), rels)
            self.assertEqual(list(shares.values()), [F(9, 27), F(6, 27), F(8, 27), F(4, 27)], school)
            self.assertEqual([a.rule for a in result.allocations][2:], ['akdariyya', 'akdariyya'], school)

    def test_hanafi_has_no_akdariyya(self):
        shares, result = by(school_rule_set('hanafi'), ['husband', 'mother', 'grandfather', 'sister'])
        self.assertEqual(list(shares.values()), [F(1, 2), F(1, 3), F(1, 6), F(0)])
        self.assertNotIn('akdariyya', repr(result))

    def test_wife_alone_under_every_school(self):
        for school in ('hanafi', 'maliki', 'shafii', 'hanbali'):
            shares, result = by(school_rule_set(school), ['wife'])
            self.assertEqual(list(shares.values()), [F(1, 4)], school)
            self.assertEqual(result.unallocated, F(3, 4), school)


class SaudiShapedTests(unittest.TestCase):
    def test_rules_are_read_from_values(self):
        self.assertEqual(SA.school, 'hanbali')
        self.assertEqual(SA.rules['spouse_radd'], 'last')
        self.assertFalse(SA.rules['akdariyya'])

    def test_grandfather_excludes_brother(self):
        self.assertEqual(values(SA, ['grandfather', 'brother']), [F(1), F(0)])
        self.assertEqual(values(school_rule_set('hanbali'), ['grandfather', 'brother']), [F(1, 2), F(1, 2)])

    def test_no_akdariyya(self):
        rels = ['husband', 'mother', 'grandfather', 'sister']
        shares, result = by(SA, rels)
        self.assertEqual(list(shares.values()), [F(1, 2), F(1, 3), F(1, 6), F(0)])
        self.assertNotIn('akdariyya', repr(result))
        school_shares, school_result = by(school_rule_set('hanbali'), rels)
        self.assertIn('akdariyya', repr(school_result))
        self.assertNotEqual(list(school_shares.values()), list(shares.values()))

    def test_no_mushtaraka(self):
        rels = ['husband', 'mother', 'maternal_brother', 'maternal_brother', 'brother']
        expected = [F(1, 2), F(1, 6), F(1, 6), F(1, 6), F(0)]
        self.assertEqual(values(SA, rels), expected)
        self.assertEqual(values(preset('hanafi'), rels), expected)
        for school in ('maliki', 'shafii'):
            self.assertNotEqual(values(school_rule_set(school), rels), expected)

    def test_spouse_last_radd(self):
        self.assertEqual(values(SA, ['wife', 'daughter']), [F(1, 8), F(7, 8)])
        shares, result = by(SA, ['wife'])
        self.assertEqual(list(shares.values()), [F(1)])
        self.assertEqual(result.unallocated, 0)
        self.assertEqual([s.step for s in result.steps], ['base', 'radd'])
        self.assertEqual(result.allocations[0].school_rule, 'radd')
        self.assertEqual(values(SA, ['husband']), [F(1)])
        self.assertEqual(values(SA, ['wife'] * 4), [F(1, 4)] * 4)
        self.assertEqual(values(SA, ['husband', 'mother']), [F(1, 2), F(1, 2)])
        shares, result = by(SA, ['wife', 'son'])
        self.assertEqual(list(shares.values()), [F(1, 8), F(7, 8)])
        self.assertNotIn('radd', [s.step for s in result.steps])

    def test_spouse_radd_table(self):
        table = thaw(evaluate(answer_all(family(['wife']), SA), SA).table)
        self.assertEqual([(c['code'], c['total']) for c in table['columns']], [('base', 4), ('radd', 1)])
        self.assertEqual([[x['value'] for x in r['cells']] for r in table['rows']], [[1, 1]])
        table = thaw(evaluate(answer_all(family(['wife'] * 4), SA), SA).table)
        self.assertEqual([(c['code'], c['total']) for c in table['columns']],
                         [('base', 4), ('radd', 1), ('correction', 4)])
        self.assertEqual([r['cells'][-1]['value'] for r in table['rows']], [1, 1, 1, 1])

    def test_spouse_radd_tag_under_a_later_scholars_default(self):
        shares, result = by(preset('maliki', spouse_radd='last'), ['wife'])
        self.assertEqual(list(shares.values()), [F(1)])
        self.assertEqual(result.allocations[0].school_rule, 'radd')

    def test_lone_wife_under_schools(self):
        for school in SCHOOLS[:4]:
            shares, result = by(school_rule_set(school), ['wife'])
            self.assertEqual(list(shares.values()), [F(1, 4)])
            self.assertEqual(result.unallocated, F(3, 4))

    def test_single_settings(self):
        only_radd = preset(spouse_radd='last')
        self.assertEqual(values(only_radd, ['wife']), [F(1)])
        self.assertEqual(values(only_radd, ['grandfather', 'brother']), [F(1, 2), F(1, 2)])
        no_akdariyya = preset(grandfather_with_siblings='blocks', akdariyya=False)
        # a lone wife leaves 3/4 with no heir, which a Country refuses rather than fills
        self.assertEqual(calculate(answer_all(family(['wife']), no_akdariyya), no_akdariyya).refusal, 'no_heirs_unsupported')
        self.assertEqual(values(no_akdariyya, ['grandfather', 'brother']), [F(1), F(0)])

    def test_later_death(self):
        doc = layered_document([('W', 'wife'), ('S', 'son')], [('S', [('V', 'wife')])])
        from engine import contracts as c
        result = calculate(answer_all(c.parse_family(doc), SA), SA)
        self.assertEqual(result.status, 'calculated')
        layer = result.layers[0]
        self.assertEqual([a.share for a in layer.allocations], [F(1)])
        self.assertEqual(layer.unallocated, 0)


class InvalidRuleTests(unittest.TestCase):
    def test_unsupported_values_and_combinations(self):
        rules = dict(school_rule_set('hanbali').rules)
        for change in ({'grandfather_with_siblings': 'shares', 'akdariyya': False},
                       {'grandfather_with_siblings': 'refused_except_akdariyya', 'akdariyya': False},
                       {'spouse_radd': 'always'}, {'akdariyya': 'yes'}, {'akdariyya': 1}):
            with self.subTest(change=change):
                with self.assertRaises(ContractError) as raised:
                    RuleSet('hanbali', {**rules, **change}, {})
                self.assertEqual(raised.exception.code, 'invalid_contract')
        with self.assertRaises(ContractError) as raised:
            preset(grandfather_with_siblings='shares', akdariyya=False)
        self.assertEqual(raised.exception.code, 'invalid_contract')
        with self.assertRaises(ContractError) as raised:
            preset(grandfather_with_siblings='refused_except_akdariyya', akdariyya=False)
        self.assertEqual(raised.exception.code, 'invalid_contract')
        with self.assertRaises(ContractError):
            preset('hanafi', akdariyya=False, grandfather_with_siblings='shares')

    def test_blocks_with_either_akdariyya_value(self):
        for value in (True, False):
            RuleSet('hanbali', {**school_rule_set('hanbali').rules, 'grandfather_with_siblings': 'blocks',
                                'akdariyya': value}, {})


if __name__ == '__main__':
    unittest.main()
