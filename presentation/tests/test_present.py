"""Presentation tests: unittest only, no Django. Every row of the I/O matrix, in ar, en and fr."""
import ast
import json
import math
import unittest
from unittest import mock
from datetime import datetime, timezone
from decimal import Decimal
from fractions import Fraction as F
from pathlib import Path

from babel import Locale, numbers

import i18n
import presentation as p
from engine import contracts as c
from engine.contracts.family import Currency
from engine.tests.test_core import MALIKIYYA, family_document, later_deaths_document, person

ROOT = Path(__file__).resolve().parent.parent
LOCALES = ('ar', 'en', 'fr')
COMPARE = {'kind': 'compare'}


def family(relationships, estate=None, names=None, edges=(), statuses=None):
    document = family_document(relationships)
    document['estate'] = {'amount_minor': estate, 'currency': None}
    for index, entry in enumerate(document['persons']):
        if names and names[index]:
            entry['name'] = names[index]
    document['edges'] = list(edges)
    return c.parse_family(document)


def run(fam, basis=COMPARE, locale='en', currency=None, enabled=None):
    resolved = c.resolve_basis(basis, {})
    out = p.outcome(fam, resolved)
    result = p.present(out, resolved, locale, currency)
    assert c.parse_presented_result(c.dump_presented_result(result)) == result
    return result


def babel_of(locale):
    config = i18n.locale_config(locale)
    return Locale.parse(config['babel_locale']), config['numbering_system']


class MatrixTests(unittest.TestCase):
    def test_compare_agreement(self):
        for locale in LOCALES:
            with self.subTest(locale):
                r = run(family(['wife', 'mother', 'daughter', 'daughter', 'daughter'], 100000), locale=locale)
                self.assertEqual((r.state, r.comparison_outcome), ('answer', 'agreement'))
                self.assertEqual(r.school_line['code'], 'same_in_all_schools')
                self.assertEqual(r.school_line['text'], i18n.term('comparison.same_in_all_schools', locale))
                self.assertIsNone(r.comparison)
                self.assertEqual([row['share']['fraction']['denominator'] for row in r.rows], [8, 40, 30, 30, 30])
                self.assertEqual(r.locale, locale)
                self.assertEqual(r.direction, 'rtl' if locale == 'ar' else 'ltr')

    def test_compare_difference_names_the_affected_persons(self):
        r = run(family(['grandfather', 'brother']))
        self.assertEqual((r.state, r.comparison_outcome, r.rows, r.evidence), ('selection_required', 'difference', (), ()))
        self.assertEqual([s['school'] for s in r.comparison['schools']], list(c.codes.SUNNI_SCHOOLS))
        self.assertEqual(r.comparison['differing_persons'], ['h0', 'h1'])
        by = {s['school']: {x['person']: x['share']['fraction'] for x in s['shares']} for s in r.comparison['schools']}
        self.assertEqual(by['hanafi']['h0'], {'numerator': 1, 'denominator': 1})
        self.assertEqual(by['hanbali']['h0'], {'numerator': 1, 'denominator': 2})
        hanafi = {x['person']: x['blocked'] for x in r.comparison['schools'][0]['shares']}
        self.assertEqual(hanafi, {'h0': False, 'h1': True})
        self.assertEqual((r.rounding, r.unallocated), (None, None))

    def test_partial_refusal_is_a_difference(self):
        r = run(family(MALIKIYYA))
        self.assertEqual((r.state, r.comparison_outcome), ('selection_required', 'difference'))
        by = {s['school']: s for s in r.comparison['schools']}
        self.assertEqual(by['maliki']['status'], 'refused')
        self.assertEqual(by['maliki']['refusal']['reason'], 'malikiyya_disputed')
        self.assertEqual(by['maliki']['shares'], [])
        self.assertEqual(r.refusals, ({'school': 'maliki', 'reason': 'malikiyya_disputed',
                                       'text': i18n.term('refusal.malikiyya_disputed', 'en')},))
        self.assertEqual([by[s]['status'] for s in ('hanafi', 'shafii', 'hanbali')], ['calculated'] * 3)
        out = p.outcome(family(MALIKIYYA), c.resolve_basis(COMPARE, {}))
        cmp = p.compare(out)
        self.assertTrue(cmp.selection_required)
        self.assertEqual(c.parse_comparison(c.dump_comparison(cmp)), cmp)

    def test_all_refused(self):
        for locale in LOCALES:
            r = run(family(['father', 'father']), locale=locale)
            self.assertEqual((r.state, r.comparison_outcome), ('refused', 'all_refused'))
            self.assertEqual([(x['reason'], x['text'], x['school']) for x in r.refusals],
                             [('invalid_family', i18n.term('refusal.invalid_family', locale), None)])
            self.assertEqual((r.rows, r.rounding, r.unallocated, r.comparison, r.evidence), ((), None, None, None, ()))

    def test_family_with_bequest_is_all_refused(self):
        document = family_document(['son', 'wife'])
        document['bequests'].append({'branch': 'h0', 'amount_minor': 1000})
        r = run(c.parse_family(document))
        self.assertEqual((r.state, r.comparison_outcome), ('refused', 'all_refused'))
        self.assertEqual([x['reason'] for x in r.refusals], ['invalid_family'])
        self.assertEqual((r.rows, r.comparison, r.evidence), ((), None, ()))

    def test_jafari_refuses(self):
        r = run(family(['son'], 1000), {'kind': 'school', 'school': 'jafari'})
        self.assertEqual((r.state, [x['reason'] for x in r.refusals]), ('refused', ['school_not_supported']))
        self.assertEqual(r.refusals[0]['school'], 'jafari')
        self.assertEqual((r.rows, r.rounding, r.unallocated, r.school_line), ((), None, None, None))

    def test_school_basis_answer(self):
        for locale in LOCALES:
            r = run(family(['grandfather', 'brother']), {'kind': 'school', 'school': 'hanafi'}, locale)
            self.assertEqual((r.state, r.comparison_outcome, r.comparison), ('answer', 'difference', None))
            self.assertEqual(r.school_line, {'code': 'school', 'text': i18n.term('school.hanafi', locale)})

    def test_rounding(self):
        r = run(family(['son', 'son', 'son'], 100), currency=Currency('USD', True))
        self.assertEqual([row['amount']['amount_minor'] for row in r.rows], [33, 33, 33])
        self.assertEqual(r.rounding['amount_minor'], 1)
        self.assertIsNone(r.unallocated)

    def test_negative_rounding(self):
        r = run(family(['son', 'son'], 101))
        self.assertEqual([row['amount']['amount_minor'] for row in r.rows], [51, 51])
        self.assertEqual(r.rounding['amount_minor'], -1)

    def test_unallocated_is_separate_from_rounding(self):
        r = run(family(['wife'], 100001), {'kind': 'school', 'school': 'hanbali'})
        self.assertEqual(r.unallocated['fraction'], {'numerator': 3, 'denominator': 4})
        self.assertEqual(r.rows[0]['amount']['amount_minor'], 25000)
        self.assertEqual(r.unallocated['amount']['amount_minor'], 75001)
        self.assertEqual(r.rounding, None)
        r = run(family(['wife'], 6), {'kind': 'school', 'school': 'hanbali'})
        self.assertEqual((r.rows[0]['amount']['amount_minor'], r.unallocated['amount']['amount_minor']), (2, 5))
        self.assertEqual(r.rounding['amount_minor'], -1)

    def test_no_estate(self):
        r = run(family(['wife'], None), {'kind': 'school', 'school': 'hanbali'})
        self.assertEqual([row['amount'] for row in r.rows], [None])
        self.assertEqual((r.rounding, r.unallocated['amount']), (None, None))
        self.assertIsNotNone(r.unallocated)

    def test_precision_follows_the_currency(self):
        for code, digits, shown in (('KWD', 3, 'KWD'), ('JPY', 0, 'JP')):
            with self.subTest(code):
                r = run(family(['son'], 12345), currency=Currency(code, True))
                amount = r.rows[0]['amount']
                self.assertEqual((amount['amount_minor'], amount['currency']), (12345, code))
                self.assertEqual(amount['text'], numbers.format_currency(Decimal(12345).scaleb(-digits), code, locale='en',
                                                                        numbering_system='latn'))

    def test_displayed_minor_units_reconcile_to_the_estate(self):
        cases = ((['son', 'son', 'son'], 100, None, 1), (['son', 'son'], 101, None, -1), (['son', 'son'], 100, None, None),
                 (['wife'], 6, {'kind': 'school', 'school': 'hanbali'}, -1))
        for code, digits in (('USD', 2), ('KWD', 3), ('JPY', 0)):
            for locale in LOCALES:
                babel_locale, numbering = babel_of(locale)
                for relationships, estate, basis, expected in cases:
                    with self.subTest(code=code, locale=locale, estate=estate, relationships=relationships):
                        fam = family(relationships, estate)
                        r = run(fam, basis or COMPARE, locale, Currency(code, True))
                        rows = sum(row['amount']['amount_minor'] for row in r.rows)
                        unallocated = r.unallocated['amount']['amount_minor'] if r.unallocated else 0
                        rounding = r.rounding['amount_minor'] if r.rounding else 0
                        self.assertEqual(rows + unallocated + rounding, estate)
                        self.assertEqual(rounding, expected or 0)
                        self.assertEqual(r.rounding is None, expected is None)
                        for row in r.rows:
                            fraction = row['share']['fraction']
                            self.assertEqual(math.gcd(fraction['numerator'], fraction['denominator']), 1)
                            self.assertEqual(row['share']['text'], f"{fraction['numerator']}/{fraction['denominator']}")
                        if r.rounding:
                            self.assertEqual(r.rounding['text'], numbers.format_currency(
                                Decimal(expected).scaleb(-digits), code, locale=babel_locale, numbering_system=numbering))
                            self.assertEqual((r.rounding['text'].count('-') + r.rounding['text'].count('‎-')
                                              + r.rounding['text'].count('؜-')) > 0, expected < 0)

    def test_minor_units(self):
        self.assertEqual(p.minor_units('1.5', 'USD'), 150)
        self.assertEqual(p.minor_units('2', 'JPY'), 2)
        self.assertEqual(p.minor_units('1.234', 'KWD'), 1234)
        for text, code in (('1.5', 'JPY'), ('1.234', 'USD'), ('0', 'USD'), ('-1', 'USD'), ('1e3', 'USD'), (' 1', 'USD'),
                           ('1,5', 'USD'), ('', 'USD'), ('NaN', 'USD'), (1.5, 'USD'), ('99999999999999999999', 'USD')):
            with self.subTest(text):
                with self.assertRaises(p.PresentationError) as raised:
                    p.minor_units(text, code)
                self.assertEqual(raised.exception.code, 'invalid_amount')
        with self.assertRaises(p.PresentationError) as raised:
            p.minor_units('1', 'XYZ')
        self.assertEqual(raised.exception.code, 'invalid_currency')

    def test_no_heirs_is_a_typed_error(self):
        with self.assertRaises(p.PresentationError) as raised:
            run(family([]), {'kind': 'school', 'school': 'hanbali'})
        self.assertEqual(raised.exception.code, 'no_heirs')

    def test_unknown_currency(self):
        with self.assertRaises(p.PresentationError) as raised:
            run(family(['son'], 100), currency=Currency('XYZ', True))
        self.assertEqual(raised.exception.code, 'invalid_currency')

    def test_explicit_and_defaulted_currency(self):
        fam = family(['son'], 100)
        self.assertEqual(run(fam, locale='ar', currency=Currency('EUR', True)).rows[0]['amount']['currency'], 'EUR')
        # The caller resolved the default: the code it gives is used whether or not it was chosen; none gives the Locale's.
        self.assertEqual(run(fam, locale='ar', currency=Currency('EUR', False)).rows[0]['amount']['currency'], 'EUR')
        self.assertEqual(run(fam, locale='ar', currency=None).rows[0]['amount']['currency'], 'SAR')
        self.assertEqual([p.default_currency(l) for l in LOCALES], ['SAR', 'USD', 'EUR'])
        self.assertEqual(p.default_currency('en', preset=type('P', (), {'default_currency': 'KWD'})()), 'KWD')
        self.assertEqual(p.default_currency('en', preset={'default_currency': 'LBP'}), 'LBP')

    def test_unregistered_locale_falls_back(self):
        r = run(family(['son'], 100), locale='de')
        self.assertEqual(r.locale, 'en')
        self.assertEqual(r.rows[0]['relationship']['translated']['text'], i18n.term('relationship.son', 'en'))

    def test_a_relationship_term_missing_in_the_locale_reads_in_english_marked_en(self):
        self.assertEqual(i18n.term_with_locale('relationship.son', 'ur'), (i18n.term('relationship.son', 'ur'), 'ur'))
        real = {code: i18n.catalog(code) for code in i18n.published_codes()}
        gap = type('Gap', (), {'terms': {key: entry for key, entry in real['ur'].terms.items() if key != 'relationship.son'}})()
        i18n.term.cache_clear()
        try:
            with mock.patch.object(i18n, 'catalog', side_effect=lambda code: gap if code == 'ur' else real[code]):
                self.assertEqual(i18n.term_with_locale('relationship.son', 'ur'), (i18n.term('relationship.son', 'en'), 'en'))
                translated = run(family(['son'], 100), locale='ur').rows[0]['relationship']['translated']
        finally:
                i18n.term.cache_clear()
        self.assertEqual(translated, {'text': i18n.term('relationship.son', 'en'), 'lang': 'en', 'dir': 'ltr'})
        present_ur = run(family(['son'], 100), locale='ur').rows[0]['relationship']['translated']
        self.assertEqual(present_ur['lang'], 'ur')
        self.assertEqual(present_ur['dir'], 'rtl')

    def test_a_person_in_two_estates_keeps_the_first_estate_relationship(self):
        fam = c.parse_family(later_deaths_document(second_heirs=(('h1', 'mother'),)))
        r = run(fam, {'kind': 'school', 'school': 'hanbali'})
        self.assertEqual([row['person'] for row in r.rows], ['h1'])
        self.assertEqual(r.rows[0]['relationship']['translated']['text'], i18n.term('relationship.wife', 'en'))

    def test_later_deaths(self):
        document = later_deaths_document()
        document['estate'] = {'amount_minor': 1200, 'currency': None}
        fam = c.parse_family(document)
        resolved = c.resolve_basis({'kind': 'school', 'school': 'hanbali'}, {})
        out = p.outcome(fam, resolved)
        r = p.present(out, resolved, 'en', None)
        result = out.evaluations[0][1].result
        from engine import final_shares
        final = final_shares(result)
        self.assertEqual([row['person'] for row in r.rows], ['h1', 'h2'])
        self.assertEqual({row['person']: F(row['share']['fraction']['numerator'], row['share']['fraction']['denominator'])
                          for row in r.rows}, final)
        self.assertEqual([e['order'] for e in r.evidence], [1, 2])
        self.assertEqual((r.evidence[0]['deceased'], r.evidence[0]['inherited']), (None, None))
        self.assertEqual(r.evidence[1]['deceased'], 'h0')
        inherited = result.layers[0].inherited
        self.assertEqual(r.evidence[1]['inherited']['fraction'], {'numerator': inherited.numerator,
                                                                  'denominator': inherited.denominator})


class RowTests(unittest.TestCase):
    def test_rows_labels_and_isolation(self):
        for locale in LOCALES:
            with self.subTest(locale):
                r = run(family(['wife', 'son'], 1000, names=['Layla', None]), {'kind': 'school', 'school': 'hanbali'}, locale)
                wife, son = r.rows
                self.assertEqual(wife['name'], {'text': 'Layla', 'dir': 'auto'})
                self.assertIsNone(son['name'])
                self.assertEqual(wife['relationship']['translated'],
                                 {'text': i18n.term('relationship.wife', locale), 'lang': locale,
                                  'dir': 'rtl' if locale == 'ar' else 'ltr'})
                self.assertEqual(wife['relationship']['original'],
                                 {'text': i18n.term('relationship.wife', 'ar'), 'lang': 'ar', 'dir': 'rtl'})
                self.assertEqual((wife['kind'], son['kind']), ('fixed', 'residue'))
                for value in (wife['share'], wife['percent'], wife['kirat']):
                    self.assertEqual(value['dir'], 'ltr')
                self.assertEqual(wife['amount']['dir'], 'auto')
                left = run(family(['wife'], 1000), {'kind': 'school', 'school': 'hanbali'}, locale).unallocated
                self.assertEqual((left['dir'], left['amount']['dir']), ('ltr', 'auto'))

    def test_no_control_characters_are_injected(self):
        r = run(family(['wife', 'son'], 1000, names=['Layla', None]), {'kind': 'school', 'school': 'hanbali'}, 'en')
        for row in r.rows:
            for value in (row['share']['text'], row['percent']['text'], row['kirat']['text'], row['amount']['text']):
                self.assertFalse(any(ord(ch) < 32 or 0x200B <= ord(ch) <= 0x200F or 0x2066 <= ord(ch) <= 0x2069
                                     for ch in value), value)

    def test_blocked_persons_are_rows_with_zero_share(self):
        r = run(family(['son', 'brother'], 100), {'kind': 'school', 'school': 'hanbali'})
        brother = r.rows[1]
        self.assertEqual((brother['blocked'], brother['kind'], brother['share']['fraction']['numerator']),
                         (True, 'blocked', 0))
        self.assertEqual(brother['amount']['amount_minor'], 0)

    def test_evidence_follows_the_result(self):
        r = run(family(['wife', 'mother', 'daughter', 'daughter', 'daughter']), {'kind': 'school', 'school': 'hanbali'}, 'fr')
        entry = r.evidence[0]
        self.assertEqual([h['person'] for h in entry['heirs']], ['h0', 'h1', 'h2', 'h3', 'h4'])
        self.assertEqual(entry['heirs'][0]['verses'], [{'code': 'quran_4_12', 'text': i18n.term('proof.verse.quran_4_12', 'fr')}])
        self.assertEqual([s['step'] for s in entry['steps']], ['base', 'radd', 'correction'])
        self.assertEqual(entry['steps'][0]['text'], i18n.term('proof.step.base', 'fr'))
        self.assertEqual(entry['school_rules'], [{'code': 'radd', 'text': i18n.term('proof.school_rule.radd', 'fr')}])


class SharedGroupTests(unittest.TestCase):
    """Story 12.3: the server words a fixed share that several heirs split; nobody else divides."""

    HANBALI = {'kind': 'school', 'school': 'hanbali'}

    def groups(self, relationships, basis=HANBALI, locale='en'):
        r = run(family(relationships), basis, locale)
        return {h['person']: h['group'] for h in r.evidence[0]['heirs']}

    def test_two_wives_share_an_eighth(self):
        groups = self.groups(['wife', 'wife', 'son'])
        for person in ('h0', 'h1'):
            group = groups[person]
            self.assertEqual((group['count'], group['fraction']['fraction'], group['share']['fraction']),
                             (2, {'numerator': 1, 'denominator': 8}, {'numerator': 1, 'denominator': 16}))
            self.assertEqual(group['text'], '2 heirs share the prescribed 1/8 together: 1/16 each before any adjustment')
        self.assertIsNone(groups['h2'])

    def test_both_grandmothers_share_a_sixth(self):
        groups = self.groups(['paternal_grandmother', 'maternal_grandmother', 'son'])
        for person in ('h0', 'h1'):
            self.assertEqual((groups[person]['count'], groups[person]['fraction']['fraction'],
                              groups[person]['share']['fraction']),
                             (2, {'numerator': 1, 'denominator': 6}, {'numerator': 1, 'denominator': 12}))

    def test_a_lone_heir_and_a_residuary_group_have_no_group(self):
        self.assertIsNone(self.groups(['wife', 'son'])['h0'])
        self.assertEqual(set(self.groups(['son', 'son']).values()), {None})

    def test_a_blocked_member_shrinks_the_group(self):
        both = ['father', 'paternal_grandmother', 'maternal_grandmother', 'son']
        # Hanbali: the father does not block his mother, so both grandmothers share a sixth.
        hanbali = self.groups(both)
        self.assertIsNone(hanbali['h0'])
        for person in ('h1', 'h2'):
            self.assertEqual((hanbali[person]['count'], hanbali[person]['share']['fraction']),
                             (2, {'numerator': 1, 'denominator': 12}))
        # Hanafi: the father blocks his mother, so the maternal grandmother is alone and has no group.
        hanafi = self.groups(both, {'kind': 'school', 'school': 'hanafi'})
        self.assertEqual(hanafi, {'h0': None, 'h1': None, 'h2': None, 'h3': None})
        r = run(family(both), {'kind': 'school', 'school': 'hanafi'})
        self.assertTrue(next(row for row in r.rows if row['person'] == 'h1')['blocked'])

    def test_a_later_estate_picks_its_own_table(self):
        document = later_deaths_document((('h2', 'wife'), ('h3', 'wife')))
        document['persons'].append(person('h3', 'wife'))
        r = run(c.parse_family(document), self.HANBALI)
        first, second = r.evidence
        self.assertEqual((first['order'], second['order']), (1, 2))
        self.assertEqual([h['group'] for h in first['heirs']], [None, None])
        self.assertEqual([h['person'] for h in second['heirs']], ['h2', 'h3'])
        for heir in second['heirs']:
            self.assertEqual((heir['group']['count'], heir['group']['fraction']['fraction'],
                              heir['group']['share']['fraction']),
                             (2, {'numerator': 1, 'denominator': 4}, {'numerator': 1, 'denominator': 8}))

    def test_arabic_text_uses_babel_digits_and_fr_uses_its_own_wording(self):
        ar = self.groups(['wife', 'wife', 'son'], locale='ar')['h0']
        self.assertEqual(ar['count'], 2)
        from presentation.formatting import formatter
        fmt = formatter('ar')
        self.assertEqual(ar['text'], i18n.term('proof.group.shared', 'ar').format(
            count=fmt.integer(2), fraction=fmt.fraction(F(1, 8)), share=fmt.fraction(F(1, 16))))
        fr = self.groups(['wife', 'wife', 'son'], locale='fr')['h0']
        self.assertEqual(fr['text'], '2 héritiers se partagent la part prescrite de 1/8, soit 1/16 chacun avant tout ajustement')

    def test_group_is_exact_and_validated(self):
        r = run(family(['wife', 'wife', 'son']), self.HANBALI)
        data = c.dump_presented_result(r)
        group = data['evidence'][0]['heirs'][0]['group']
        data['evidence'][0]['heirs'][0]['group'] = {**group, 'count': 3}
        with self.assertRaises(c.ContractError):
            c.parse_presented_result(data)

    def test_version_four_is_unsupported(self):
        data = c.dump_presented_result(run(family(['wife', 'son']), self.HANBALI))
        self.assertEqual(data['version'], 7)
        data['version'] = 4
        with self.assertRaises(c.ContractError) as raised:
            c.parse_presented_result(data)
        self.assertEqual(raised.exception.code, 'unsupported_version')


def percent_of(numerator, denominator):
    """reports.report.percent_of, copied: the PDF's formula (this module may not import Django)."""
    tenths = (numerator * 2000 + denominator) // (2 * denominator)
    return f'{tenths // 10}.{tenths % 10}'


def kirat_of(numerator, denominator):
    """reports.report.kirat_of, copied."""
    hundredths = (numerator * 4800 + denominator) // (2 * denominator)
    return f'{hundredths // 100}.{hundredths % 100:02}'


class NumberTests(unittest.TestCase):
    def test_babel_strings(self):
        row_of = lambda locale: run(family(['wife', 'son'], 100000), {'kind': 'school', 'school': 'hanbali'}, locale).rows[0]
        expected = {'en': ('12.5%', '3.00'), 'fr': ('12,5\xa0%', '3,00')}
        for locale in LOCALES:
            with self.subTest(locale):
                row = row_of(locale)
                babel, numbering = babel_of(locale)
                amount = numbers.format_currency(Decimal('125.00'), i18n.locale_config(locale)['default_currency'],
                                                 locale=babel, numbering_system=numbering)
                self.assertEqual(row['amount']['text'], amount)
                self.assertEqual(row['share']['text'], '1/8')
                if locale in expected:
                    self.assertEqual((row['percent']['text'], row['kirat']['text']), expected[locale])
                else:
                    self.assertEqual(row['percent']['text'],
                                     numbers.format_percent(Decimal('0.125'), format=babel.percent_formats[None].pattern
                                                            .replace('#,##0', '#,##0.0', 1), locale=babel,
                                                            numbering_system=numbering))
                    self.assertEqual(row['kirat']['text'], '3.00')
        self.assertEqual(row_of('fr')['amount']['text'], '125,00\xa0\u20ac')
        self.assertEqual(row_of('en')['amount']['text'], '$125.00')

    def test_percent_and_kirat_are_half_up_in_decimal(self):
        from presentation.formatting import formatter
        f = formatter('en')
        self.assertEqual(f.percent(F(1, 3)), '33.3%')
        self.assertEqual(f.percent(F(1, 16)), '6.3%')       # 6.25 rounds up, Babel's half-even would give 6.2
        self.assertEqual(f.percent(F(1, 8)), '12.5%')
        self.assertEqual(f.percent(F(5, 1000)), '0.5%')
        self.assertEqual(f.kirat(F(1, 3)), '8.00')
        self.assertEqual(f.kirat(F(1, 16)), '1.50')
        self.assertEqual(f.kirat(F(1, 480)), '0.05')
        self.assertEqual(f.kirat(F(1, 960)), '0.03')        # 0.025 rounds up
        for n, d in ((1, 3), (1, 16), (7, 40), (1, 960), (1, 1), (0, 1), (5, 1000), (17, 48)):
            self.assertEqual(f.percent(F(n, d)), percent_of(n, d) + '%')
            self.assertEqual(f.kirat(F(n, d)), kirat_of(n, d))

    def test_fraction_is_reduced_and_ungrouped(self):
        from presentation.formatting import formatter
        self.assertEqual(formatter('en').fraction(F(2, 6)), '1/3')
        self.assertEqual(formatter('ar').fraction(F(12345, 123457)), '12345/123457')

    def test_no_float_in_the_output(self):
        r = run(family(['wife', 'mother', 'daughter', 'daughter', 'daughter'], 100000), locale='ar')

        def walk(value):
            if isinstance(value, float):
                self.fail('float in a PresentedResult')
            if isinstance(value, dict):
                [walk(v) for v in value.values()]
            if isinstance(value, (list, tuple)):
                [walk(v) for v in value]
        walk(c.dump_presented_result(r))

    def test_format_datetime(self):
        stamp = datetime(2026, 11, 17, 9, 5, tzinfo=timezone.utc)
        self.assertEqual(p.format_datetime(stamp, 'en'), 'Nov 17, 2026, 9:05\u202fAM UTC')
        self.assertEqual(p.format_datetime(stamp, 'fr'), '17 nov. 2026, 09:05 TU')
        with self.assertRaises(ValueError):
            p.format_datetime(datetime(2026, 11, 17, 9, 5), 'en')


class NoticeTests(unittest.TestCase):
    def notices(self, fam, basis, locale='en', enabled=None, prompt=False):
        resolved = c.resolve_basis(basis, {('sa', '2026-01-01'): 'hanbali'})
        out = p.Outcome(fam, ())
        if enabled is None:
            return p.select_notices(resolved, locale, out, bequest_prompt=prompt)
        return p.select_notices(resolved, locale, out, enabled, bequest_prompt=prompt)

    def test_only_the_disclaimer_is_enabled_unless_the_caller_offers_the_prompt(self):
        self.assertEqual(p.ENABLED_NOTICES, frozenset({'disclaimer', 'country_notice', 'country_beta', 'obligatory_bequest_prompt', 'civil_law',
                                                           'locale_beta'}))
        for basis in (COMPARE, {'kind': 'school', 'school': 'hanafi'}):
            self.assertEqual(self.notices(family(['son']), basis), ('disclaimer', 'civil_law'))
        self.assertEqual(self.notices(family(['son']), {'kind': 'country', 'preset_id': 'sa', 'preset_version': '2026-01-01'}),
                         ('disclaimer', 'country_notice'))
        for locale in LOCALES:
            r = run(family(['son']), locale=locale)
            self.assertEqual(r.notices, ({'code': 'disclaimer', 'text': i18n.term('notice.disclaimer', locale)},
                                         {'code': 'civil_law', 'text': i18n.term('notice.civil_law', locale)}))
        refused = run(family(['father', 'father']))
        self.assertEqual([n['code'] for n in refused.notices], ['disclaimer', 'civil_law'])

    def test_enabled_notices_follow_their_predicates(self):
        from presentation.notices import notice_text, select_notices
        everything = frozenset(('disclaimer', 'country_notice', 'citation', 'civil_law', 'obligatory_bequest_prompt', 'locale_beta'))
        edges = [{'kind': 'parent_of', 'from': 'd1', 'to': 'k1'}]
        fam = c.parse_family({**family_document(['son']), 'persons': [person('h0', 'son'), person('d1', 'son', 'died_before_or_with'), person('k1', 'son')],
                              'edges': edges})
        plain = family(['son'])
        country = {'kind': 'country', 'preset_id': 'sa', 'preset_version': '2026-01-01'}
        school = {'kind': 'school', 'school': 'hanafi'}
        # ar, en and fr are reviewed Locales: no Locale Beta notice even when it is enabled
        self.assertEqual(self.notices(plain, COMPARE, enabled=everything), ('disclaimer', 'civil_law'))
        unreviewed = {**i18n.locale_config('en'), 'review': 'pending'}
        patcher = mock.patch('presentation.notices.i18n.locale_config', return_value=unreviewed)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.assertEqual(self.notices(plain, COMPARE, enabled=everything), ('disclaimer', 'civil_law', 'locale_beta'))
        self.assertEqual(self.notices(plain, school, enabled=everything), ('disclaimer', 'civil_law', 'locale_beta'))
        self.assertEqual(self.notices(plain, country, enabled=everything),
                         ('disclaimer', 'country_notice', 'citation', 'locale_beta'))
        # the family's shape no longer selects the notice: only the caller's engine answer does
        self.assertEqual(self.notices(fam, school, enabled=everything),
                         ('disclaimer', 'civil_law', 'locale_beta'))
        self.assertEqual(self.notices(fam, school, enabled=everything, prompt=True),
                         ('disclaimer', 'civil_law', 'obligatory_bequest_prompt', 'locale_beta'))
        self.assertEqual(self.notices(fam, country, enabled=everything, prompt=True),
                         ('disclaimer', 'country_notice', 'citation', 'locale_beta'))
        self.assertEqual(self.notices(plain, COMPARE, enabled=frozenset({'obligatory_bequest_prompt'}), prompt=True),
                         ('obligatory_bequest_prompt',))
        self.assertEqual(self.notices(fam, COMPARE, prompt=True), ('disclaimer', 'civil_law', 'obligatory_bequest_prompt', 'locale_beta'))
        self.assertEqual(self.notices(fam, COMPARE), ('disclaimer', 'civil_law', 'locale_beta'))
        self.assertEqual(self.notices(fam, school, enabled=frozenset(), prompt=True), ())
        # Country Beta and Locale Beta are independent notices and show together, each with its own text.
        resolved = c.resolve_basis(country, {('sa', '2026-01-01'): 'hanbali'})
        both = select_notices(resolved, 'en', None, country={'beta': True})
        self.assertIn('country_beta', both)
        self.assertIn('locale_beta', both)
        self.assertNotEqual(notice_text('country_beta', 'en'), notice_text('locale_beta', 'en'))
        for locale in LOCALES:
            self.assertEqual(notice_text('obligatory_bequest_prompt', locale), i18n.term('notice.obligatory_bequest_prompt', locale))
            self.assertEqual(notice_text('locale_beta', locale), i18n.term('notice.locale_beta', locale))
        self.assertEqual(notice_text('locale_beta', 'en'), 'This translation has not yet been reviewed by a native speaker')
        shown = run(plain, locale='en')
        self.assertIn({'code': 'locale_beta', 'text': i18n.term('notice.locale_beta', 'en')}, shown.notices)


class CountryAnswerTests(unittest.TestCase):
    """Story 14.4: a Country Basis is evaluated with the preset's own RuleSet and presented with its own line."""
    COUNTRY = {'kind': 'country', 'preset_id': 'zz', 'preset_version': '2026-01-01'}
    PRESETS = {('zz', '2026-01-01'): 'hanbali'}

    def present(self, fam, locale='en', beta=True, rule_set=None):
        from engine import school_rule_set
        from presentation.countries import country_label
        resolved = c.resolve_basis(self.COUNTRY, self.PRESETS)
        out = p.outcome(fam, resolved, rule_set or school_rule_set('hanbali'))
        name, label = country_label('zz', '2026-01-01', locale)
        result = p.present(out, resolved, locale, None, country={
            'name': name, 'version_label': label, 'beta': beta,
            'citations': {key: {'gap_school': 'hanbali'} for key in c.codes.CITATION_KEYS}})
        assert c.parse_presented_result(c.dump_presented_result(result)) == result
        return result, name, label

    def test_the_country_line_shows_even_when_every_school_agrees(self):
        for locale in LOCALES:
            result, name, label = self.present(family(['wife', 'son']), locale)
            self.assertEqual(result.state, 'answer')
            self.assertEqual(result.school_line['code'], 'country')
            self.assertEqual(result.school_line['text'], i18n.term('basis.country_line', locale).format(country=name, date=label))
            self.assertIsNone(result.comparison_outcome)
            self.assertEqual([n['code'] for n in result.notices], ['disclaimer', 'country_beta'])
            self.assertEqual(result.notices[1]['text'], i18n.term('notice.country_beta', locale))

    def test_the_beta_notice_follows_the_version_being_unreviewed(self):
        result, _, _ = self.present(family(['wife', 'son']), beta=False)
        self.assertEqual([n['code'] for n in result.notices], ['disclaimer'])

    def test_a_country_answer_without_its_country_is_a_typed_failure(self):
        resolved = c.resolve_basis(self.COUNTRY, self.PRESETS)
        with self.assertRaises(p.PresentationError):
            p.outcome(family(['son']), resolved)  # a Country Basis needs its preset RuleSet
        from engine import school_rule_set
        out = p.outcome(family(['son']), resolved, school_rule_set('hanbali'))
        with self.assertRaises(p.PresentationError):
            p.present(out, resolved, 'en', None)

    def test_the_preset_rule_set_decides_the_numbers(self):
        from engine import school_rule_set
        fam = family(['mother', 'daughter'])
        resolved = c.resolve_basis(self.COUNTRY, self.PRESETS)
        under_hanbali = p.outcome(fam, resolved, school_rule_set('hanbali'))
        under_maliki = p.outcome(fam, resolved, school_rule_set('maliki'))
        self.assertEqual(len(under_hanbali.evaluations), 1)
        self.assertEqual([school for school, _ in under_maliki.evaluations], ['hanbali'], 'the label is the preset School')
        self.assertEqual(under_hanbali.evaluations[0][1].result.school, 'hanbali')
        self.assertEqual(under_maliki.evaluations[0][1].result.school, 'maliki', 'the rules are the ones given, not the label')

    def test_a_country_contract_requires_the_country_line(self):
        result, _, _ = self.present(family(['wife', 'son']))
        data = c.dump_presented_result(result)
        for line in ({'code': 'school', 'text': 'x'}, {'code': 'same_in_all_schools', 'text': 'x'}):
            with self.assertRaises(c.ContractError):
                c.parse_presented_result({**data, 'school_line': line})


class TableTests(unittest.TestCase):
    def leaves(self, value):
        """Every {value, text, dir} leaf of a presented table."""
        if isinstance(value, dict):
            if set(value) == {'value', 'text', 'dir'}:
                yield value
            else:
                for item in value.values():
                    yield from self.leaves(item)
        elif isinstance(value, list):
            for item in value:
                yield from self.leaves(item)

    def test_single_table_numbers_carry_text_and_isolation(self):
        for locale in LOCALES:
            with self.subTest(locale=locale):
                r = run(family(['wife', 'mother', 'daughter']), {'kind': 'school', 'school': 'hanbali'}, locale)
                table = r.table
                self.assertEqual([c['code'] for c in table['columns']][0], 'base')
                self.assertEqual(table['columns'][0]['label'], i18n.term('table.column.base', locale))
                self.assertEqual(table['columns'][0]['total']['text'], str(table['columns'][0]['total']['value']))
                leaves = list(self.leaves(table))
                self.assertTrue(leaves)
                for leaf in leaves:
                    self.assertEqual(leaf['dir'], 'ltr')
                    if isinstance(leaf['value'], dict):
                        self.assertEqual(leaf['text'], f"{leaf['value']['numerator']}/{leaf['value']['denominator']}")

    def test_layered_table_and_no_table_unless_an_answer(self):
        document = later_deaths_document()
        resolved = c.resolve_basis({'kind': 'school', 'school': 'hanbali'}, {})
        r = p.present(p.outcome(c.parse_family(document), resolved), resolved, 'en', None)
        self.assertEqual([layer['order'] for layer in r.table['layers']], [1, 2])
        self.assertTrue(all(isinstance(leaf['value'], (int, dict)) for leaf in self.leaves(r.table)))
        self.assertIsNone(run(family(['grandfather', 'brother'])).table)
        self.assertIsNone(run(family(['wife']), {'kind': 'school', 'school': 'jafari'}).table)


class PurityTests(unittest.TestCase):
    def test_presentation_imports_only_stdlib_engine_i18n_and_babel(self):
        allowed = {'engine', 'i18n', 'babel', 'presentation'}
        stdlib = set(__import__('sys').stdlib_module_names)
        for path in ROOT.glob('*.py'):
            for node in ast.walk(ast.parse(path.read_text(encoding='utf-8'))):
                names = []
                if isinstance(node, ast.Import):
                    names = [a.name for a in node.names]
                elif isinstance(node, ast.ImportFrom) and node.level == 0:
                    names = [node.module]
                for name in names:
                    top = name.split('.')[0]
                    self.assertTrue(top in allowed or top in stdlib, f'{path.name}: {name}')
                    self.assertNotIn(top, ('django', 'datetime', 'time', 'os', 'random'), f'{path.name}: {name}')

    def test_engine_does_not_import_presentation(self):
        for path in (ROOT.parent / 'engine').rglob('*.py'):
            self.assertNotIn('presentation', path.read_text(encoding='utf-8'), str(path))

    def test_importing_presentation_loads_no_django(self):
        import subprocess, sys
        code = 'import sys, presentation; sys.exit(1 if any(m == "django" or m.startswith("django.") for m in sys.modules) else 0)'
        self.assertEqual(subprocess.run([sys.executable, '-c', code], cwd=ROOT.parent).returncode, 0)



class SchoolBasisComparisonTests(unittest.TestCase):
    """A Sunni School Basis also compares the four Schools, without changing the selected School's answer."""

    def school(self, fam, school, locale='en'):
        return run(fam, {'kind': 'school', 'school': school}, locale=locale)

    def test_school_basis_agreement(self):
        fam = family(['wife', 'mother', 'daughter', 'daughter', 'daughter'], 100000)
        for school in c.codes.SUNNI_SCHOOLS:
            with self.subTest(school):
                r = self.school(fam, school)
                self.assertEqual((r.state, r.comparison_outcome), ('answer', 'agreement'))
                self.assertEqual(r.school_line['code'], 'same_in_all_schools')
                self.assertIsNone(r.comparison)
                self.assertEqual(r.refusals, ())

    def test_school_basis_difference_names_the_school(self):
        r = self.school(family(['grandfather', 'brother']), 'maliki')
        self.assertEqual((r.state, r.comparison_outcome), ('answer', 'difference'))
        self.assertEqual(r.school_line, {'code': 'school', 'text': i18n.term('school.maliki', 'en')})
        self.assertIsNone(r.comparison)

    def test_another_school_refusing_is_never_agreement(self):
        r = self.school(family(MALIKIYYA), 'hanbali')
        self.assertEqual((r.state, r.comparison_outcome, r.school_line['code']), ('answer', 'difference', 'school'))

    def test_a_sunni_school_answer_without_all_four_evaluations_is_refused_loudly(self):
        fam = family(['wife', 'mother', 'daughter'], 100000)
        resolved = c.resolve_basis({'kind': 'school', 'school': 'hanbali'}, {})
        out = p.outcome(fam, resolved)
        with self.assertRaises(p.PresentationError) as raised:
            p.present(p.Outcome(fam, out.evaluations[:1]), resolved, 'en', None)
        self.assertEqual(raised.exception.code, 'incomplete_comparison')
        # A refused School needs no comparison: one evaluation, no outcome.
        refused_basis = c.resolve_basis({'kind': 'school', 'school': 'maliki'}, {})
        refused = p.outcome(family(MALIKIYYA), refused_basis)
        shown = p.present(p.Outcome(refused.family, refused.evaluations[:1]), refused_basis, 'en', None)
        self.assertEqual((shown.state, shown.comparison_outcome), ('refused', None))

    def test_selected_school_refusing_has_no_comparison(self):
        r = self.school(family(MALIKIYYA), 'maliki')
        self.assertEqual((r.state, r.comparison_outcome, r.rows), ('refused', None, ()))
        self.assertEqual([x['reason'] for x in r.refusals], ['malikiyya_disputed'])

    def test_selected_school_output_is_unchanged_by_the_comparison(self):
        from engine import school_rule_set
        for fam in (family(['grandfather', 'brother'], 100000), family(['wife', 'mother', 'daughter'], 100000)):
            for school in c.codes.SUNNI_SCHOOLS:
                with self.subTest(school):
                    resolved = c.resolve_basis({'kind': 'school', 'school': school}, {})
                    full_out = p.outcome(fam, resolved)
                    self.assertEqual(full_out.evaluations[0][0], school)
                    full = p.present(full_out, resolved, 'en', None)
                    # The Country Basis evaluates the one School and never compares.
                    country = c.resolve_basis({'kind': 'country', 'preset_id': 'sa', 'preset_version': '2026-01-01'},
                                              {('sa', '2026-01-01'): school})
                    single = p.present(p.outcome(fam, country, school_rule_set(school)), country, 'en', None,
                                       country={
                                           'name': 'Saudi Arabia', 'version_label': 'January 1, 2026', 'beta': False,
                                           'citations': {key: {'gap_school': school} for key in c.codes.CITATION_KEYS}})

                    def plain(evidence):
                        return [{**e, 'heirs': [{k: v for k, v in h.items() if k != 'sources'} for h in e['heirs']]}
                                for e in evidence]
                    self.assertEqual((full.rows, full.rounding, full.unallocated, full.table, plain(full.evidence)),
                                     (single.rows, single.rounding, single.unallocated, single.table, plain(single.evidence)))

    def test_jafari_has_no_comparison_outcome(self):
        r = self.school(family(['wife', 'son']), 'jafari')
        self.assertEqual((r.state, r.comparison_outcome), ('refused', None))

    def test_country_basis_resolving_to_a_sunni_school_has_no_comparison_outcome(self):
        country = {'kind': 'country', 'preset_id': 'sa', 'preset_version': '2026-01-01'}
        resolved = c.resolve_basis(country, {('sa', '2026-01-01'): 'hanbali'})
        fam = family(['wife', 'son'], 1000)
        from engine import school_rule_set
        out = p.outcome(fam, resolved, school_rule_set('hanbali'))
        self.assertEqual(len(out.evaluations), 1)
        r = p.present(out, resolved, 'en', None, country={
            'name': 'Saudi Arabia', 'version_label': 'January 1, 2026', 'beta': False,
            'citations': {key: {'gap_school': 'hanbali'} for key in c.codes.CITATION_KEYS}})
        self.assertEqual(c.parse_presented_result(c.dump_presented_result(r)), r)
        self.assertEqual((r.state, r.comparison_outcome, r.school_line['code']), ('answer', None, 'country'))


if __name__ == '__main__':
    unittest.main()
