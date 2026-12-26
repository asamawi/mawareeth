"""The UAE preset 2024-10-14, tested against the real version file.

The expected values are the owner's decisions of 2026-12-26 on the research review sheet
(`_bmad-output/implementation-artifacts/ae-go-live-review-sheet.md`). No published UAE worked example exists, the
owner read the official gazette on 2026-12-25 and approved every check. The tests load `presets/ae/2024-10-14.toml`
through `tomllib` and `engine.parse_preset` (or the registry), never a hand-built copy."""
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
from engine.contracts import ContractError
from engine.facts import passing_answer
from engine.rule_set import ALL_RULE_SCHEMA, OPTIONAL_BEQUEST_SCHEMA
from engine.tests.test_bequest import doc, filled
from engine.tests.test_core import answer_all, family
from presentation.citations import school_rule_text, sources_of, used_keys
from presentation.countries import country_label
from presets import registry
from presets.registry import REQUIRED_TOPICS, Registry
from reports.tests import RenderedReport

ROOT = Path(settings.BASE_DIR) / 'presets'
VERSION = '2024-10-14'
OLD_VERSION = '2025-04-15'
VERSION_PATH = ROOT / 'ae' / f'{VERSION}.toml'
CHECKLIST_PATH = ROOT / 'ae' / f'{VERSION}.checklist.toml'
OLD_VERSION_PATH = ROOT / 'ae' / f'{OLD_VERSION}.toml'
OLD_CHECKLIST_PATH = ROOT / 'ae' / f'{OLD_VERSION}.checklist.toml'
PIN = {'kind': 'country', 'preset_id': 'ae', 'preset_version': VERSION}
STATUTE = 'ae_personal_status_41_2024'
LOCALES = ('ar', 'en', 'fr')
ALL_LOCALES = ('ar', 'en', 'fr', 'ur', 'hi', 'id', 'ms', 'tr')
QUESTIONS = ('died_before_law', 'religion', 'other_law', 'pregnancy', 'killing', 'mixed_religion', 'unknown_death_order')
LAW_DATE = '2025-04-15'
TODAY = datetime.date(2026, 12, 27)
CITED_ON = '2026-12-26'
GAZETTE_BLOCKER = 'official-gazette-text'
ARTICLES = {
    'grandfather_with_siblings': '239', 'akdariyya': '239', 'mushtaraka': '240', 'father_blocks_his_mother': '216',
    'spouse_radd': '233', 'radd_position': '233', 'distant_kin': '235, 236, 237, 238',
    **{key: '179' for key in (
        'bequest_method', 'bequest_lines', 'bequest_son_line_depth', 'bequest_daughter_line_depth',
        'bequest_ancestor_blocking', 'bequest_excluded_if_heir', 'bequest_cap', 'bequest_split', 'bequest_offsets',
        'bequest_competing')},
    'applies_from': '1', 'religion': '1', 'other_law': '1', 'pregnancy': '243', 'killing': '203',
    'mixed_religion': '205', 'unknown_death_order': '205', 'no_heirs': '241', 'gap_provision': '1'}
BLOCKERS = (
    'effective-date-2024-10-14', GAZETTE_BLOCKER, 'maliki-default-art-1', 'father-and-paternal-grandmother',
    'art-240-mushtaraka-split', 'grandfather-with-siblings-article', 'art-179-offset-wording',
    'arts-234-238-distant-kin-order', 'non-muslim-and-home-law-refusal', 'shia-refusal', 'required-topics',
    'derived-fixtures', 'daughter-line-depth-vocabulary', 'country-notice-owner-review', 'statute-name-owner-review')


def load_data(path=VERSION_PATH):
    with open(path, 'rb') as handle:
        data = tomllib.load(handle)
    for key in registry.REVIEW_KEYS:
        data.setdefault(key, None)
    return data


AE = parse_preset(load_data())
MALIKI = school_rule_set('maliki')


def solved(rule_set, rels):
    """The result of a family with every asked fact given the answer that refuses nothing."""
    return calculate(answer_all(family(rels), rule_set), rule_set)


def by_person(result):
    return [a.share for a in result.allocations]


def run(document, rule_set=AE, fill=True):
    document = filled(document, rule_set) if fill else document
    return calculate(answer_all(c.parse_family(document), rule_set), rule_set)


def person_shares(result):
    return {a.person: a.share for a in result.allocations}


def proof_of(document, rule_set=AE):
    return thaw(evaluate(answer_all(c.parse_family(filled(document, rule_set)), rule_set), rule_set).proof)


# The owner's review sheet: (name, relationships, shares in that order)
ROWS = (
    ('fathers mother', ['father', 'paternal_grandmother'], [F(5, 6), F(1, 6)]),
    ('both grandmothers beside the father', ['father', 'paternal_grandmother', 'maternal_grandmother'],
     [F(5, 6), F(1, 12), F(1, 12)]),
    ('radd excludes the spouse', ['wife', 'daughter'], [F(1, 8), F(7, 8)]),
    ('lone daughter', ['daughter'], [F(1)]),
    ('sole spouse and distant kin', ['husband', 'son_of_daughter'], [F(1, 2), F(1, 2)]),
    ('distant kin share equally', ['son_of_daughter', 'daughter_of_daughter'], [F(1, 2), F(1, 2)]),
    ('each side in its place', ['son_of_daughter', 'maternal_grandfather', 'paternal_aunt'],
     [F(1, 2), F(1, 6), F(1, 3)]),
    ('akdariyya', ['husband', 'mother', 'grandfather', 'sister'], [F(1, 3), F(2, 9), F(8, 27), F(4, 27)]),
    ('akdariyya with a paternal sister', ['husband', 'mother', 'grandfather', 'paternal_sister'],
     [F(1, 3), F(2, 9), F(8, 27), F(4, 27)]),
    ('siblings already excluded', ['son', 'grandfather', 'brother'], [F(5, 6), F(1, 6), F(0)]),
    ('maternal sibling only', ['grandfather', 'maternal_brother'], [F(1), F(0)]),
    ('mushtaraka', ['husband', 'mother', 'maternal_brother', 'maternal_brother', 'brother'],
     [F(1, 2), F(1, 6), F(1, 9), F(1, 9), F(1, 9)]),
    ('mushtaraka with a maternal brother and sister',
     ['husband', 'mother', 'maternal_brother', 'maternal_sister', 'brother'],
     [F(1, 2), F(1, 6), F(1, 9), F(1, 9), F(1, 9)]),
    ('mushtaraka with a full sister as well',
     ['husband', 'mother', 'maternal_brother', 'maternal_sister', 'brother', 'sister'],
     [F(1, 2), F(1, 6), F(1, 12), F(1, 12), F(1, 12), F(1, 12)]),
)


def fraction(numerator, denominator):
    return {'numerator': numerator, 'denominator': denominator}


def branches_of(document):
    return {b['root']: (b['line'], b['hypothetical'], b['factor'], b['capped'])
            for b in proof_of(document)['obligatory_bequest']['branches']}


def son_line():
    """wife W, son L, and a son S who died before the deceased, leaving a son G and a daughter Gd."""
    return doc([('W', 'wife', 'alive'), ('L', 'son', 'alive'), ('S', 'son', 'died_before_or_with'),
                ('G', 'son_of_son', 'alive'), ('Gd', 'daughter_of_son', 'alive')],
               ['W', 'L', 'G', 'Gd'], [('parent_of', 'S', 'G'), ('parent_of', 'S', 'Gd')])


def son_line_with(**kw):
    document = son_line()
    document['estate'] = {'amount_minor': kw.pop('amount', None), 'currency': None}
    document['gifts'] = [{'branch': b, 'amount_minor': a} for b, a in kw.pop('gifts', ())]
    document['bequests'] = [{'branch': b, 'amount_minor': a} for b, a in kw.pop('bequests', ())]
    return document


def daughter_line(**kw):
    """son L, and a daughter D who died before the deceased, leaving a son B and a daughter Bd."""
    return doc([('L', 'son', 'alive'), ('D', 'daughter', 'died_before_or_with'), ('B', 'son_of_daughter', 'alive'),
                ('Bd', 'daughter_of_daughter', 'alive')],
               ['L', 'B', 'Bd'], [('parent_of', 'D', 'B'), ('parent_of', 'D', 'Bd')], **kw)


def both_lines():
    return doc([('L', 'son', 'alive'), ('S', 'son', 'died_before_or_with'), ('G', 'son_of_son', 'alive'),
                ('D', 'daughter', 'died_before_or_with'), ('B', 'son_of_daughter', 'alive')],
               ['L', 'G', 'B'], [('parent_of', 'S', 'G'), ('parent_of', 'D', 'B')])


def no_living_son():
    return doc([('W', 'wife', 'alive'), ('F', 'father', 'alive'), ('M', 'mother', 'alive'),
                ('S', 'son', 'died_before_or_with'), ('G', 'son_of_son', 'alive'), ('Gd', 'daughter_of_son', 'alive')],
               ['W', 'F', 'M', 'G', 'Gd'], [('parent_of', 'S', 'G'), ('parent_of', 'S', 'Gd')])


def daughters_son_is_heir():
    return doc([('W', 'wife', 'alive'), ('D', 'daughter', 'died_before_or_with'), ('B', 'son_of_daughter', 'alive')],
               ['W', 'B'], [('parent_of', 'D', 'B')])


def three_sons_and_a_dead_sons_daughter():
    return doc([('A', 'son', 'alive'), ('B', 'son', 'alive'), ('C', 'son', 'alive'),
                ('S', 'son', 'died_before_or_with'), ('H', 'daughter_of_son', 'alive')],
               ['A', 'B', 'C', 'H'], [('parent_of', 'S', 'H')])


def inner_estate():
    """wife, father, son, and a dead daughter's daughter: in the daughter's own estate a grandfather meets her brother."""
    return doc([('W', 'wife', 'alive'), ('F', 'father', 'alive'), ('L', 'son', 'alive'),
                ('D', 'daughter', 'died_before_or_with'), ('H', 'daughter_of_daughter', 'alive')],
               ['W', 'F', 'L', 'H'], [('parent_of', 'D', 'H')])


def heir_left_with_nothing():
    return doc([('Hu', 'husband', 'alive'), ('F', 'father', 'alive'), ('M', 'mother', 'alive'),
                ('A', 'daughter', 'alive'), ('B', 'daughter', 'alive'), ('S', 'son', 'died_before_or_with'),
                ('G', 'son_of_son', 'alive')],
               ['Hu', 'F', 'M', 'A', 'B', 'G'], [('parent_of', 'S', 'G')])


def timed_families():
    gift = son_line_with(amount=3600000, gifts=[('G', 360000)])
    competing = son_line_with(amount=3600000, bequests=[('G', 2000000)])
    return [
        ('son line', son_line()), ('daughter line', daughter_line(amount=3600000)), ('both lines', both_lines()),
        ('no living son', no_living_son()), ('daughters son heir', daughters_son_is_heir()),
        ('gift offset', gift), ('competing', competing), ('inner estate', inner_estate()),
        ('heir left with nothing', heir_left_with_nothing()),
    ]


def presented(document, locale):
    """A family presented from the real file, as the preview serves it (names are not sent)."""
    resolved = c.resolve_basis(PIN, {('ae', VERSION): 'maliki'})
    out = p.outcome(answer_all(c.parse_family(filled(document, AE)), AE), resolved, AE)
    name, version_label = country_label('ae', VERSION, locale)
    return p.present(out, resolved, locale, None, country={
        'name': name, 'version_label': version_label, 'beta': True, 'citations': load_data()['citations']})


def plain_family(rels):
    ids = [f'h{index}' for index in range(len(rels))]
    return doc([(i, rel, 'alive') for i, rel in zip(ids, rels)], ids)


class FileTests(SimpleTestCase):
    def test_path_id_and_version_agree(self):
        data = load_data()
        self.assertEqual((VERSION_PATH.parent.name, VERSION_PATH.stem), (data['id'], data['version']))
        self.assertEqual((data['schema_version'], data['id'], data['version'], data['default_school'],
                          data['default_currency']), (1, 'ae', VERSION, 'maliki', 'AED'))

    def test_the_exact_rules_settings_and_beta(self):
        data = load_data()
        self.assertEqual(data['settings'], {'applies_from': LAW_DATE, 'religion': 'sunni_muslim_only',
                                            'other_law': 'refused'})
        self.assertEqual(data['rules'], {
            'grandfather_with_siblings': 'refused_except_akdariyya', 'akdariyya': True, 'mushtaraka': True,
            'father_blocks_his_mother': False, 'malikiyya_disputed': True,
            'spouse_radd': 'excluded', 'radd_position': 'radd', 'distant_kin': 'tanzil_equal',
            'bequest_method': 'two_phase', 'bequest_lines': 'sons_and_daughters', 'bequest_son_line_depth': 'unlimited',
            'bequest_daughter_line_depth': 'unlimited', 'bequest_ancestor_blocking': 'own_descendants',
            'bequest_excluded_if_heir': 'if_share', 'bequest_cap': 'one_third', 'bequest_split': 'male_double',
            'bequest_offsets': 'credit_own_and_top_up', 'bequest_competing': 'obligatory_first'})
        self.assertIsNone(data['reviewed_by'])
        self.assertIsNone(data['reviewed_on'])
        self.assertEqual(AE.school, 'maliki')

    def test_citations_are_article_numbers_from_the_review_sheet(self):
        citations = load_data()['citations']
        for key, article in ARTICLES.items():
            self.assertEqual(citations[key], {'statute_id': STATUTE, 'article': article, 'checked_on': CITED_ON}, key)
        self.assertEqual(citations['malikiyya_disputed'], {'gap_school': 'maliki'})
        self.assertEqual(set(citations), set(ARTICLES) | {'malikiyya_disputed'})
        self.assertEqual(set(ALL_RULE_SCHEMA) - set(OPTIONAL_BEQUEST_SCHEMA) - set(citations), set())
        self.assertEqual(registry.citation_problems(load_data()), [])

    def test_the_statute_name_and_notice_are_the_decided_wording_and_pending(self):
        self.assertEqual(i18n.term(f'statute.{STATUTE}', 'en'),
                         'UAE Federal Decree-Law 41/2024 Issuing the Personal Status Law')
        self.assertIn('إصدار قانون', i18n.term(f'statute.{STATUTE}', 'ar'))
        self.assertIn('Maliki', i18n.term('preset.ae.notice', 'en'))
        self.assertIn('15 April 2025', i18n.term('preset.ae.notice', 'en'))
        for locale in ALL_LOCALES:
            for key in ('preset.ae.notice', f'statute.{STATUTE}', 'refusal.religion_shia_unsupported',
                        'refusal.religion_not_muslim', 'refusal.religion_unknown', 'refusal.other_law_unsupported',
                        'refusal.grandfather_siblings_unsupported', 'citation.gap_provision_sharia_suitable'):
                with self.subTest(locale=locale, key=key):
                    self.assertEqual(i18n.catalog(locale).terms[key].review, 'pending')

    def test_the_shia_refusal_does_not_claim_the_law_requires_it(self):
        self.assertEqual(i18n.term('refusal.religion_shia_unsupported', 'en'),
                         'Mawareeth has not confirmed how UAE courts divide a Shia estate, so no shares are shown.')

    def test_the_checklist_is_registered_with_every_owner_check_and_no_open_blocker(self):
        with open(CHECKLIST_PATH, 'rb') as handle:
            checklist = tomllib.load(handle)
        self.assertIs(checklist['registered'], True)
        expected = {key: 'gap_fallback' if 'gap_school' in citation else 'approved'
                    for key, citation in load_data()['citations'].items()}
        expected |= dict.fromkeys(REQUIRED_TOPICS, 'approved')
        checks = checklist['checks']
        self.assertEqual(len(checks), 33)
        self.assertEqual({c['key']: c['outcome'] for c in checks}, expected)
        for check in checks:
            self.assertEqual((check['evidence'], check['checked_by'], check['checked_on']),
                             ('official', 'owner', datetime.date(2026, 12, 26)), check['key'])
        blockers = checklist['blockers']
        self.assertEqual([b['id'] for b in blockers], list(BLOCKERS))
        self.assertEqual([b['id'] for b in blockers if b['status'] != 'closed'], [])
        for blocker in blockers:
            words = ('read by the owner on 2026-12-25' if blocker['id'] == GAZETTE_BLOCKER
                     else 'the official text was not read')
            self.assertIn(words, blocker['source'], blocker['id'])

    def test_the_old_version_is_marked_superseded_and_stays_off(self):
        self.assertIn('never to be registered', OLD_CHECKLIST_PATH.read_text(encoding='utf-8'))
        with open(OLD_CHECKLIST_PATH, 'rb') as handle:
            self.assertIs(tomllib.load(handle)['registered'], False)


class RuleRowTests(SimpleTestCase):
    def test_known_answers(self):
        for name, rels, expected in ROWS:
            with self.subTest(row=name):
                result = solved(AE, rels)
                self.assertEqual((result.status, result.refusal), ('calculated', None))
                self.assertEqual(by_person(result), expected)
                self.assertEqual(result.unallocated, 0)

    def test_entry_order_does_not_change_a_relationships_share(self):
        for name, rels, expected in ROWS:
            with self.subTest(row=name):
                self.assertEqual(by_person(solved(AE, list(reversed(rels)))), list(reversed(expected)))

    def test_reversed_order_keeps_rules_conditions_and_blockers(self):
        def key(a):
            return (a.blocked_by, a.rule, a.condition, a.option, a.kind, a.school_rule)

        for name, rels, _ in ROWS:
            with self.subTest(row=name):
                forward, backward = solved(AE, rels), solved(AE, list(reversed(rels)))
                self.assertEqual([key(a) for a in forward.allocations],
                                 list(reversed([key(a) for a in backward.allocations])))

    def assertRefused(self, rels, reason):
        for order in (rels, rels[::-1]):
            with self.subTest(rels=order):
                result = solved(AE, order)
                self.assertEqual((result.status, result.refusal, result.allocations), ('refused', reason, ()))

    def test_a_grandfather_with_full_or_paternal_siblings_is_refused(self):
        for sibling in ('brother', 'sister', 'paternal_brother', 'paternal_sister'):
            for extra in ((), ('wife',), ('mother',), ('daughter',)):
                self.assertRefused(['grandfather', sibling, *extra], 'grandfather_siblings_unsupported')
        # an akdariyya is exactly its four heirs
        self.assertRefused(['husband', 'mother', 'grandfather', 'sister', 'sister'], 'grandfather_siblings_unsupported')
        self.assertRefused(['husband', 'mother', 'grandfather', 'sister', 'maternal_brother'],
                           'grandfather_siblings_unsupported')

    def test_the_malikiyya_keeps_its_own_refusal(self):
        self.assertRefused(['husband', 'mother', 'grandfather', 'paternal_brother', 'maternal_brother',
                            'maternal_brother'], 'malikiyya_disputed')

    def test_a_spouse_alone_is_refused(self):
        self.assertRefused(['wife'], 'no_heirs_unsupported')
        self.assertRefused(['husband'], 'no_heirs_unsupported')

    def test_religion_another_law_and_an_earlier_death_refuse_with_their_own_reason(self):
        for question, value, reason in (
                ('religion', 'shia', 'religion_shia_unsupported'),
                ('religion', 'not_muslim', 'religion_not_muslim'),
                ('religion', 'unknown', 'religion_unknown'),
                ('other_law', True, 'other_law_unsupported'),
                ('died_before_law', True, 'death_before_law_unsupported'),
                *((q, True, f'{q}_unsupported') for q in (
                    'pregnancy', 'killing', 'mixed_religion', 'unknown_death_order'))):
            with self.subTest(question=question, value=value):
                result = calculate(answer_all(family(['wife', 'son']), AE, **{question: value}), AE)
                self.assertEqual((result.status, result.refusal, result.allocations), ('refused', reason, ()))
        texts = {i18n.term(f'refusal.{reason}', 'en') for reason in (
            'religion_shia_unsupported', 'religion_not_muslim', 'religion_unknown', 'other_law_unsupported')}
        self.assertEqual(len(texts), 4)

    def test_facts_are_required_before_any_number(self):
        fam = family(['wife', 'son'])
        self.assertEqual([f.question for f in fact_questions(fam, AE)], list(QUESTIONS))
        result = calculate(fam, AE)
        self.assertEqual((result.status, result.refusal, result.allocations), ('refused', 'facts_required', ()))
        for question in ('religion', 'other_law'):
            answered = answer_all(fam, AE)
            missing = type(answered)(**{**answered.__dict__, 'answers': tuple(
                a for a in answered.answers if a.question != question)})
            with self.subTest(question=question):
                self.assertEqual(calculate(missing, AE).refusal, 'facts_required')
                self.assertEqual([f.question for f in required_facts(missing, AE)], [question])


class BequestRowTests(SimpleTestCase):
    """Each bequest row runs on the real UAE file."""

    def assertShares(self, document, expected):
        result = run(document)
        self.assertEqual((result.status, result.refusal), ('calculated', None))
        self.assertEqual(person_shares(result), expected)
        self.assertEqual(sum(person_shares(result).values()) + result.unallocated, 1)
        return result

    def test_both_lines_are_capped_and_split(self):
        self.assertShares(son_line(), {'W': F(1, 12), 'L': F(7, 12), 'G': F(2, 9), 'Gd': F(1, 9)})
        self.assertShares(daughter_line(amount=3600000), {'L': F(2, 3), 'B': F(2, 9), 'Bd': F(1, 9)})
        self.assertShares(both_lines(), {'L': F(2, 3), 'G': F(2, 9), 'B': F(1, 9)})
        self.assertEqual(person_shares(run(both_lines(), MALIKI)), {'L': F(1), 'G': F(0), 'B': F(0)})

    def test_the_proof_shows_each_branch_and_the_one_third_cap(self):
        # The son's own estate holds his mother (the deceased's wife) 1/6 and his children the other 5/6, so
        # 7/16 x 5/6 = 35/96 is over the third.
        self.assertEqual(branches_of(son_line()),
                         {'S': ('son', fraction(7, 16), fraction(5, 6), fraction(1, 3))})
        # The daughter's children take her whole 1/3: her brother is shut out by her son.
        self.assertEqual(branches_of(daughter_line(amount=3600000)),
                         {'D': ('daughter', fraction(1, 3), fraction(1, 1), fraction(1, 3))})
        # 2/5 + 1/5 is over the third, so each branch is scaled by 5/9.
        self.assertEqual(branches_of(both_lines()),
                         {'S': ('son', fraction(2, 5), fraction(1, 1), fraction(2, 9)),
                          'D': ('daughter', fraction(1, 5), fraction(1, 1), fraction(1, 9))})
        self.assertEqual(proof_of(both_lines())['obligatory_bequest']['bequest'], fraction(1, 3))

    def test_both_lines_on_a_reversed_entry_order(self):
        document = both_lines()
        document['persons'] = list(reversed(document['persons']))
        document['edges'] = list(reversed(document['edges']))
        document['estates'][0]['heirs'] = list(reversed(document['estates'][0]['heirs']))
        self.assertShares(document, {'L': F(2, 3), 'G': F(2, 9), 'B': F(1, 9)})

    def test_a_dead_sons_daughter_takes_only_her_part_of_his_share(self):
        self.assertEqual(run(three_sons_and_a_dead_sons_daughter()).allocations[-1].share, F(1, 8))

    def test_a_grandfather_in_the_dead_childs_own_estate_is_no_reason_to_refuse(self):
        result = run(inner_estate())
        self.assertEqual((result.status, result.refusal), ('calculated', None))
        self.assertEqual(person_shares(result)['H'], F(17, 144))

    def test_a_grandson_heir_left_with_nothing_takes_the_bequest(self):
        self.assertEqual(person_shares(run(heir_left_with_nothing()))['G'], F(5, 36))

    def test_grandchildren_who_already_inherit_get_no_bequest(self):
        result = self.assertShares(no_living_son(), {'W': F(1, 8), 'F': F(1, 6), 'M': F(1, 6), 'G': F(13, 36),
                                                     'Gd': F(13, 72)})
        self.assertNotIn('bequest', [a.kind for a in result.allocations])
        self.assertShares(daughters_son_is_heir(), {'W': F(1, 4), 'B': F(3, 4)})
        self.assertEqual(proof_of(no_living_son())['obligatory_bequest']['excluded'],
                         [{'person': 'G', 'branch': 'S', 'reason': 'heir'},
                          {'person': 'Gd', 'branch': 'S', 'reason': 'heir'}])
        self.assertEqual(proof_of(daughters_son_is_heir())['obligatory_bequest']['excluded'],
                         [{'person': 'B', 'branch': 'D', 'reason': 'heir'}])

    def test_a_gift_credits_the_recipient_and_the_top_up_pays_the_rest(self):
        document = son_line_with(amount=3600000, gifts=[('G', 360000)])
        result = run(document)
        self.assertEqual(person_shares(result), {'W': F(23, 240), 'L': F(161, 240), 'G': F(4400, 36000),
                                                 'Gd': F(1, 9)})
        # G is owed 2/9 and was given a tenth of the estate
        row = next(r for r in proof_of(document)['obligatory_bequest']['beneficiaries'] if r['person'] == 'G')
        self.assertEqual((row['credit'], row['top_up']), (fraction(1, 10), fraction(11, 90)))

    def test_a_voluntary_bequest_over_the_third_is_abated_after_the_obligatory_one(self):
        document = son_line_with(amount=3600000, bequests=[('G', 2000000)])
        result = run(document)
        self.assertEqual((person_shares(result)['G'], person_shares(result)['Gd']), (F(2, 9), F(1, 9)))
        self.assertEqual(proof_of(document)['obligatory_bequest']['bequest'], fraction(1, 3))

    def test_unknown_offsets_refuse_with_no_numbers(self):
        result = run(son_line_with(amount=3600000), fill=False)
        self.assertEqual((result.status, result.refusal, result.allocations, result.unallocated),
                         ('refused', 'facts_required', (), None))

    def test_every_matrix_family_is_under_the_engine_budget(self):
        families = [(name, c.parse_family(filled(document, AE))) for name, document in timed_families()]
        families += [(name, family(rels)) for name, rels, _ in ROWS]
        for name, fam in families:
            with self.subTest(row=name):
                fam = answer_all(fam, AE)
                started = time.perf_counter()
                calculate(fam, AE)
                self.assertLess((time.perf_counter() - started) * 1000, 200)


class CitationTests(SimpleTestCase):
    def statute(self, locale, article):
        return i18n.term('citation.statute', locale).format(
            statute=i18n.term(f'statute.{STATUTE}', locale), article=article)

    def context(self, locale):
        return i18n.term('citation.gap_provision_sharia_suitable', locale).format(
            statute=i18n.term(f'statute.{STATUTE}', locale), article='1',
            school=i18n.term('school.maliki', locale))

    def sources(self, locale, rels, index):
        result = solved(AE, rels)
        return sources_of(locale, result.allocations[index], rels[index], load_data()['citations'], 'maliki')

    def test_deciding_rules_cite_their_article_in_every_locale(self):
        cases = (('233', ['wife', 'daughter'], 1, ['radd_position']),
                 ('235, 236, 237, 238', ['son_of_daughter', 'daughter_of_daughter'], 0, ['distant_kin']),
                 ('240', ['husband', 'mother', 'maternal_brother', 'maternal_brother', 'brother'], 4, ['mushtaraka']),
                 ('216', ['father', 'paternal_grandmother'], 1, ['father_blocks_his_mother']),
                 ('239', ['husband', 'mother', 'grandfather', 'sister'], 3, ['grandfather_with_siblings', 'akdariyya']))
        for article, rels, index, keys in cases:
            self.assertEqual(used_keys(solved(AE, rels).allocations[index], rels[index]), keys, article)
            for locale in ALL_LOCALES:
                with self.subTest(article=article, locale=locale):
                    found = self.sources(locale, rels, index)
                    self.assertEqual([(s['key'], s['kind'], s['text']) for s in found],
                                     [(key, 'statute', self.statute(locale, article)) for key in keys])

    def test_an_heir_no_rule_decided_gets_the_uae_gap_sentence(self):
        self.assertIn('of the issuing decree', self.context('en'))
        self.assertIn('most suitable solution', self.context('en'))
        for locale in ALL_LOCALES:
            with self.subTest(locale=locale):
                gap = i18n.term('citation.gap_school', locale).format(school=i18n.term('school.maliki', locale))
                self.assertEqual([(s['key'], s['kind'], s['text'], s['context'])
                                  for s in self.sources(locale, ['wife', 'daughter'], 0)],
                                 [(None, 'gap', gap, self.context(locale))])

    def test_no_reason_under_the_statute_credits_a_school(self):
        families = {'grandfather_shares_with_siblings': ['husband', 'mother', 'grandfather', 'sister'],
                    'mushtaraka': ['husband', 'mother', 'maternal_brother', 'maternal_brother', 'brother'],
                    'grandmother_inherits_with_her_son': ['father', 'paternal_grandmother']}
        heirs = {'grandfather_shares_with_siblings': ('grandfather', 'sister'),
                 'mushtaraka': ('maternal_brother', 'brother'),
                 'grandmother_inherits_with_her_son': ('paternal_grandmother',)}
        for code, rels in families.items():
            for locale in ALL_LOCALES:
                with self.subTest(code=code, locale=locale):
                    text = school_rule_text(locale, code, load_data()['citations'])
                    usual = i18n.term(f'proof.school_rule.{code}', locale)
                    self.assertNotEqual(text, usual)
                    # the akdariyya reason says what happens in this one case, not the Schools' general rule
                    if code != 'grandfather_shares_with_siblings':
                        self.assertTrue(usual.lower().endswith(text.lower()), (usual, text))
                    entry, = presented(plain_family(rels), locale).evidence
                    self.assertEqual([r['text'] for r in entry['school_rules'] if r['code'] == code], [text])
                    credited = {rels[int(h['person'][1:])]: h['school_rule']['text'] for h in entry['heirs']
                                if h['school_rule'] and h['school_rule']['code'] == code}
                    self.assertEqual(credited, dict.fromkeys(heirs[code], text))
        # the old version cites a School's gap for two of these rules, so their reasons keep naming it
        old = load_data(OLD_VERSION_PATH)['citations']
        self.assertIsNone(school_rule_text('en', 'grandfather_shares_with_siblings', old))
        self.assertIsNone(school_rule_text('en', 'grandmother_inherits_with_her_son', old))
        self.assertEqual(school_rule_text('en', 'mushtaraka', old),
                         i18n.term('proof.school_rule_statute.mushtaraka', 'en'))
        # a version that cites nothing for the rule keeps the usual wording
        self.assertIsNone(school_rule_text('en', 'mushtaraka', {'gap_provision': {'statute_id': 'dz_family_code_84_11'}}))

    def test_sources_and_reasons_have_no_english_words_outside_latin_scripts(self):
        rels = ['son_of_daughter', 'daughter_of_daughter']
        for locale in ('ar', 'ur', 'hi'):
            for index in range(2):
                with self.subTest(locale=locale, heir=index):
                    for source in self.sources(locale, rels, index):
                        self.assertNotRegex(source['text'] + (source['context'] or ''), '[A-Za-z]{2}')
            gap, = self.sources(locale, ['wife', 'daughter'], 0)
            texts = {'gap': gap['text'], 'gap sentence': gap['context'],
                     **{code: school_rule_text(locale, code, load_data()['citations']) for code in (
                         'grandfather_shares_with_siblings', 'mushtaraka', 'grandmother_inherits_with_her_son')},
                     **{key: i18n.term(key, locale) for key in (
                         'refusal.religion_shia_unsupported', 'refusal.religion_not_muslim',
                         'refusal.religion_unknown', 'refusal.other_law_unsupported',
                         'refusal.grandfather_siblings_unsupported', 'preset.ae.notice')}}
            for key, text in texts.items():
                with self.subTest(locale=locale, key=key):
                    self.assertNotRegex(text, '[A-Za-z]{2}')

    def test_the_bequest_sources_read_art_179_in_every_locale(self):
        for locale in ALL_LOCALES:
            with self.subTest(locale=locale):
                block = presented(daughter_line(amount=3600000), locale).bequest
                article = self.statute(locale, '179')
                self.assertEqual({s['key']: s['text'] for s in block['sources']}, dict.fromkeys((
                    'bequest_lines', 'bequest_method', 'bequest_cap', 'bequest_split', 'bequest_offsets',
                    'bequest_competing'), article))
                step_keys = {'eligibility': 'bequest_lines', 'hypothetical_share': 'bequest_method',
                             'offset': 'bequest_offsets', 'cap': 'bequest_cap', 'split': 'bequest_split',
                             'remainder': 'bequest_competing'}
                self.assertTrue(block['steps'])
                for step in block['steps']:
                    self.assertEqual([(s['key'], s['text']) for s in step['sources']],
                                     [(step_keys[step['key']], article)])


def passing_checklist():
    """A synthetic checklist for the temp registry only: an owner check on every key and topic, no blockers."""
    data = load_data()
    out = ['registered = true']
    for key, citation in data['citations'].items():
        outcome = 'gap_fallback' if 'gap_school' in citation else 'approved'
        out.append(f'[[checks]]\nkey = "{key}"\nevidence = "official"\nchecked_by = "owner"\noutcome = "{outcome}"\n'
                   f'checked_on = 2026-12-26\n')
    for topic in REQUIRED_TOPICS:
        out.append(f'[[checks]]\nkey = "{topic}"\nevidence = "official"\nchecked_by = "owner"\noutcome = "approved"\n'
                   f'checked_on = 2026-12-26\n')
    return '\n'.join(out)


class GateTests(SimpleTestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)

    def registry_with(self, checklist, old=False):
        folder = self.root / 'ae'
        folder.mkdir()
        shutil.copy(VERSION_PATH, folder / f'{VERSION}.toml')
        (folder / f'{VERSION}.checklist.toml').write_text(checklist, encoding='utf-8')
        if old:
            shutil.copy(OLD_VERSION_PATH, folder / f'{OLD_VERSION}.toml')
            shutil.copy(OLD_CHECKLIST_PATH, folder / f'{OLD_VERSION}.checklist.toml')
        return Registry(self.root)

    def test_the_repo_lists_only_the_corrected_version_as_beta_and_has_no_problems(self):
        production = Registry(ROOT)
        today = datetime.date.today()
        self.assertEqual(production.problems_on(today), ())
        self.assertEqual([(choice.version, choice.beta) for choice in production.choices(today) if choice.id == 'ae'],
                         [(VERSION, True)])
        self.assertEqual(production.resolve('ae', VERSION, today).id, 'ae')
        with self.assertRaises(ContractError) as caught:
            production.resolve('ae', OLD_VERSION, today)
        self.assertEqual(caught.exception.code, 'preset_unavailable')

    def test_registering_without_the_owner_checks_is_refused_and_names_each_one(self):
        text = CHECKLIST_PATH.read_text(encoding='utf-8')
        built = self.registry_with('registered = true\n' + text[text.index('[[blockers]]'):])
        self.assertEqual(built.choices(TODAY), [])
        reasons = [reason for _, reason in built.problems_on(TODAY)]
        expected = [f'{key}: no passed owner check' + (' for the gap fallback' if 'gap_school' in citation else '')
                    for key, citation in load_data()['citations'].items()]
        expected += [f'{topic}: no passed owner check' for topic in REQUIRED_TOPICS]
        self.assertCountEqual(reasons, [f'registered but not eligible: {why}' for why in expected])

    def test_registering_the_real_checklist_makes_only_the_new_version_eligible_as_beta(self):
        text = CHECKLIST_PATH.read_text(encoding='utf-8')
        built = self.registry_with(text, old=True)
        self.assertEqual(built.problems_on(TODAY), ())
        self.assertEqual([(choice.id, choice.version, choice.beta) for choice in built.choices(TODAY)],
                         [('ae', VERSION, True)])
        with self.assertRaises(ContractError):
            built.resolve('ae', OLD_VERSION, TODAY)


def eligible_registry(test):
    """Make the default registry hold a temp copy of the real UAE file with a synthetic passing checklist."""
    directory = tempfile.TemporaryDirectory()
    test.addCleanup(directory.cleanup)
    folder = Path(directory.name) / 'ae'
    folder.mkdir()
    shutil.copy(VERSION_PATH, folder / f'{VERSION}.toml')
    (folder / f'{VERSION}.checklist.toml').write_text(passing_checklist(), encoding='utf-8')
    built = Registry(directory.name)
    test.assertEqual(built.problems_on(datetime.date.today()), ())
    patcher = patch('presets.registry.default_registry', return_value=built)
    patcher.start()
    test.addCleanup(patcher.stop)
    return built


def answer_body(question, person=None, value=None):
    """The `answer` command body; the date of death question also names the date it asked about."""
    body = {'question': question, 'person': person,
            'value': passing_answer(question) if value is None else value}
    if question == 'died_before_law':
        body['date'] = LAW_DATE
    return body


class CaptureLogs(logging.Handler):
    def __init__(self):
        super().__init__(logging.DEBUG)
        self.lines = []

    def emit(self, record):
        self.lines.append(record.getMessage() + ' ' + str(record.args))


ASKED = (('gift', 'G'), ('bequest', 'G'), ('gift', 'H'), ('bequest', 'H'))


@override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=True)
class AppPathTests(InterviewHelpers, TransactionTestCase):
    NAME = 'Qadir Hiddenname'

    def setUp(self):
        super().setUp()
        from django.contrib.auth import get_user_model
        registry._build.cache_clear()
        self.addCleanup(registry._build.cache_clear)
        eligible_registry(self)
        self.owner = get_user_model().objects.create_user('ae-owner', password='pw-for-test-only')
        self.client.force_login(self.owner)
        self.logs = CaptureLogs()
        logging.getLogger().addHandler(self.logs)
        self.addCleanup(logging.getLogger().removeHandler, self.logs)

    def answer_facts(self, case):
        """Answer every question the pinned version asks, the dead child's included, so that none refuses."""
        for _ in range(3):
            asked = self.preview(case, 'en').json().get('country_facts', [])
            for fact in (row for row in asked if row['value'] is None):
                response = self.send('patch', CASE_URL, {'case_id': case['id'], 'answer': answer_body(
                    fact['question'], fact['person'])})
                self.assertEqual(response.status_code, 200, response.content)

    def daughter_case(self, estate='36000', offsets=True):
        """The cap family pinned to UAE, every fact answered no, and every offset a confirmed zero."""
        case = self.ready()
        self.assertEqual(self.deceased(case, estate=estate).status_code, 200)
        self.assertEqual(self.heir(case, 'son', name=self.NAME).status_code, 201)
        for relationship in ('daughter',):
            self.assertEqual(self.heir(case, relationship).status_code, 201)
        dead = self.live()['heirs'][1]['id']
        edit = self.send('put', f'{HEIRS_URL}{dead}/', {
            'case_id': case['id'], 'relationship': 'daughter', 'status': 'died_before_or_with'})
        self.assertEqual(edit.status_code, 200, edit.content)
        for relationship in ('son_of_daughter', 'daughter_of_daughter'):
            added = self.heir(self.live(), relationship, anchor=dead)
            self.assertEqual(added.status_code, 201, added.content)
        live = self.live()
        ids = {'S': dead, 'G': next(h['id'] for h in live['heirs'] if h['relationship'] == 'son_of_daughter'),
               'H': next(h['id'] for h in live['heirs'] if h['relationship'] == 'daughter_of_daughter')}
        self.assertEqual(self.send('patch', CASE_URL, {'case_id': case['id'], 'basis': PIN}).status_code, 200)
        # after the pin: the date of death question is only answered under its own law
        self.answer_facts(case)
        if offsets:
            for kind, who in ASKED:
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
            'son', 'son_of_daughter', 'daughter_of_daughter')}
        found = {labels[r['relationship']['original']['text']]: (r['share']['fraction']['numerator'],
                                                                 r['share']['fraction']['denominator'])
                 for r in body['presented']['rows']}
        assert len(found) == len(body['presented']['rows'])
        return found

    @staticmethod
    def article(locale, article='179'):
        return i18n.term('citation.statute', locale).format(
            statute=i18n.term(f'statute.{STATUTE}', locale), article=article)

    def assertDaughterLine(self, body, locale):
        self.assertEqual(body['status'], 'available', body)
        presented = body['presented']
        self.assertEqual(self.by_relationship(body), {'son': (2, 3), 'son_of_daughter': (2, 9),
                                                      'daughter_of_daughter': (1, 9)})
        self.assertEqual((presented['basis']['preset_id'], presented['basis']['preset_version']),
                         ('ae', VERSION))
        self.assertIn('country_beta', [n['code'] for n in presented['notices']])
        block = presented['bequest']
        self.assertEqual((block['share']['fraction']['numerator'], block['share']['fraction']['denominator']), (1, 3))
        self.assertIn(self.article(locale), [s['text'] for s in block['sources']])
        self.assertEqual([r['kind'] for r in presented['rows']].count('bequest'), 2)
        self.assertTrue(block['steps'])
        self.assertTrue(all(step['sources'] for step in block['steps']))

    def test_the_presets_list_has_ae_with_beta_in_every_locale(self):
        for locale in LOCALES:
            with self.subTest(locale=locale):
                response = self.client.get('/api/v1/presets/', secure=True, headers={'Accept-Language': locale})
                choices = response.json()['choices']
                self.assertEqual([(ch['preset_id'], ch['preset_version'], ch['beta']) for ch in choices],
                                 [('ae', VERSION, True)])
                self.assertTrue(choices[0]['name'])

    def test_the_served_preview_carries_the_country_notice(self):
        case = self.daughter_case()
        for locale in LOCALES:
            with self.subTest(locale=locale):
                notices = self.preview(case, locale).json()['presented']['notices']
                self.assertEqual(notices[1], {'code': 'country_notice', 'text': i18n.term('preset.ae.notice', locale)})
                self.assertTrue(notices[1]['text'])

    def test_unknown_offsets_give_no_numbers(self):
        case = self.daughter_case(offsets=False)
        body = self.preview(case, 'en').json()
        self.assertEqual((body['status'], body['reason']), ('unavailable', 'facts_required'))
        self.assertEqual(body['presented']['rows'], [])

    def test_every_locale_shows_the_same_fractions_and_the_article(self):
        case = self.daughter_case()
        for locale in LOCALES:
            with self.subTest(locale=locale):
                self.assertDaughterLine(self.preview(case, locale).json(), locale)
        self.assertEqual(self.preview(case, 'ar').json()['presented']['direction'], 'rtl')

    def test_save_reopen_and_share_keep_the_pin_and_the_shares(self):
        from api import sharing
        from api.models import SavedCase, ShareLink
        case = self.daughter_case()
        self.assertEqual(self.send('post', '/api/v1/saved-cases/', {'case_id': case['id'], 'name': 'AE'}).status_code,
                         201)
        row = SavedCase.objects.get()
        self.assertEqual(row.snapshot['basis'], PIN)
        replaced = self.send('post', CASE_URL, {'replace': True, 'case_id': case['id']})
        self.assertIn(replaced.status_code, (200, 201), replaced.content)
        opened = self.send('post', f'/api/v1/saved-cases/{row.pk}/open/', {})
        self.assertEqual(opened.status_code, 200, opened.content)
        self.assertEqual(opened.json()['case']['basis'], PIN)
        self.assertDaughterLine(self.preview(opened.json()['case'], 'ar').json(), 'ar')
        share, token = sharing.issue(row, ShareLink.PUBLIC, self.owner)
        for locale in LOCALES:
            with self.subTest(locale=locale):
                view = self.client.post('/api/v1/shares/view/', {'token': token}, format='json', secure=True,
                                        headers={**self.csrf(self.client), 'Accept-Language': locale})
                self.assertEqual(view.status_code, 200, view.content)
                self.assertEqual(view.json()['case']['country'], {'preset_id': 'ae', 'preset_version': VERSION})
                self.assertDaughterLine(view.json()['preview'], locale)
        row.refresh_from_db()
        self.assertEqual(row.snapshot['basis'], PIN)

    def assertReport(self, html, body, locale):
        stamp = i18n.term('basis.country_stamp', locale).format(preset_id='ae', preset_version=VERSION)
        self.assertIn(escape(stamp), html)
        self.assertIn(f'ae {VERSION}', html)
        self.assertIn(escape(i18n.term('basis.beta', locale)), html)
        self.assertIn(escape(self.article(locale)), html)
        self.assertEqual(html.count('data-bequest-group'), 1)
        self.assertEqual(html.count('data-bequest-remainder'), 1)
        block = body['presented']['bequest']
        for text in (block['label'], block['share']['text'], block['amount']['text'], block['remainder']['text'],
                     block['remainder']['amount']['text']):
            self.assertIn(escape(text), html)
        rows = RenderedReport(html).tables[0][1:]
        for cells, row in zip(rows, body['presented']['rows'], strict=True):
            # Since Story 18.2 the relationship cell is "{term} ({Arabic})" unless the two are the same (ar).
            translated, original = (row['relationship'][k]['text'] for k in ('translated', 'original'))
            relationship = translated if original == translated else f'{translated} ({original})'
            self.assertEqual((cells[1][1], cells[2][1], cells[5][1]),
                             (relationship, row['share']['text'], row['amount']['text']))
        for step in block['steps']:
            self.assertIn(escape(step['text']), html)
        served = next(n['text'] for n in body['presented']['notices'] if n['code'] == 'country_notice')
        self.assertEqual(served, i18n.term('preset.ae.notice', locale))
        self.assertEqual(html.count('data-notice="country_notice"'), 1)
        self.assertIn(f'<div class="notice" data-notice="country_notice"><p>{escape(served)}</p></div>', html)

    def test_the_draft_and_shared_pdf_html_show_the_same_story(self):
        from api import sharing
        from api.models import SavedCase, ShareLink
        from reports.report import render_html
        case = self.daughter_case()
        self.send('post', '/api/v1/saved-cases/', {'case_id': case['id'], 'name': 'AE'})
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
        case = self.daughter_case()
        self.send('patch', CASE_URL, {'case_id': case['id'], 'answer': {
            'question': 'killing', 'person': None, 'value': True}})
        body = self.preview(case, 'en').json()
        self.assertEqual((body['status'], body['reason']), ('unavailable', 'killing_unsupported'))
        self.assertEqual(body['presented']['rows'], [])
        self.assertEqual(self.client.get('/api/v1/reports/draft/', {'case_id': case['id']}, secure=True).status_code, 409)

    def test_the_religion_and_other_law_answers_are_stored_and_refuse(self):
        case = self.daughter_case()
        answer = lambda question, value: self.send('patch', CASE_URL, {'case_id': case['id'], 'answer': {
            'question': question, 'person': None, 'value': value}})
        for bad in ('other_religion', True):
            self.assertEqual(answer('religion', bad).status_code, 400, bad)
        for value, reason in (('shia', 'religion_shia_unsupported'), ('not_muslim', 'religion_not_muslim'),
                              ('unknown', 'religion_unknown')):
            self.assertEqual(answer('religion', value).status_code, 200)
            body = self.preview(case, 'en').json()
            self.assertEqual((body['status'], body['reason'], body['presented']['rows']), ('unavailable', reason, []))
        self.assertEqual(answer('religion', 'sunni').status_code, 200)
        self.assertEqual(answer('other_law', True).status_code, 200)
        self.assertEqual(self.preview(case, 'en').json()['reason'], 'other_law_unsupported')

    def test_a_school_switch_removes_the_bequest(self):
        case = self.daughter_case()
        self.send('patch', CASE_URL, {'case_id': case['id'], 'madhab': 'maliki'})
        body = self.preview(case, 'en').json()
        self.assertEqual(body['status'], 'available', body)
        self.assertIsNone(body['presented']['bequest'])
        self.assertEqual(self.by_relationship(body)['son'], (1, 1))

    def test_logs_carry_no_names_or_answers(self):
        case = self.daughter_case()
        self.preview(case, 'en')
        self.preview(case, 'ar')
        self.assertTrue(self.logs.lines)
        text = '\n'.join(self.logs.lines)
        self.assertNotIn('Hiddenname', text)
        self.assertNotIn('killing', text)
        self.assertNotIn('sunni', text)
        self.assertNotIn('other_law', text)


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

    def test_an_ae_pinned_case_defaults_to_aed_with_two_minor_digits(self):
        case = self.ready()
        self.assertEqual(self.send('patch', CASE_URL, {'case_id': case['id'], 'basis': PIN}).status_code, 200)
        response = self.deceased(self.live(), estate='123.45')
        self.assertEqual(response.status_code, 200, response.content)
        live = self.live()
        self.assertEqual(live['currency'], {'code': 'AED', 'explicit': False})
        self.assertEqual(live['deceased']['estate'], '123.45')
        for relationship in ('wife', 'son'):
            self.assertEqual(self.heir(live, relationship).status_code, 201)
        for question in QUESTIONS:
            response = self.send('patch', CASE_URL, {'case_id': case['id'], 'answer': answer_body(question)})
            self.assertEqual(response.status_code, 200, response.content)
        body = self.client.get(f'/api/v1/case/preview/?case_id={case["id"]}', secure=True,
                               headers={'Accept-Language': 'en'}).json()
        self.assertEqual(body['status'], 'available', body)
        amounts = [row['amount'] for row in body['presented']['rows']]
        self.assertEqual({a['currency'] for a in amounts}, {'AED'})
        self.assertEqual(sum(a['amount_minor'] for a in amounts), 12345)


@override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=True)
class FiftyHeirBudgetTests(InterviewHelpers, TransactionTestCase):
    def test_fifty_heirs_pinned_to_ae_preview_under_a_second_at_p95(self):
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
        dead = next(h['id'] for h in case['heirs'] if h['relationship'] == 'daughter')
        case = harness.write(client, case, 'PUT', f'heirs/{dead}/', dict(
            relationship='daughter', status='died_before_or_with'))
        for relationship in ('son_of_daughter', 'daughter_of_daughter'):
            case = harness.write(client, case, 'POST', 'heirs/', dict(relationship=relationship, anchor=dead))
        self.assertEqual(len(case['heirs']), 50)
        ids = {'S': dead, 'G': next(h['id'] for h in case['heirs'] if h['relationship'] == 'son_of_daughter'),
               'H': next(h['id'] for h in case['heirs'] if h['relationship'] == 'daughter_of_daughter')}
        case = harness.write(client, case, 'PATCH', '', {'basis': PIN})
        for question in QUESTIONS:
            case = harness.write(client, case, 'PATCH', '', {'answer': answer_body(question)})
        for question in ('child_spouse_alive', 'child_other_parent'):
            case = harness.write(client, case, 'PATCH', '', {'answer': answer_body(question, dead)})
        for kind, who in ASKED:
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
