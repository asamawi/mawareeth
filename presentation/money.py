"""Money in integer minor units. Babel gives the currency precision; nothing here uses a float."""
import re
from decimal import Decimal
from collections.abc import Mapping
from fractions import Fraction

from babel import Locale, numbers

import i18n

MAX_SAFE = 2 ** 53 - 1
PLAIN_DECIMAL = re.compile(r'^[0-9]+(\.[0-9]+)?$')


class PresentationError(Exception):
    """A typed refusal of the presentation layer: `invalid_currency`, `invalid_amount`, `no_heirs` or
    `invalid_outcome`."""

    def __init__(self, code, detail=''):
        super().__init__(f'{code}: {detail}' if detail else code)
        self.code = code


def precision(code):
    """The number of decimals of a currency, or `invalid_currency` for a code Babel does not know."""
    if not isinstance(code, str) or code not in numbers.list_currencies():
        raise PresentationError('invalid_currency', str(code))
    return numbers.get_currency_precision(code)


def minor_units(text, code):
    """A decimal estate string as integer minor units. Raises `invalid_amount` for a value that is not a
    plain positive decimal or that has more decimals than the currency allows."""
    digits = precision(code)
    if not isinstance(text, str) or not PLAIN_DECIMAL.fullmatch(text):
        raise PresentationError('invalid_amount', 'not a plain decimal')
    whole, _dot, decimals = text.partition('.')
    if len(decimals) > digits:
        raise PresentationError('invalid_amount', f'{code} has {digits} decimals')
    value = int(whole + decimals.ljust(digits, '0'))
    if value <= 0 or value > MAX_SAFE:
        raise PresentationError('invalid_amount', 'out of range')
    return value


def default_currency(locale, preset=None):
    """The currency of a presentation that did not name one: the preset's, else the Locale's.

    `preset` is a registry preset mapping (`{'default_currency': ...}`) or anything with `.default_currency`."""
    if preset is not None:
        return preset['default_currency'] if isinstance(preset, Mapping) else preset.default_currency
    return i18n.locale_config(i18n.resolve_locale(locale))['default_currency']


# A Case without a `currency` key is a legacy Case: SAR, explicit.
LEGACY_CURRENCY = {'code': 'SAR', 'explicit': True}


def is_offered(code):
    return isinstance(code, str) and code in i18n.currencies()


def effective_currency(case_currency, country_preset, locale):
    """The one resolver of a Case's currency, as {'code', 'explicit'}.

    `case_currency` is the Case's stored value: LEGACY_CURRENCY for a Case without the key, None for an implicit
    currency, or {'code', 'explicit'}. An implicit currency is the pinned Country preset's default, else the
    Locale's default. A stored dict is returned as it is, so a read-only view keeps what was saved."""
    if isinstance(case_currency, Mapping):
        return {'code': case_currency['code'], 'explicit': bool(case_currency['explicit'])}
    return {'code': default_currency(locale, country_preset), 'explicit': False}


def currency_options(locale):
    """The offered currencies as [{'code', 'label', 'minor_digits'}]: Babel's name in the Locale plus the code."""
    babel_locale = Locale.parse(i18n.locale_config(i18n.resolve_locale(locale))['babel_locale'])
    return [{'code': code, 'label': f'{numbers.get_currency_name(code, locale=babel_locale)} ({code})',
             'minor_digits': numbers.get_currency_precision(code)} for code in i18n.currencies()]


def round_minor(estate_minor, share):
    """floor(estate * share + 1/2) in exact integers: half-up, never a float."""
    share = Fraction(share)
    return (2 * estate_minor * share.numerator + share.denominator) // (2 * share.denominator)


def decimal_of(minor, digits):
    return Decimal(minor).scaleb(-digits)
