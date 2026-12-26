"""The anonymous interview case: the one owner of its session key.

Reads never touch the session, so a visitor without a case gets no session row.
The deceased and the heirs live here too. This module owns their rules; names and
amounts are never logged.
"""
import datetime
import logging
import re
import unicodedata
import uuid
from decimal import Decimal

from django.conf import settings
from django.utils import timezone

from api import heir_rules
from api.kinship import derive
from engine.contracts.basis import CompareBasis, CountryBasis, SchoolBasis, dump_basis, parse_basis
from engine.contracts.codes import FACT_QUESTIONS
from engine.contracts.errors import ContractError
from engine.contracts.family import EDGE_KINDS
from engine.contracts.values import ID_RE, MAX_SAFE
from engine.facts import CHILD_QUESTIONS, options_of
from engine.placement import ANCHORS
from engine.queries import placement_options
from engine.rule_set import school_rule_set
from presentation.money import LEGACY_CURRENCY, is_offered, precision
from presets import registry

SESSION_KEY = 'anonymous_case'
SAVED_LINK_KEY = 'saved_case_link'
MADHABS = ('hanafi', 'maliki', 'shafii', 'hanbali', 'jafari')
GENDERS = ('male', 'female')
# Relationship id to the heir's gender, which is derived and never asked. The same for every madhab.
RELATIONSHIPS = {
    'father': 'male',
    'mother': 'female',
    'husband': 'male',
    'wife': 'female',
    'son': 'male',
    'daughter': 'female',
    'son_of_son': 'male',
    'daughter_of_son': 'female',
    'grandfather': 'male',
    'paternal_grandmother': 'female',
    'maternal_grandmother': 'female',
    'brother': 'male',
    'sister': 'female',
    'paternal_brother': 'male',
    'paternal_sister': 'female',
    'maternal_brother': 'male',
    'maternal_sister': 'female',
    'son_of_brother': 'male',
    'son_of_paternal_brother': 'male',
    'uncle': 'male',
    'paternal_uncle': 'male',
    'son_of_uncle': 'male',
    'son_of_paternal_uncle': 'male',
    'maternal_grandfather': 'male',
    'son_of_daughter': 'male',
    'daughter_of_daughter': 'female',
    'son_of_son_of_son': 'male',
    'daughter_of_son_of_son': 'female',
    'paternal_aunt': 'female',
    'maternal_uncle': 'male',
    'maternal_aunt': 'female',
}
# Ids that older sessions and clients still use, and the relationship they now mean.
ALIASES = {'grandmother': 'paternal_grandmother'}
MAX_HEIRS = 50
MAX_NAME_LENGTH = 100
ESTATE_PATTERN = re.compile(r'^([0-9]+)(?:([.,])([0-9]+))?$')
# Eastern Arabic and Persian digits, and the Arabic decimal separator, become ASCII.
DIGITS = str.maketrans(
    '٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹٫',
    '01234567890123456789.',
)


class StaleCase(Exception):
    """The caller meant a case that is no longer the live one."""

    def __init__(self, case):
        super().__init__('The live case is not the one the caller meant.')
        self.case = decorate_case(case)


class FieldErrors(Exception):
    """Input broke a rule. `errors` maps a field to a code the client turns into text."""

    def __init__(self, errors, questions=None):
        super().__init__('Invalid input.')
        self.errors = errors
        self.questions = questions


class PromptNotShown(Exception):
    """A dismissal of a prompt the family is not being shown."""


class HeirNotFound(Exception):
    """The heir is gone; `case` is the live case so the caller can refresh its list."""

    def __init__(self, case):
        super().__init__('No such heir.')
        self.case = decorate_case(case)


def _clean_amount(text, field, zero_ok, digits=15, decimals=2):
    """A trimmed, digit-normalized amount as a canonical string (no leading zeros). Raises FieldErrors on `field`.

    `decimals` is the most fraction digits read (2, or 3 for a Case that carries a currency, whose own minor
    digits are checked against the effective currency afterwards)."""
    match = ESTATE_PATTERN.match(text)
    if match is None:
        raise FieldErrors({field: 'invalid'})
    whole, separator, fraction = match.group(1), match.group(2), match.group(3)
    # A comma is a decimal separator only with one or two digits after it: "1,250" is a
    # thousands separator and stays invalid.
    if separator == ',' and len(fraction) > 2:
        raise FieldErrors({field: 'invalid'})
    whole = whole.lstrip('0') or '0'
    if len(whole) > digits:
        raise FieldErrors({field: 'too_large'})
    if fraction is not None and len(fraction) > decimals:
        # The text of `decimals` names two places, which is wrong for a Case with a currency of its own.
        raise FieldErrors({field: 'decimals' if decimals == 2 else 'currency_precision'})
    if not zero_ok and Decimal(whole + '.' + (fraction or '0')) <= 0:
        raise FieldErrors({field: 'not_positive'})
    return whole if fraction is None else f'{whole}.{fraction}'


def clean_estate(value, decimals=2):
    """The estate as a canonical string (no leading zeros), or None when it is left out."""
    if value is None:
        return None
    if not isinstance(value, str):
        raise FieldErrors({'estate': 'invalid'})
    text = value.strip().translate(DIGITS)
    if text == '':
        return None
    return _clean_amount(text, 'estate', False, decimals=decimals)


# Whole digits an offset may have: its minor units stay below the contract's largest safe integer.
OFFSET_DIGITS = 13
GROUPED_AMOUNT = re.compile(r'^[0-9]{1,3}(?:,[0-9]{3})+(\.[0-9]+)$')


def clean_offset_amount(value, decimals=2):
    """An offset amount as a canonical string: "0" means none. Raises FieldErrors on `amount`.

    Parsed as the estate is, and a thousands-grouped amount with a decimal point ("1,250.5") is read as well."""
    if not isinstance(value, str):
        raise FieldErrors({'amount': 'invalid'})
    text = value.strip().translate(DIGITS)
    if GROUPED_AMOUNT.match(text):
        text = text.replace(',', '')
    if text == '':
        raise FieldErrors({'amount': 'invalid'})
    cleaned = _clean_amount(text, 'amount', True, OFFSET_DIGITS, decimals)
    return cleaned.rstrip('0').rstrip('.') if '.' in cleaned else cleaned


def clean_deceased(data, decimals=2):
    """The deceased as {'gender', 'estate'}. Raises FieldErrors."""
    errors = {}
    gender = data.get('gender')
    if gender is None or gender == '':
        errors['gender'] = 'required'
    elif not isinstance(gender, str) or gender not in GENDERS:
        errors['gender'] = 'invalid'
    estate = None
    try:
        estate = clean_estate(data.get('estate'), decimals)
    except FieldErrors as error:
        errors.update(error.errors)
    if errors:
        raise FieldErrors(errors)
    return {'gender': gender, 'estate': estate}


# Bidirectional embeddings, overrides and isolates can reorder the text around a name.
BIDI_CONTROLS = frozenset(chr(code) for code in (*range(0x202A, 0x202F), *range(0x2066, 0x206A)))
# What shows nothing: spaces, controls and format characters (the zero-width joiners stay legal
# inside a name, they just do not count as something to see).
INVISIBLE_CATEGORIES = ('Zs', 'Zl', 'Zp', 'Cc', 'Cf')


def clean_name(value):
    """A trimmed name, or None when it is left out or shows nothing. Raises FieldErrors."""
    if value is None:
        return None
    if not isinstance(value, str):
        raise FieldErrors({'name': 'invalid'})
    text = value.strip()
    for char in text:
        # Cs is a lone surrogate, which cannot be encoded and would fail when rendered.
        if unicodedata.category(char) in ('Cc', 'Zl', 'Zp', 'Cs') or char in BIDI_CONTROLS:
            raise FieldErrors({'name': 'invalid'})
    if len(text) > MAX_NAME_LENGTH:
        raise FieldErrors({'name': 'too_long'})
    if all(unicodedata.category(char) in INVISIBLE_CATEGORIES for char in text):
        return None
    return text


def canonical(relationship):
    """The relationship id an alias stands for; anything else is returned as it came."""
    if isinstance(relationship, str):
        return ALIASES.get(relationship, relationship)
    return relationship


def clean_heir(data):
    """The heir's editable fields as {'relationship', 'name'}. Raises FieldErrors."""
    errors = {}
    relationship = canonical(data.get('relationship'))
    if relationship is None or relationship == '':
        errors['relationship'] = 'required'
    elif not isinstance(relationship, str) or relationship not in RELATIONSHIPS:
        errors['relationship'] = 'invalid'
    name = None
    try:
        name = clean_name(data.get('name'))
    except FieldErrors as error:
        errors.update(error.errors)
    if errors:
        raise FieldErrors(errors)
    return {'relationship': relationship, 'name': name}


def _read_deceased(value, decimals=2):
    if not isinstance(value, dict):
        return None
    try:
        return clean_deceased(value, decimals)
    except FieldErrors:
        return None


def _read_heirs(value):
    """The valid heirs, in order. A tampered entry is left out."""
    if not isinstance(value, list):
        return []
    heirs, seen = [], set()
    for item in value:
        if not isinstance(item, dict):
            continue
        heir_id = item.get('id')
        if not isinstance(heir_id, str) or not heir_id or heir_id in seen:
            continue
        try:
            fields = clean_heir(item)
        except FieldErrors:
            continue
        seen.add(heir_id)
        row = {
            'id': heir_id,
            'relationship': fields['relationship'],
            'gender': RELATIONSHIPS[fields['relationship']],
            'name': fields['name'],
        }
        if _valid_number(item.get('number')):
            row['number'] = item['number']
        heirs.append(row)
    return heirs[:MAX_HEIRS]


def _without_numbers(snapshot):
    """A copy of a stored case with the row numbers left out, whatever shape it is in."""
    def rows(items):
        return [{k: v for k, v in item.items() if k != 'number'} if isinstance(item, dict) else item
                for item in items] if isinstance(items, list) else items

    value = dict(snapshot)
    for key in ('heirs', 'died_before'):
        if key in value:
            value[key] = rows(value[key])
    if isinstance(value.get('deaths'), list):
        value['deaths'] = [{**d, 'heirs': rows(d.get('heirs'))} if isinstance(d, dict) else d for d in value['deaths']]
    return value


def _valid_number(value):
    return type(value) is int and 1 <= value <= MAX_SAFE


def _number_layer(heirs, fill=True):
    """Keep one number per relationship in a group (a layer's rows; in the first layer, the living heirs and the
    died-before people together): a repeat loses its number. With `fill`, a row without one
    gets the next free number for its relationship, in stored order, so an unnumbered layer reads 1..n."""
    top = {}
    for row in heirs:
        group = top.setdefault(row['relationship'], set())
        if row.get('number') in group:
            row.pop('number')
        if 'number' in row:
            group.add(row['number'])
    if fill:
        for row in heirs:
            if 'number' not in row:
                group = top[row['relationship']]
                row['number'] = max(group, default=0) + 1
                group.add(row['number'])


def _group(case, heirs):
    """The rows that share numbers with `heirs`: in the first layer, the died-before people join them."""
    return heirs + (case.get('died_before') or []) if heirs is case['heirs'] else heirs


def _fill_numbers(case):
    for _, _, heirs in _layers(case):
        _number_layer(_group(case, heirs))


def _next_number(heirs, relationship, skip=None):
    return max((r['number'] for r in heirs if r is not skip and r['relationship'] == relationship and 'number' in r),
               default=0) + 1


def _read_died_before(value, taken):
    """The valid died-before persons, in order. A tampered entry, or one whose id is taken, is left out."""
    if not isinstance(value, list):
        return []
    people, seen = [], set(taken)
    for item in value:
        if not isinstance(item, dict):
            continue
        person_id = item.get('id')
        if not isinstance(person_id, str) or not person_id or person_id in seen or person_id == 'root':
            continue
        try:
            fields = clean_heir(item)
        except FieldErrors:
            continue
        seen.add(person_id)
        person = {
            'id': person_id,
            'gender': RELATIONSHIPS[fields['relationship']],
            'name': fields['name'],
            'relationship': fields['relationship'],
        }
        if _valid_number(item.get('number')):
            person['number'] = item['number']
        people.append(person)
    return people[:MAX_HEIRS]


def _read_edges(value, known):
    """The valid lineage edges, in order. Unknown ends, self-links, repeats and extra keys are left out."""
    if not isinstance(value, list):
        return []
    edges, seen = [], set()
    for item in value:
        if not isinstance(item, dict) or set(item) != {'kind', 'from', 'to'}:
            continue
        kind, start, end = item['kind'], item['from'], item['to']
        if (not isinstance(kind, str) or kind not in EDGE_KINDS or not isinstance(start, str)
                or not isinstance(end, str) or start == end or start not in known or end not in known
                or (kind, start, end) in seen):
            continue
        seen.add((kind, start, end))
        edges.append({'kind': kind, 'from': start, 'to': end})
    return edges


def heir_options(rules, deceased, heirs, locked_gender=None):
    """What adding a relative to the whole family would meet: {'blocked': [...], 'invalid': {...}, 'room': {...}}.

    `blocked` lists the relationships the engine would give nothing (hajb): they are labelled,
    never refused. `rules` decides them: the case's RuleSet, a School id, or None for none. `invalid` maps a
    relationship to the code of the kinship rule it would break. The two never overlap: kinship comes first.

    With `locked_gender` (a person linked into another row, or named as a later deceased), every
    relationship of the other gender is `invalid` as `gender_locked`, ahead of any kinship code,
    as `update_heir` answers it.
    """
    if deceased is None:
        return {'blocked': [], 'invalid': {}, 'room': {}}
    counts = heir_rules.counts(heirs)
    invalid = {}
    for relationship in RELATIONSHIPS:
        code = heir_rules.kinship_code(relationship, deceased['gender'], counts)
        if locked_gender is not None and RELATIONSHIPS[relationship] != locked_gender:
            invalid[relationship] = 'gender_locked'
        elif code is not None:
            invalid[relationship] = code
    blocked = heir_rules.blocked_relationships(rules, counts)
    return {
        'blocked': [name for name in RELATIONSHIPS if name in blocked and name not in invalid],
        'invalid': invalid,
        'room': {name: n for name in RELATIONSHIPS if name not in invalid
                 for n in [heir_rules.room(name, counts)] if n is not None and n >= 1},
    }


def revision_of(stored):
    """The revision of a stored session case: an int of at least 1, and 1 when it has none."""
    value = stored.get('revision') if isinstance(stored, dict) else None
    return value if type(value) is int and value >= 1 else 1


def _stored(request):
    case = request.session.get(SESSION_KEY)
    if not isinstance(case, dict) or 'id' not in case or 'started_at' not in case:
        return None
    return case


def _moment(value):
    if not isinstance(value, str):
        return None
    try:
        moment = datetime.datetime.fromisoformat(value)
    except ValueError:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=datetime.timezone.utc)
    return moment


def is_expired(request):
    """True when the session holds a guest case that has been idle for ANONYMOUS_CASE_IDLE_SECONDS.

    A case with a saved link is a working copy and never expires here. The idle time runs from
    `changed_at`, or from `started_at` when the case has none.
    """
    case = _stored(request)
    if case is None or get_saved_link(request, case['id']) is not None:
        return False
    moment = _moment(case.get('changed_at')) or _moment(case['started_at'])
    if moment is None:
        return False
    return (timezone.now() - moment).total_seconds() >= settings.ANONYMOUS_CASE_IDLE_SECONDS


def _saved_state(request, case_id):
    """Derived, never stored or exported: None without a saved link, else the Case revision the link holds."""
    if get_saved_link(request, case_id) is None:
        return None
    value = request.session[SAVED_LINK_KEY].get('case_revision')
    return {'revision': value if type(value) is int and value >= 1 else None}


def _decode(request, decorate=True):
    case = _stored(request)
    if case is None:
        return None
    from api.snapshots import decode, session_version
    version = session_version(case)
    snapshot = case
    if version == 2:
        snapshot = {key: value for key, value in case.items()
                    if key not in ('id', 'started_at', 'schema_version', 'revision', 'changed_at')}
    result = decode(version, snapshot, case['id'], case['started_at'], decorate=decorate)
    if version == 1:
        inputs = {key: value for key, value in case.items()
                  if key not in ('id', 'started_at', 'schema_version', 'revision', 'changed_at')}
        # A number the read filled in is not a normalization: compare without any.
        normalized = _without_numbers(export_snapshot(result))
        inputs = _without_numbers(inputs)
        if any(key not in normalized or normalized[key] != value for key, value in inputs.items()):
            logging.getLogger('mawareeth.snapshots').warning(
                'normalized_on_read', extra={'code': 'normalized_on_read'})
    result['revision'] = revision_of(case)
    result['saved'] = _saved_state(request, case['id'])
    return result


def get(request, decorate=True):
    """The current case as {'id', 'revision', 'started_at', 'madhab', 'deceased', 'heirs', 'heir_options'}, or None.

    A stored madhab that is not one of MADHABS reads as None, an invalid deceased as None,
    and invalid heirs are left out. `heir_options` is worked out here and never stored. An expired
    guest case reads as None (it is not deleted).

    `decorate=False` skips the browser-only extras (`edit_options`, `link_candidates`, per-death
    `heir_options`, `persons`, `placement`) for a caller that only needs the inputs; `decorate_case(case)`
    adds them later, to exactly what a decorated read would have returned.
    """
    if is_expired(request):
        return None
    return _decode(request, decorate)


def _read_country(value):
    """A well-formed Country pin as stored, else None. Eligibility is not checked here: the registry decides."""
    if not isinstance(value, dict) or set(value) != {'preset_id', 'preset_version'}:
        return None
    try:
        basis = parse_basis({'kind': 'country', **value})
    except ContractError:
        return None
    return {'preset_id': basis.preset_id, 'preset_version': basis.preset_version}


def _clean_bequest_pins(value):
    """The dismissed Obligatory-bequest prompt as stored: a sorted list of unique {preset_id, preset_version},
    or [] when it is not a list or any entry is malformed."""
    if not isinstance(value, list):
        return []
    pins = {}
    for item in value:
        pin = _read_country(item)
        if pin is None:
            return []
        pins[(pin['preset_id'], pin['preset_version'])] = pin
    return [pins[key] for key in sorted(pins)]


def case_basis(case):
    """The Basis of a case read by `read_snapshot`, dumped: compare, school or country."""
    if case.get('country'):
        return dump_basis(CountryBasis(case['country']['preset_id'], case['country']['preset_version']))
    return dump_basis(CompareBasis() if case['madhab'] is None else SchoolBasis(case['madhab']))


def case_rules(case):
    """The RuleSet that decides which relatives are blocked: the chosen School's, else the pinned Country version's own
    (its overrides included, never only its default School), else None: compare, or a version no longer resolved."""
    if case.get('madhab'):
        return school_rule_set(case['madhab'])
    pin = case.get('country')
    if pin:
        return registry.rule_set(pin['preset_id'], pin['preset_version'])
    return None


def _decimals_read(case):
    """The most decimals an amount is read with: 3 for a Case that carries a currency of its own (implicit, or
    explicit and not SAR), else 2: a legacy Case, and an explicit SAR one, read exactly as they always have."""
    if not isinstance(case, dict) or 'currency' not in case:
        return 2
    return 2 if _read_currency(case['currency']) == LEGACY_CURRENCY else 3


def _read_currency(value):
    """A stored Case currency: None (implicit) or {'code', 'explicit'} with a code of the shared list. A malformed
    value reads as implicit."""
    if (isinstance(value, dict) and set(value) == {'code', 'explicit'} and type(value['explicit']) is bool
            and is_offered(value['code'])):
        return {'code': value['code'], 'explicit': value['explicit']}
    return None


def read_snapshot(snapshot, case_id, started_at, decorate=True, backfill=True):
    """Parse stored case data (a session case or a saved snapshot) into the case dict `get` returns.

    Session-free: it reads nothing but its arguments. Invalid parts are dropped as in `get`.
    `decorate=False` leaves out what `decorate_case(case)` adds. `backfill=False` leaves a row without a number
    as stored; the round-trip checks compare against the stored form.
    """
    madhab = snapshot.get('madhab') if isinstance(snapshot, dict) else None
    madhab = madhab if isinstance(madhab, str) and madhab in MADHABS else None
    snapshot = snapshot if isinstance(snapshot, dict) else {}
    country = _read_country(snapshot.get('country'))
    if country is not None:
        madhab = None
    # A Case that carries a currency may hold three decimals (its own minor digits are checked against the
    # effective currency); a legacy Case reads two, as it always has.
    deceased = _read_deceased(snapshot.get('deceased'), _decimals_read(snapshot))
    heirs = _read_heirs(snapshot.get('heirs'))
    result = {
        'id': case_id,
        'started_at': started_at,
        'madhab': madhab,
        'deceased': deceased,
        'heirs': heirs,
        'deaths': [],
    }
    if 'currency' in snapshot:
        currency = _read_currency(snapshot['currency'])
        # SAR, explicit is what a Case without the key already is: it reads and exports as legacy.
        if currency != LEGACY_CURRENCY:
            result['currency'] = currency
    if country is not None:
        result['country'] = country
    result['basis'] = case_basis(result)
    result['heir_options'] = heir_options(case_rules(result), deceased, heirs)
    _read_deaths(result, snapshot.get('deaths'), backfill)
    died_before = _read_died_before(snapshot.get('died_before'), set(_rows(result)))
    if died_before:
        result['died_before'] = died_before
    # After the children who died before: some answers are about them.
    answers = _clean_answers(result, snapshot.get('answers'))
    if answers:
        result['answers'] = answers
    offsets = _clean_offsets(result, snapshot.get('offsets'))
    if offsets:
        result['offsets'] = offsets
    dismissed = _clean_bequest_pins(snapshot.get('bequest_prompt_dismissed'))
    if dismissed:
        result['bequest_prompt_dismissed'] = dismissed
    _number_layer(_group(result, heirs), backfill)
    known = {'root'} | {_person(row) for row in _rows(result).values()} | {p['id'] for p in died_before}
    result['edges'] = _read_edges(snapshot.get('edges'), known)
    _link_names(result)
    if decorate:
        # After the edges: they decide which rows can be linked.
        decorate_case(result)
    return result


def _valid_answer_value(question, value):
    """Whether `value` is one of the engine's options for `question`. The vocabularies come from the engine."""
    return any(type(value) is type(option) and value == option for option in options_of(question))


def _answer_orders(case, question):
    """Whom `question` can be about, each with its sort key: a child who died before or with the deceased for a
    CHILD_QUESTIONS question, the first estate (None) alone for the date of death, else that or a current later
    death."""
    if question in CHILD_QUESTIONS:
        return {p['id']: (0, p['id']) for p in case.get('died_before') or () if p['relationship'] in ('son', 'daughter')}
    if question == 'died_before_law':
        return {None: (1, '')}
    return {None: (1, ''), **{d['heir_id']: (d['order'], '') for d in case.get('deaths', [])}}


def _clean_answers(case, value):
    """The stored Country answers that still belong to this case: a known question, someone it can be about
    (`_answer_orders`), and a value among the options. One per (question, person), sorted by person and question."""
    if not isinstance(value, list):
        return []
    kept = {}
    for item in value:
        if not isinstance(item, dict) or set(item) != {'question', 'person', 'value'}:
            continue
        question, person = item['question'], item['person']
        if (not isinstance(question, str) or question not in FACT_QUESTIONS
                or not (person is None or isinstance(person, str)) or person not in _answer_orders(case, question)
                or not _valid_answer_value(question, item['value'])):
            continue
        kept.setdefault((question, person), {'question': question, 'person': person, 'value': item['value']})
    return sorted(kept.values(), key=lambda a: (_answer_orders(case, a['question'])[a['person']],
                                                FACT_QUESTIONS.index(a['question'])))


OFFSET_KINDS = ('gift', 'bequest')


def _clean_offsets(case, value):
    """The stored offsets that still belong to this case: a known kind, a first-estate heir row or a died-before
    person, and a valid amount. One per (kind, person), sorted by person and then kind. An entry nobody asks for
    any more is kept, so a Basis change back restores it."""
    if not isinstance(value, list):
        return []
    people = {row['id'] for row in case.get('heirs', [])} | {row['id'] for row in case.get('died_before') or []}
    kept = {}
    for item in value:
        if not isinstance(item, dict) or set(item) != {'kind', 'person', 'amount'}:
            continue
        kind, person = item['kind'], item['person']
        if not isinstance(kind, str) or kind not in OFFSET_KINDS or not isinstance(person, str) or person not in people:
            continue
        try:
            amount = clean_offset_amount(item['amount'], _decimals_read(case))
        except FieldErrors:
            continue
        kept.setdefault((person, kind), {'kind': kind, 'person': person, 'amount': amount})
    return [kept[key] for key in sorted(kept, key=lambda k: (k[0], OFFSET_KINDS.index(k[1])))]


def decorate_case(case):
    """Add the browser-only extras to a case in place and return it. Safe to repeat."""
    _decorate(case)
    _describe(case)
    return case


def start(request):
    """Create a case, replacing any existing one, and return it."""
    clear_saved_link(request)
    now = timezone.now().isoformat()
    case = {'id': uuid.uuid4().hex, 'started_at': now, 'revision': 1, 'changed_at': now}
    from api.snapshots import currency_active
    if currency_active():
        # An implicit currency; while the feature is held no key is written and the Case is legacy SAR.
        case['currency'] = None
    request.session[SESSION_KEY] = case
    touch(request)
    return get(request)


def _live(request, case_id):
    """The live case (undecorated), None when there is none. Raises StaleCase when case_id is another case.

    Inside a command, `execute` has already read the case under the same lock: it is handed over once
    instead of being decoded again."""
    current = request.__dict__.pop('_command_case', None)
    if current is None:
        current = get(request, decorate=False)
    if current is None:
        return None
    if case_id is not None and case_id != current['id']:
        raise StaleCase(current)
    return current


def _save(request, _base=None, **changes):
    """Store `_base` (a case read in this request) updated with `changes`, or the stored case when no base.

    Returns the stored case read back, except inside a command, whose `execute` reads it once itself."""
    raw = _stored(request)
    stored = dict(_base) if _base is not None else _decode(request)
    stored.update(changes)
    if isinstance(raw.get('changed_at'), str):
        stored['changed_at'] = raw['changed_at']
    stored['revision'] = revision_of(raw)
    stored.pop('heir_options', None)
    stored.pop('basis', None)
    if not stored.get('country'):
        stored.pop('country', None)
    stored.pop('saved', None)
    if stored.get('currency') == LEGACY_CURRENCY:
        # SAR, explicit is a legacy Case: it is stored without the key.
        stored.pop('currency')
    stored.pop('persons', None)
    stored.pop('placement', None)
    # An answer belongs to the estate it was given for: one that lost its estate goes with it.
    stored['answers'] = _clean_answers(stored, stored.get('answers'))
    stored['offsets'] = _clean_offsets(stored, stored.get('offsets'))
    stored['bequest_prompt_dismissed'] = _clean_bequest_pins(stored.get('bequest_prompt_dismissed'))
    for key in ('edges', 'died_before', 'answers', 'offsets', 'bequest_prompt_dismissed'):
        if not stored.get(key):
            stored.pop(key, None)
    from api.snapshots import ensure_writable
    ensure_writable(stored)
    for heir in stored.get('heirs', []):
        heir.pop('edit_options', None)
    for death in stored.get('deaths', []):
        death.pop('heir_options', None)
        death.pop('placement', None)
        for heir in death.get('heirs', []):
            heir.pop('edit_options', None)
            heir.pop('link_candidates', None)
    # Reassign: changing the nested dict would not mark the session modified.
    request.session[SESSION_KEY] = stored
    touch(request)
    if getattr(request, '_in_command', False):
        return None
    return _decode(request)


def _decimals_of(amount):
    return len(amount.partition('.')[2])


def _over_safe(amount, digits):
    """Whether an amount that fits `digits` decimals has more minor units than the contracts can carry."""
    return Decimal(amount).scaleb(digits) > MAX_SAFE


def _precision_errors(case):
    """The field errors of a would-be Case whose amounts do not fit its effective currency: `estate` as
    `currency_precision` or `too_large`, and `currency` as `offsets_precision`. A legacy Case (no `currency` key) is SAR, two
    decimals."""
    from calc.adapters import session_currency
    digits = precision(session_currency(case)['code'])
    errors = {}
    estate = (case.get('deceased') or {}).get('estate')
    if estate is not None and _decimals_of(estate) > digits:
        errors['estate'] = 'currency_precision'
    elif estate is not None and _over_safe(estate, digits):
        errors['estate'] = 'too_large'
    if any(_decimals_of(offset['amount']) > digits for offset in case.get('offsets') or ()):
        errors['currency'] = 'offsets_precision'
    return errors


def _check_redefault(current, changes):
    """A Basis change re-defaults an implicit currency (the pinned Country's, else the Locale's): refuse it,
    writing nothing, when the estate or an offset does not fit the new currency."""
    if 'currency' in current and current['currency'] is None:
        errors = _precision_errors({**current, **changes})
        if errors:
            raise FieldErrors(errors)


def _applies_from(pin):
    """The day the pinned version's law took effect, or None: no pin, no date, or a version no longer resolved."""
    if not pin:
        return None
    try:
        item = registry.resolve(pin['preset_id'], pin['preset_version'])
    except ContractError:
        return None
    return item.rule_set.settings.get('applies_from')


def _answers_under(current, pin):
    """The answers a change to `pin` (None: a School or compare) keeps. The stored `died_before_law` answer names no
    date, so it stays only while the law's date is known and the same; every other answer stays."""
    date = _applies_from(current.get('country'))
    answers = current.get('answers', [])
    if date is not None and date == _applies_from(pin):
        return answers
    return [a for a in answers if a['question'] != 'died_before_law']


def set_madhab(request, madhab, case_id=None):
    """Store the madhab on the live case and return the case, or None when there is none.

    Raises ValueError for an unknown madhab and StaleCase when case_id is given and is
    not the live case. Nothing is written in either of those or the None case.
    """
    if not isinstance(madhab, str) or madhab not in MADHABS:
        raise ValueError('Unknown madhab.')
    current = _live(request, case_id)
    if current is None:
        return None
    _check_redefault(current, {'madhab': madhab, 'country': None})
    return _save(request, _base=current, madhab=madhab, country=None, answers=_answers_under(current, None))


def set_basis(request, basis, case_id=None):
    """Store a parsed Basis on the live case and return the case, or None when there is none.

    A School clears any Country pin, a Country pin clears the School, and compare clears both. The
    `died_before_law` answer is dropped unless both bases are Country versions with the same date. The caller
    has already checked that a Country pin is available. Raises ValueError for a School outside MADHABS and
    StaleCase when case_id is given and is not the live case. Nothing is written in either of those or the
    None case."""
    if isinstance(basis, SchoolBasis):
        if basis.school not in MADHABS:
            raise ValueError('Unknown madhab.')
        changes = {'madhab': basis.school, 'country': None}
    elif isinstance(basis, CountryBasis):
        changes = {'madhab': None, 'country': {'preset_id': basis.preset_id, 'preset_version': basis.preset_version}}
    else:
        changes = {'madhab': None, 'country': None}
    current = _live(request, case_id)
    if current is None:
        return None
    _check_redefault(current, changes)
    return _save(request, _base=current, **changes, answers=_answers_under(current, changes['country']))


def set_answer(request, question, person, value, case_id=None, date=None):
    """Store, replace or clear (`value` None) one Country fact answer and return the case, or None without one.

    `question`, `person` and `value` are checked against the engine's vocabulary: the question is one of
    FACT_QUESTIONS, the person is someone it can be about (`_answer_orders`), and the value is one of the
    question's options. `died_before_law` also needs `date`, the day its question named: it must be the pinned
    version's `applies_from`, so an answer to another law's question is never stored. The date itself is not
    stored. Raises FieldErrors (code `invalid`) and StaleCase. Nothing is written in either of those or the None
    case. The value and the date are never logged."""
    current = _live(request, case_id)
    if current is None:
        return None
    errors = {}
    if not isinstance(question, str) or question not in FACT_QUESTIONS:
        errors['question'] = 'invalid'
    elif value is not None and not _valid_answer_value(question, value):
        errors['value'] = 'invalid'
    if not (person is None or isinstance(person, str)) or person not in _answer_orders(current, question):
        errors['person'] = 'invalid'
    if question == 'died_before_law' and (date is None or date != _applies_from(current.get('country'))):
        errors['date'] = 'invalid'
    if errors:
        raise FieldErrors(errors)
    kept = [a for a in current.get('answers', []) if (a['question'], a['person']) != (question, person)]
    if value is not None:
        kept.append({'question': question, 'person': person, 'value': value})
    return _save(request, _base=current, answers=kept)


def set_offset(request, kind, person, amount, asked_of, case_id=None):
    """Store, replace or clear (`amount` None) one gift or voluntary-bequest offset and return the case, or None.

    `asked_of(case)` gives the set of (kind, person) the pinned Country version asks now: an offset outside it is
    refused.
    Raises FieldErrors (`kind`, `person` and `amount` codes) and StaleCase. Nothing is written in either of those
    or the None case. The amount is never logged."""
    current = _live(request, case_id)
    if current is None:
        return None
    errors = {}
    if not isinstance(kind, str) or kind not in OFFSET_KINDS:
        errors['kind'] = 'invalid'
    elif not (isinstance(person, str) and (kind, person) in asked_of(current)):
        errors['person'] = 'invalid'
    cleaned = None
    if amount is not None:
        try:
            cleaned = clean_offset_amount(amount, _decimals_read(current))
        except FieldErrors as invalid:
            errors.update(invalid.errors)
        if cleaned is not None and 'currency' in current:
            from calc.adapters import session_currency
            digits = precision(session_currency(current)['code'])
            if _decimals_of(cleaned) > digits:
                errors['amount'] = 'currency_precision'
            elif _over_safe(cleaned, digits):
                errors['amount'] = 'too_large'
    if errors:
        raise FieldErrors(errors)
    kept = [o for o in current.get('offsets', []) if (o['kind'], o['person']) != (kind, person)]
    if cleaned is not None:
        kept.append({'kind': kind, 'person': person, 'amount': cleaned})
    return _save(request, _base=current, offsets=kept)


def dismiss_bequest_prompt(request, offered, case_id=None):
    """Store the set of Obligatory-bequest prompts the family is being shown as dismissed, and return the case.

    `offered(case)` gives the pins the prompt lists now, as [{preset_id, preset_version}]; an empty list means
    nothing is shown and raises PromptNotShown. Raises StaleCase. Nothing is written in either of those or the
    None case."""
    current = _live(request, case_id)
    if current is None:
        return None
    pins = _clean_bequest_pins(list(offered(current)))
    if not pins:
        raise PromptNotShown()
    return _save(request, _base=current, bequest_prompt_dismissed=pins)


def set_deceased(request, data, case_id):
    """Store the deceased, replacing any earlier one. Returns the case, or None without one.

    Raises StaleCase, or FieldErrors (nothing is stored).
    """
    current = _live(request, case_id)
    if current is None:
        return None
    from api.snapshots import currency_active
    errors = {}
    deceased = None
    choice = data.get('currency')
    chosen = None
    if choice is not None:
        # Choosing a currency (even the one shown as the default) makes it explicit.
        if currency_active() and is_offered(choice):
            chosen = {'code': choice, 'explicit': True}
        else:
            errors['currency'] = 'invalid_currency'
    carries = chosen is not None or 'currency' in current
    try:
        deceased = clean_deceased(data, 3 if carries else 2)
    except FieldErrors as invalid:
        errors.update(invalid.errors)
    gender = data.get('gender')
    if isinstance(gender, str) and gender in GENDERS:
        conflict = heir_rules.gender_conflict(gender, heir_rules.counts(current['heirs']))
        if conflict is not None:
            errors['gender'] = conflict
    if deceased is not None and not errors:
        # The amounts must fit the currency the Case will have: nothing is rounded or rescaled.
        trial = {**current, 'deceased': deceased, **({'currency': chosen} if chosen is not None else {})}
        errors.update(_precision_errors(trial))
    if errors:
        raise FieldErrors(errors)
    if chosen is not None:
        return _save(request, _base=current, deceased=deceased, heirs=current['heirs'], currency=chosen)
    return _save(request, _base=current, deceased=deceased, heirs=current['heirs'])


def touch(request):
    """Refresh the idle expiry. Only anonymous sessions get the short one."""
    if not request.user.is_authenticated:
        request.session.set_expiry(settings.ANONYMOUS_CASE_IDLE_SECONDS)


def _layers(case):
    yield None, case['deceased'], case['heirs']
    for death in case['deaths']:
        yield death['heir_id'], {'gender': death['gender']}, death['heirs']


def _rows(case):
    return {row['id']: row for _, _, rows in _layers(case) for row in rows}


def _person(row):
    return row.get('same_as') or row['id']


def _is_locked(case, rows, row):
    """True when the row's person is linked into another row or named as a later deceased."""
    person = _person(row)
    return (any(_person(r) == person and r['id'] != row['id'] for r in rows.values())
            or any(d['heir_id'] == person for d in case['deaths']))


def _edit_options(case, rows, deceased, layer, i, locked=None):
    row = layer[i]
    if locked is None:
        locked = _is_locked(case, rows, row)
    return heir_options(case_rules(case), deceased, layer[:i] + layer[i + 1:],
                        row['gender'] if locked else None)


def _is_referenced(case, rows, row):
    """True when another row links to this one or it owns a later death: it cannot itself be linked."""
    return (any(r.get('same_as') == row['id'] for r in rows.values())
            or any(d['heir_id'] == row['id'] for d in case['deaths'])
            or any(row['id'] in (e['from'], e['to']) for e in case.get('edges') or []))


def _link_context(case):
    """Estate position of every row and the order of every death, computed once per call."""
    positions = {r['id']: i for i, (_, _, rs) in enumerate(_layers(case), 1) for r in rs}
    return positions, {d['heir_id']: d['order'] for d in case['deaths']}


def _link_issue(case, rows, layer, heirs, link, relationship, skip=None, context=None):
    """The refusal code for linking a row of estate `layer` to the person `link`, or None when it is allowed.

    One rule for add, update and the candidates served to the browser. `skip` is the row being edited,
    which does not count as already representing the person."""
    if not isinstance(link, str) or link not in rows:
        return 'not_alive'
    person = _person(rows[link])
    positions, orders = context or _link_context(case)
    order = orders.get(layer, 1)
    died = orders.get(person, 4)
    if any(_person(r) == person for r in heirs if r is not skip):
        return 'already_linked'
    if positions[person] >= order or died <= order:
        return 'not_alive'
    if (isinstance(relationship, str) and relationship in RELATIONSHIPS
            and rows[person]['gender'] != RELATIONSHIPS[relationship]):
        return 'gender_mismatch'
    return None


class _Index:
    """What `_decorate` asks of every row, answered from maps built once per decoration.

    The same answers as `_is_locked`, `_is_referenced` and `_link_candidates` (which stay as the plain
    reference), without rescanning every row, death and estate for each row and each candidate."""

    def __init__(self, case):
        self.rows = _rows(case)
        self.positions, self.orders = _link_context(case)
        self.people = {}
        for row in self.rows.values():
            person = _person(row)
            self.people[person] = self.people.get(person, 0) + 1
        self.deceased = {d['heir_id'] for d in case['deaths']}
        self.linked = {r['same_as'] for r in self.rows.values() if r.get('same_as')}
        self.ends = {end for e in case.get('edges') or [] for end in (e['from'], e['to'])}
        self.sources = [r for r in self.rows.values() if not r.get('same_as')]
        self.estates = {}

    def locked(self, row):
        return self.people[_person(row)] > 1 or _person(row) in self.deceased

    def referenced(self, row):
        return row['id'] in self.linked or row['id'] in self.deceased or row['id'] in self.ends

    def estate_people(self, heirs):
        counts = self.estates.get(id(heirs))
        if counts is None:
            counts = self.estates[id(heirs)] = {}
            for r in heirs:
                person = _person(r)
                counts[person] = counts.get(person, 0) + 1
        return counts

    def candidates(self, layer, heirs, row):
        if self.referenced(row):
            return []
        counts = self.estate_people(heirs)
        own = _person(row)
        order = self.orders.get(layer, 1)
        relationship = row['relationship']
        gender = RELATIONSHIPS[relationship] if isinstance(relationship, str) and relationship in RELATIONSHIPS else None
        found = []
        for r in self.sources:
            if r is row:
                continue
            person = r['id']
            if counts.get(person, 0) - (1 if own == person else 0) > 0:
                continue
            if self.positions[person] >= order or self.orders.get(person, 4) <= order:
                continue
            if gender is not None and r['gender'] != gender:
                continue
            found.append(person)
        current = row.get('same_as')
        if current and current not in found:
            found.append(current)
        return found


def _link_candidates(case, rows, layer, heirs, row):
    """Person ids the later-estate row could be linked to: server-decided, current target always included."""
    if _is_referenced(case, rows, row):
        return []
    context = _link_context(case)
    found = [r['id'] for r in rows.values() if not r.get('same_as') and r is not row
             and _link_issue(case, rows, layer, heirs, r['id'], row['relationship'], skip=row,
                             context=context) is None]
    current = row.get('same_as')
    if current and current not in found:
        found.append(current)
    return found


def _link_names(case):
    """A linked row shows its person's name."""
    rows = _rows(case)
    for death in case['deaths']:
        for row in death['heirs']:
            if row.get('same_as'):
                row['name'] = rows[row['same_as']]['name']


def _decorate(case):
    index = _Index(case)
    for i, row in enumerate(case['heirs']):
        row['edit_options'] = _edit_options(case, index.rows, case['deceased'], case['heirs'], i,
                                            index.locked(row))
    for death in case['deaths']:
        death['gender'] = index.rows[death['heir_id']]['gender']
        death['heir_options'] = heir_options(case_rules(case), death, death['heirs'])
        for i, row in enumerate(death['heirs']):
            row['edit_options'] = _edit_options(case, index.rows, death, death['heirs'], i, index.locked(row))
            row['link_candidates'] = index.candidates(death['heir_id'], death['heirs'], row)
            if row.get('same_as'):
                row['name'] = index.rows[row['same_as']]['name']


def _placement(options):
    return {anchor: [{'relationship': o.relationship, 'link': o.link, 'blocked': o.blocked,
                      'gender': RELATIONSHIPS[o.relationship]} for o in found]
            for anchor, found in options.items()}


def _describe(case):
    """Add `persons` and the engine's `placement`, for the case and each death. `edges` is already set."""
    from calc.adapters import family_from_session
    case['persons'], case['placement'] = [], {}
    for death in case['deaths']:
        death['placement'] = {}
    deceased = case['deceased']
    try:
        # The estate amount plays no part here and must not make a stored case unreadable.
        family, _ = family_from_session({**case, 'deceased': {'estate': None}})
        case['persons'] = [{'id': p.id, 'gender': p.gender, 'name': p.name, 'relationship': p.relationship,
                            'status': p.status, 'death_order': p.death_order,
                            **({'number': p.number} if p.number is not None else {})} for p in family.persons]
        # An undecided school has no blocked relatives, as in `heir_options`.
        rules = case_rules(case)

        def serve(estate, gender):
            found = _placement(placement_options(family, rules or school_rule_set('hanbali'), estate=estate,
                                                 deceased_gender=gender))
            if rules is None:
                for entries in found.values():
                    for entry in entries:
                        entry['blocked'] = False
            return found

        case['placement'] = serve(1, deceased['gender'] if deceased else None)
        for death in case['deaths']:
            death['placement'] = serve(death['order'], None)
    except (ContractError, KeyError, ValueError):
        # A tampered case that the contract refuses still reads; it just offers no placements.
        case['persons'], case['placement'] = [], {}
        for death in case['deaths']:
            death['placement'] = {}


def _read_deaths(case, value, backfill=True):
    """Read forward only: every identity and death must refer to an earlier live row."""
    if not isinstance(value, list):
        return
    for item in sorted((d for d in value if isinstance(d, dict)),
                       key=lambda d: d.get('order') if type(d.get('order')) is int else 99):
        order = item.get('order')
        rows = _rows(case)
        target = item.get('heir_id')
        if (type(order) is not int or order != len(case['deaths']) + 2
                or not isinstance(target, str) or target not in rows
                or _person(rows[target]) != target
                or any(d['heir_id'] == target for d in case['deaths'])
                or len(case['deaths']) >= 2):
            continue
        dead = {d['heir_id'] for d in case['deaths']} | {target}
        heirs, people = [], set()
        raw = item.get('heirs', [])
        raw = raw if isinstance(raw, list) else []
        for original in raw:
            if len(heirs) >= MAX_HEIRS:
                break
            valid = _read_heirs([original])
            if not valid:
                continue
            row = valid[0]
            if row['id'] in rows or any(h['id'] == row['id'] for h in heirs):
                continue
            link = original.get('same_as')
            if link is not None:
                if (not isinstance(link, str) or link not in rows or _person(rows[link]) != link
                        or link in dead or rows[link]['gender'] != row['gender'] or link in people):
                    continue
                row['same_as'] = link
            people.add(_person(row))
            heirs.append(row)
        _number_layer(heirs, backfill)
        case['deaths'].append({'heir_id': target, 'order': len(case['deaths']) + 2,
                               'gender': rows[target]['gender'], 'heirs': heirs})


def _store_case(request, case):
    _link_names(case)
    return _save(request, _base=case)


def _order(case, first=None):
    deaths = case['deaths']
    if first in ('simultaneous', 'unknown'):
        raise FieldErrors({'death': first})
    if first is not None and (not isinstance(first, str)
                              or first not in {d['heir_id'] for d in deaths}):
        raise FieldErrors({'death': 'order_conflict'})
    if len(deaths) < 2:
        return
    a, b = deaths
    # An heir outlives the deceased whose layer contains that heir.
    a_after_b = any(_person(r) == a['heir_id'] for r in b['heirs'])
    b_after_a = any(_person(r) == b['heir_id'] for r in a['heirs'])
    if a_after_b and b_after_a:
        raise FieldErrors({'death': 'order_conflict'})
    implied = b['heir_id'] if a_after_b else a['heir_id'] if b_after_a else None
    if first is not None and (not isinstance(first, str) or first not in (a['heir_id'], b['heir_id'])
                              or implied is not None and first != implied):
        raise FieldErrors({'death': 'order_conflict'})
    chosen = implied or first
    if chosen is None:
        raise FieldErrors({'death': 'order_required'})
    deaths.sort(key=lambda d: d['heir_id'] != chosen)
    for i, death in enumerate(deaths, 2):
        death['order'] = i
    positions = {r['id']: i for i, (_, _, rows) in enumerate(_layers(case), 1) for r in rows}
    dead = {d['heir_id']: d['order'] for d in deaths}
    for _, _, rows in _layers(case):
        for row in rows:
            person = _person(row)
            if (row.get('same_as') and positions[person] >= positions[row['id']]
                    or dead.get(person, 4) <= positions[row['id']]):
                raise FieldErrors({'death': 'order_conflict'})


_UNSET = object()


def mark_deceased(request, heir_id, first=None, case_id=None, relatives=None, shared_father=None, empty=_UNSET, companions_given=False):
    """Add a person's death layer. Raises StaleCase, HeirNotFound or FieldErrors."""
    case = _live(request, case_id)
    if case is None:
        return None
    rows = _rows(case)
    if not isinstance(heir_id, str) or heir_id not in rows:
        raise HeirNotFound(case)
    person = _person(rows[heir_id])
    if any(d['heir_id'] == person for d in case['deaths']):
        raise FieldErrors({'death': 'already_deceased'})
    if len(case['deaths']) == 2:
        raise FieldErrors({'death': 'limit'})
    if empty is not _UNSET and empty is not True and empty is not False:
        raise FieldErrors({'empty': 'invalid'})
    empty = empty is True
    if empty and (companions_given or relatives is not None or shared_father is not None):
        raise FieldErrors({'relatives': 'invalid'})
    case['deaths'].append({'heir_id': person, 'order': len(case['deaths']) + 2,
                           'gender': rows[person]['gender'], 'heirs': []})
    if empty:
        _order(case, first)
        return _store_case(request, case)
    if (relatives is not None and not (isinstance(relatives, dict) and all(
            isinstance(k, str) and isinstance(v, str) for k, v in relatives.items()))
            or shared_father not in (None, 'yes', 'no')):
        raise FieldErrors({'relatives': 'invalid'})
    answers = relatives or {}
    errors = {}
    try:
        _order(case, first)
    except FieldErrors as error:
        errors.update(error.errors)
    proposed, questions = derive(case, rows[person], shared_father,
                                 unordered='death' in errors)
    offered = {q['id']: q for q in questions if q['kind'] == 'relative'}
    # A question returned while order was open may concern someone now known to
    # have died earlier. Validate that answer against the offered lineage choices,
    # then omit the person; resolving order must not require a second resend.
    valid_answers = offered
    if first is not None and len(case['deaths']) == 2:
        _, unordered_questions = derive(case, rows[person], shared_father, unordered=True)
        valid_answers = {q['id']: q for q in unordered_questions if q['kind'] == 'relative'}
    if any(key not in valid_answers or value not in valid_answers[key]['options']
           for key, value in answers.items()):
        errors['relatives'] = 'invalid'
    missing = [q for q in questions if (q['kind'] == 'shared_father' and shared_father is None)
               or (q['kind'] == 'relative' and q['id'] not in answers)]
    if missing:
        errors.setdefault('relatives', 'required')
    if errors:
        raise FieldErrors(errors, questions)
    for fields in proposed:
        try:
            _add_heir(case, fields, person, fields['same_as'])
        except FieldErrors:
            # An impossible derived relative must never refuse the death.
            continue
    for key, value in answers.items():
        if key in offered and value != 'none':
            try:
                _add_heir(case, {'relationship': value, 'same_as': key, 'name': None}, person, key)
            except FieldErrors:
                # The visitor's own answer is impossible (e.g. two mothers): refuse, store nothing.
                raise FieldErrors({'relatives': 'invalid'}, questions)
    return _store_case(request, case)


def _remove_rows(case, removed, old=None):
    """Promote surviving identities, then recursively prune deaths with no surviving row."""
    old = _rows(case) if old is None else old
    while True:
        before = {_person(r) for r in _rows(case).values()}
        for _, _, rows in _layers(case):
            rows[:] = [r for r in rows if r['id'] not in removed]
        remaining = _rows(case)
        groups = {}
        for row in remaining.values():
            groups.setdefault(_person(row), []).append(row)
        replacements = {}
        for person, group in groups.items():
            earliest = group[0]
            replacements[person] = earliest['id']
            earliest['name'] = old[person]['name']
            for row in group:
                row.pop('same_as', None)
                if row is not earliest:
                    row['same_as'] = earliest['id']
        if case.get('edges'):
            # An edge follows a promoted identity, and goes with a person who is gone.
            case['edges'] = [{**edge, 'from': replacements.get(edge['from'], edge['from']),
                              'to': replacements.get(edge['to'], edge['to'])}
                             for edge in case['edges']
                             if all(end not in before or end in replacements for end in (edge['from'], edge['to']))]
        if case.get('answers'):
            # An answer follows a promoted estate identity; one whose estate is lost goes in `_save`.
            case['answers'] = [{**a, 'person': replacements.get(a['person'], a['person'])}
                               for a in case['answers']]
        if case.get('offsets'):
            case['offsets'] = [{**o, 'person': replacements.get(o['person'], o['person'])} for o in case['offsets']]
        lost = [d for d in case['deaths'] if d['heir_id'] not in replacements]
        for d in case['deaths']:
            if d not in lost:
                d['heir_id'] = replacements[d['heir_id']]
        if not lost:
            break
        for d in lost:
            removed.update(r['id'] for r in d['heirs'])
            case['deaths'].remove(d)
    for i, d in enumerate(case['deaths'], 2):
        d['order'] = i


def unmark_deceased(request, heir_id, case_id=None):
    """Remove a death and prune its layer, promoting surviving identities. Raises StaleCase or HeirNotFound."""
    case = _live(request, case_id)
    if case is None:
        return None
    rows = _rows(case)
    person = _person(rows[heir_id]) if heir_id in rows else heir_id
    death = next((d for d in case['deaths'] if d['heir_id'] == person), None)
    if death is None:
        raise HeirNotFound(case)
    removed = {r['id'] for r in death['heirs']}
    old = _rows(case)
    case['deaths'].remove(death)
    _remove_rows(case, removed, old)
    return _store_case(request, case)


def add_heir(request, data, case_id, layer=None, same_as=None):
    """Add a row to a layer, optionally linking a person. Raises StaleCase, HeirNotFound or FieldErrors."""
    case = _live(request, case_id)
    if case is None:
        return None
    _add_heir(case, data, layer, same_as)
    return _store_case(request, case)


def _add_heir(case, data, layer=None, same_as=None):
    """Validate and insert one row in memory, for both manual and derived additions."""
    layer = data.get('layer', layer)
    link = data.get('same_as', same_as)
    selected = next((entry for entry in _layers(case) if entry[0] == layer), None)
    if selected is None:
        raise HeirNotFound(case)
    _, deceased, heirs = selected
    if deceased is None:
        raise FieldErrors({'case': 'deceased_required'})
    errors = {}
    try:
        fields = clean_heir(data)
    except FieldErrors as error:
        errors.update(error.errors)
    relationship = canonical(data.get('relationship'))
    if isinstance(relationship, str) and relationship in RELATIONSHIPS:
        issue = heir_rules.kinship_code(relationship, deceased['gender'], heir_rules.counts(heirs))
        if issue:
            errors['relationship'] = issue
    if len(heirs) >= MAX_HEIRS:
        errors['heirs'] = 'limit'
    rows = _rows(case)
    if link is not None:
        if not isinstance(link, str) or link not in rows:
            errors['same_as'] = 'not_alive'
        else:
            issue = _link_issue(case, rows, layer, heirs, link, relationship)
            if issue:
                errors['same_as'] = issue
            link = _person(rows[link])
    edge = None
    if 'anchor' in data:
        if 'placement' not in case:
            # The case was read without its placement, which an anchored add is checked against.
            _describe(case)
        edge = _anchor_edge(case, layer, data['anchor'], relationship, link, errors)
    if errors:
        raise FieldErrors(errors)
    row = {'id': uuid.uuid4().hex, **fields, 'gender': RELATIONSHIPS[relationship],
           'number': _next_number(_group(case, heirs), relationship)}
    if link is not None:
        row['same_as'] = link
    heirs.append(row)
    if edge is not None:
        kind, anchor, side = edge
        pair = {'from': anchor, 'to': row['id']} if side == 'from' else {'from': row['id'], 'to': anchor}
        case.setdefault('edges', []).append({'kind': kind, **pair})
    return row


def _anchor_edge(case, layer, anchor, relationship, link, errors):
    """Check a positioned add against the layer's placement. Returns (kind, anchor, side) or None."""
    if link is not None or not isinstance(anchor, str) or not isinstance(relationship, str):
        errors['anchor'] = 'not_allowed'
        return None
    if layer is None:
        placement = case.get('placement') or {}
    else:
        placement = next((d.get('placement') or {} for d in case['deaths'] if d['heir_id'] == layer), {})
    entry = next((e for e in placement.get(anchor, []) if e['relationship'] == relationship), None)
    if entry is None:
        errors['anchor'] = 'not_allowed'
        return None
    if anchor == 'root':
        return None
    from api.snapshots import write_version
    if write_version() == 1:
        errors['anchor'] = 'schema_unsupported'
        return None
    if entry['link'] == 'child':
        return 'parent_of', anchor, 'from'
    if entry['link'] == 'parent':
        return 'parent_of', anchor, 'to'
    return 'spouse_of', anchor, 'from'


def _edge_valid(kind, start, end):
    """Whether the placement table allows an edge between two relationships (start -> end)."""
    if kind == 'parent_of':
        return (('child', end) in ANCHORS.get(start, ())) or (('parent', start) in ANCHORS.get(end, ()))
    return ('spouse', end) in ANCHORS.get(start, ())


def _breaks_lineage(case, row, was_before, rel):
    """True when changing the row to `rel` would break a lineage edge that is valid today.

    Only edges to a relative in the row's own estate layer count, and only a pair the placement table
    allows now and not afterwards: data that is already mismatched can still be repaired.
    """
    person = _person(row)
    if was_before or row in case['heirs']:
        layer = list(case['heirs']) + list(case.get('died_before') or [])
    else:
        layer = next(rows for _, _, rows in _layers(case) if row in rows)
    relationships = {}
    for other in layer:
        relationships.setdefault(_person(other), other['relationship'])
    for edge in case.get('edges') or []:
        if person not in (edge['from'], edge['to']):
            continue
        other = edge['to'] if edge['from'] == person else edge['from']
        if other == person or other not in relationships:
            continue
        pair = lambda mine: ((mine, relationships[other]) if edge['from'] == person
                             else (relationships[other], mine))
        if (_edge_valid(edge['kind'], *pair(row['relationship']))
                and not _edge_valid(edge['kind'], *pair(rel))):
            return True
    return False


def update_heir(request, heir_id, data, case_id):
    """Edit a row in any layer and rename all its links. Raises StaleCase, HeirNotFound or FieldErrors."""
    case = _live(request, case_id)
    if case is None:
        return None
    rows = _rows(case)
    before = case.get('died_before') or []
    row = rows.get(heir_id) or next((p for p in before if p['id'] == heir_id), None)
    if row is None:
        raise HeirNotFound(case)
    was_before = heir_id not in rows
    status = data.get('status', 'died_before_or_with' if was_before else 'alive')
    if status not in ('alive', 'died_before_or_with'):
        raise FieldErrors({'status': 'invalid'})
    person = _person(row)
    locked = _is_locked(case, rows, row)
    moving_before = not was_before and status == 'died_before_or_with'
    returning = was_before and status == 'alive'
    if moving_before:
        from api.snapshots import write_version
        if write_version() == 1:
            raise FieldErrors({'status': 'schema_unsupported'})
        if locked:
            raise FieldErrors({'status': 'status_locked'})
        if row not in case['heirs']:
            raise FieldErrors({'status': 'first_estate_only'})
        if len(case.get('died_before') or []) >= MAX_HEIRS:
            raise FieldErrors({'heirs': 'limit'})
    if returning and len(case['heirs']) >= MAX_HEIRS:
        raise FieldErrors({'heirs': 'limit'})
    # Every field issue is reported together, as before this command took a status.
    errors = {}
    try:
        fields = clean_heir(data)
    except FieldErrors as error:
        errors.update(error.errors)
    rel = canonical(data.get('relationship'))
    if isinstance(rel, str) and rel in RELATIONSHIPS:
        if locked and RELATIONSHIPS[rel] != row['gender']:
            errors['relationship'] = 'gender_locked'
        elif returning or rel != row['relationship']:
            deceased, heirs = case['deceased'], case['heirs']
            if not was_before:
                _, deceased, heirs = next(e for e in _layers(case) if row in e[2])
            if deceased is None:
                errors['case'] = 'deceased_required'
            else:
                issue = heir_rules.kinship_code(
                    rel, deceased['gender'], heir_rules.counts(r for r in heirs if r is not row))
                if issue:
                    errors['relationship'] = issue
        if ('relationship' not in errors and rel != row['relationship']
                and _breaks_lineage(case, row, was_before, rel)):
            errors['relationship'] = 'lineage_locked'
    link_changes = False
    if 'same_as' in data:
        link = data['same_as']
        layer_entry = None if was_before else next(e for e in _layers(case) if row in e[2])
        if layer_entry is None or layer_entry[0] is None:
            errors['same_as'] = 'not_allowed'
        elif link is None:
            link_changes = 'same_as' in row
        elif _is_referenced(case, rows, row):
            errors['same_as'] = 'already_linked'
        else:
            issue = _link_issue(case, rows, layer_entry[0], layer_entry[2], link,
                                rel if isinstance(rel, str) and rel in RELATIONSHIPS else row['relationship'],
                                skip=row)
            if issue:
                errors['same_as'] = issue
            else:
                link = _person(rows[link])
                link_changes = link != row.get('same_as')
    if errors:
        raise FieldErrors(errors)
    if not link_changes:
        rows.get(person, row)['name'] = fields['name']
    elif data['same_as'] is None:
        row.pop('same_as')
        row['name'] = None
        if not ID_RE.fullmatch(row['id']):
            # A reopened snapshot names an alias `{person}~{order}`; as its own person it needs a valid id.
            row['id'] = uuid.uuid4().hex
    else:
        row['same_as'] = link
        row['name'] = None
    if rel != row['relationship']:
        # A number belongs to one relationship: the row takes the next free one in its new group.
        row.pop('number', None)
    row.update(relationship=rel, gender=RELATIONSHIPS[rel])
    if was_before:
        group = case['heirs'] + before
    else:
        _, _, layer_rows = next(e for e in _layers(case) if row in e[2])
        group = _group(case, layer_rows)
    if 'number' not in row or any(r is not row and r['relationship'] == rel and r.get('number') == row['number']
                                  for r in group):
        row['number'] = _next_number(group, rel, skip=row)
    if moving_before:
        case['heirs'].remove(row)
        row.pop('edit_options', None)
        case['died_before'] = before + [row]
    elif returning:
        before.remove(row)
        case['heirs'].append(row)
    return _store_case(request, case)


def remove_heir(request, heir_id, case_id):
    """Remove a row, promoting linked identities and pruning lost deaths. Raises StaleCase or HeirNotFound."""
    case = _live(request, case_id)
    if case is None:
        return None
    before = case.get('died_before', [])
    person = next((p for p in before if p['id'] == heir_id), None)
    if person:
        before.remove(person)
        case['edges'] = [e for e in case['edges'] if heir_id not in (e['from'], e['to'])]
    elif heir_id in _rows(case):
        _remove_rows(case, {heir_id})
    else:
        raise HeirNotFound(case)
    return _store_case(request, case)


def export_snapshot(case):
    """Only input fields cross the persistence boundary, including linked identities."""
    def row(value):
        return {key: value[key] for key in ('id', 'relationship', 'gender', 'name', 'same_as', 'number') if key in value}
    exported = {
        'madhab': case['madhab'],
        'deceased': {key: case['deceased'][key] for key in ('gender', 'estate')} if case['deceased'] else None,
        'heirs': [row(value) for value in case['heirs']],
        'deaths': [{'heir_id': death['heir_id'], 'order': death['order'], 'gender': death['gender'],
                    'heirs': [row(value) for value in death['heirs']]} for death in case['deaths']],
    }
    # A Country pin and lineage are exported only when there is some, so a case without them exports exactly as before.
    if case.get('country'):
        exported['country'] = {key: case['country'][key] for key in ('preset_id', 'preset_version')}
    if 'currency' in case and case['currency'] != LEGACY_CURRENCY:
        # None is implicit; a Case without the key (or SAR, explicit) is legacy and exports exactly as before.
        exported['currency'] = None if case['currency'] is None else {
            key: case['currency'][key] for key in ('code', 'explicit')}
    if case.get('answers'):
        exported['answers'] = [{key: answer[key] for key in ('question', 'person', 'value')} for answer in case['answers']]
    if case.get('offsets'):
        exported['offsets'] = [{key: offset[key] for key in ('kind', 'person', 'amount')} for offset in case['offsets']]
    if case.get('bequest_prompt_dismissed'):
        exported['bequest_prompt_dismissed'] = [
            {key: pin[key] for key in ('preset_id', 'preset_version')} for pin in case['bequest_prompt_dismissed']]
    if case.get('edges'):
        exported['edges'] = [{key: edge[key] for key in ('kind', 'from', 'to')} for edge in case['edges']]
    if case.get('died_before'):
        exported['died_before'] = [{key: person[key] for key in ('id', 'gender', 'name', 'relationship', 'number') if key in person}
                                   for person in case['died_before']]
    return exported


def clear_saved_link(request):
    request.session.pop(SAVED_LINK_KEY, None)


def get_saved_link(request, case_id):
    link = request.session.get(SAVED_LINK_KEY)
    if isinstance(link, dict) and link.get('case_id') == case_id and type(link.get('saved_id')) is int:
        return link['saved_id']
    return None


def get_saved_base_revision(request, case_id):
    if get_saved_link(request, case_id) is not None:
        return request.session[SAVED_LINK_KEY].get('base_revision', 1)
    return None


def set_saved_link(request, case_id, saved_id, base_revision, case_revision=None):
    request.session[SAVED_LINK_KEY] = {
        'case_id': case_id, 'saved_id': saved_id, 'base_revision': base_revision,
        'case_revision': case_revision}


def load_snapshot(request, snapshot):
    from api.snapshots import ensure_writable
    # Before start() replaces the session case: a refused snapshot leaves the session as it was.
    ensure_writable(snapshot)
    # Amounts finer than the snapshot's own currency would make a preview raise: refuse them, writing nothing.
    errors = _precision_errors(snapshot)
    if errors:
        raise FieldErrors(errors)
    start(request)
    if 'currency' not in snapshot:
        # A legacy snapshot is SAR, explicit: it must not take the implicit currency `start` wrote.
        started = request.session[SESSION_KEY]
        started.pop('currency', None)
        request.session[SESSION_KEY] = started
    return _save(request, **snapshot)
