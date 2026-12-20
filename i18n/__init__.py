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
    entry = catalog(resolve_locale(locale)).terms.get(key)
    if entry is not None and entry.text.strip():
        return entry.text
    return catalog(fallback_locale()).terms[key].text
