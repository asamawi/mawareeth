"""The Locale registry and the fiqh term catalogs, read from i18n/locales.json and i18n/terms/.

This package only parses (through the shared catalog contract). Completeness and placeholder
checks belong to the validator in web/scripts/i18n.mjs.
"""
import json
from functools import lru_cache
from pathlib import Path

from engine.contracts.catalog import parse_catalog

ROOT = Path(__file__).resolve().parent


@lru_cache(maxsize=None)
def registry():
    with open(ROOT / 'locales.json', encoding='utf-8') as handle:
        return json.load(handle)


@lru_cache(maxsize=None)
def currencies():
    """The estate currency codes a Case may use, in display order: the one shared list (i18n/currencies.json)."""
    with open(ROOT / 'currencies.json', encoding='utf-8') as handle:
        return tuple(json.load(handle)['currencies'])


def published_codes():
    return [entry['code'] for entry in registry()['locales'] if entry['published']]


def locale_config(code):
    for entry in registry()['locales']:
        if entry['code'] == code:
            return entry
    raise KeyError(code)


def language_tag(code):
    """The tag a reader-facing language mark carries for a Locale (`lang`, `hreflang`): the registry's
    `language_tag`, else the code. URLs, headers, cookies and catalog lookups keep the code. A code that is not
    registered is returned as it is."""
    return next((entry.get('language_tag', code) for entry in registry()['locales'] if entry['code'] == code), code)


DEFAULT_TERM_PARENTHESES = ('(', ')')


def term_parentheses(code):
    """The pair round the Arabic original beside a term in this Locale."""
    return tuple(locale_config(code).get('term_parentheses', DEFAULT_TERM_PARENTHESES))


def default_locale():
    return registry()['default_locale']


def fallback_locale():
    return registry()['fallback_locale']


def django_languages():
    return [(entry['code'], entry['own_name']) for entry in registry()['locales'] if entry['published']]


@lru_cache(maxsize=None)
def catalog(code):
    with open(ROOT / 'terms' / f'{code}.json', encoding='utf-8') as handle:
        return parse_catalog(json.load(handle))


def resolve_locale(tag):
    """The registered Locale for a language tag: its base language, else the fallback Locale."""
    base = str(tag or '').lower().replace('_', '-').split('-')[0]
    return base if base in published_codes() else fallback_locale()


@lru_cache(maxsize=None)
def term(key, locale):
    """The text of a fiqh term in a Locale. A key absent or empty there reads in the fallback Locale.

    Raises KeyError only when the fallback catalog lacks the key too."""
    return term_with_locale(key, locale)[0]


def term_with_locale(key, locale):
    """The text of a fiqh term and the Locale it was read from: the requested one, or the fallback Locale when
    the key is absent or empty there, so a caller can mark that text with the right language."""
    code = resolve_locale(locale)
    entry = catalog(code).terms.get(key)
    if entry is not None and entry.text.strip():
        return entry.text, code
    return catalog(fallback_locale()).terms[key].text, fallback_locale()
