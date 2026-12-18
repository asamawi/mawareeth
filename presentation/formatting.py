"""Every number a person reads is formatted here, once, by Babel with the Locale's numbering system."""
from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction

from babel import Locale, dates, numbers

import i18n

from .money import decimal_of, precision

PERCENT_PATTERN = '#,##0.0%'
DIGITS = {
    'latn': '0123456789',
    'arab': '\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669',
    'arabext': '\u06f0\u06f1\u06f2\u06f3\u06f4\u06f5\u06f6\u06f7\u06f8\u06f9',
}


@dataclass(frozen=True)
class Formatter:
    """The formatting of one Locale. Built once per presentation; its only state is a memo of the
    texts it has produced, each a pure function of the Locale and the value."""
    locale: str
    direction: str
    babel: Locale
    numbering: str
    memo: dict = field(default_factory=dict, init=False, repr=False, compare=False)

    def digits(self, text):
        """The ASCII digits of Babel's text in this Locale's numbering system (Babel only changes separators)."""
        return text.translate(str.maketrans('0123456789', DIGITS[self.numbering]))

    def integer(self, value):
        key = ('integer', type(value), str(value))
        text = self.memo.get(key)
        if text is None:
            text = self.memo[key] = self.digits(numbers.format_decimal(
                value, format='0', locale=self.babel, numbering_system=self.numbering))
        return text

    def fraction(self, value):
        """The reduced `n/d`, each integer ungrouped."""
        value = Fraction(value)
        return f'{self.integer(value.numerator)}/{self.integer(value.denominator)}'

    def percent(self, value):
        """The exact share x 100, half-up to one decimal in Decimal; Babel never rounds it again."""
        value = Fraction(value)
        key = ('percent', value)
        text = self.memo.get(key)
        if text is None:
            tenths = (value.numerator * 2000 + value.denominator) // (2 * value.denominator)
            text = self.memo[key] = self.digits(numbers.format_percent(
                Decimal(tenths).scaleb(-3), format=self.percent_pattern(), locale=self.babel,
                decimal_quantization=True, numbering_system=self.numbering))
        return text

    def percent_pattern(self):
        """The Locale's own percent pattern (its spacing and sign placement) with exactly one decimal."""
        pattern = self.babel.percent_formats[None].pattern
        return pattern.replace('#,##0', '#,##0.0', 1) if '#,##0' in pattern else PERCENT_PATTERN

    def kirat(self, value):
        """The exact share x 24, half-up to two decimals."""
        value = Fraction(value)
        key = ('kirat', value)
        text = self.memo.get(key)
        if text is None:
            hundredths = (value.numerator * 4800 + value.denominator) // (2 * value.denominator)
            text = self.memo[key] = self.digits(numbers.format_decimal(
                Decimal(hundredths).scaleb(-2), format='#,##0.00', locale=self.babel,
                decimal_quantization=True, numbering_system=self.numbering))
        return text

    def money(self, minor, code):
        key = ('money', minor, code)
        text = self.memo.get(key)
        if text is None:
            text = self.memo[key] = self.digits(numbers.format_currency(
                decimal_of(minor, precision(code)), code, locale=self.babel, numbering_system=self.numbering))
        return text

    @staticmethod
    def utc(value):
        if value.tzinfo is None:
            raise ValueError('a datetime to format must be timezone-aware')
        return value.astimezone(dates.UTC)

    def date(self, value, width='medium'):
        """A Gregorian date in the Locale's pattern; an aware datetime is read as its UTC date."""
        if hasattr(value, 'tzinfo'):  # a datetime, not a plain date
            value = self.utc(value).date()
        return self.digits(dates.format_date(value, format=width, locale=self.babel))

    def datetime(self, value):
        """An aware datetime in UTC: the medium date, the short time and the UTC zone name."""
        utc = self.utc(value)
        date = dates.format_date(utc.date(), format='medium', locale=self.babel)
        time = dates.format_time(utc, format='short', tzinfo=dates.UTC, locale=self.babel)
        zone = dates.format_time(utc, format='z', tzinfo=dates.UTC, locale=self.babel)
        joined = self.babel.datetime_formats['medium'].replace("'", '').replace('{0}', time).replace('{1}', date)
        return self.digits(f'{joined} {zone}')


def formatter(locale):
    code = i18n.resolve_locale(locale)
    config = i18n.locale_config(code)
    if config['numbering_system'] not in DIGITS:
        raise ValueError(f"Locale {code} has unsupported numbering system {config['numbering_system']!r}")
    return Formatter(code, config['direction'], Locale.parse(config['babel_locale']), config['numbering_system'])


def format_date(value, locale):
    """A date (or the UTC date of an aware datetime) in the Locale's medium format."""
    return formatter(locale).date(value)


def format_datetime(value, locale):
    """An aware datetime in UTC in the Locale's format (the text the PDF stamp and the API dates carry)."""
    return formatter(locale).datetime(value)


def format_money(minor, code, locale):
    """An amount in minor units of `code` as the Locale's currency text (the same text a presented amount carries)."""
    return formatter(locale).money(minor, code)
