"""Versioned snapshot bridges with an operator-controlled writer switch."""
from decimal import Decimal

from engine.contracts import (ContractError, basis_for_snapshot, dump_basis, dump_family,
                              parse_family, resolve_basis)
from engine.contracts.basis import CountryBasis, parse_basis
from presentation.money import LEGACY_CURRENCY, is_offered, precision
from presets.registry import basis_presets

READ_VERSIONS = (1, 2)
WRITE_VERSION = 2
FEATURES = ('answers', 'bequest_prompt_dismissal', 'country_basis', 'estate_currency', 'offsets')  # every feature this code reads
# Every feature in FEATURES must be enforced at save time: listed here (feature -> the case key whose presence means
# the save carries it), or dropped before saving (SAVE_DROPPED_FEATURES). A test checks the two cover FEATURES.
FEATURE_FIELDS = {'answers': 'answers', 'country_basis': 'country', 'estate_currency': 'currency', 'offsets': 'offsets'}
# Features whose presence is decided by the value of the case key, not by the key being non-empty (see
# `non_legacy_currency`): a missing key and SAR, explicit are legacy, and an implicit (None) currency is not.
VALUE_FEATURES = frozenset({'estate_currency'})
# Features _prepare_save (api/views.py) removes from a save the writer cannot emit, rather than refusing it.
SAVE_DROPPED_FEATURES = frozenset({'bequest_prompt_dismissal'})

# Read first, write later: a release that adds a relationship code or feature to the readers lists it here so the
# writer cannot emit it. A later release, deployed after the reader is the active production image and recorded
# in api/fixtures/snapshots/matrix.json, removes it.
WRITER_HELD_RELATIONSHIPS = frozenset()
# `estate_currency`: this release adds the reader; while it is held the chooser is off and a new case stays SAR.
WRITER_HELD_FEATURES = frozenset({'estate_currency'})


def write_version():
    from django.conf import settings
    return settings.SNAPSHOT_WRITE_VERSION


NAME_LIMIT = 100


def grapheme_count(text):
    """User-perceived characters (extended grapheme clusters), the client's Intl.Segmenter count."""
    import regex
    return len(regex.findall(r'\X', text))


def cut_graphemes(text, limit=NAME_LIMIT):
    import regex
    return ''.join(regex.findall(r'\X', text)[:limit])


def default_name(created_at, language=None):
    """The suggested Case name in `language` (the site language by default), cut at 100 characters."""
    from zoneinfo import ZoneInfo
    from babel.dates import format_date
    from django.conf import settings
    from django.utils import timezone, translation
    from django.utils.translation import gettext
    from i18n import locale_config
    from presentation.formatting import formatter
    code = language or settings.LANGUAGE_CODE
    try:
        config = locale_config(code)
    except KeyError:
        code = settings.LANGUAGE_CODE
        config = locale_config(code)
    with translation.override(code):
        date = format_date(timezone.localtime(created_at, ZoneInfo(settings.TIME_ZONE)).date(), format='long',
                           locale=config['babel_locale'])
        date = formatter(code).digits(date)
        return cut_graphemes(gettext('Estate of %(deceased)s, %(date)s') % {
            'deceased': gettext('the deceased'), 'date': date})


def lossless_v1(snapshot):
    import json
    from api import anonymous_case
    from presentation.money import PresentationError
    try:
        resolved = basis_for_snapshot(snapshot, basis_presets())
        original = {**snapshot, 'madhab': resolved.school}
        exported = anonymous_case.export_snapshot(decode(1, snapshot, 'snapshot', '', backfill=False))
        canonical = lambda value: json.dumps(value, sort_keys=True, separators=(',', ':'))
        if canonical(exported) != canonical(original):
            return None
        encoded = encode_v2(exported)
        decode(2, encoded, 'snapshot', '', backfill=False)
        return encoded
    except (SnapshotError, ContractError, PresentationError, anonymous_case.FieldErrors,
            ValueError, TypeError, KeyError, AttributeError):
        return None


class SnapshotError(Exception):
    def __init__(self, code, detail):
        super().__init__(detail)
        self.code = code
        self.detail = detail


def ensure_writable(case, persist=False):
    """Refuse what the snapshot writer cannot store: lineage (edges or died-before persons) while it is 1, and,
    when `persist`, a Country pin while it is 1 (AD-20: Country writes need every active and rollback image to
    read schema 2). The live session holds a pin under either writer, so only a save passes `persist`.

    A save (`persist`) also refuses content outside `writer_content()`: a relationship code, a Country pin,
    answers or offsets the writer does not emit (SNAPSHOT_WRITE_EXTENDED off, or content held back by
    WRITER_HELD_RELATIONSHIPS / WRITER_HELD_FEATURES).

    Takes a session case, an exported snapshot or a Case; raises `unsupported_content` and writes nothing."""
    if write_version() == 1 and (case.get('edges') or case.get('died_before')
                                 or (persist and (case.get('country') or case.get('answers') or case.get('offsets')
                                               or 'currency' in case))):
        raise SnapshotError('unsupported_content', 'Snapshot cannot be represented losslessly.')
    if persist:
        relationships, features = writer_content()
        rows = [*(case.get('heirs') or ()), *(case.get('died_before') or ()),
                *(heir for death in case.get('deaths') or () for heir in death.get('heirs') or ())]
        if (any(case.get(field) for feature, field in FEATURE_FIELDS.items()
                if feature not in features and feature not in VALUE_FEATURES)
                or ('estate_currency' not in features and non_legacy_currency(case))
                or any(row.get('relationship') not in relationships for row in rows)):
            raise SnapshotError('unsupported_content', 'Snapshot cannot be represented losslessly.')


def non_legacy_currency(case):
    """Whether a case carries currency content a reader without `estate_currency` cannot read: anything but a
    missing key or SAR, explicit (a None key is an implicit currency, which this writer would resolve to a code)."""
    if 'currency' not in case:
        return False
    value = case['currency']
    return not (isinstance(value, dict) and value.get('code') == 'SAR' and value.get('explicit') is True)


def currency_active():
    """Whether the estate-currency feature is on: this image's persisting writer emits it. Held back, new cases
    stay SAR and no chooser is offered."""
    return 'estate_currency' in writer_content()[1]


def write_extended():
    from django.conf import settings
    return settings.SNAPSHOT_WRITE_EXTENDED


def full_writer_content():
    """(relationship codes, features) this code writes with SNAPSHOT_WRITE_VERSION=2 and SNAPSHOT_WRITE_EXTENDED on."""
    from engine.contracts.codes import RELATIONSHIPS
    return (tuple(sorted(set(RELATIONSHIPS) - set(WRITER_HELD_RELATIONSHIPS))),
            tuple(feature for feature in FEATURES if feature not in WRITER_HELD_FEATURES))


def writer_content():
    """(relationship codes, features) this image's persisting writer can emit; what the rollback image must read."""
    from mawareeth.release_gates import BASELINE_RELATIONSHIPS
    if not write_extended():
        return tuple(sorted(BASELINE_RELATIONSHIPS)), ()
    relationships, features = full_writer_content()
    return relationships, (features if write_version() == 2 else ())


def reader_content():
    """(relationship codes, features) this image's readers accept."""
    from engine.contracts.codes import RELATIONSHIPS
    return tuple(sorted(RELATIONSHIPS)), FEATURES


def session_version(stored):
    return stored.get('schema_version', 1)


def _pin_of(basis):
    return {'preset_id': basis.preset_id, 'preset_version': basis.preset_version}


def _country_basis(data):
    """The parsed Country basis in a stored Basis dict, else None. Never consults the registry: a pin is read as stored."""
    if isinstance(data, dict) and data.get('kind') == 'country':
        basis = parse_basis(data)
        return basis if isinstance(basis, CountryBasis) else None
    return None


def encode_v2(snapshot_v1, currency=None):
    """The v2 snapshot of an exported case. `currency` ({'code', 'explicit'}) is the one to store, for a caller that
    already knows it (decode's round trip); otherwise it is the effective currency of the case, now."""
    from api import anonymous_case
    from calc.adapters import family_from_session

    pin = anonymous_case._read_country(snapshot_v1.get('country'))
    basis = CountryBasis(pin['preset_id'], pin['preset_version']) if pin else (
        basis_for_snapshot(snapshot_v1, basis_presets()).basis)
    case = anonymous_case.read_snapshot(snapshot_v1, 'snapshot', '', decorate=False, backfill=False)
    family_case = {**case, 'deceased': case['deceased'] or {'estate': None}}
    family, _ = family_from_session(family_case, offsets=True, currency=currency)
    encoded = {'deceased': {'gender': case['deceased']['gender']} if case['deceased'] else None,
               'family': dump_family(family), 'basis': dump_basis(basis)}
    if case.get('bequest_prompt_dismissed'):
        # Only a case that dismissed a prompt carries the key, so every other snapshot encodes as before.
        encoded['prompts'] = {'bequest_dismissed': [dict(pin) for pin in case['bequest_prompt_dismissed']]}
    return encoded


def _decimal_text(minor, digits):
    """Minor units as the canonical decimal string of a currency with `digits` decimals (no trailing zeros)."""
    unit = 10 ** digits
    if not minor % unit:
        return str(minor // unit)
    return format(Decimal(minor).scaleb(-digits), 'f').rstrip('0')


def decode(version, snapshot, case_id, started_at, decorate=True, backfill=True, frozen=False):
    """The session-shaped case of a stored snapshot. A stored implicit currency reads as implicit (it re-defaults
    for a working case); with `frozen` (a read-only view) it keeps the code that was saved."""
    from api import anonymous_case
    from presentation.money import PresentationError

    if type(version) is not int or version not in READ_VERSIONS:
        raise SnapshotError('unsupported_version', 'Unsupported snapshot version.')
    if not isinstance(snapshot, dict):
        raise SnapshotError('invalid_snapshot', 'Expected a snapshot object.')
    if version == 1:
        try:
            pinned = _country_basis(snapshot.get('basis'))
            if pinned is not None:
                return anonymous_case.read_snapshot({**snapshot, 'madhab': None, 'country': _pin_of(pinned)},
                                                    case_id, started_at, decorate=decorate, backfill=backfill)
            resolved = basis_for_snapshot(snapshot, basis_presets())
        except ContractError as error:
            raise SnapshotError(error.code, str(error)) from error
        return anonymous_case.read_snapshot({**snapshot, 'madhab': resolved.school}, case_id, started_at,
                                            decorate=decorate, backfill=backfill)
    if set(snapshot) not in ({'deceased', 'family', 'basis'}, {'deceased', 'family', 'basis', 'prompts'}):
        raise SnapshotError('invalid_snapshot', 'Invalid snapshot keys.')
    dismissed = None
    if 'prompts' in snapshot:
        prompts = snapshot['prompts']
        if not isinstance(prompts, dict) or set(prompts) != {'bequest_dismissed'}:
            raise SnapshotError('invalid_snapshot', 'Invalid prompts.')
        dismissed = anonymous_case._clean_bequest_pins(prompts['bequest_dismissed'])
        if not dismissed or dismissed != prompts['bequest_dismissed']:
            raise SnapshotError('invalid_snapshot', 'Invalid prompts.')
    deceased = snapshot['deceased']
    if deceased is not None and (not isinstance(deceased, dict) or set(deceased) != {'gender'} or
                                 deceased['gender'] not in ('male', 'female')):
        raise SnapshotError('invalid_snapshot', 'Invalid deceased.')
    try:
        family = parse_family(snapshot['family'])
    except ContractError as error:
        raise SnapshotError('invalid_snapshot', str(error)) from error
    try:
        pinned = _country_basis(snapshot['basis'])
        resolved = None if pinned is not None else resolve_basis(snapshot['basis'], basis_presets())
    except ContractError as error:
        raise SnapshotError(error.code, str(error)) from error

    def unsupported():
        raise SnapshotError('unsupported_content', 'Snapshot cannot be represented losslessly.')

    first = {heir.person for heir in family.estates[0].heirs} | {
        p.id for p in family.persons if p.status == 'died_before_or_with'}
    stored = [(kind, item.branch, item.amount_minor)
              for kind, items in (('gift', family.gifts), ('bequest', family.bequests)) for item in items]
    if (len({(kind, person) for kind, person, _amount in stored}) != len(stored)
            or any(person not in first for _kind, person, _amount in stored)):
        unsupported()
    amount, currency = family.estate.amount_minor, family.estate.currency
    if currency is not None and not is_offered(currency.code):
        raise SnapshotError('invalid_snapshot', 'Unknown currency.')
    saved_currency = None if currency is None else {'code': currency.code, 'explicit': currency.explicit}
    digits = 2 if currency is None else precision(currency.code)
    if amount is not None and deceased is None:
        unsupported()
    people = {p.id: p for p in family.persons}
    seen = set()

    def rows(estate):
        result = []
        for heir in estate.heirs:
            person = people[heir.person]
            alias = person.id in seen
            result.append({'id': f'{person.id}~{estate.order}' if alias else person.id,
                           'relationship': heir.relationship, 'gender': person.gender, 'name': person.name,
                           **({'number': heir.number} if heir.number is not None else {}),
                           **({'same_as': person.id} if alias else {})})
        seen.update(h.person for h in estate.heirs)
        return result

    value = {'madhab': None if resolved is None else resolved.school, 'deceased': None, 'heirs': rows(family.estates[0]), 'deaths': []}
    if pinned is not None:
        value['country'] = _pin_of(pinned)
    died_before = [{'id': p.id, 'gender': p.gender, 'name': p.name, 'relationship': p.relationship,
                    **({'number': p.number} if p.number is not None else {})}
                   for p in family.persons if p.status == 'died_before_or_with']
    if died_before:
        value['died_before'] = died_before
    if family.answers:
        value['answers'] = [{'question': a.question, 'person': a.person, 'value': a.value} for a in family.answers]
    if stored:
        value['offsets'] = [{'kind': kind, 'person': person,
                             'amount': _decimal_text(amount, digits)}
                            for kind, person, amount in sorted(stored, key=lambda t: (t[1], ('gift', 'bequest').index(t[0])))]
    if dismissed:
        value['bequest_prompt_dismissed'] = dismissed
    if saved_currency is not None:
        # A legacy SAR estate carries no key, so an old snapshot decodes exactly as before.
        if not saved_currency['explicit']:
            value['currency'] = None
        elif saved_currency != LEGACY_CURRENCY:
            # SAR, explicit is a legacy Case, which carries no key whether or not it has an estate.
            value['currency'] = dict(saved_currency)
    if family.edges:
        value['edges'] = [{'kind': e.kind, 'from': e.from_, 'to': e.to} for e in family.edges]
    if deceased is not None:
        estate_text = None
        if amount is not None:
            estate_text = _decimal_text(amount, digits)
        value['deceased'] = {**deceased, 'estate': estate_text}
    for estate in family.estates[1:]:
        value['deaths'].append({'heir_id': estate.deceased, 'order': estate.order,
                                'gender': people[estate.deceased].gender, 'heirs': rows(estate)})
    # Read as stored: the round trip below compares against the snapshot, which may carry no numbers.
    case = anonymous_case.read_snapshot(value, case_id, started_at, decorate=False, backfill=False)
    try:
        if encode_v2(anonymous_case.export_snapshot(case), currency=saved_currency) != snapshot:
            unsupported()
    except (ValueError, KeyError, ContractError, PresentationError, anonymous_case.FieldErrors):
        unsupported()
    if frozen and saved_currency is not None and saved_currency != LEGACY_CURRENCY:
        case['currency'] = dict(saved_currency)
    if backfill:
        anonymous_case._fill_numbers(case)
    if decorate:
        anonymous_case.decorate_case(case)
    return case
