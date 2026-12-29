"""Story 15.4: the Egypt preset, tested against the real version file.

Every Egypt expectation is derived from the Egypt research (Law 77/1943 arts. 10, 22, 30 and 31, Law 71/1946 arts.
76-79) and the Dar al-Ifta fatwas 8330 and 3980, checked by the owner on 2026-12-23. The art. 22 case reading is an
owner decision. The tests load `presets/eg/2017-12-31.toml` through `tomllib` and `engine.parse_preset` (or the
registry), never a hand-built copy."""
import datetime
import json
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
from engine import (calculate, contracts as c, evaluate, fact_questions, offset_questions, parse_preset, required_facts,
                    school_rule_set, thaw)
from engine.contracts import dump_presented_result
from engine.rule_set import ALL_RULE_SCHEMA, OPTIONAL_BEQUEST_SCHEMA
from engine.tests.test_bequest import doc, filled
from engine.tests.test_core import answer_all, family
from presentation.citations import sources_of, used_keys
from presentation.countries import country_label
from presets import registry
from presets.registry import REQUIRED_TOPICS, Registry

ROOT = Path(settings.BASE_DIR) / 'presets'
VERSION = '2017-12-31'
VERSION_PATH = ROOT / 'eg' / f'{VERSION}.toml'
CHECKLIST_PATH = ROOT / 'eg' / f'{VERSION}.checklist.toml'
# the first version, never registered. The locked presented-result fixture is still pinned to it.
SUPERSEDED = '1946-08-01'
SUPERSEDED_PATH = ROOT / 'eg' / f'{SUPERSEDED}.toml'
SUPERSEDED_CHECKLIST_PATH = ROOT / 'eg' / f'{SUPERSEDED}.checklist.toml'
FIXTURE_PATH = Path(settings.BASE_DIR) / 'contracts' / 'fixtures' / 'presented_result' / 'country-bequest-eg-ar.json'
PIN = {'kind': 'country', 'preset_id': 'eg', 'preset_version': VERSION}
LOCALES = ('ar', 'en', 'fr')
QUESTIONS = ('pregnancy', 'killing', 'mixed_religion', 'unknown_death_order')
TODAY = datetime.date(2026, 12, 23)
CITED_ON = '2026-12-23'
BEQUEST_KEYS = ('bequest_method', 'bequest_lines', 'bequest_son_line_depth', 'bequest_daughter_line_depth',
                'bequest_ancestor_blocking', 'bequest_excluded_if_heir', 'bequest_cap', 'bequest_split',
                'bequest_offsets', 'bequest_competing')


def load_data(path=VERSION_PATH):
    with open(path, 'rb') as handle:
        data = tomllib.load(handle)
    for key in registry.REVIEW_KEYS:
        data.setdefault(key, None)
    return data


EG = parse_preset(load_data())
SA = parse_preset(load_data(ROOT / 'sa' / '2022-06-18.toml'))
HANAFI = school_rule_set('hanafi')


def solved(rule_set, rels):
    """The result of a family with every yes/no fact answered false."""
    return calculate(answer_all(family(rels), rule_set), rule_set)


def by_person(result):
    return [a.share for a in result.allocations]


def run(document, rule_set=EG, fill=True):
    document = filled(document, rule_set) if fill else document
    return calculate(answer_all(c.parse_family(document), rule_set), rule_set)


def person_shares(result):
    return {a.person: a.share for a in result.allocations}


def proof_of(document, rule_set=EG):
    return thaw(evaluate(answer_all(c.parse_family(filled(document, rule_set)), rule_set), rule_set).proof)


# derived from the Egypt research (arts. 22, 30, 31); confirmed at the owner gate
# (name, relationships, Egypt shares, Hanafi shares, the grandfather's option)
ART_22 = (
    ('art. 22 (a) brother', ['grandfather', 'brother'], [F(1, 2), F(1, 2)], [F(1), F(0)], 'muqasama'),
    ('art. 22 (b) sister', ['grandfather', 'sister'], [F(1, 2), F(1, 2)], [F(1), F(0)], 'residue_after_shares'),
    ('art. 22 (b) two sisters', ['grandfather', 'sister', 'sister'], [F(1, 3), F(1, 3), F(1, 3)],
     [F(1), F(0), F(0)], 'residue_after_shares'),
    ('art. 22 (a) daughter', ['daughter', 'grandfather', 'sister'], [F(1, 2), F(1, 3), F(1, 6)],
     [F(1, 2), F(1, 2), F(0)], 'muqasama'),
    ('floor (a)', ['husband', 'mother', 'grandfather', 'brother', 'brother'],
     [F(1, 2), F(1, 6), F(1, 6), F(1, 12), F(1, 12)], [F(1, 2), F(1, 6), F(1, 3), F(0), F(0)], 'sixth_of_estate'),
    ('floor (b) awl', ['husband', 'mother', 'grandfather', 'sister'], [F(1, 3), F(2, 9), F(1, 9), F(1, 3)],
     [F(1, 2), F(1, 3), F(1, 6), F(0)], 'sixth_of_estate'),
    ('no mu\'adda', ['grandfather', 'brother', 'paternal_brother'], [F(1, 2), F(1, 2), F(0)],
     [F(1), F(0), F(0)], 'muqasama'),
)
# (name, relationships, Egypt shares, the class condition of the distant kin)
DISTANT = (
    ('art. 30 wife alone', ['wife'], [F(1)], None),
    ('art. 30 + class 1', ['wife', 'son_of_daughter'], [F(1, 4), F(3, 4)], 'distant_class_1'),
    ('class 1 two to one', ['son_of_daughter', 'daughter_of_daughter'], [F(2, 3), F(1, 3)], 'distant_class_1'),
    ('class order 2 over 1', ['maternal_grandfather', 'son_of_daughter'], [F(0), F(1)], 'distant_class_1'),
    ('class order 2 over 4', ['maternal_grandfather', 'paternal_aunt'], [F(1), F(0)], 'distant_class_2'),
    ('class 4 sides', ['paternal_aunt', 'maternal_uncle', 'maternal_aunt'], [F(2, 3), F(2, 9), F(1, 9)],
     'distant_class_4'),
    ('spouse + class 4', ['husband', 'paternal_aunt', 'maternal_uncle'], [F(1, 2), F(1, 3), F(1, 6)],
     'distant_class_4'),
)


def story(**kw):
    """The story family (UJ-1): a wife, a son Hassan, a daughter Mona and a son Karim who died before the deceased,
    leaving a son G and a daughter H."""
    return doc([('W', 'wife', 'alive'), ('HS', 'son', 'alive'), ('MO', 'daughter', 'alive'),
                ('K', 'son', 'died_before_or_with'), ('G', 'son_of_son', 'alive'), ('H', 'daughter_of_son', 'alive')],
               ['W', 'HS', 'MO', 'G', 'H'], [('parent_of', 'K', 'G'), ('parent_of', 'K', 'H')], **kw)


def fatwa():
    """Dar al-Ifta fatwa 8330, transcribed from the source: a wife, three sons, two daughters and a predeceased
    daughter's five sons and three daughters. There are no other heirs."""
    persons = [('W', 'wife', 'alive')] + [(f'S{i}', 'son', 'alive') for i in (1, 2, 3)]
    persons += [(f'T{i}', 'daughter', 'alive') for i in (1, 2)] + [('D', 'daughter', 'died_before_or_with')]
    persons += [(f'GS{i}', 'son_of_daughter', 'alive') for i in range(1, 6)]
    persons += [(f'GD{i}', 'daughter_of_daughter', 'alive') for i in range(1, 4)]
    heirs = [row[0] for row in persons if row[0] != 'D']
    return doc(persons, heirs, [('parent_of', 'D', row[0]) for row in persons if row[0].startswith('G')])


def timed_bequest_families():
    """The other bequest families of the matrix: branches, depth, a gift and a competing voluntary bequest."""
    return [
        ('within-branch', doc([('L', 'son', 'alive'), ('S', 'son', 'died_before_or_with'), ('X', 'son_of_son', 'alive'),
                               ('Y', 'son_of_son_of_son', 'alive')], ['L'],
                              [('parent_of', 'S', 'X'), ('parent_of', 'X', 'Y')])),
        ('separate branches', doc([('L', 'son', 'alive'), ('S', 'son', 'died_before_or_with'),
                                   ('A', 'son_of_son', 'alive'), ('D', 'daughter', 'died_before_or_with'),
                                   ('B', 'daughter_of_daughter', 'alive')], ['L'],
                                  [('parent_of', 'S', 'A'), ('parent_of', 'D', 'B')])),
        ('depth', doc([('X', 'son', 'alive'), ('S', 'son', 'died_before_or_with'),
                       ('P', 'son_of_son', 'died_before_or_with'), ('GG', 'son_of_son_of_son', 'alive')], ['X'],
                      [('parent_of', 'S', 'P'), ('parent_of', 'P', 'GG')])),
        ('gift offset', story(amount=3600000, gifts=[('G', 360000)])),
        ('competing', story(amount=3600000, bequests=[('G', 2000000)])),
    ]


# the printed units of fatwa 8330
FATWA_UNITS = {'W': 6760, **{f'S{i}': 11830 for i in (1, 2, 3)}, **{f'T{i}': 5915 for i in (1, 2)},
               **{f'GS{i}': 896 for i in range(1, 6)}, **{f'GD{i}': 448 for i in range(1, 4)}}
FATWA_TOTAL, FATWA_BEQUEST, FATWA_REMAINDER = 59904, 5824, 54080


def presented_story(locale='ar', amount_minor=3600000, version=VERSION):
    """The story family presented from the real file, as the preview serves it (names are not sent)."""
    data = load_data(ROOT / 'eg' / f'{version}.toml')
    rule_set = parse_preset(data)
    resolved = c.resolve_basis({**PIN, 'preset_version': version}, {('eg', version): 'hanafi'})
    document = filled(story(amount=amount_minor), rule_set)
    out = p.outcome(answer_all(c.parse_family(document), rule_set), resolved, rule_set)
    name, version_label = country_label('eg', version, locale)
    return p.present(out, resolved, locale, None, country={
        'name': name, 'version_label': version_label, 'beta': True, 'citations': data['citations']})


class FileTests(SimpleTestCase):
    def test_path_id_and_version_agree(self):
        data = load_data()
        self.assertEqual((VERSION_PATH.parent.name, VERSION_PATH.stem), (data['id'], data['version']))
        self.assertEqual((data['schema_version'], data['id'], data['version'], data['default_school'],
                          data['default_currency']), (1, 'eg', VERSION, 'hanafi', 'EGP'))

    def test_the_exact_rules_settings_and_beta(self):
        data = load_data()
        self.assertEqual(data['settings'], {})
        self.assertEqual(data['rules'], {
            'grandfather_with_siblings': 'by_siblings_present', 'akdariyya': False, 'mushtaraka': True,
            'spouse_radd': 'last', 'radd_position': 'radd', 'distant_kin': 'ranked_classes',
            'bequest_method': 'two_pass', 'bequest_lines': 'sons_and_daughters',
            'bequest_son_line_depth': 'unlimited', 'bequest_daughter_line_depth': 1,
            'bequest_ancestor_blocking': 'own_descendants', 'bequest_excluded_if_heir': 'if_share',
            'bequest_cap': 'one_third', 'bequest_split': 'male_double', 'bequest_offsets': 'credit_own_and_top_up',
            'bequest_competing': 'obligatory_first'})
        for key, value in data['rules'].items():
            self.assertEqual(EG.rules[key], value)
        self.assertEqual(dict(EG.settings), {'sect': 'not_asked', 'pregnancy': 'refused', 'killing': 'refused',
                                             'mixed_religion': 'refused', 'unknown_death_order': 'refused',
                                             'no_heirs': 'refused'})
        self.assertIsNone(data['reviewed_by'])
        self.assertIsNone(data['reviewed_on'])
        with open(VERSION_PATH, 'rb') as handle:
            self.assertNotIn('reviewed_by', tomllib.load(handle))
        self.assertEqual(EG.school, 'hanafi')
        self.assertIsNotNone(EG.bequest)

    def test_citations(self):
        citations = load_data()['citations']
        inheritance = {'grandfather_with_siblings': '22', 'akdariyya': '22', 'mushtaraka': '10', 'spouse_radd': '30',
                       'radd_position': '30', 'distant_kin': '31', 'father_blocks_his_mother': '25',
                       'malikiyya_disputed': '22', 'pregnancy': '42', 'killing': '5', 'mixed_religion': '6',
                       'unknown_death_order': '3', 'no_heirs': '4'}
        wills = {**{key: '76' for key in BEQUEST_KEYS if key not in ('bequest_offsets', 'bequest_competing')},
                 'bequest_offsets': '76-77', 'bequest_competing': '78'}
        for statute, articles in (('eg_inheritance_77_1943', inheritance), ('eg_wills_71_1946', wills)):
            for key, article in articles.items():
                self.assertEqual(citations[key], {'statute_id': statute, 'article': article,
                                                  'checked_on': CITED_ON}, key)
        self.assertEqual(citations['gap_provision'], {'statute_id': 'eg_law_1_2000', 'article': '3',
                                                      'checked_on': CITED_ON})
        self.assertEqual(set(citations), set(inheritance) | set(wills) | {'gap_provision'})
        self.assertEqual(set(ALL_RULE_SCHEMA) - set(OPTIONAL_BEQUEST_SCHEMA) - set(citations), set())
        self.assertEqual(registry.citation_problems(load_data()), [])
        for locale in LOCALES:
            for statute in ('eg_inheritance_77_1943', 'eg_wills_71_1946', 'eg_law_1_2000'):
                self.assertTrue(i18n.term(f'statute.{statute}', locale))
        self.assertEqual(i18n.term('statute.eg_inheritance_77_1943', 'en'), 'Egyptian Inheritance Law 77/1943')
        self.assertEqual(i18n.term('statute.eg_wills_71_1946', 'en'), 'Egyptian Wills Law 71/1946')
        self.assertEqual(i18n.term('statute.eg_law_1_2000', 'en'), 'Egyptian Law 1/2000 (personal status procedure)')

    def test_the_checklist_records_the_owner_checks_and_is_registered(self):
        with open(CHECKLIST_PATH, 'rb') as handle:
            checklist = tomllib.load(handle)
        self.assertIs(checklist['registered'], True)
        self.assertEqual({check['key'] for check in checklist['checks']},
                         set(load_data()['citations']) | set(REQUIRED_TOPICS))
        for check in checklist['checks']:
            self.assertEqual((check['evidence'], check['checked_by'], check['checked_on'], check['outcome']),
                             ('official', 'owner', TODAY, 'approved'), check['key'])
        blockers = {b['id']: b for b in checklist['blockers']}
        self.assertEqual({b['status'] for b in blockers.values()}, {'closed'})
        self.assertLessEqual({'zero-residue-heir-status', 'gift-to-the-dead-parent', 'bequests-to-others-message',
                              'later-estate-bequest'}, set(blockers))
        with open(SUPERSEDED_CHECKLIST_PATH, 'rb') as handle:
            self.assertLessEqual({b['id'] for b in tomllib.load(handle)['blockers']}, set(blockers))
        self.assertTrue(all(isinstance(b['note'], str) and b['note'] for b in blockers.values()))
        self.assertEqual(checklist['recheck_by'], '2027-06')

    def test_the_comments_record_the_owner_decisions(self):
        text = VERSION_PATH.read_text(encoding='utf-8')
        for fragment in ('77/1943', '71/1946', 'Law 219/2017', 'Law 1/2000 art. 3', 'owner decision', 'case reading',
                         'Corrects 1946-08-01', "the date of the owner's check"):
            self.assertIn(fragment, text)

    def test_the_superseded_version_stays_unregistered_and_differs_only_in_three_rules(self):
        with open(SUPERSEDED_CHECKLIST_PATH, 'rb') as handle:
            self.assertIs(tomllib.load(handle)['registered'], False)
        old = parse_preset(load_data(SUPERSEDED_PATH))
        self.assertEqual(dict(old.settings), dict(EG.settings))
        self.assertEqual({key: value for key, value in old.rules.items() if value != EG.rules[key]}, {
            'mushtaraka': False, 'bequest_excluded_if_heir': True, 'bequest_offsets': 'credit_and_top_up'})
        self.assertEqual(set(old.rules), set(EG.rules))


class MushtarakaTests(SimpleTestCase):
    """Law 77/1943 art. 10: full siblings left with nothing share the third with the maternal siblings, equally."""

    def test_known_answers_cite_art_10(self):
        rows = (
            ('fatwa 3980', ['husband', 'mother', 'maternal_brother', 'maternal_sister', 'brother', 'sister'],
             [F(1, 2), F(1, 6)] + [F(1, 12)] * 4),
            ('one full brother', ['husband', 'mother', 'maternal_brother', 'maternal_brother', 'brother'],
             [F(1, 2), F(1, 6)] + [F(1, 9)] * 3),
        )
        for name, rels, expected in rows:
            with self.subTest(row=name):
                result = solved(EG, rels)
                self.assertEqual((result.status, by_person(result), result.unallocated), ('calculated', expected, 0))
                self.assertEqual(by_person(solved(EG, rels[::-1])), expected[::-1])
                brother = result.allocations[rels.index('brother')]
                found = sources_of('en', brother, 'brother', load_data()['citations'], 'hanafi')
                self.assertEqual([s['text'] for s in found], ['Egyptian Inheritance Law 77/1943, art. 10'])
                self.assertEqual(by_person(solved(HANAFI, rels))[rels.index('brother')], 0)


class Art22Tests(SimpleTestCase):
    def test_known_answers_and_the_grandfather_proof(self):
        for name, rels, expected, _hanafi, option in ART_22:
            with self.subTest(row=name):
                result = solved(EG, rels)
                self.assertEqual(result.status, 'calculated')
                self.assertEqual(by_person(result), expected)
                self.assertEqual(result.unallocated, 0)
                grandfather = result.allocations[rels.index('grandfather')]
                self.assertEqual((grandfather.rule, grandfather.condition, grandfather.option),
                                 ('grandfather_by_siblings_present', 'with_siblings', option))
                self.assertEqual(used_keys(grandfather, 'grandfather'), ['grandfather_with_siblings'])
                self.assertNotIn('akdariyya', repr(result))

    def test_blocked_siblings_are_not_counted(self):
        result = solved(EG, ['grandfather', 'brother', 'paternal_brother'])
        self.assertEqual([a.blocked_by for a in result.allocations], [None, None, 'brother'])
        self.assertEqual([a.kind for a in result.allocations], ['residue', 'residue', 'blocked'])

    def test_residuary_group_members_cite_art_22(self):
        result = solved(EG, ['husband', 'mother', 'grandfather', 'brother', 'brother'])
        brothers = result.allocations[3:]
        self.assertEqual([(a.rule, a.condition) for a in brothers], [('residuary', 'with_grandfather')] * 2)
        self.assertEqual([used_keys(a, 'brother') for a in brothers], [['grandfather_with_siblings']] * 2)

    def test_against_hanafi(self):
        for name, rels, _expected, hanafi, _option in ART_22:
            with self.subTest(row=name):
                self.assertEqual(by_person(solved(HANAFI, rels)), hanafi)
                self.assertNotEqual(by_person(solved(EG, rels)), hanafi)

    def test_entry_order_does_not_change_a_relationships_share(self):
        for name, rels, expected, *_ in (*ART_22, *DISTANT):
            with self.subTest(row=name):
                backward = solved(EG, list(reversed(rels)))
                self.assertEqual(by_person(backward), list(reversed(expected)))


class DistantKinTests(SimpleTestCase):
    def test_known_answers_and_classes(self):
        for name, rels, expected, condition in DISTANT:
            with self.subTest(row=name):
                result = solved(EG, rels)
                self.assertEqual(result.status, 'calculated')
                self.assertEqual(by_person(result), expected)
                self.assertEqual(result.unallocated, 0)
                for allocation, rel, share in zip(result.allocations, rels, expected):
                    if rel in ('wife', 'husband'):
                        continue
                    if share > 0:
                        self.assertEqual((allocation.rule, allocation.condition, allocation.kind),
                                         ('distant_kin_ranked', condition, 'residue'))
                        self.assertEqual(used_keys(allocation, rel), ['distant_kin'])
                        self.assertIsNone(allocation.blocked_by)
                    else:
                        self.assertEqual((allocation.blocked_by, allocation.kind), ('nearer_distant_kin', 'blocked'))

    def test_wife_alone_takes_everything_and_hanafi_leaves_a_rest(self):
        result = solved(EG, ['wife'])
        self.assertEqual((by_person(result), result.unallocated), ([F(1)], 0))
        self.assertEqual(used_keys(result.allocations[0], 'wife'), ['spouse_radd'])
        hanafi = solved(HANAFI, ['wife'])
        self.assertEqual((by_person(hanafi), hanafi.unallocated), ([F(1, 4)], F(3, 4)))

    def test_schools_refuse_and_sa_shares_equally(self):
        for name, rels, _expected, _condition in DISTANT[1:]:
            with self.subTest(row=name):
                refused = solved(HANAFI, rels)
                self.assertEqual((refused.status, refused.refusal), ('refused', 'distant_kin_unsupported'))
        self.assertEqual(by_person(solved(SA, ['son_of_daughter', 'daughter_of_daughter'])), [F(1, 2), F(1, 2)])

    def test_ordinary_heirs_still_block_distant_kin(self):
        result = solved(EG, ['mother', 'maternal_uncle'])
        self.assertEqual((by_person(result), result.allocations[1].blocked_by), ([F(1), F(0)], 'heirs'))


class BequestRowTests(SimpleTestCase):
    """Each bequest row runs on the real Egypt file."""

    def test_fatwa_8330_every_per_person_unit(self):
        result = run(fatwa())
        self.assertEqual(result.status, 'calculated')
        shares = person_shares(result)
        self.assertEqual(set(shares), set(FATWA_UNITS))
        for who, units in FATWA_UNITS.items():
            with self.subTest(person=who):
                self.assertEqual(shares[who] * FATWA_TOTAL, units)
        self.assertEqual(sum(shares.values()), 1)
        self.assertEqual(result.unallocated, 0)
        bequest = sum(units for who, units in FATWA_UNITS.items() if who.startswith('G'))
        self.assertEqual((bequest, sum(FATWA_UNITS.values()) - bequest), (FATWA_BEQUEST, FATWA_REMAINDER))
        self.assertEqual(5 * 896 + 3 * 448, FATWA_BEQUEST)
        self.assertEqual(6760 + 3 * 11830 + 2 * 5915, FATWA_REMAINDER)
        self.assertEqual({a.person for a in result.allocations if a.kind == 'bequest'},
                         {who for who in FATWA_UNITS if who.startswith('G')})

    def test_fatwa_8330_hypothetical_is_seven_seventy_seconds_and_inside_the_cap(self):
        evidence = proof_of(fatwa())['obligatory_bequest']
        self.assertEqual(evidence['bequest'], {'numerator': 7, 'denominator': 72})
        self.assertLessEqual(F(7, 72), F(1, 3))
        branch, = evidence['branches']
        self.assertEqual((branch['root'], branch['hypothetical'], branch['capped'], branch['offset']),
                         ('D', {'numerator': 7, 'denominator': 72}, {'numerator': 7, 'denominator': 72},
                          {'numerator': 0, 'denominator': 1}))
        self.assertEqual([k['key'] for k in evidence['proof']],
                         ['eligibility', 'hypothetical_share', 'cap', 'offset', 'split', 'remainder'])
        self.assertEqual(evidence['excluded'], [])

    def test_fatwa_8330_steps_cite_art_76(self):
        resolved = c.resolve_basis(PIN, {('eg', VERSION): 'hanafi'})
        document = filled(fatwa(), EG)
        out = p.outcome(answer_all(c.parse_family(document), EG), resolved, EG)
        shown = p.present(out, resolved, 'en', None, country={
            'name': 'Egypt', 'version_label': 'December 31, 2017', 'beta': True, 'citations': load_data()['citations']})
        block = shown.bequest
        self.assertEqual(block['share']['fraction'], {'numerator': 7, 'denominator': 72})
        by_key = {step['key']: step for step in block['steps']}
        self.assertIn('7/72', by_key['hypothetical_share']['text'])
        article = {'eligibility': '76', 'hypothetical_share': '76', 'cap': '76', 'split': '76', 'offset': '76-77',
                   'remainder': '78'}
        for key, number in article.items():
            self.assertEqual([s['text'] for s in by_key[key]['sources']],
                             [f'Egyptian Wills Law 71/1946, art. {number}'], key)

    def test_the_story_family(self):
        result = run(story(amount=3600000))
        self.assertEqual(person_shares(result), {'W': F(1, 12), 'HS': F(7, 18), 'MO': F(7, 36), 'G': F(2, 9),
                                                 'H': F(1, 9)})
        self.assertEqual(sum(person_shares(result).values()), 1)
        self.assertNotIn('K', person_shares(result))
        branch = proof_of(story(amount=3600000))['obligatory_bequest']['branches'][0]
        self.assertEqual((branch['hypothetical'], branch['capped']),
                         ({'numerator': 7, 'denominator': 20}, {'numerator': 1, 'denominator': 3}))
        hanafi = run(story(), HANAFI)
        self.assertEqual(person_shares(hanafi), {'W': F(1, 8), 'HS': F(7, 12), 'MO': F(7, 24), 'G': F(0), 'H': F(0)})
        self.assertNotIn('bequest', [a.kind for a in hanafi.allocations])
        self.assertNotIn('obligatory_bequest', [s.step for s in hanafi.steps])

    def test_within_branch_blocking(self):
        document = doc([('L', 'son', 'alive'), ('S', 'son', 'died_before_or_with'), ('X', 'son_of_son', 'alive'),
                        ('Y', 'son_of_son_of_son', 'alive')], ['L'], [('parent_of', 'S', 'X'), ('parent_of', 'X', 'Y')])
        result = run(document)
        self.assertEqual(person_shares(result), {'L': F(2, 3), 'X': F(1, 3)})
        self.assertNotIn('Y', person_shares(result))
        self.assertEqual(proof_of(document)['obligatory_bequest']['excluded'],
                         [{'person': 'Y', 'branch': 'S', 'reason': 'ancestor'}])

    def test_separate_branches(self):
        document = doc([('L', 'son', 'alive'), ('S', 'son', 'died_before_or_with'), ('A', 'son_of_son', 'alive'),
                        ('D', 'daughter', 'died_before_or_with'), ('B', 'daughter_of_daughter', 'alive')], ['L'],
                       [('parent_of', 'S', 'A'), ('parent_of', 'D', 'B')])
        result = run(document)
        self.assertEqual(person_shares(result), {'L': F(2, 3), 'A': F(2, 9), 'B': F(1, 9)})
        branches = {b['root']: b['hypothetical'] for b in proof_of(document)['obligatory_bequest']['branches']}
        self.assertEqual(branches, {'S': {'numerator': 2, 'denominator': 5}, 'D': {'numerator': 1, 'denominator': 5}})

    def test_a_grandchild_who_already_inherits_gets_no_bequest(self):
        document = doc([('S', 'son', 'died_before_or_with'), ('G', 'son_of_son', 'alive')], ['G'],
                       [('parent_of', 'S', 'G')])
        result = run(document)
        self.assertEqual(person_shares(result), {'G': F(1)})
        self.assertEqual((result.allocations[0].rule, result.allocations[0].kind), ('residuary', 'residue'))
        self.assertEqual(proof_of(document)['obligatory_bequest']['excluded'],
                         [{'person': 'G', 'branch': 'S', 'reason': 'heir'}])

    def test_depth(self):
        # the son's line is unlimited: a great-grandchild through a predeceased grandson qualifies
        deep = doc([('X', 'son', 'alive'), ('S', 'son', 'died_before_or_with'), ('P', 'son_of_son', 'died_before_or_with'),
                    ('GG', 'son_of_son_of_son', 'alive')], ['X'], [('parent_of', 'S', 'P'), ('parent_of', 'P', 'GG')])
        self.assertEqual(person_shares(run(deep)), {'X': F(2, 3), 'GG': F(1, 3)})
        # the daughter's line stops at the first generation. No relationship exists below a daughter's child, so a
        # predeceased child of a predeceased daughter who has a child of her own is refused with no numbers
        daughters = doc([('X', 'son', 'alive'), ('D', 'daughter', 'died_before_or_with'),
                         ('D2', 'daughter_of_daughter', 'died_before_or_with'), ('C', 'son_of_daughter', 'alive')],
                        ['X'], [('parent_of', 'D', 'D2'), ('parent_of', 'D2', 'C')])
        refused = run(daughters)
        self.assertEqual((refused.status, refused.refusal, refused.allocations), ('refused', 'invalid_family', ()))
        # a first-generation child of a predeceased daughter qualifies
        first = doc([('X', 'son', 'alive'), ('D', 'daughter', 'died_before_or_with'), ('C', 'son_of_daughter', 'alive')],
                    ['X'], [('parent_of', 'D', 'C')])
        result = run(first)
        self.assertEqual(person_shares(result), {'X': F(2, 3), 'C': F(1, 3)})
        self.assertEqual(result.allocations[-1].kind, 'bequest')

    def test_a_gift_credits_the_recipient_and_the_top_up_pays_the_rest(self):
        document = story(amount=3600000, gifts=[('G', 360000)])
        result = run(document)
        # G is owed 8,000.00 of 36,000.00 and was given 3,600.00: 4,400.00 is topped up
        self.assertEqual(person_shares(result)['G'], F(4400, 36000))
        self.assertEqual(person_shares(result)['H'], F(1, 9))
        self.assertEqual(sum(person_shares(result).values()), 1)
        row = next(r for r in proof_of(document)['obligatory_bequest']['beneficiaries'] if r['person'] == 'G')
        self.assertEqual((row['credit'], row['top_up']),
                         ({'numerator': 1, 'denominator': 10}, {'numerator': 11, 'denominator': 90}))

    def test_a_voluntary_bequest_over_the_third_is_abated_after_the_obligatory_one(self):
        document = story(amount=3600000, bequests=[('G', 2000000)])
        result = run(document)
        # G's 20,000.00 voluntary bequest plus H's 4,000.00 would pass the cap of 12,000.00: obligatory first
        self.assertEqual((person_shares(result)['G'], person_shares(result)['H']), (F(2, 9), F(1, 9)))
        self.assertEqual(sum(person_shares(result).values()), 1)
        self.assertEqual(proof_of(document)['obligatory_bequest']['bequest'], {'numerator': 1, 'denominator': 3})
        self.assertEqual(EG.rules['bequest_competing'], 'obligatory_first')

    def test_fatwa_3228_a_grandson_left_with_nothing_takes_the_bequest(self):
        document = doc([('H', 'husband', 'alive'), ('F', 'father', 'alive'), ('M', 'mother', 'alive'),
                        ('A', 'daughter', 'alive'), ('B', 'daughter', 'alive'), ('S', 'son', 'died_before_or_with'),
                        ('G', 'son_of_son', 'alive')], ['H', 'F', 'M', 'A', 'B', 'G'], [('parent_of', 'S', 'G')])
        self.assertEqual(person_shares(run(document)), {'H': F(19, 120), 'F': F(19, 180), 'M': F(19, 180),
                                                        'A': F(19, 90), 'B': F(19, 90), 'G': F(5, 24)})

    def test_a_gift_to_the_dead_parent_is_neither_asked_nor_deducted(self):
        asked = offset_questions(c.parse_family(story(amount=3600000)), EG)
        self.assertEqual([(fact.kind, fact.person) for fact in asked],
                         [('gift', 'G'), ('bequest', 'G'), ('gift', 'H'), ('bequest', 'H')])
        self.assertEqual(run(story(amount=3600000, gifts=[('K', 600000)])).refusal, 'invalid_family')

    def test_a_later_estate_that_may_owe_a_bequest_shows_no_shares(self):
        document = doc([('W', 'wife', 'died_later', 2), ('HS', 'son', 'alive'), ('MO', 'daughter', 'alive'),
                        ('K', 'son', 'died_before_or_with'), ('G', 'son_of_son', 'alive')], ['W', 'HS', 'MO', 'G'],
                       [('parent_of', 'K', 'G')], later=[{'order': 2, 'deceased': 'W', 'heirs': [
                           {'person': 'HS', 'relationship': 'son'}, {'person': 'MO', 'relationship': 'daughter'}]}])
        result = run(document)
        self.assertEqual((result.status, result.refusal, result.allocations), ('refused', 'manasikhat_unsupported', ()))

    def test_unknown_offsets_refuse_with_no_numbers(self):
        result = run(story(amount=3600000), fill=False)
        self.assertEqual((result.status, result.refusal, result.allocations, result.unallocated),
                         ('refused', 'facts_required', (), None))

    def test_refused_facts(self):
        result = calculate(answer_all(c.parse_family(filled(story(), EG)), EG, killing=True), EG)
        self.assertEqual((result.status, result.refusal, result.allocations), ('refused', 'killing_unsupported', ()))
        for question in QUESTIONS:
            with self.subTest(question=question):
                refused = calculate(answer_all(family(['wife', 'son']), EG, **{question: True}), EG)
                self.assertEqual((refused.status, refused.refusal, refused.allocations),
                                 ('refused', f'{question}_unsupported', ()))

    def test_facts_are_required_before_any_number(self):
        fam = family(['wife', 'son'])
        self.assertEqual([f.question for f in fact_questions(fam, EG)], list(QUESTIONS))
        result = calculate(fam, EG)
        self.assertEqual((result.status, result.refusal, result.allocations), ('refused', 'facts_required', ()))
        self.assertTrue(required_facts(fam, EG))

    def test_every_matrix_family_is_under_the_engine_budget(self):
        families = [(name, c.parse_family(filled(document, EG))) for name, document in
                    (('fatwa', fatwa()), ('story', story(amount=3600000)), *timed_bequest_families())]
        families += [(name, family(rels)) for name, rels, *_ in (*ART_22, *DISTANT)]
        for name, fam in families:
            with self.subTest(row=name):
                fam = answer_all(fam, EG)
                started = time.perf_counter()
                calculate(fam, EG)
                self.assertLess((time.perf_counter() - started) * 1000, 200)


class CitationTests(SimpleTestCase):
    def sources(self, locale, rels, index):
        result = solved(EG, rels)
        return sources_of(locale, result.allocations[index], rels[index], load_data()['citations'], 'hanafi')

    def statute(self, locale, statute, article):
        return i18n.term('citation.statute', locale).format(
            statute=i18n.term(f'statute.{statute}', locale), article=article)

    def test_deciding_rules_cite_the_article_in_every_locale(self):
        cases = (('22', ['grandfather', 'brother'], 0), ('22', ['grandfather', 'brother'], 1),
                 ('22', ['daughter', 'grandfather', 'sister'], 2), ('30', ['wife'], 0),
                 ('31', ['son_of_daughter', 'daughter_of_daughter'], 0),
                 ('31', ['son_of_daughter', 'daughter_of_daughter'], 1),
                 ('31', ['paternal_aunt', 'maternal_uncle', 'maternal_aunt'], 2),
                 # shut out by nearer heirs
                 ('31', ['son', 'son_of_daughter'], 1))
        for article, rels, index in cases:
            texts = set()
            for locale in LOCALES:
                with self.subTest(article=article, locale=locale, rels=rels, heir=index):
                    found = self.sources(locale, rels, index)
                    self.assertEqual([s['kind'] for s in found], ['statute'])
                    self.assertEqual(found[0]['text'], self.statute(locale, 'eg_inheritance_77_1943', article))
                    texts.add(found[0]['text'])
            self.assertEqual(len(texts), 3)

    def test_an_heir_no_rule_decided_gets_the_hanafi_gap_text_with_the_provision(self):
        for locale in LOCALES:
            with self.subTest(locale=locale):
                found = self.sources(locale, ['wife', 'daughter'], 0)
                expected = i18n.term('citation.gap_school', locale).format(school=i18n.term('school.hanafi', locale))
                context = i18n.term('citation.gap_provision', locale).format(
                    statute=i18n.term('statute.eg_law_1_2000', locale), article='3')
                self.assertEqual([(s['kind'], s['text'], s['context']) for s in found], [('gap', expected, context)])

    def test_the_bequest_sources_read_in_every_locale(self):
        for locale in LOCALES:
            with self.subTest(locale=locale):
                shown = presented_story(locale)
                block = shown.bequest
                articles = {'bequest_lines': '76', 'bequest_method': '76', 'bequest_cap': '76', 'bequest_split': '76',
                            'bequest_offsets': '76-77', 'bequest_competing': '78'}
                self.assertEqual({s['key']: s['text'] for s in block['sources']},
                                 {key: self.statute(locale, 'eg_wills_71_1946', article)
                                  for key, article in articles.items()})
                # no gift to the parent is deducted, so the split step does not mention one
                self.assertEqual(next(s['text'] for s in block['steps'] if s['key'] == 'split'),
                                 i18n.term('bequest.step.split_male_double_own_gifts', locale).format(amount=(
                                     block['share']['text'])))
                lines = next(s for s in block['steps'] if s['key'] == 'eligibility')['sources']
                self.assertEqual([s['text'] for s in lines], [self.statute(locale, 'eg_wills_71_1946', '76')])
                heirs = {h['person']: h for h in shown.evidence[0]['heirs']}
                self.assertEqual([s['key'] for s in heirs['G']['sources']],
                                 ['bequest_lines', 'bequest_cap', 'bequest_split'])
        self.assertEqual(self.statute('en', 'eg_wills_71_1946', '76'), 'Egyptian Wills Law 71/1946, art. 76')


class FixtureTests(SimpleTestCase):
    def test_the_arabic_fixture_equals_the_producer_output(self):
        produced = json.loads(json.dumps(dump_presented_result(presented_story('ar', version=SUPERSEDED))))
        notice = produced['notices'].pop(1)
        self.assertEqual(notice, {'code': 'country_notice', 'text': i18n.term('preset.eg.notice', 'ar')})
        self.assertEqual(json.loads(FIXTURE_PATH.read_text(encoding='utf-8')), produced)
        produced = dump_presented_result(presented_story('ar'))
        self.assertEqual(c.parse_presented_result(produced), presented_story('ar'))

    def test_the_fixture_shows_the_story_family(self):
        shown = c.parse_presented_result(json.loads(FIXTURE_PATH.read_text(encoding='utf-8')))
        rows = {r['person']: r['share']['fraction'] for r in shown.rows}
        self.assertEqual({k: (v['numerator'], v['denominator']) for k, v in rows.items()},
                         {'W': (1, 12), 'HS': (7, 18), 'MO': (7, 36), 'G': (2, 9), 'H': (1, 9)})
        self.assertEqual((shown.locale, shown.direction), ('ar', 'rtl'))
        self.assertEqual((shown.basis.preset_id, shown.basis.preset_version), ('eg', SUPERSEDED))
        self.assertEqual(shown.bequest['share']['fraction'], {'numerator': 1, 'denominator': 3})
        self.assertEqual(shown.bequest['sources'][0]['text'],
                         i18n.term('citation.statute', 'ar').format(
                             statute=i18n.term('statute.eg_wills_71_1946', 'ar'), article='76'))
        self.assertIn('country_beta', [n['code'] for n in shown.notices])


class GateTests(SimpleTestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)

    def test_the_repo_lists_only_the_corrected_version_as_beta_and_has_no_problems(self):
        production = Registry(ROOT)
        today = datetime.date.today()
        self.assertEqual(production.problems_on(today), ())
        self.assertEqual([(choice.version, choice.beta) for choice in production.choices(today) if choice.id == 'eg'],
                         [(VERSION, True)])
        self.assertEqual(production.resolve('eg', VERSION, today).id, 'eg')
        from engine.contracts import ContractError
        with self.assertRaises(ContractError) as caught:
            production.resolve('eg', SUPERSEDED, today)
        self.assertEqual(caught.exception.code, 'preset_unavailable')

    def flipped(self, checklist_path):
        """A temp registry with the real version file and a real checklist switched to registered."""
        folder = self.root / 'eg'
        folder.mkdir()
        shutil.copy(VERSION_PATH, folder)
        text = checklist_path.read_text(encoding='utf-8').replace('registered = false', 'registered = true')
        (folder / f'{VERSION}.checklist.toml').write_text(text, encoding='utf-8')
        return Registry(self.root), tomllib.loads(text)

    def test_registered_with_no_checks_is_not_eligible_and_names_everything(self):
        built, checklist = self.flipped(SUPERSEDED_CHECKLIST_PATH)
        self.assertEqual(built.choices(TODAY), [])
        reasons = [reason for _, reason in built.problems_on(TODAY)]
        for key in load_data()['citations']:
            self.assertTrue(any(r.startswith(f'registered but not eligible: {key}:') for r in reasons), key)
        for topic in REQUIRED_TOPICS:
            self.assertTrue(any(f': {topic}: no passed owner check' in r for r in reasons), topic)
        blockers = [b['id'] for b in checklist['blockers']]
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
    """Make the default registry hold a temp copy of the real Egypt file with a synthetic passing checklist."""
    directory = tempfile.TemporaryDirectory()
    test.addCleanup(directory.cleanup)
    folder = Path(directory.name) / 'eg'
    folder.mkdir()
    shutil.copy(VERSION_PATH, folder / f'{VERSION}.toml')
    (folder / f'{VERSION}.checklist.toml').write_text(passing_checklist(), encoding='utf-8')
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


OFFSETS = (('gift', 'G'), ('bequest', 'G'), ('gift', 'H'), ('bequest', 'H'))


@override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=True)
class AppPathTests(InterviewHelpers, TransactionTestCase):
    NAME = 'Qadir Hiddenname'

    def setUp(self):
        super().setUp()
        from django.contrib.auth import get_user_model
        registry._build.cache_clear()
        self.addCleanup(registry._build.cache_clear)
        eligible_registry(self)
        self.owner = get_user_model().objects.create_user('eg-owner', password='pw-for-test-only')
        self.client.force_login(self.owner)
        self.logs = CaptureLogs()
        logging.getLogger().addHandler(self.logs)
        self.addCleanup(logging.getLogger().removeHandler, self.logs)

    def answer_facts(self, case):
        for question in QUESTIONS:
            response = self.send('patch', CASE_URL, {'case_id': case['id'], 'answer': {
                'question': question, 'person': None, 'value': False}})
            self.assertEqual(response.status_code, 200, response.content)

    def story_case(self, estate='36000', offsets=True):
        """The story family pinned to Egypt, every fact answered no, and every offset a confirmed zero."""
        case = self.ready()
        self.assertEqual(self.deceased(case, estate=estate).status_code, 200)
        self.assertEqual(self.heir(case, 'wife', name=self.NAME).status_code, 201)
        for relationship in ('son', 'daughter', 'son'):
            self.assertEqual(self.heir(case, relationship).status_code, 201)
        karim = self.live()['heirs'][3]['id']
        edit = self.send('put', f'{HEIRS_URL}{karim}/', {
            'case_id': case['id'], 'relationship': 'son', 'status': 'died_before_or_with'})
        self.assertEqual(edit.status_code, 200, edit.content)
        for relationship in ('son_of_son', 'daughter_of_son'):
            added = self.heir(self.live(), relationship, anchor=karim)
            self.assertEqual(added.status_code, 201, added.content)
        live = self.live()
        ids = {'K': karim, 'G': next(h['id'] for h in live['heirs'] if h['relationship'] == 'son_of_son'),
               'H': next(h['id'] for h in live['heirs'] if h['relationship'] == 'daughter_of_son')}
        self.answer_facts(case)
        self.assertEqual(self.send('patch', CASE_URL, {'case_id': case['id'], 'basis': PIN}).status_code, 200)
        if offsets:
            for kind, who in OFFSETS:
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
    def article(locale, article='76'):
        return i18n.term('citation.statute', locale).format(
            statute=i18n.term('statute.eg_wills_71_1946', locale), article=article)

    def assertStory(self, body, locale):
        self.assertEqual(body['status'], 'available', body)
        presented = body['presented']
        self.assertEqual(sorted(self.fractions(body)), sorted([(1, 12), (7, 18), (7, 36), (2, 9), (1, 9)]))
        self.assertEqual((presented['basis']['preset_id'], presented['basis']['preset_version']),
                         ('eg', VERSION))
        self.assertIn('country_beta', [n['code'] for n in presented['notices']])
        block = presented['bequest']
        self.assertEqual((block['share']['fraction']['numerator'], block['share']['fraction']['denominator']), (1, 3))
        self.assertIn(self.article(locale), [s['text'] for s in block['sources']])
        self.assertEqual([r['kind'] for r in presented['rows']].count('bequest'), 2)
        self.assertTrue(all(step['sources'] for step in block['steps']))

    def test_the_presets_list_has_eg_with_beta_in_every_locale(self):
        for locale in i18n.published_codes():
            with self.subTest(locale=locale):
                response = self.client.get('/api/v1/presets/', secure=True, headers={'Accept-Language': locale})
                choices = response.json()['choices']
                self.assertEqual([(ch['preset_id'], ch['preset_version'], ch['beta']) for ch in choices],
                                 [('eg', VERSION, True)])
                self.assertTrue(choices[0]['name'])

    def test_the_served_preview_carries_the_country_notice(self):
        case = self.story_case()
        for locale in ('ar', 'fr'):
            with self.subTest(locale=locale):
                self.assertIn({'ar': 'لجهات خيرية', 'fr': "d'œuvres caritatives"}[locale],
                              i18n.term('preset.eg.notice', locale))
                notices = self.preview(case, locale).json()['presented']['notices']
                self.assertEqual(notices[1], {'code': 'country_notice', 'text': i18n.term('preset.eg.notice', locale)})

    def test_unknown_offsets_give_no_numbers(self):
        case = self.story_case(offsets=False)
        body = self.preview(case, 'en').json()
        self.assertEqual((body['status'], body['reason']), ('unavailable', 'facts_required'))
        self.assertEqual(body['presented']['rows'], [])

    def test_every_locale_shows_the_same_fractions_and_the_article(self):
        case = self.story_case()
        for locale in LOCALES:
            with self.subTest(locale=locale):
                self.assertStory(self.preview(case, locale).json(), locale)
        self.assertEqual(self.preview(case, 'ar').json()['presented']['direction'], 'rtl')

    def test_the_served_arabic_preview_matches_the_presented_fixture(self):
        body = self.preview(self.story_case(), 'ar').json()
        fixture = json.loads(FIXTURE_PATH.read_text(encoding='utf-8'))
        self.assertEqual({r['share']['text'] for r in body['presented']['rows']},
                         {r['share']['text'] for r in fixture['rows']})
        self.assertEqual(body['presented']['bequest']['label'], fixture['bequest']['label'])
        # the fixture keeps the superseded file's art. 77 for the offsets; the live file cites arts. 76-77
        served, locked = ({s['key']: s['text'] for s in block['sources']}
                          for block in (body['presented']['bequest'], fixture['bequest']))
        self.assertEqual(served.pop('bequest_offsets'), self.article('ar', '76-77'))
        self.assertEqual(locked.pop('bequest_offsets'), self.article('ar', '77'))
        self.assertEqual(served, locked)
        self.assertEqual(body['presented']['bequest']['amount']['amount_minor'], 1200000)
        self.assertEqual(body['presented']['bequest']['remainder']['amount']['amount_minor'], 2400000)

    def test_save_reopen_and_share_keep_the_pin_and_the_shares(self):
        from api import sharing
        from api.models import SavedCase, ShareLink
        case = self.story_case()
        self.assertEqual(self.send('post', '/api/v1/saved-cases/', {'case_id': case['id'], 'name': 'EG'}).status_code,
                         201)
        row = SavedCase.objects.get()
        self.assertEqual(row.snapshot['basis'], PIN)
        self.send('post', CASE_URL, {'replace': True, 'case_id': case['id']})
        opened = self.send('post', f'/api/v1/saved-cases/{row.pk}/open/', {})
        self.assertEqual(opened.status_code, 200, opened.content)
        self.assertEqual(opened.json()['case']['basis'], PIN)
        self.assertStory(self.preview(opened.json()['case'], 'ar').json(), 'ar')
        share, token = sharing.issue(row, ShareLink.PUBLIC, self.owner)
        for locale in LOCALES:
            with self.subTest(locale=locale):
                view = self.client.post('/api/v1/shares/view/', {'token': token}, format='json', secure=True,
                                        headers={**self.csrf(self.client), 'Accept-Language': locale})
                self.assertEqual(view.status_code, 200, view.content)
                self.assertEqual(view.json()['case']['country'], {'preset_id': 'eg', 'preset_version': VERSION})
                self.assertStory(view.json()['preview'], locale)
        row.refresh_from_db()
        self.assertEqual(row.snapshot['basis'], PIN)

    def assertReport(self, html, body, locale):
        stamp = i18n.term('basis.country_stamp', locale).format(preset_id='eg', preset_version=VERSION)
        self.assertIn(escape(stamp), html)
        self.assertIn(f'eg {VERSION}', html)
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
        self.assertEqual(served, i18n.term('preset.eg.notice', locale))
        self.assertEqual(html.count('data-notice="country_notice"'), 1)
        self.assertIn(f'<div class="notice" data-notice="country_notice"><p>{escape(served)}</p></div>', html)

    def test_the_draft_and_shared_pdf_html_show_the_same_story(self):
        from api import sharing
        from api.models import SavedCase, ShareLink
        from reports.report import render_html
        case = self.story_case()
        self.send('post', '/api/v1/saved-cases/', {'case_id': case['id'], 'name': 'EG'})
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
        case = self.story_case()
        self.send('patch', CASE_URL, {'case_id': case['id'], 'answer': {
            'question': 'killing', 'person': None, 'value': True}})
        body = self.preview(case, 'en').json()
        self.assertEqual((body['status'], body['reason']), ('unavailable', 'killing_unsupported'))
        self.assertEqual(body['presented']['rows'], [])
        self.assertEqual(self.client.get('/api/v1/reports/draft/', {'case_id': case['id']}, secure=True).status_code, 409)

    def test_a_school_switch_removes_the_bequest(self):
        case = self.story_case()
        self.send('patch', CASE_URL, {'case_id': case['id'], 'madhab': 'hanafi'})
        body = self.preview(case, 'en').json()
        self.assertEqual(body['status'], 'available', body)
        self.assertIsNone(body['presented']['bequest'])

    def test_logs_carry_no_names_or_answers(self):
        case = self.story_case()
        self.preview(case, 'en')
        self.preview(case, 'ar')
        self.assertTrue(self.logs.lines)
        text = '\n'.join(self.logs.lines)
        self.assertNotIn('Hiddenname', text)
        self.assertNotIn('killing', text)
        self.assertNotIn('sunni', text)


@override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=True)
class FiftyHeirBudgetTests(InterviewHelpers, TransactionTestCase):
    def test_fifty_heirs_pinned_to_eg_preview_under_a_second_at_p95(self):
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
        karim = next(h['id'] for h in case['heirs'] if h['relationship'] == 'son')
        case = harness.write(client, case, 'PUT', f'heirs/{karim}/', dict(
            relationship='son', status='died_before_or_with'))
        for relationship in ('son_of_son', 'daughter_of_son'):
            case = harness.write(client, case, 'POST', 'heirs/', dict(relationship=relationship, anchor=karim))
        self.assertEqual(len(case['heirs']), 50)
        ids = {'K': karim, 'G': next(h['id'] for h in case['heirs'] if h['relationship'] == 'son_of_son'),
               'H': next(h['id'] for h in case['heirs'] if h['relationship'] == 'daughter_of_son')}
        case = harness.write(client, case, 'PATCH', '', {'basis': PIN})
        for question in QUESTIONS:
            case = harness.write(client, case, 'PATCH', '', {
                'answer': {'question': question, 'person': None, 'value': False}})
        for kind, who in OFFSETS:
            case = harness.write(client, case, 'PATCH', '', {
                'offset': {'kind': kind, 'person': ids[who], 'amount': '0'}})
        durations = []
        for _ in range(20):
            started = time.perf_counter()
            response, _, _ = harness.request(client, 'GET', f'/api/v1/case/preview/?case_id={case["id"]}')
            body = response.json()
            # the same strict parse the sampler does on every preview
            shown = c.parse_presented_result(body['presented'])
            durations.append((time.perf_counter() - started) * 1000)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(body['status'], 'available', body)
            self.assertIsNotNone(shown.bequest)
        durations.sort()
        self.assertLess(durations[18], 1000)
