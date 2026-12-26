"""Read-only bridges from Django inputs to the pure calculation contracts."""
from django.utils.translation import get_language

from engine.contracts import ContractError, parse_family, resolve_basis
from engine.contracts.family import Currency
from presentation import minor_units
from presentation.money import LEGACY_CURRENCY, PresentationError, effective_currency, precision
from presets import registry
from presets.registry import basis_presets


def basis_from_madhab(madhab):
    return resolve_basis({'kind': 'compare'} if madhab is None else
                         {'kind': 'school', 'school': madhab}, basis_presets())


def _minor(text, digits=2):
    """A stored offset amount (canonical decimal string) as minor units of a currency with `digits` decimals. 0 is
    allowed. More decimals than the currency has is refused (`invalid_amount`), never rounded."""
    whole, _dot, decimals = text.partition('.')
    if len(decimals) > digits:
        raise PresentationError('invalid_amount', f'{digits} decimals')
    return int(whole + decimals.ljust(digits, '0'))


def pinned_preset(pin):
    """The registry preset dict of an exact Country pin, or None when the version is not available."""
    if not pin:
        return None
    try:
        return registry.resolve(pin['preset_id'], pin['preset_version']).preset
    except ContractError:
        return None


def session_currency(case, locale=None):
    """The effective currency {'code', 'explicit'} of a session Case: the one resolver every consumer uses.

    A Case without a `currency` key is legacy (SAR, explicit); None is implicit and takes the pinned Country
    preset's default, else the default of `locale` (the active language when not given); a stored value is used
    as it is."""
    stored = case.get('currency', LEGACY_CURRENCY)
    preset = pinned_preset(case.get('country')) if stored is None else None
    return effective_currency(stored, preset, locale or get_language() or 'en')


def _offset_amounts(case, offsets, digits=2):
    """The Family's gifts and bequests from the stored offsets: all of them with `offsets=True`, else only those
    whose (kind, person) is in `offsets`. None or empty gives none: a School never receives an offset."""
    if not offsets or not case.get('offsets'):
        return [], []
    found = {'gift': [], 'bequest': []}
    for item in case['offsets']:
        if offsets is True or (item['kind'], item['person']) in offsets:
            found[item['kind']].append({'branch': item['person'], 'amount_minor': _minor(item['amount'], digits)})
    return found['gift'], found['bequest']


def family_from_session(case, names=True, offsets=None, currency=None):
    """Preserve session identities, including aliases across successive estates.

    `names=False` leaves every person unnamed: the preview computes from relationships and genders only.
    `offsets` opts in to the stored gifts and voluntary bequests: True for all of them (the lossless snapshot),
    or a set of (kind, person) to include (what a Country version asks). Left out, the Family has none.

    The estate and the offsets are minor units of the Case's effective currency (`session_currency`), or of
    `currency` ({'code', 'explicit'}) when given (a read-only view keeps what was saved). A legacy Case without an
    estate carries no currency; a Case with a `currency` key carries it even without one."""
    estate = case['deceased'].get('estate')
    carries = estate is not None or currency is not None or 'currency' in case
    resolved = (currency or session_currency(case)) if carries else None
    digits = 2 if resolved is None else precision(resolved['code'])
    gifts, bequests = _offset_amounts(case, offsets, digits)
    people, aliases, estates = {}, {}, []

    def identity(key):
        return aliases.get(key, key)

    layers = [(None, 1, case['heirs'])] + [
        (d['heir_id'], d['order'], d['heirs']) for d in sorted(case.get('deaths', []), key=lambda d: d['order'])]
    for deceased, order, rows in layers:
        heirs = []
        if deceased is not None:
            person = people[identity(deceased)]
            person.update(status='died_later', death_order=order)
        for row in rows:
            pid = identity(row['same_as']) if row.get('same_as') else row['id']
            aliases[row['id']] = pid
            people.setdefault(pid, {'id': pid, 'gender': row['gender'], 'name': (row.get('name') or None) if names else None,
                                    'relationship': row['relationship'] if order == 1 else None,
                                    'status': 'alive', 'death_order': None})
            heirs.append({'person': pid, 'relationship': row['relationship'],
                          **({'number': row['number']} if row.get('number') is not None else {})})
        estates.append({'order': order, 'deceased': 'root' if deceased is None else identity(deceased),
                        'heirs': heirs})
    for row in case.get('died_before') or ():
        people[row['id']] = {'id': row['id'], 'gender': row['gender'], 'name': (row.get('name') or None) if names else None,
                             'relationship': row['relationship'], 'status': 'died_before_or_with', 'death_order': None,
                             **({'number': row['number']} if row.get('number') is not None else {})}
    currency = None if resolved is None else Currency(resolved['code'], explicit=resolved['explicit'])
    return parse_family({'version': 1, 'root': 'root', 'persons': list(people.values()),
                         'edges': [dict(edge) for edge in case.get('edges') or ()], 'estates': estates,
                         'answers': [{'question': a['question'], 'person': a['person'], 'value': a['value']}
                                     for a in case.get('answers') or ()],
                         'gifts': gifts, 'bequests': bequests,
                         'estate': {'amount_minor': None if estate is None else minor_units(str(estate), resolved['code']),
                                    'currency': None if currency is None else
                                    {'code': currency.code, 'explicit': currency.explicit}}}), currency
