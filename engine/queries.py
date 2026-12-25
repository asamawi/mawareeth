"""Pure family-action queries. Answers contain codes and stable identities only."""
from dataclasses import dataclass, replace
from types import MappingProxyType
from typing import Mapping

from .contracts import codes
from .contracts.errors import ContractError
from .contracts.family import Amount, Answer, Family
from .core import calculate, final_shares
from .rule_set import RuleSet
from . import bequest, facts, kinship
from .placement import ANCHORS, ROOT


@dataclass(frozen=True)
class Options:
    impossible: Mapping[str, str]
    blocked: tuple

    def __post_init__(self):
        object.__setattr__(self, 'impossible', MappingProxyType(dict(self.impossible)))
        object.__setattr__(self, 'blocked', tuple(self.blocked))


@dataclass(frozen=True)
class Impact:
    persons: tuple
    estates: tuple


def _invalid():
    raise ContractError('invalid_contract', 'invalid query argument')


def _family(family):
    if not isinstance(family, Family):
        _invalid()


def _rules(family, rule_set):
    _family(family)
    if not isinstance(rule_set, RuleSet):
        _invalid()


def _estate(family, order):
    _family(family)
    if type(order) is not int:
        _invalid()
    for estate in family.estates:
        if estate.order == order:
            return estate
    _invalid()


def _gender(gender, optional=False):
    if not (optional and gender is None) and gender not in codes.GENDERS:
        _invalid()


def _counts(estate, replacing=None):
    if replacing is not None and replacing not in tuple(h.person for h in estate.heirs):
        _invalid()
    counts = {}
    for heir in estate.heirs:
        if heir.person != replacing:
            counts[heir.relationship] = counts.get(heir.relationship, 0) + 1
    return counts


GENDER_LOCKED = 'gender_locked'


def _options(rule_set, counts, deceased_gender, existing=None, person_gender=None):
    """`existing` is the family that cardinality counts; `counts` alone decides what is blocked.
    `person_gender` holds a replaced person's gender fixed."""
    existing = counts if existing is None else existing
    impossible = {}
    for relationship in codes.RELATIONSHIPS:
        code = kinship.kinship_code(relationship, deceased_gender, existing)
        if code is None and deceased_gender is None:
            if relationship == 'husband' and existing.get('wife', 0):
                code = kinship.HUSBAND_OF_MALE
            elif relationship == 'wife' and existing.get('husband', 0):
                code = kinship.WIFE_OF_FEMALE
        if code is None and person_gender is not None \
                and kinship.RELATIONSHIP_GENDERS[relationship] != person_gender:
            code = GENDER_LOCKED
        if code is not None:
            impossible[relationship] = code
    blocked = kinship.blocked(rule_set.rules, rule_set.school, counts)
    return Options(impossible, tuple(r for r in codes.RELATIONSHIPS if r in blocked and r not in impossible))


def relationship_options(family, rule_set, *, estate=1, replacing=None, deceased_gender=None):
    _rules(family, rule_set)
    target = _estate(family, estate)
    _gender(deceased_gender, optional=True)
    if estate != 1:
        if deceased_gender is not None:
            _invalid()
        deceased_gender = next(p.gender for p in family.persons if p.id == target.deceased)
    counts = _counts(target, replacing)
    person_gender = None
    if replacing is not None:
        person_gender = next(p.gender for p in family.persons if p.id == replacing)
    return _options(rule_set, counts, deceased_gender, person_gender=person_gender)


@dataclass(frozen=True)
class Placement:
    """One relationship that can be added at an anchor, and the new person's role relative to it."""
    relationship: str
    link: str
    blocked: bool


def placement_options(family, rule_set, *, estate=1, deceased_gender=None):
    """What can be added at each person of an estate: {anchor id: (Placement, ...)}.

    The estate's own deceased is `root`. Every person of the family is a key; one that is not an
    anchor of this estate, or whose relationship has no entry in the anchor table, maps to ().
    Candidates the estate's kinship rules make impossible are left out; blocked ones stay and are
    flagged. Persons who died before the deceased count toward cardinality (no second father while
    a father died before) and are anchors in the first estate only."""
    _rules(family, rule_set)
    target = _estate(family, estate)
    _gender(deceased_gender, optional=True)
    if estate != 1:
        if deceased_gender is not None:
            _invalid()
        deceased_gender = next(p.gender for p in family.persons if p.id == target.deceased)
    counts = _counts(target)
    existing = dict(counts)
    anchors = {ROOT: ROOT}
    anchors.update((h.person, h.relationship) for h in target.heirs)
    if estate == 1:
        for person in family.persons:
            if person.status == 'died_before_or_with' and person.relationship is not None:
                existing[person.relationship] = existing.get(person.relationship, 0) + 1
                anchors[person.id] = person.relationship
    options = _options(rule_set, counts, deceased_gender, existing)
    result = {ROOT: ()}
    for person in family.persons:
        result[person.id] = ()
    for anchor, relationship in anchors.items():
        result[anchor] = tuple(
            Placement(candidate, link, candidate in options.blocked)
            for link, candidate in ANCHORS.get(relationship, ())
            if candidate not in options.impossible)
    return MappingProxyType(result)


def change_impossible(family, rule_set, relationship, *, estate=1, replacing=None, deceased_gender=None):
    if relationship not in codes.RELATIONSHIPS:
        _invalid()
    return relationship_options(family, rule_set, estate=estate, replacing=replacing,
                                deceased_gender=deceased_gender).impossible.get(relationship)


def deceased_gender_conflict(family, gender, *, estate=1):
    _gender(gender)
    return kinship.gender_conflict(gender, _counts(_estate(family, estate)))


def delete_impact(family, person, *, estate=None):
    _family(family)
    if person not in tuple(p.id for p in family.persons):
        _invalid()
    if estate is not None:
        target = _estate(family, estate)
        if person not in tuple(h.person for h in target.heirs):
            _invalid()
    memberships = {p.id: {e.order for e in family.estates if any(h.person == p.id for h in e.heirs)}
                   for p in family.persons}
    removed = set()
    estates = set()
    if estate is None:
        removed.add(person)
    else:
        memberships[person].remove(estate)
        if not memberships[person]:
            removed.add(person)
    while True:
        before = (len(removed), len(estates))
        for edge in family.edges:
            if edge.kind == 'parent_of' and edge.from_ in removed:
                removed.add(edge.to)
        for entry in family.estates:
            if entry.deceased in removed:
                estates.add(entry.order)
        for pid, orders in memberships.items():
            if orders and orders <= estates:
                removed.add(pid)
        if before == (len(removed), len(estates)):
            break
    return Impact(tuple(p.id for p in family.persons if p.id in removed), tuple(sorted(estates)))


def refusal(family, rule_set):
    _rules(family, rule_set)
    return calculate(family, rule_set).refusal


def _asked_facts(family, rule_set):
    return facts.asked_facts(family, rule_set) + bequest.child_facts(family, rule_set)


def fact_questions(family, rule_set):
    """Every fact the rule set asks of the family, answered or not. Empty for a School."""
    _rules(family, rule_set)
    return _asked_facts(family, rule_set)


def required_facts(family, rule_set):
    """The asked facts with no valid answer. Empty for a School."""
    _rules(family, rule_set)
    return tuple(fact for fact in _asked_facts(family, rule_set) if not facts.answered(family, fact))


def inherited_shares(family, rule_set):
    """The share each asked `child_already_inherited` compares with, as {dead child id: fraction of the estate}."""
    _rules(family, rule_set)
    return bequest.inherited_shares(family, rule_set)


def offset_questions(family, rule_set):
    """Every gift and voluntary-bequest fact the rule set asks of the family. Empty without bequest offsets."""
    _rules(family, rule_set)
    return bequest.offset_facts(family, rule_set)


def required_offsets(family, rule_set):
    """The asked offset facts with no entry. A stored 0 is an answer; an absent entry is unknown."""
    asked = offset_questions(family, rule_set)
    answered = ({('gift', item.branch) for item in family.gifts}
                | {('bequest', item.branch) for item in family.bequests})
    return tuple(fact for fact in asked if (fact.kind, fact.person) not in answered)


def _baselines(rule_set):
    if isinstance(rule_set, RuleSet):
        return (rule_set,)
    if isinstance(rule_set, tuple) and rule_set and all(isinstance(item, RuleSet) for item in rule_set):
        return rule_set
    _invalid()


def _has_branch(family):
    """Whether someone who died before or with the Deceased has a child."""
    dead = {p.id for p in family.persons if p.status == 'died_before_or_with'}
    return any(edge.kind == 'parent_of' and edge.from_ in dead for edge in family.edges)


def _bare(family):
    return replace(family, gifts=(), bequests=())


def _offset_family(family, candidate):
    """The family with only the offsets the candidate asks; an asked offset with no entry is taken as 0."""
    bare = _bare(family)
    gifts = {item.branch: item for item in family.gifts}
    bequests = {item.branch: item for item in family.bequests}
    kept = {'gift': [], 'bequest': []}
    for fact in bequest.offset_facts(bare, candidate):
        found = (gifts if fact.kind == 'gift' else bequests).get(fact.person)
        kept[fact.kind].append(found if found is not None else Amount(fact.person, 0))
    return replace(bare, gifts=tuple(kept['gift']), bequests=tuple(kept['bequest']), answers=_answered(bare, candidate))


def _answered(family, candidate):
    """The stored answers, plus the non-refusing answer for each asked fact with no valid one. An answered
    refusing value is kept, so it still refuses."""
    answers = list(family.answers)
    for fact in _asked_facts(family, candidate):
        if not facts.answered(family, fact):
            answers.append(Answer(fact.question, fact.person, 'sunni' if fact.question == 'sect' else False))
    return tuple(answers)


def _qualifies(family, candidate, baselines):
    try:
        result = calculate(_offset_family(family, candidate), candidate)
    except (ContractError, bequest.UnsafeBequestFraction):
        return False
    if result.status != 'calculated' or result.refusal is not None:
        return False
    if not any(a.kind == 'bequest' and a.share > 0 for a in result.allocations):
        return False
    final = final_shares(result)
    return all(final != shares for shares in baselines)


def share_changing_presets(family, rule_set, presets, require_bequest=False, baseline_shares=None):
    """The candidate RuleSets that change per-person shares from the baseline.

    With `require_bequest`, `rule_set` may be a tuple of baselines, and a candidate is kept only when its own
    completed result awards a positive Obligatory bequest and differs from every baseline. The baselines
    are calculated without offsets; a candidate gets the offsets it asks, an unanswered one taken as 0, and
    an unanswered Country fact is taken as its non-refusing answer. A caller that already holds each baseline's
    `final_shares` on the family without offsets passes them as `baseline_shares`, in the same order."""
    if require_bequest:
        _family(family)
        baselines = _baselines(rule_set)
    else:
        _rules(family, rule_set)
    try:
        candidates = tuple(presets)
    except TypeError:
        _invalid()
    if any(not isinstance(preset, RuleSet) for preset in candidates):
        _invalid()
    if require_bequest:
        if not _has_branch(family) or not any(c.bequest is not None for c in candidates):
            return ()
        bare = _bare(family)
        shares = (tuple(final_shares(calculate(bare, base)) for base in baselines) if baseline_shares is None
                  else tuple(baseline_shares))
        if len(shares) != len(baselines):
            _invalid()
        return tuple(c for c in candidates if c.bequest is not None and _qualifies(family, c, shares))
    result = calculate(family, rule_set)
    signature = (final_shares(result), result.refusal)
    changed = []
    for preset in candidates:
        result = calculate(family, preset)
        if (final_shares(result), result.refusal) != signature:
            changed.append(preset)
    return tuple(changed)
