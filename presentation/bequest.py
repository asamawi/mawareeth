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
             'hypothetical_share': 'bequest_method', 'cap': 'bequest_cap', 'offset': 'bequest_offsets',
             'split': 'bequest_split', 'remainder': 'bequest_competing'}


def evidence_of(proof):
    """The first estate's bequest evidence in an Evaluation's proof (single or layered), or None."""
    if proof is None:
        return None
    first = proof['layers'][0]['proof'] if 'layers' in proof else proof
    return first.get(EVIDENCE)


def _value(body):
    return Fraction(body['numerator'], body['denominator'])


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
                credit = _value(person['credit'])
                if person['branch'] == branch['root'] and credit:
                    recorded = True
                    steps.append(step('offset', term('bequest.step.offset_person').format(
                        credit=fmt.fraction(credit), top_up=fmt.fraction(_value(person['top_up']))),
                        [person['person']]))
        if not recorded:
            steps.append(step('offset', term('bequest.step.offset_none')))
    if evidence.get('offsets_rounded'):
        steps.append(step('offset', term('bequest.step.offsets_rounded').format(
            unit=fmt.fraction(_value(evidence['offsets_rounded'])))))
    split = term('bequest.step.split_' + rules['bequest_split']
                 + ('_own_gifts' if rules['bequest_offsets'] == OWN_ONLY else ''))
    for branch in branches:
        members = [p['person'] for p in evidence['beneficiaries'] if p['branch'] == branch['root']]
        steps.append(step('split', split.format(amount=fmt.fraction(_value(branch['capped']) - _value(branch['offset']))), members))
    remainder = 1 - share
    remainder_text = term('bequest.remainder').format(fraction=fmt.fraction(remainder))
    steps.append(step('remainder', remainder_text))

    sources, seen = [], set()
    for entry in steps:
        for item in entry['sources']:
            if item['key'] not in seen:
                seen.add(item['key'])
                sources.append(item)

    amount = remainder_amount = None
    if money.estate is not None:
        # every first-estate bequest allocation: a beneficiary who died later has no row but is in the group
        minor = sum(round_minor(money.estate, a.share) for a in result.allocations if a.kind == 'bequest')
        amount = money.value(minor)
        # a later death leaves the rounding line on the final estate, not on this one
        remainder_amount = money.value(money.estate - minor - (0 if result.layers else rounding_minor))
    method = evidence['method']
    return {
        'label': term('bequest.label'), 'share': _fraction(fmt, share), 'amount': amount,
        'beneficiaries': beneficiaries, 'method': {'code': method, 'text': term(f'bequest.method.{method}')},
        'sources': sources,
        'remainder': {'share': _fraction(fmt, remainder), 'amount': remainder_amount, 'text': remainder_text},
        'steps': steps}
