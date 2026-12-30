"""The Algeria preset 2005-06-22, tested against the real version file.

The expected values are the owner's decisions of 2026-12-24 on the research review sheet
(`_bmad-output/implementation-artifacts/dz-go-live-review-sheet.md`); the owner read the gazette and the checklist
records the owner checks on 2026-12-30. The tests load `presets/dz/2005-06-22.toml` through `tomllib` and
`engine.parse_preset` (or the registry), never a hand-built copy."""
import datetime
import logging
import re
import shutil
import tempfile
import time
import tomllib
from dataclasses import replace
from fractions import Fraction as F
from pathlib import Path
from unittest.mock import patch

from django.conf import settings
from django.test import SimpleTestCase, TransactionTestCase, override_settings
from django.utils.html import escape

import i18n
import presentation as p
from api.tests import CASE_URL, HEIRS_URL, InterviewHelpers
from engine import (calculate, contracts as c, evaluate, fact_questions, inherited_shares, offset_questions,
                    parse_preset, required_facts, school_rule_set, thaw)
from engine.contracts import ContractError
from engine.contracts.family import Answer
from engine.tests.test_bequest import doc, filled
from engine.tests.test_core import answer_all, family
from presentation.citations import sources_of, used_keys
from presentation.countries import country_label
from presets import registry
from presets.registry import REQUIRED_TOPICS, Registry
from reports.tests import RenderedReport

ROOT = Path(settings.BASE_DIR) / 'presets'
VERSION_PATH = ROOT / 'dz' / '2005-06-22.toml'
CHECKLIST_PATH = ROOT / 'dz' / '2005-06-22.checklist.toml'
OLD_CHECKLIST_PATH = ROOT / 'dz' / '2005-02-27.checklist.toml'
PIN = {'kind': 'country', 'preset_id': 'dz', 'preset_version': '2005-06-22'}
STATUTE = 'dz_family_code_84_11'
LOCALES = ('ar', 'en', 'fr')
ALL_LOCALES = tuple(i18n.published_codes())
QUESTIONS = ('died_before_law', 'pregnancy', 'killing', 'mixed_religion', 'unknown_death_order')
LAW_DATE = '1984-06-14'
TODAY = datetime.date(2026, 12, 30)
CITED_ON = '2026-12-24'
INHERITED = 'child_already_inherited'
INHERITED_KEY = 'bequest_excluded_if_inherited'
ARTICLES = {
    'grandfather_with_siblings': '158', 'akdariyya': '175', 'mushtaraka': '176', 'father_blocks_his_mother': '161',
    'spouse_radd': '167', 'radd_position': '167', 'distant_kin': '167, 168, 180', 'bequest_method': '170',
    'bequest_lines': '169', 'bequest_son_line_depth': '169', 'bequest_daughter_line_depth': '169',
    'bequest_ancestor_blocking': '169', 'bequest_excluded_if_heir': '171', 'bequest_cap': '170',
    'bequest_split': '172', 'bequest_offsets': '171', 'bequest_competing': '169, 170', INHERITED_KEY: '172',
    'applies_from': '224', 'pregnancy': '173', 'killing': '135', 'mixed_religion': '222', 'unknown_death_order': '129',
    'no_heirs': '180', 'gap_provision': '222'}
DIFFERING = {'spouse_radd', 'radd_position', 'distant_kin'}
BLOCKERS = (
    'effective-date-2005-06-22', 'official-journal-text', 'maliki-default-art-222', 'decision-932349-daughters-line',
    'son-line-depth-commentary', 'art-171-excluded-if-heir-and-offsets', 'art-172-inherited-from-parent-condition',
    'competing-bequests-order', 'art-167-radd-and-distant-kin', 'grandfather-mushtaraka-akdariyya', 'required-topics',
    'derived-fixtures', 'daughter-line-depth-vocabulary', 'notice-and-statute-name-owner-review')
GAZETTE_BLOCKER = 'official-journal-text'


def answer_body(question, value=False, person=None):
    """The `answer` command body; the date of death question also names the date it asked about."""
    body = {'question': question, 'person': person, 'value': value}
    if question == 'died_before_law':
        body['date'] = LAW_DATE
    return body


def load_data(path=VERSION_PATH):
    with open(path, 'rb') as handle:
        data = tomllib.load(handle)
    for key in registry.REVIEW_KEYS:
        data.setdefault(key, None)
    return data


DZ = parse_preset(load_data())
MALIKI = school_rule_set('maliki')


def solved(rule_set, rels):
    """The result of a family with every yes/no fact answered false."""
    return calculate(answer_all(family(rels), rule_set), rule_set)


def by_person(result):
    return [a.share for a in result.allocations]


def run(document, rule_set=DZ, fill=True):
    document = filled(document, rule_set) if fill else document
    return calculate(answer_all(c.parse_family(document), rule_set), rule_set)


def person_shares(result):
    return {a.person: a.share for a in result.allocations}


def proof_of(document, rule_set=DZ):
    return thaw(evaluate(answer_all(c.parse_family(filled(document, rule_set)), rule_set), rule_set).proof)


# from the owner's decisions on the review sheet
# (name, relationships, Algeria shares, Maliki shares or None where Maliki refuses)
ROWS = (
    ('radd excludes the spouse', ['wife', 'daughter'], [F(1, 8), F(7, 8)], [F(1, 8), F(7, 8)]),
    ('radd excludes the spouse beside the mother', ['wife', 'mother'], [F(1, 4), F(3, 4)], [F(1, 4), F(3, 4)]),
    ('lone daughter', ['daughter'], [F(1)], [F(1)]),
    ('wife alone takes the remainder by radd', ['wife'], [F(1)], [F(1, 4)]),
    ('husband alone takes the remainder by radd', ['husband'], [F(1)], [F(1, 2)]),
    ('wife and daughters son', ['wife', 'son_of_daughter'], [F(1, 4), F(3, 4)], None),
    ('sole spouse and distant kin', ['husband', 'son_of_daughter'], [F(1, 2), F(1, 2)], None),
    ('class 1 equal', ['son_of_daughter', 'daughter_of_daughter'], [F(1, 2), F(1, 2)], None),
    ('wife and class 1', ['wife', 'son_of_daughter', 'daughter_of_daughter'], [F(1, 4), F(3, 8), F(3, 8)], None),
    ('class order', ['son_of_daughter', 'maternal_grandfather', 'paternal_aunt'], [F(1), F(0), F(0)], None),
    ('akdariyya', ['husband', 'mother', 'grandfather', 'sister'], [F(1, 3), F(2, 9), F(8, 27), F(4, 27)],
     [F(1, 3), F(2, 9), F(8, 27), F(4, 27)]),
    ('mushtaraka', ['husband', 'mother', 'maternal_brother', 'maternal_brother', 'brother'],
     [F(1, 2), F(1, 6), F(1, 9), F(1, 9), F(1, 9)], [F(1, 2), F(1, 6), F(1, 9), F(1, 9), F(1, 9)]),
    ('mixed-sex mushtaraka', ['husband', 'mother', 'maternal_brother', 'maternal_sister', 'brother'],
     [F(1, 2), F(1, 6), F(1, 9), F(1, 9), F(1, 9)], [F(1, 2), F(1, 6), F(1, 9), F(1, 9), F(1, 9)]),
    ('grandfather and brother', ['grandfather', 'brother'], [F(1, 2), F(1, 2)], [F(1, 2), F(1, 2)]),
)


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


def great_grandson():
    return doc([('L', 'son', 'alive'), ('S', 'son', 'died_before_or_with'),
                ('GS', 'son_of_son', 'died_before_or_with'), ('GG', 'son_of_son_of_son', 'alive')],
               ['L', 'GG'], [('parent_of', 'S', 'GS'), ('parent_of', 'GS', 'GG')])


def reversed_document(document):
    document['persons'] = list(reversed(document['persons']))
    document['edges'] = list(reversed(document['edges']))
    document['estates'][0]['heirs'] = list(reversed(document['estates'][0]['heirs']))
    return document


def timed_families():
    gift = son_line_with(amount=3600000, gifts=[('G', 360000)])
    competing = son_line_with(amount=3600000, bequests=[('G', 2000000)])
    return [
        ('son line', son_line()), ('daughter line', daughter_line(amount=3600000)), ('both lines', both_lines()),
        ('no living son', no_living_son()), ('daughters son heir', daughters_son_is_heir()),
        ('great grandson', great_grandson()), ('gift offset', gift), ('competing', competing),
    ]


def presented_family(document, locale):
    """Present a family from the real file as the preview serves it (names are not sent)."""
    resolved = c.resolve_basis(PIN, {('dz', '2005-06-22'): 'maliki'})
    document = filled(document, DZ)
    out = p.outcome(answer_all(c.parse_family(document), DZ), resolved, DZ)
    name, version_label = country_label('dz', '2005-06-22', locale)
    return p.present(out, resolved, locale, None, country={
        'name': name, 'version_label': version_label, 'beta': True, 'citations': load_data()['citations']})


class FileTests(SimpleTestCase):
    def test_path_id_and_version_agree(self):
        data = load_data()
        self.assertEqual((VERSION_PATH.parent.name, VERSION_PATH.stem), (data['id'], data['version']))
        self.assertEqual((data['schema_version'], data['id'], data['version'], data['default_school'],
                          data['default_currency']), (1, 'dz', '2005-06-22', 'maliki', 'DZD'))

    def test_the_exact_rules_settings_and_beta(self):
        data = load_data()
        self.assertEqual(data['settings'], {'applies_from': LAW_DATE})
        self.assertEqual(data['rules'], {
            'grandfather_with_siblings': 'shares', 'akdariyya': True, 'mushtaraka': True,
            'father_blocks_his_mother': True, 'malikiyya_disputed': True,
            'spouse_radd': 'last', 'radd_position': 'radd', 'distant_kin': 'first_class_equal',
            'bequest_method': 'two_pass', 'bequest_lines': 'sons_and_daughters', 'bequest_son_line_depth': 'unlimited',
            'bequest_daughter_line_depth': 1, 'bequest_ancestor_blocking': 'own_descendants',
            'bequest_excluded_if_heir': 'refused_if_no_share', 'bequest_cap': 'one_third',
            'bequest_split': 'male_double', 'bequest_offsets': 'credit_own_and_top_up',
            'bequest_competing': 'obligatory_first', INHERITED_KEY: 'at_least_share'})
        for key, value in data['rules'].items():
            self.assertEqual(DZ.rules[key], value)
        self.assertEqual(dict(DZ.settings), {'sect': 'not_asked', 'pregnancy': 'refused', 'killing': 'refused',
                                             'mixed_religion': 'refused', 'unknown_death_order': 'refused',
                                             'no_heirs': 'refused', 'applies_from': LAW_DATE})
        self.assertIsNone(data['reviewed_by'])
        self.assertIsNone(data['reviewed_on'])
        with open(VERSION_PATH, 'rb') as handle:
            parsed = tomllib.load(handle)
        self.assertNotIn('reviewed_by', parsed)
        self.assertNotIn('reviewed_on', parsed)
        self.assertEqual(DZ.school, 'maliki')
        self.assertIsNotNone(DZ.bequest)
        self.assertIs(type(data['rules']['bequest_daughter_line_depth']), int)

    def test_only_the_radd_and_distant_kin_rules_differ_from_maliki_among_the_core_rules(self):
        maliki = school_rule_set('maliki').rules
        differing = {key for key in maliki if maliki[key] != DZ.rules[key]}
        self.assertEqual(differing, DIFFERING)

    def test_citations(self):
        citations = load_data()['citations']
        for key, article in ARTICLES.items():
            self.assertEqual(citations[key], {'statute_id': STATUTE, 'article': article, 'checked_on': CITED_ON}, key)
        self.assertEqual(citations['malikiyya_disputed'], {'gap_school': 'maliki'})
        self.assertEqual(set(citations), set(ARTICLES) | {'malikiyya_disputed'})
        self.assertEqual(set(load_data()['rules']) - set(citations), set())
        self.assertEqual(registry.citation_problems(load_data()), [])
        self.assertEqual(i18n.term(f'statute.{STATUTE}', 'ar'), 'قانون الأسرة الجزائري (القانون رقم 84-11 المعدل سنة 2005)')
        self.assertEqual(i18n.term(f'statute.{STATUTE}', 'en'), 'Algerian Family Code (Law 84-11, as amended in 2005)')
        self.assertEqual(i18n.term(f'statute.{STATUTE}', 'fr'),
                         'Code de la famille algérien (loi n° 84-11, modifiée en 2005)')

    def test_the_notice_is_the_decided_wording_and_pending_in_every_locale(self):
        self.assertEqual(i18n.term('preset.dz.notice', 'en'),
                         "Family Code of 1984 (Law 84-11, as amended in 2005), for deaths on or after 14 June 1984; where it is silent, Islamic Sharia applies, and this app follows the Maliki School. A daughter's children can inherit by substitution (tanzil), as a son's children do. Wills to other people are not included in these shares.")
        self.assertEqual(i18n.term('preset.dz.notice', 'ar'),
                         'قانون الأسرة لسنة 1984 (القانون رقم 84-11 المعدل سنة 2005)، للوفيات الواقعة اعتبارًا من 14 جوان 1984؛ وفيما لا نص فيه تطبق أحكام الشريعة الإسلامية، ويتبع التطبيق فيه المذهب المالكي. ويشمل التنزيل أولاد البنت كما يشمل أولاد الابن. ولا تشمل هذه الأنصبة الوصايا لأشخاص آخرين.')
        for locale in ALL_LOCALES:
            with self.subTest(locale=locale):
                entry = i18n.catalog(locale).terms['preset.dz.notice']
                self.assertEqual(entry.review, 'pending')
                self.assertIn('1984', entry.text)
                self.assertIn('14', entry.text)

    def test_the_checklist_is_registered_with_every_owner_check_and_no_open_blocker(self):
        with open(CHECKLIST_PATH, 'rb') as handle:
            checklist = tomllib.load(handle)
        self.assertIs(checklist['registered'], True)
        expected = {key: 'gap_fallback' if 'gap_school' in citation else 'approved'
                    for key, citation in load_data()['citations'].items()}
        expected |= dict.fromkeys(REQUIRED_TOPICS, 'approved')
        checks = checklist['checks']
        self.assertEqual(len(checks), 32)
        self.assertEqual([c['key'] for c in checks], list(expected))
        self.assertEqual({c['key']: c['outcome'] for c in checks}, expected)
        for check in checks:
            self.assertEqual((check['evidence'], check['checked_by'], check['checked_on']),
                             ('official', 'owner', datetime.date(2026, 12, 30)), check['key'])
        blockers = checklist['blockers']
        self.assertEqual([b['id'] for b in blockers], list(BLOCKERS))
        self.assertEqual([b['id'] for b in blockers if b['status'] != 'closed'], [])
        for blocker in blockers:
            gazette = blocker['id'] == GAZETTE_BLOCKER
            self.assertTrue(blocker['note'], blocker['id'])
            self.assertEqual(blocker['resolved_on'], datetime.date(2026, 12, 30 if gazette else 24), blocker['id'])
            self.assertTrue(blocker['source'], blocker['id'])
            self.assertIn('statute_id', load_data()['citations'][blocker['citation']], blocker['id'])
            if gazette:
                self.assertIn('read by the owner on 2026-12-30', blocker['source'])
                self.assertIn('read the gazet today', blocker['note'])
        self.assertEqual(checklist['recheck_by'], '2027-06')
        self.assertTrue(checklist['recheck_trigger'])

    def test_the_comments_record_the_date_the_reading_and_the_rollback_warning(self):
        text = VERSION_PATH.read_text(encoding='utf-8')
        for fragment in ('84-11', '2005-06-22', 'Law 05-09', 'not an owner check', 'art. 224', '14 June',
                         'decision 932349', 'art. 222', 'naming no School', 'stays unregistered', '2026-12-24'):
            self.assertIn(fragment, text)
        checklist = CHECKLIST_PATH.read_text(encoding='utf-8')
        for fragment in ('read the gazet today', 'Still open', 'Rollback', 'b2092ca5', '#153', INHERITED):
            self.assertIn(fragment, checklist)


class RuleRowTests(SimpleTestCase):
    def test_known_answers(self):
        for name, rels, expected, _maliki in ROWS:
            with self.subTest(row=name):
                result = solved(DZ, rels)
                self.assertEqual(result.status, 'calculated')
                self.assertEqual(by_person(result), expected)
                self.assertEqual(sum(by_person(result)) + result.unallocated, 1)
                self.assertEqual(result.unallocated, 0)

    def test_maliki_comparisons(self):
        for name, rels, _expected, maliki in ROWS:
            with self.subTest(row=name):
                result = solved(MALIKI, rels)
                if maliki is None:
                    self.assertEqual((result.status, result.refusal), ('refused', 'distant_kin_unsupported'))
                else:
                    self.assertEqual(by_person(result), maliki)
                    self.assertEqual(sum(by_person(result)) + result.unallocated, 1)

    def test_entry_order_does_not_change_a_relationships_share(self):
        for name, rels, expected, _maliki in ROWS:
            with self.subTest(row=name):
                self.assertEqual(by_person(solved(DZ, list(reversed(rels)))), list(reversed(expected)))

    def test_reversed_order_keeps_statuses_and_rules(self):
        def key(a):
            return (a.blocked_by, a.rule, a.condition, a.option, a.kind, a.school_rule)
        for name, rels, *_ in ROWS:
            with self.subTest(row=name):
                forward = solved(DZ, rels)
                backward = solved(DZ, list(reversed(rels)))
                self.assertEqual([key(a) for a in forward.allocations],
                                 list(reversed([key(a) for a in backward.allocations])))

    def test_class_1_blocks_classes_2_and_4_in_both_orders(self):
        rels = ['son_of_daughter', 'maternal_grandfather', 'paternal_aunt']
        for order in (rels, rels[::-1]):
            with self.subTest(order=order):
                allocations = solved(DZ, order).allocations
                for rel in ('maternal_grandfather', 'paternal_aunt'):
                    self.assertEqual(allocations[order.index(rel)].blocked_by, 'nearer_distant_kin', rel)

    def test_radd_excludes_the_spouse_beside_a_fixed_heir_and_is_tagged_radd(self):
        for rels in (['wife', 'daughter'], ['wife', 'mother']):
            with self.subTest(rels=rels):
                result = solved(DZ, rels)
                wife, heir = result.allocations
                self.assertEqual(wife.school_rule, None)
                self.assertEqual(heir.school_rule, 'radd')
                maliki = solved(MALIKI, rels)
                self.assertEqual(maliki.allocations[1].school_rule, 'radd_later_scholars')
                self.assertEqual(by_person(maliki), by_person(result))

    def test_a_lone_daughter_takes_everything_by_radd(self):
        result = solved(DZ, ['daughter'])
        self.assertEqual((by_person(result), result.allocations[0].school_rule), ([F(1)], 'radd'))
        maliki = solved(MALIKI, ['daughter'])
        self.assertEqual((by_person(maliki), maliki.allocations[0].school_rule), ([F(1)], 'radd_later_scholars'))

    def test_only_other_distant_kin_is_refused(self):
        for rels in (['husband', 'paternal_aunt'], ['wife', 'paternal_aunt'], ['paternal_aunt']):
            with self.subTest(rels=rels):
                result = solved(DZ, rels)
                self.assertEqual((result.status, result.refusal, result.allocations),
                                 ('refused', 'distant_kin_unsupported', ()))

    def test_malikiyya_is_refused(self):
        result = solved(DZ, ['husband', 'mother', 'grandfather', 'paternal_brother', 'maternal_brother',
                             'maternal_brother'])
        self.assertEqual((result.status, result.refusal, result.allocations),
                         ('refused', 'malikiyya_disputed', ()))

    def test_a_sole_spouse_shares_with_distant_kin(self):
        result = solved(DZ, ['husband', 'son_of_daughter'])
        husband, kin = result.allocations
        self.assertEqual((husband.share, kin.share), (F(1, 2), F(1, 2)))
        self.assertEqual((kin.rule, kin.condition), ('distant_kin_ranked', 'distant_class_1'))
        self.assertEqual(used_keys(kin, 'son_of_daughter'), ['distant_kin'])

    def test_a_wife_alone_takes_everything_where_maliki_leaves_the_rest_to_the_treasury(self):
        result = solved(DZ, ['wife'])
        self.assertEqual((by_person(result), result.unallocated), ([F(1)], F(0)))
        self.assertEqual(result.allocations[0].school_rule, 'radd')
        maliki = solved(MALIKI, ['wife'])
        self.assertEqual((by_person(maliki), maliki.unallocated), ([F(1, 4)], F(3, 4)))
        husband = solved(DZ, ['husband'])
        self.assertEqual((by_person(husband), husband.unallocated, husband.allocations[0].school_rule),
                         ([F(1)], F(0), 'radd'))
        self.assertEqual(solved(MALIKI, ['husband']).unallocated, F(1, 2))

    def test_a_wife_with_a_daughters_son_differs_from_the_treasury_outcome(self):
        result = solved(DZ, ['wife', 'son_of_daughter'])
        self.assertEqual((by_person(result), result.unallocated), ([F(1, 4), F(3, 4)], F(0)))
        refused = solved(MALIKI, ['wife', 'son_of_daughter'])
        self.assertEqual((refused.status, refused.refusal), ('refused', 'distant_kin_unsupported'))

    def test_no_heir_at_all_is_refused_under_the_preset(self):
        refused = solved(DZ, [])
        self.assertEqual((refused.status, refused.refusal, refused.allocations), ('refused', 'no_heirs_unsupported', ()))

    def test_the_single_status_before_or_with_opens_tanzil(self):
        document = daughter_line(amount=3600000)
        self.assertEqual({p['status'] for p in document['persons'] if p['id'] == 'D'}, {'died_before_or_with'})
        result = run(document)
        self.assertEqual(result.status, 'calculated')
        self.assertEqual(person_shares(result), {'L': F(2, 3), 'B': F(2, 9), 'Bd': F(1, 9)})

    def test_the_first_class_of_distant_kin_is_ranked(self):
        rels = ['son_of_daughter', 'daughter_of_daughter']
        for allocation, rel in zip(solved(DZ, rels).allocations, rels, strict=True):
            self.assertEqual((allocation.rule, allocation.condition), ('distant_kin_ranked', 'distant_class_1'))
            self.assertEqual(used_keys(allocation, rel), ['distant_kin'])

    def test_akdariyya_regression(self):
        rels = ['husband', 'mother', 'grandfather', 'sister']
        self.assertEqual(by_person(solved(DZ, rels)), by_person(solved(MALIKI, rels)))
        self.assertTrue(DZ.rules['akdariyya'])

    def test_mushtaraka_regression(self):
        rels = next(row[1] for row in ROWS if row[0] == 'mushtaraka')
        result = solved(DZ, rels)
        self.assertEqual([a.school_rule for a in result.allocations[2:]], ['mushtaraka'] * 3)
        self.assertEqual([a.school_rule for a in solved(MALIKI, rels).allocations[2:]], ['mushtaraka'] * 3)

    def test_refused_facts(self):
        for question in QUESTIONS:
            with self.subTest(question=question):
                refused = calculate(answer_all(family(['wife', 'son']), DZ, **{question: True}), DZ)
                reason = 'death_before_law_unsupported' if question == 'died_before_law' else f'{question}_unsupported'
                self.assertEqual((refused.status, refused.refusal, refused.allocations), ('refused', reason, ()))

    def test_facts_are_required_before_any_number(self):
        fam = family(['wife', 'son'])
        self.assertEqual([f.question for f in fact_questions(fam, DZ)], list(QUESTIONS))
        result = calculate(fam, DZ)
        self.assertEqual((result.status, result.refusal, result.allocations), ('refused', 'facts_required', ()))
        self.assertTrue(required_facts(fam, DZ))


class BequestRowTests(SimpleTestCase):
    """Each bequest row runs on the real Algeria file."""

    def test_the_sons_line_is_capped_and_split_two_to_one(self):
        result = run(son_line_with(amount=3600000))
        self.assertEqual(person_shares(result), {'W': F(1, 12), 'L': F(7, 12), 'G': F(2, 9), 'Gd': F(1, 9)})
        self.assertEqual(sum(person_shares(result).values()) + result.unallocated, 1)
        branch, = proof_of(son_line())['obligatory_bequest']['branches']
        self.assertEqual((branch['root'], branch['line'], branch['hypothetical'], branch['capped']),
                         ('S', 'son', {'numerator': 7, 'denominator': 16}, {'numerator': 1, 'denominator': 3}))
        maliki = run(son_line(), MALIKI)
        self.assertEqual(person_shares(maliki), {'W': F(1, 8), 'L': F(7, 8), 'G': F(0), 'Gd': F(0)})
        self.assertEqual({a.person: a.blocked_by for a in maliki.allocations if a.person in ('G', 'Gd')},
                         {'G': 'son', 'Gd': 'son'})
        self.assertNotIn('bequest', [a.kind for a in maliki.allocations])

    def test_the_daughters_line_gets_a_bequest(self):
        result = run(daughter_line(amount=3600000))
        self.assertEqual(result.status, 'calculated')
        self.assertEqual(person_shares(result), {'L': F(2, 3), 'B': F(2, 9), 'Bd': F(1, 9)})
        self.assertEqual(sum(person_shares(result).values()) + result.unallocated, 1)
        branch, = proof_of(daughter_line())['obligatory_bequest']['branches']
        self.assertEqual((branch['root'], branch['line'], branch['capped']),
                         ('D', 'daughter', {'numerator': 1, 'denominator': 3}))
        self.assertEqual([a.kind for a in result.allocations].count('bequest'), 2)
        maliki = run(daughter_line(), MALIKI)
        self.assertEqual(person_shares(maliki), {'L': F(1), 'B': F(0), 'Bd': F(0)})
        self.assertEqual({a.person: a.blocked_by for a in maliki.allocations if a.person != 'L'},
                         {'B': 'heirs', 'Bd': 'heirs'})

    def test_a_great_grandson_inherits_through_the_unlimited_sons_line(self):
        document = great_grandson()
        result = run(document)
        self.assertEqual(result.status, 'calculated')
        self.assertEqual(person_shares(result), {'L': F(2, 3), 'GG': F(1, 3)})
        self.assertEqual(sum(person_shares(result).values()) + result.unallocated, 1)
        maliki = run(document, MALIKI)
        self.assertEqual(person_shares(maliki), {'L': F(1), 'GG': F(0)})
        self.assertEqual({a.person: a.blocked_by for a in maliki.allocations}['GG'], 'son')

    def test_both_lines_share_one_cap(self):
        result = run(both_lines())
        self.assertEqual(person_shares(result), {'L': F(2, 3), 'G': F(2, 9), 'B': F(1, 9)})
        self.assertEqual(sum(person_shares(result).values()) + result.unallocated, 1)
        self.assertEqual(person_shares(run(reversed_document(both_lines()))), person_shares(result))
        branches = {b['root']: b for b in proof_of(both_lines())['obligatory_bequest']['branches']}
        self.assertEqual({r: (b['line'], b['hypothetical']) for r, b in branches.items()},
                         {'S': ('son', {'numerator': 2, 'denominator': 5}),
                          'D': ('daughter', {'numerator': 1, 'denominator': 5})})
        self.assertEqual(proof_of(both_lines())['obligatory_bequest']['bequest'], {'numerator': 1, 'denominator': 3})
        self.assertEqual(person_shares(run(both_lines(), MALIKI)), {'L': F(1), 'G': F(0), 'B': F(0)})

    def test_both_lines_on_a_reversed_entry_order(self):
        self.assertEqual(person_shares(run(reversed_document(both_lines()))), {'L': F(2, 3), 'G': F(2, 9), 'B': F(1, 9)})

    def test_grandchildren_who_already_inherit_get_no_bequest(self):
        result = run(no_living_son())
        self.assertEqual(person_shares(result), {'W': F(1, 8), 'F': F(1, 6), 'M': F(1, 6), 'G': F(13, 36),
                                                 'Gd': F(13, 72)})
        self.assertEqual(sum(person_shares(result).values()) + result.unallocated, 1)
        self.assertNotIn('bequest', [a.kind for a in result.allocations])
        self.assertEqual(proof_of(no_living_son())['obligatory_bequest']['excluded'],
                         [{'person': 'G', 'branch': 'S', 'reason': 'heir'},
                          {'person': 'Gd', 'branch': 'S', 'reason': 'heir'}])
        self.assertEqual(person_shares(run(no_living_son(), MALIKI)), person_shares(result))

    def test_a_daughters_son_who_already_inherits_gets_no_bequest(self):
        result = run(daughters_son_is_heir())
        self.assertEqual(person_shares(result), {'W': F(1, 4), 'B': F(3, 4)})
        self.assertEqual(sum(person_shares(result).values()) + result.unallocated, 1)
        self.assertNotIn('bequest', [a.kind for a in result.allocations])
        self.assertEqual(proof_of(daughters_son_is_heir())['obligatory_bequest']['excluded'],
                         [{'person': 'B', 'branch': 'D', 'reason': 'heir'}])
        refused = run(daughters_son_is_heir(), MALIKI)
        self.assertEqual((refused.status, refused.refusal), ('refused', 'distant_kin_unsupported'))

    def test_a_grandchild_heir_left_with_nothing_is_refused(self):
        document = doc([('H', 'husband', 'alive'), ('F', 'father', 'alive'), ('M', 'mother', 'alive'),
                        ('A', 'daughter', 'alive'), ('B', 'daughter', 'alive'), ('S', 'son', 'died_before_or_with'),
                        ('G', 'son_of_son', 'alive')], ['H', 'F', 'M', 'A', 'B', 'G'], [('parent_of', 'S', 'G')])
        result = run(document)
        self.assertEqual((result.status, result.refusal, result.allocations),
                         ('refused', 'heir_without_share_unsupported', ()))

    def test_a_granddaughter_shut_out_by_two_daughters_is_not_an_heir_and_takes(self):
        document = doc([('F', 'father', 'alive'), ('M', 'mother', 'alive'), ('A', 'daughter', 'alive'),
                        ('B', 'daughter', 'alive'), ('S', 'son', 'died_before_or_with'),
                        ('G', 'daughter_of_son', 'alive')], ['F', 'M', 'A', 'B', 'G'], [('parent_of', 'S', 'G')])
        self.assertEqual(person_shares(run(document)),
                         {'F': F(1, 9), 'M': F(1, 9), 'A': F(2, 9), 'B': F(2, 9), 'G': F(1, 3)})

    def test_a_gift_of_a_tenth_to_the_grandson(self):
        document = sons_family(amount=1000, gifts=[('G1', 100)])
        self.assertEqual(person_shares(run(document)),
                         {'S1': F(17, 60), 'S2': F(17, 60), 'S3': F(17, 60), 'G1': F(3, 20)})

    def test_a_gift_to_the_dead_father_is_neither_asked_nor_deducted(self):
        asked = {(f.kind, f.person) for f in offset_questions(c.parse_family(sons_family()), DZ)}
        self.assertEqual(asked, {('gift', 'G1'), ('bequest', 'G1')})
        self.assertEqual(person_shares(run(sons_family(amount=1000))), dict.fromkeys(('S1', 'S2', 'S3', 'G1'), F(1, 4)))
        # the engine takes no gift to the dead father at all, so none can be deducted
        self.assertEqual(run(sons_family(amount=1000, gifts=[('D1', 100)])).refusal, 'invalid_family')

    def test_the_published_example_with_parents_and_one_dead_son(self):
        # review sheet item 12, the journal article (its figure for the son is a misprint)
        document = doc([('F', 'father', 'alive'), ('M', 'mother', 'alive'), ('L', 'son', 'alive'),
                        ('A', 'daughter', 'alive'), ('B', 'daughter', 'alive'), ('S', 'son', 'died_before_or_with'),
                        ('G', 'son_of_son', 'alive')], ['F', 'M', 'L', 'A', 'B', 'G'], [('parent_of', 'S', 'G')])
        self.assertEqual(person_shares(run(document)),
                         {person: F(part, 17280) for person, part in
                          (('F', 2240), ('M', 2240), ('L', 4480), ('A', 2240), ('B', 2240), ('G', 3840))})

    def test_the_published_example_with_three_dead_sons(self):
        # review sheet item 12, al-Ouartilani, reading A (by branch)
        document = doc([('L', 'son', 'alive'), ('A', 'daughter', 'alive'), ('B', 'daughter', 'alive'),
                        ('S1', 'son', 'died_before_or_with'), ('S2', 'son', 'died_before_or_with'),
                        ('S3', 'son', 'died_before_or_with'), ('G1', 'son_of_son', 'alive'),
                        ('G2', 'son_of_son', 'alive'), ('G3', 'son_of_son', 'alive'),
                        ('H', 'daughter_of_son', 'alive')], ['L', 'A', 'B', 'G1', 'G2', 'G3', 'H'],
                       [('parent_of', 'S1', 'G1'), ('parent_of', 'S2', 'G2'), ('parent_of', 'S2', 'G3'),
                        ('parent_of', 'S3', 'H')])
        self.assertEqual(person_shares(run(document)),
                         {person: F(part, 18) for person, part in
                          (('L', 6), ('A', 3), ('B', 3), ('G1', 2), ('G2', 1), ('G3', 1), ('H', 2))})

    def test_a_gift_credits_the_recipient_and_the_top_up_pays_the_rest(self):
        document = son_line_with(amount=3600000, gifts=[('G', 360000)])
        result = run(document)
        # G is owed 8,000.00 of 36,000.00 and was given 3,600.00: 4,400.00 is topped up
        self.assertEqual(person_shares(result)['G'], F(4400, 36000))
        self.assertEqual(person_shares(result)['Gd'], F(1, 9))
        # Only 11/90 + 1/9 leaves the estate, so W takes 1/8 of 23/30 and L takes the other 7/8.
        self.assertEqual(person_shares(result)['W'], F(23, 240))
        self.assertEqual(person_shares(result)['L'], F(161, 240))
        self.assertEqual(sum(person_shares(result).values()) + result.unallocated, 1)
        row = next(r for r in proof_of(document)['obligatory_bequest']['beneficiaries'] if r['person'] == 'G')
        self.assertEqual((row['credit'], row['top_up']),
                         ({'numerator': 1, 'denominator': 10}, {'numerator': 11, 'denominator': 90}))

    def test_a_voluntary_bequest_over_the_third_is_abated_after_the_obligatory_one(self):
        document = son_line_with(amount=3600000, bequests=[('G', 2000000)])
        result = run(document)
        self.assertEqual((person_shares(result)['G'], person_shares(result)['Gd']), (F(2, 9), F(1, 9)))
        self.assertEqual(sum(person_shares(result).values()) + result.unallocated, 1)
        self.assertEqual(proof_of(document)['obligatory_bequest']['bequest'], {'numerator': 1, 'denominator': 3})
        self.assertEqual(DZ.rules['bequest_competing'], 'obligatory_first')

    def test_unknown_offsets_refuse_with_no_numbers(self):
        result = run(son_line_with(amount=3600000), fill=False)
        self.assertEqual((result.status, result.refusal, result.allocations, result.unallocated),
                         ('refused', 'facts_required', (), None))

    def test_refused_facts_on_the_son_line(self):
        result = calculate(answer_all(c.parse_family(filled(son_line(), DZ)), DZ, killing=True), DZ)
        self.assertEqual((result.status, result.refusal, result.allocations), ('refused', 'killing_unsupported', ()))

    def test_every_matrix_family_is_under_the_engine_budget(self):
        families = [(name, c.parse_family(filled(document, DZ))) for name, document in timed_families()]
        families += [(name, family(rels)) for name, rels, *_ in ROWS]
        for name, fam in families:
            with self.subTest(row=name):
                fam = answer_all(fam, DZ)
                started = time.perf_counter()
                calculate(fam, DZ)
                self.assertLess((time.perf_counter() - started) * 1000, 200)


class CitationTests(SimpleTestCase):
    def sources(self, locale, rels, index):
        result = solved(DZ, rels)
        return sources_of(locale, result.allocations[index], rels[index], load_data()['citations'], 'maliki')

    def statute(self, locale, article):
        return i18n.term('citation.statute', locale).format(
            statute=i18n.term(f'statute.{STATUTE}', locale), article=article)

    def test_deciding_rules_cite_their_article_in_every_locale(self):
        akdariyya = ['husband', 'mother', 'grandfather', 'sister']
        cases = ((['wife'], 0, ('167',)), (['wife', 'daughter'], 1, ('167',)), (['daughter'], 0, ('167',)),
                 (['husband', 'son_of_daughter'], 1, ('167, 168, 180',)),
                 (['son_of_daughter', 'daughter_of_daughter'], 0, ('167, 168, 180',)),
                 (akdariyya, 2, ('158', '175')),
                 (['husband', 'mother', 'maternal_brother', 'maternal_brother', 'brother'], 4, ('176',)),
                 (['father', 'paternal_grandmother'], 1, ('161',)))
        for rels, index, articles in cases:
            texts = set()
            for locale in LOCALES:
                with self.subTest(locale=locale, rels=rels, heir=index):
                    found = self.sources(locale, rels, index)
                    self.assertEqual([(s['kind'], s['text']) for s in found],
                                     [('statute', self.statute(locale, article)) for article in articles])
                    texts.add(found[0]['text'])
            self.assertEqual(len(texts), 3)

    def test_a_distant_relatives_source_has_no_english_words_in_any_locale(self):
        for key, citation in load_data()['citations'].items():
            if 'article' in citation:
                self.assertRegex(citation['article'], r'^\d+(, \d+)*$', key)
        cases = ((['son_of_daughter', 'daughter_of_daughter'], 0),
                 (['son_of_daughter', 'maternal_grandfather', 'paternal_aunt'], 2))
        for rels, index in cases:
            for locale in ALL_LOCALES:
                with self.subTest(locale=locale, heir=rels[index]):
                    found = self.sources(locale, rels, index)
                    self.assertEqual([s['text'] for s in found], [self.statute(locale, '167, 168, 180')])
                    if locale != 'en':
                        self.assertNotRegex(found[0]['text'],
                                            r'(?i)\b(and|articles|family|law|amended|sharia)\b')

    def test_an_heir_no_rule_decided_gets_the_maliki_gap_text_with_art_222(self):
        for locale in LOCALES:
            with self.subTest(locale=locale):
                gap = i18n.term('citation.gap_school', locale).format(school=i18n.term('school.maliki', locale))
                context = i18n.term('citation.gap_provision_sharia', locale).format(
                    statute=i18n.term(f'statute.{STATUTE}', locale), article='222',
                    school=i18n.term('school.maliki', locale))
                found = self.sources(locale, ['wife', 'daughter'], 0)
                self.assertEqual([(s['kind'], s['text'], s['context']) for s in found], [('gap', gap, context)])

    def test_the_bequest_sources_read_arts_169_to_172_in_every_locale(self):
        keys = {'bequest_lines': '169', 'bequest_method': '170', 'bequest_cap': '170', 'bequest_split': '172',
                'bequest_offsets': '171', 'bequest_competing': '169, 170'}
        for locale in LOCALES:
            with self.subTest(locale=locale):
                block = presented_family(daughter_line(amount=3600000), locale).bequest
                self.assertEqual({s['key']: s['text'] for s in block['sources']},
                                 {key: self.statute(locale, article) for key, article in keys.items()})
                self.assertTrue(block['steps'])
                allowed = {self.statute(locale, article) for article in ('169', '170', '171', '172', '169, 170')}
                for step in block['steps']:
                    self.assertTrue(step['sources'], step['key'])
                    self.assertLessEqual({s['text'] for s in step['sources']}, allowed)
                cited = {s['text'] for step in block['steps'] for s in step['sources']}
                self.assertIn(self.statute(locale, '169'), cited | {s['text'] for s in block['sources']})
                self.assertIn(self.statute(locale, '170'), cited)
        self.assertEqual(self.statute('en', '169'), 'Algerian Family Code (Law 84-11, as amended in 2005), art. 169')

    def test_excluded_heirs_cite_art_171_in_every_locale(self):
        for locale in LOCALES:
            with self.subTest(locale=locale):
                block = presented_family(daughters_son_is_heir(), locale).bequest
                excluded = [s for s in block['steps'] if s['key'] == 'excluded_heirs']
                self.assertEqual(len(excluded), 1)
                self.assertEqual([(s['key'], s['kind'], s['text']) for s in excluded[0]['sources']],
                                 [('bequest_excluded_if_heir', 'statute', self.statute(locale, '171'))])


class GateTests(SimpleTestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)

    def registry_with(self, checklist):
        folder = self.root / 'dz'
        folder.mkdir()
        shutil.copy(VERSION_PATH, folder / '2005-06-22.toml')
        (folder / '2005-06-22.checklist.toml').write_text(checklist, encoding='utf-8')
        return Registry(self.root)

    def test_the_repo_lists_only_the_corrected_version_as_beta_and_has_no_problems(self):
        production = Registry(ROOT)
        today = datetime.date.today()
        self.assertEqual(production.problems_on(today), ())
        self.assertEqual([(choice.version, choice.beta) for choice in production.choices(today) if choice.id == 'dz'],
                         [('2005-06-22', True)])
        with self.assertRaises(ContractError) as caught:
            production.resolve('dz', '2005-02-27', today)
        self.assertEqual(caught.exception.code, 'preset_unavailable')
        with open(OLD_CHECKLIST_PATH, 'rb') as handle:
            self.assertIs(tomllib.load(handle)['registered'], False)

    def test_the_real_checklist_without_its_checks_is_refused_and_names_each_one(self):
        text = CHECKLIST_PATH.read_text(encoding='utf-8')
        built = self.registry_with('registered = true\n' + text[text.index('[[blockers]]'):])
        self.assertEqual(built.choices(TODAY), [])
        reasons = [reason for _, reason in built.problems_on(TODAY)]
        expected = [f'{key}: no passed owner check' + (' for the gap fallback' if 'gap_school' in citation else '')
                    for key, citation in load_data()['citations'].items()]
        expected += [f'{topic}: no passed owner check' for topic in REQUIRED_TOPICS]
        self.assertEqual(len(expected), 32)
        self.assertCountEqual(reasons, [f'registered but not eligible: {why}' for why in expected])

    def test_reopening_the_gazette_blocker_is_refused_and_names_it(self):
        text = CHECKLIST_PATH.read_text(encoding='utf-8')
        closed = f'id = "{GAZETTE_BLOCKER}"\nstatus = "closed"'
        self.assertEqual(text.count(closed), 1)
        built = self.registry_with(text.replace(closed, f'id = "{GAZETTE_BLOCKER}"\nstatus = "open"'))
        self.assertEqual(built.choices(TODAY), [])
        self.assertEqual([reason for _, reason in built.problems_on(TODAY)], [
            f'registered but not eligible: blocker {GAZETTE_BLOCKER}: not closed with source, date and statute citation'])

    def test_the_real_checklist_makes_the_version_eligible_as_beta(self):
        built = self.registry_with(CHECKLIST_PATH.read_text(encoding='utf-8'))
        self.assertEqual(built.problems_on(TODAY), ())
        self.assertEqual([(choice.id, choice.version, choice.beta) for choice in built.choices(TODAY)],
                         [('dz', '2005-06-22', True)])


def passing_checklist(data=None):
    """A synthetic checklist for the temp registry only: an owner check on every key and topic, no blockers."""
    data = load_data() if data is None else data
    out = ['registered = true']
    for key, citation in data['citations'].items():
        outcome = 'gap_fallback' if 'gap_school' in citation else 'approved'
        out.append(f'[[checks]]\nkey = "{key}"\nevidence = "official"\nchecked_by = "owner"\noutcome = "{outcome}"\n'
                   f'checked_on = 2026-12-24\n')
    for topic in REQUIRED_TOPICS:
        out.append(f'[[checks]]\nkey = "{topic}"\nevidence = "official"\nchecked_by = "owner"\noutcome = "approved"\n'
                   f'checked_on = 2026-12-24\n')
    return '\n'.join(out)


def eligible_registry(test):
    """Make the default registry hold a temp copy of the real Algeria file with a synthetic passing checklist."""
    directory = tempfile.TemporaryDirectory()
    test.addCleanup(directory.cleanup)
    folder = Path(directory.name) / 'dz'
    folder.mkdir()
    shutil.copy(VERSION_PATH, folder / '2005-06-22.toml')
    (folder / '2005-06-22.checklist.toml').write_text(passing_checklist(), encoding='utf-8')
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
        self.extras = []
        self.standard = set(logging.makeLogRecord({}).__dict__)

    def emit(self, record):
        self.lines.append(record.getMessage() + ' ' + str(record.args))
        self.extras.append({k: v for k, v in record.__dict__.items() if k not in self.standard})


# a gift to the dead daughter is neither asked nor deducted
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
        self.owner = get_user_model().objects.create_user('dz-owner', password='pw-for-test-only')
        self.client.force_login(self.owner)
        self.logs = CaptureLogs()
        logging.getLogger().addHandler(self.logs)
        self.addCleanup(logging.getLogger().removeHandler, self.logs)

    def answer_facts(self, case):
        for question in QUESTIONS:
            response = self.send('patch', CASE_URL, {'case_id': case['id'], 'answer': answer_body(question)})
            self.assertEqual(response.status_code, 200, response.content)

    def daughter_case(self, estate='36000', offsets=True, inheriting=False, gift='0'):
        """Pin the daughter's line to Algeria and answer every fact no."""
        case = self.ready()
        self.assertEqual(self.deceased(case, estate=estate).status_code, 200)
        self.assertEqual(self.heir(case, 'wife' if inheriting else 'son', name=self.NAME).status_code, 201)
        self.assertEqual(self.heir(case, 'daughter').status_code, 201)
        dead = self.live()['heirs'][1]['id']
        edit = self.send('put', f'{HEIRS_URL}{dead}/', {
            'case_id': case['id'], 'relationship': 'daughter', 'status': 'died_before_or_with', 'name': 'HiddenDaughter'})
        self.assertEqual(edit.status_code, 200, edit.content)
        grandchildren = ('son_of_daughter',) if inheriting else ('son_of_daughter', 'daughter_of_daughter')
        for relationship in grandchildren:
            added = self.heir(self.live(), relationship, anchor=dead)
            self.assertEqual(added.status_code, 201, added.content)
        self.assertEqual(self.send('patch', CASE_URL, {'case_id': case['id'], 'basis': PIN}).status_code, 200)
        # after the pin: the date of death question is only answered under its own law
        self.answer_facts(case)
        if not inheriting:
            response = self.send('patch', CASE_URL, {'case_id': case['id'], 'answer': answer_body(
                INHERITED, person=dead)})
            self.assertEqual(response.status_code, 200, response.content)
        if offsets and not inheriting:
            live = self.live()
            ids = {'G': next(h['id'] for h in live['heirs'] if h['relationship'] == 'son_of_daughter'),
                   'H': next(h['id'] for h in live['heirs'] if h['relationship'] == 'daughter_of_daughter')}
            for kind, who in ASKED:
                response = self.send('patch', CASE_URL, {'case_id': case['id'], 'offset': {
                    'kind': kind, 'person': ids[who], 'amount': gift if (kind, who) == ('gift', 'G') else '0'}})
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
    def article(locale, article='169'):
        return i18n.term('citation.statute', locale).format(
            statute=i18n.term(f'statute.{STATUTE}', locale), article=article)

    def assertDaughterLine(self, body, locale):
        self.assertEqual(body['status'], 'available', body)
        presented = body['presented']
        self.assertEqual(self.by_relationship(body), {'son': (2, 3), 'son_of_daughter': (2, 9),
                                                      'daughter_of_daughter': (1, 9)})
        self.assertEqual((presented['basis']['preset_id'], presented['basis']['preset_version']),
                         ('dz', '2005-06-22'))
        self.assertIn('country_beta', [n['code'] for n in presented['notices']])
        block = presented['bequest']
        self.assertEqual((block['share']['fraction']['numerator'], block['share']['fraction']['denominator']), (1, 3))
        self.assertIn(self.article(locale), [s['text'] for s in block['sources']])
        self.assertEqual([r['kind'] for r in presented['rows']].count('bequest'), 2)
        self.assertTrue(block['steps'])
        self.assertTrue(all(step['sources'] for step in block['steps']))

    def test_the_presets_list_has_dz_with_beta_in_every_locale(self):
        for locale in i18n.published_codes():
            with self.subTest(locale=locale):
                response = self.client.get('/api/v1/presets/', secure=True, headers={'Accept-Language': locale})
                choices = response.json()['choices']
                self.assertEqual([(ch['preset_id'], ch['preset_version'], ch['beta']) for ch in choices],
                                 [('dz', '2005-06-22', True)])
                self.assertTrue(choices[0]['name'])

    def test_the_served_preview_carries_the_country_notice(self):
        case = self.daughter_case()
        for locale in ALL_LOCALES:
            with self.subTest(locale=locale):
                notices = self.preview(case, locale).json()['presented']['notices']
                self.assertEqual(notices[1], {'code': 'country_notice', 'text': i18n.term('preset.dz.notice', locale)})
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
        self.assertEqual(self.send('post', '/api/v1/saved-cases/', {'case_id': case['id'], 'name': 'DZ'}).status_code,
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
                self.assertEqual(view.json()['case']['country'], {'preset_id': 'dz', 'preset_version': '2005-06-22'})
                self.assertDaughterLine(view.json()['preview'], locale)
        row.refresh_from_db()
        self.assertEqual(row.snapshot['basis'], PIN)

    def assertReport(self, html, body, locale):
        stamp = i18n.term('basis.country_stamp', locale).format(preset_id='dz', preset_version='2005-06-22')
        self.assertIn(escape(stamp), html)
        self.assertIn('dz 2005-06-22', html)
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
        self.assertEqual(served, i18n.term('preset.dz.notice', locale))
        self.assertEqual(html.count('data-notice="country_notice"'), 1)
        self.assertIn(f'<div class="notice" data-notice="country_notice"><p>{escape(served)}</p></div>', html)

    def test_the_draft_and_shared_pdf_html_show_the_same_story(self):
        from api import sharing
        from api.models import SavedCase, ShareLink
        from reports.report import render_html
        case = self.daughter_case()
        self.send('post', '/api/v1/saved-cases/', {'case_id': case['id'], 'name': 'DZ'})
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

    def test_a_death_before_the_code_gives_no_numbers_in_any_locale(self):
        case = self.daughter_case()
        fact = self.preview(case, 'en').json()['country_facts'][0]
        self.assertEqual((fact['question'], fact['date']), ('died_before_law', LAW_DATE))
        response = self.send('patch', CASE_URL, {'case_id': case['id'], 'answer': answer_body('died_before_law', True)})
        self.assertEqual(response.status_code, 200, response.content)
        for locale in ALL_LOCALES:
            with self.subTest(locale=locale):
                body = self.preview(case, locale).json()
                self.assertEqual((body['status'], body['reason']), ('unavailable', 'death_before_law_unsupported'))
                self.assertEqual(body['presented']['rows'], [])

    def test_a_school_switch_removes_the_bequest(self):
        case = self.daughter_case()
        self.send('patch', CASE_URL, {'case_id': case['id'], 'madhab': 'maliki'})
        body = self.preview(case, 'en').json()
        self.assertEqual(body['status'], 'available', body)
        self.assertIsNone(body['presented']['bequest'])
        self.assertEqual(self.by_relationship(body)['son'], (1, 1))
        choices = body['bequest_prompt']['choices']
        self.assertIn(('dz', '2005-06-22'), [(ch['preset_id'], ch['preset_version']) for ch in choices])

    def test_maliki_does_not_offer_dz_when_the_daughters_son_already_inherits(self):
        case = self.daughter_case(inheriting=True)
        switched = self.send('patch', CASE_URL, {'case_id': case['id'], 'madhab': 'maliki'})
        self.assertEqual(switched.status_code, 200, switched.content)
        body = self.preview(case, 'en').json()
        self.assertEqual(body['reason'], 'distant_kin_unsupported')
        choices = body.get('bequest_prompt', {}).get('choices', [])
        self.assertNotIn('dz', [ch['preset_id'] for ch in choices])

    def test_logs_carry_no_names_or_answers(self):
        case = self.daughter_case(gift='1234.57')
        self.preview(case, 'en')
        self.preview(case, 'ar')
        self.assertTrue(self.logs.lines)
        text = '\n'.join(self.logs.lines)
        for private in ('Hiddenname', 'HiddenDaughter', '1234.57', '123457', *QUESTIONS, INHERITED):
            self.assertNotIn(private, text)
            for extras in self.logs.extras:
                self.assertNotIn(private, repr(extras))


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

    def test_a_dz_pinned_case_defaults_to_dzd_with_two_minor_digits(self):
        from django.contrib.auth import get_user_model
        from api import sharing
        from api.models import SavedCase, ShareLink
        from reports.report import render_html
        owner = get_user_model().objects.create_user(username='dz-currency-owner')
        self.client.force_login(owner)
        case = self.ready()
        self.assertEqual(self.send('patch', CASE_URL, {'case_id': case['id'], 'basis': PIN}).status_code, 200)
        response = self.deceased(self.live(), estate='123.45')
        self.assertEqual(response.status_code, 200, response.content)
        live = self.live()
        self.assertEqual(live['currency'], {'code': 'DZD', 'explicit': False})
        self.assertEqual(live['deceased']['estate'], '123.45')
        for relationship in ('wife', 'son'):
            self.assertEqual(self.heir(live, relationship).status_code, 201)
        for question in QUESTIONS:
            response = self.send('patch', CASE_URL, {'case_id': case['id'], 'answer': answer_body(question)})
            self.assertEqual(response.status_code, 200, response.content)
        body = self.client.get(f'/api/v1/case/preview/?case_id={case["id"]}', secure=True,
                               headers={'Accept-Language': 'en'}).json()
        self.assertEqual(body['status'], 'available', body)
        self.assertEqual(body['basis']['currency'], 'DZD')
        amounts = [row['amount'] for row in body['presented']['rows']]
        self.assertEqual({a['currency'] for a in amounts}, {'DZD'})
        self.assertEqual(sum(a['amount_minor'] for a in amounts), 12345)

        saved = self.send('post', '/api/v1/saved-cases/', {'case_id': case['id'], 'name': 'DZ'})
        self.assertEqual(saved.status_code, 201, saved.content)
        row = SavedCase.objects.get(pk=saved.json()['id'])
        self.assertEqual(row.snapshot['family']['estate']['currency'], live['currency'])
        opened = self.send('post', f'/api/v1/saved-cases/{row.pk}/open/', {})
        self.assertEqual(opened.status_code, 200, opened.content)
        reopened = opened.json()['case']
        self.assertEqual(reopened['currency'], live['currency'])

        _, token = sharing.issue(row, ShareLink.PUBLIC, owner)
        view = self.send('post', '/api/v1/shares/view/', {'token': token})
        self.assertEqual(view.status_code, 200, view.content)
        shared = view.json()['preview']
        self.assertEqual(shared['basis']['currency'], 'DZD')
        self.assertEqual({r['amount']['currency'] for r in shared['presented']['rows']}, {'DZD'})

        with patch('reports.views.render_pdf', side_effect=lambda c_, b: render_html(c_, b).encode()):
            draft = self.client.get('/api/v1/reports/draft/', {'case_id': reopened['id']}, secure=True,
                                    headers={'Accept-Language': 'en'})
        self.assertEqual(draft.status_code, 200, draft.content)
        estate = escape(p.format_money(12345, 'DZD', 'en'))
        self.assertIn(f'Estate: <bdi dir="ltr">{estate}</bdi>', draft.content.decode())


@override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=True)
class FiftyHeirBudgetTests(InterviewHelpers, TransactionTestCase):
    def test_fifty_heirs_pinned_to_dz_preview_under_a_second_at_p95(self):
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
        # Of 49 heirs, mark one daughter as predeceased, then add her son and daughter for 50 living heirs.
        for relationship in ['wife'] + ['son'] * 24 + ['daughter'] * 24:
            case = harness.write(client, case, 'POST', 'heirs/', dict(relationship=relationship))
        dead = next(h['id'] for h in case['heirs'] if h['relationship'] == 'daughter')
        case = harness.write(client, case, 'PUT', f'heirs/{dead}/', dict(
            relationship='daughter', status='died_before_or_with'))
        for relationship in ('son_of_daughter', 'daughter_of_daughter'):
            case = harness.write(client, case, 'POST', 'heirs/', dict(relationship=relationship, anchor=dead))
        self.assertEqual(len(case['heirs']), 50)
        ids = {'G': next(h['id'] for h in case['heirs'] if h['relationship'] == 'son_of_daughter'),
               'H': next(h['id'] for h in case['heirs'] if h['relationship'] == 'daughter_of_daughter')}
        case = harness.write(client, case, 'PATCH', '', {'basis': PIN})
        for question in QUESTIONS:
            case = harness.write(client, case, 'PATCH', '', {'answer': answer_body(question)})
        case = harness.write(client, case, 'PATCH', '', {'answer': answer_body(INHERITED, person=dead)})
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


def sons_family(living=3, dead=1, amount=None, gifts=()):
    """`living` sons S1.. and `dead` sons D1.. who died first, each leaving one son G1.."""
    sons = [(f'S{i}', 'son', 'alive') for i in range(1, living + 1)]
    lost = [(f'D{i}', 'son', 'died_before_or_with') for i in range(1, dead + 1)]
    grandsons = [(f'G{i}', 'son_of_son', 'alive') for i in range(1, dead + 1)]
    return doc(sons + lost + grandsons, [row[0] for row in sons + grandsons],
               [('parent_of', f'D{i}', f'G{i}') for i in range(1, dead + 1)], gifts=gifts, amount=amount)


def inherited_answers(document, rule_set=DZ, **said):
    """The parsed, offset-filled Family with every fact answered; `said` gives a dead child's answer by id, and a
    child missing from it keeps no answer."""
    fam = answer_all(c.parse_family(filled(document, rule_set)), rule_set)
    answers = tuple(Answer(a.question, a.person, said[a.person]) if a.question == INHERITED else a
                    for a in fam.answers if a.question != INHERITED or a.person in said)
    return replace(fam, answers=answers)


class AlreadyInheritedTests(SimpleTestCase):
    """Art. 172: no tanzil for a branch whose members already inherited from the dead child at least its share."""

    def asked(self, document, rule_set=DZ):
        return [f.person for f in fact_questions(c.parse_family(document), rule_set) if f.question == INHERITED]

    def shares_shown(self, document, **said):
        fam = inherited_answers(document, **said)
        return inherited_shares(fam, DZ)

    def outcome(self, document, **said):
        result = calculate(inherited_answers(document, **said), DZ)
        self.assertEqual(result.status, 'calculated', result.refusal)
        return person_shares(result)

    def test_unanswered_shows_no_shares_and_names_the_share(self):
        document = sons_family()
        self.assertEqual(self.asked(document), ['D1'])
        result = calculate(inherited_answers(document), DZ)
        self.assertEqual((result.status, result.refusal), ('refused', 'facts_required'))
        self.assertEqual(self.shares_shown(document), {'D1': F(1, 4)})

    def test_less_or_nothing_gives_the_full_tanzil(self):
        self.assertEqual(self.outcome(sons_family(), D1=False), dict.fromkeys(('S1', 'S2', 'S3', 'G1'), F(1, 4)))

    def test_at_least_the_share_excludes_the_branch_with_its_reason(self):
        self.assertEqual(self.outcome(sons_family(), D1=True),
                         {'S1': F(1, 3), 'S2': F(1, 3), 'S3': F(1, 3), 'G1': 0})
        proof = thaw(evaluate(inherited_answers(sons_family(), D1=True), DZ).proof)
        self.assertEqual(proof['obligatory_bequest']['excluded'],
                         [{'person': 'G1', 'branch': 'D1', 'reason': 'inherited'}])

    def test_the_share_is_named_before_the_cap(self):
        document = sons_family(living=1)
        self.assertEqual(self.shares_shown(document), {'D1': F(1, 2)})
        self.assertEqual(self.outcome(document, D1=False)['G1'], F(1, 3))

    def test_an_excluded_branch_does_not_size_another(self):
        document = sons_family(living=2, dead=2)
        self.assertEqual(self.shares_shown(document, D1=True, D2=False), {'D1': F(1, 4), 'D2': F(1, 3)})
        self.assertEqual(self.outcome(document, D1=True, D2=False),
                         {'S1': F(1, 3), 'S2': F(1, 3), 'G1': 0, 'G2': F(1, 3)})
        # one answered question is not enough
        result = calculate(inherited_answers(document, D1=True), DZ)
        self.assertEqual(result.refusal, 'facts_required')

    def test_every_branch_excluded(self):
        self.assertEqual(self.outcome(sons_family(living=2, dead=2), D1=True, D2=True),
                         {'S1': F(1, 2), 'S2': F(1, 2), 'G1': 0, 'G2': 0})

    def test_an_excluded_branch_is_asked_for_no_offsets(self):
        fam = inherited_answers(sons_family(living=2, dead=2), D1=True, D2=False)
        self.assertEqual({f.person for f in offset_questions(replace(fam, gifts=(), bequests=()), DZ)},
                         {'G2'})

    def test_nobody_would_take_so_nothing_is_asked(self):
        heir = doc([('D1', 'son', 'died_before_or_with'), ('G1', 'son_of_son', 'alive')], ['G1'],
                   [('parent_of', 'D1', 'G1')])
        childless = doc([('S1', 'son', 'alive'), ('D1', 'son', 'died_before_or_with')], ['S1'])
        for document in (heir, childless):
            self.assertEqual(self.asked(document), [])

    def test_a_deeper_line_is_asked_once_about_the_child(self):
        document = doc([('S1', 'son', 'alive'), ('D1', 'son', 'died_before_or_with'),
                        ('P', 'son_of_son', 'died_before_or_with'), ('GG', 'son_of_son_of_son', 'alive')],
                       ['S1', 'GG'], [('parent_of', 'D1', 'P'), ('parent_of', 'P', 'GG')])
        self.assertEqual(self.asked(document), ['D1'])
        self.assertEqual(self.outcome(document, D1=True), {'S1': 1, 'GG': 0})

    def test_a_dead_daughter_is_asked_about_in_the_same_way(self):
        document = doc([('S1', 'son', 'alive'), ('D1', 'daughter', 'died_before_or_with'),
                        ('B', 'son_of_daughter', 'alive')], ['S1', 'B'], [('parent_of', 'D1', 'B')])
        self.assertEqual(self.asked(document), ['D1'])
        self.assertEqual(self.shares_shown(document), {'D1': F(1, 3)})
        self.assertEqual(self.outcome(document, D1=False), {'S1': F(2, 3), 'B': F(1, 3)})
        self.assertEqual(self.outcome(document, D1=True), {'S1': 1, 'B': 0})

    def test_without_the_rule_nothing_is_asked(self):
        versions = [parse_preset(load_data(path)) for path in sorted(ROOT.glob('??/*.toml'))
                    if not path.name.endswith('.checklist.toml')]
        self.assertEqual([(v.preset_id, v.preset_version) for v in versions if INHERITED_KEY in v.rules],
                         [('dz', '2005-06-22')])
        versions = [v for v in versions if INHERITED_KEY not in v.rules]
        self.assertTrue({'eg', 'jo', 'ma', 'dz'} <= {v.preset_id for v in versions})
        for rule_set in versions:
            with self.subTest(preset=rule_set.preset_id, version=rule_set.preset_version):
                self.assertNotIn(INHERITED, [f.question for f in fact_questions(
                    c.parse_family(sons_family()), rule_set)])
                self.assertEqual(inherited_shares(c.parse_family(sons_family()), rule_set), {})
                # a stored "yes", left from a version with the rule, changes no result here
                fam = answer_all(c.parse_family(filled(sons_family(), rule_set)), rule_set)
                stored = replace(fam, answers=(*fam.answers, Answer(INHERITED, 'D1', True)))
                result = calculate(fam, rule_set)
                self.assertEqual(result.status, 'calculated', result.refusal)
                self.assertEqual(calculate(stored, rule_set), result)

    def registry_of(self, text, checklist):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        folder = Path(directory.name) / 'dz'
        folder.mkdir()
        (folder / '2005-06-22.toml').write_text(text, encoding='utf-8')
        (folder / '2005-06-22.checklist.toml').write_text(checklist, encoding='utf-8')
        return [str(r) for r in Registry(directory.name).problems_on(datetime.date.today())]

    def test_the_gate_refuses_a_gap_school_citation_of_the_rule(self):
        statute = f'{INHERITED_KEY} = {{ statute_id = "{STATUTE}", article = "172", checked_on = "{CITED_ON}" }}'
        text = VERSION_PATH.read_text(encoding='utf-8')
        self.assertEqual(text.count(statute), 1)
        text = text.replace(statute, f'{INHERITED_KEY} = {{ gap_school = "maliki" }}')
        reasons = self.registry_of(text, passing_checklist(tomllib.loads(text)))
        self.assertEqual(len(reasons), 1, reasons)
        self.assertIn(f'{INHERITED_KEY}: a bequest rule cannot rest on the default school', reasons[0])

    def test_the_rule_is_cited_and_owner_checked_by_the_gate(self):
        data = load_data()
        del data['citations'][INHERITED_KEY]
        self.assertEqual(registry.citation_problems(data), [f'{INHERITED_KEY}: has no citation'])
        # a checklist that checks everything but the art. 172 rule
        reasons = self.registry_of(VERSION_PATH.read_text(encoding='utf-8'), passing_checklist(data))
        self.assertEqual(len(reasons), 1, reasons)
        self.assertIn(f'{INHERITED_KEY}: no passed owner check', reasons[0])


@override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=True)
class AlreadyInheritedAppTests(InterviewHelpers, TransactionTestCase):
    def setUp(self):
        super().setUp()
        from django.contrib.auth import get_user_model
        registry._build.cache_clear()
        self.addCleanup(registry._build.cache_clear)
        eligible_registry(self)
        self.owner = get_user_model().objects.create_user('dz-inherited-owner', password='pw-for-test-only')
        self.client.force_login(self.owner)

    def patch_case(self, case, **body):
        response = self.send('patch', CASE_URL, {'case_id': case['id'], **body})
        self.assertEqual(response.status_code, 200, response.content)

    def preview(self, case, locale='en'):
        response = self.client.get(f'/api/v1/case/preview/?case_id={case["id"]}', secure=True,
                                   headers={'Accept-Language': locale})
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()

    def sons_case(self, living, dead):
        """An estate of 900, `living` sons and `dead` sons who died first, each with one son, pinned to Algeria.
        Returns the case, the dead sons' ids and their sons' ids."""
        case = self.ready()
        self.assertEqual(self.deceased(case, estate='900').status_code, 200)
        for _ in range(living + dead):
            self.assertEqual(self.heir(case, 'son').status_code, 201)
        lost = [h['id'] for h in self.live()['heirs'][living:]]
        grandsons = []
        for parent in lost:
            edit = self.send('put', f'{HEIRS_URL}{parent}/', {
                'case_id': case['id'], 'relationship': 'son', 'status': 'died_before_or_with'})
            self.assertEqual(edit.status_code, 200, edit.content)
            self.assertEqual(self.heir(self.live(), 'son_of_son', anchor=parent).status_code, 201)
            grandsons += [h['id'] for h in self.live()['heirs']
                          if h['relationship'] == 'son_of_son' and h['id'] not in grandsons]
        self.patch_case(case, basis=PIN)
        for question in QUESTIONS:
            self.patch_case(case, answer=answer_body(question))
        return case, lost, grandsons

    def offsets(self, case, *entries):
        for kind, who, amount in entries:
            self.patch_case(case, offset={'kind': kind, 'person': who, 'amount': amount})

    def answer(self, case, person, value):
        self.patch_case(case, answer={'question': INHERITED, 'person': person, 'value': value})

    def shares(self, body):
        """Each person's exact share of an available preview."""
        self.assertEqual(body['status'], 'available', body)
        return {r['person']: F(r['share']['fraction']['numerator'], r['share']['fraction']['denominator'])
                for r in body['presented']['rows']}

    @staticmethod
    def questions(body):
        return {f['person']: f for f in body['country_facts'] if f['question'] == INHERITED}

    def stored_gift(self, person):
        return next(o['amount'] for o in self.stored()['offsets'] if (o['kind'], o['person']) == ('gift', person))

    def stored_answers(self):
        return {a['person']: a['value'] for a in self.stored()['answers'] if a['question'] == INHERITED}

    def assertInheritedStep(self, presented, persons, locale):
        steps = presented['bequest']['steps']
        step = next(s for s in steps if s['key'] == 'already_inherited')
        self.assertEqual(step['persons'], persons)
        self.assertEqual(step['text'], i18n.term('bequest.step.already_inherited', locale))
        self.assertEqual([(s['key'], s['text']) for s in step['sources']], [(
            INHERITED_KEY, i18n.term('citation.statute', locale).format(
                statute=i18n.term(f'statute.{STATUTE}', locale), article='172'))])
        # a stored gift of an excluded branch: the answer must not say that none is recorded
        self.assertNotIn(i18n.term('bequest.step.offset_none', locale), [s['text'] for s in steps])

    def test_the_question_the_answers_and_the_gift_entered_first(self):
        case, (dead,), (grandson,) = self.sons_case(living=3, dead=1)
        sons = [h['id'] for h in self.live()['heirs'] if h['relationship'] == 'son' and h['id'] != dead]

        body = self.preview(case)
        self.assertEqual((body['status'], body['reason']), ('unavailable', 'facts_required'))
        question = self.questions(body)[dead]
        self.assertEqual(question, {'question': INHERITED, 'person': dead, 'options': [True, False],
                                    'value': None, 'share': {'numerator': 1, 'denominator': 4}})
        self.assertEqual([f for f in body['country_facts'] if 'share' in f], [question])

        # a gift to the dead son is not asked for, so none is stored
        before = self.stored()
        response = self.send('patch', CASE_URL, {'case_id': case['id'],
                                                 'offset': {'kind': 'gift', 'person': dead, 'amount': '100'}})
        self.assertEqual(response.status_code, 400, response.content)
        self.assertEqual(response.json()['errors'], {'person': 'invalid'})
        self.assertEqual(self.stored(), before)
        # a gift entered before the answer
        self.offsets(case, ('gift', grandson, '90'), ('bequest', grandson, '0'))

        # "No": four son lines, so the dead son's share is 1/4, inside the 1/3 cap. The gift is 90 of 900 = 1/10, so
        # the grandson's bequest is 1/4 - 1/10 = 3/20, and the three sons divide the other 17/20: 17/60 each.
        with_gift = {**dict.fromkeys(sons, F(17, 60)), grandson: F(3, 20)}
        self.answer(case, dead, False)
        self.assertEqual(self.shares(self.preview(case)), with_gift)

        # "Yes": no bequest, so the three living sons divide the whole estate.
        self.answer(case, dead, True)
        body = self.preview(case)
        self.assertEqual(self.shares(body), {**dict.fromkeys(sons, F(1, 3)), grandson: 0})
        self.assertNotIn('country_offsets', body)
        self.assertEqual(self.stored_gift(grandson), '90')
        for locale in ALL_LOCALES:
            with self.subTest(locale=locale):
                self.assertInheritedStep(self.preview(case, locale)['presented'], [grandson], locale)

        self.answer(case, dead, False)
        self.assertEqual(self.shares(self.preview(case)), with_gift)

    def test_two_dead_children_are_answered_one_by_one(self):
        case, (first, second), (g1, g2) = self.sons_case(living=2, dead=2)
        sons = [h['id'] for h in self.live()['heirs'] if h['relationship'] == 'son' and h['id'] not in (first, second)]
        self.offsets(case, ('gift', g1, '90'), ('bequest', g1, '0'), ('gift', g2, '0'), ('bequest', g2, '0'))
        self.answer(case, first, True)
        self.answer(case, second, False)
        body = self.preview(case)
        # without the first branch: two sons and the second son's line, 1/3 each
        self.assertEqual(self.shares(body), {**dict.fromkeys(sons, F(1, 3)), g1: 0, g2: F(1, 3)})
        self.assertEqual(self.questions(body)[second]['share'], {'numerator': 1, 'denominator': 3})
        self.assertEqual({(item['kind'], item['person']) for item in body['country_offsets']['items']},
                         {('gift', g2), ('bequest', g2)})
        self.assertFalse(body['country_offsets']['estate_required'])
        self.assertEqual(self.stored_gift(g1), '90')

        self.answer(case, second, True)
        body = self.preview(case)
        self.assertEqual(self.stored_answers(), {first: True, second: True})
        self.assertEqual(self.questions(body)[first]['share'], {'numerator': 1, 'denominator': 3})
        self.assertEqual(self.shares(body), {**dict.fromkeys(sons, F(1, 2)), g1: 0, g2: 0})

    def test_save_reopen_share_and_report_keep_the_answer_and_the_gift(self):
        from api import sharing
        from api.models import SavedCase, ShareLink
        from reports.report import render_html
        case, (dead,), (grandson,) = self.sons_case(living=3, dead=1)
        self.offsets(case, ('gift', grandson, '90'), ('bequest', grandson, '0'))
        self.answer(case, dead, True)
        self.assertEqual(self.send('post', '/api/v1/saved-cases/', {'case_id': case['id'], 'name': 'DZ'}).status_code,
                         201)
        row = SavedCase.objects.get()
        replaced = self.send('post', CASE_URL, {'replace': True, 'case_id': case['id']})
        self.assertIn(replaced.status_code, (200, 201), replaced.content)
        opened = self.send('post', f'/api/v1/saved-cases/{row.pk}/open/', {})
        self.assertEqual(opened.status_code, 200, opened.content)
        reopened = opened.json()['case']
        self.assertEqual(self.stored_answers(), {dead: True})
        self.assertEqual(self.stored_gift(grandson), '90')
        body = self.preview(reopened)
        self.assertEqual(self.shares(body)[grandson], 0)
        self.assertInheritedStep(body['presented'], [grandson], 'en')

        _share, token = sharing.issue(row, ShareLink.PUBLIC, self.owner)
        view = self.client.post('/api/v1/shares/view/', {'token': token}, format='json', secure=True,
                                headers={**self.csrf(self.client), 'Accept-Language': 'en'})
        self.assertEqual(view.status_code, 200, view.content)
        self.assertInheritedStep(view.json()['preview']['presented'], [grandson], 'en')

        with patch('reports.views.render_pdf', side_effect=lambda c_, b: render_html(c_, b).encode()):
            draft = self.client.get('/api/v1/reports/draft/', {'case_id': reopened['id']}, secure=True,
                                    headers={'Accept-Language': 'en'})
        self.assertEqual(draft.status_code, 200, draft.content)
        self.assertIn(escape(i18n.term('bequest.step.already_inherited', 'en')), draft.content.decode())
