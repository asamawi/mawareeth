"""`present` is the only producer of a PresentedResult. It never calls the engine: the Outcome carries the
evaluations. Every number is an integer, an exact Fraction or a Decimal, and every number string is Babel's."""
from fractions import Fraction

import i18n
from engine.contracts.basis import ResolvedBasis
from engine.contracts import codes
from engine.contracts.codes import CONTRACT_VERSIONS
from engine.contracts.presented import PresentedResult
from engine.contracts.values import dump_fraction

from . import bequest as bequest_block
from .citations import has_radd, school_rule_text, sources_of
from .compare import answers, compare, row_kinds, unallocated_of
from .formatting import formatter
from .money import PresentationError, default_currency, precision, round_minor
from .notices import notice_text, select_notices
from .table import present_table

ARABIC = 'ar'
# Refusals whose shared text names another Country's law, by (preset id, reason), each with that Country's own text.
_COUNTRY_REFUSALS = {('lb', 'other_law_unsupported'): 'refusal.other_law_unsupported_lb'}


def _text(value, direction):
    return {'text': value, 'dir': direction}


def _fraction(fmt, value):
    return {'fraction': dump_fraction(value), 'text': fmt.fraction(value), 'dir': 'ltr'}


def _label(locale, kind, code):
    return {'code': code, 'text': i18n.term(f'proof.{kind}.{code}', locale)}


def _optional(locale, kind, code):
    return None if code is None else _label(locale, kind, code)


def _param(value):
    return {'type': value.type, 'value': dump_fraction(value.value) if value.type == 'fraction' else value.value}


def _steps(locale, steps):
    return [{'step': s.step, 'text': i18n.term(f'proof.step.{s.step}', locale),
             'params': {name: _param(param) for name, param in s.params.items()}} for s in steps]


def _groups(table):
    """person id -> (count, prescribed Fraction) for each heir of a table's shared fixed group."""
    found = {}
    rows = [] if table is None else table['rows']
    index = 0
    while index < len(rows):
        row = rows[index]
        span = row.get('group_span', 1)
        if span > 1 and row.get('prescribed') is not None and not row['blocked']:
            members = rows[index:index + span]
            prescribed = Fraction(row['prescribed']['numerator'], row['prescribed']['denominator'])
            found.update({m['heir']: (span, prescribed) for m in members if not m['blocked']})
            index += span
        else:
            index += 1
    return found


def _group(fmt, a, groups):
    """The shared entitlement of a fixed heir in a group: worded and divided here, never by a consumer."""
    if a.rule not in ('fixed', 'fixed_and_residuary') or a.person not in groups:
        return None
    count, prescribed = groups[a.person]
    if count < 2:
        return None
    share = prescribed / count
    text = i18n.term('proof.group.shared', fmt.locale).format(
        count=fmt.integer(count), fraction=fmt.fraction(prescribed), share=fmt.fraction(share))
    return {'count': count, 'fraction': _fraction(fmt, prescribed), 'share': _fraction(fmt, share), 'text': text}


def _school_rule(fmt, code, citations):
    label = _label(fmt.locale, 'school_rule', code)
    text = school_rule_text(fmt.locale, code, citations)
    return label if text is None else {**label, 'text': text}


def _evidence_heir(fmt, a, groups, cite, citations):
    locale = fmt.locale
    return {
        'person': a.person,
        'stage': None if a.stage is None else {'step': a.stage.step, 'base': a.stage.base},
        'rule': _label(locale, 'rule', a.rule),
        'condition': _optional(locale, 'condition', a.condition),
        'blocked_by': _optional(locale, 'blocked_by', a.blocked_by),
        'school_rule': None if a.school_rule is None else _school_rule(fmt, a.school_rule, citations),
        'option': _optional(locale, 'option', a.option),
        'verses': [_label(locale, 'verse', c) for c in a.citations],
        'group': _group(fmt, a, groups),
        'sources': cite(a),
    }


def _estate_evidence(fmt, order, deceased, inherited, allocations, steps, unallocated, table, cite, citations):
    groups = _groups(table)
    estate_cite = cite(order, allocations)
    return {
        'order': order, 'deceased': deceased,
        'inherited': None if inherited is None else _fraction(fmt, inherited),
        'heirs': [_evidence_heir(fmt, a, groups, estate_cite, citations) for a in allocations],
        'school_rules': [_school_rule(fmt, code, citations)
                         for code in sorted({a.school_rule for a in allocations if a.school_rule})],
        'steps': _steps(fmt.locale, steps),
        'unallocated': None if unallocated is None else _fraction(fmt, unallocated),
    }


def _estate_table(table, order):
    """The engine table of the estate of `order`: the single table, or that layer's table.

    Read in place: `_groups` only reads it, and thawing the whole layered table once per estate cost
    a two-later-deaths preview about a tenth of its time."""
    if table is None:
        return None
    if 'layers' not in table:
        return table if order == 1 else None
    return table['layers'][order - 1]['table'] if order <= len(table['layers']) else None


def _evidence(fmt, result, table, cite, citations):
    entries = [_estate_evidence(fmt, 1, None, None, result.allocations, result.steps, result.unallocated,
                                _estate_table(table, 1), cite, citations)]
    entries += [_estate_evidence(fmt, layer.order, layer.deceased, layer.inherited, layer.allocations, layer.steps,
                                 layer.unallocated, _estate_table(table, layer.order), cite, citations)
                for layer in result.layers]
    return entries


def _citer(fmt, family, basis, country):
    """`cite(order, allocations)(allocation)`: the sources of an evidence heir, or None under a School or compare Basis."""
    if basis.basis.kind != 'country':
        return lambda order, allocations: lambda a: None
    citations, school = country['citations'], basis.school

    def cite(order, allocations):
        radd = has_radd(allocations)
        heirs = {h.person: h.relationship for h in family.estates[min(order, len(family.estates)) - 1].heirs}
        return lambda a: sources_of(fmt.locale, a, heirs.get(a.person), citations, school, radd)
    return cite


def _refusal(locale, reason, school=False, code=None, preset_id=None):
    key = _COUNTRY_REFUSALS.get((preset_id, reason), f'refusal.{reason}')
    value = {'reason': reason, 'text': i18n.term(key, locale)}
    return {'school': code, **value} if school else value


def _comparison(fmt, out, cmp):
    schools = []
    for entry in cmp.schools:
        result = entry.result
        refused = result.status == 'refused'
        shares = [] if refused else [
            {'person': person, 'blocked': blocked, 'share': _fraction(fmt, share)}
            for person, share, blocked in answers(out.family, result)]
        schools.append({
            'school': entry.school, 'label': i18n.term(f'school.{entry.school}', fmt.locale),
            'status': 'refused' if refused else 'calculated',
            'refusal': _refusal(fmt.locale, result.refusal) if refused else None, 'shares': shares})
    return {'schools': schools, 'differing_persons': list(cmp.differing_persons)}


class _Money:
    """Amounts of one currency, in integer minor units of the estate."""

    def __init__(self, fmt, estate, code):
        self.fmt, self.estate, self.code = fmt, estate, code

    def value(self, minor):
        return {'amount_minor': minor, 'currency': self.code, 'text': self.fmt.money(minor, self.code),
                'dir': 'auto'}

    def of(self, share):
        return None if self.estate is None else round_minor(self.estate, share)


def _rows(fmt, out, result, money, relationships):
    persons = {p.id: p for p in out.family.persons}
    kinds = row_kinds(result)
    rows = []
    for person, share, blocked in answers(out.family, result):
        name = persons[person].name
        relationship = relationships[person]
        minor = money.of(share)
        text, source = i18n.term_with_locale(f'relationship.{relationship}', fmt.locale)
        rows.append({
            'person': person,
            'name': None if name is None else _text(name, 'auto'),
            'relationship': {
                'translated': {'text': text, 'lang': i18n.language_tag(source),
                               'dir': fmt.direction if source == fmt.locale else i18n.locale_config(source)['direction']},
                'original': {'text': i18n.term(f'relationship.{relationship}', ARABIC), 'lang': ARABIC,
                             'dir': 'rtl'}},
            'kind': kinds[person], 'blocked': blocked, 'share': _fraction(fmt, share),
            'percent': _text(fmt.percent(share), 'ltr'), 'kirat': _text(fmt.kirat(share), 'ltr'),
            'amount': None if minor is None else money.value(minor)})
    return rows


def _first_relationships(family):
    found = {}
    for estate in family.estates:
        for heir in estate.heirs:
            found.setdefault(heir.person, heir.relationship)
    return found


def present(out, basis, locale, currency, country=None, bequest_prompt=False):
    """The PresentedResult of an Outcome under a resolved Basis, in a Locale and a currency.

    The currency given is used exactly, whether or not it was chosen (the caller resolved the default); with none, the
    Locale's default currency applies.
    A Country Basis needs `country={'name', 'version_label', 'beta', 'citations'}`, which the caller resolved
    (`citations` is the preset's raw citations map): this layer never reads the registry. A rule the answer used
    that the preset does not cite raises `PresentationError('citation_missing', <key>)`.
    `bequest_prompt` is true only when the caller found a live Country law that would award a bequest."""
    if not isinstance(basis, ResolvedBasis):
        raise TypeError('basis must be a ResolvedBasis')
    is_country = basis.basis.kind == 'country'
    if is_country and not (isinstance(country, dict) and {'name', 'version_label', 'beta', 'citations'} <= set(country)):
        raise PresentationError('country_required', 'a Country answer needs its country name and version')
    fmt = formatter(locale)
    code = default_currency(fmt.locale) if currency is None else currency.code
    precision(code)
    family = out.family
    notices = tuple({'code': c, 'text': notice_text(c, fmt.locale, basis)}
                    for c in select_notices(basis, fmt.locale, out, country=country, bequest_prompt=bequest_prompt))
    shown = {'rows': (), 'rounding': None, 'unallocated': None, 'comparison': None, 'evidence': (),
             'school_line': None, 'refusals': (), 'comparison_outcome': None, 'bequest': None}
    result, table, proof = None, None, None

    if basis.basis.kind == 'compare':
        cmp = compare(out)
        shown['comparison_outcome'] = cmp.outcome
        if cmp.outcome == 'agreement':
            state, table = 'answer', dict(out.evaluations)['hanbali'].table
            result = dict(out.evaluations)['hanbali'].result
            shown['school_line'] = {'code': 'same_in_all_schools',
                                    'text': i18n.term('comparison.same_in_all_schools', fmt.locale)}
        elif cmp.outcome == 'difference':
            state = 'selection_required'
            shown['comparison'] = _comparison(fmt, out, cmp)
            seen = {}
            for refusal in cmp.refusals:
                seen.setdefault(refusal.reason, refusal.school)
            shown['refusals'] = tuple(_refusal(fmt.locale, r, True, s) for r, s in seen.items())
        else:
            state = 'refused'
            shown['refusals'] = tuple(_refusal(fmt.locale, r, True)
                                      for r in dict.fromkeys(x.reason for x in cmp.refusals))
    else:
        school, evaluation = out.evaluations[0]
        if evaluation.result.status == 'refused':
            state = 'refused'
            shown['refusals'] = (_refusal(fmt.locale, evaluation.result.refusal, True, school,
                                          basis.basis.preset_id if is_country else None),)
        else:
            state, result, table, proof = 'answer', evaluation.result, evaluation.table, evaluation.proof
            shown['school_line'] = {'code': 'school', 'text': i18n.term(f'school.{school}', fmt.locale)}
            if is_country:
                shown['school_line'] = {'code': 'country', 'text': i18n.term('basis.country_line', fmt.locale).format(
                    country=country['name'], date=country['version_label'])}
            if basis.basis.kind == 'school' and school in codes.SUNNI_SCHOOLS:
                if len(out.evaluations) != len(codes.SUNNI_SCHOOLS):
                    raise PresentationError('incomplete_comparison',
                                            'a Sunni School answer needs all four Schools to be compared')
                outcome = compare(out).outcome
                shown['comparison_outcome'] = outcome
                if outcome == 'agreement':
                    shown['school_line'] = {'code': 'same_in_all_schools',
                                            'text': i18n.term('comparison.same_in_all_schools', fmt.locale)}

    if result is not None:
        money = _Money(fmt, family.estate.amount_minor, code)
        rows = _rows(fmt, out, result, money, _first_relationships(family))
        if not rows:
            raise PresentationError('no_heirs', 'there is no one to show an answer for')
        shown['rows'] = tuple(rows)
        shown['evidence'] = tuple(_evidence(fmt, result, table, _citer(fmt, family, basis, country),
                                               country['citations'] if is_country else None))
        left = unallocated_of(result)
        left_minor = money.of(left) if left > 0 else 0
        if left > 0:
            shown['unallocated'] = {**_fraction(fmt, left),
                                    'amount': None if money.estate is None else money.value(left_minor)}
        if money.estate is not None:
            rounding = money.estate - sum(r['amount']['amount_minor'] for r in rows) - left_minor
            if rounding != 0:
                shown['rounding'] = money.value(rounding)
        evidence = bequest_block.evidence_of(proof) if is_country else None
        if evidence is not None:
            if out.rule_set is None or out.rule_set.bequest is None:
                raise PresentationError('rule_set_required', 'a bequest answer is presented with its preset RuleSet')
            shown['bequest'] = bequest_block.build(
                fmt, evidence, result, rows, money, 0 if shown['rounding'] is None else shown['rounding']['amount_minor'],
                country['citations'], out.rule_set.bequest)

    return PresentedResult(
        CONTRACT_VERSIONS['presented_result'], fmt.locale, fmt.direction, basis.basis, state,
        shown['comparison_outcome'], shown['school_line'], shown['rows'], shown['rounding'], shown['unallocated'],
        shown['comparison'], shown['evidence'], shown['refusals'], notices, present_table(fmt, table),
        shown['bequest'])
