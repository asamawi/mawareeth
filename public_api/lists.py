"""The code lists: every relationship and Basis `calculate` accepts, with their names.

Callable without HTTP. The codes are the ones `calculate` reads. A name is read strictly in its own Locale: a
missing or empty catalog entry, or a missing Babel territory, raises, and no other language or code stands in.
"""
from babel import Locale

import i18n
from engine.contracts import codes as engine_codes
from engine.kinship import RELATIONSHIP_GENDERS
from presentation.countries import country_label
from presets import registry
from public_api import codes
from public_api.request import DEFAULT_LOCALE, RequestError

ALL = 'all'


class MissingName(LookupError):
    """A list has no name for one of its codes in a live Locale."""


def requested_locales(locale):
    """The Locales asked for: the default for None, every live one for `all`, else the live one named."""
    live = i18n.published_codes()
    if locale is None:
        return [DEFAULT_LOCALE]
    if locale == ALL:
        return live
    if locale not in live:
        raise RequestError('unsupported_locale', 'locale is not a live Locale', live)
    return [locale]


def _named(text, what):
    if not text or not text.strip():
        raise MissingName(what)
    return text


def _names(key, locales):
    found = {}
    for locale in locales:
        entry = i18n.catalog(locale).terms.get(key)
        found[locale] = _named(None if entry is None else entry.text, f'{locale}: {key}')
    return found


def _territory(preset_id, locales):
    found = {}
    for locale in locales:
        territories = Locale.parse(i18n.locale_config(locale)['babel_locale']).territories
        found[locale] = _named(territories.get(preset_id.upper()), f'{locale}: territory {preset_id}')
    return found


def live_presets():
    """{preset id: the versions that can be pinned today, oldest first}; the last is the current one.

    Unchecked fixtures are left out, whatever the environment allows `calculate` to run."""
    found = {}
    for preset_id, version in sorted(registry.basis_presets()):
        item = registry.resolve(preset_id, version)
        if not item.fixture:
            found.setdefault(preset_id, []).append(item)
    return found


def relationships(locale=None):
    """Every public relationship code, in engine order, with its gender and names."""
    locales = requested_locales(locale)
    rows = []
    for code in codes.PUBLIC_RELATIONSHIPS:
        engine_code = codes.engine_code(code)
        rows.append({'code': code, 'gender': RELATIONSHIP_GENDERS[engine_code],
                     'names': _names(f'relationship.{engine_code}', locales)})
    return {'locales': locales, 'relationships': rows}


def _country(preset_id, items, locales):
    names = _territory(preset_id, locales)
    current = items[-1]
    versions = [{'preset_version': item.version, 'current': item is current, 'beta': bool(item.beta),
                 'labels': {locale: country_label(preset_id, item.version, locale)[1] for locale in locales}}
                for item in items]
    return {'code': preset_id, 'preset_version': current.version, 'beta': bool(current.beta), 'names': names,
            'basis': {'kind': 'country', 'preset_id': preset_id, 'preset_version': current.version},
            'versions': versions}


def bases(locale=None):
    """Compare, the Schools and the live Country presets; each `basis` can be sent unchanged to `calculate`."""
    locales = requested_locales(locale)
    return {
        'locales': locales,
        'compare': {'basis': {'kind': 'compare'}, 'names': _names('basis.compare', locales)},
        'schools': [{'code': school, 'supported': school in engine_codes.SUNNI_SCHOOLS,
                     'basis': {'kind': 'school', 'school': school}, 'names': _names(f'school.{school}', locales)}
                    for school in engine_codes.SCHOOLS],
        'countries': [_country(preset_id, items, locales) for preset_id, items in live_presets().items()],
    }
