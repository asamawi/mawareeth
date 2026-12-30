"""One stateless calculation: resolve the Basis, build the Family, evaluate, present and shape the answer.

Callable without HTTP. Shares, comparison, rounding, labels and notices all come from `presentation`, and the Country
facts and the Obligatory-bequest prompt from the web preview's own helpers. Nothing is stored or logged here: the Case
link is stored by the `link` callable the caller passes.
"""
import time

from django.utils import translation

import i18n
from api import preview
from calc.adapters import family_from_session
from engine.contracts import ContractError, dump_fresh_presented_result
from engine.contracts.basis import CompareBasis, CountryBasis, ResolvedBasis, SchoolBasis
from engine.contracts.values import MAX_SAFE
from presentation import outcome as evaluate_outcome, present, refused_outcome
from presentation.countries import country_label
from presentation.money import PresentationError, effective_currency, precision
from presets import registry
from public_api.codes import engine_code, public_code
from public_api.refusal_texts import TEXTS
from public_api.request import RequestError

BUDGET_SECONDS = 10


class BudgetPassed(Exception):
    """The execution budget ran out between two stages: no partial result is given."""


class _Budget:
    def __init__(self):
        self.deadline = time.monotonic() + BUDGET_SECONDS

    def check(self):
        if time.monotonic() > self.deadline:
            raise BudgetPassed()


def _resolve(basis):
    """`(ResolvedBasis, preset version or None)`, or None for a Country version that is not available."""
    if basis['kind'] == 'compare':
        return ResolvedBasis(CompareBasis(), None), None
    if basis['kind'] == 'school':
        return ResolvedBasis(SchoolBasis(basis['school']), basis['school']), None
    preset_id, version = basis['preset_id'], basis['preset_version']
    if version is None:
        item = next((item for item in registry.choices() if item.id == preset_id), None)
    else:
        try:
            item = registry.resolve(preset_id, version)
        except ContractError as error:
            if error.code != 'preset_unavailable':
                raise
            item = None
    if item is None:
        return None
    return ResolvedBasis(CountryBasis(item.id, item.version), item.rule_set.school), item


def _fits(amount, digits, path):
    whole, _dot, decimals = amount.partition('.')
    if len(decimals) > digits:
        raise RequestError('invalid_amount', f'{path} has more decimals than the currency allows')
    if int(whole + decimals.ljust(digits, '0')) > MAX_SAFE:
        raise RequestError('invalid_amount', f'{path} is too large')


def _case(request, item):
    """The request's case with its Country pin and currency, the amounts checked against the currency."""
    stored = None if request.currency is None else {'code': request.currency, 'explicit': True}
    currency = effective_currency(stored, None if item is None else item.preset, request.locale)
    digits = precision(currency['code'])
    case = {**request.case, 'currency': currency}
    if case['deceased']['estate'] is not None:
        _fits(case['deceased']['estate'], digits, 'estate.amount')
    for offset in case['offsets']:
        _fits(offset['amount'], digits, 'family gift or bequest amount')
    if item is not None:
        case['country'] = {'preset_id': item.id, 'preset_version': item.version}
    return case


def _basis_body(request, resolved, item, locale):
    if resolved is None:
        return {'kind': 'country', 'preset_id': request.basis['preset_id'],
                'preset_version': request.basis['preset_version']}
    basis = resolved.basis
    if basis.kind == 'compare':
        return {'kind': 'compare'}
    if basis.kind == 'school':
        return {'kind': 'school', 'school': basis.school, 'label': i18n.term(f'school.{basis.school}', locale)}
    name, version_label = country_label(item.id, item.version, locale)
    return {'kind': 'country', 'preset_id': item.id, 'preset_version': item.version, 'name': name,
            'version_label': version_label, 'beta': bool(item.beta)}


def _head(status, locale, basis):
    return {'status': status, 'locale': locale, 'direction': i18n.locale_config(locale)['direction'],
            'basis': basis, 'disclaimer': i18n.term('notice.disclaimer', locale)}


def _refused(locale, basis, reason):
    """A refusal the presenter does not make."""
    return {**_head('refused', locale, basis), 'reason': reason, 'text': TEXTS[reason][locale]}


def _people(family):
    """{person: (public relationship code, name)}, the relationship of the first estate the person is in."""
    codes = {}
    for estate in family.estates:
        for heir in estate.heirs:
            codes.setdefault(heir.person, public_code(heir.relationship))
    return {person.id: (codes.get(person.id), person.name) for person in family.persons}


def _heirs(rows, people):
    return [{**row, 'relationship': {'code': people[row['person']][0], **row['relationship']}} for row in rows]


def _relationship(code, locale):
    """A relationship named as a calculated heir's row names it."""
    key = f'relationship.{engine_code(code)}'
    text, source = i18n.term_with_locale(key, locale)
    return {'code': code,
            'translated': {'text': text, 'lang': i18n.language_tag(source), 'dir': i18n.locale_config(source)['direction']},
            'original': {'text': i18n.term(key, 'ar'), 'lang': 'ar', 'dir': 'rtl'}}


def _schools(schools, people, locale):
    """Each School's shares, every one naming its person."""
    def share(entry):
        code, name = people[entry['person']]
        return {**entry, 'relationship': _relationship(code, locale),
                'name': None if name is None else {'text': name, 'dir': 'auto'}}
    return [{**school, 'shares': [share(entry) for entry in school['shares']]} for school in schools]


def calculate(request, admit, link):
    """The response body of a parsed CalculationRequest. Raises RequestError or BudgetPassed.

    `admit` is called once, after every validation and before the engine or a refusal; what it raises passes through.

    `link(case)` gives the `case_link` of a result, or None. It is called after the calculation, only when the request
    asks for a link and there is a case to open."""
    budget = _Budget()
    locale = request.locale
    with translation.override(locale):
        found = _resolve(request.basis)
        budget.check()
        if found is None:
            admit()
            body = _refused(locale, _basis_body(request, None, None, locale), 'preset_unavailable')
            if request.include_case_link:
                body['case_link'] = None  # no Case can be opened under a version that is not available
            return body

        def linked(body):
            if request.include_case_link:
                body['case_link'] = link(case)
            return body

        resolved, item = found
        case = _case(request, item)
        admit()
        basis = _basis_body(request, resolved, item, locale)
        budget.check()

        family, currency = family_from_session(case)
        budget.check()
        if item is not None and case['offsets']:
            # Only the offsets this version asks reach the engine; a School never receives one.
            family, currency = family_from_session(case, offsets=preview.asked_offsets(family, item))
            budget.check()
        out = (refused_outcome(family, resolved, preview.INVALID_FAMILY) if preview._impossible(case)
               else evaluate_outcome(family, resolved, None if item is None else item.rule_set))
        budget.check()

        choices = [] if item is not None else preview.offered_bequest_choices(case, resolved, out)
        budget.check()
        country = None if item is None else {
            'name': basis['name'], 'version_label': basis['version_label'], 'beta': item.beta,
            'citations': item.preset['citations']}
        try:
            presented = present(out, resolved, locale, currency, country=country, bequest_prompt=bool(choices))
        except PresentationError as error:
            if error.code != 'citation_missing':
                raise
            budget.check()
            return linked(_refused(locale, basis, 'citation_missing'))
        shown = dump_fresh_presented_result(presented)
        budget.check()
        body = _shape(shown, family, basis, locale)
        if choices:
            body['bequest_prompt'] = {'choices': choices}
        if item is not None and body.get('reason') == 'facts_required':
            body['questions'] = preview.country_facts(case, item)
            offsets = preview.country_offsets(case, item)
            if offsets:
                body['offsets'] = offsets
        budget.check()
        return linked(body)


def _shape(shown, family, basis, locale):
    status = {'answer': 'calculated', 'selection_required': 'schools_differ', 'refused': 'refused'}[shown['state']]
    body = {**_head(status, locale, basis), 'notices': shown['notices']}
    people = _people(family)
    if status == 'refused':
        first = shown['refusals'][0]
        return {**body, 'reason': first['reason'], 'text': first['text'], 'refusals': shown['refusals']}
    body['comparison_outcome'] = shown['comparison_outcome']
    if status == 'schools_differ':
        return {**body, **shown['comparison'], 'schools': _schools(shown['comparison']['schools'], people, locale),
                'refusals': shown['refusals']}
    return {**body, 'school_line': shown['school_line'], 'heirs': _heirs(shown['rows'], people),
            'unallocated': shown['unallocated'], 'rounding': shown['rounding'], 'proof': shown['evidence'],
            'bequest': shown['bequest']}
