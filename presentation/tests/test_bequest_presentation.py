"""Story 15.3: the separate, cited Obligatory bequest block of a Country answer.

Presets here are test data built with `engine.parse_preset`; the statute id is an existing catalog term."""
import copy
import unittest
from fractions import Fraction as F

import i18n
import presentation as p
from engine import contracts as c, parse_preset
from engine.contracts.errors import ContractError
from engine.rule_set import ALL_RULE_SCHEMA
from engine.tests.test_bequest import BASE, cap_split, doc, filled
from engine.tests.test_core import answer_all
from presentation.money import PresentationError

LOCALES = ('ar', 'en', 'fr')
STATUTE = 'sa_psl_m73'


def cite(article='1'):
    return {'statute_id': STATUTE, 'article': article, 'checked_on': '2026-01-01'}


def preset(**overrides):
    rules = {**BASE, 'bequest_competing': 'obligatory_first', **overrides}
    citations = {key: cite() for key in rules}
    citations.update({key: {'gap_school': 'hanafi'} for key in ALL_RULE_SCHEMA if key not in rules})
    data = {'schema_version': 1, 'id': 'xb', 'version': '2026-01-01', 'default_school': 'hanafi',
            'default_currency': 'SAR', 'settings': {}, 'rules': rules, 'citations': citations,
            'reviewed_by': None, 'reviewed_on': None}
    return parse_preset(data), citations


def country(document, locale='en', rule_overrides=None, citations=None, fill=True):
    rule_set, own = preset(**(rule_overrides or {}))
    document = filled(document, rule_set) if fill else document
    fam = answer_all(c.parse_family(document), rule_set)
    resolved = c.resolve_basis({'kind': 'country', 'preset_id': 'xb', 'preset_version': '2026-01-01'},
                               {('xb', '2026-01-01'): rule_set.school})
    out = p.outcome(fam, resolved, rule_set)
    shown = p.present(out, resolved, locale, None, country={
        'name': 'Xaland', 'version_label': '2026-01-01', 'beta': True,
        'citations': own if citations is None else citations})
    assert c.parse_presented_result(c.dump_presented_result(shown)) == shown
    return shown


def by_person(shown):
    return {r['person']: r for r in shown.rows}


def frac(value):
    return F(value['fraction']['numerator'], value['fraction']['denominator'])


class WorkedExampleTests(unittest.TestCase):
    def test_the_900_example(self):
        shown = country(cap_split(amount=90000))
        block = shown.bequest
        self.assertEqual(frac(block['share']), F(1, 3))
        self.assertEqual(block['amount']['amount_minor'], 30000)
        self.assertEqual(block['beneficiaries'], ['G', 'H'])
        rows = by_person(shown)
        self.assertEqual([(frac(rows[x]['share']), rows[x]['amount']['amount_minor']) for x in 'GH'],
                         [(F(2, 9), 20000), (F(1, 9), 10000)])
        self.assertEqual([rows[x]['kind'] for x in 'GH'], ['bequest', 'bequest'])
        self.assertEqual((frac(rows['W']['share']), rows['W']['amount']['amount_minor']), (F(1, 12), 7500))
        self.assertEqual((frac(rows['X']['share']), rows['X']['amount']['amount_minor']), (F(7, 12), 52500))
        self.assertNotIn('S', rows)
        self.assertEqual(frac(block['remainder']['share']), F(2, 3))
        self.assertEqual(block['remainder']['amount']['amount_minor'], 60000)
        self.assertIsNone(shown.rounding)
        self.assertEqual(sum(r['amount']['amount_minor'] for r in shown.rows), 90000)
        self.assertEqual(block['method']['code'], 'two_pass')

    def test_steps_in_order_each_cited(self):
        block = country(cap_split(amount=90000)).bequest
        self.assertEqual([s['key'] for s in block['steps']],
                         ['eligibility', 'hypothetical_share', 'cap', 'offset', 'split', 'remainder'])
        want = {'eligibility': 'bequest_lines', 'hypothetical_share': 'bequest_method', 'cap': 'bequest_cap',
                'offset': 'bequest_offsets', 'split': 'bequest_split', 'remainder': 'bequest_competing'}
        for step in block['steps']:
            self.assertEqual([s['key'] for s in step['sources']], [want[step['key']]])
            self.assertEqual(step['sources'][0]['kind'], 'statute')
        self.assertEqual(block['steps'][0]['persons'], ['G', 'H'])
        self.assertEqual(block['steps'][1]['persons'], ['S'])
        self.assertEqual(block['steps'][4]['persons'], ['G', 'H'])
        self.assertEqual(block['steps'][5]['persons'], [])
        self.assertEqual([s['key'] for s in block['sources']], list(want.values()))
        self.assertIn('2/3', block['steps'][5]['text'])
        self.assertEqual(block['steps'][5]['text'], block['remainder']['text'])

    def test_beneficiary_evidence_cites_the_statute(self):
        shown = country(cap_split(amount=90000))
        heirs = {h['person']: h for h in shown.evidence[0]['heirs']}
        self.assertEqual([s['key'] for s in heirs['G']['sources']], ['bequest_lines', 'bequest_cap', 'bequest_split'])
        self.assertTrue(all(s['kind'] == 'statute' for s in heirs['G']['sources']))
        self.assertEqual(heirs['W']['sources'][0]['kind'], 'gap')

    def test_no_estate_has_no_money(self):
        shown = country(cap_split())
        block = shown.bequest
        self.assertEqual(frac(block['share']), F(1, 3))
        self.assertIsNone(block['amount'])
        self.assertIsNone(block['remainder']['amount'])
        self.assertTrue(all(r['amount'] is None for r in shown.rows))
        self.assertEqual([frac(by_person(shown)[x]['share']) for x in 'GH'], [F(2, 9), F(1, 9)])

    def reconciles(self, shown):
        block = shown.bequest
        extra = block.get('voluntary')
        rows = [r for r in shown.rows if r['kind'] == 'bequest']
        self.assertEqual(frac(block['share']) + (frac(extra['share']) if extra else 0),
                         sum(frac(r['share']) for r in rows))
        self.assertEqual(block['amount']['amount_minor'] + (extra['amount']['amount_minor'] if extra else 0),
                         sum(r['amount']['amount_minor'] for r in rows))
        return block

    def one_grandson(self, **kw):
        """Four living sons and a predeceased son's only son G, who is due 1/5: under the cap of 1/3."""
        document = doc([(f'X{i}', 'son', 'alive') for i in range(4)] + [('S', 'son', 'died_before_or_with'),
                       ('G', 'son_of_son', 'alive')], [f'X{i}' for i in range(4)] + ['G'], [('parent_of', 'S', 'G')], **kw)
        return document

    def test_a_voluntary_bequest_above_the_part_is_a_line_of_its_own(self):
        # G is due 1/5 of 900: a bequest of 270 (3/10) is 1/5 obligatory and 1/10 voluntary
        block = self.reconciles(country(self.one_grandson(amount=90000, bequests=[('G', 27000)])))
        self.assertEqual((frac(block['share']), block['amount']['amount_minor']), (F(1, 5), 18000))
        self.assertEqual((frac(block['voluntary']['share']), block['voluntary']['amount']['amount_minor']), (F(1, 10), 9000))
        self.assertEqual(block['voluntary']['label'], i18n.term('bequest.voluntary_label', 'en'))
        self.assertEqual(frac(block['remainder']['share']), F(7, 10))
        self.assertNotIn('reduction', [s['key'] for s in block['steps']])

    def test_a_voluntary_bequest_within_the_part_counts_toward_it(self):
        block = self.reconciles(country(self.one_grandson(amount=90000, bequests=[('G', 9000)])))
        self.assertEqual(frac(block['share']), F(1, 5))
        self.assertNotIn('voluntary', block)
        texts = [s['text'] for s in block['steps'] if s['key'] == 'offset']
        self.assertEqual(texts, [i18n.term('bequest.step.offset_voluntary', 'en').format(voluntary='1/10'),
                                 i18n.term('bequest.step.offset_top_up', 'en').format(top_up='1/10')])

    def test_a_gift_and_a_voluntary_bequest_are_separate_steps(self):
        # the gift of 90 leaves 1/10 due, so a bequest of 180 (1/5) is 1/10 obligatory and 1/10 voluntary
        block = self.reconciles(country(self.one_grandson(amount=90000, gifts=[('G', 9000)], bequests=[('G', 18000)])))
        self.assertEqual((frac(block['share']), frac(block['voluntary']['share'])), (F(1, 10), F(1, 10)))
        texts = [s['text'] for s in block['steps'] if s['key'] == 'offset']
        self.assertEqual(texts[0], i18n.term('bequest.step.offset_gift', 'en').format(gift='1/10'))
        self.assertEqual(texts[1], i18n.term('bequest.step.offset_voluntary', 'en').format(voluntary='1/5'))

    def test_a_gift_that_covers_the_part_leaves_only_a_voluntary_share(self):
        block = self.reconciles(country(self.one_grandson(amount=90000, gifts=[('G', 18000)], bequests=[('G', 9000)])))
        self.assertEqual((frac(block['share']), frac(block['voluntary']['share'])), (F(0), F(1, 10)))

    def test_bequests_reduced_to_the_cap_are_explained_with_each_final_share(self):
        for competing, want in (('obligatory_first', (F(1, 5), F(2, 15))), ('proportional', (F(1, 6), F(1, 6)))):
            for locale in ('ar', 'en', 'fr', 'hi', 'id', 'ms', 'tr', 'ur'):
                with self.subTest(competing=competing, locale=locale):
                    fmt = p.formatting.formatter(locale)
                    block = self.reconciles(country(self.one_grandson(amount=90000, bequests=[('G', 36000)]), locale,
                                                    rule_overrides={'bequest_competing': competing}))
                    self.assertEqual((frac(block['share']), frac(block['voluntary']['share'])), want)
                    steps = [s for s in block['steps'] if s['key'] == 'reduction']
                    self.assertEqual([s['text'] for s in steps], [
                        i18n.term(f'bequest.step.reduced_{competing}', locale).format(
                            before=fmt.fraction(F(2, 5)), cap=fmt.fraction(F(1, 3))),
                        i18n.term('bequest.step.reduced_person', locale).format(final=fmt.fraction(F(1, 3)))])
                    self.assertEqual([s['persons'] for s in steps], [[], ['G']])
                    self.assertTrue(all(s['sources'][0]['key'] == 'bequest_competing' for s in steps))

    def test_rounded_amounts_still_add_up(self):
        for amount in (7, 100, 90001, 99999):
            for bequest in (1, amount // 3, amount // 2, amount):
                with self.subTest(amount=amount, bequest=bequest):
                    self.reconciles(country(cap_split(amount=amount, bequests=[('G', bequest)])))
                    self.reconciles(country(self.one_grandson(amount=amount, bequests=[('G', bequest)])))

    def test_gift_gives_an_offset_step(self):
        shown = country(cap_split(amount=90000, gifts=[('G', 5000)]))
        offsets = [s for s in shown.bequest['steps'] if s['key'] == 'offset']
        self.assertEqual([s['persons'] for s in offsets], [['G'], ['G']])
        self.assertEqual(frac(by_person(shown)['G']['share']), F(150, 900))
        self.assertEqual(by_person(shown)['G']['amount']['amount_minor'] + by_person(shown)['H']['amount']['amount_minor'],
                         shown.bequest['amount']['amount_minor'])

    def test_rounded_offsets_give_a_rounding_step_before_the_split(self):
        rule_set, _own = preset()
        family = answer_all(c.parse_family(filled(cap_split(amount=90000, gifts=[('G', 5000)]), rule_set)), rule_set)
        from engine import evaluate, thaw
        proof = thaw(evaluate(family, rule_set).proof)
        self.assertNotIn('offsets_rounded', proof['obligatory_bequest'])
        for locale in LOCALES:
            plain = country(cap_split(amount=90000, gifts=[('G', 5000)]), locale)
            self.assertEqual(sum(s['key'] == 'offset' for s in plain.bequest['steps']), 2)
        import presentation.bequest as pb
        original = pb.evidence_of

        def rounded(proof):
            found = dict(original(proof))
            found['offsets_rounded'] = {'numerator': 1, 'denominator': 10000}
            return found
        pb.evidence_of = rounded
        try:
            for locale in LOCALES:
                with self.subTest(locale=locale):
                    shown = country(cap_split(amount=90000, gifts=[('G', 5000)]), locale)
                    keys = [s['key'] for s in shown.bequest['steps']]
                    step = [s for s in shown.bequest['steps'] if s['key'] == 'offset'][-1]
                    unit = p.formatting.formatter(locale).fraction(F(1, 10000))
                    self.assertEqual(step['text'], i18n.term('bequest.step.offsets_rounded', locale).format(unit=unit))
                    self.assertEqual(keys.index('offset', len(keys) - 1 - keys[::-1].index('offset')) + 1,
                                     keys.index('split'))
                    self.assertEqual(step['sources'][0]['kind'], 'statute')
                    self.assertEqual(step['sources'][0]['key'], 'bequest_offsets')
        finally:
            pb.evidence_of = original

    def test_root_gift_gives_a_root_offset_step(self):
        shown = country(cap_split(amount=90000, gifts=[('S', 3000)]))
        offsets = [s for s in shown.bequest['steps'] if s['key'] == 'offset']
        self.assertEqual([s['persons'] for s in offsets], [['S']])

    def test_offsets_none_has_no_offset_step(self):
        shown = country(cap_split(amount=90000), rule_overrides={'bequest_offsets': 'none'})
        self.assertNotIn('offset', [s['key'] for s in shown.bequest['steps']])

    def test_equal_split_wording(self):
        male = country(cap_split()).bequest['steps'][4]['text']
        equal = country(cap_split(), rule_overrides={'bequest_split': 'equal'}).bequest['steps'][4]['text']
        self.assertNotEqual(male, equal)

    def test_two_phase_states_its_factor(self):
        shown = country(cap_split(), rule_overrides={'bequest_method': 'two_phase'})
        self.assertEqual(shown.bequest['method']['code'], 'two_phase')
        self.assertIn('two-phase', shown.bequest['steps'][1]['text'])

    def test_a_later_death_keeps_the_block_of_the_first_estate(self):
        document = cap_split(amount=90000)
        document['persons'][3]['status'], document['persons'][3]['death_order'] = 'died_later', 2
        document['persons'].append({'id': 'K', 'gender': 'male', 'name': None, 'relationship': 'son',
                                    'status': 'alive', 'death_order': None})
        document['estates'].append({'order': 2, 'deceased': 'G', 'heirs': [{'person': 'K', 'relationship': 'son'}]})
        shown = country(document)
        block = shown.bequest
        self.assertEqual(frac(block['share']), F(1, 3))
        self.assertEqual(block['amount']['amount_minor'], 30000)
        self.assertEqual(block['beneficiaries'], ['H'])
        self.assertEqual(len(shown.evidence), 2)

    def test_zero_entitlement_is_still_emitted(self):
        # the gift to S takes the whole branch: the bequest is 0 and the steps explain it
        shown = country(cap_split(amount=90000, gifts=[('S', 90000)]))
        block = shown.bequest
        self.assertEqual(frac(block['share']), 0)
        self.assertEqual(block['amount']['amount_minor'], 0)
        self.assertEqual(frac(block['remainder']['share']), 1)
        self.assertTrue(block['steps'])
        self.assertTrue(all(frac(by_person(shown)[b]['share']) == 0 for b in block['beneficiaries']))

    def test_an_excluded_heir_step(self):
        document = doc([('S', 'son', 'died_before_or_with'), ('G', 'son_of_son', 'alive'), ('D', 'daughter', 'alive')],
                       ['G', 'D'], [('parent_of', 'S', 'G')])
        shown = country(document)
        block = shown.bequest
        self.assertEqual(block['beneficiaries'], [])
        self.assertEqual(frac(block['share']), 0)
        excluded = [s for s in block['steps'] if s['key'] == 'excluded_heirs']
        self.assertEqual([s['persons'] for s in excluded], [['G']])

    def test_a_depth_exclusion_is_not_said_to_already_inherit(self):
        document = doc([('X', 'son', 'alive'), ('S', 'son', 'died_before_or_with'),
                        ('P', 'son_of_son', 'died_before_or_with'), ('GG', 'son_of_son_of_son', 'alive')],
                       ['X'], [('parent_of', 'S', 'P'), ('parent_of', 'P', 'GG')])
        block = country(document, rule_overrides={'bequest_son_line_depth': 1}).bequest
        self.assertNotIn('excluded_heirs', [s['key'] for s in block['steps']])
        self.assertEqual(block['beneficiaries'], [])
        self.assertEqual(block['steps'][0]['text'], i18n.term('bequest.step.eligibility_none', 'en'))
        self.assertEqual(block['steps'][0]['persons'], [])

    def test_the_split_states_the_amount_the_rows_divide(self):
        block = country(cap_split(amount=90000, gifts=[('S', 3000)])).bequest
        split = next(s for s in block['steps'] if s['key'] == 'split')
        # capped 1/3 less the 30 gift (1/30 of 900) is 3/10 of the estate
        self.assertIn('3/10', split['text'])

    def test_a_later_death_never_gives_a_negative_remainder_amount(self):
        document = doc([('X', 'son', 'alive'), ('S', 'son', 'died_before_or_with'), ('G', 'son_of_son', 'died_later', 2),
                        ('K', 'son', 'alive')], ['X'], [('parent_of', 'S', 'G')], amount=3,
                       later=[{'order': 2, 'deceased': 'G', 'heirs': [{'person': 'K', 'relationship': 'son'}]}])
        shown = country(document)  # parses its own dump
        block = shown.bequest
        self.assertGreaterEqual(block['amount']['amount_minor'], 0)
        self.assertGreaterEqual(block['remainder']['amount']['amount_minor'], 0)
        self.assertEqual(block['amount']['amount_minor'] + block['remainder']['amount']['amount_minor'], 3)

    def test_no_names_in_text(self):
        document = cap_split(amount=90000)
        for row in document['persons']:
            row['name'] = 'Zaynab' if row['id'] == 'G' else row['name']
        block = country(document).bequest
        self.assertNotIn('Zaynab', repr(block))


class CitationTests(unittest.TestCase):
    def test_a_missing_bequest_citation_fails_closed(self):
        _rule_set, own = preset()
        for key in ('bequest_cap', 'bequest_method', 'bequest_competing', 'bequest_offsets', 'bequest_lines'):
            with self.subTest(key):
                broken = {k: v for k, v in own.items() if k != key}
                with self.assertRaises(PresentationError) as raised:
                    country(cap_split(amount=90000), citations=broken)
                self.assertEqual(raised.exception.code, 'citation_missing')

    def test_a_gap_citation_is_not_a_statute(self):
        _rule_set, own = preset()
        broken = {**own, 'bequest_split': {'gap_school': 'hanafi'}}
        with self.assertRaises(PresentationError) as raised:
            country(cap_split(amount=90000), citations={**broken, 'bequest_lines': own['bequest_lines']})
        self.assertEqual(raised.exception.code, 'citation_missing')


class OtherBasisTests(unittest.TestCase):
    def test_school_and_compare_have_no_block(self):
        fam = answer_all(c.parse_family(filled(cap_split(amount=90000), preset()[0])), preset()[0])
        for basis in ({'kind': 'compare'}, {'kind': 'school', 'school': 'hanafi'}):
            resolved = c.resolve_basis(basis, {})
            out = p.outcome(fam, resolved)
            shown = p.present(out, resolved, 'en', None)
            self.assertIsNone(shown.bequest)
            self.assertEqual(c.dump_presented_result(shown)['bequest'], None)
            self.assertEqual(shown.version, 7)

    def test_a_country_without_bequest_rules_has_no_block(self):
        data = {'schema_version': 1, 'id': 'xc', 'version': '2026-01-01', 'default_school': 'hanafi',
                'default_currency': 'SAR', 'settings': {}, 'rules': {},
                'citations': {k: {'gap_school': 'hanafi'} for k in ALL_RULE_SCHEMA},
                'reviewed_by': None, 'reviewed_on': None}
        rule_set = parse_preset(data)
        resolved = c.resolve_basis({'kind': 'country', 'preset_id': 'xc', 'preset_version': '2026-01-01'},
                                   {('xc', '2026-01-01'): 'hanafi'})
        fam = answer_all(c.parse_family(doc([('W', 'wife', 'alive'), ('X', 'son', 'alive')], ['W', 'X'])), rule_set)
        shown = p.present(p.outcome(fam, resolved, rule_set), resolved, 'en', None, country={
            'name': 'Xaland', 'version_label': '2026-01-01', 'beta': True, 'citations': data['citations']})
        self.assertIsNone(shown.bequest)

    def test_refused_has_no_block(self):
        shown = country(cap_split(), fill=False)  # unknown offsets: facts_required
        self.assertEqual(shown.state, 'refused')
        self.assertIsNone(shown.bequest)


class LocaleTests(unittest.TestCase):
    def test_text_comes_from_the_catalogs_in_babel_digits(self):
        for locale in LOCALES:
            with self.subTest(locale):
                block = country(cap_split(amount=90000), locale).bequest
                self.assertEqual(block['label'], i18n.term('bequest.label', locale))
                self.assertEqual(block['share']['text'], p.formatting.formatter(locale).fraction(F(1, 3)))
                self.assertEqual(block['remainder']['text'], i18n.term('bequest.remainder', locale).format(
                    fraction=p.formatting.formatter(locale).fraction(F(2, 3))))


class ParserTests(unittest.TestCase):
    def dumped(self):
        return c.dump_presented_result(country(cap_split(amount=90000)))

    def assertInvalid(self, mutate):
        data = copy.deepcopy(self.dumped())
        mutate(data)
        with self.assertRaises(ContractError):
            c.parse_presented_result(data)

    def test_round_trip(self):
        data = self.dumped()
        self.assertEqual(c.dump_presented_result(c.parse_presented_result(data)), data)

    def test_rejections(self):
        def set_(path, value):
            def run(data):
                target = data['bequest']
                for key in path[:-1]:
                    target = target[key]
                target[path[-1]] = value
            return run
        self.assertInvalid(set_(['beneficiaries'], ['H', 'G']))
        self.assertInvalid(set_(['beneficiaries'], ['G', 'G']))
        self.assertInvalid(set_(['share'], {'fraction': {'numerator': 1, 'denominator': 2}, 'text': '1/2', 'dir': 'ltr'}))
        self.assertInvalid(set_(['remainder', 'share'], {'fraction': {'numerator': 1, 'denominator': 2}, 'text': '1/2',
                                                          'dir': 'ltr'}))
        self.assertInvalid(set_(['amount'], None))
        self.assertInvalid(set_(['remainder', 'amount'], None))
        self.assertInvalid(set_(['steps'], []))
        self.assertInvalid(set_(['sources'], []))
        self.assertInvalid(set_(['steps', 0, 'sources'], []))
        self.assertInvalid(set_(['steps', 0, 'key'], 'other'))
        self.assertInvalid(set_(['method', 'code'], 'three_pass'))

    def test_a_voluntary_part_must_reconcile(self):
        document = doc([('X', 'son', 'alive'), ('Y', 'son', 'alive'), ('Z', 'son', 'alive'),
                        ('S', 'son', 'died_before_or_with'), ('G', 'son_of_son', 'alive')], ['X', 'Y', 'Z', 'G'],
                       [('parent_of', 'S', 'G')], amount=90000, bequests=[('G', 27000)])
        data = c.dump_presented_result(country(document))
        self.assertEqual(c.dump_presented_result(c.parse_presented_result(data)), data)
        zero = {'fraction': {'numerator': 0, 'denominator': 1}, 'text': '0', 'dir': 'ltr'}
        for key, value in (('share', zero), ('amount', None), ('label', ''), ('share', data['bequest']['share'])):
            broken = copy.deepcopy(data)
            broken['bequest']['voluntary'][key] = value
            with self.subTest(key=key), self.assertRaises(ContractError):
                c.parse_presented_result(broken)
        broken = copy.deepcopy(data)
        del broken['bequest']['voluntary']
        with self.assertRaises(ContractError):
            c.parse_presented_result(broken)

    def test_only_a_country_answer(self):
        data = self.dumped()
        data['basis'] = {'kind': 'school', 'school': 'hanafi'}
        with self.assertRaises(ContractError):
            c.parse_presented_result(data)
