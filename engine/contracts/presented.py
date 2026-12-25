"""PresentedResult v7. Nested values retain the wire shape; readers validate every key.

This contract contains display strings, never calculation or localization policy.
"""
from copy import deepcopy
from dataclasses import dataclass
from fractions import Fraction

from . import codes
from .basis import dump_basis, parse_basis
from .result import _param
from .values import (CURRENCY_RE, LANG_RE, array, boolean, check_version, code, fail, fraction,
                     ident, integer, nullable, obj, obj_optional, pattern, snake, string, unique)

TABLE_COLUMNS = ('base', 'awl', 'radd', 'remainder', 'radd_calc', 'radd_union', 'correction')


@dataclass(frozen=True)
class PresentedResult:
    version: int
    locale: str
    direction: str
    basis: object
    state: str
    comparison_outcome: object
    school_line: object
    rows: tuple
    rounding: object
    unallocated: object
    comparison: object
    evidence: tuple
    refusals: tuple
    notices: tuple
    table: object
    bequest: object


def _text(v, p, direction='ltr', empty=False):
    obj(v, p, ('text', 'dir'))
    string(v['text'], p + '.text', not empty)
    code(v['dir'], p + '.dir', (direction,))


def _fraction(v, p):
    obj(v, p, ('fraction', 'text', 'dir'))
    fraction(v['fraction'], p + '.fraction')
    _text({k: v[k] for k in ('text', 'dir')}, p)


def _money(v, p, signed=False):
    if v is None:
        return
    obj(v, p, ('amount_minor', 'currency', 'text', 'dir'))
    integer(v['amount_minor'], p + '.amount_minor', None if signed else 0)
    pattern(v['currency'], p + '.currency', CURRENCY_RE, 'a currency code')
    _text({k: v[k] for k in ('text', 'dir')}, p, 'auto')


def _label(v, p, vocabulary):
    obj(v, p, ('code', 'text'))
    code(v['code'], p + '.code', vocabulary)
    string(v['text'], p + '.text', True)


def _segment(v, p, arabic=False):
    obj(v, p, ('text', 'lang', 'dir'))
    string(v['text'], p + '.text', True)
    lang = pattern(v['lang'], p + '.lang', LANG_RE, 'a language tag')
    direction = code(v['dir'], p + '.dir', ('ltr', 'rtl'))
    if arabic and (lang != 'ar' or direction != 'rtl'):
        fail(p, 'the original relationship is Arabic and right-to-left')


def _refusal(v, p, school=False):
    obj(v, p, ('school', 'reason', 'text') if school else ('reason', 'text'))
    if school:
        nullable(code, v['school'], p + '.school', codes.SCHOOLS)
    code(v['reason'], p + '.reason', codes.REFUSAL_REASONS)
    string(v['text'], p + '.text', True)


def _comparison(v, p):
    if v is None:
        return
    obj(v, p, ('schools', 'differing_persons'))
    schools = array(v['schools'], p + '.schools')
    for i, s in enumerate(schools):
        q = f'{p}.schools[{i}]'
        obj(s, q, ('school', 'label', 'status', 'refusal', 'shares'))
        code(s['school'], q + '.school', codes.SUNNI_SCHOOLS)
        string(s['label'], q + '.label', True)
        code(s['status'], q + '.status', ('calculated', 'refused'))
        shares = array(s['shares'], q + '.shares')
        for j, share in enumerate(shares):
            r = f'{q}.shares[{j}]'
            obj(share, r, ('person', 'blocked', 'share'))
            ident(share['person'], r + '.person')
            boolean(share['blocked'], r + '.blocked')
            _fraction(share['share'], r + '.share')
        unique([s['person'] for s in shares], q + '.shares', 'person')
        if s['status'] == 'refused':
            if s['refusal'] is None or shares:
                fail(q, 'a refused School names its refusal and has no shares')
            _refusal(s['refusal'], q + '.refusal')
        elif s['refusal'] is not None:
            fail(q, 'a calculated School has no refusal')
    if [s['school'] for s in schools] != list(codes.SUNNI_SCHOOLS):
        fail(p, 'comparison lists the four Sunni Schools in order')
    differing = array(v['differing_persons'], p + '.differing_persons')
    for person in differing:
        ident(person, p + '.differing_persons')
    unique(differing, p + '.differing_persons', 'person')
    calculated = [s for s in schools if s['status'] == 'calculated']
    if not calculated or (not differing and len(calculated) == len(schools)):
        fail(p, 'a comparison needs a difference or a partial refusal')


def _number(v, p):
    """A numeric leaf of the scholars' table: its exact value, its Babel text, left-to-right."""
    obj(v, p, ('value', 'text', 'dir'))
    if isinstance(v['value'], dict):
        fraction(v['value'], p + '.value')
    else:
        integer(v['value'], p + '.value', 0)
    _text({k: v[k] for k in ('text', 'dir')}, p)


def _single_table(v, p):
    obj(v, p, ('columns', 'rows'))
    columns = array(v['columns'], p + '.columns')
    for i, column in enumerate(columns):
        q = f'{p}.columns[{i}]'
        obj(column, q, ('code', 'label', 'total'))
        code(column['code'], q + '.code', TABLE_COLUMNS)
        string(column['label'], q + '.label', True)
        _number(column['total'], q + '.total')
    rows = array(v['rows'], p + '.rows')
    for i, row in enumerate(rows):
        q = f'{p}.rows[{i}]'
        obj(row, q, ('heir', 'blocked', 'group_span', 'prescribed', 'cells'))
        ident(row['heir'], q + '.heir')
        boolean(row['blocked'], q + '.blocked')
        integer(row['group_span'], q + '.group_span', 0)
        nullable(_number, row['prescribed'], q + '.prescribed')
        cells = array(row['cells'], q + '.cells')
        if len(cells) != len(columns):
            fail(q, 'a row has one cell per column')
        for j, cell in enumerate(cells):
            obj(cell, f'{q}.cells[{j}]', ('value', 'span'))
            nullable(_number, cell['value'], f'{q}.cells[{j}].value')
            integer(cell['span'], f'{q}.cells[{j}].span', 0)
    unique([r['heir'] for r in rows], p + '.rows', 'heir')


def _table(v, p):
    if v is None:
        return
    if isinstance(v, dict) and 'layers' in v:
        obj(v, p, ('layers', 'rows', 'unallocated'))
        boolean(v['unallocated'], p + '.unallocated')
        for i, row in enumerate(array(v['rows'], p + '.rows')):
            obj(row, f'{p}.rows[{i}]', ('heir',))
            ident(row['heir'], f'{p}.rows[{i}].heir')
        for i, layer in enumerate(array(v['layers'], p + '.layers')):
            q = f'{p}.layers[{i}]'
            obj(layer, q, ('order', 'heir', 'table', 'p', 'base', 'gcd', 'old_multiplier', 'new_multiplier',
                           'relation', 'jamia', 'parts', 'unallocated', 'unallocated_cells'))
            integer(layer['order'], q + '.order', 1, 3)
            nullable(ident, layer['heir'], q + '.heir')
            _single_table(layer['table'], q + '.table')
            for key in ('p', 'gcd'):
                nullable(_number, layer[key], f'{q}.{key}')
            for key in ('base', 'old_multiplier', 'new_multiplier', 'jamia', 'unallocated'):
                _number(layer[key], f'{q}.{key}')
            nullable(code, layer['relation'], q + '.relation', ('no_share', 'tamathul', 'tawafuq', 'tabayun'))
            for j, part in enumerate(array(layer['parts'], q + '.parts')):
                obj(part, f'{q}.parts[{j}]', ('heir', 'value'))
                ident(part['heir'], f'{q}.parts[{j}].heir')
                _number(part['value'], f'{q}.parts[{j}].value')
            for j, cell in enumerate(array(layer['unallocated_cells'], q + '.unallocated_cells')):
                _number(cell, f'{q}.unallocated_cells[{j}]')
    else:
        _single_table(v, p)


def _group(v, p, rule):
    """A shared fixed entitlement: the group's fraction, its count and the exact per-person share."""
    obj(v, p, ('count', 'fraction', 'share', 'text'))
    count = integer(v['count'], p + '.count', 2)
    _fraction(v['fraction'], p + '.fraction')
    _fraction(v['share'], p + '.share')
    string(v['text'], p + '.text', True)
    whole, each = fraction(v['fraction']['fraction'], p + '.fraction'), fraction(v['share']['fraction'], p + '.share')
    if each * count != whole:
        fail(p, 'the share times the count must equal the fraction')
    if rule not in ('fixed', 'fixed_and_residuary'):
        fail(p, 'only a fixed share can be shared in a group')


def _sources(v, p, empty=False):
    """The cited sources of a Country heir: a statute or a default-School gap, each with its text."""
    entries = array(v, p)
    if not entries and not empty:
        fail(p, 'a Country heir has at least one source')
    for i, source in enumerate(entries):
        q = f'{p}[{i}]'
        obj(source, q, ('key', 'kind', 'text', 'context'))
        kind = code(source['kind'], q + '.kind', ('statute', 'gap'))
        nullable(code, source['key'], q + '.key', codes.CITATION_KEYS)
        if source['key'] is None and kind != 'gap':
            fail(q + '.key', 'only a gap source may have no rule key')
        string(source['text'], q + '.text', True)
        nullable(string, source['context'], q + '.context', True)
        if source['context'] is not None and kind != 'gap':
            fail(q + '.context', 'only a gap source has context')


BEQUEST_STEPS = ('eligibility', 'excluded_heirs', 'already_inherited', 'hypothetical_share', 'cap', 'offset', 'split', 'reduction', 'remainder')
BEQUEST_METHODS = ('two_pass', 'two_phase')


def _bequest(v, p, rows, evidence):
    """The separate Obligatory bequest block of a Country answer: its group total, beneficiaries, remainder and steps.

    `voluntary` is there only when voluntary bequests exceed the obligatory part; `share` never includes it."""
    if not rows:
        fail(p, 'a bequest block needs the rows it summarises')
    obj_optional(v, p, ('label', 'share', 'amount', 'beneficiaries', 'method', 'sources', 'remainder', 'steps'),
                 ('voluntary',))
    string(v['label'], p + '.label', True)
    _fraction(v['share'], p + '.share')
    _money(v['amount'], p + '.amount')
    beneficiaries = array(v['beneficiaries'], p + '.beneficiaries')
    for i, person in enumerate(beneficiaries):
        ident(person, f'{p}.beneficiaries[{i}]')
    unique(beneficiaries, p + '.beneficiaries', 'person')
    _label(v['method'], p + '.method', BEQUEST_METHODS)
    _sources(v['sources'], p + '.sources', True)
    remainder = v['remainder']
    obj(remainder, p + '.remainder', ('share', 'amount', 'text'))
    _fraction(remainder['share'], p + '.remainder.share')
    _money(remainder['amount'], p + '.remainder.amount')
    string(remainder['text'], p + '.remainder.text', True)
    steps = array(v['steps'], p + '.steps')
    if not steps:
        fail(p + '.steps', 'a bequest block explains its steps')
    for i, step in enumerate(steps):
        q = f'{p}.steps[{i}]'
        obj(step, q, ('key', 'text', 'persons', 'sources'))
        code(step['key'], q + '.key', BEQUEST_STEPS)
        string(step['text'], q + '.text', True)
        for j, person in enumerate(array(step['persons'], q + '.persons')):
            ident(person, f'{q}.persons[{j}]')
        _sources(step['sources'], q + '.sources')
    share = total = fraction(v['share']['fraction'], p + '.share')
    if 'voluntary' in v:
        extra, q = v['voluntary'], p + '.voluntary'
        obj(extra, q, ('label', 'share', 'amount'))
        string(extra['label'], q + '.label', True)
        _fraction(extra['share'], q + '.share')
        _money(extra['amount'], q + '.amount')
        above = fraction(extra['share']['fraction'], q + '.share')
        if above <= 0:
            fail(q + '.share', 'a voluntary part is listed only when it is positive')
        if (extra['amount'] is None) != (v['amount'] is None):
            fail(q + '.amount', 'the voluntary amount is present exactly when the obligatory one is')
        total += above
    if beneficiaries != [r['person'] for r in rows if r['kind'] == 'bequest']:
        fail(p + '.beneficiaries', 'the beneficiaries are exactly the bequest rows, in row order')
    if len(evidence) == 1 and total != sum(
            (fraction(r['share']['fraction'], p) for r in rows if r['kind'] == 'bequest'), Fraction(0)):
        fail(p + '.share', 'the bequest shares are the sum of the beneficiaries\' shares')
    if fraction(remainder['share']['fraction'], p + '.remainder.share') != 1 - total:
        fail(p + '.remainder.share', 'the remainder is one minus the bequest shares')
    if (v['amount'] is None) != (remainder['amount'] is None) or (v['amount'] is None) != (rows[0]['amount'] is None):
        fail(p + '.amount', 'the bequest and remainder amounts are both present exactly when the rows have amounts')
    for where, listed in [(p + '.sources', v['sources'])] + [(f'{p}.steps[{i}].sources', st['sources']) for i, st in enumerate(steps)]:
        for source in listed:
            if source['kind'] != 'statute' or not str(source['key']).startswith('bequest_'):
                fail(where, 'a bequest source is a statute citation of a bequest rule')
    if share > 0 and not v['sources']:
        fail(p + '.sources', 'a bequest cites its sources')


def _evidence(v, p):
    obj(v, p, ('order', 'deceased', 'inherited', 'heirs', 'school_rules', 'steps', 'unallocated'))
    integer(v['order'], p + '.order', 1, 3)
    nullable(ident, v['deceased'], p + '.deceased')
    nullable(_fraction, v['inherited'], p + '.inherited')
    nullable(_fraction, v['unallocated'], p + '.unallocated')
    heirs = array(v['heirs'], p + '.heirs')
    for i, h in enumerate(heirs):
        q = f'{p}.heirs[{i}]'
        obj(h, q, ('person', 'stage', 'rule', 'condition', 'blocked_by', 'school_rule', 'option', 'verses', 'group', 'sources'))
        ident(h['person'], q + '.person')
        if h['stage'] is not None:
            obj(h['stage'], q + '.stage', ('step', 'base'))
            code(h['stage']['step'], q + '.stage.step', codes.PROOF_STEPS)
            integer(h['stage']['base'], q + '.stage.base', 1)
        for key, vocabulary in (('rule', codes.PROOF_RULES), ('condition', codes.PROOF_CONDITIONS),
                                ('blocked_by', codes.BLOCKED_BY), ('school_rule', codes.SCHOOL_RULES),
                                ('option', codes.PROOF_OPTIONS)):
            if key == 'rule':
                _label(h[key], q + '.' + key, vocabulary)
            else:
                nullable(_label, h[key], q + '.' + key, vocabulary)
        if h['group'] is not None:
            _group(h['group'], q + '.group', h['rule']['code'])
        nullable(_sources, h['sources'], q + '.sources')
        for j, verse in enumerate(array(h['verses'], q + '.verses')):
            _label(verse, f'{q}.verses[{j}]', ('quran_4_11', 'quran_4_12', 'quran_4_176'))
    unique([h['person'] for h in heirs], p + '.heirs', 'person')
    for i, rule in enumerate(array(v['school_rules'], p + '.school_rules')):
        _label(rule, f'{p}.school_rules[{i}]', codes.SCHOOL_RULES)
    for i, step in enumerate(array(v['steps'], p + '.steps')):
        q = f'{p}.steps[{i}]'
        obj(step, q, ('step', 'text', 'params'))
        code(step['step'], q + '.step', codes.PROOF_STEPS)
        string(step['text'], q + '.text', True)
        if not isinstance(step['params'], dict):
            fail(q + '.params', 'must be an object')
        for name, param in step['params'].items():
            snake(name, q + '.params')
            _param(param, q + '.params.' + name)


def parse_presented_result(data):
    check_version(data, 'version', 'presented_result')
    p = 'presented_result'
    obj(data, p, tuple(PresentedResult.__dataclass_fields__))
    pattern(data['locale'], p + '.locale', LANG_RE, 'a locale tag')
    code(data['direction'], p + '.direction', ('ltr', 'rtl'))
    basis = parse_basis(data['basis'])
    state = code(data['state'], p + '.state', ('answer', 'selection_required', 'refused'))
    outcome = nullable(code, data['comparison_outcome'], p + '.comparison_outcome', codes.COMPARISON_OUTCOMES)
    if data['school_line'] is not None:
        _label(data['school_line'], p + '.school_line', ('same_in_all_schools', 'school', 'country'))
    rows = array(data['rows'], p + '.rows')
    for i, row in enumerate(rows):
        q = f'{p}.rows[{i}]'
        obj(row, q, ('person', 'name', 'relationship', 'kind', 'blocked', 'share', 'percent', 'kirat', 'amount'))
        ident(row['person'], q + '.person')
        nullable(_text, row['name'], q + '.name', 'auto', True)
        obj(row['relationship'], q + '.relationship', ('translated', 'original'))
        _segment(row['relationship']['translated'], q + '.relationship.translated')
        _segment(row['relationship']['original'], q + '.relationship.original', True)
        code(row['kind'], q + '.kind', codes.ALLOCATION_KINDS)
        boolean(row['blocked'], q + '.blocked')
        _fraction(row['share'], q + '.share')
        if row['blocked'] != (fraction(row['share']['fraction'], q + '.share') == 0):
            fail(q, 'blocked means a zero final share')
        _text(row['percent'], q + '.percent')
        _text(row['kirat'], q + '.kirat')
        _money(row['amount'], q + '.amount')
    unique([r['person'] for r in rows], p + '.rows', 'person')
    _money(data['rounding'], p + '.rounding', True)
    if data['rounding'] is not None and data['rounding']['amount_minor'] == 0:
        fail(p + '.rounding', 'rounding is emitted only when nonzero')
    if data['unallocated'] is not None:
        u = data['unallocated']
        obj(u, p + '.unallocated', ('fraction', 'text', 'dir', 'amount'))
        _fraction({k: u[k] for k in ('fraction', 'text', 'dir')}, p + '.unallocated')
        _money(u['amount'], p + '.unallocated.amount')
    _comparison(data['comparison'], p + '.comparison')
    evidence = array(data['evidence'], p + '.evidence')
    for i, entry in enumerate(evidence):
        _evidence(entry, f'{p}.evidence[{i}]')
    for i, entry in enumerate(evidence):
        for j, heir in enumerate(entry['heirs']):
            if (heir['sources'] is not None) != (basis.kind == 'country'):
                fail(f'{p}.evidence[{i}].heirs[{j}].sources', 'only a Country answer has sources, and it has them on every heir')
    orders = [e['order'] for e in evidence]
    if orders != list(range(1, len(orders) + 1)):
        fail(p + '.evidence', 'estates must be in death order')
    refusals = array(data['refusals'], p + '.refusals')
    for i, refusal in enumerate(refusals):
        _refusal(refusal, f'{p}.refusals[{i}]', True)
    unique([r['reason'] for r in refusals], p + '.refusals', 'reason')
    notices = array(data['notices'], p + '.notices')
    for i, notice in enumerate(notices):
        q = f'{p}.notices[{i}]'
        obj(notice, q, ('code', 'text'))
        code(notice['code'], q + '.code', ('disclaimer', 'country_notice', 'citation', 'civil_law',
                                         'obligatory_bequest_prompt', 'locale_beta', 'country_beta'))
        nullable(string, notice['text'], q + '.text', True)
    unique([n['code'] for n in notices], p + '.notices', 'notice')
    _table(data['table'], p + '.table')
    if data['bequest'] is None and any(r['kind'] == 'bequest' for r in rows):
        fail(p + '.bequest', 'bequest rows come with their bequest block')
    if data['bequest'] is not None:
        if basis.kind != 'country' or state != 'answer':
            fail(p + '.bequest', 'only a Country answer has a bequest block')
        _bequest(data['bequest'], p + '.bequest', rows, evidence)
    if state != 'answer' and data['table'] is not None:
        fail(p, 'only an answer has a table')
    if state == 'refused':
        if rows or data['comparison'] is not None or data['school_line'] is not None or evidence:
            fail(p, 'a refused answer has no rows, comparison, school line or evidence')
        if not refusals or data['rounding'] is not None or data['unallocated'] is not None:
            fail(p, 'a refused answer names its refusal and has no amounts')
    elif state == 'selection_required':
        if outcome != 'difference' or rows or data['comparison'] is None or evidence or data['school_line'] is not None:
            fail(p, 'selection requires a comparison difference and no answer or evidence')
        if data['rounding'] is not None or data['unallocated'] is not None:
            fail(p, 'selection has no amounts')
    elif not rows or data['school_line'] is None or data['comparison'] is not None or refusals:
        fail(p, 'an answer has rows and a school line, without comparison or refusals')
    if basis.kind == 'compare':
        if outcome != {'answer': 'agreement', 'selection_required': 'difference', 'refused': 'all_refused'}[state]:
            fail(p, 'compare state must match its outcome')
        if state == 'answer' and data['school_line']['code'] != 'same_in_all_schools':
            fail(p, 'agreement uses the shared School line')
    elif state == 'selection_required':
        fail(p, 'a School or Country answer has no comparison outcome')
    elif basis.kind == 'school' and basis.school in codes.SUNNI_SCHOOLS and state == 'answer':
        if outcome not in ('agreement', 'difference'):
            fail(p, 'a Sunni School answer reports agreement or difference')
        if data['school_line']['code'] != ('same_in_all_schools' if outcome == 'agreement' else 'school'):
            fail(p, 'the School line must match the comparison outcome')
    elif outcome is not None or (state == 'answer' and data['school_line']['code'] != (
            'country' if basis.kind == 'country' else 'school')):
        fail(p, 'a School or Country answer has no comparison outcome and its own line')
    values = deepcopy(data)
    values['basis'] = basis
    for key in ('rows', 'evidence', 'refusals', 'notices'):
        values[key] = tuple(values[key])
    return PresentedResult(**values)


def dump_presented_result(presented):
    values = deepcopy(vars(presented))
    values['basis'] = dump_basis(presented.basis)
    for key in ('rows', 'evidence', 'refusals', 'notices'):
        values[key] = list(values[key])
    return values


def dump_fresh_presented_result(presented):
    """The same dump without copying the nested data: only for a PresentedResult built in this
    request and dropped once dumped, so nothing else can see the shared structure."""
    values = dict(vars(presented))
    values['basis'] = dump_basis(presented.basis)
    for key in ('rows', 'evidence', 'refusals', 'notices'):
        values[key] = list(values[key])
    return values
