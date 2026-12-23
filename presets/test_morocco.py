"""Story 15.5: the Morocco preset, tested against the real version file.

Every Morocco expectation is derived from the French text of Law 70-03 with its commentary (arts. 349, 354-365 and
369-372, read 2026-12-12) and is confirmed at the owner gate. The two commentary examples under art. 370 are the
known answers of the two-phase method; they are commentary, not statute text. The tests load
`presets/ma/2004-02-05.toml` through `tomllib` and `engine.parse_preset` (or the registry), never a hand-built copy."""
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
from engine import calculate, contracts as c, evaluate, parse_preset, school_rule_set, thaw
from engine.contracts import dump_presented_result
from engine.rule_set import ALL_RULE_SCHEMA
from engine.tests.test_bequest import doc, filled
from engine.tests.test_core import answer_all, family
from presentation.citations import sources_of, used_keys
from presentation.countries import country_label
from presets import registry
from presets.registry import REQUIRED_TOPICS, Registry

ROOT = Path(settings.BASE_DIR) / 'presets'
VERSION_PATH = ROOT / 'ma' / '2004-02-05.toml'
CHECKLIST_PATH = ROOT / 'ma' / '2004-02-05.checklist.toml'
FIXTURE_PATH = Path(settings.BASE_DIR) / 'contracts' / 'fixtures' / 'presented_result' / 'country-bequest-ma-fr.json'
PIN = {'kind': 'country', 'preset_id': 'ma', 'preset_version': '2004-02-05'}
LOCALES = ('ar', 'en', 'fr')
QUESTIONS = ('pregnancy', 'killing', 'mixed_religion', 'unknown_death_order')
TODAY = datetime.date(2026, 12, 1)
CITED_ON = '2026-11-16'
STATUTE = 'ma_family_code_70_03'
BEQUEST_KEYS = ('bequest_method', 'bequest_lines', 'bequest_son_line_depth', 'bequest_daughter_line_depth',
                'bequest_ancestor_blocking', 'bequest_excluded_if_heir', 'bequest_cap', 'bequest_split',
                'bequest_offsets', 'bequest_competing')


def load_data(path=VERSION_PATH):
    with open(path, 'rb') as handle:
        data = tomllib.load(handle)
    for key in registry.REVIEW_KEYS:
        data.setdefault(key, None)
    return data


MA = parse_preset(load_data())
MALIKI = school_rule_set('maliki')
SA = parse_preset(load_data(ROOT / 'sa' / '2022-06-18.toml'))


def run(document, rule_set=MA, fill=True):
    document = filled(document, rule_set) if fill else document
    return calculate(answer_all(c.parse_family(document), rule_set), rule_set)


def person_shares(result):
    return {a.person: a.share for a in result.allocations}


def proof_of(document, rule_set=MA):
    return thaw(evaluate(answer_all(c.parse_family(filled(document, rule_set)), rule_set), rule_set).proof)


def solved(rule_set, rels):
    """The result of a family of relationships with every yes/no fact answered false."""
    return calculate(answer_all(family(rels), rule_set), rule_set)


def by_person(result):
    return [a.share for a in result.allocations]


def male(document, *ids):
    for row in document['persons']:
        if row['id'] in ids:
            row['gender'] = 'male'
    return document


def ex2(wives=1, **kw):
    """Commentary ex. 2 (art. 370): a male deceased with a wife, four sons, a daughter and a predeceased daughter D
    whose husband is alive, with two sons and a daughter."""
    persons = [('W', 'wife', 'alive')] + ([('W2', 'wife', 'alive')] if wives > 1 else [])
    persons += [(f'S{i}', 'son', 'alive') for i in range(1, 5)] + [
        ('T', 'daughter', 'alive'), ('D', 'daughter', 'died_before_or_with'), ('DH', 'spouse_f', 'alive'),
        ('N1', 'son_of_daughter', 'alive'), ('N2', 'son_of_daughter', 'alive'), ('M', 'daughter_of_daughter', 'alive')]
    heirs = [row[0] for row in persons if row[0] not in ('D', 'DH')]
    return male(doc(persons, heirs, [('parent_of', 'D', 'N1'), ('parent_of', 'D', 'N2'), ('parent_of', 'D', 'M'),
                                     ('spouse_of', 'DH', 'D')], **kw), 'DH')


def ex1(**kw):
    """Commentary ex. 1 (art. 370): a female deceased with a husband, a mother, a son, three daughters and a
    predeceased son S whose wife is alive, with two sons and two daughters."""
    persons = [('H', 'husband', 'alive'), ('M', 'mother', 'alive'), ('S', 'son', 'alive'),
               ('D1', 'daughter', 'alive'), ('D2', 'daughter', 'alive'), ('D3', 'daughter', 'alive'),
               ('X', 'son', 'died_before_or_with'), ('XW', 'spouse_f', 'alive'), ('G1', 'son_of_son', 'alive'),
               ('G2', 'son_of_son', 'alive'), ('H1', 'daughter_of_son', 'alive'), ('H2', 'daughter_of_son', 'alive')]
    return male(doc(persons, [r[0] for r in persons if r[0] not in ('X', 'XW')],
                    [('parent_of', 'X', g) for g in ('G1', 'G2', 'H1', 'H2')] + [('spouse_of', 'XW', 'X')], **kw), 'H')


# the printed units of the commentary examples
EX2_UNITS = {'W': 40995, **{f'S{i}': 63770 for i in range(1, 5)}, 'T': 31885, 'N1': 7056, 'N2': 7056, 'M': 3528}
EX2_TOTAL = 345600
EX1_UNITS = {'H': 1965, 'M': 1310, 'S': 1834, 'D1': 917, 'D2': 917, 'D3': 917, 'G1': 260, 'G2': 260, 'H1': 130,
             'H2': 130}
EX1_TOTAL = 8640

# derived from arts. 349 and 354-365; confirmed at the owner gate
# (name, relationships, Morocco shares, the Maliki School's shares or its refusal)
ARTICLES = (
    ('art. 349 radd', ['wife', 'maternal_grandmother', 'daughter'], [F(3, 19), F(4, 19), F(12, 19)],
     [F(1, 8), F(7, 32), F(21, 32)]),
    ('lone spouse', ['wife'], [F(1)], [F(1, 4)]),
    ('art. 362', ['husband', 'mother', 'grandfather', 'paternal_brother', 'maternal_brother', 'maternal_sister'],
     [F(1, 2), F(1, 6), F(1, 3), F(0), F(0), F(0)], 'malikiyya_disputed'),
    ('art. 363', ['husband', 'mother', 'grandfather', 'brother', 'maternal_brother', 'maternal_sister'],
     [F(1, 2), F(1, 6), F(1, 3), F(0), F(0), F(0)], None),
    ('art. 361', ['husband', 'mother', 'grandfather', 'sister'], [F(9, 27), F(6, 27), F(8, 27), F(4, 27)], None),
    ('art. 360', ['grandfather', 'sister', 'paternal_brother', 'paternal_sister'],
     [F(6, 18), F(9, 18), F(2, 18), F(1, 18)], None),
    ('art. 364', ['mother', 'grandfather', 'sister'], [F(1, 3), F(4, 9), F(2, 9)], None),
    ('art. 365', ['husband', 'mother', 'maternal_brother', 'maternal_sister', 'brother'],
     [F(1, 2), F(1, 6), F(1, 9), F(1, 9), F(1, 9)], None),
)


def timed_bequest_families():
    """The other bequest families of the matrix: a gift, an excess bequest refused, depth, branches."""
    return [
        ('ex. 1', ex1()),
        ('gift', ex2(amount=EX2_TOTAL, gifts=[('N1', 1000)])),
        ('within part', ex2(amount=EX2_TOTAL, bequests=[('N1', 7056)])),
        ('depth', doc([('X', 'son', 'alive'), ('S', 'son', 'died_before_or_with'),
                       ('P', 'son_of_son', 'died_before_or_with'), ('GG', 'son_of_son_of_son', 'alive')], ['X'],
                      [('parent_of', 'S', 'P'), ('parent_of', 'P', 'GG')])),
        ('separate branches', doc([('L', 'son', 'alive'), ('S', 'son', 'died_before_or_with'),
                                   ('A', 'son_of_son', 'alive'), ('D', 'daughter', 'died_before_or_with'),
                                   ('B', 'daughter_of_daughter', 'alive')], ['L'],
                                  [('parent_of', 'S', 'A'), ('parent_of', 'D', 'B')])),
    ]


def presented(document, locale='fr', amount=None):
    """A family presented from the real file, as the preview serves it (names are not sent)."""
    resolved = c.resolve_basis(PIN, {('ma', '2004-02-05'): 'maliki'})
    out = p.outcome(answer_all(c.parse_family(filled(document, MA)), MA), resolved, MA)
    name, version_label = country_label('ma', '2004-02-05', locale)
    return p.present(out, resolved, locale, None, country={
        'name': name, 'version_label': version_label, 'beta': True, 'citations': load_data()['citations']})


class FileTests(SimpleTestCase):
    def test_path_id_and_version_agree(self):
        data = load_data()
        self.assertEqual((VERSION_PATH.parent.name, VERSION_PATH.stem), (data['id'], data['version']))
        self.assertEqual((data['schema_version'], data['id'], data['version'], data['default_school'],
                          data['default_currency']), (1, 'ma', '2004-02-05', 'maliki', 'MAD'))

    def test_the_exact_rules_settings_and_beta(self):
        data = load_data()
        self.assertEqual(data['settings'], {})
        self.assertEqual(data['rules'], {
            'grandfather_with_siblings': 'shares_with_malikiyya', 'akdariyya': True, 'mushtaraka': True,
            'malikiyya_disputed': False, 'spouse_radd': 'included', 'radd_position': 'radd',
            'distant_kin': 'excluded', 'bequest_method': 'two_phase', 'bequest_lines': 'sons_and_daughters',
            'bequest_son_line_depth': 'unlimited', 'bequest_daughter_line_depth': 1,
            'bequest_ancestor_blocking': 'own_descendants', 'bequest_excluded_if_heir': True,
            'bequest_cap': 'one_third', 'bequest_split': 'male_double',
            'bequest_offsets': 'credit_and_top_up_with_approval', 'bequest_competing': 'proportional'})
        for key, value in data['rules'].items():
            self.assertEqual(MA.rules[key], value)
        self.assertEqual(dict(MA.settings), {'sect': 'not_asked', 'pregnancy': 'refused', 'killing': 'refused',
                                             'mixed_religion': 'refused', 'unknown_death_order': 'refused',
                                             'no_heirs': 'refused'})
        self.assertIsNone(data['reviewed_by'])
        self.assertIsNone(data['reviewed_on'])
        with open(VERSION_PATH, 'rb') as handle:
            self.assertNotIn('reviewed_by', tomllib.load(handle))
        self.assertEqual((MA.school, MA.default_currency), ('maliki', 'MAD'))
        self.assertIsNotNone(MA.bequest)

    def test_citations(self):
        citations = load_data()['citations']
        articles = {'grandfather_with_siblings': '354', 'akdariyya': '361', 'malikiyya_disputed': '362',
                    'mushtaraka': '365', 'spouse_radd': '349', 'radd_position': '349', 'distant_kin': '349',
                    'bequest_method': '370', 'bequest_lines': '369', 'bequest_son_line_depth': '372',
                    'bequest_daughter_line_depth': '372', 'bequest_ancestor_blocking': '372',
                    'bequest_excluded_if_heir': '371', 'bequest_offsets': '371', 'bequest_cap': '369',
                    'bequest_split': '372', 'bequest_competing': '369'}
        for key, article in articles.items():
            self.assertEqual(citations[key], {'statute_id': STATUTE, 'article': article, 'checked_on': CITED_ON}, key)
        self.assertEqual(citations['father_blocks_his_mother'], {'gap_school': 'maliki'})
        self.assertEqual(citations['gap_provision'], {'statute_id': STATUTE, 'article': '400', 'checked_on': CITED_ON})
        self.assertEqual(set(citations), set(articles) | {'father_blocks_his_mother', 'gap_provision'})
        self.assertEqual(set(ALL_RULE_SCHEMA) - set(citations), set())
        self.assertEqual(registry.citation_problems(load_data()), [])
        for locale in LOCALES:
            self.assertTrue(i18n.term(f'statute.{STATUTE}', locale))
        self.assertEqual(i18n.term(f'statute.{STATUTE}', 'en'), 'Moroccan Family Code (Law 70-03, 2004)')
        self.assertEqual(i18n.term(f'statute.{STATUTE}', 'fr'),
                         'Loi marocaine n° 70-03 portant Code de la famille (2004)')

    def test_the_checklist_is_unregistered_with_no_checks_and_open_blockers(self):
        with open(CHECKLIST_PATH, 'rb') as handle:
            checklist = tomllib.load(handle)
        self.assertIs(checklist['registered'], False)
        self.assertNotIn('checks', checklist)
        blockers = checklist['blockers']
        self.assertEqual({b['status'] for b in blockers}, {'open'})
        self.assertEqual([b['id'] for b in blockers], [
            'effective-date', 'official-arabic-text', 'art-372-lineage', 'phase-1-heir-mapping',
            'art-349-spouse-radd', 'art-371-accounting-and-approval', 'arts-369-302-proportional-sharing',
            'simultaneous-deaths', 'arts-362-363-reading', 'required-topics', 'moudawana-reform-recheck',
            'commentary-examples-known-answer'])
        self.assertTrue(all(isinstance(b['note'], str) and b['note'] for b in blockers))
        self.assertEqual(checklist['recheck_by'], '2027-01')

    def test_the_comments_record_the_source_and_what_is_not_statute_text(self):
        text = VERSION_PATH.read_text(encoding='utf-8')
        for fragment in ('70-03', 'BO 5184', '2004-02-05', 'agent choice', 'Art. 400', 'idpbarcelona.net',
                         'not on the text of the articles', 'not statute text', 'research check, not an owner check'):
            self.assertIn(fragment, text)


class CorrectedVersionTests(SimpleTestCase):
    """`2021-07-29`, the corrected version: what the owner's decisions of 2026-12-23 change.
    The other classes still load the first version."""
    PATH = ROOT / 'ma' / '2021-07-29.toml'

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.data = load_data(cls.PATH)
        cls.rules = parse_preset(cls.data)

    def test_only_three_rule_values_differ_from_the_first_version(self):
        changed = {key: value for key, value in self.data['rules'].items() if value != load_data()['rules'][key]}
        self.assertEqual(changed, {'bequest_excluded_if_heir': 'refused_if_no_share',
                                   'bequest_offsets': 'credit_own_and_top_up_with_approval',
                                   'bequest_competing': 'obligatory_first'})
        self.assertEqual(registry.citation_problems(self.data), [])
        self.assertEqual({key: self.data['citations'][key]['article'] for key in (
            'father_blocks_his_mother', 'bequest_competing', 'bequest_offsets', 'bequest_excluded_if_heir')},
            {'father_blocks_his_mother': '358', 'bequest_competing': '302', 'bequest_offsets': '371',
             'bequest_excluded_if_heir': '371'})

    def test_the_commentary_examples_still_match(self):
        for document, units, total in ((ex1(), EX1_UNITS, EX1_TOTAL), (ex2(), EX2_UNITS, EX2_TOTAL)):
            got = person_shares(run(document, self.rules))
            self.assertEqual({who: share * total for who, share in got.items()}, units)

    def test_a_gift_to_the_dead_daughter_is_neither_asked_nor_accepted(self):
        asked = filled(ex2(amount=EX2_TOTAL), self.rules)
        self.assertEqual({item['branch'] for item in asked['gifts']}, {'N1', 'N2', 'M'})
        self.assertIn('D', {item['branch'] for item in filled(ex2(amount=EX2_TOTAL), MA)['gifts']})
        self.assertEqual(run(ex2(amount=EX2_TOTAL, gifts=[('D', 7056)]), self.rules).status, 'refused')
        got = person_shares(run(ex2(amount=EX2_TOTAL, gifts=[('N1', 1000)]), self.rules))
        self.assertEqual((got['N1'], got['N2']), (F(6056, EX2_TOTAL), F(7056, EX2_TOTAL)))

    def test_a_will_above_the_part_is_still_refused(self):
        for amount, status in ((7056, 'calculated'), (7057, 'refused')):
            result = run(ex2(amount=EX2_TOTAL, bequests=[('N1', amount)]), self.rules)
            self.assertEqual(result.status, status)

    def test_a_grandson_left_with_nothing_shows_no_shares(self):
        def family_with(grandchild):
            return doc([('H', 'husband', 'alive'), ('F', 'father', 'alive'), ('M', 'mother', 'alive'),
                        ('A', 'daughter', 'alive'), ('B', 'daughter', 'alive'), ('S', 'son', 'died_before_or_with'),
                        ('G', grandchild, 'alive')], ['H', 'F', 'M', 'A', 'B', 'G'], [('parent_of', 'S', 'G')])
        refused = run(family_with('son_of_son'), self.rules)
        self.assertEqual((refused.status, refused.refusal, refused.allocations),
                         ('refused', 'heir_without_share_unsupported', ()))
        self.assertEqual(person_shares(run(family_with('son_of_son')))['G'], 0)  # the first version shows him 0
        self.assertEqual(person_shares(run(family_with('daughter_of_son'), self.rules))['G'], F(5, 48))

    def test_the_presented_bequest_text_does_not_mention_a_gift_to_the_parent(self):
        for locale in LOCALES:
            resolved = c.resolve_basis({**PIN, 'preset_version': '2021-07-29'}, {('ma', '2021-07-29'): 'maliki'})
            out = p.outcome(answer_all(c.parse_family(filled(ex2(), self.rules)), self.rules), resolved, self.rules)
            name, label = country_label('ma', '2021-07-29', locale)
            shown = p.present(out, resolved, locale, None, country={
                'name': name, 'version_label': label, 'beta': True, 'citations': self.data['citations']})
            split = [step['text'] for step in dump_presented_result(shown)['bequest']['steps'] if step['key'] == 'split']
            own = i18n.term('bequest.step.split_male_double_own_gifts', locale).split('{amount}')
            self.assertTrue(split and all(part in text for text in split for part in own), split)

    def test_registering_it_now_names_only_the_open_blockers(self):
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root) / 'ma'
            folder.mkdir()
            shutil.copy(self.PATH, folder)
            text = self.PATH.with_name('2021-07-29.checklist.toml').read_text(encoding='utf-8')
            self.assertIn('registered = false', text)
            (folder / '2021-07-29.checklist.toml').write_text(
                text.replace('registered = false', 'registered = true'), encoding='utf-8')
            still_open = [b['id'] for b in tomllib.loads(text)['blockers'] if b['status'] == 'open']
            reasons = [reason for _path, reason in Registry(root).problems_on(datetime.date(2026, 12, 23))]
            self.assertTrue(still_open)
            self.assertEqual(reasons, [f'registered but not eligible: blocker {name}: not closed with source, date and '
                                       'statute citation' for name in still_open])


class CommentaryExampleTests(SimpleTestCase):
    """The two examples under art. 370, with every per-person unit asserted."""

    def test_ex_2_a_male_deceased_is_49_960(self):
        result = run(ex2())
        self.assertEqual(result.status, 'calculated')
        shares = person_shares(result)
        self.assertEqual(set(shares), set(EX2_UNITS))
        for who, units in EX2_UNITS.items():
            with self.subTest(person=who):
                self.assertEqual(shares[who] * EX2_TOTAL, units)
        self.assertEqual((sum(shares.values()), result.unallocated), (1, 0))
        self.assertEqual({a.person for a in result.allocations if a.kind == 'bequest'}, {'N1', 'N2', 'M'})
        self.assertEqual(shares['N1'] + shares['N2'] + shares['M'], F(49, 960))
        evidence = proof_of(ex2())['obligatory_bequest']
        branch, = evidence['branches']
        # D's hypothetical share is 7/80; in her own estate the mother (the deceased's wife) takes 1/6, the husband 1/4
        # and the children 7/12 (her brothers and sister are blocked by her sons)
        self.assertEqual((branch['hypothetical'], branch['factor']),
                         ({'numerator': 7, 'denominator': 80}, {'numerator': 7, 'denominator': 12}))
        self.assertEqual(evidence['bequest'], {'numerator': 49, 'denominator': 960})
        self.assertEqual(F(7, 80) * F(7, 12), F(49, 960))
        self.assertLessEqual(F(49, 960), F(1, 3))
        self.assertEqual(evidence['excluded'], [])

    def test_ex_1_a_female_deceased_is_13_144(self):
        result = run(ex1())
        self.assertEqual(result.status, 'calculated')
        shares = person_shares(result)
        self.assertEqual(set(shares), set(EX1_UNITS))
        for who, units in EX1_UNITS.items():
            with self.subTest(person=who):
                self.assertEqual(shares[who] * EX1_TOTAL, units)
        self.assertEqual((sum(shares.values()), result.unallocated), (1, 0))
        self.assertEqual(sum(shares[g] for g in ('G1', 'G2', 'H1', 'H2')), F(13, 144))
        branch, = proof_of(ex1())['obligatory_bequest']['branches']
        # S's hypothetical share is 1/6; in his own estate the father (the deceased's husband) takes 1/6, the
        # maternal grandmother (the deceased's mother) 1/6, his wife 1/8 and his children 13/24
        self.assertEqual((branch['hypothetical'], branch['factor']),
                         ({'numerator': 1, 'denominator': 6}, {'numerator': 13, 'denominator': 24}))
        self.assertEqual(F(1, 6) * F(13, 24), F(13, 144))

    def test_the_wife_is_the_parent_of_the_grandchildren_only_in_the_phase_one_estate(self):
        # the wife and the other children still take their ordinary shares of the remainder (1 - 49/960)
        shares = person_shares(run(ex2()))
        remainder = 1 - F(49, 960)
        self.assertEqual(shares['W'], F(1, 8) * remainder)
        self.assertEqual(shares['S1'], 2 * shares['T'])  # sons take double a daughter

    def test_two_wives_are_refused(self):
        result = run(ex2(wives=2))
        self.assertEqual((result.status, result.refusal, result.allocations), ('refused', 'bequest_family_unsupported', ()))

    def test_maliki_school_gives_no_bequest(self):
        document = ex2()
        result = run(document, MALIKI, fill=False)
        self.assertNotIn('bequest', [a.kind for a in result.allocations])
        self.assertEqual(sum(a.share for a in result.allocations), 1)
        self.assertNotIn('obligatory_bequest', [s.step for s in result.steps])


class BequestRowTests(SimpleTestCase):
    """Each remaining bequest row runs on the real Morocco file."""

    def test_unmapped_kin_are_refused_without_a_son_and_ignored_with_one(self):
        def family_of(relationship, gender):
            row = {'id': 'G', 'gender': gender, 'name': None, 'relationship': relationship, 'status': 'alive',
                   'death_order': None}
            return doc([('L', 'son', 'alive'), ('S', 'son', 'died_before_or_with'), row, ('B', 'brother', 'alive')],
                       ['L', 'G', 'B'], [('parent_of', 'S', 'G')])
        refused = run(family_of('daughter_of_son', 'female'))
        self.assertEqual((refused.status, refused.refusal, refused.allocations), ('refused', 'bequest_family_unsupported', ()))
        calculated = run(family_of('son_of_son', 'male'))
        self.assertEqual(person_shares(calculated), {'L': F(2, 3), 'G': F(1, 3), 'B': F(0)})
        self.assertEqual(calculated.allocations[2].blocked_by, 'male_descendant')

    def test_a_gift_below_the_part_is_credited_and_topped_up(self):
        document = ex2(amount=EX2_TOTAL, gifts=[('N1', 1000)])
        result = run(document)
        got = person_shares(result)
        # the part is 7056 of 345600; the gift credits 1000 and the top-up pays the other 6056
        self.assertEqual((got['N1'], got['N2'], got['M']), (F(6056, EX2_TOTAL), F(7056, EX2_TOTAL), F(3528, EX2_TOTAL)))
        self.assertEqual(sum(got.values()), 1)
        row = next(r for r in proof_of(document)['obligatory_bequest']['beneficiaries'] if r['person'] == 'N1')
        self.assertEqual((row['credit'], row['top_up']),
                         ({'numerator': 5, 'denominator': 1728}, {'numerator': 757, 'denominator': 43200}))

    def test_a_bequest_above_the_part_is_refused_for_the_heirs_approval(self):
        result = run(ex2(amount=EX2_TOTAL, bequests=[('N1', 7057)]))
        self.assertEqual((result.status, result.refusal, result.allocations), ('refused', 'bequest_above_part_unsupported', ()))

    def test_a_bequest_equal_to_the_part_keeps_the_total(self):
        document = ex2(amount=EX2_TOTAL, bequests=[('N1', 7056)])
        result = run(document)
        got = person_shares(result)
        self.assertEqual(got['N1'] + got['N2'] + got['M'], F(49, 960))
        row = next(r for r in proof_of(document)['obligatory_bequest']['beneficiaries'] if r['person'] == 'N1')
        self.assertEqual((row['top_up'], row['final']), ({'numerator': 0, 'denominator': 1},
                                                         {'numerator': 49, 'denominator': 2400}))
        self.assertEqual(MA.rules['bequest_competing'], 'proportional')

    def test_a_grandchild_who_already_inherits_gets_no_bequest(self):
        document = doc([('S', 'son', 'died_before_or_with'), ('G', 'son_of_son', 'alive')], ['G'],
                       [('parent_of', 'S', 'G')])
        result = run(document)
        self.assertEqual(person_shares(result), {'G': F(1)})
        self.assertEqual((result.allocations[0].rule, result.allocations[0].kind), ('residuary', 'residue'))
        self.assertEqual(proof_of(document)['obligatory_bequest']['excluded'],
                         [{'person': 'G', 'branch': 'S', 'reason': 'heir'}])

    def test_depth(self):
        # the son's line is unlimited: a great-grandchild through a predeceased grandson qualifies at depth 2
        deep = doc([('X', 'son', 'alive'), ('S', 'son', 'died_before_or_with'), ('P', 'son_of_son', 'died_before_or_with'),
                    ('GG', 'son_of_son_of_son', 'alive')], ['X'], [('parent_of', 'S', 'P'), ('parent_of', 'P', 'GG')])
        result = run(deep)
        self.assertEqual(result.status, 'calculated')
        self.assertEqual(result.allocations[-1].person, 'GG')
        self.assertEqual(result.allocations[-1].kind, 'bequest')
        self.assertEqual(sum(person_shares(result).values()), 1)
        # the daughter's line stops at the first generation: no relationship exists below a daughter's child, so
        # the family is refused with no numbers
        daughters = doc([('X', 'son', 'alive'), ('D', 'daughter', 'died_before_or_with'),
                         ('D2', 'daughter_of_daughter', 'died_before_or_with'), ('C', 'son_of_daughter', 'alive')],
                        ['X'], [('parent_of', 'D', 'D2'), ('parent_of', 'D2', 'C')])
        refused = run(daughters)
        self.assertEqual((refused.status, refused.refusal, refused.allocations), ('refused', 'invalid_family', ()))
        first = doc([('X', 'son', 'alive'), ('D', 'daughter', 'died_before_or_with'), ('C', 'son_of_daughter', 'alive')],
                    ['X'], [('parent_of', 'D', 'C')])
        self.assertEqual(run(first).allocations[-1].kind, 'bequest')

    def test_unknown_offsets_refuse_with_no_numbers(self):
        result = run(ex2(amount=EX2_TOTAL), fill=False)
        self.assertEqual((result.status, result.refusal, result.allocations, result.unallocated),
                         ('refused', 'facts_required', (), None))

    def test_refused_facts(self):
        result = calculate(answer_all(c.parse_family(filled(ex2(), MA)), MA, killing=True), MA)
        self.assertEqual((result.status, result.refusal, result.allocations), ('refused', 'killing_unsupported', ()))
        for question in QUESTIONS:
            with self.subTest(question=question):
                refused = calculate(answer_all(family(['wife', 'son']), MA, **{question: True}), MA)
                self.assertEqual((refused.status, refused.refusal, refused.allocations),
                                 ('refused', f'{question}_unsupported', ()))

    def test_every_matrix_family_is_under_the_engine_budget(self):
        families = [(name, c.parse_family(filled(document, MA))) for name, document in
                    (('ex. 2', ex2()), *timed_bequest_families())]
        families += [(name, family(rels)) for name, rels, _expected, _maliki in ARTICLES]
        for name, fam in families:
            with self.subTest(row=name):
                fam = answer_all(fam, MA)
                started = time.perf_counter()
                calculate(fam, MA)
                self.assertLess((time.perf_counter() - started) * 1000, 200)


class ArticleRowTests(SimpleTestCase):
    def test_known_answers_and_the_maliki_comparison(self):
        for name, rels, expected, maliki in ARTICLES:
            with self.subTest(row=name):
                result = solved(MA, rels)
                self.assertEqual(result.status, 'calculated')
                self.assertEqual(by_person(result), expected)
                self.assertEqual(result.unallocated, 0)
                comparison = solved(MALIKI, rels)
                if isinstance(maliki, str):
                    self.assertEqual((comparison.status, comparison.refusal), ('refused', maliki))
                elif maliki is not None:
                    self.assertEqual(by_person(comparison), maliki)

    def test_the_radd_example_of_art_349_reduces_24_to_19(self):
        result = solved(MA, ['wife', 'maternal_grandmother', 'daughter'])
        self.assertEqual([a.school_rule for a in result.allocations], ['radd', 'radd', 'radd'])
        self.assertEqual(used_keys(result.allocations[0], 'wife'), ['spouse_radd'])
        self.assertEqual(used_keys(result.allocations[2], 'daughter'), ['radd_position'])
        self.assertEqual({3 + 4 + 12}, {19})
        self.assertIn('radd', [s.step for s in result.steps])

    def test_arts_362_363_name_the_grandfather_and_block_every_sibling(self):
        for name in ('art. 362', 'art. 363'):
            _name, rels, expected, _maliki = next(row for row in ARTICLES if row[0] == name)
            result = solved(MA, rels)
            grandfather = result.allocations[rels.index('grandfather')]
            self.assertEqual((grandfather.rule, grandfather.option, grandfather.kind),
                             ('grandfather_malikiyya', None, 'residue'))
            self.assertIn('malikiyya_disputed', used_keys(grandfather, 'grandfather'))
            for allocation, rel in zip(result.allocations, rels):
                if 'brother' in rel or 'sister' in rel:
                    self.assertEqual((allocation.kind, allocation.blocked_by), ('blocked', 'grandfather'))

    def test_the_other_grandfather_articles_keep_the_ordinary_maliki_answers(self):
        for name in ('art. 361', 'art. 360', 'art. 364', 'art. 365'):
            _name, rels, expected, _maliki = next(row for row in ARTICLES if row[0] == name)
            self.assertEqual(by_person(solved(MALIKI, rels)), expected)

    def test_distant_kin_are_never_heirs(self):
        result = solved(MA, ['daughter', 'maternal_grandfather'])
        self.assertEqual((by_person(result), [a.blocked_by for a in result.allocations]),
                         ([F(1), F(0)], [None, 'not_an_heir']))
        self.assertEqual(used_keys(result.allocations[1], 'maternal_grandfather'), ['distant_kin'])
        spouse = solved(MA, ['husband', 'maternal_aunt'])
        self.assertEqual((by_person(spouse), spouse.allocations[1].blocked_by), ([F(1), F(0)], 'not_an_heir'))
        only = solved(MA, ['maternal_uncle'])
        self.assertEqual((only.status, only.refusal, only.allocations), ('refused', 'no_heirs_unsupported', ()))
        self.assertEqual(solved(MALIKI, ['husband', 'maternal_aunt']).refusal, 'distant_kin_unsupported')

    def test_entry_order_does_not_change_a_relationships_share(self):
        for name, rels, expected, _maliki in ARTICLES:
            with self.subTest(row=name):
                self.assertEqual(by_person(solved(MA, list(reversed(rels)))), list(reversed(expected)))

    def test_the_other_country_rule_sets_are_unchanged(self):
        self.assertEqual(by_person(solved(SA, ['wife'])), [F(1)])
        self.assertEqual(by_person(solved(SA, ['wife', 'maternal_grandmother', 'daughter'])),
                         [F(1, 8), F(7, 32), F(21, 32)])


class CitationTests(SimpleTestCase):
    def statute(self, locale, article):
        return i18n.term('citation.statute', locale).format(
            statute=i18n.term(f'statute.{STATUTE}', locale), article=article)

    def sources(self, locale, rels, index):
        result = solved(MA, rels)
        return sources_of(locale, result.allocations[index], rels[index], load_data()['citations'], 'maliki')

    def test_deciding_rules_cite_the_article_in_every_locale(self):
        cases = (('349', ['wife', 'maternal_grandmother', 'daughter'], 0), ('349', ['wife'], 0),
                 ('349', ['daughter', 'maternal_grandfather'], 1),
                 ('354', ['grandfather', 'brother'], 1))
        for article, rels, index in cases:
            texts = set()
            for locale in LOCALES:
                with self.subTest(article=article, locale=locale, rels=rels, heir=index):
                    found = self.sources(locale, rels, index)
                    self.assertEqual([s['kind'] for s in found], ['statute'])
                    self.assertEqual(found[0]['text'], self.statute(locale, article))
                    texts.add(found[0]['text'])
            self.assertEqual(len(texts), 3)

    def test_the_codified_malikiyya_grandfather_cites_art_362(self):
        rels = ['husband', 'mother', 'grandfather', 'paternal_brother', 'maternal_brother', 'maternal_sister']
        for locale in LOCALES:
            with self.subTest(locale=locale):
                found = self.sources(locale, rels, 2)
                self.assertIn(self.statute(locale, '362'), [s['text'] for s in found])

    def test_an_heir_no_rule_decided_gets_the_maliki_gap_text_with_art_400(self):
        for locale in LOCALES:
            with self.subTest(locale=locale):
                found = self.sources(locale, ['wife', 'son'], 0)
                expected = i18n.term('citation.gap_school', locale).format(school=i18n.term('school.maliki', locale))
                context = i18n.term('citation.gap_provision', locale).format(
                    statute=i18n.term(f'statute.{STATUTE}', locale), article='400')
                self.assertEqual([(s['kind'], s['text'], s['context']) for s in found], [('gap', expected, context)])

    def test_the_bequest_sources_read_in_every_locale(self):
        for locale in LOCALES:
            with self.subTest(locale=locale):
                shown = presented(ex2(), locale)
                block = shown.bequest
                articles = {'bequest_lines': '369', 'bequest_method': '370', 'bequest_cap': '369',
                            'bequest_split': '372', 'bequest_offsets': '371', 'bequest_competing': '369'}
                self.assertEqual({s['key']: s['text'] for s in block['sources']},
                                 {key: self.statute(locale, article) for key, article in articles.items()})
                heirs = {h['person']: h for h in shown.evidence[0]['heirs']}
                self.assertEqual([s['key'] for s in heirs['N1']['sources']],
                                 ['bequest_lines', 'bequest_cap', 'bequest_split'])
        self.assertEqual(self.statute('en', '370'), 'Moroccan Family Code (Law 70-03, 2004), art. 370')
        self.assertEqual(self.statute('fr', '369'),
                         'Loi marocaine n° 70-03 portant Code de la famille (2004), art. 369')


class FixtureTests(SimpleTestCase):
    def test_the_french_fixture_equals_the_producer_output(self):
        produced = json.loads(json.dumps(dump_presented_result(presented(ex2(amount=EX2_TOTAL * 100), 'fr'))))
        notice = produced['notices'].pop(1)
        self.assertEqual(notice, {'code': 'country_notice', 'text': i18n.term('preset.ma.notice', 'fr')})
        self.assertEqual(json.loads(FIXTURE_PATH.read_text(encoding='utf-8')), produced)
        produced = dump_presented_result(presented(ex2(amount=EX2_TOTAL * 100), 'fr'))
        self.assertEqual(c.parse_presented_result(produced), presented(ex2(amount=EX2_TOTAL * 100), 'fr'))

    def test_the_fixture_shows_commentary_ex_2(self):
        shown = c.parse_presented_result(json.loads(FIXTURE_PATH.read_text(encoding='utf-8')))
        rows = {r['person']: r['share']['fraction'] for r in shown.rows}
        got = {k: F(v['numerator'], v['denominator']) for k, v in rows.items()}
        self.assertEqual(got, {who: F(units, EX2_TOTAL) for who, units in EX2_UNITS.items()})
        self.assertEqual((shown.locale, shown.direction), ('fr', 'ltr'))
        self.assertEqual((shown.basis.preset_id, shown.basis.preset_version), ('ma', '2004-02-05'))
        self.assertEqual(shown.bequest['share']['fraction'], {'numerator': 49, 'denominator': 960})
        self.assertIn('Loi marocaine n° 70-03 portant Code de la famille (2004), art. 370',
                      [s['text'] for s in shown.bequest['sources']])
        self.assertIn('country_beta', [n['code'] for n in shown.notices])


class GateTests(SimpleTestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)

    def test_the_repo_does_not_list_it_and_has_no_problems(self):
        production = Registry(ROOT)
        today = datetime.date.today()
        self.assertEqual(production.problems_on(today), ())
        self.assertNotIn('ma', [choice.id for choice in production.choices(today)])
        from engine.contracts import ContractError
        with self.assertRaises(ContractError) as caught:
            production.resolve('ma', '2004-02-05', today)
        self.assertEqual(caught.exception.code, 'preset_unavailable')

    def test_registered_with_no_checks_is_not_eligible_and_names_everything(self):
        folder = self.root / 'ma'
        folder.mkdir()
        shutil.copy(VERSION_PATH, folder / '2004-02-05.toml')
        text = CHECKLIST_PATH.read_text(encoding='utf-8').replace('registered = false', 'registered = true')
        (folder / '2004-02-05.checklist.toml').write_text(text, encoding='utf-8')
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
    """Make the default registry hold a temp copy of the real Morocco file with a synthetic passing checklist."""
    directory = tempfile.TemporaryDirectory()
    test.addCleanup(directory.cleanup)
    folder = Path(directory.name) / 'ma'
    folder.mkdir()
    shutil.copy(VERSION_PATH, folder / '2004-02-05.toml')
    (folder / '2004-02-05.checklist.toml').write_text(passing_checklist(), encoding='utf-8')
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


# the seven offsets of ex. 2: a gift to the daughter D and a gift and a bequest to each of her three children
SEVEN = (('gift', 'D'), ('gift', 'N1'), ('bequest', 'N1'), ('gift', 'N2'), ('bequest', 'N2'), ('gift', 'M'),
         ('bequest', 'M'))
UNITS = {'W': 4099500, 'S1': 6377000, 'S2': 6377000, 'S3': 6377000, 'S4': 6377000, 'T': 3188500, 'N1': 705600,
         'N2': 705600, 'M': 352800}


@override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=True)
class AppPathTests(InterviewHelpers, TransactionTestCase):
    NAME = 'Qadir Hiddenname'

    def setUp(self):
        super().setUp()
        from django.contrib.auth import get_user_model
        registry._build.cache_clear()
        self.addCleanup(registry._build.cache_clear)
        eligible_registry(self)
        self.owner = get_user_model().objects.create_user('ma-owner', password='pw-for-test-only')
        self.client.force_login(self.owner)
        self.logs = CaptureLogs()
        logging.getLogger().addHandler(self.logs)
        self.addCleanup(logging.getLogger().removeHandler, self.logs)

    def answer_facts(self, case):
        for question in QUESTIONS:
            response = self.send('patch', CASE_URL, {'case_id': case['id'], 'answer': {
                'question': question, 'person': None, 'value': False}})
            self.assertEqual(response.status_code, 200, response.content)

    def answer_child(self, case, child, **values):
        """The questions about a dead child: a husband or wife survives, and the deceased's spouse is the parent."""
        for question, value in {'child_spouse_alive': True, 'child_other_parent': False, **values}.items():
            response = self.send('patch', CASE_URL, {'case_id': case['id'], 'answer': {
                'question': question, 'person': child, 'value': value}})
            self.assertEqual(response.status_code, 200, response.content)

    def ex2_case(self, estate='345600', offsets=True):
        """Commentary ex. 2 pinned to Morocco, every fact answered (the daughter's husband survives), and every offset
        a confirmed zero."""
        case = self.ready()
        self.assertEqual(self.deceased(case, estate=estate).status_code, 200)
        self.assertEqual(self.heir(case, 'wife', name=self.NAME).status_code, 201)
        for relationship in ('son', 'son', 'son', 'son', 'daughter', 'daughter'):
            self.assertEqual(self.heir(case, relationship).status_code, 201)
        dead = self.live()['heirs'][6]['id']
        edit = self.send('put', f'{HEIRS_URL}{dead}/', {
            'case_id': case['id'], 'relationship': 'daughter', 'status': 'died_before_or_with'})
        self.assertEqual(edit.status_code, 200, edit.content)
        for relationship in ('son_of_daughter', 'son_of_daughter', 'daughter_of_daughter'):
            added = self.heir(self.live(), relationship, anchor=dead)
            self.assertEqual(added.status_code, 201, added.content)
        live = self.live()
        kids = [h['id'] for h in live['heirs'] if h['relationship'] in ('son_of_daughter', 'daughter_of_daughter')]
        ids = self.ids = {'D': dead, 'N1': kids[0], 'N2': kids[1], 'M': kids[2]}
        self.answer_facts(case)
        self.answer_child(case, dead)
        self.assertEqual(self.send('patch', CASE_URL, {'case_id': case['id'], 'basis': PIN}).status_code, 200)
        if offsets:
            for kind, who in SEVEN:
                response = self.send('patch', CASE_URL, {'case_id': case['id'], 'offset': {
                    'kind': kind, 'person': ids[who], 'amount': '0'}})
                self.assertEqual(response.status_code, 200, response.content)
        return self.live()

    def preview(self, case, locale='fr'):
        return self.client.get(f'/api/v1/case/preview/?case_id={case["id"]}', secure=True,
                               headers={'Accept-Language': locale})

    @staticmethod
    def fractions(body):
        return sorted((r['share']['fraction']['numerator'], r['share']['fraction']['denominator'])
                      for r in body['presented']['rows'])

    @staticmethod
    def article(locale, article='370'):
        return i18n.term('citation.statute', locale).format(
            statute=i18n.term(f'statute.{STATUTE}', locale), article=article)

    def assertEx2(self, body, locale):
        self.assertEqual(body['status'], 'available', body)
        presented_ = body['presented']
        expected = sorted((F(units, EX2_TOTAL).numerator, F(units, EX2_TOTAL).denominator)
                          for units in EX2_UNITS.values())
        self.assertEqual(self.fractions(body), expected)
        self.assertEqual((presented_['basis']['preset_id'], presented_['basis']['preset_version']),
                         ('ma', '2004-02-05'))
        self.assertIn('country_beta', [n['code'] for n in presented_['notices']])
        block = presented_['bequest']
        self.assertEqual((block['share']['fraction']['numerator'], block['share']['fraction']['denominator']),
                         (49, 960))
        sources = [s['text'] for s in block['sources']]
        self.assertIn(self.article(locale, '369'), sources)
        self.assertIn(self.article(locale, '370'), sources)
        self.assertEqual([r['kind'] for r in presented_['rows']].count('bequest'), 3)
        self.assertTrue(all(step['sources'] for step in block['steps']))

    def test_the_presets_list_has_ma_with_beta_in_every_locale(self):
        for locale in LOCALES:
            with self.subTest(locale=locale):
                response = self.client.get('/api/v1/presets/', secure=True, headers={'Accept-Language': locale})
                choices = response.json()['choices']
                self.assertEqual([(ch['preset_id'], ch['preset_version'], ch['beta']) for ch in choices],
                                 [('ma', '2004-02-05', True)])
                self.assertTrue(choices[0]['name'])

    def test_the_dead_daughters_questions_decide_the_shares(self):
        case = self.ex2_case()
        dead = self.ids['D']
        asked = [(f['question'], f['value']) for f in self.preview(case).json()['country_facts'] if f['person'] == dead]
        self.assertEqual(asked, [('child_spouse_alive', True), ('child_other_parent', False)])

        def block():
            return self.preview(case).json()['presented']['bequest']['share']['fraction']
        self.assertEqual(block(), {'numerator': 49, 'denominator': 960})
        self.answer_child(case, dead, child_spouse_alive=False)
        self.assertEqual(block(), {'numerator': 7, 'denominator': 96})
        for value, reason in ((None, 'facts_required'), (True, 'bequest_family_unsupported')):
            self.answer_child(case, dead, child_other_parent=value)
            body = self.preview(case).json()
            self.assertEqual((body['status'], body['reason'], body['presented']['rows']), ('unavailable', reason, []))
            # the question stays, so the answer can still be changed
            self.assertIn('child_other_parent', [f['question'] for f in body['country_facts']])

    def test_a_dead_childs_answers_need_a_dead_child_and_go_with_them(self):
        case = self.ex2_case(offsets=False)
        dead, living = self.ids['D'], self.live()['heirs'][0]['id']
        for question, person in (('child_spouse_alive', None), ('child_spouse_alive', living), ('killing', dead)):
            response = self.send('patch', CASE_URL, {'case_id': case['id'], 'answer': {
                'question': question, 'person': person, 'value': False}})
            self.assertEqual((response.status_code, response.json()['errors']), (400, {'person': 'invalid'}))
        from api import anonymous_case
        stored = {'heirs': [], 'deaths': [], 'died_before': [{'id': dead, 'relationship': 'daughter'}]}
        answers = [{'question': 'child_spouse_alive', 'person': dead, 'value': True},
                   {'question': 'killing', 'person': None, 'value': False}]
        self.assertEqual(len(anonymous_case._clean_answers(stored, answers)), 2)
        self.assertEqual(anonymous_case._clean_answers({**stored, 'died_before': []}, answers), answers[1:])

    def test_unknown_offsets_give_no_numbers(self):
        case = self.ex2_case(offsets=False)
        body = self.preview(case, 'en').json()
        self.assertEqual((body['status'], body['reason']), ('unavailable', 'facts_required'))
        self.assertEqual(body['presented']['rows'], [])

    def test_every_locale_shows_the_same_fractions_and_the_articles(self):
        case = self.ex2_case()
        for locale in LOCALES:
            with self.subTest(locale=locale):
                self.assertEx2(self.preview(case, locale).json(), locale)

    def test_the_served_french_preview_matches_the_presented_fixture(self):
        body = self.preview(self.ex2_case(), 'fr').json()
        fixture = json.loads(FIXTURE_PATH.read_text(encoding='utf-8'))
        self.assertEqual({r['share']['text'] for r in body['presented']['rows']},
                         {r['share']['text'] for r in fixture['rows']})
        self.assertEqual(body['presented']['bequest']['label'], fixture['bequest']['label'])
        self.assertEqual([s['text'] for s in body['presented']['bequest']['sources']],
                         [s['text'] for s in fixture['bequest']['sources']])
        amounts = {r['person']: r['amount']['amount_minor'] for r in body['presented']['rows']}
        self.assertEqual(sorted(amounts.values()), sorted(UNITS.values()))
        # 49/960 of 345,600.00 is 17,640.00
        self.assertEqual(body['presented']['bequest']['amount']['amount_minor'], 1764000)

    def test_save_reopen_and_share_keep_the_pin_and_the_shares(self):
        from api import sharing
        from api.models import SavedCase, ShareLink
        case = self.ex2_case()
        self.assertEqual(self.send('post', '/api/v1/saved-cases/', {'case_id': case['id'], 'name': 'MA'}).status_code,
                         201)
        row = SavedCase.objects.get()
        self.assertEqual(row.snapshot['basis'], PIN)
        self.send('post', CASE_URL, {'replace': True, 'case_id': case['id']})
        opened = self.send('post', f'/api/v1/saved-cases/{row.pk}/open/', {})
        self.assertEqual(opened.status_code, 200, opened.content)
        self.assertEqual(opened.json()['case']['basis'], PIN)
        self.assertEx2(self.preview(opened.json()['case'], 'fr').json(), 'fr')
        share, token = sharing.issue(row, ShareLink.PUBLIC, self.owner)
        for locale in LOCALES:
            with self.subTest(locale=locale):
                view = self.client.post('/api/v1/shares/view/', {'token': token}, format='json', secure=True,
                                        headers={**self.csrf(self.client), 'Accept-Language': locale})
                self.assertEqual(view.status_code, 200, view.content)
                self.assertEqual(view.json()['case']['country'], {'preset_id': 'ma', 'preset_version': '2004-02-05'})
                self.assertEx2(view.json()['preview'], locale)
        row.refresh_from_db()
        self.assertEqual(row.snapshot['basis'], PIN)

    def assertReport(self, html, body, locale):
        stamp = i18n.term('basis.country_stamp', locale).format(preset_id='ma', preset_version='2004-02-05')
        self.assertIn(escape(stamp), html)
        self.assertIn('ma 2004-02-05', html)
        self.assertIn(escape(i18n.term('basis.beta', locale)), html)
        self.assertIn(escape(self.article(locale, '369')), html)
        self.assertIn(escape(self.article(locale, '370')), html)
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

    def test_the_draft_and_shared_pdf_html_show_the_same_ex_2(self):
        from api import sharing
        from api.models import SavedCase, ShareLink
        from reports.report import render_html
        case = self.ex2_case()
        self.send('post', '/api/v1/saved-cases/', {'case_id': case['id'], 'name': 'MA'})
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

    def set_bequest(self, case, who, amount):
        response = self.send('patch', CASE_URL, {'case_id': case['id'], 'offset': {
            'kind': 'bequest', 'person': self.ids[who], 'amount': amount}})
        self.assertEqual(response.status_code, 200, response.content)

    def test_the_served_preview_carries_the_country_notice(self):
        case = self.ex2_case()
        others = {'ar': 'لجهات خيرية', 'en': 'other people or charities', 'fr': "d'œuvres caritatives"}
        for locale in ('ar', 'en', 'fr', 'ur', 'hi', 'id', 'ms', 'tr'):
            with self.subTest(locale=locale):
                text = i18n.term('preset.ma.notice', locale)
                self.assertIn(others.get(locale, '2004'), text)
                self.assertRegex(text, r'70[.-]03')
                notices = self.preview(case, locale).json()['presented']['notices']
                self.assertEqual(notices[1], {'code': 'country_notice', 'text': text})
                refusal = i18n.term('refusal.bequest_above_part_unsupported', locale)
                self.assertNotEqual(refusal, i18n.term('refusal.invalid_family', locale))

    def test_a_bequest_equal_to_the_part_is_available_and_one_unit_over_is_refused(self):
        case = self.ex2_case()
        self.set_bequest(case, 'N1', '7056')
        body = self.preview(case, 'fr').json()
        c.parse_presented_result(body['presented'])
        self.assertEx2(body, 'fr')  # 49/960 unchanged, and no top-up for him
        self.set_bequest(case, 'N1', '7056.01')
        body = self.preview(case, 'fr').json()
        self.assertEqual((body['status'], body['reason']), ('unavailable', 'bequest_above_part_unsupported'))
        self.assertEqual(body['presented']['rows'], [])
        c.parse_presented_result(body['presented'])
        self.assertEqual(self.client.get('/api/v1/reports/draft/', {'case_id': case['id']}, secure=True).status_code, 409)

    def served(self, gender, relationships):
        case = self.ready()
        self.assertEqual(self.deceased(case, gender=gender).status_code, 200)
        for relationship in relationships:
            self.assertEqual(self.heir(case, relationship).status_code, 201)
        self.answer_facts(case)
        self.assertEqual(self.send('patch', CASE_URL, {'case_id': case['id'], 'basis': PIN}).status_code, 200)
        body = self.preview(self.live(), 'fr').json()
        self.assertEqual(body['status'], 'available', body)
        shown = c.parse_presented_result(body['presented'])
        return body, None, shown

    def test_the_new_codes_travel_through_served_previews(self):
        body, _heirs, shown = self.served('female', ['husband', 'mother', 'grandfather', 'paternal_brother',
                                                     'maternal_brother', 'maternal_sister'])
        evidence = dump_presented_result(shown)['evidence'][0]['heirs']
        rules = [h['rule'] for h in evidence]
        grandfather = next(r for r in rules if r['code'] == 'grandfather_malikiyya')
        self.assertTrue(grandfather['text'])
        self.assertEqual(sorted(F(r['share']['fraction']['numerator'], r['share']['fraction']['denominator'])
                                for r in body['presented']['rows']),
                         sorted([F(0)] * 3 + [F(1, 6), F(1, 3), F(1, 2)]))
        self.assertEqual([h['blocked_by']['code'] for h in evidence if h['blocked_by']], ['grandfather'] * 3)
    def test_not_an_heir_travels_through_a_served_preview(self):
        body, _heirs, shown = self.served('male', ['wife', 'maternal_aunt'])
        evidence = dump_presented_result(shown)['evidence'][0]['heirs']
        blocked = [h for h in evidence if h['blocked_by']]
        self.assertEqual([h['blocked_by']['code'] for h in blocked], ['not_an_heir'])
        self.assertTrue(blocked[0]['blocked_by']['text'])
        self.assertEqual(sorted(F(r['share']['fraction']['numerator'], r['share']['fraction']['denominator'])
                                for r in body['presented']['rows']), [F(0), F(1)])

    def test_a_refused_fact_gives_no_numbers_and_a_409_pdf(self):
        case = self.ex2_case()
        self.send('patch', CASE_URL, {'case_id': case['id'], 'answer': {
            'question': 'killing', 'person': None, 'value': True}})
        body = self.preview(case, 'en').json()
        self.assertEqual((body['status'], body['reason']), ('unavailable', 'killing_unsupported'))
        self.assertEqual(body['presented']['rows'], [])
        self.assertEqual(self.client.get('/api/v1/reports/draft/', {'case_id': case['id']}, secure=True).status_code, 409)

    def test_a_school_switch_removes_the_bequest(self):
        case = self.ex2_case()
        self.send('patch', CASE_URL, {'case_id': case['id'], 'madhab': 'maliki'})
        body = self.preview(case, 'en').json()
        self.assertEqual(body['status'], 'available', body)
        self.assertIsNone(body['presented']['bequest'])

    def test_logs_carry_no_names_or_answers(self):
        case = self.ex2_case()
        self.preview(case, 'en')
        self.preview(case, 'fr')
        self.assertTrue(self.logs.lines)
        text = '\n'.join(self.logs.lines)
        self.assertNotIn('Hiddenname', text)
        self.assertNotIn('killing', text)
        self.assertNotIn('sunni', text)


@override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=True)
class FiftyHeirBudgetTests(InterviewHelpers, TransactionTestCase):
    def test_fifty_heirs_pinned_to_ma_preview_under_a_second_at_p95(self):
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
        for question in ('child_spouse_alive', 'child_other_parent'):
            case = harness.write(client, case, 'PATCH', '', {
                'answer': {'question': question, 'person': karim, 'value': False}})
        for kind, who in (('gift', 'K'), ('gift', 'G'), ('bequest', 'G'), ('gift', 'H'), ('bequest', 'H')):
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
