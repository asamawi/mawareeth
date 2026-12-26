"""Country facts: what a rule set asks per estate, what each answer does, and that Schools are untouched."""
import copy
import unittest
from dataclasses import replace
from fractions import Fraction as F

from engine import (FACT_QUESTIONS, RELIGION_ANSWERS, SECT_ANSWERS, calculate, fact_questions, parse_preset, refusal, required_facts,
                    school_rule_set)
from engine import contracts as c
from engine.contracts.family import Answer
from engine.rule_set import COUNTRY_SETTING_DEFAULTS, SETTING_SCHEMA
from engine.tests.test_core import SCHOOLS, answer_all, family, family_document, later_deaths_document, person
from engine.tests.test_country_rules import CITE, preset
from engine.tests.test_layered import layered_document

YES_NO = ('pregnancy', 'killing', 'mixed_religion', 'unknown_death_order')
REFUSES = {('pregnancy', True): 'pregnancy_unsupported', ('killing', True): 'killing_unsupported',
           ('mixed_religion', True): 'mixed_religion_unsupported',
           ('unknown_death_order', True): 'unknown_death_order_unsupported'}


def with_settings(**settings):
    return parse_preset({
        'schema_version': 1, 'id': 'zy', 'version': '2026-01-01', 'default_school': 'hanafi',
        'default_currency': 'LBP', 'settings': settings, 'rules': {}, 'citations': {},
        'reviewed_by': None, 'reviewed_on': None})


ZZ = preset()
ZY = with_settings(sect='sunni_only')


def answered(fam, rule_set, **overrides):
    return answer_all(fam, rule_set, **overrides)


def put(fam, question, value, person=None):
    kept = tuple(a for a in fam.answers if (a.question, a.person) != (question, person))
    return replace(fam, answers=kept + (Answer(question, person, value),))


class VocabularyTests(unittest.TestCase):
    def test_vocabularies(self):
        self.assertEqual(FACT_QUESTIONS, ('died_before_law', 'sect', 'religion', 'other_law', 'pregnancy', 'killing', 'mixed_religion', 'unknown_death_order',
                                          'child_spouse_alive', 'child_other_parent', 'child_parent_alive',
                                          'child_half_siblings', 'child_already_inherited'))
        self.assertEqual(SECT_ANSWERS, ('sunni', 'shia', 'other_religion', 'unknown'))
        self.assertEqual(RELIGION_ANSWERS, ('sunni', 'shia', 'not_muslim', 'unknown'))

    def test_parse_preset_lays_the_defaults_under_the_settings(self):
        self.assertEqual(dict(ZZ.settings), COUNTRY_SETTING_DEFAULTS)
        self.assertEqual(dict(ZY.settings), {**COUNTRY_SETTING_DEFAULTS, 'sect': 'sunni_only'})
        for school in SCHOOLS:
            self.assertEqual(dict(school_rule_set(school).settings), {})

    def test_schema_accepts_only_declared_modes(self):
        # `applies_from` has no default: a preset without it asks nothing about the date
        self.assertEqual(set(SETTING_SCHEMA), {*COUNTRY_SETTING_DEFAULTS, 'applies_from', 'religion', 'other_law'})
        for bad in ({'sect': 'shia_only'}, {'pregnancy': 'reserve'}, {'no_heirs': 'treasury'}):
            with self.assertRaises(c.ContractError):
                with_settings(**bad)


class ReligionAndOtherLawTests(unittest.TestCase):
    RULES = with_settings(religion='sunni_muslim_only', other_law='refused')

    def test_absent_by_default_so_nothing_new_is_asked(self):
        self.assertEqual([f.question for f in fact_questions(family(['wife', 'son']), ZZ)], list(YES_NO))

    def test_asked_of_each_estate_after_sect(self):
        rules = with_settings(sect='sunni_only', religion='sunni_muslim_only', other_law='refused')
        facts = fact_questions(family(['wife', 'son']), rules)
        self.assertEqual([f.question for f in facts], ['sect', 'religion', 'other_law', *YES_NO])
        self.assertEqual(facts[1].options, RELIGION_ANSWERS)
        later = fact_questions(c.parse_family(later_deaths_document()), self.RULES)
        self.assertEqual([(f.person, f.question) for f in later if f.question in ('religion', 'other_law')],
                         [(None, 'religion'), (None, 'other_law'), ('h0', 'religion'), ('h0', 'other_law')])

    def test_each_answer_has_its_own_refusal(self):
        for question, value, reason in (('religion', 'shia', 'religion_shia_unsupported'),
                                        ('religion', 'not_muslim', 'religion_not_muslim'),
                                        ('religion', 'unknown', 'religion_unknown'),
                                        ('other_law', True, 'other_law_unsupported')):
            with self.subTest(question=question, value=value):
                fam = answered(family(['wife', 'son']), self.RULES, **{question: value})
                self.assertEqual(calculate(fam, self.RULES).refusal, reason)

    def test_a_sect_answer_is_not_a_religion_answer(self):
        fam = put(answered(family(['wife', 'son']), self.RULES), 'religion', 'other_religion')
        self.assertEqual(calculate(fam, self.RULES).refusal, 'facts_required')


class AskedFactsTests(unittest.TestCase):
    def test_schools_ask_nothing(self):
        fam = family(['wife', 'son'])
        for school in SCHOOLS:
            rule_set = school_rule_set(school)
            self.assertEqual((fact_questions(fam, rule_set), required_facts(fam, rule_set)), ((), ()))

    def test_country_asks_four_yes_no_questions_for_the_first_estate(self):
        facts = fact_questions(family(['wife', 'son']), ZZ)
        self.assertEqual([(f.question, f.person, f.options) for f in facts],
                         [(q, None, (True, False)) for q in YES_NO])
        self.assertEqual(required_facts(family(['wife', 'son']), ZZ), facts)

    def test_sect_comes_first_when_asked(self):
        facts = fact_questions(family(['wife', 'son']), ZY)
        self.assertEqual([f.question for f in facts], ['sect', *YES_NO])
        self.assertEqual(facts[0].options, SECT_ANSWERS)

    def test_each_later_estate_is_asked_by_its_deceased(self):
        fam = c.parse_family(later_deaths_document())
        facts = fact_questions(fam, ZZ)
        self.assertEqual([(f.person, f.question) for f in facts],
                         [(None, q) for q in YES_NO] + [('h0', q) for q in YES_NO])

    def test_an_answer_removes_the_fact_from_the_required_ones(self):
        fam = put(family(['wife', 'son']), 'killing', False)
        self.assertEqual([f.question for f in required_facts(fam, ZZ)], ['pregnancy', 'mixed_religion', 'unknown_death_order'])

    def test_an_invalid_value_counts_as_missing(self):
        fam = family(['wife', 'son'])
        for question, value in (('pregnancy', 'maybe'), ('pregnancy', 'sunni'), ('killing', 1)):
            with self.subTest(question=question, value=value):
                bad = replace(fam, answers=(Answer(question, None, value),))
                self.assertIn(question, [f.question for f in required_facts(bad, ZZ)])
        bad = replace(fam, answers=(Answer('sect', None, 'maybe'),))
        self.assertIn('sect', [f.question for f in required_facts(bad, ZY)])

    def test_an_answer_for_the_wrong_estate_is_missing(self):
        fam = c.parse_family(later_deaths_document())
        only_root = answered(fam, ZZ)
        only_root = replace(only_root, answers=tuple(a for a in only_root.answers if a.person is None))
        self.assertEqual({f.person for f in required_facts(only_root, ZZ)}, {'h0'})


class EvaluationTests(unittest.TestCase):
    def fam(self):
        return family(['wife', 'son'])

    def test_missing_facts(self):
        for rule_set in (ZZ, ZY):
            result = calculate(self.fam(), rule_set)
            self.assertEqual((result.status, result.refusal, result.allocations), ('refused', 'facts_required', ()))
            self.assertEqual(refusal(self.fam(), rule_set), 'facts_required')

    def test_supported(self):
        result = calculate(answered(self.fam(), ZZ), ZZ)
        self.assertEqual(result.status, 'calculated')
        self.assertEqual([a.share for a in result.allocations], [F(1, 8), F(7, 8)])
        self.assertEqual(calculate(answered(self.fam(), ZY), ZY).status, 'calculated')

    def test_every_situation_refuses(self):
        for (question, value), reason in REFUSES.items():
            with self.subTest(question=question):
                result = calculate(put(answered(self.fam(), ZZ), question, value), ZZ)
                self.assertEqual((result.status, result.refusal, result.allocations), ('refused', reason, ()))

    def test_every_sect_answer(self):
        expected = {'sunni': None, 'shia': 'sect_shia_unsupported', 'other_religion': 'sect_other_religion',
                    'unknown': 'sect_unknown'}
        for value, reason in expected.items():
            with self.subTest(value=value):
                result = calculate(put(answered(self.fam(), ZY), 'sect', value), ZY)
                self.assertEqual(result.refusal, reason)
                self.assertEqual(result.status, 'refused' if reason else 'calculated')

    def test_a_refusing_answer_beats_a_missing_one(self):
        fam = put(self.fam(), 'killing', True)
        self.assertEqual(calculate(fam, ZZ).refusal, 'killing_unsupported')

    def test_the_first_refusing_answer_in_question_order_decides(self):
        fam = put(put(answered(self.fam(), ZY), 'unknown_death_order', True), 'pregnancy', True)
        self.assertEqual(calculate(fam, ZY).refusal, 'pregnancy_unsupported')
        fam = put(fam, 'sect', 'shia')
        self.assertEqual(calculate(fam, ZY).refusal, 'sect_shia_unsupported')

    def test_a_refusing_answer_in_a_later_estate_refuses_after_an_earlier_one_is_missing(self):
        fam = c.parse_family(later_deaths_document())
        fam = put(fam, 'killing', True, 'h0')
        self.assertEqual(calculate(fam, ZZ).refusal, 'killing_unsupported')

    def test_changing_an_answer_back_calculates_again(self):
        fam = put(answered(self.fam(), ZY), 'sect', 'shia')
        self.assertEqual(calculate(fam, ZY).status, 'refused')
        self.assertEqual(calculate(put(fam, 'sect', 'sunni'), ZY).status, 'calculated')

    def test_answers_to_questions_not_asked_are_ignored(self):
        fam = replace(self.fam(), answers=(Answer('sect', None, 'shia'), Answer('killing', None, True)))
        for school in SCHOOLS[:4]:
            self.assertEqual(calculate(fam, school_rule_set(school)), calculate(self.fam(), school_rule_set(school)))
        # a Country that does not ask sect ignores a Shia answer
        result = calculate(put(answered(self.fam(), ZZ), 'sect', 'shia'), ZZ)
        self.assertEqual(result.status, 'calculated')

    def test_gifts_and_bequests_still_refuse(self):
        document = family_document(['son', 'wife'])
        document['bequests'].append({'branch': 'h0', 'amount_minor': 1000})
        fam = answered(c.parse_family(document), ZZ)
        self.assertEqual(calculate(fam, ZZ).refusal, 'invalid_family')

    def test_the_existing_checks_come_before_facts(self):
        self.assertEqual(calculate(family(['father', 'father']), ZZ).refusal, 'invalid_family')
        self.assertEqual(calculate(family(['son']), with_settings_school('jafari')).refusal, 'school_not_supported')


def with_settings_school(school):
    return parse_preset({
        'schema_version': 1, 'id': 'zy', 'version': '2026-01-01', 'default_school': school,
        'default_currency': 'LBP', 'settings': {}, 'rules': {}, 'citations': {}, 'reviewed_by': None,
        'reviewed_on': None})


class NoHeirsTests(unittest.TestCase):
    def test_a_lone_wife_leaves_an_unallocated_rest(self):
        fam = answered(family(['wife']), ZZ)
        result = calculate(fam, ZZ)
        self.assertEqual((result.status, result.refusal, result.allocations), ('refused', 'no_heirs_unsupported', ()))

    def test_schools_still_leave_the_rest_unallocated(self):
        result = calculate(family(['wife']), school_rule_set('hanbali'))
        self.assertEqual((result.status, result.unallocated), ('calculated', F(3, 4)))

    def test_a_fully_allocated_estate_passes(self):
        self.assertEqual(calculate(answered(family(['wife', 'son']), ZZ), ZZ).unallocated, F(0))


class LaterLayerTests(unittest.TestCase):
    def doc(self):
        return c.parse_family(layered_document([('W', 'wife'), ('S', 'son')], [('S', [('V', 'wife'), ('C', 'son')])]))

    def test_the_later_layer_needs_its_own_answers(self):
        fam = self.doc()
        root_only = replace(answered(fam, ZZ), answers=tuple(Answer(q, None, False) for q in YES_NO))
        result = calculate(root_only, ZZ)
        self.assertEqual((result.status, result.refusal, result.layers), ('refused', 'facts_required', ()))
        self.assertEqual({f.person for f in required_facts(root_only, ZZ)}, {'S'})
        self.assertEqual(calculate(answered(fam, ZZ), ZZ).status, 'calculated')

    def test_a_refusal_in_the_later_layer_refuses_the_whole_case(self):
        fam = put(answered(self.doc(), ZZ), 'pregnancy', True, 'S')
        result = calculate(fam, ZZ)
        self.assertEqual((result.status, result.refusal, result.allocations, result.layers),
                         ('refused', 'pregnancy_unsupported', (), ()))

    def test_a_later_religion_or_other_law_answer_refuses_the_whole_case(self):
        rules = ReligionAndOtherLawTests.RULES
        for question, value, reason in (('religion', 'shia', 'religion_shia_unsupported'),
                                        ('religion', 'not_muslim', 'religion_not_muslim'),
                                        ('religion', 'unknown', 'religion_unknown'),
                                        ('other_law', True, 'other_law_unsupported')):
            with self.subTest(question=question, value=value):
                result = calculate(put(answered(self.doc(), rules), question, value, 'S'), rules)
                self.assertEqual((result.status, result.refusal, result.allocations, result.layers),
                                 ('refused', reason, (), ()))

    def test_a_missing_later_religion_or_other_law_answer_requires_facts(self):
        rules = ReligionAndOtherLawTests.RULES
        for question in ('religion', 'other_law'):
            with self.subTest(question=question):
                full = answered(self.doc(), rules)
                missing = replace(full, answers=tuple(
                    a for a in full.answers if (a.question, a.person) != (question, 'S')))
                result = calculate(missing, rules)
                self.assertEqual((result.status, result.refusal, result.allocations, result.layers),
                                 ('refused', 'facts_required', (), ()))
                self.assertEqual([(f.person, f.question) for f in required_facts(missing, rules)], [('S', question)])

    def test_an_unallocated_rest_in_a_later_layer_refuses(self):
        doc = layered_document([('W', 'wife'), ('S', 'son')], [('S', [('V', 'wife')])])
        fam = answered(c.parse_family(doc), ZZ)
        self.assertEqual(calculate(fam, ZZ).refusal, 'no_heirs_unsupported')

    def test_a_later_layer_that_inherited_nothing_is_not_a_missing_heir(self):
        # The father blocks the brother; the father dies later and leaves only a wife, so the brother's layer inherits 0.
        doc = layered_document([('F', 'father'), ('B', 'brother')], [('B', [('W', 'wife')])])
        fam = answered(c.parse_family(doc), ZZ)
        result = calculate(fam, ZZ)
        self.assertEqual((result.status, result.refusal), ('calculated', None))


class DateOfDeathTests(unittest.TestCase):
    DATED = with_settings(applies_from='2019-07-02')

    def test_a_preset_with_the_date_asks_it_first_and_yes_refuses(self):
        fam = family(['son'])
        self.assertEqual(fact_questions(fam, self.DATED)[0].question, 'died_before_law')
        self.assertNotIn('died_before_law', [f.question for f in fact_questions(fam, ZZ)])
        self.assertEqual(calculate(fam, self.DATED).refusal, 'facts_required')
        self.assertEqual(calculate(answered(fam, self.DATED, died_before_law=True), self.DATED).refusal,
                         'death_before_law_unsupported')
        self.assertEqual(calculate(answered(fam, self.DATED), self.DATED).status, 'calculated')

    def test_only_a_real_date_is_accepted(self):
        for bad in ('2019-02-30', '2019-7-2', 'refused', True, 2019):
            with self.subTest(bad=bad), self.assertRaises(c.ContractError):
                with_settings(applies_from=bad)


if __name__ == '__main__':
    unittest.main()
