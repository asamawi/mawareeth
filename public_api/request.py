"""The strict reader of a calculation request.

Nothing is dropped or repaired: an unknown key, a bad link or an answer about the wrong person is a typed error.
It reads the request into the shape `calc.adapters.family_from_session` turns into a Family, so the public and the
web calculations build it the same way. The bounds are checked here, before any engine work. A `detail` names the
place of an error and may repeat an unknown key the request sent; it never repeats the value of a name.
"""
from dataclasses import dataclass

from api import anonymous_case
from engine.contracts import ContractError, parse_basis
from engine.contracts.codes import FACT_QUESTIONS, GENDERS
from engine.contracts.family import EDGE_KINDS
from engine.contracts.values import ID_RE
from engine.kinship import RELATIONSHIP_GENDERS
from i18n import published_codes
from presentation.money import is_offered
from public_api.codes import RelationshipError, engine_code

MAX_HEIRS = 50  # Heir entries over every estate; the people who died before the Deceased have the same bound
MAX_DEATHS = 2
MAX_CHAIN = 6  # parent_of links in one line
DEFAULT_LOCALE = 'en'
# An amount is read with at most this many decimals; the estate currency's own are checked once it is known.
MAX_DECIMALS = 3
ROOT = 'root'
# Only names a preset version so that `parse_basis` can check the rest of a Basis that leaves it out.
_ANY_VERSION = '2000-01-01'


class RequestError(Exception):
    """A typed input error: `error` is a stable code."""

    def __init__(self, error, detail, candidates=None, status=400):
        super().__init__(error)
        self.error = error
        self.detail = detail
        self.candidates = candidates
        self.status = status


@dataclass(frozen=True)
class CalculationRequest:
    case: dict  # the family and the estate, as a web session case holds them
    basis: dict  # `preset_version` is None when the request leaves it out
    currency: object  # a currency code, or None for the default
    locale: str
    heir_count: int
    include_case_link: bool = True


def _object(value, path, required=(), optional=()):
    if not isinstance(value, dict):
        raise RequestError('invalid_request', f'{path} must be an object')
    extra = sorted(set(value) - set(required) - set(optional))
    if extra:
        # A lone surrogate cannot be encoded into the response.
        key = extra[0][:64].encode('utf-8', 'backslashreplace').decode('utf-8')
        raise RequestError('unknown_key', f'{path} has an unknown key: {key}')
    for key in required:
        if key not in value:
            raise RequestError('invalid_request', f'{path}.{key} is required')
    return value


def _array(value, path):
    if not isinstance(value, list):
        raise RequestError('invalid_request', f'{path} must be an array')
    return value


def _string(value, path):
    if not isinstance(value, str):
        raise RequestError('invalid_request', f'{path} must be a string')
    return value


def _new_id(value, path, taken):
    if not isinstance(value, str) or not ID_RE.fullmatch(value) or value == ROOT:
        raise RequestError('invalid_id', f'{path} must be 1 to 64 letters, digits, "_" or "-", and not "root"')
    if value in taken:
        raise RequestError('duplicate_id', f'{path} is already used')
    return value


def _relationship(value, path):
    term = _string(value, path)
    try:
        return engine_code(term)
    except RelationshipError as error:
        raise RequestError(error.error, f'{path} is not a relationship code', error.candidates) from None


def _name(value, path):
    try:
        return anonymous_case.clean_name(value)
    except anonymous_case.FieldErrors:
        raise RequestError('invalid_name', f'{path} is too long or holds control characters') from None


class _Ids:
    """Ids for the people the request leaves unnamed: none of them can be referred to."""

    def __init__(self, given):
        self.given, self.next = given, 0

    def new(self):
        self.next += 1
        while f'p{self.next}' in self.given:
            self.next += 1
        return f'p{self.next}'


def _bounded(family):
    """The lists of people, after their bounds; `(heirs, deaths, died_before, heir count)`."""
    heirs = _array(family['heirs'], 'family.heirs')
    deaths = _array(family.get('deaths', []), 'family.deaths')
    died_before = _array(family.get('died_before', []), 'family.died_before')
    if len(deaths) > MAX_DEATHS:
        raise RequestError('too_many_deaths', f'at most {MAX_DEATHS} later deaths')
    count = len(heirs)
    for i, death in enumerate(deaths):
        path = f'family.deaths[{i}]'
        _object(death, path, ('person', 'heirs'))
        count += len(_array(death['heirs'], f'{path}.heirs'))
    if count > MAX_HEIRS:
        raise RequestError('too_many_heirs', f'at most {MAX_HEIRS} heirs over every estate')
    if len(died_before) > MAX_HEIRS:
        raise RequestError('too_many_heirs', f'at most {MAX_HEIRS} people in family.died_before')
    return heirs, deaths, died_before, count


def _given_ids(rows):
    return {row['id'] for row in rows if isinstance(row, dict) and isinstance(row.get('id'), str)}


def _people(heirs, deaths, died_before):
    """The rows of every estate and of the people who died before, and `{given id: its first row}`."""
    ids = _Ids(_given_ids(died_before + heirs + [row for d in deaths for row in d['heirs']]))
    given, dead_before, before_rows = {}, set(), []

    for i, item in enumerate(died_before):
        path = f'family.died_before[{i}]'
        _object(item, path, ('relationship',), ('id', 'name'))
        relationship = _relationship(item['relationship'], f'{path}.relationship')
        row = {'id': _new_id(item['id'], f'{path}.id', given) if 'id' in item else ids.new(),
               'relationship': relationship, 'gender': RELATIONSHIP_GENDERS[relationship],
               'name': _name(item.get('name'), f'{path}.name')}
        if 'id' in item:
            given[row['id']] = row
            dead_before.add(row['id'])
        before_rows.append(row)

    def layer(items, path, order, deceased):
        rows, here = [], set()
        for i, item in enumerate(items):
            where = f'{path}[{i}]'
            _object(item, where, ('relationship',), ('id', 'name'))
            relationship = _relationship(item['relationship'], f'{where}.relationship')
            gender = RELATIONSHIP_GENDERS[relationship]
            name = _name(item.get('name'), f'{where}.name')
            known = None
            if 'id' in item:
                pid = item['id']
                if isinstance(pid, str) and pid in given:
                    if pid in here:
                        raise RequestError('duplicate_id', f'{where}.id is already in this estate')
                    if pid in dead_before or pid in deceased:
                        raise RequestError('person_not_alive', f'{where}.id had died before this estate')
                    if order == 1:
                        raise RequestError('duplicate_id', f'{where}.id is already used')
                    known = given[pid]
                    if known['gender'] != gender:
                        raise RequestError('gender_mismatch', f'{where}.relationship does not fit that person')
                else:
                    _new_id(pid, f'{where}.id', given)
            else:
                pid = ids.new()
            here.add(pid)
            row = {'id': pid, 'relationship': relationship, 'gender': gender, 'name': name}
            if known is not None:
                # The same person again: the row is an alias of the first one, which carries the name.
                row.update(id=f'{pid}~{order}', same_as=pid)
                if name is not None:
                    if known['name'] not in (None, name):
                        raise RequestError('conflicting_name', f'{where}.name differs for the same person')
                    known['name'] = name
            elif 'id' in item:
                given[pid] = row
            rows.append(row)
        if not rows:
            raise RequestError('no_heirs', f'{path} needs at least one heir')
        return rows

    first = layer(heirs, 'family.heirs', 1, set())
    later, deceased = [], set()
    for i, death in enumerate(deaths):
        path = f'family.deaths[{i}]'
        person = _string(death['person'], f'{path}.person')
        if person in dead_before or person in deceased:
            raise RequestError('person_not_alive', f'{path}.person had already died')
        if person not in given:
            raise RequestError('unknown_person', f'{path}.person is not an heir of an earlier estate')
        deceased.add(person)
        order = i + 2
        later.append({'heir_id': person, 'order': order, 'gender': given[person]['gender'],
                      'heirs': layer(death['heirs'], f'{path}.heirs', order, deceased)})
    return first, later, before_rows, given


def _longest_chain(edges):
    """The most parent_of links in one line, or None when the links make a cycle."""
    children = {}
    for edge in edges:
        if edge['kind'] == 'parent_of':
            children.setdefault(edge['from'], []).append(edge['to'])
    depth, open_ = {}, set()

    def walk(person):
        if person in depth:
            return depth[person]
        if person in open_:
            return None
        open_.add(person)
        longest = 0
        for child in children.get(person, ()):
            below = walk(child)
            if below is None:
                return None
            longest = max(longest, below + 1)
        open_.discard(person)
        depth[person] = longest
        return longest

    found = [walk(person) for person in children]
    return None if None in found else max(found, default=0)


def _links(value, first, later, before_rows, given, deceased_gender):
    """The lineage edges. A link must be one the web app could record in one of the estates."""
    edges, seen, parents = [], set(), set()
    for i, item in enumerate(_array(value, 'family.links')):
        path = f'family.links[{i}]'
        _object(item, path, ('kind', 'from', 'to'))
        kind, start, end = (_string(item[key], f'{path}.{key}') for key in ('kind', 'from', 'to'))
        if kind not in EDGE_KINDS:
            raise RequestError('invalid_link', f'{path}.kind must be parent_of or spouse_of', list(EDGE_KINDS))
        if any(end_ != ROOT and end_ not in given for end_ in (start, end)):
            raise RequestError('unknown_person', f'{path} names an id that is not in the family')
        # A marriage is the same link whichever end it is sent from.
        link = (kind, frozenset((start, end))) if kind == 'spouse_of' else (kind, start, end)
        if start == end or link in seen:
            raise RequestError('invalid_link', f'{path} repeats a link or joins a person to themself')
        seen.add(link)
        if kind == 'parent_of':
            parent = (end, deceased_gender if start == ROOT else given[start]['gender'])
            if parent in parents:
                raise RequestError('invalid_link', f'{path} gives a person a second father or mother')
            parents.add(parent)
        edges.append({'kind': kind, 'from': start, 'to': end})

    chain = _longest_chain(edges)
    if chain is None:
        raise RequestError('graph_cycle', 'family.links makes a person their own ancestor')
    if chain > MAX_CHAIN:
        raise RequestError('graph_too_deep', f'at most {MAX_CHAIN} parent links in one line')

    # What each person is to the deceased of each estate.
    estates = [{ROOT: ROOT, **{row.get('same_as', row['id']): row['relationship'] for row in first + before_rows}}]
    estates += [{death['heir_id']: ROOT,
                 **{row.get('same_as', row['id']): row['relationship'] for row in death['heirs']}} for death in later]
    for i, edge in enumerate(edges):
        ends = (edge['from'], edge['to'])
        pairs = (ends, ends[::-1]) if edge['kind'] == 'spouse_of' else (ends,)
        if not any(anonymous_case._edge_valid(edge['kind'], estate[a], estate[b])
                   for estate in estates for a, b in pairs if a in estate and b in estate):
            raise RequestError('invalid_link', f'family.links[{i}] does not fit these relationships')
    return edges


def _answers(value, case, given):
    answers, seen = [], set()
    for i, item in enumerate(_array(value, 'family.answers')):
        path = f'family.answers[{i}]'
        _object(item, path, ('question', 'value'), ('person',))
        question, person, answer = item['question'], item.get('person'), item['value']
        if not isinstance(question, str) or question not in FACT_QUESTIONS:
            raise RequestError('invalid_answer', f'{path}.question is not a question', list(FACT_QUESTIONS))
        if person is not None and (not isinstance(person, str) or person not in given):
            raise RequestError('unknown_person', f'{path}.person is not in the family')
        if person not in anonymous_case._answer_orders(case, question):
            raise RequestError('invalid_answer', f'{path}.person is not someone this question is about')
        if not anonymous_case._valid_answer_value(question, answer):
            raise RequestError('invalid_answer', f'{path}.value is not one of the options')
        if (question, person) in seen:
            raise RequestError('duplicate_answer', f'{path} answers the same question again')
        seen.add((question, person))
        answers.append({'question': question, 'person': person, 'value': answer})
    return answers


def _offsets(family, people, given):
    """The gifts and voluntary bequests, about a first-estate heir or a person who died before."""
    offsets, seen = [], set()
    for kind, key in (('gift', 'gifts'), ('bequest', 'bequests')):
        for i, item in enumerate(_array(family.get(key, []), f'family.{key}')):
            path = f'family.{key}[{i}]'
            _object(item, path, ('person', 'amount'))
            person = _string(item['person'], f'{path}.person')
            if person not in given:
                raise RequestError('unknown_person', f'{path}.person is not in the family')
            if person not in people:
                raise RequestError('invalid_offset', f'{path}.person is not an heir or one who died before')
            if (kind, person) in seen:
                raise RequestError('invalid_offset', f'{path} names the same person again')
            seen.add((kind, person))
            try:
                amount = anonymous_case.clean_offset_amount(item['amount'], MAX_DECIMALS)
            except anonymous_case.FieldErrors:
                raise RequestError('invalid_amount', f'{path}.amount is not an amount string') from None
            offsets.append({'kind': kind, 'person': person, 'amount': amount})
    return offsets


def _estate(value):
    """`(amount string or None, currency code or None)`."""
    _object(value, 'estate', (), ('amount', 'currency'))
    amount = currency = None
    if 'amount' in value:
        try:
            amount = anonymous_case.clean_estate(value['amount'], MAX_DECIMALS)
        except anonymous_case.FieldErrors:
            amount = None
        if amount is None:
            raise RequestError('invalid_amount', 'estate.amount must be a positive amount string')
    if 'currency' in value:
        currency = value['currency']
        if not is_offered(currency):
            raise RequestError('unsupported_currency', 'estate.currency is not an offered currency')
    return amount, currency


def _basis(value):
    if isinstance(value, dict) and value.get('kind') == 'country' and 'preset_version' not in value:
        checked, omitted = {**value, 'preset_version': _ANY_VERSION}, True
    else:
        checked, omitted = value, False
    try:
        parse_basis(checked)
    except ContractError:
        raise RequestError('invalid_basis', 'basis must be compare, a school or a country preset') from None
    return {**value, 'preset_version': None} if omitted else dict(value)


def parse_request(data):
    """The CalculationRequest of a decoded JSON body, or a RequestError."""
    _object(data, 'request', ('family', 'basis'), ('estate', 'locale', 'include_case_link'))
    family = _object(data['family'], 'family', ('deceased', 'heirs'),
                     ('deaths', 'died_before', 'links', 'answers', 'gifts', 'bequests'))
    heirs, deaths, died_before, count = _bounded(family)

    deceased = _object(family['deceased'], 'family.deceased', ('gender',))
    if not isinstance(deceased['gender'], str) or deceased['gender'] not in GENDERS:
        raise RequestError('invalid_request', 'family.deceased.gender must be male or female', list(GENDERS))
    locale = data.get('locale', DEFAULT_LOCALE)
    if not isinstance(locale, str) or locale not in published_codes():
        raise RequestError('unsupported_locale', 'locale is not a live Locale', published_codes())
    include_case_link = data.get('include_case_link', True)
    if not isinstance(include_case_link, bool):
        raise RequestError('invalid_request', 'include_case_link must be true or false')
    basis = _basis(data['basis'])
    amount, currency = _estate(data.get('estate', {}))

    first, later, before_rows, given = _people(heirs, deaths, died_before)
    case = {
        'madhab': basis['school'] if basis['kind'] == 'school' else None,
        'deceased': {'gender': deceased['gender'], 'estate': amount},
        'heirs': first,
        'deaths': later,
        'died_before': before_rows,
        'edges': _links(family.get('links', []), first, later, before_rows, given, deceased['gender']),
    }
    case['answers'] = _answers(family.get('answers', []), case, given)
    case['offsets'] = _offsets(family, {row['id'] for row in first + before_rows}, given)
    return CalculationRequest(case, basis, currency, locale, count, include_case_link)
