"""Story 14.8: the Saudi Arabia preset, tested against the real version file.

Every Saudi expectation is derived from research [8] and the official text the owner checked on 2026-12-23. The tests load
`presets/sa/2022-06-17.toml` through `tomllib` and `engine.parse_preset` (or the registry), never a hand-built copy."""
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
from api.tests import CASE_URL, InterviewHelpers
from engine import calculate, evaluate, fact_questions, parse_preset, required_facts, school_rule_set
from engine.rule_set import RULE_SCHEMA
from engine.tests.test_core import answer_all, family
from presentation.citations import sources_of
from presets import registry
from presets.registry import REQUIRED_TOPICS, Registry

ROOT = Path(settings.BASE_DIR) / 'presets'
VERSION_PATH = ROOT / 'sa' / '2022-06-17.toml'
CHECKLIST_PATH = ROOT / 'sa' / '2022-06-17.checklist.toml'
PIN = {'kind': 'country', 'preset_id': 'sa', 'preset_version': '2022-06-17'}
LOCALES = ('ar', 'en', 'fr')
QUESTIONS = ('pregnancy', 'killing', 'mixed_religion', 'unknown_death_order')
TODAY = datetime.date(2026, 12, 23)
SUPERSEDED_CHECKLIST_PATH = ROOT / 'sa' / '2022-06-18.checklist.toml'
# the same rules with arts. 234-236 cited for distant kin; not registered
NEW_VERSION_PATH = ROOT / 'sa' / '2025-02-21.toml'
NEW_CHECKLIST_PATH = ROOT / 'sa' / '2025-02-21.checklist.toml'


def load_data():
    with open(VERSION_PATH, 'rb') as handle:
        data = tomllib.load(handle)
    for key in registry.REVIEW_KEYS:
        data.setdefault(key, None)
    return data


def sa_rules():
    return parse_preset(load_data())


SA = sa_rules()
HANBALI = school_rule_set('hanbali')
SHAFII = school_rule_set('shafii')


def solved(rule_set, rels):
    """The calculated result of a family with every yes/no fact answered false."""
    result = calculate(answer_all(family(rels), rule_set), rule_set)
    return result


def by_person(result):
    return [a.share for a in result.allocations]


# Matrix rows: (name, relationships, SA shares, SA blocked_by, Hanbali outcome).
# derived from research [8] art. N; checked at the owner gate
ROWS = (
    ('art. 212', ['grandfather', 'brother'], [F(1), F(0)], [None, 'grandfather'], [F(1, 2), F(1, 2)]),
    ('akdariyya family', ['husband', 'mother', 'grandfather', 'sister'],
     [F(1, 2), F(1, 3), F(1, 6), F(0)], [None, None, None, 'grandfather'],
     [F(9, 27), F(6, 27), F(8, 27), F(4, 27)]),
    ('art. 227', ['husband', 'mother', 'maternal_brother', 'maternal_brother', 'brother'],
     [F(1, 2), F(1, 6), F(1, 6), F(1, 6), F(0)], [None] * 5,
     [F(1, 2), F(1, 6), F(1, 6), F(1, 6), F(0)]),
    ('art. 231(1)', ['wife', 'daughter'], [F(1, 8), F(7, 8)], [None, None], [F(1, 8), F(7, 8)]),
    ('art. 231(2)', ['wife'], [F(1)], [None], [F(1, 4)]),
)
DISTANT = (
    ('arts. 232-236 children of one daughter', ['son_of_daughter', 'daughter_of_daughter'], [F(1, 2), F(1, 2)]),
    ('arts. 232-236 wife and daughter son', ['wife', 'son_of_daughter'], [F(1, 4), F(3, 4)]),
    # the 14.3 cross-class and nearer-in-class families, derived from research [8] arts. 232-236
    ('cross class', ['daughter_of_daughter', 'maternal_grandfather'], [F(3, 4), F(1, 4)]),
    ('cross class aunt uncle', ['paternal_aunt', 'maternal_uncle'], [F(2, 3), F(1, 3)]),
    ('nearer in class', ['maternal_grandfather', 'maternal_uncle', 'maternal_aunt'], [F(1), F(0), F(0)]),
    ('same class', ['maternal_uncle', 'maternal_aunt'], [F(1, 2), F(1, 2)]),
)


class FileTests(SimpleTestCase):
    def test_path_id_and_version_agree(self):
        data = load_data()
        self.assertEqual((VERSION_PATH.parent.name, VERSION_PATH.stem), (data['id'], data['version']))
        self.assertEqual((data['schema_version'], data['id'], data['version'], data['default_school'],
                          data['default_currency']), (1, 'sa', '2022-06-17', 'hanbali', 'SAR'))

    def test_settings_rules_and_beta(self):
        data = load_data()
        self.assertEqual(data['settings'], {})
        self.assertEqual(data['rules'], {
            'grandfather_with_siblings': 'blocks', 'akdariyya': False, 'mushtaraka': False,
            'spouse_radd': 'last', 'distant_kin': 'tanzil_equal', 'radd_position': 'radd'})
        self.assertIsNone(data['reviewed_by'])
        self.assertIsNone(data['reviewed_on'])
        with open(VERSION_PATH, 'rb') as handle:
            self.assertNotIn('reviewed_by', tomllib.load(handle))
        self.assertEqual(dict(SA.settings), {'sect': 'not_asked', 'pregnancy': 'refused', 'killing': 'refused',
                                             'mixed_religion': 'refused', 'unknown_death_order': 'refused',
                                             'no_heirs': 'refused'})
        for key, value in data['rules'].items():
            self.assertEqual(SA.rules[key], value)

    def test_citations(self):
        citations = load_data()['citations']
        articles = {'grandfather_with_siblings': '212', 'akdariyya': '212', 'mushtaraka': '227',
                    'radd_position': '231', 'spouse_radd': '231', 'distant_kin': '235',
                    'father_blocks_his_mother': '214', 'malikiyya_disputed': '212', 'pregnancy': '240',
                    'killing': '200', 'mixed_religion': '202', 'unknown_death_order': '203', 'no_heirs': '237',
                    'gap_provision': '251'}
        for key, article in articles.items():
            self.assertEqual(citations[key], {'statute_id': 'sa_psl_m73', 'article': article,
                                              'checked_on': '2026-12-23'}, key)
        self.assertEqual(set(citations), set(articles))
        self.assertEqual(set(RULE_SCHEMA) - set(citations), set())
        self.assertEqual(registry.citation_problems(load_data()), [])

    def test_the_checklist_is_registered_with_owner_checks_and_closed_blockers(self):
        with open(CHECKLIST_PATH, 'rb') as handle:
            checklist = tomllib.load(handle)
        self.assertIs(checklist['registered'], True)
        checks = checklist['checks']
        self.assertEqual([c['key'] for c in checks], [*load_data()['citations'], *REQUIRED_TOPICS])
        self.assertEqual({(c['evidence'], c['checked_by'], c['checked_on'], c['outcome']) for c in checks},
                         {('official', 'owner', datetime.date(2026, 12, 23), 'approved')})
        blockers = checklist['blockers']
        self.assertEqual({b['status'] for b in blockers}, {'closed'})
        self.assertEqual([b['id'] for b in blockers], [
            'effective-date-official-source', 'official-text-and-article-numbers', 'apostasy',
            'obligatory-bequest-absence', 'regulations-2025-effects', 'distant-kin-membership-and-cross-class-fractions',
            'hanbali-gap-default', 'killing-accidental-estate-vs-diya', 'unborn-medical-report-reserve',
            'simultaneous-deaths-no-mutual-inheritance', 'religion-bar', 'unknown-owner-property'])
        self.assertTrue(all(isinstance(b['note'], str) and b['note'] for b in blockers))

    def test_the_comment_says_checked_on_is_the_owner_check(self):
        text = VERSION_PATH.read_text(encoding='utf-8')
        self.assertIn('laws.boe.gov.sa', text)
        self.assertIn("the date of the owner's check", text)

    def test_the_superseded_version_stays_unregistered_and_has_the_same_rules(self):
        with open(SUPERSEDED_CHECKLIST_PATH, 'rb') as handle:
            self.assertIs(tomllib.load(handle)['registered'], False)
        with open(ROOT / 'sa' / '2022-06-18.toml', 'rb') as handle:
            old = parse_preset({'reviewed_by': None, 'reviewed_on': None, **tomllib.load(handle)})
        self.assertEqual((dict(old.rules), dict(old.settings)), (dict(SA.rules), dict(SA.settings)))


class ArithmeticTests(SimpleTestCase):
    def test_known_answers_and_blocking(self):
        for name, rels, expected, blocked, _ in ROWS:
            with self.subTest(row=name):
                result = solved(SA, rels)
                self.assertEqual(result.status, 'calculated')
                self.assertEqual(by_person(result), expected)
                self.assertEqual([a.blocked_by for a in result.allocations], blocked)
                self.assertEqual(sum(by_person(result)) + result.unallocated, 1)
                self.assertEqual(result.unallocated, 0)

    def test_rule_keys_of_the_deciding_rules(self):
        from presentation.citations import used_keys
        keys = {name: [used_keys(a, r) for a, r in zip(solved(SA, rels).allocations, rels)]
                for name, rels, *_ in ROWS}
        self.assertEqual(keys['art. 212'], [['grandfather_with_siblings']] * 2)
        self.assertEqual(keys['akdariyya family'][2:], [['grandfather_with_siblings']] * 2)
        self.assertEqual(keys['art. 227'][2:], [['mushtaraka']] * 3)
        self.assertEqual(keys['art. 231(1)'], [[], ['radd_position']])
        self.assertEqual(keys['art. 231(2)'], [['spouse_radd']])

    def test_against_hanbali(self):
        for name, rels, _, _, hanbali in ROWS:
            with self.subTest(row=name):
                result = solved(HANBALI, rels)
                self.assertEqual(by_person(result), hanbali)
        # distinguishing rows differ from SA, regression rows agree
        differs = {name: by_person(solved(SA, rels)) != by_person(solved(HANBALI, rels))
                   for name, rels, *_ in ROWS}
        self.assertEqual(differs, {'art. 212': True, 'akdariyya family': True, 'art. 227': False,
                                   'art. 231(1)': False, 'art. 231(2)': True})
        self.assertEqual(solved(HANBALI, ['wife']).unallocated, F(3, 4))

    def test_art_227_differs_from_shafii(self):
        rels = ['husband', 'mother', 'maternal_brother', 'maternal_brother', 'brother']
        self.assertEqual(by_person(solved(SHAFII, rels)), [F(1, 2), F(1, 6), F(1, 9), F(1, 9), F(1, 9)])
        self.assertNotEqual(by_person(solved(SHAFII, rels)), by_person(solved(SA, rels)))

    def test_distant_kin(self):
        for name, rels, expected in DISTANT:
            with self.subTest(row=name):
                result = solved(SA, rels)
                self.assertEqual(result.status, 'calculated')
                self.assertEqual(by_person(result), expected)
                self.assertEqual(result.unallocated, 0)
                hanbali = solved(HANBALI, rels)
                self.assertEqual((hanbali.status, hanbali.refusal), ('refused', 'distant_kin_unsupported'))

    def test_distant_kin_rows_cite_only_the_distant_kin_rule_and_block_only_by_nearer_kin(self):
        from presentation.citations import used_keys
        for name, rels, expected in DISTANT:
            with self.subTest(row=name):
                result = solved(SA, rels)
                for a, rel, share in zip(result.allocations, rels, expected):
                    if rel == 'wife':
                        continue
                    if share > 0:
                        self.assertEqual(used_keys(a, rel), ['distant_kin'])
                        self.assertIsNone(a.blocked_by)
                    else:
                        self.assertEqual(a.blocked_by, 'nearer_distant_kin')

    def test_nearer_distant_kin_blocks(self):
        result = solved(SA, ['maternal_grandfather', 'maternal_uncle', 'maternal_aunt'])
        self.assertEqual([a.blocked_by for a in result.allocations], [None, 'nearer_distant_kin', 'nearer_distant_kin'])

    def test_entry_order_does_not_change_a_relationships_share(self):
        for name, rels, *_ in (*ROWS, *DISTANT):
            with self.subTest(row=name):
                forward = solved(SA, rels)
                backward = solved(SA, list(reversed(rels)))
                got = {}
                for a, rel in zip(forward.allocations, rels):
                    got.setdefault(rel, []).append(a.share)
                back = {}
                for a, rel in zip(backward.allocations, reversed(rels)):
                    back.setdefault(rel, []).append(a.share)
                self.assertEqual({k: sorted(v) for k, v in got.items()}, {k: sorted(v) for k, v in back.items()})

    def test_facts_are_required_before_any_number(self):
        fam = family(['wife', 'son'])
        questions = fact_questions(fam, SA)
        self.assertEqual([f.question for f in questions], list(QUESTIONS))
        self.assertNotIn('sect', [f.question for f in questions])
        result = calculate(fam, SA)
        self.assertEqual((result.status, result.refusal, result.allocations), ('refused', 'facts_required', ()))
        self.assertTrue(required_facts(fam, SA))

    def test_each_situation_refuses_with_no_numbers(self):
        for question in QUESTIONS:
            with self.subTest(question=question):
                fam = answer_all(family(['wife', 'son']), SA, **{question: True})
                result = calculate(fam, SA)
                self.assertEqual((result.status, result.refusal, result.allocations),
                                 ('refused', f'{question}_unsupported', ()))

    def test_evaluate_runs_on_the_real_rule_set(self):
        evaluation = evaluate(answer_all(family(['grandfather', 'brother']), SA), SA)
        self.assertEqual(evaluation.result.status, 'calculated')

    def test_every_matrix_family_is_under_the_engine_budget(self):
        for name, rels, *_ in (*ROWS, *DISTANT):
            with self.subTest(row=name):
                fam = answer_all(family(rels), SA)
                started = time.perf_counter()
                calculate(fam, SA)
                self.assertLess((time.perf_counter() - started) * 1000, 200)


class CitationTests(SimpleTestCase):
    def sources(self, locale, rels, index):
        result = solved(SA, rels)
        return sources_of(locale, result.allocations[index], rels[index], load_data()['citations'], 'hanbali')

    def statute(self, locale, article):
        return i18n.term('citation.statute', locale).format(
            statute=i18n.term('statute.sa_psl_m73', locale), article=article)

    def test_deciding_rules_cite_the_article_in_every_locale(self):
        cases = (('212', ['grandfather', 'brother'], 0), ('212', ['grandfather', 'brother'], 1),
                 *(('227', ['husband', 'mother', 'maternal_brother', 'maternal_brother', 'brother'], i)
                   for i in (2, 3, 4)),
                 ('231', ['wife', 'daughter'], 1), ('231', ['wife'], 0),
                 ('214', ['father', 'paternal_grandmother'], 1),
                 ('235', ['son_of_daughter', 'daughter_of_daughter'], 0),
                 ('235', ['son_of_daughter', 'daughter_of_daughter'], 1))
        for article, rels, index in cases:
            texts = set()
            for locale in LOCALES:
                with self.subTest(article=article, locale=locale, heir=index):
                    found = self.sources(locale, rels, index)
                    self.assertEqual([s['kind'] for s in found], ['statute'])
                    self.assertEqual(found[0]['text'], self.statute(locale, article))
                    self.assertIn(article, found[0]['text'])
                    self.assertIsNone(found[0]['context'])
                    texts.add(found[0]['text'])
            self.assertEqual(len(texts), 3)

    def test_an_heir_no_rule_decided_gets_the_hanbali_gap_text_with_art_251_as_context(self):
        for locale in LOCALES:
            with self.subTest(locale=locale):
                found = self.sources(locale, ['wife', 'daughter'], 0)
                expected = i18n.term('citation.gap_school', locale).format(school=i18n.term('school.hanbali', locale))
                context = i18n.term('citation.gap_provision_no_school', locale).format(
                    statute=i18n.term('statute.sa_psl_m73', locale), article='251')
                self.assertEqual([(s['kind'], s['text'], s['context']) for s in found], [('gap', expected, context)])


def read_toml(path):
    with open(path, 'rb') as handle:
        return tomllib.load(handle)


def both_registered(test):
    """A temp registry with both real versions, the new one's checklist switched to registered."""
    directory = tempfile.TemporaryDirectory()
    test.addCleanup(directory.cleanup)
    folder = Path(directory.name) / 'sa'
    folder.mkdir()
    for path in (VERSION_PATH, CHECKLIST_PATH, NEW_VERSION_PATH):
        shutil.copy(path, folder / path.name)
    text = NEW_CHECKLIST_PATH.read_text(encoding='utf-8')
    test.assertEqual(text.count('registered = false'), 1)
    (folder / NEW_CHECKLIST_PATH.name).write_text(
        text.replace('registered = false', 'registered = true'), encoding='utf-8')
    return Registry(directory.name)


class NewVersionTests(SimpleTestCase):
    FAMILIES = (['son', 'son_of_daughter'], ['daughter', 'daughter_of_daughter'])

    def test_only_the_version_date_and_the_distant_kin_article_differ(self):
        live, new = read_toml(VERSION_PATH), read_toml(NEW_VERSION_PATH)
        self.assertEqual(new['version'], '2025-02-21')
        self.assertEqual(new['citations']['distant_kin'],
                         {**live['citations']['distant_kin'], 'article': '234-236'})
        self.assertEqual({**new, 'version': live['version'],
                          'citations': {**new['citations'], 'distant_kin': live['citations']['distant_kin']}}, live)
        header = NEW_VERSION_PATH.read_text(encoding='utf-8').split('schema_version')[0]
        self.assertIn('applied since 2022-06-17', header)
        self.assertIn('change no share', header)

    def test_the_checklist_carries_the_owner_checks_and_is_not_registered(self):
        live, new = read_toml(CHECKLIST_PATH), read_toml(NEW_CHECKLIST_PATH)
        self.assertIs(new['registered'], False)
        self.assertEqual({**new, 'registered': True}, live)

    def test_each_version_cites_its_own_articles_for_distant_kin(self):
        for path, article in ((VERSION_PATH, '235'), (NEW_VERSION_PATH, '234-236')):
            citations = read_toml(path)['citations']
            for rels in (*self.FAMILIES, ['son_of_daughter', 'daughter_of_daughter'],
                         ['maternal_grandfather', 'maternal_uncle']):
                allocation = solved(SA, rels).allocations[1]
                for locale in LOCALES:
                    with self.subTest(article=article, rels=rels, locale=locale):
                        found = sources_of(locale, allocation, rels[1], citations, 'hanbali')
                        text = i18n.term('citation.statute', locale).format(
                            statute=i18n.term('statute.sa_psl_m73', locale), article=article)
                        self.assertEqual([(s['key'], s['kind'], s['text'], s['context']) for s in found],
                                         [('distant_kin', 'statute', text, None)])

    def test_the_production_registry_does_not_offer_it(self):
        production = Registry(ROOT)
        self.assertEqual(production.problems_on(TODAY), ())
        self.assertEqual([c.version for c in production.choices(TODAY) if c.id == 'sa'], ['2022-06-17'])
        self.assertNotIn(('sa', '2025-02-21'), production.basis_presets(TODAY))

    def test_once_registered_new_cases_get_it_and_the_old_pin_still_resolves(self):
        built = both_registered(self)
        self.assertEqual(built.problems_on(TODAY), ())
        self.assertEqual([(c.id, c.version, c.beta) for c in built.choices(TODAY)], [('sa', '2025-02-21', True)])
        self.assertEqual(built.resolve('sa', '2022-06-17', TODAY).version, '2022-06-17')
        self.assertEqual(built.newer('sa', '2022-06-17', TODAY).version, '2025-02-21')


class GateTests(SimpleTestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)

    def test_the_repo_lists_it_as_beta_and_has_no_problems(self):
        production = Registry(ROOT)
        self.assertEqual(production.problems_on(TODAY), ())
        self.assertIn(('sa', '2022-06-17', True), [(c.id, c.version, c.beta) for c in production.choices(TODAY)])
        self.assertEqual(production.resolve('sa', '2022-06-17', TODAY).id, 'sa')
        from engine.contracts import ContractError
        with self.assertRaises(ContractError) as caught:
            production.resolve('sa', '2022-06-18', TODAY)
        self.assertEqual(caught.exception.code, 'preset_unavailable')

    def registered(self, drop=None):
        """A temp registry with the real files, without the `drop` tables."""
        folder = self.root / 'sa'
        folder.mkdir()
        shutil.copy(VERSION_PATH, folder / '2022-06-17.toml')
        text = CHECKLIST_PATH.read_text(encoding='utf-8')
        if drop:
            text = '\n\n'.join(part for part in text.split('\n\n') if f'[[{drop}]]' not in part)
        (folder / '2022-06-17.checklist.toml').write_text(text, encoding='utf-8')
        return Registry(self.root)

    def test_registering_the_real_checklist_makes_it_eligible_as_beta(self):
        built = self.registered()
        self.assertEqual(built.problems_on(TODAY), ())
        self.assertEqual([(c.id, c.version, c.beta) for c in built.choices(TODAY)], [('sa', '2022-06-17', True)])

    def test_it_is_not_eligible_before_the_owner_check_date(self):
        self.assertEqual(self.registered().choices(TODAY - datetime.timedelta(days=1)), [])

    def test_registered_with_no_checks_is_not_eligible_and_names_everything(self):
        built = self.registered(drop='checks')
        self.assertEqual(built.choices(TODAY), [])
        reasons = [reason for _, reason in built.problems_on(TODAY)]
        for key in (*load_data()['citations'], *REQUIRED_TOPICS):
            self.assertTrue(any(f': {key}: no passed owner check' in r for r in reasons), key)
        self.assertEqual(len(reasons), len(load_data()['citations']) + len(REQUIRED_TOPICS))


def passing_checklist():
    """A synthetic checklist for the temp registry only: an owner check on every key and topic, no blockers."""
    data = load_data()
    out = ['registered = true']
    for key, citation in data['citations'].items():
        outcome = 'gap_fallback' if 'gap_school' in citation else 'approved'
        out.append(f'[[checks]]\nkey = "{key}"\nevidence = "official"\nchecked_by = "owner"\noutcome = "{outcome}"\n'
                   f'checked_on = 2026-12-23\n')
    for topic in REQUIRED_TOPICS:
        out.append(f'[[checks]]\nkey = "{topic}"\nevidence = "official"\nchecked_by = "owner"\noutcome = "approved"\n'
                   f'checked_on = 2026-12-23\n')
    return '\n'.join(out)


def eligible_registry(test):
    """Make the default registry hold a temp copy of the real SA file with a synthetic passing checklist."""
    directory = tempfile.TemporaryDirectory()
    test.addCleanup(directory.cleanup)
    folder = Path(directory.name) / 'sa'
    folder.mkdir()
    shutil.copy(VERSION_PATH, folder / '2022-06-17.toml')
    (folder / '2022-06-17.checklist.toml').write_text(passing_checklist(), encoding='utf-8')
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


@override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=True)
class AppPathTests(InterviewHelpers, TransactionTestCase):
    NAME = 'Qadir Hiddenname'

    def setUp(self):
        super().setUp()
        from django.contrib.auth import get_user_model
        registry._build.cache_clear()
        self.addCleanup(registry._build.cache_clear)
        eligible_registry(self)
        self.owner = get_user_model().objects.create_user('sa-owner', password='pw-for-test-only')
        self.client.force_login(self.owner)
        self.logs = CaptureLogs()
        logging.getLogger().addHandler(self.logs)
        self.addCleanup(logging.getLogger().removeHandler, self.logs)

    def pinned(self, relationships=('grandfather', 'brother'), answered=True):
        case = self.ready()
        for index, relationship in enumerate(relationships):
            extra = {'name': self.NAME} if index == 0 else {}
            self.assertEqual(self.heir(case, relationship, **extra).status_code, 201)
        if answered:
            self.answer_all(case)
        response = self.send('patch', CASE_URL, {'case_id': case['id'], 'basis': PIN})
        self.assertEqual(response.status_code, 200, response.content)
        return case

    def answer_all(self, case, **overrides):
        for question in QUESTIONS:
            response = self.send('patch', CASE_URL, {'case_id': case['id'], 'answer': {
                'question': question, 'person': None, 'value': overrides.get(question, False)}})
            self.assertEqual(response.status_code, 200, response.content)

    def preview(self, case, locale='en'):
        return self.client.get(f'/api/v1/case/preview/?case_id={case["id"]}', secure=True,
                               headers={'Accept-Language': locale})

    def fractions(self, body):
        return [(r['share']['fraction']['numerator'], r['share']['fraction']['denominator'])
                for r in body['presented']['rows']]

    def test_the_presets_list_has_sa_with_beta_in_every_locale(self):
        for locale in LOCALES:
            with self.subTest(locale=locale):
                response = self.client.get('/api/v1/presets/', secure=True, headers={'Accept-Language': locale})
                choices = response.json()['choices']
                self.assertEqual([(c['preset_id'], c['preset_version'], c['beta']) for c in choices],
                                 [('sa', '2022-06-17', True)])
                self.assertTrue(choices[0]['name'])
                self.assertTrue(choices[0]['version_label'])
        names = {self.client.get('/api/v1/presets/', secure=True, headers={'Accept-Language': loc})
                 .json()['choices'][0]['name'] for loc in LOCALES}
        self.assertEqual(len(names), 3)

    def article_212(self, locale):
        return i18n.term('citation.statute', locale).format(
            statute=i18n.term('statute.sa_psl_m73', locale), article='212')

    def assertCitedAndBeta(self, body, locale):
        self.assertEqual(self.fractions(body), [(1, 1), (0, 1)])
        presented = body['presented']
        self.assertEqual((presented['basis']['preset_id'], presented['basis']['preset_version']),
                         ('sa', '2022-06-17'))
        self.assertIn('country_beta', [n['code'] for n in presented['notices']])
        heirs = presented['evidence'][0]['heirs']
        self.assertEqual(len(heirs), 2)
        for heir in heirs:
            self.assertIn(self.article_212(locale), [s['text'] for s in heir['sources']])

    def test_preview_shows_the_shares_and_the_article_in_every_locale(self):
        case = self.pinned()
        for locale in LOCALES:
            with self.subTest(locale=locale):
                body = self.preview(case, locale).json()
                self.assertEqual(body['status'], 'available')
                self.assertCitedAndBeta(body, locale)

    def test_wife_and_daughters_son_cite_art_235_through_the_api(self):
        case = self.ready()
        self.assertEqual(self.heir(case, 'wife').status_code, 201)
        self.assertEqual(self.heir(case, 'daughter').status_code, 201)
        daughter = self.live()['heirs'][1]['id']
        edit = self.send('put', f'/api/v1/case/heirs/{daughter}/', {
            'case_id': case['id'], 'relationship': 'daughter', 'status': 'died_before_or_with'})
        self.assertEqual(edit.status_code, 200, edit.content)
        added = self.heir(self.live(), 'son_of_daughter', anchor=daughter)
        self.assertEqual(added.status_code, 201, added.content)
        self.answer_all(case)
        response = self.send('patch', CASE_URL, {'case_id': case['id'], 'basis': PIN})
        self.assertEqual(response.status_code, 200, response.content)
        for locale in LOCALES:
            with self.subTest(locale=locale):
                body = self.preview(case, locale).json()
                self.assertEqual(body['status'], 'available')
                self.assertEqual(self.fractions(body), [(1, 4), (3, 4)])
                article = i18n.term('citation.statute', locale).format(
                    statute=i18n.term('statute.sa_psl_m73', locale), article='235')
                heirs = {h['person']: h for h in body['presented']['evidence'][0]['heirs']}
                grandson = next(h for h in self.live()['heirs'] if h['relationship'] == 'son_of_daughter')
                self.assertIn(article, [s['text'] for s in heirs[grandson['id']]['sources']])

    def test_each_pinned_version_serves_its_own_articles_for_a_shut_out_relative(self):
        patcher = patch('presets.registry.default_registry', return_value=both_registered(self))
        patcher.start()
        self.addCleanup(patcher.stop)
        case = self.ready()
        for relationship in ('son', 'son_of_daughter'):
            added = self.heir(case, relationship)
            self.assertEqual(added.status_code, 201, added.content)
        self.answer_all(case)
        grandson = next(h['id'] for h in self.live()['heirs'] if h['relationship'] == 'son_of_daughter')
        for version, article in (('2022-06-17', '235'), ('2025-02-21', '234-236')):
            response = self.send('patch', CASE_URL, {'case_id': case['id'],
                                                     'basis': {**PIN, 'preset_version': version}})
            self.assertEqual(response.status_code, 200, response.content)
            for locale in LOCALES:
                with self.subTest(version=version, locale=locale):
                    body = self.preview(case, locale).json()
                    self.assertEqual(body['status'], 'available')
                    self.assertEqual(body['presented']['basis']['preset_version'], version)
                    heirs = {h['person']: h['sources'] for h in body['presented']['evidence'][0]['heirs']}
                    text = i18n.term('citation.statute', locale).format(
                        statute=i18n.term('statute.sa_psl_m73', locale), article=article)
                    self.assertEqual(heirs[grandson],
                                     [{'key': 'distant_kin', 'kind': 'statute', 'text': text, 'context': None}])

    def test_save_reopen_and_share_keep_the_pin_and_the_shares(self):
        from api import sharing
        from api.models import SavedCase, ShareLink
        case = self.pinned()
        self.assertEqual(self.send('post', '/api/v1/saved-cases/', {'case_id': case['id'], 'name': 'SA'}).status_code, 201)
        row = SavedCase.objects.get()
        self.assertEqual(row.snapshot['basis'], PIN)
        self.send('post', CASE_URL, {'replace': True, 'case_id': case['id']})
        opened = self.send('post', f'/api/v1/saved-cases/{row.pk}/open/', {})
        self.assertEqual(opened.status_code, 200, opened.content)
        self.assertEqual(opened.json()['case']['basis'], PIN)
        self.assertEqual(self.fractions(self.preview(opened.json()['case']).json()), [(1, 1), (0, 1)])
        share, token = sharing.issue(row, ShareLink.PUBLIC, self.owner)
        for locale in LOCALES:
            with self.subTest(locale=locale):
                view = self.client.post('/api/v1/shares/view/', {'token': token}, format='json', secure=True,
                                        headers={**self.csrf(self.client), 'Accept-Language': locale})
                self.assertEqual(view.status_code, 200, view.content)
                self.assertEqual(view.json()['case']['country'], {'preset_id': 'sa', 'preset_version': '2022-06-17'})
                self.assertCitedAndBeta(view.json()['preview'], locale)
        row.refresh_from_db()
        self.assertEqual(row.snapshot['basis'], PIN)

    def test_the_shared_pdf_html_shows_the_stamp_beta_and_article(self):
        from api import sharing
        from api.models import SavedCase, ShareLink
        from reports.report import render_html
        case = self.pinned()
        self.send('post', '/api/v1/saved-cases/', {'case_id': case['id'], 'name': 'SA'})
        share, token = sharing.issue(SavedCase.objects.get(), ShareLink.PUBLIC, self.owner)
        for locale in LOCALES:
            with self.subTest(locale=locale):
                with patch('reports.views.render_pdf', side_effect=lambda c, b: render_html(c, b).encode()):
                    response = self.client.post('/api/v1/shares/report/', {'token': token}, format='json', secure=True,
                                                headers={**self.csrf(self.client), 'Accept-Language': locale})
                self.assertEqual(response.status_code, 200)
                html = response.content.decode()
                stamp = i18n.term('basis.country_stamp', locale).format(preset_id='sa', preset_version='2022-06-17')
                article = i18n.term('citation.statute', locale).format(
                    statute=i18n.term('statute.sa_psl_m73', locale), article='212')
                self.assertIn(escape(stamp), html)
                self.assertIn('sa 2022-06-17', html)
                self.assertIn(escape(i18n.term('basis.beta', locale)), html)
                self.assertIn(escape(article), html)
                from django.utils import translation
                from reports.tests import RenderedReport
                body = self.preview(case, locale).json()
                rows = RenderedReport(html).tables[0]
                with translation.override(locale):
                    blocked = translation.gettext('Blocked')
                self.assertEqual(len(rows), 3)
                self.assertIn(body['presented']['rows'][0]['share']['text'], rows[1][2][1])
                self.assertEqual([c[1].strip() for c in rows[2] if c[0].get('colspan')], [blocked])

    def test_a_refused_fact_gives_no_numbers_and_a_409_pdf(self):
        case = self.pinned()
        self.answer_all(case, killing=True)
        body = self.preview(case).json()
        self.assertEqual((body['status'], body['reason']), ('unavailable', 'killing_unsupported'))
        self.assertEqual(body['presented']['rows'], [])
        self.assertNotIn('shares', body)
        response = self.client.get('/api/v1/reports/draft/', {'case_id': case['id']}, secure=True)
        self.assertEqual(response.status_code, 409, response.content)

    def test_logs_carry_no_names_or_answers(self):
        case = self.pinned()
        self.preview(case)
        self.preview(case, 'ar')
        self.assertTrue(self.logs.lines)
        text = '\n'.join(self.logs.lines)
        self.assertNotIn('Hiddenname', text)
        self.assertNotIn('killing', text)
        self.assertNotIn('sunni', text)


@override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=True)
class FiftyHeirBudgetTests(InterviewHelpers, TransactionTestCase):
    def test_fifty_heirs_pinned_to_sa_preview_under_a_second_at_p95(self):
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
        for question in QUESTIONS:
            case = harness.write(client, case, 'PATCH', '', {
                'answer': {'question': question, 'person': None, 'value': False}})
        durations = []
        for _ in range(20):
            started = time.perf_counter()
            response, _, _ = harness.request(client, 'GET', f'/api/v1/case/preview/?case_id={case["id"]}')
            durations.append((time.perf_counter() - started) * 1000)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()['status'], 'available')
        durations.sort()
        self.assertLess(durations[18], 1000)
