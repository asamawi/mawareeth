"""Lebanon Sunni preset 2025-05-01, tested against the real version file.

The expectations follow Supreme Sunni Islamic Council Decision 13/2025 (arts. 391-448) and the decisions in
_bmad-output/implementation-artifacts/lb-go-live-review-sheet.md. `PUBLISHED` holds the code's own worked examples
(arts. 441 and 442). The tests load the file through `tomllib` and `engine.parse_preset` (or the registry), never a
hand-built copy. The corpus parity sweep runs every family of `core_families()` and `families()` (no sampling).

Lebanon equals the Hanafi School wherever Hanafi allocates the whole estate. A Hanafi rest (for example a lone spouse)
refuses with `no_heirs_unsupported`, and distant kin, which the Hanafi School here refuses, share by ranked classes."""
import datetime
import logging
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
from api.tests import CASE_URL, InterviewHelpers
from engine.contracts.family import Answer
from engine import calculate, evaluate, fact_questions, parse_preset, required_facts, school_rule_set
from engine.tests.corpus import build_family, core_families, families as corpus_families
from engine.rule_set import RULE_SCHEMA
from engine.tests.test_core import answer_all, family, family_document
from presentation.citations import sources_of
from presets import registry
from presets.registry import REQUIRED_TOPICS, Registry
from presets.test_saudi import CaptureLogs

ROOT = Path(settings.BASE_DIR) / 'presets'
VERSION = '2025-05-01'
VERSION_PATH = ROOT / 'lb' / f'{VERSION}.toml'
CHECKLIST_PATH = ROOT / 'lb' / f'{VERSION}.checklist.toml'
OLD_CHECKLIST_PATH = ROOT / 'lb' / '2011-08-29.checklist.toml'
CODE = 'lb_family_code_13_2025'
COURTS_LAW = 'lb_sharia_courts_1962'
PIN = {'kind': 'country', 'preset_id': 'lb', 'preset_version': VERSION}
LOCALES = ('ar', 'en', 'fr')
ALL_LOCALES = tuple(i18n.published_codes())
QUESTIONS = ('other_law', 'pregnancy', 'killing', 'mixed_religion', 'unknown_death_order')
TODAY = datetime.date(2026, 12, 31)
GAZETTE_BLOCKER = 'official-gazette-text'
BLOCKERS = [
    GAZETTE_BLOCKER, 'effective-date-2025-05-01', 'sources-of-law-order', 'share-rules', 'lone-spouse-radd',
    'distant-kin', 'obligatory-bequest-absence', 'sect-boundary', 'miri-land', 'foreign-property', 'required-topics',
    'texts-owner-review']
ARTICLES = {
    'grandfather_with_siblings': (CODE, '411, 415, 424'), 'akdariyya': (CODE, '411'),
    'father_blocks_his_mother': (CODE, '403, 413'), 'malikiyya_disputed': (CODE, '411'),
    'spouse_radd': (CODE, '392, 442'), 'radd_position': (CODE, '393, 442'),
    'distant_kin': (CODE, '443, 444, 445, 446, 447, 448'), 'sect': (COURTS_LAW, '242'), 'other_law': (COURTS_LAW, '18'),
    'pregnancy': (CODE, '435'), 'killing': (CODE, '394'), 'mixed_religion': (CODE, '394'),
    'unknown_death_order': (CODE, '439'), 'no_heirs': (CODE, '393'), 'gap_provision': (CODE, '452')}


def load_data():
    with open(VERSION_PATH, 'rb') as handle:
        data = tomllib.load(handle)
    for key in registry.REVIEW_KEYS:
        data.setdefault(key, None)
    return data


LB = parse_preset(load_data())
HANAFI = school_rule_set('hanafi')


def solved(rule_set, rels):
    return calculate(answer_all(family(rels), rule_set), rule_set)


def by_person(result):
    return [a.share for a in result.allocations]


def linked(rels, parents, parent_relationship):
    """A family whose heirs `parents` maps (heir index -> dead parent id) descend from a predeceased person."""
    doc = family_document(rels)
    for pid in sorted(set(parents.values())):
        doc['persons'].append({'id': pid, 'gender': 'female' if parent_relationship == 'daughter' else 'male',
                               'name': None, 'relationship': parent_relationship,
                               'status': 'died_before_or_with', 'death_order': None})
    for index, pid in parents.items():
        doc['edges'].append({'kind': 'parent_of', 'from': pid, 'to': f'h{index}'})
    from engine import contracts
    return contracts.parse_family(doc)


# Matrix rows: (name, relationships, LB shares, LB blocked_by).
ROWS = (
    ('grandfather with brother', ['grandfather', 'brother'], [F(1), F(0)], [None, 'grandfather']),
    ('no mushtaraka', ['husband', 'mother', 'maternal_brother', 'maternal_brother', 'brother'],
     [F(1, 2), F(1, 6), F(1, 6), F(1, 6), F(0)], [None] * 5),
    ('daughters and agnates', ['daughter', 'uncle'], [F(1, 2), F(1, 2)], [None, None]),
    ('no 1959 equality', ['son', 'daughter'], [F(2, 3), F(1, 3)], [None, None]),
    ('radd', ['wife', 'daughter'], [F(1, 8), F(7, 8)], [None, None]),
    ('father and his mother', ['father', 'paternal_grandmother'], [F(1), F(0)], [None, 'father']),
    ('grandfather and the fathers mother', ['grandfather', 'paternal_grandmother'], [F(5, 6), F(1, 6)], [None, None]),
    ('akdariyya family', ['husband', 'mother', 'grandfather', 'sister'], [F(1, 2), F(1, 3), F(1, 6), F(0)],
     [None, None, None, 'grandfather']),
)

# The worked examples the code publishes: (article, relationships, shares).
PUBLISHED = (
    ('441', ['husband', 'sister', 'sister'], [F(3, 7), F(2, 7), F(2, 7)]),
    ('441', ['husband', 'sister', 'sister', 'mother'], [F(3, 8), F(1, 4), F(1, 4), F(1, 8)]),
    ('441', ['husband', 'sister', 'sister', 'mother', 'maternal_brother'],
     [F(3, 9), F(2, 9), F(2, 9), F(1, 9), F(1, 9)]),
    ('441', ['husband', 'sister', 'sister', 'mother', 'maternal_brother', 'maternal_brother'],
     [F(3, 10), F(2, 10), F(2, 10), F(1, 10), F(1, 10), F(1, 10)]),
    ('441', ['wife', 'sister', 'sister', 'mother'], [F(3, 13), F(4, 13), F(4, 13), F(2, 13)]),
    ('441', ['wife', 'sister', 'sister', 'mother', 'maternal_brother'],
     [F(3, 15), F(4, 15), F(4, 15), F(2, 15), F(2, 15)]),
    ('441', ['wife', 'sister', 'sister', 'mother', 'maternal_brother', 'maternal_brother'],
     [F(3, 17), F(4, 17), F(4, 17), F(2, 17), F(2, 17), F(2, 17)]),
    ('441', ['wife', 'daughter', 'daughter', 'mother', 'father'],
     [F(3, 27), F(8, 27), F(8, 27), F(4, 27), F(4, 27)]),
    ('442', ['daughter', 'daughter'], [F(1, 2), F(1, 2)]),
    ('442', ['sister', 'sister'], [F(1, 2), F(1, 2)]),
    ('442', ['paternal_grandmother', 'maternal_grandmother'], [F(1, 2), F(1, 2)]),
    ('442', ['paternal_grandmother', 'maternal_sister'], [F(1, 2), F(1, 2)]),
    ('442', ['mother', 'maternal_brother', 'maternal_sister'], [F(1, 3), F(1, 3), F(1, 3)]),
    ('442', ['daughter', 'daughter_of_son'], [F(3, 4), F(1, 4)]),
    ('442', ['daughter', 'mother'], [F(3, 4), F(1, 4)]),
    ('442', ['daughter', 'daughter', 'mother'], [F(2, 5), F(2, 5), F(1, 5)]),
    ('442', ['daughter', 'daughter_of_son', 'mother'], [F(3, 5), F(1, 5), F(1, 5)]),
    ('442', ['sister', 'mother'], [F(3, 5), F(2, 5)]),
    ('442', ['sister', 'maternal_sister', 'maternal_sister'], [F(3, 5), F(1, 5), F(1, 5)]),
    ('442', ['husband', 'daughter', 'daughter', 'daughter'], [F(1, 4)] * 4),
    ('442', ['wife', 'paternal_grandmother', 'maternal_sister', 'maternal_sister'], [F(1, 4)] * 4),
)

# Arts. 443-447: (relationships, dead daughter by heir index, shares).
DISTANT = (
    (['son_of_daughter', 'daughter_of_daughter'], {0: 'd0', 1: 'd0'}, [F(2, 3), F(1, 3)]),
    (['son_of_daughter', 'daughter_of_daughter'], {0: 'd0', 1: 'd1'}, [F(2, 3), F(1, 3)]),
    (['son_of_daughter', 'paternal_aunt'], {0: 'd0'}, [F(1), F(0)]),
    (['son_of_daughter', 'maternal_grandfather'], {0: 'd0'}, [F(1), F(0)]),
    (['maternal_grandfather', 'paternal_aunt'], {}, [F(1), F(0)]),
    (['paternal_aunt', 'maternal_uncle'], {}, [F(2, 3), F(1, 3)]),
    (['maternal_uncle', 'maternal_aunt'], {}, [F(2, 3), F(1, 3)]),
    (['paternal_aunt', 'maternal_uncle', 'maternal_aunt'], {}, [F(2, 3), F(2, 9), F(1, 9)]),
    (['wife', 'paternal_aunt', 'maternal_uncle'], {}, [F(1, 4), F(1, 2), F(1, 4)]),
)


def statute_text(locale, statute, article):
    return i18n.term('citation.statute', locale).format(statute=i18n.term(f'statute.{statute}', locale), article=article)


def gap_context(locale):
    return i18n.term('citation.gap_provision', locale).format(statute=i18n.term(f'statute.{CODE}', locale), article='452')


def expected_source(locale, key):
    """(kind, text, context) of a rule key's source, or of an heir no switchable rule decided (`key` None)."""
    if key in ARTICLES:
        return 'statute', statute_text(locale, *ARTICLES[key]), None
    text = i18n.term('citation.gap_school', locale).format(school=i18n.term('school.hanafi', locale))
    return 'gap', text, gap_context(locale)


class FileTests(SimpleTestCase):
    def test_path_id_and_version_agree(self):
        data = load_data()
        self.assertEqual((VERSION_PATH.parent.name, VERSION_PATH.stem), (data['id'], data['version']))
        self.assertEqual((data['schema_version'], data['id'], data['version'], data['default_school'],
                          data['default_currency']), (1, 'lb', VERSION, 'hanafi', 'LBP'))

    def test_settings_rules_and_beta(self):
        data = load_data()
        self.assertEqual(data['settings'], {'sect': 'sunni_only', 'other_law': 'refused'})
        self.assertEqual(data['rules'], dict(LB.rules))
        self.assertIsNone(data['reviewed_by'])
        self.assertIsNone(data['reviewed_on'])
        with open(VERSION_PATH, 'rb') as handle:
            raw = tomllib.load(handle)
        self.assertNotIn('reviewed_by', raw)
        self.assertNotIn('reviewed_on', raw)
        self.assertEqual(dict(LB.settings), {'sect': 'sunni_only', 'other_law': 'refused', 'pregnancy': 'refused', 'killing': 'refused',
                                             'mixed_religion': 'refused', 'unknown_death_order': 'refused',
                                             'no_heirs': 'refused'})
        self.assertEqual(dict(LB.rules), {**HANAFI.rules, 'distant_kin': 'ranked_classes'})
        self.assertEqual(dict(LB.rules), {
            'grandfather_with_siblings': 'blocks', 'mushtaraka': False, 'father_blocks_his_mother': True,
            'malikiyya_disputed': False, 'radd_position': 'radd', 'akdariyya': False, 'spouse_radd': 'excluded',
            'distant_kin': 'ranked_classes'})

    def test_citations(self):
        citations = load_data()['citations']
        self.assertEqual(citations.pop('mushtaraka'), {'gap_school': 'hanafi'})
        self.assertEqual(citations, {key: {'statute_id': statute, 'article': article, 'checked_on': '2026-12-26'}
                                     for key, (statute, article) in ARTICLES.items()})
        self.assertEqual(set(RULE_SCHEMA) - set(citations), {'mushtaraka'})
        self.assertEqual(registry.citation_problems(load_data()), [])

    def test_the_checklist_is_registered_with_every_owner_check_and_no_open_blocker(self):
        with open(CHECKLIST_PATH, 'rb') as handle:
            checklist = tomllib.load(handle)
        self.assertIs(checklist['registered'], True)
        expected = {key: 'gap_fallback' if 'gap_school' in citation else 'approved'
                    for key, citation in load_data()['citations'].items()}
        expected |= dict.fromkeys(REQUIRED_TOPICS, 'approved')
        checks = checklist['checks']
        self.assertEqual(len(checks), 22)
        self.assertEqual({c['key']: c['outcome'] for c in checks}, expected)
        for check in checks:
            self.assertEqual((check['evidence'], check['checked_by'], check['checked_on']),
                             ('official', 'owner', datetime.date(2026, 12, 26)), check['key'])
        self.assertEqual(checklist['recheck_by'], '2027-06')
        self.assertTrue(checklist['recheck_trigger'])
        blockers = checklist['blockers']
        self.assertEqual([b['id'] for b in blockers], BLOCKERS)
        self.assertEqual([b['id'] for b in blockers if b['status'] != 'closed'], [])
        self.assertIn('read by the owner on 2026-12-26', blockers[0]['source'])
        self.assertTrue(all(isinstance(b['note'], str) and b['note'] for b in blockers))
        for blocker in blockers:
            self.assertIn('lb-go-live-review-sheet.md', blocker['source'], blocker['id'])
            self.assertIn('statute_id', load_data()['citations'][blocker['citation']], blocker['id'])

    def test_the_old_version_is_marked_superseded_and_stays_off(self):
        self.assertIn('never to be registered', OLD_CHECKLIST_PATH.read_text(encoding='utf-8'))
        with open(OLD_CHECKLIST_PATH, 'rb') as handle:
            self.assertIs(tomllib.load(handle)['registered'], False)

    def test_the_header_comment(self):
        text = VERSION_PATH.read_text(encoding='utf-8')
        for words in ('Decision 13/2025', 'Gazette no. 19', 'not an owner check', 'Replaces 2011-08-29'):
            self.assertIn(words, text)

    def test_the_wording_is_the_decided_one_and_pending(self):
        self.assertEqual(i18n.term(f'statute.{CODE}', 'ar'), 'نظام أحكام الأسرة للمحاكم الشرعية السنية في لبنان '
                         '(قرار المجلس الشرعي الإسلامي الأعلى رقم 13/2025)')
        for words in ('2025 family code', 'Hanafi', 'Miri land', 'outside Lebanon', 'missing heirs or wills', 'nieces'):
            self.assertIn(words, i18n.term('preset.lb.notice', 'en'))
        self.assertIn('Druze', i18n.term('refusal.sect_other_religion', 'en'))
        for locale in ALL_LOCALES:
            for key in ('preset.lb.notice', f'statute.{CODE}', 'refusal.sect_other_religion',
                        'refusal.other_law_unsupported_lb'):
                with self.subTest(locale=locale, key=key):
                    self.assertEqual(i18n.catalog(locale).terms[key].review, 'pending')


class ArithmeticTests(SimpleTestCase):
    def test_known_answers_and_blocking(self):
        for name, rels, expected, blocked in ROWS:
            with self.subTest(row=name):
                result = solved(LB, rels)
                self.assertEqual(result.status, 'calculated')
                self.assertEqual(by_person(result), expected)
                self.assertEqual([a.blocked_by for a in result.allocations], blocked)
                self.assertEqual(result.unallocated, 0)
                self.assertEqual(sum(by_person(result)), 1)

    def test_every_row_equals_hanafi(self):
        for name, rels, *_ in ROWS:
            with self.subTest(row=name):
                lb, hanafi = solved(LB, rels), solved(HANAFI, rels)
                self.assertEqual([(a.share, a.blocked_by) for a in lb.allocations],
                                 [(a.share, a.blocked_by) for a in hanafi.allocations])

    def test_a_lone_spouse_refuses_while_hanafi_leaves_a_rest(self):
        result = solved(LB, ['wife'])
        self.assertEqual((result.status, result.refusal, result.allocations), ('refused', 'no_heirs_unsupported', ()))
        hanafi = solved(HANAFI, ['wife'])
        self.assertEqual((by_person(hanafi), hanafi.unallocated), ([F(1, 4)], F(3, 4)))

    def test_distant_kin_share_by_ranked_classes_where_hanafi_refuses(self):
        for rels, dead, expected in DISTANT:
            with self.subTest(rels=rels, dead=dead):
                document = linked(rels, dead, 'daughter')
                result = calculate(answer_all(document, LB), LB)
                self.assertEqual((result.status, by_person(result), result.unallocated), ('calculated', expected, 0))
                self.assertEqual(calculate(answer_all(document, HANAFI), HANAFI).refusal, 'distant_kin_unsupported')

    def test_the_codes_own_examples(self):
        for article, rels, expected in PUBLISHED:
            with self.subTest(article=article, rels=rels):
                result = solved(LB, rels)
                self.assertEqual((result.status, by_person(result), result.unallocated), ('calculated', expected, 0))

    def test_a_predeceased_sons_children_are_blocked_by_a_living_son(self):
        fam = answer_all(linked(['son', 'son_of_son'], {1: 'p0'}, 'son'), LB)
        result = calculate(fam, LB)
        self.assertEqual(result.status, 'calculated')
        self.assertEqual(by_person(result), [F(1), F(0)])
        self.assertEqual([a.blocked_by for a in result.allocations], [None, 'son'])
        self.assertEqual(len(result.allocations), 2)
        hanafi = calculate(answer_all(linked(['son', 'son_of_son'], {1: 'p0'}, 'son'), HANAFI), HANAFI)
        self.assertEqual([(a.share, a.blocked_by) for a in result.allocations],
                         [(a.share, a.blocked_by) for a in hanafi.allocations])

    def test_entry_order_does_not_change_a_relationships_share(self):
        for name, rels, *_ in ROWS:
            with self.subTest(row=name):
                forward, backward = solved(LB, rels), solved(LB, list(reversed(rels)))
                self.assertEqual((forward.status, backward.status), ('calculated', 'calculated'))
                got, back = {}, {}
                for a, rel in zip(forward.allocations, rels, strict=True):
                    got.setdefault(rel, []).append(a.share)
                for a, rel in zip(backward.allocations, reversed(rels), strict=True):
                    back.setdefault(rel, []).append(a.share)
                self.assertEqual({k: sorted(v) for k, v in got.items()}, {k: sorted(v) for k, v in back.items()})

    def test_corpus_parity_with_hanafi(self):
        """Same shares as Hanafi, except that a Hanafi rest (for example a lone spouse) refuses with
        `no_heirs_unsupported` under Lebanon; distant kin,
        which Hanafi refuses here, take the whole estate; any other Hanafi refusal is the same refusal."""
        checked = 0
        for sex, types in (*core_families(), *corpus_families()):
            fam = build_family(sex, types)
            hanafi = calculate(answer_all(fam, HANAFI), HANAFI)
            lb = calculate(answer_all(fam, LB), LB)
            checked += 1
            if hanafi.refusal == 'distant_kin_unsupported':
                self.assertEqual((lb.status, lb.unallocated, sum(by_person(lb))), ('calculated', 0, 1), types)
            elif hanafi.status == 'refused':
                self.assertEqual((lb.status, lb.refusal), ('refused', hanafi.refusal), types)
            elif hanafi.unallocated != 0:
                self.assertEqual((lb.status, lb.refusal, lb.allocations), ('refused', 'no_heirs_unsupported', ()), types)
            else:
                self.assertEqual(lb.status, 'calculated', types)
                self.assertEqual([(a.share, a.blocked_by) for a in lb.allocations],
                                 [(a.share, a.blocked_by) for a in hanafi.allocations], types)
        self.assertGreater(checked, 500)

    def test_the_sect_boundary(self):
        for value, refusal in (('shia', 'sect_shia_unsupported'), ('other_religion', 'sect_other_religion'),
                               ('unknown', 'sect_unknown')):
            with self.subTest(sect=value):
                result = calculate(answer_all(family(['wife', 'son']), LB, sect=value), LB)
                self.assertEqual((result.status, result.refusal, result.allocations), ('refused', refusal, ()))
        fam = family(['wife', 'son'])
        fam = replace(fam, answers=tuple(Answer(q, None, False) for q in QUESTIONS))
        result = calculate(fam, LB)
        self.assertEqual((result.status, result.refusal, result.allocations), ('refused', 'facts_required', ()))
        self.assertEqual([f.question for f in required_facts(fam, LB)], ['sect'])

    def test_facts_are_asked_in_order(self):
        questions = fact_questions(family(['wife', 'son']), LB)
        self.assertEqual([f.question for f in questions], ['sect', *QUESTIONS])

    def test_each_situation_refuses_with_no_numbers(self):
        for question in QUESTIONS:
            with self.subTest(question=question):
                fam = answer_all(family(['wife', 'son']), LB, **{question: True})
                result = calculate(fam, LB)
                self.assertEqual((result.status, result.refusal, result.allocations),
                                 ('refused', f'{question}_unsupported', ()))

    def test_evaluate_runs_on_the_real_rule_set(self):
        evaluation = evaluate(answer_all(family(['grandfather', 'brother']), LB), LB)
        self.assertEqual(evaluation.result.status, 'calculated')

    def test_every_matrix_family_is_under_the_engine_budget(self):
        for name, rels, *_ in ROWS:
            with self.subTest(row=name):
                fam = answer_all(family(rels), LB)
                started = time.perf_counter()
                calculate(fam, LB)
                self.assertLess((time.perf_counter() - started) * 1000, 200)


class CitationTests(SimpleTestCase):
    def test_every_calculated_heir_is_cited_to_the_code_or_its_gap_article(self):
        citations = load_data()['citations']
        seen = set()
        for name, rels, *_ in ROWS:
            result = solved(LB, rels)
            for index, (allocation, rel) in enumerate(zip(result.allocations, rels)):
                for locale in LOCALES:
                    with self.subTest(row=name, heir=index, locale=locale):
                        found = sources_of(locale, allocation, rel, citations, 'hanafi')
                        self.assertTrue(found)
                        for source in found:
                            seen.add(source['key'])
                            self.assertEqual((source['kind'], source['text'], source['context']),
                                             expected_source(locale, source['key']))
        self.assertTrue({None, 'grandfather_with_siblings', 'mushtaraka', 'father_blocks_his_mother',
                         'radd_position'} <= seen, seen)

    def test_a_relative_shut_out_by_nearer_heirs_cites_the_distant_kin_articles(self):
        allocation = solved(LB, ['son', 'son_of_daughter']).allocations[1]
        self.assertEqual(allocation.blocked_by, 'heirs')
        for locale in LOCALES:
            with self.subTest(locale=locale):
                found = sources_of(locale, allocation, 'son_of_daughter', load_data()['citations'], 'hanafi')
                self.assertEqual([(s['key'], s['kind'], s['text'], s['context']) for s in found],
                                 [('distant_kin', *expected_source(locale, 'distant_kin'))])

    def test_the_other_law_refusal_is_lebanons_and_the_uaes_stays(self):
        import presentation as p
        from engine import contracts as c
        for preset_id, key in (('lb', 'refusal.other_law_unsupported_lb'), ('ae', 'refusal.other_law_unsupported')):
            basis = {'kind': 'country', 'preset_id': preset_id, 'preset_version': VERSION}
            resolved = c.resolve_basis(basis, {(preset_id, VERSION): 'hanafi'})
            out = p.outcome(answer_all(family(['wife', 'son']), LB, other_law=True), resolved, LB)
            for locale in ALL_LOCALES:
                with self.subTest(preset=preset_id, locale=locale):
                    shown = p.present(out, resolved, locale, None, country={
                        'name': 'X', 'version_label': 'Y', 'beta': True, 'citations': load_data()['citations']})
                    self.assertEqual([(r['reason'], r['text']) for r in shown.refusals],
                                     [('other_law_unsupported', i18n.term(key, locale))])
        self.assertNotIn('UAE', i18n.term('refusal.other_law_unsupported_lb', 'en'))


class GateTests(SimpleTestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)

    def test_the_repo_lists_only_the_corrected_version_as_beta_and_has_no_problems(self):
        production = Registry(ROOT)
        today = datetime.date.today()
        self.assertEqual(production.problems_on(today), ())
        self.assertEqual([(c.version, c.beta) for c in production.choices(today) if c.id == 'lb'], [(VERSION, True)])
        self.assertEqual(production.resolve('lb', VERSION, today).id, 'lb')
        from engine.contracts import ContractError
        with self.assertRaises(ContractError) as caught:
            production.resolve('lb', '2011-08-29', today)
        self.assertEqual(caught.exception.code, 'preset_unavailable')

    def write(self, text):
        folder = self.root / 'lb'
        folder.mkdir(exist_ok=True)
        shutil.copy(VERSION_PATH, folder / f'{VERSION}.toml')
        (folder / f'{VERSION}.checklist.toml').write_text(text, encoding='utf-8')
        return Registry(self.root)

    def test_registered_with_no_checks_is_not_eligible_and_names_everything(self):
        real = CHECKLIST_PATH.read_text(encoding='utf-8')
        built = self.write('registered = true\n' + real[real.index('[[blockers]]'):])
        self.assertEqual(built.choices(TODAY), [])
        reasons = [reason for _, reason in built.problems_on(TODAY)]
        for key in (*load_data()['citations'], *REQUIRED_TOPICS):
            self.assertTrue(any(r.startswith(f'registered but not eligible: {key}:') for r in reasons), key)
        self.assertEqual(len(reasons), len(load_data()['citations']) + len(REQUIRED_TOPICS))

    def test_the_real_checklist_passes_the_gate_and_an_open_blocker_stops_it(self):
        text = CHECKLIST_PATH.read_text(encoding='utf-8')
        built = self.write(text)
        self.assertEqual(built.problems_on(TODAY), ())
        self.assertEqual([(v.id, v.version, v.beta) for v in built.choices(TODAY)], [('lb', VERSION, True)])
        reasons = [reason for _, reason in self.write(text.replace('status = "closed"', 'status = "open"', 1)).problems_on(TODAY)]
        self.assertEqual(len(reasons), 1, reasons)
        self.assertIn(GAZETTE_BLOCKER, reasons[0])


def passing_checklist():
    """A synthetic checklist for the temp registry only: an owner check on every key and topic, no blockers."""
    out = ['registered = true']
    for key, citation in load_data()['citations'].items():
        outcome = 'gap_fallback' if 'gap_school' in citation else 'approved'
        out.append(f'[[checks]]\nkey = "{key}"\nevidence = "official"\nchecked_by = "owner"\noutcome = "{outcome}"\n'
                   f'checked_on = 2026-11-30\n')
    for topic in REQUIRED_TOPICS:
        out.append(f'[[checks]]\nkey = "{topic}"\nevidence = "official"\nchecked_by = "owner"\noutcome = "approved"\n'
                   f'checked_on = 2026-11-30\n')
    return '\n'.join(out)


def eligible_registry(test):
    """Make the default registry hold a temp copy of the real LB file with a synthetic passing checklist."""
    directory = tempfile.TemporaryDirectory()
    test.addCleanup(directory.cleanup)
    folder = Path(directory.name) / 'lb'
    folder.mkdir()
    shutil.copy(VERSION_PATH, folder / f'{VERSION}.toml')
    (folder / f'{VERSION}.checklist.toml').write_text(passing_checklist(), encoding='utf-8')
    built = Registry(directory.name)
    test.assertEqual(built.problems_on(datetime.date.today()), ())
    patcher = patch('presets.registry.default_registry', return_value=built)
    patcher.start()
    test.addCleanup(patcher.stop)
    return built


@override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=True)
class AppPathTests(InterviewHelpers, TransactionTestCase):
    NAME = 'Qadir Hiddenname'

    def setUp(self):
        super().setUp()
        from django.contrib.auth import get_user_model
        registry._build.cache_clear()
        self.addCleanup(registry._build.cache_clear)
        eligible_registry(self)
        self.owner = get_user_model().objects.create_user('lb-owner', password='pw-for-test-only')
        self.client.force_login(self.owner)
        self.logs = CaptureLogs()
        logging.getLogger().addHandler(self.logs)
        self.addCleanup(logging.getLogger().removeHandler, self.logs)

    def answer(self, case, question, value):
        response = self.send('patch', CASE_URL, {'case_id': case['id'], 'answer': {
            'question': question, 'person': None, 'value': value}})
        self.assertEqual(response.status_code, 200, response.content)

    def pinned(self, sect='sunni', relationships=('grandfather', 'brother')):
        case = self.ready()
        for index, relationship in enumerate(relationships):
            extra = {'name': self.NAME} if index == 0 else {}
            self.assertEqual(self.heir(case, relationship, **extra).status_code, 201)
        response = self.send('patch', CASE_URL, {'case_id': case['id'], 'basis': PIN})
        self.assertEqual(response.status_code, 200, response.content)
        if sect is not None:
            self.answer(case, 'sect', sect)
        for question in QUESTIONS:
            self.answer(case, question, False)
        return case

    def preview(self, case, locale='en'):
        return self.client.get(f'/api/v1/case/preview/?case_id={case["id"]}', secure=True,
                               headers={'Accept-Language': locale})

    def fractions(self, body):
        return [(r['share']['fraction']['numerator'], r['share']['fraction']['denominator'])
                for r in body['presented']['rows']]

    def assertCitedAndBeta(self, body, locale):
        self.assertEqual(body['status'], 'available')
        self.assertEqual(self.fractions(body), [(1, 1), (0, 1)])
        presented = body['presented']
        self.assertEqual((presented['basis']['preset_id'], presented['basis']['preset_version']),
                         ('lb', VERSION))
        self.assertIn('country_beta', [n['code'] for n in presented['notices']])
        heirs = presented['evidence'][0]['heirs']
        self.assertEqual(len(heirs), 2)
        for heir in heirs:
            self.assertTrue(heir['sources'])
            for source in heir['sources']:
                self.assertEqual((source['kind'], source['text'], source['context']),
                                 expected_source(locale, source['key']))
        self.assertIn('grandfather_with_siblings', [s['key'] for heir in heirs for s in heir['sources']])

    def test_the_presets_list_has_lb_with_beta_in_every_locale(self):
        names = set()
        for locale in i18n.published_codes():
            with self.subTest(locale=locale):
                response = self.client.get('/api/v1/presets/', secure=True, headers={'Accept-Language': locale})
                choices = response.json()['choices']
                self.assertEqual([(c['preset_id'], c['preset_version'], c['beta']) for c in choices],
                                 [('lb', VERSION, True)])
                self.assertTrue(choices[0]['name'])
                self.assertTrue(choices[0]['version_label'])
                if locale in LOCALES:
                    names.add(choices[0]['name'])
        self.assertEqual(len(names), 3)

    def test_preview_shows_the_shares_the_article_and_beta_in_every_locale(self):
        case = self.pinned()
        for locale in LOCALES:
            with self.subTest(locale=locale):
                body = self.preview(case, locale).json()
                self.assertCitedAndBeta(body, locale)

    def test_country_facts_list_sect_first(self):
        case = self.pinned()
        body = self.preview(case).json()
        self.assertEqual([f['question'] for f in body['country_facts']], ['sect', *QUESTIONS])
        self.assertEqual(body['country_facts'][0]['options'], ['sunni', 'shia', 'other_religion', 'unknown'])
        self.assertEqual(body['country_facts'][0]['value'], 'sunni')

    def test_a_sect_change_refuses_without_moving_the_pin(self):
        case = self.pinned()
        for value, reason in (('shia', 'sect_shia_unsupported'), ('other_religion', 'sect_other_religion'),
                              ('unknown', 'sect_unknown')):
            with self.subTest(sect=value):
                self.answer(case, 'sect', value)
                body = self.preview(case).json()
                self.assertEqual((body['status'], body['reason']), ('unavailable', reason))
                self.assertEqual(body['presented']['rows'], [])
                self.assertNotIn('shares', body)
                notice = {'code': 'country_notice', 'text': i18n.term('preset.lb.notice', 'en')}
                self.assertEqual(body['presented']['notices'].count(notice), 1)
                self.assertEqual(self.live()['basis'], PIN)
        self.answer(case, 'sect', 'sunni')
        self.assertEqual(self.fractions(self.preview(case).json()), [(1, 1), (0, 1)])
        self.assertEqual(self.live()['basis'], PIN)

    def test_another_law_refuses_with_lebanons_own_text(self):
        case = self.pinned()
        self.answer(case, 'other_law', True)
        for locale in LOCALES:
            with self.subTest(locale=locale):
                body = self.preview(case, locale).json()
                self.assertEqual((body['status'], body['reason'], body['presented']['rows']),
                                 ('unavailable', 'other_law_unsupported', []))
                self.assertEqual([r['text'] for r in body['presented']['refusals']],
                                 [i18n.term('refusal.other_law_unsupported_lb', locale)])

    def test_save_reopen_and_share_keep_the_pin_answers_and_shares(self):
        from api import sharing
        from api.models import SavedCase, ShareLink
        case = self.pinned()
        self.assertEqual(self.send('post', '/api/v1/saved-cases/', {'case_id': case['id'], 'name': 'LB'}).status_code, 201)
        row = SavedCase.objects.get()
        self.assertEqual(row.snapshot['basis'], PIN)
        self.assertIn({'question': 'sect', 'person': None, 'value': 'sunni'}, row.snapshot['family']['answers'])
        self.send('post', CASE_URL, {'replace': True, 'case_id': case['id']})
        opened = self.send('post', f'/api/v1/saved-cases/{row.pk}/open/', {})
        self.assertEqual(opened.status_code, 200, opened.content)
        self.assertEqual(opened.json()['case']['basis'], PIN)
        reopened = self.live()
        self.assertIn('sunni', [a['value'] for a in reopened['answers']])
        self.assertEqual(self.fractions(self.preview(opened.json()['case']).json()), [(1, 1), (0, 1)])
        share, token = sharing.issue(row, ShareLink.PUBLIC, self.owner)
        for locale in LOCALES:
            with self.subTest(locale=locale):
                view = self.client.post('/api/v1/shares/view/', {'token': token}, format='json', secure=True,
                                        headers={**self.csrf(self.client), 'Accept-Language': locale})
                self.assertEqual(view.status_code, 200, view.content)
                self.assertEqual(view.json()['case']['country'], {'preset_id': 'lb', 'preset_version': VERSION})
                self.assertCitedAndBeta(view.json()['preview'], locale)
        row.refresh_from_db()
        self.assertEqual(row.snapshot['basis'], PIN)

    def test_the_shared_pdf_html_shows_the_stamp_beta_article_and_share(self):
        from api import sharing
        from api.models import SavedCase, ShareLink
        from reports.report import render_html
        case = self.pinned()
        self.send('post', '/api/v1/saved-cases/', {'case_id': case['id'], 'name': 'LB'})
        share, token = sharing.issue(SavedCase.objects.get(), ShareLink.PUBLIC, self.owner)
        for locale in LOCALES:
            with self.subTest(locale=locale):
                with patch('reports.views.render_pdf', side_effect=lambda c, b: render_html(c, b).encode()):
                    response = self.client.post('/api/v1/shares/report/', {'token': token}, format='json', secure=True,
                                                headers={**self.csrf(self.client), 'Accept-Language': locale})
                self.assertEqual(response.status_code, 200)
                html = response.content.decode()
                stamp = i18n.term('basis.country_stamp', locale).format(preset_id='lb', preset_version=VERSION)
                self.assertIn(escape(stamp), html)
                self.assertIn(f'lb {VERSION}', html)
                self.assertIn(escape(i18n.term('basis.beta', locale)), html)
                self.assertIn(escape(statute_text(locale, *ARTICLES['grandfather_with_siblings'])), html)
                from reports.tests import RenderedReport
                body = self.preview(case, locale).json()
                rows = RenderedReport(html).tables[0]
                self.assertIn(body['presented']['rows'][0]['share']['text'], rows[1][2][1])

    def test_an_unknown_sect_saved_case_shows_no_shares_and_no_pdf(self):
        from api import sharing
        from api.models import SavedCase, ShareLink
        case = self.pinned(sect='unknown')
        self.assertEqual(self.send('post', '/api/v1/saved-cases/', {'case_id': case['id'], 'name': 'LB'}).status_code, 201)
        share, token = sharing.issue(SavedCase.objects.get(), ShareLink.PUBLIC, self.owner)
        view = self.client.post('/api/v1/shares/view/', {'token': token}, format='json', secure=True,
                                headers=self.csrf(self.client))
        self.assertEqual(view.status_code, 200, view.content)
        shown = view.json()['preview']
        self.assertEqual((shown['status'], shown['reason']), ('unavailable', 'sect_unknown'))
        self.assertEqual(shown['presented']['rows'], [])
        response = self.client.get('/api/v1/reports/draft/', {'case_id': case['id']}, secure=True)
        self.assertEqual(response.status_code, 409, response.content)
        report = self.client.post('/api/v1/shares/report/', {'token': token}, format='json', secure=True,
                                  headers=self.csrf(self.client))
        self.assertEqual(report.status_code, 409, report.content)

    def test_logs_carry_no_names_or_answers(self):
        case = self.pinned()
        self.preview(case)
        self.preview(case, 'ar')
        self.answer(case, 'sect', 'shia')
        self.preview(case)
        self.answer(case, 'sect', 'other_religion')
        self.preview(case)
        self.assertTrue(self.logs.lines)
        text = '\n'.join(self.logs.lines)
        for word in ('Hiddenname', 'sunni', 'shia', 'other_religion'):
            self.assertNotIn(word, text)


@override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=True)
class FiftyHeirBudgetTests(InterviewHelpers, TransactionTestCase):
    def test_fifty_heirs_pinned_to_lb_preview_under_a_second_at_p95(self):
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
        client, case = harness.build('fifty_compare')
        self.assertEqual(len(case['heirs']), 50)
        case = harness.write(client, case, 'PATCH', '', {'basis': PIN})
        for question, value in (('sect', 'sunni'), *((q, False) for q in QUESTIONS)):
            case = harness.write(client, case, 'PATCH', '', {
                'answer': {'question': question, 'person': None, 'value': value}})
        durations = []
        for _ in range(20):
            started = time.perf_counter()
            response, _, _ = harness.request(client, 'GET', f'/api/v1/case/preview/?case_id={case["id"]}')
            durations.append((time.perf_counter() - started) * 1000)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()['status'], 'available')
        durations.sort()
        self.assertLess(durations[18], 1000)
