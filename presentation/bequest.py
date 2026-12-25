"""The separate Obligatory bequest block of a Country answer.

Built only from the engine's `obligatory_bequest` evidence and the first estate's allocations. Every number is
Babel's, every text comes from the catalog, and a person travels as an id: no text embeds a name. A step whose
rule the preset does not cite as a statute raises `PresentationError('citation_missing', key)`."""
from fractions import Fraction

import i18n
from engine.bequest import OFFSETS, OWN_ONLY
from engine.contracts.values import dump_fraction

from .citations import statute_source
from .money import round_minor

EVIDENCE = 'obligatory_bequest'
# The statute rule each step rests on.
STEP_RULE = {'eligibility': 'bequest_lines', 'excluded_heirs': 'bequest_excluded_if_heir',
             'already_inherited': 'bequest_excluded_if_inherited',
             'hypothetical_share': 'bequest_method', 'cap': 'bequest_cap', 'offset': 'bequest_offsets',
             'split': 'bequest_split', 'reduction': 'bequest_competing', 'remainder': 'bequest_competing'}


def evidence_of(proof):
    """The first estate's bequest evidence in an Evaluation's proof (single or layered), or None."""
    if proof is None:
        return None
    first = proof['layers'][0]['proof'] if 'layers' in proof else proof
    return first.get(EVIDENCE)


def _value(body):
    return Fraction(body['numerator'], body['denominator'])


def _obligatory(person, competing, reduced):
    """The part of a beneficiary's final bequest the law requires. A voluntary bequest counts toward that part, so
    only what exceeds it is voluntary (Egypt's Wills Law 71/1946, art. 77)."""
    voluntary, final = _value(person['voluntary']), _value(person['final'])
    gift = _value(person['credit']) - voluntary
    due = max(Fraction(0), _value(person['split']) - gift)
    paid = voluntary + _value(person['top_up'])
    if reduced and competing == 'proportional':
        return due * final / paid if paid else Fraction(0)
    return min(due, final)


def _fraction(fmt, value):
    return {'fraction': dump_fraction(value), 'text': fmt.fraction(value), 'dir': 'ltr'}


def build(fmt, evidence, result, rows, money, rounding_minor, citations, rules):
    """The `bequest` block. `rows` are the presented rows, `money` the `_Money` of the answer, `rounding_minor`
    the signed rounding line (0 when there is none) and `rules` the preset's bequest rules."""
    locale = fmt.locale
    term = lambda key: i18n.term(key, locale)

    def source(step):
        return [statute_source(locale, STEP_RULE[step], citations)]

    def step(key, text, persons=()):
        return {'key': key, 'text': text, 'persons': list(persons), 'sources': source(key)}

    beneficiaries = [r['person'] for r in rows if r['kind'] == 'bequest']
    share = _value(evidence['bequest'])
    cap = _value(evidence['cap'])
    branches = list(evidence['branches'])
    people = {p['person']: p for p in evidence['beneficiaries']}
    steps = [step('eligibility', term('bequest.step.eligibility' if beneficiaries else 'bequest.step.eligibility_none'),
                  beneficiaries)]
    already = [item['person'] for item in evidence['excluded'] if item['reason'] == 'heir']
    if already:
        steps.append(step('excluded_heirs', term('bequest.step.excluded_heirs'), already))
    inherited = [item['person'] for item in evidence['excluded'] if item['reason'] == 'inherited']
    if inherited:
        steps.append(step('already_inherited', term('bequest.step.already_inherited'), inherited))
    for branch in branches:
        hypothetical = _value(branch['hypothetical'])
        factor = branch['factor']
        if factor is None:
            text = term('bequest.step.hypothetical_share').format(fraction=fmt.fraction(hypothetical))
        else:
            text = term('bequest.step.hypothetical_share_factor').format(
                fraction=fmt.fraction(hypothetical), factor=fmt.fraction(_value(factor)))
        steps.append(step('hypothetical_share', text, [branch['root']]))
    before = sum((_value(b['hypothetical']) * (1 if b['factor'] is None else _value(b['factor']))
                  for b in branches), Fraction(0))
    after = sum((_value(b['capped']) for b in branches), Fraction(0))
    if before > cap:
        text = term('bequest.step.cap_reduced')
    else:
        text = term('bequest.step.cap_within')
    steps.append(step('cap', text.format(cap=fmt.fraction(cap), before=fmt.fraction(before),
                                         after=fmt.fraction(after))))
    if rules['bequest_offsets'] in OFFSETS:
        recorded = False
        for branch in branches:
            offset = _value(branch['offset'])
            if offset:
                recorded = True
                steps.append(step('offset', term('bequest.step.offset_root').format(offset=fmt.fraction(offset)),
                                  [branch['root']]))
            for person in evidence['beneficiaries']:
                credit, voluntary = _value(person['credit']), _value(person['voluntary'])
                if person['branch'] != branch['root'] or not credit:
                    continue
                recorded = True
                if credit > voluntary:
                    steps.append(step('offset', term('bequest.step.offset_gift').format(
                        gift=fmt.fraction(credit - voluntary)), [person['person']]))
                if voluntary:
                    steps.append(step('offset', term('bequest.step.offset_voluntary').format(
                        voluntary=fmt.fraction(voluntary)), [person['person']]))
                top_up = _value(person['top_up'])
                if top_up:
                    steps.append(step('offset', term('bequest.step.offset_top_up').format(
                        top_up=fmt.fraction(top_up)), [person['person']]))
        # an excluded branch may hold a stored gift, so nothing can be said to be unrecorded
        if not recorded and not inherited:
            steps.append(step('offset', term('bequest.step.offset_none')))
    if evidence.get('offsets_rounded'):
        steps.append(step('offset', term('bequest.step.offsets_rounded').format(
            unit=fmt.fraction(_value(evidence['offsets_rounded'])))))
    split = term('bequest.step.split_' + rules['bequest_split']
                 + ('_own_gifts' if rules['bequest_offsets'] in OWN_ONLY else ''))
    for branch in branches:
        members = [p['person'] for p in evidence['beneficiaries'] if p['branch'] == branch['root']]
        steps.append(step('split', split.format(amount=fmt.fraction(_value(branch['capped']) - _value(branch['offset']))), members))
    competing = rules['bequest_competing']
    paid = sum((_value(p['voluntary']) + _value(p['top_up']) for p in evidence['beneficiaries']), Fraction(0))
    reduced = paid > cap
    if reduced:
        steps.append(step('reduction', term(f'bequest.step.reduced_{competing}').format(
            before=fmt.fraction(paid), cap=fmt.fraction(cap))))
        for person in evidence['beneficiaries']:
            steps.append(step('reduction', term('bequest.step.reduced_person').format(
                final=fmt.fraction(_value(person['final']))), [person['person']]))
    due = {key: _obligatory(person, competing, reduced) for key, person in people.items()}
    obligatory = sum(due.values(), Fraction(0))
    voluntary_share = share - obligatory
    remainder = 1 - share
    remainder_text = term('bequest.remainder').format(fraction=fmt.fraction(remainder))
    steps.append(step('remainder', remainder_text))

    sources, seen = [], set()
    for entry in steps:
        for item in entry['sources']:
            if item['key'] not in seen:
                seen.add(item['key'])
                sources.append(item)

    amount = voluntary_amount = remainder_amount = None
    if money.estate is not None:
        # every first-estate bequest allocation: a beneficiary who died later has no row but is in the group
        minor = sum(round_minor(money.estate, a.share) for a in result.allocations if a.kind == 'bequest')
        # each person's voluntary part is what their rounded amount leaves, so the two parts add up to the rows
        due_minor = sum(round_minor(money.estate, value) for value in due.values()) if voluntary_share else minor
        amount = money.value(due_minor)
        voluntary_amount = money.value(minor - due_minor)
        # a later death leaves the rounding line on the final estate, not on this one
        remainder_amount = money.value(money.estate - minor - (0 if result.layers else rounding_minor))
    method = evidence['method']
    # only a voluntary part above the obligatory one adds this key
    voluntary = {'voluntary': {'label': term('bequest.voluntary_label'), 'share': _fraction(fmt, voluntary_share),
                               'amount': voluntary_amount}} if voluntary_share else {}
    return {
        **voluntary,
        'label': term('bequest.label'), 'share': _fraction(fmt, obligatory), 'amount': amount,
        'beneficiaries': beneficiaries, 'method': {'code': method, 'text': term(f'bequest.method.{method}')},
        'sources': sources,
        'remainder': {'share': _fraction(fmt, remainder), 'amount': remainder_amount, 'text': remainder_text},
        'steps': steps}
