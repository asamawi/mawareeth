"""Story 14.5: every evidence heir of a Country answer cites a statute article or the default School.

The presets here are test data built with `engine.parse_preset`. Their statute id and article numbers are
placeholders for the matrix, never shipped Saudi data."""
import re
import unittest
from fractions import Fraction as F

import i18n
import presentation as p
from engine import calculate, contracts as c, parse_preset
from engine.contracts import codes
from engine.rule_set import ALL_RULE_SCHEMA, RULE_SCHEMA
from engine.tests.test_core import answer_all
from presentation.citations import school_rule_text, sources_of, used_keys
from presentation.money import PresentationError
from presentation.tests.test_present import LOCALES, family

STATUTE = 'sa_psl_m73'


def cite(article):
    return {'statute_id': STATUTE, 'article': article, 'checked_on': '2026-01-01'}


def gap(school):
    return {'gap_school': school}


def made(default_school, rules, citations):
    data = {'schema_version': 1, 'id': 'xa', 'version': '2026-01-01', 'default_school': default_school,
            'default_currency': 'SAR', 'settings': {}, 'rules': rules, 'citations': citations,
            'reviewed_by': None, 'reviewed_on': None}
    return parse_preset(data), citations


SA_RULES = {'grandfather_with_siblings': 'blocks', 'mushtaraka': False, 'akdariyya': False, 'spouse_radd': 'last',
            'distant_kin': 'tanzil_equal'}
SA_CITATIONS = {key: gap('hanbali') for key in RULE_SCHEMA}
SA_CITATIONS.update({'grandfather_with_siblings': cite('212'), 'akdariyya': cite('212'), 'mushtaraka': cite('227'),
                     'radd_position': cite('231'), 'spouse_radd': cite('231'), 'distant_kin': cite('235')})
SA = made('hanbali', SA_RULES, SA_CITATIONS)
LB = made('hanafi', {}, {key: gap('hanafi') for key in RULE_SCHEMA})


def country(fam, preset, locale='en', citations=None, extra=None):
    rule_set, own = preset
    resolved = c.resolve_basis({'kind': 'country', 'preset_id': 'xa', 'preset_version': '2026-01-01'},
                               {('xa', '2026-01-01'): rule_set.school})
    out = p.outcome(answer_all(fam, rule_set), resolved, rule_set)
    shown = p.present(out, resolved, locale, None, country={
        'name': 'Xaland', 'version_label': '2026-01-01', 'beta': True,
        'citations': {**(own if citations is None else citations), **(extra or {})}})
    assert c.parse_presented_result(c.dump_presented_result(shown)) == shown
    return shown, rule_set


def sources_by_person(shown):
    return {h['person']: h['sources'] for h in shown.evidence[0]['heirs']}


def statute_text(locale, article):
    return i18n.term('citation.statute', locale).format(statute=i18n.term(f'statute.{STATUTE}', locale), article=article)


def gap_text(locale, school):
    return i18n.term('citation.gap_school', locale).format(school=i18n.term(f'school.{school}', locale))


class CountrySourcesTests(unittest.TestCase):
    def test_article_212_grandfather_and_brother(self):
        for locale in LOCALES:
            with self.subTest(locale=locale):
                fam = family(['grandfather', 'brother'])
                shown, _ = country(fam, SA, locale)
                self.assertEqual([r['share']['fraction'] for r in shown.rows], [
                    {'numerator': 1, 'denominator': 1}, {'numerator': 0, 'denominator': 1}])
                expected = [{'key': 'grandfather_with_siblings', 'kind': 'statute',
                             'text': statute_text(locale, '212'), 'context': None}]
                self.assertEqual(list(sources_by_person(shown).values()), [expected, expected])
                self.assertIn('212', expected[0]['text'])
                self.assertIn(i18n.term(f'statute.{STATUTE}', locale), expected[0]['text'])

    def test_golden_text_in_english(self):
        shown, _ = country(family(['grandfather', 'brother']), SA)
        self.assertEqual(shown.evidence[0]['heirs'][0]['sources'][0], {
            'key': 'grandfather_with_siblings', 'kind': 'statute',
            'text': 'Saudi Personal Status Law (Royal Decree M/73), art. 212', 'context': None})

    def test_article_227_mushtaraka(self):
        fam = family(['husband', 'mother', 'maternal_brother', 'maternal_brother', 'brother'])
        for locale in LOCALES:
            with self.subTest(locale=locale):
                shown, _ = country(fam, SA, locale)
                self.assertEqual([(r['share']['fraction']['numerator'], r['share']['fraction']['denominator'])
                                  for r in shown.rows], [(1, 2), (1, 6), (1, 6), (1, 6), (0, 1)])
                husband, mother, *siblings = (sources_by_person(shown)[r['person']] for r in shown.rows)
                for entry in (husband, mother):
                    self.assertEqual(entry, [{'key': None, 'kind': 'gap', 'text': gap_text(locale, 'hanbali'),
                                              'context': None}])
                self.assertEqual(len(siblings), 3)
                for entry in siblings:
                    self.assertEqual(entry, [{'key': 'mushtaraka', 'kind': 'statute',
                                              'text': statute_text(locale, '227'), 'context': None}])

    def test_article_231_radd_and_the_wife_left_out_of_it(self):
        for locale in LOCALES:
            with self.subTest(locale=locale):
                shown, _ = country(family(['wife', 'daughter']), SA, locale)
                wife, daughter = (sources_by_person(shown)[row['person']] for row in shown.rows)
                self.assertEqual([r['share']['fraction'] for r in shown.rows],
                                 [{'numerator': 1, 'denominator': 8}, {'numerator': 7, 'denominator': 8}])
                self.assertEqual(daughter, [{'key': 'radd_position', 'kind': 'statute',
                                             'text': statute_text(locale, '231'), 'context': None}])
                self.assertEqual(wife, [{'key': 'spouse_radd', 'kind': 'statute',
                                         'text': statute_text(locale, '231'), 'context': None}])

    def test_a_spouse_of_an_estate_without_radd_cites_no_spouse_rule(self):
        shown, _ = country(family(['wife', 'son']), SA)
        wife = sources_by_person(shown)[shown.rows[0]['person']]
        self.assertEqual([x['key'] for x in wife], [None])

    def test_a_lone_wife_cites_the_spouse_radd_rule(self):
        for locale in LOCALES:
            with self.subTest(locale=locale):
                shown, _ = country(family(['wife']), SA, locale)
                self.assertEqual(shown.rows[0]['share']['fraction'], {'numerator': 1, 'denominator': 1})
                self.assertEqual(shown.evidence[0]['heirs'][0]['sources'], [
                    {'key': 'spouse_radd', 'kind': 'statute', 'text': statute_text(locale, '231'), 'context': None}])

    def test_a_later_estate_uses_its_own_relationship_of_the_heir(self):
        # h1 is the wife in estate 1 and the mother in estate 2, where she receives radd: radd_position, not spouse_radd.
        from engine.tests.test_core import later_deaths_document
        document = later_deaths_document((('h1', 'mother'), ('h2', 'wife')))
        shown, _ = country(c.parse_family(document), SA)
        second = {h['person']: h['sources'] for h in shown.evidence[1]['heirs']}
        self.assertEqual(shown.evidence[1]['order'], 2)
        self.assertEqual([x['key'] for x in second['h1']], ['radd_position'])
        self.assertEqual([x['key'] for x in second['h2']], ['spouse_radd'])

    def test_every_heir_of_a_gap_preset_names_the_default_school(self):
        for locale in LOCALES:
            with self.subTest(locale=locale):
                shown, _ = country(family(['husband', 'sister', 'mother']), LB, locale)
                for entries in sources_by_person(shown).values():
                    self.assertEqual(len(entries), 1)
                    self.assertEqual(entries[0]['kind'], 'gap')
                    self.assertIn(i18n.term('school.hanafi', locale), entries[0]['text'])
                    self.assertIsNone(entries[0]['context'])

    def test_a_gap_provision_gives_context_and_never_a_fraction(self):
        extra = {'gap_provision': cite('1')}
        for locale in LOCALES:
            with self.subTest(locale=locale):
                shown, _ = country(family(['husband', 'sister', 'mother']), LB, locale, extra=extra)
                context = i18n.term('citation.gap_provision_no_school', locale).format(
                    statute=i18n.term(f'statute.{STATUTE}', locale), article='1')
                for entries in sources_by_person(shown).values():
                    self.assertEqual(entries[0]['context'], context)
                    self.assertIn('1', entries[0]['context'])
        for key in ('citation.gap_provision', 'citation.gap_provision_no_school'):
            self.assertNotRegex(i18n.term(key, 'en'), r'prescrib|fraction|\d/\d')

    def test_each_gap_provision_statute_gets_its_own_sentence(self):
        cases = (('dz_family_code_84_11', '222', 'maliki', 'citation.gap_provision_sharia'),
                 ('sa_psl_m73', '251', 'hanbali', 'citation.gap_provision_no_school'),
                 ('lb_sharia_courts_1962', '242', 'hanafi', 'citation.gap_provision'))
        allocation = UsedKeysTests.A()
        for statute_id, article, school, key in cases:
            citations = {'gap_provision': {'statute_id': statute_id, 'article': article}}
            for locale in i18n.published_codes():
                with self.subTest(statute=statute_id, locale=locale):
                    context = sources_of(locale, allocation, 'x', citations, school)[0]['context']
                    name = i18n.term(f'school.{school}', locale)
                    self.assertEqual(context, i18n.term(key, locale).format(
                        statute=i18n.term(f'statute.{statute_id}', locale), article=article, school=name))
                    self.assertNotRegex(context, r'[{}]')
                    self.assertIn(article, context)
                    if key == 'citation.gap_provision_sharia':
                        self.assertIn(name, context)
        self.assertEqual(
            i18n.term('citation.gap_provision_sharia', 'en'),
            "{statute}, art. {article} refers matters it does not address to Islamic Sharia, and names no School. "
            "Using the {school} School is this app's choice. The article does not itself set this share.")

    def test_school_and_compare_answers_have_no_sources(self):
        fam = family(['wife', 'son'])
        for basis in ({'kind': 'compare'}, {'kind': 'school', 'school': 'hanbali'}):
            resolved = c.resolve_basis(basis, {})
            shown = p.present(p.outcome(fam, resolved), resolved, 'en', None)
            self.assertTrue(shown.evidence)
            self.assertTrue(all(h['sources'] is None for e in shown.evidence for h in e['heirs']))

    def test_an_uncited_used_rule_is_a_typed_failure(self):
        citations = {k: v for k, v in SA[1].items() if k != 'mushtaraka'}
        fam = family(['husband', 'mother', 'maternal_brother', 'maternal_brother', 'brother'])
        with self.assertRaises(PresentationError) as caught:
            country(fam, SA, citations=citations)
        self.assertEqual((caught.exception.code, str(caught.exception)), ('citation_missing', 'citation_missing: mushtaraka'))

    def test_an_uncited_distant_kin_rule_is_a_typed_failure_for_a_shut_out_relative(self):
        citations = {k: v for k, v in SA[1].items() if k != 'distant_kin'}
        with self.assertRaises(PresentationError) as caught:
            country(family(['son', 'son_of_daughter']), SA, citations=citations)
        self.assertEqual((caught.exception.code, str(caught.exception)),
                         ('citation_missing', 'citation_missing: distant_kin'))

    def test_a_relative_shut_out_by_nearer_heirs_cites_the_distant_kin_article(self):
        for locale in LOCALES:
            with self.subTest(locale=locale):
                shown, _ = country(family(['son', 'son_of_daughter']), SA, locale)
                grandson = shown.rows[1]['person']
                self.assertEqual(sources_by_person(shown)[grandson], [
                    {'key': 'distant_kin', 'kind': 'statute', 'text': statute_text(locale, '235'), 'context': None}])

    def test_an_unused_uncited_rule_does_not_matter(self):
        citations = {k: v for k, v in SA[1].items() if k != 'mushtaraka'}
        shown, _ = country(family(['wife', 'son']), SA, citations=citations)
        self.assertEqual(shown.state, 'answer')

    def test_a_country_answer_needs_its_citations(self):
        resolved = c.resolve_basis({'kind': 'country', 'preset_id': 'xa', 'preset_version': '2026-01-01'},
                                   {('xa', '2026-01-01'): 'hanbali'})
        out = p.outcome(family(['wife', 'son']), resolved, SA[0])
        with self.assertRaises(PresentationError) as caught:
            p.present(out, resolved, 'en', None, country={'name': 'X', 'version_label': 'Y', 'beta': True})
        self.assertEqual(caught.exception.code, 'country_required')

    def test_a_gap_label_does_not_make_an_uncovered_rule_run(self):
        # distant kin gap-cited to a School that refuses it still refuses.
        preset = made('hanafi', {'distant_kin': 'refused'}, {key: gap('hanafi') for key in RULE_SCHEMA})
        result = calculate(family(['wife', 'son_of_daughter']), preset[0])
        self.assertEqual(result.status, 'refused')

    def test_the_citation_vocabulary_is_every_rule_key(self):
        self.assertEqual(codes.CITATION_KEYS, tuple(ALL_RULE_SCHEMA))


class UsedKeysTests(unittest.TestCase):
    class A:
        def __init__(self, school_rule=None, rule='fixed', blocked_by=None, condition=None):
            self.school_rule, self.rule, self.blocked_by, self.condition = school_rule, rule, blocked_by, condition

    def test_the_mapping(self):
        a = self.A
        expected = [
            (a('grandfather_blocks_siblings'), 'x', ['grandfather_with_siblings']),
            (a('grandfather_shares_with_siblings'), 'x', ['grandfather_with_siblings']),
            (a('mushtaraka'), 'x', ['mushtaraka']), (a('no_mushtaraka'), 'x', ['mushtaraka']),
            (a('father_blocks_his_mother'), 'x', ['father_blocks_his_mother']),
            (a('grandmother_inherits_with_her_son'), 'x', ['father_blocks_his_mother']),
            (a('radd'), 'husband', ['spouse_radd']), (a('radd'), 'wife', ['spouse_radd']),
            (a('radd'), 'daughter', ['radd_position']), (a('radd_later_scholars'), 'husband', ['radd_position']),
            (a(rule='akdariyya'), 'x', ['akdariyya']), (a(rule='distant_kin'), 'x', ['distant_kin']),
            (a(blocked_by='nearer_distant_kin', rule='blocked'), 'x', ['distant_kin']),
            (a(rule='distant_kin_ranked'), 'x', ['distant_kin']),
            (a(rule='grandfather_by_siblings_present'), 'x', ['grandfather_with_siblings']),
            (a(rule='grandfather_malikiyya'), 'x', ['malikiyya_disputed']),
            (a(blocked_by='heirs', rule='blocked'), 'x', ['distant_kin']),
            (a(blocked_by='not_an_heir', rule='blocked'), 'x', ['distant_kin']),
            (a(rule='residuary', condition='with_grandfather'), 'x', ['grandfather_with_siblings']),
            (a('mushtaraka', 'akdariyya'), 'x', ['mushtaraka', 'akdariyya']),
            (a(), 'x', []),
        ]
        for allocation, relationship, keys in expected:
            self.assertEqual(used_keys(allocation, relationship), keys)

    def test_radd_adds_the_spouse_rule_only_to_a_spouse_left_out_of_it(self):
        self.assertEqual(used_keys(self.A(), 'wife', radd=True), ['spouse_radd'])
        self.assertEqual(used_keys(self.A(), 'husband', radd=True), ['spouse_radd'])
        self.assertEqual(used_keys(self.A(), 'mother', radd=True), [])
        self.assertEqual(used_keys(self.A('radd'), 'daughter', radd=True), ['radd_position'])


class SchoolRuleTextTests(unittest.TestCase):
    CODES = {'grandfather_blocks_siblings': 'grandfather_with_siblings', 'no_mushtaraka': 'mushtaraka',
             'grandfather_shares_with_siblings': 'grandfather_with_siblings', 'mushtaraka': 'mushtaraka',
             'father_blocks_his_mother': 'father_blocks_his_mother',
             'grandmother_inherits_with_her_son': 'father_blocks_his_mother'}

    def test_a_rule_the_statute_states_names_no_school(self):
        for code, key in self.CODES.items():
            for locale in i18n.published_codes():
                with self.subTest(code=code, locale=locale):
                    text = school_rule_text(locale, code, {key: cite('1')})
                    usual = i18n.term(f'proof.school_rule.{code}', locale)
                    self.assertNotEqual(text, usual)
                    # the usual sentence without the Schools it opens with
                    self.assertEqual(text.lower(), re.split('[:：]', usual, maxsplit=1)[1].strip().lower())

    def test_a_rule_that_rests_on_a_gap_keeps_crediting_the_schools(self):
        for code, key in self.CODES.items():
            self.assertIsNone(school_rule_text('en', code, {key: gap('hanafi'), 'gap_provision': cite('1')}))
            self.assertIsNone(school_rule_text('en', code, {}))
            self.assertIsNone(school_rule_text('en', code, None))
        self.assertIsNone(school_rule_text('en', 'radd', {'radd_position': cite('1')}))

    def test_the_saudi_proof_credits_no_school_for_article_212(self):
        shown, _ = country(family(['grandfather', 'brother']), SA)
        want = i18n.term('proof.school_rule_statute.grandfather_blocks_siblings', 'en')
        self.assertEqual([r['text'] for r in shown.evidence[0]['school_rules']], [want])
        self.assertEqual({h['school_rule']['text'] for h in shown.evidence[0]['heirs'] if h['school_rule']}, {want})


if __name__ == '__main__':
    unittest.main()
