"""Story 17.2: the Jordan preset, tested against the real version file.

Every Jordan expectation is derived from the Jordan research digest (Personal Status Law 15/2019 arts. 279, 290, 296,
301 and 312). No published Jordan worked example exists, so none of these answers is a published one. Each is checked
at go-live by the owner. The art. 290 case reading is an owner decision, and the art. 312 ordering is [TO CONFIRM].
The tests load `presets/jo/2019-06-02.toml` through `tomllib` and `engine.parse_preset` (or the registry), never a
hand-built copy."""
import datetime
import logging
import shutil
import tempfile
import time
import tomllib
from fractions import Fraction as F
from pathlib import Path
from unittest.mock import patch

from django.conf import settings
from django.test import SimpleTestCase, TransactionTestCase, override_settings
from django.utils.html import escape

import i18n
import presentation as p
from api.tests import CASE_URL, HEIRS_URL, InterviewHelpers
from engine import calculate, contracts as c, evaluate, fact_questions, parse_preset, required_facts, school_rule_set, thaw
from engine.rule_set import ALL_RULE_SCHEMA
from engine.tests.test_bequest import doc, filled
from engine.tests.test_core import answer_all, family
from presentation.citations import sources_of, used_keys
from presentation.countries import country_label
from presets import registry
from presets.registry import REQUIRED_TOPICS, Registry

ROOT = Path(settings.BASE_DIR) / 'presets'
VERSION_PATH = ROOT / 'jo' / '2019-06-02.toml'
CHECKLIST_PATH = ROOT / 'jo' / '2019-06-02.checklist.toml'
PIN = {'kind': 'country', 'preset_id': 'jo', 'preset_version': '2019-06-02'}
STATUTE = 'jo_personal_status_15_2019'
LOCALES = ('ar', 'en', 'fr')
QUESTIONS = ('pregnancy', 'killing', 'mixed_religion', 'unknown_death_order')
TODAY = datetime.date(2026, 12, 1)
CITED_ON = '2026-11-16'
BEQUEST_KEYS = ('bequest_method', 'bequest_lines', 'bequest_son_line_depth', 'bequest_daughter_line_depth',
                'bequest_ancestor_blocking', 'bequest_excluded_if_heir', 'bequest_cap', 'bequest_split',
                'bequest_offsets', 'bequest_competing')


def load_data(path=VERSION_PATH):
    with open(path, 'rb') as handle:
        data = tomllib.load(handle)
    for key in registry.REVIEW_KEYS:
        data.setdefault(key, None)
    return data


JO = parse_preset(load_data())
HANAFI = school_rule_set('hanafi')


def solved(rule_set, rels):
    """The result of a family with every yes/no fact answered false."""
    return calculate(answer_all(family(rels), rule_set), rule_set)


def by_person(result):
    return [a.share for a in result.allocations]


def run(document, rule_set=JO, fill=True):
    document = filled(document, rule_set) if fill else document
    return calculate(answer_all(c.parse_family(document), rule_set), rule_set)


def person_shares(result):
    return {a.person: a.share for a in result.allocations}


def proof_of(document, rule_set=JO):
    return thaw(evaluate(answer_all(c.parse_family(filled(document, rule_set)), rule_set), rule_set).proof)


# derived from the Jordan research digest (arts. 279, 290, 296, 301, 312); checked at go-live
# (name, relationships, Jordan shares, Hanafi shares or None where Hanafi refuses)
ROWS = (
    ('lone wife vs distant kin', ['wife', 'son_of_daughter'], [F(1), F(0)], None),
    ('wife alone', ['wife'], [F(1)], [F(1, 4)]),
    ('class 1 two to one', ['son_of_daughter', 'daughter_of_daughter'], [F(2, 3), F(1, 3)], None),
    ('class 4 sides', ['paternal_aunt', 'maternal_uncle'], [F(2, 3), F(1, 3)], None),
    ('mushtaraka', ['husband', 'mother', 'maternal_brother', 'maternal_brother', 'brother'],
     [F(1, 2), F(1, 6), F(1, 9), F(1, 9), F(1, 9)], [F(1, 2), F(1, 6), F(1, 6), F(1, 6), F(0)]),
    ('art. 290 (a)', ['grandfather', 'brother'], [F(1, 2), F(1, 2)], [F(1), F(0)]),
    ('art. 290 (b)', ['grandfather', 'sister'], [F(1, 2), F(1, 2)], [F(1), F(0)]),
    ('art. 290 floor', ['husband', 'mother', 'grandfather', 'sister'], [F(1, 3), F(2, 9), F(1, 9), F(1, 3)],
     [F(1, 2), F(1, 3), F(1, 6), F(0)]),
)
# the grandfather's option in each art. 290 row
GRANDFATHER_OPTION = {'art. 290 (a)': 'muqasama', 'art. 290 (b)': 'residue_after_shares',
                      'art. 290 floor': 'sixth_of_estate'}


def cap_family(**kw):
    """wife, son L, and a son S who died before the deceased, leaving a son G and a daughter Gd."""
    return doc([('W', 'wife', 'alive'), ('L', 'son', 'alive'), ('S', 'son', 'died_before_or_with'),
                ('G', 'son_of_son', 'alive'), ('Gd', 'daughter_of_son', 'alive')],
               ['W', 'L', 'G', 'Gd'], [('parent_of', 'S', 'G'), ('parent_of', 'S', 'Gd')], **kw)


def parents_family():
    """The cap family with a living father and mother: the bequest is not capped."""
    return doc([('W', 'wife', 'alive'), ('F', 'father', 'alive'), ('M', 'mother', 'alive'), ('L', 'son', 'alive'),
                ('S', 'son', 'died_before_or_with'), ('G', 'son_of_son', 'alive'), ('Gd', 'daughter_of_son', 'alive')],
               ['W', 'F', 'M', 'L', 'G', 'Gd'], [('parent_of', 'S', 'G'), ('parent_of', 'S', 'Gd')])


def no_living_son():
    return doc([('W', 'wife', 'alive'), ('F', 'father', 'alive'), ('M', 'mother', 'alive'),
                ('S', 'son', 'died_before_or_with'), ('G', 'son_of_son', 'alive'), ('Gd', 'daughter_of_son', 'alive')],
               ['W', 'F', 'M', 'G', 'Gd'], [('parent_of', 'S', 'G'), ('parent_of', 'S', 'Gd')])


def daughter_line():
    return doc([('L', 'son', 'alive'), ('D', 'daughter', 'died_before_or_with'), ('B', 'son_of_daughter', 'alive')],
               ['L', 'B'], [('parent_of', 'D', 'B')])


def timed_families():
    return [
        ('cap', cap_family(amount=3600000)), ('parents', parents_family()), ('no living son', no_living_son()),
        ('within-branch', doc([('L', 'son', 'alive'), ('S', 'son', 'died_before_or_with'), ('X', 'son_of_son', 'alive'),
                               ('Y', 'son_of_son_of_son', 'alive')], ['L', 'X'],
                              [('parent_of', 'S', 'X'), ('parent_of', 'X', 'Y')])),
        ('depth', doc([('L', 'son', 'alive'), ('S', 'son', 'died_before_or_with'),
                       ('X', 'son_of_son', 'died_before_or_with'), ('Y', 'son_of_son_of_son', 'alive')], ['L'],
                      [('parent_of', 'S', 'X'), ('parent_of', 'X', 'Y')])),
        ('daughter line', daughter_line()),
        ('gift offset', cap_family(amount=3600000, gifts=[('G', 360000)])),
        ('competing', cap_family(amount=3600000, bequests=[('G', 2000000)])),
    ]


def presented_cap(locale='ar', amount_minor=3600000):
    """The cap family presented from the real file, as the preview serves it (names are not sent)."""
    resolved = c.resolve_basis(PIN, {('jo', '2019-06-02'): 'hanafi'})
    document = filled(cap_family(amount=amount_minor), JO)
    out = p.outcome(answer_all(c.parse_family(document), JO), resolved, JO)
    name, version_label = country_label('jo', '2019-06-02', locale)
    return p.present(out, resolved, locale, None, country={
        'name': name, 'version_label': version_label, 'beta': True, 'citations': load_data()['citations']})


class FileTests(SimpleTestCase):
    def test_path_id_and_version_agree(self):
        data = load_data()
        self.assertEqual((VERSION_PATH.parent.name, VERSION_PATH.stem), (data['id'], data['version']))
        self.assertEqual((data['schema_version'], data['id'], data['version'], data['default_school'],
                          data['default_currency']), (1, 'jo', '2019-06-02', 'hanafi', 'JOD'))

    def test_the_exact_rules_settings_and_beta(self):
        data = load_data()
        self.assertEqual(data['settings'], {})
        self.assertEqual(data['rules'], {
            'grandfather_with_siblings': 'by_siblings_present', 'akdariyya': False, 'mushtaraka': True,
            'father_blocks_his_mother': True, 'malikiyya_disputed': False,
            'spouse_radd': 'before_distant_kin', 'radd_position': 'radd', 'distant_kin': 'ranked_classes',
            'bequest_method': 'two_pass', 'bequest_lines': 'sons', 'bequest_son_line_depth': 'unlimited',
            'bequest_daughter_line_depth': 1, 'bequest_ancestor_blocking': 'own_descendants',
            'bequest_excluded_if_heir': True, 'bequest_cap': 'one_third', 'bequest_split': 'male_double',
            'bequest_offsets': 'credit_and_top_up', 'bequest_competing': 'obligatory_first'})
        for key, value in data['rules'].items():
            self.assertEqual(JO.rules[key], value)
        self.assertEqual(dict(JO.settings), {'sect': 'not_asked', 'pregnancy': 'refused', 'killing': 'refused',
                                             'mixed_religion': 'refused', 'unknown_death_order': 'refused',
                                             'no_heirs': 'refused'})
        self.assertIsNone(data['reviewed_by'])
        self.assertIsNone(data['reviewed_on'])
        with open(VERSION_PATH, 'rb') as handle:
            self.assertNotIn('reviewed_by', tomllib.load(handle))
        self.assertEqual(JO.school, 'hanafi')
        self.assertIsNotNone(JO.bequest)

    def test_citations(self):
        citations = load_data()['citations']
        articles = {'grandfather_with_siblings': '290', 'mushtaraka': '296', 'spouse_radd': '312',
                    'radd_position': '312', 'distant_kin': '301', **{key: '279' for key in BEQUEST_KEYS}}
        for key, article in articles.items():
            self.assertEqual(citations[key], {'statute_id': STATUTE, 'article': article, 'checked_on': CITED_ON}, key)
        gaps = ('akdariyya', 'father_blocks_his_mother', 'malikiyya_disputed')
        for key in gaps:
            self.assertEqual(citations[key], {'gap_school': 'hanafi'}, key)
        self.assertEqual(citations['gap_provision'], {'statute_id': STATUTE, 'article': '325', 'checked_on': CITED_ON})
        self.assertEqual(set(citations), set(articles) | set(gaps) | {'gap_provision'})
        self.assertEqual(set(ALL_RULE_SCHEMA) - set(citations), set())
        self.assertEqual(registry.citation_problems(load_data()), [])
        for locale in LOCALES:
            self.assertTrue(i18n.term(f'statute.{STATUTE}', locale))
        self.assertEqual(i18n.term(f'statute.{STATUTE}', 'en'), 'Jordanian Personal Status Law 15/2019')

    def test_the_checklist_is_unregistered_with_no_checks_and_open_blockers(self):
        with open(CHECKLIST_PATH, 'rb') as handle:
            checklist = tomllib.load(handle)
        self.assertIs(checklist['registered'], False)
        self.assertNotIn('checks', checklist)
        blockers = checklist['blockers']
        self.assertEqual({b['status'] for b in blockers}, {'open'})
        self.assertEqual([b['id'] for b in blockers], [
            'effective-date-gazette-5578', 'article-numbering-official-gazette', 'art-281c-apostate-inherits',
            'art-279b-fixed-share-exhaust', 'art-312-lone-spouse-radd-ordering', 'art-279d-daughters-line-exclusion',
            'art-290-case-reading', 'arts-301-310-class-membership', 'art-296d-mushtaraka', 'akdariyya-hanafi-gap',
            'art-325-hanafi-gap-default', 'required-topics', 'derived-fixtures', 'son-line-depth-vocabulary',
            'notice-wording-owner-review'])
        self.assertTrue(all(isinstance(b['note'], str) and b['note'] for b in blockers))
        self.assertEqual(checklist['recheck_by'], '2027-06')
        self.assertTrue(checklist['recheck_trigger'])

    def test_the_comments_record_the_owner_decision_and_the_date_source(self):
        text = VERSION_PATH.read_text(encoding='utf-8')
        for fragment in ('15/2019', 'Art. 325', 'Hanafi', 'owner decision', 'case reading', 'Gazette no. 5578',
                         'refworld.org/node/123423', 'archive.org/download/ofsv5/ofsv5.pdf', '2026-12-20',
                         'research check, not an owner check', 'unused while bequest_lines = "sons"'):
            self.assertIn(fragment, text)


class RuleRowTests(SimpleTestCase):
    def test_known_answers(self):
        for name, rels, expected, _hanafi in ROWS:
            with self.subTest(row=name):
                result = solved(JO, rels)
                self.assertEqual(result.status, 'calculated')
                self.assertEqual(by_person(result), expected)
                self.assertEqual(sum(by_person(result)) + result.unallocated, 1)
                self.assertEqual(result.unallocated, 0)

    def test_entry_order_does_not_change_a_relationships_share(self):
        for name, rels, expected, _hanafi in ROWS:
            with self.subTest(row=name):
                self.assertEqual(by_person(solved(JO, list(reversed(rels)))), list(reversed(expected)))

    def test_reversed_order_keeps_statuses_and_rules(self):
        def key(a):
            return (a.blocked_by, a.rule, a.condition, a.option, a.kind)
        for name, rels, *_ in ROWS:
            with self.subTest(row=name):
                forward = solved(JO, rels)
                backward = solved(JO, list(reversed(rels)))
                self.assertEqual([key(a) for a in forward.allocations],
                                 list(reversed([key(a) for a in backward.allocations])))

    def test_lone_spouse_takes_the_remainder_before_distant_kin(self):
        result = solved(JO, ['wife', 'son_of_daughter'])
        wife, kin = result.allocations
        self.assertEqual((wife.school_rule, wife.kind), ('radd', 'fixed'))
        self.assertEqual((kin.blocked_by, kin.kind), ('heirs', 'blocked'))
        self.assertEqual(used_keys(wife, 'wife'), ['spouse_radd'])
        refused = solved(HANAFI, ['wife', 'son_of_daughter'])
        self.assertEqual((refused.status, refused.refusal), ('refused', 'distant_kin_unsupported'))

    def test_wife_alone_against_hanafi(self):
        hanafi = solved(HANAFI, ['wife'])
        self.assertEqual((by_person(hanafi), hanafi.unallocated), ([F(1, 4)], F(3, 4)))

    def test_distant_kin_classes_refuse_under_hanafi(self):
        for rels in (['son_of_daughter', 'daughter_of_daughter'], ['paternal_aunt', 'maternal_uncle']):
            refused = solved(HANAFI, rels)
            self.assertEqual((refused.status, refused.refusal), ('refused', 'distant_kin_unsupported'))

    def test_distant_kin_rules_are_ranked(self):
        for rels, condition in ((['son_of_daughter', 'daughter_of_daughter'], 'distant_class_1'),
                                (['paternal_aunt', 'maternal_uncle'], 'distant_class_4')):
            for allocation, rel in zip(solved(JO, rels).allocations, rels):
                self.assertEqual((allocation.rule, allocation.condition), ('distant_kin_ranked', condition))
                self.assertEqual(used_keys(allocation, rel), ['distant_kin'])

    def test_mushtaraka_against_hanafi(self):
        _, rels, expected, hanafi = ROWS[4]
        self.assertEqual(by_person(solved(HANAFI, rels)), hanafi)
        self.assertNotEqual(by_person(solved(JO, rels)), hanafi)

    def test_art_290_known_answers_proof_and_hanafi(self):
        for name, rels, expected, hanafi in ROWS[5:]:
            with self.subTest(row=name):
                result = solved(JO, rels)
                grandfather = result.allocations[rels.index('grandfather')]
                self.assertEqual((grandfather.rule, grandfather.condition),
                                 ('grandfather_by_siblings_present', 'with_siblings'))
                self.assertEqual(grandfather.option, GRANDFATHER_OPTION[name])
                self.assertEqual(used_keys(grandfather, 'grandfather'), ['grandfather_with_siblings'])
                self.assertNotIn('akdariyya', repr(result))
                self.assertEqual(by_person(solved(HANAFI, rels)), hanafi)

    def test_refused_facts(self):
        for question in QUESTIONS:
            with self.subTest(question=question):
                refused = calculate(answer_all(family(['wife', 'son']), JO, **{question: True}), JO)
                self.assertEqual((refused.status, refused.refusal, refused.allocations),
                                 ('refused', f'{question}_unsupported', ()))

    def test_facts_are_required_before_any_number(self):
        fam = family(['wife', 'son'])
        self.assertEqual([f.question for f in fact_questions(fam, JO)], list(QUESTIONS))
        result = calculate(fam, JO)
        self.assertEqual((result.status, result.refusal, result.allocations), ('refused', 'facts_required', ()))
        self.assertTrue(required_facts(fam, JO))


class BequestRowTests(SimpleTestCase):
    """Each bequest row runs on the real Jordan file."""

    def test_cap_and_two_to_one(self):
        result = run(cap_family(amount=3600000))
        self.assertEqual(person_shares(result), {'W': F(1, 12), 'L': F(7, 12), 'G': F(2, 9), 'Gd': F(1, 9)})
        self.assertEqual(sum(person_shares(result).values()) + result.unallocated, 1)
        branch, = proof_of(cap_family(amount=3600000))['obligatory_bequest']['branches']
        self.assertEqual((branch['root'], branch['hypothetical'], branch['capped']),
                         ('S', {'numerator': 7, 'denominator': 16}, {'numerator': 1, 'denominator': 3}))
        hanafi = run(cap_family(), HANAFI)
        self.assertEqual(person_shares(hanafi), {'W': F(1, 8), 'L': F(7, 8), 'G': F(0), 'Gd': F(0)})
        self.assertNotIn('bequest', [a.kind for a in hanafi.allocations])

    def test_spouse_and_parents_uncapped(self):
        result = run(parents_family())
        self.assertEqual(person_shares(result), {'W': F(35, 384), 'F': F(35, 288), 'M': F(35, 288),
                                                 'L': F(455, 1152), 'G': F(13, 72), 'Gd': F(13, 144)})
        self.assertEqual(sum(person_shares(result).values()) + result.unallocated, 1)
        self.assertEqual(result.unallocated, 0)
        branch, = proof_of(parents_family())['obligatory_bequest']['branches']
        self.assertEqual((branch['hypothetical'], branch['capped']),
                         ({'numerator': 13, 'denominator': 48}, {'numerator': 13, 'denominator': 48}))
        self.assertLess(F(13, 48), F(1, 3))
        self.assertEqual(105 + 140 + 140 + 455 + 208 + 104, 1152)

    def test_grandchildren_who_already_inherit_get_no_bequest(self):
        result = run(no_living_son())
        self.assertEqual(person_shares(result), {'W': F(1, 8), 'F': F(1, 6), 'M': F(1, 6), 'G': F(13, 36),
                                                 'Gd': F(13, 72)})
        self.assertEqual(sum(person_shares(result).values()) + result.unallocated, 1)
        self.assertNotIn('bequest', [a.kind for a in result.allocations])
        self.assertEqual(proof_of(no_living_son())['obligatory_bequest']['excluded'],
                         [{'person': 'G', 'branch': 'S', 'reason': 'heir'},
                          {'person': 'Gd', 'branch': 'S', 'reason': 'heir'}])

    def test_within_branch_blocking(self):
        document = doc([('L', 'son', 'alive'), ('S', 'son', 'died_before_or_with'), ('X', 'son_of_son', 'alive'),
                        ('Y', 'son_of_son_of_son', 'alive')], ['L', 'X'],
                       [('parent_of', 'S', 'X'), ('parent_of', 'X', 'Y')])
        result = run(document)
        self.assertEqual(person_shares(result), {'L': F(2, 3), 'X': F(1, 3)})
        self.assertNotIn('Y', person_shares(result))
        self.assertEqual(proof_of(document)['obligatory_bequest']['excluded'],
                         [{'person': 'Y', 'branch': 'S', 'reason': 'ancestor'}])

    def test_the_sons_line_is_unlimited_in_depth(self):
        document = doc([('L', 'son', 'alive'), ('S', 'son', 'died_before_or_with'),
                        ('X', 'son_of_son', 'died_before_or_with'), ('Y', 'son_of_son_of_son', 'alive')], ['L'],
                       [('parent_of', 'S', 'X'), ('parent_of', 'X', 'Y')])
        result = run(document)
        self.assertEqual(person_shares(result), {'L': F(2, 3), 'Y': F(1, 3)})
        self.assertEqual(result.allocations[-1].kind, 'bequest')

    def test_the_daughters_line_gets_no_bequest(self):
        result = run(daughter_line())
        self.assertEqual(result.status, 'calculated')
        self.assertEqual(person_shares(result), {'L': F(1), 'B': F(0)})
        by_id = {a.person: a for a in result.allocations}
        self.assertEqual((by_id['B'].blocked_by, by_id['B'].kind), ('heirs', 'blocked'))
        self.assertNotIn('bequest', [a.kind for a in result.allocations])
        self.assertEqual(sum(person_shares(result).values()) + result.unallocated, 1)

    def test_a_gift_credits_the_recipient_and_the_top_up_pays_the_rest(self):
        document = cap_family(amount=3600000, gifts=[('G', 360000)])
        result = run(document)
        # G is owed 8,000.00 of 36,000.00 and was given 3,600.00: 4,400.00 is topped up
        self.assertEqual(person_shares(result)['G'], F(4400, 36000))
        self.assertEqual(person_shares(result)['Gd'], F(1, 9))
        self.assertEqual(sum(person_shares(result).values()) + result.unallocated, 1)
        row = next(r for r in proof_of(document)['obligatory_bequest']['beneficiaries'] if r['person'] == 'G')
        self.assertEqual((row['credit'], row['top_up']),
                         ({'numerator': 1, 'denominator': 10}, {'numerator': 11, 'denominator': 90}))

    def test_a_voluntary_bequest_over_the_third_is_abated_after_the_obligatory_one(self):
        document = cap_family(amount=3600000, bequests=[('G', 2000000)])
        result = run(document)
        self.assertEqual((person_shares(result)['G'], person_shares(result)['Gd']), (F(2, 9), F(1, 9)))
        self.assertEqual(sum(person_shares(result).values()) + result.unallocated, 1)
        self.assertEqual(proof_of(document)['obligatory_bequest']['bequest'], {'numerator': 1, 'denominator': 3})
        self.assertEqual(JO.rules['bequest_competing'], 'obligatory_first')

    def test_unknown_offsets_refuse_with_no_numbers(self):
        result = run(cap_family(amount=3600000), fill=False)
        self.assertEqual((result.status, result.refusal, result.allocations, result.unallocated),
                         ('refused', 'facts_required', (), None))

    def test_refused_facts_on_the_cap_family(self):
        result = calculate(answer_all(c.parse_family(filled(cap_family(), JO)), JO, killing=True), JO)
        self.assertEqual((result.status, result.refusal, result.allocations), ('refused', 'killing_unsupported', ()))

    def test_every_matrix_family_is_under_the_engine_budget(self):
        families = [(name, c.parse_family(filled(document, JO))) for name, document in timed_families()]
        families += [(name, family(rels)) for name, rels, *_ in ROWS]
        for name, fam in families:
            with self.subTest(row=name):
                fam = answer_all(fam, JO)
                started = time.perf_counter()
                calculate(fam, JO)
                self.assertLess((time.perf_counter() - started) * 1000, 200)


class CitationTests(SimpleTestCase):
    def sources(self, locale, rels, index):
        result = solved(JO, rels)
        return sources_of(locale, result.allocations[index], rels[index], load_data()['citations'], 'hanafi')

    def statute(self, locale, article):
        return i18n.term('citation.statute', locale).format(
            statute=i18n.term(f'statute.{STATUTE}', locale), article=article)

    def test_deciding_rules_cite_the_article_in_every_locale(self):
        cases = (('290', ['grandfather', 'brother'], 0), ('290', ['grandfather', 'brother'], 1),
                 ('312', ['wife', 'son_of_daughter'], 0),
                 ('301', ['son_of_daughter', 'daughter_of_daughter'], 0),
                 ('301', ['paternal_aunt', 'maternal_uncle'], 1))
        for article, rels, index in cases:
            texts = set()
            for locale in LOCALES:
                with self.subTest(article=article, locale=locale, rels=rels, heir=index):
                    found = self.sources(locale, rels, index)
                    self.assertEqual([s['kind'] for s in found], ['statute'])
                    self.assertEqual(found[0]['text'], self.statute(locale, article))
                    texts.add(found[0]['text'])
            self.assertEqual(len(texts), 3)

    def test_mushtaraka_siblings_cite_art_296_in_every_locale(self):
        rels = ['husband', 'mother', 'maternal_brother', 'maternal_brother', 'brother']
        for index in (2, 3, 4):
            texts = set()
            for locale in LOCALES:
                with self.subTest(locale=locale, heir=index):
                    self.assertEqual(used_keys(solved(JO, rels).allocations[index], rels[index]), ['mushtaraka'])
                    found = self.sources(locale, rels, index)
                    self.assertEqual([(s['kind'], s['text']) for s in found], [('statute', self.statute(locale, '296'))])
                    texts.add(found[0]['text'])
            self.assertEqual(len(texts), 3)

    def test_an_heir_no_rule_decided_gets_the_hanafi_gap_text_with_the_provision(self):
        for locale in LOCALES:
            with self.subTest(locale=locale):
                found = self.sources(locale, ['wife', 'daughter'], 0)
                expected = i18n.term('citation.gap_school', locale).format(school=i18n.term('school.hanafi', locale))
                context = i18n.term('citation.gap_provision', locale).format(
                    statute=i18n.term(f'statute.{STATUTE}', locale), article='325')
                self.assertEqual([(s['kind'], s['text'], s['context']) for s in found], [('gap', expected, context)])

    def test_the_bequest_sources_read_art_279_in_every_locale(self):
        for locale in LOCALES:
            with self.subTest(locale=locale):
                block = presented_cap(locale).bequest
                keys = ('bequest_lines', 'bequest_method', 'bequest_cap', 'bequest_split', 'bequest_offsets',
                        'bequest_competing')
                self.assertEqual({s['key']: s['text'] for s in block['sources']},
                                 {key: self.statute(locale, '279') for key in keys})
                self.assertTrue(block['steps'])
                for step in block['steps']:
                    self.assertTrue(step['sources'], step['key'])
                    self.assertEqual({s['text'] for s in step['sources']}, {self.statute(locale, '279')})
        self.assertEqual(self.statute('en', '279'), 'Jordanian Personal Status Law 15/2019, art. 279')


class GateTests(SimpleTestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)

    def test_the_repo_does_not_list_it_and_has_no_problems(self):
        production = Registry(ROOT)
        today = datetime.date.today()
        self.assertEqual(production.problems_on(today), ())
        self.assertNotIn('jo', [choice.id for choice in production.choices(today)])
        from engine.contracts import ContractError
        with self.assertRaises(ContractError) as caught:
            production.resolve('jo', '2019-06-02', today)
        self.assertEqual(caught.exception.code, 'preset_unavailable')

    def test_registered_with_no_checks_is_not_eligible_and_names_everything(self):
        folder = self.root / 'jo'
        folder.mkdir()
        shutil.copy(VERSION_PATH, folder / '2019-06-02.toml')
        text = CHECKLIST_PATH.read_text(encoding='utf-8').replace('registered = false', 'registered = true')
        (folder / '2019-06-02.checklist.toml').write_text(text, encoding='utf-8')
        built = Registry(self.root)
        self.assertEqual(built.choices(TODAY), [])
        reasons = [reason for _, reason in built.problems_on(TODAY)]
        for key in load_data()['citations']:
            self.assertTrue(any(r.startswith(f'registered but not eligible: {key}:') for r in reasons), key)
        for topic in REQUIRED_TOPICS:
            self.assertTrue(any(f': {topic}: no passed owner check' in r for r in reasons), topic)
        blockers = [b['id'] for b in tomllib.loads(text)['blockers']]
        for blocker_id in blockers:
            self.assertTrue(any(f'blocker {blocker_id}:' in r for r in reasons), blocker_id)
        self.assertEqual(len(reasons), len(load_data()['citations']) + len(REQUIRED_TOPICS) + len(blockers))


def passing_checklist():
    """A synthetic checklist for the temp registry only: an owner check on every key and topic, no blockers."""
    data = load_data()
    out = ['registered = true']
    for key, citation in data['citations'].items():
        outcome = 'gap_fallback' if 'gap_school' in citation else 'approved'
        out.append(f'[[checks]]\nkey = "{key}"\nevidence = "official"\nchecked_by = "owner"\noutcome = "{outcome}"\n'
                   f'checked_on = 2026-11-30\n')
    for topic in REQUIRED_TOPICS:
        out.append(f'[[checks]]\nkey = "{topic}"\nevidence = "official"\nchecked_by = "owner"\noutcome = "approved"\n'
                   f'checked_on = 2026-11-30\n')
    return '\n'.join(out)


def eligible_registry(test):
    """Make the default registry hold a temp copy of the real Jordan file with a synthetic passing checklist."""
    directory = tempfile.TemporaryDirectory()
    test.addCleanup(directory.cleanup)
    folder = Path(directory.name) / 'jo'
    folder.mkdir()
    shutil.copy(VERSION_PATH, folder / '2019-06-02.toml')
    (folder / '2019-06-02.checklist.toml').write_text(passing_checklist(), encoding='utf-8')
    built = Registry(directory.name)
    test.assertEqual(built.problems_on(datetime.date.today()), ())
    patcher = patch('presets.registry.default_registry', return_value=built)
    patcher.start()
    test.addCleanup(patcher.stop)
    return built


class CaptureLogs(logging.Handler):
    def __init__(self):
        super().__init__(logging.DEBUG)
        self.lines = []

    def emit(self, record):
        self.lines.append(record.getMessage() + ' ' + str(record.args))


FIVE = (('gift', 'S'), ('gift', 'G'), ('bequest', 'G'), ('gift', 'H'), ('bequest', 'H'))


@override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=True)
class AppPathTests(InterviewHelpers, TransactionTestCase):
    NAME = 'Qadir Hiddenname'

    def setUp(self):
        super().setUp()
        from django.contrib.auth import get_user_model
        registry._build.cache_clear()
        self.addCleanup(registry._build.cache_clear)
        eligible_registry(self)
        self.owner = get_user_model().objects.create_user('jo-owner', password='pw-for-test-only')
        self.client.force_login(self.owner)
        self.logs = CaptureLogs()
        logging.getLogger().addHandler(self.logs)
        self.addCleanup(logging.getLogger().removeHandler, self.logs)

    def answer_facts(self, case):
        for question in QUESTIONS:
            response = self.send('patch', CASE_URL, {'case_id': case['id'], 'answer': {
                'question': question, 'person': None, 'value': False}})
            self.assertEqual(response.status_code, 200, response.content)

    def cap_case(self, estate='36000', offsets=True):
        """The cap family pinned to Jordan, every fact answered no, and every offset a confirmed zero."""
        case = self.ready()
        self.assertEqual(self.deceased(case, estate=estate).status_code, 200)
        self.assertEqual(self.heir(case, 'wife', name=self.NAME).status_code, 201)
        for relationship in ('son', 'son'):
            self.assertEqual(self.heir(case, relationship).status_code, 201)
        dead = self.live()['heirs'][2]['id']
        edit = self.send('put', f'{HEIRS_URL}{dead}/', {
            'case_id': case['id'], 'relationship': 'son', 'status': 'died_before_or_with'})
        self.assertEqual(edit.status_code, 200, edit.content)
        for relationship in ('son_of_son', 'daughter_of_son'):
            added = self.heir(self.live(), relationship, anchor=dead)
            self.assertEqual(added.status_code, 201, added.content)
        live = self.live()
        ids = {'S': dead, 'G': next(h['id'] for h in live['heirs'] if h['relationship'] == 'son_of_son'),
               'H': next(h['id'] for h in live['heirs'] if h['relationship'] == 'daughter_of_son')}
        self.answer_facts(case)
        self.assertEqual(self.send('patch', CASE_URL, {'case_id': case['id'], 'basis': PIN}).status_code, 200)
        if offsets:
            for kind, who in FIVE:
                response = self.send('patch', CASE_URL, {'case_id': case['id'], 'offset': {
                    'kind': kind, 'person': ids[who], 'amount': '0'}})
                self.assertEqual(response.status_code, 200, response.content)
        return self.live()

    def preview(self, case, locale='ar'):
        return self.client.get(f'/api/v1/case/preview/?case_id={case["id"]}', secure=True,
                               headers={'Accept-Language': locale})

    @staticmethod
    def fractions(body):
        return [(r['share']['fraction']['numerator'], r['share']['fraction']['denominator'])
                for r in body['presented']['rows']]

    @staticmethod
    def by_relationship(body):
        """Each presented row's fraction by its relationship (the Arabic original label is the same in every Locale)."""
        labels = {i18n.term(f'relationship.{code}', 'ar'): code for code in (
            'wife', 'son', 'son_of_son', 'daughter_of_son', 'grandfather', 'brother', 'sister')}
        found = {labels[r['relationship']['original']['text']]: (r['share']['fraction']['numerator'],
                                                                 r['share']['fraction']['denominator'])
                 for r in body['presented']['rows']}
        assert len(found) == len(body['presented']['rows'])
        return found

    @staticmethod
    def article(locale, article='279'):
        return i18n.term('citation.statute', locale).format(
            statute=i18n.term(f'statute.{STATUTE}', locale), article=article)

    def assertCap(self, body, locale):
        self.assertEqual(body['status'], 'available', body)
        presented = body['presented']
        self.assertEqual(self.by_relationship(body), {'wife': (1, 12), 'son': (7, 12), 'son_of_son': (2, 9),
                                                      'daughter_of_son': (1, 9)})
        self.assertEqual((presented['basis']['preset_id'], presented['basis']['preset_version']),
                         ('jo', '2019-06-02'))
        self.assertIn('country_beta', [n['code'] for n in presented['notices']])
        block = presented['bequest']
        self.assertEqual((block['share']['fraction']['numerator'], block['share']['fraction']['denominator']), (1, 3))
        self.assertIn(self.article(locale), [s['text'] for s in block['sources']])
        self.assertEqual([r['kind'] for r in presented['rows']].count('bequest'), 2)
        self.assertTrue(block['steps'])
        self.assertTrue(all(step['sources'] for step in block['steps']))

    def test_the_presets_list_has_jo_with_beta_in_every_locale(self):
        for locale in LOCALES:
            with self.subTest(locale=locale):
                response = self.client.get('/api/v1/presets/', secure=True, headers={'Accept-Language': locale})
                choices = response.json()['choices']
                self.assertEqual([(ch['preset_id'], ch['preset_version'], ch['beta']) for ch in choices],
                                 [('jo', '2019-06-02', True)])
                self.assertTrue(choices[0]['name'])

    def test_the_served_preview_carries_the_country_notice(self):
        case = self.cap_case()
        for locale in LOCALES:
            with self.subTest(locale=locale):
                notices = self.preview(case, locale).json()['presented']['notices']
                self.assertEqual(notices[1], {'code': 'country_notice', 'text': i18n.term('preset.jo.notice', locale)})
                self.assertTrue(notices[1]['text'])

    def test_unknown_offsets_give_no_numbers(self):
        case = self.cap_case(offsets=False)
        body = self.preview(case, 'en').json()
        self.assertEqual((body['status'], body['reason']), ('unavailable', 'facts_required'))
        self.assertEqual(body['presented']['rows'], [])

    def test_every_locale_shows_the_same_fractions_and_the_article(self):
        case = self.cap_case()
        for locale in LOCALES:
            with self.subTest(locale=locale):
                self.assertCap(self.preview(case, locale).json(), locale)
        self.assertEqual(self.preview(case, 'ar').json()['presented']['direction'], 'rtl')

    def test_save_reopen_and_share_keep_the_pin_and_the_shares(self):
        from api import sharing
        from api.models import SavedCase, ShareLink
        case = self.cap_case()
        self.assertEqual(self.send('post', '/api/v1/saved-cases/', {'case_id': case['id'], 'name': 'JO'}).status_code,
                         201)
        row = SavedCase.objects.get()
        self.assertEqual(row.snapshot['basis'], PIN)
        replaced = self.send('post', CASE_URL, {'replace': True, 'case_id': case['id']})
        self.assertIn(replaced.status_code, (200, 201), replaced.content)
        opened = self.send('post', f'/api/v1/saved-cases/{row.pk}/open/', {})
        self.assertEqual(opened.status_code, 200, opened.content)
        self.assertEqual(opened.json()['case']['basis'], PIN)
        self.assertCap(self.preview(opened.json()['case'], 'ar').json(), 'ar')
        share, token = sharing.issue(row, ShareLink.PUBLIC, self.owner)
        for locale in LOCALES:
            with self.subTest(locale=locale):
                view = self.client.post('/api/v1/shares/view/', {'token': token}, format='json', secure=True,
                                        headers={**self.csrf(self.client), 'Accept-Language': locale})
                self.assertEqual(view.status_code, 200, view.content)
                self.assertEqual(view.json()['case']['country'], {'preset_id': 'jo', 'preset_version': '2019-06-02'})
                self.assertCap(view.json()['preview'], locale)
        row.refresh_from_db()
        self.assertEqual(row.snapshot['basis'], PIN)

    def test_art_290_is_served_for_a_grandfather_with_a_brother_or_a_sister(self):
        for sibling, option in (('brother', 'muqasama'), ('sister', 'residue_after_shares')):
            with self.subTest(sibling=sibling):
                if sibling == 'sister':
                    self.send('post', CASE_URL, {'replace': True, 'case_id': self.live()['id']})
                case = self.ready()
                self.assertEqual(self.deceased(case, estate='36000').status_code, 200)
                for relationship in ('grandfather', sibling):
                    self.assertEqual(self.heir(case, relationship).status_code, 201)
                self.answer_facts(case)
                self.assertEqual(self.send('patch', CASE_URL, {'case_id': case['id'], 'basis': PIN}).status_code, 200)
                for locale in LOCALES:
                    body = self.preview(self.live(), locale).json()
                    self.assertEqual(body['status'], 'available', body)
                    self.assertEqual(self.by_relationship(body), {'grandfather': (1, 2), sibling: (1, 2)})
                    heirs = {h['person']: h for h in body['presented']['evidence'][0]['heirs']}
                    rows = {r['person']: r for r in body['presented']['rows']}
                    father = next(pid for pid, r in rows.items()
                                  if r['relationship']['original']['text'] == i18n.term('relationship.grandfather', 'ar'))
                    self.assertEqual(heirs[father]['option']['code'], option)
                    self.assertIn(self.article(locale, '290'), [s['text'] for s in heirs[father]['sources']])
                    self.assertEqual(body['presented']['bequest'], None)

    def assertReport(self, html, body, locale):
        stamp = i18n.term('basis.country_stamp', locale).format(preset_id='jo', preset_version='2019-06-02')
        self.assertIn(escape(stamp), html)
        self.assertIn('jo 2019-06-02', html)
        self.assertIn(escape(i18n.term('basis.beta', locale)), html)
        self.assertIn(escape(self.article(locale)), html)
        self.assertEqual(html.count('data-bequest-group'), 1)
        self.assertEqual(html.count('data-bequest-remainder'), 1)
        block = body['presented']['bequest']
        for text in (block['label'], block['share']['text'], block['amount']['text'], block['remainder']['text'],
                     block['remainder']['amount']['text']):
            self.assertIn(escape(text), html)
        for row in body['presented']['rows']:
            self.assertIn(escape(row['share']['text']), html)
            self.assertIn(escape(row['amount']['text']), html)
        for step in block['steps']:
            self.assertIn(escape(step['text']), html)
        served = next(n['text'] for n in body['presented']['notices'] if n['code'] == 'country_notice')
        self.assertEqual(served, i18n.term('preset.jo.notice', locale))
        self.assertEqual(html.count('data-notice="country_notice"'), 1)
        self.assertIn(f'<div class="notice" data-notice="country_notice"><p>{escape(served)}</p></div>', html)

    def test_the_draft_and_shared_pdf_html_show_the_same_story(self):
        from api import sharing
        from api.models import SavedCase, ShareLink
        from reports.report import render_html
        case = self.cap_case()
        self.send('post', '/api/v1/saved-cases/', {'case_id': case['id'], 'name': 'JO'})
        share, token = sharing.issue(SavedCase.objects.get(), ShareLink.PUBLIC, self.owner)
        for locale in LOCALES:
            with self.subTest(locale=locale):
                body = self.preview(case, locale).json()
                with patch('reports.views.render_pdf', side_effect=lambda c_, b: render_html(c_, b).encode()):
                    draft = self.client.get('/api/v1/reports/draft/', {'case_id': case['id']}, secure=True,
                                            headers={'Accept-Language': locale})
                    shared = self.client.post('/api/v1/shares/report/', {'token': token}, format='json', secure=True,
                                              headers={**self.csrf(self.client), 'Accept-Language': locale})
                for response in (draft, shared):
                    self.assertEqual(response.status_code, 200, response.content)
                    self.assertReport(response.content.decode(), body, locale)

    def test_a_refused_fact_gives_no_numbers_and_a_409_pdf(self):
        case = self.cap_case()
        self.send('patch', CASE_URL, {'case_id': case['id'], 'answer': {
            'question': 'killing', 'person': None, 'value': True}})
        body = self.preview(case, 'en').json()
        self.assertEqual((body['status'], body['reason']), ('unavailable', 'killing_unsupported'))
        self.assertEqual(body['presented']['rows'], [])
        self.assertEqual(self.client.get('/api/v1/reports/draft/', {'case_id': case['id']}, secure=True).status_code, 409)

    def test_a_school_switch_removes_the_bequest(self):
        case = self.cap_case()
        self.send('patch', CASE_URL, {'case_id': case['id'], 'madhab': 'hanafi'})
        body = self.preview(case, 'en').json()
        self.assertEqual(body['status'], 'available', body)
        self.assertIsNone(body['presented']['bequest'])

    def test_logs_carry_no_names_or_answers(self):
        case = self.cap_case()
        self.preview(case, 'en')
        self.preview(case, 'ar')
        self.assertTrue(self.logs.lines)
        text = '\n'.join(self.logs.lines)
        self.assertNotIn('Hiddenname', text)
        self.assertNotIn('killing', text)
        self.assertNotIn('sunni', text)


class CurrencyTests(InterviewHelpers, TransactionTestCase):
    def setUp(self):
        super().setUp()
        from api.test_estate_currency import lifted
        registry._build.cache_clear()
        self.addCleanup(registry._build.cache_clear)
        eligible_registry(self)
        enter = lifted()
        enter.__enter__()
        self.addCleanup(enter.__exit__, None, None, None)

    def test_a_jo_pinned_case_defaults_to_jod_with_three_minor_digits(self):
        case = self.ready()
        self.assertEqual(self.send('patch', CASE_URL, {'case_id': case['id'], 'basis': PIN}).status_code, 200)
        response = self.deceased(self.live(), estate='12.345')
        self.assertEqual(response.status_code, 200, response.content)
        live = self.live()
        self.assertEqual(live['currency'], {'code': 'JOD', 'explicit': False})
        self.assertEqual(live['deceased']['estate'], '12.345')
        for relationship in ('wife', 'son'):
            self.assertEqual(self.heir(live, relationship).status_code, 201)
        for question in QUESTIONS:
            self.send('patch', CASE_URL, {'case_id': case['id'], 'answer': {
                'question': question, 'person': None, 'value': False}})
        body = self.client.get(f'/api/v1/case/preview/?case_id={case["id"]}', secure=True,
                               headers={'Accept-Language': 'en'}).json()
        self.assertEqual(body['status'], 'available', body)
        amounts = [row['amount'] for row in body['presented']['rows']]
        self.assertEqual({a['currency'] for a in amounts}, {'JOD'})
        self.assertEqual(sum(a['amount_minor'] for a in amounts), 12345)


@override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=True)
class FiftyHeirBudgetTests(InterviewHelpers, TransactionTestCase):
    def test_fifty_heirs_pinned_to_jo_preview_under_a_second_at_p95(self):
        from api.capacity import Harness, marker
        from api.throttling import CasePreviewThrottle, CaseWriteThrottle
        registry._build.cache_clear()
        self.addCleanup(registry._build.cache_clear)
        eligible_registry(self)
        for cls in (CaseWriteThrottle, CasePreviewThrottle):
            original = cls.allow_request
            patcher = patch.object(cls, 'allow_request', lambda throttle, request, view, original=original:
                                   True if request.META.get('HTTP_X_CAPACITY_CHECK') == marker
                                   else original(throttle, request, view))
            patcher.start()
            self.addCleanup(patcher.stop)
        harness = Harness()
        client = harness.client()
        case = harness.write(client, None, 'POST', '', {})
        case = harness.write(client, case, 'PUT', 'deceased/', dict(gender='male', estate='120000'))
        # 49 heirs, one of them a son who died before the deceased (not listed), then his son and daughter: 50 in all
        for relationship in ['wife'] + ['son'] * 24 + ['daughter'] * 24:
            case = harness.write(client, case, 'POST', 'heirs/', dict(relationship=relationship))
        dead = next(h['id'] for h in case['heirs'] if h['relationship'] == 'son')
        case = harness.write(client, case, 'PUT', f'heirs/{dead}/', dict(
            relationship='son', status='died_before_or_with'))
        for relationship in ('son_of_son', 'daughter_of_son'):
            case = harness.write(client, case, 'POST', 'heirs/', dict(relationship=relationship, anchor=dead))
        self.assertEqual(len(case['heirs']), 50)
        ids = {'S': dead, 'G': next(h['id'] for h in case['heirs'] if h['relationship'] == 'son_of_son'),
               'H': next(h['id'] for h in case['heirs'] if h['relationship'] == 'daughter_of_son')}
        case = harness.write(client, case, 'PATCH', '', {'basis': PIN})
        for question in QUESTIONS:
            case = harness.write(client, case, 'PATCH', '', {
                'answer': {'question': question, 'person': None, 'value': False}})
        for kind, who in FIVE:
            case = harness.write(client, case, 'PATCH', '', {
                'offset': {'kind': kind, 'person': ids[who], 'amount': '0'}})
        durations = []
        for _ in range(20):
            started = time.perf_counter()
            response, _, _ = harness.request(client, 'GET', f'/api/v1/case/preview/?case_id={case["id"]}')
            body = response.json()
            shown = c.parse_presented_result(body['presented'])
            durations.append((time.perf_counter() - started) * 1000)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(body['status'], 'available', body)
            self.assertIsNotNone(shown.bequest)
        durations.sort()
        self.assertLess(durations[18], 1000)
