"""Story 16.2: numbers and dates in the Locale's own digits, inspected as code points.

The `ar`+`arab` and `ur`+`arabext` Locales exist only here, by patching the registry."""
import copy
import unittest
from datetime import date, datetime, timezone
from fractions import Fraction as F
from unittest import mock

import i18n
import presentation as p
from engine import contracts as c
from engine.contracts.family import Currency
from presentation import formatting
from presentation.tests.test_present import family, run

ARABIC_INDIC = {chr(code) for code in range(0x0660, 0x066A)}
EXTENDED = {chr(code) for code in range(0x06F0, 0x06FA)}
ASCII = set('0123456789')


def registry_with(**changes):
    """A patched registry: `code=dict` merges into an entry, or adds one when the code is new (copied from `ar`)."""
    data = copy.deepcopy(i18n.registry())
    for code, values in changes.items():
        entry = next((e for e in data['locales'] if e['code'] == code), None)
        if entry is None:
            entry = {**copy.deepcopy(next(e for e in data['locales'] if e['code'] == 'ar')), 'code': code}
            data['locales'].append(entry)
        entry.update(values)
    return data


class Patched:
    """Context manager: the registry with changes, `ur` borrowing the `ar` catalog, caches cleared on both sides."""
    def __init__(self, **changes):
        self.data = registry_with(**changes)
        real_catalog = i18n.catalog.__wrapped__
        self.patches = [mock.patch('i18n.registry', return_value=self.data),
                        mock.patch('i18n.catalog', side_effect=lambda code: real_catalog('ar' if code == 'ur' else code))]

    def __enter__(self):
        i18n.term.cache_clear()
        for patch in self.patches:
            patch.start()
        return self

    def __exit__(self, *exc):
        for patch in self.patches:
            patch.stop()
        i18n.term.cache_clear()


ARAB = {'ar': {'numbering_system': 'arab'}}
URDU = {'ur': {'numbering_system': 'arabext', 'direction': 'rtl', 'babel_locale': 'ur', 'published': True}}


def digits_of(text):
    return {char for char in text if char.isdigit()}


def texts_of(result):
    """Every number text a PresentedResult carries."""
    found = []
    for row in result.rows:
        found += [row['share']['text'], row['percent']['text'], row['kirat']['text']]
        if row['amount']:
            found.append(row['amount']['text'])
    for key in ('rounding', 'unallocated'):
        block = getattr(result, key)
        if block:
            found += [part['text'] for part in block.values() if isinstance(part, dict) and 'text' in part]
            found += [block['text']] if 'text' in block else []
    return found


class DigitTests(unittest.TestCase):
    def test_latin_locale_keeps_ascii_digits(self):
        r = run(family(['son', 'son', 'son'], 1000000, ), locale='en', currency=Currency('JOD', True))
        texts = texts_of(r)
        self.assertEqual(r.rows[0]['share']['text'], '1/3')
        self.assertEqual(r.rows[0]['percent']['text'], '33.3%')
        self.assertTrue(all(digits_of(t) <= ASCII for t in texts))
        self.assertIn('333', r.rows[0]['amount']['text'])

    def test_arabic_indic_fixture(self):
        with Patched(**ARAB):
            r = run(family(['son', 'son', 'son'], 1234567), locale='ar', currency=Currency('SAR', True))
            self.assertEqual(r.rows[0]['share']['text'], '١/٣')
            for text in texts_of(r):
                self.assertFalse(digits_of(text) & ASCII, text)
                self.assertTrue(digits_of(text) <= ARABIC_INDIC, text)
            amount = r.rows[0]['amount']['text']
            self.assertIn('٫', amount)
            self.assertIn('٬', amount)
            self.assertFalse(digits_of(r.rows[0]['kirat']['text']) & ASCII)
            self.assertEqual(p.format_money(r.rows[0]['amount']['amount_minor'], 'SAR', 'ar'), r.rows[0]['amount']['text'])
            self.assertTrue(digits_of(p.format_money(123456, 'SAR', 'ar')) <= ARABIC_INDIC)

    def test_urdu_fixture_uses_extended_digits(self):
        with Patched(**URDU):
            fmt = formatting.formatter('ur')
            self.assertEqual(fmt.fraction(F(1, 3)), '۱/۳')
            for text in (fmt.percent(F(1, 3)), fmt.kirat(F(1, 3)), fmt.money(123456, 'SAR'), fmt.date(date(2026, 12, 19)),
                         fmt.datetime(datetime(2026, 12, 19, 15, 4, tzinfo=timezone.utc))):
                self.assertTrue(digits_of(text), text)
                self.assertTrue(digits_of(text) <= EXTENDED, text)
            self.assertEqual(i18n.locale_config('ur')['direction'], 'rtl')

    def test_zero_two_and_three_digit_currencies(self):
        with Patched(**ARAB):
            self.assertNotIn('٫', p.format_money(1000, 'LBP', 'ar'))
            self.assertEqual(p.format_money(1000, 'LBP', 'ar').count('٠'), 3)
            self.assertIn('٫', p.format_money(1000, 'SAR', 'ar'))
            jod = p.format_money(1000500, 'JOD', 'ar')
            after = jod.split('\u066b')[1]
            self.assertEqual(sum(char in ARABIC_INDIC for char in after), 3)

    def test_rounding_is_separate_and_only_shown_when_the_sum_differs(self):
        with Patched(**ARAB):
            r = run(family(['son', 'son', 'son'], 100), locale='ar', currency=Currency('JOD', True))
            self.assertIsNotNone(r.rounding)
            self.assertIsNone(r.unallocated)
            for text in texts_of(r):
                self.assertFalse(digits_of(text) & ASCII, text)
            exact = run(family(['son', 'son'], 100), locale='ar', currency=Currency('JOD', True))
            self.assertIsNone(exact.rounding)

    def test_no_estate_has_no_amounts_or_rounding(self):
        with Patched(**ARAB):
            r = run(family(['son', 'son', 'son']), locale='ar')
            self.assertTrue(all(row['amount'] is None for row in r.rows))
            self.assertIsNone(r.rounding)
            self.assertEqual(r.rows[0]['share']['text'], '١/٣')

    def test_refused_outcome_has_no_rows_or_shares(self):
        with Patched(**ARAB):
            r = run(family(['father', 'father']), locale='ar')
            self.assertEqual((r.state, r.rows, r.rounding, r.unallocated), ('refused', (), None, None))

    def test_unknown_numbering_system_is_refused_by_name(self):
        with Patched(en={'numbering_system': 'thai'}):
            with self.assertRaises(ValueError) as caught:
                formatting.formatter('en')
            self.assertIn('en', str(caught.exception))
            self.assertIn('thai', str(caught.exception))


class DateTests(unittest.TestCase):
    def test_goldens(self):
        stamp = datetime(2026, 12, 19, 15, 4, tzinfo=timezone.utc)
        self.assertEqual(p.format_datetime(stamp, 'en'), 'Dec 19, 2026, 3:04 PM UTC')
        self.assertEqual(p.format_datetime(stamp, 'fr'), '19 déc. 2026, 15:04 TU')

    def test_the_utc_day_is_kept_whatever_the_zone(self):
        late = datetime(2026, 12, 19, 23, 30, tzinfo=timezone.utc)
        self.assertEqual(p.format_datetime(late, 'en'), 'Dec 19, 2026, 11:30 PM UTC')
        self.assertEqual(p.format_datetime(late, 'fr'), '19 déc. 2026, 23:30 TU')
        from datetime import timedelta
        plus_three = late.astimezone(timezone(timedelta(hours=3)))
        self.assertEqual(p.format_datetime(plus_three, 'en'), p.format_datetime(late, 'en'))
        self.assertEqual(p.format_date(plus_three, 'en'), 'Dec 19, 2026')

    def test_a_naive_datetime_is_refused(self):
        with self.assertRaises(ValueError):
            p.format_datetime(datetime(2026, 12, 19, 15, 4), 'en')
        with self.assertRaises(ValueError):
            p.format_date(datetime(2026, 12, 19, 15, 4), 'en')

    def test_dates_take_the_locale_digits(self):
        with Patched(**ARAB):
            text = p.format_date(date(2026, 12, 19), 'ar')
            self.assertTrue(digits_of(text) and digits_of(text) <= ARABIC_INDIC, text)
            stamp = p.format_datetime(datetime(2026, 12, 19, 15, 4, tzinfo=timezone.utc), 'ar')
            self.assertTrue(digits_of(stamp) <= ARABIC_INDIC and not digits_of(stamp) & ASCII, stamp)

    def test_country_label_uses_the_formatter(self):
        from presentation.countries import country_label
        with Patched(**ARAB):
            self.assertFalse(digits_of(country_label('ma', '2026-01-01', 'ar')[1]) & ASCII)
        self.assertEqual(country_label('ma', '2026-01-01', 'en')[1], 'January 1, 2026')
