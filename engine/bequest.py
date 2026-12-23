"""The Obligatory bequest (wasiyya wajiba): one pure step before the first estate is divided.

It runs only for a rule set that carries the `bequest_*` rules (`RuleSet.bequest`). It finds the branches of
children who died before or with the Deceased and the descendants who qualify, sizes each branch from the
share its root would have inherited, caps the total, applies gifts and voluntary bequests, splits, and scales
the ordinary solution of the first estate down to what is left. The core only calls `apply`. Nothing here
reads a country, a preset id or a database: every position is a rule value.
"""
from dataclasses import dataclass, replace
from fractions import Fraction
from math import lcm
from types import MappingProxyType

from .contracts.values import MAX_SAFE
from .contracts.result import Param, Result, Step, Stage, Allocation
from .kinship import is_impossible
from .proof import fraction_body
from .single import Refused, solve

STEP = 'obligatory_bequest'
# The rounding unit (1/OFFSET_UNIT of the estate) used when the exact gifts and bequests overflow the safe bound.
OFFSET_UNIT = 10000
# The offsets values that credit gifts and voluntary bequests and top up a shortfall; the second also refuses a
# voluntary bequest above the beneficiary's part, because the heirs' approval of the excess is not modelled. The
# third credits only what a beneficiary was given: a gift to the dead parent is neither asked for nor deducted.
OWN_ONLY = 'credit_own_and_top_up'
OFFSETS = ('credit_and_top_up', 'credit_and_top_up_with_approval', OWN_ONLY)
APPROVAL = 'credit_and_top_up_with_approval'
# What the deceased's first-estate relatives are to a branch root in the root's own estate (phase 1 of two_phase),
# whatever the deceased's gender: the deceased's other children are the root's full siblings.
SIBLING_OF_ROOT = {'son': 'brother', 'daughter': 'sister', 'son_of_son': 'son_of_brother'}
# Relatives with no code relative to the root that are still ignored under `distant_kin = excluded`: a brother's
# daughter and a sister's children are distant kin of the root.
DISTANT_TO_ROOT = ('daughter_of_son', 'son_of_daughter', 'daughter_of_daughter')
CAPS = {'one_third': Fraction(1, 3)}
# The relationships a child of a branch node can have, by the node's own relationship.
LINEAGE = {
    'son': ('son_of_son', 'daughter_of_son'),
    'daughter': ('son_of_daughter', 'daughter_of_daughter'),
    'son_of_son': ('son_of_son_of_son', 'daughter_of_son_of_son'),
}
# The proof keys of the evidence, in order, with the `bequest_*` rule each rests on.
PROOF_KEYS = (('eligibility', 'bequest_lines'), ('hypothetical_share', 'bequest_method'), ('cap', 'bequest_cap'),
              ('offset', 'bequest_offsets'), ('split', 'bequest_split'), ('remainder', 'bequest_competing'))


class UnsafeBequestFraction(RuntimeError):
    """The bequest numbers exceed the safe-integer bound even after rounding: an internal error, not a refusal."""


def _invalid():
    return Refused('invalid_family')


class _Node:
    """A person in a branch: an inner node (died before or with) holds `children`; a leaf is living."""
    __slots__ = ('id', 'male', 'children')

    def __init__(self, person, children=None):
        self.id = person.id
        self.male = person.gender == 'male'
        self.children = children

    def with_children(self, children):
        copy = _Node.__new__(_Node)
        copy.id, copy.male, copy.children = self.id, self.male, children
        return copy


def _children_map(family):
    found = {}
    for edge in {(e.from_, e.to) for e in family.edges if e.kind == 'parent_of'}:
        found.setdefault(edge[0], []).append(edge[1])
    for value in found.values():
        value.sort()
    return found


def _roots(family, rules):
    wanted = ('son', 'daughter') if rules['bequest_lines'] == 'sons_and_daughters' else ('son',)
    return sorted((p for p in family.persons if p.status == 'died_before_or_with' and p.relationship in wanted),
                  key=lambda p: p.id)


def possible_beneficiaries(family, rule_set):
    """Everyone below a possible branch root: a superset of those who can receive, for a first look at
    who may have a later estate."""
    children = _children_map(family)
    found, queue = set(), [p.id for p in _roots(family, rule_set.bequest)]
    while queue:
        for child in children.get(queue.pop(), ()):
            if child not in found:
                found.add(child)
                queue.append(child)
    return found


def _limit(rules, line):
    depth = rules['bequest_son_line_depth' if line == 'son' else 'bequest_daughter_line_depth']
    return None if depth == 'unlimited' else depth


def _kept(nodes):
    kept = []
    for node in nodes:
        if node.children is None:
            kept.append(node)
        else:
            below = _kept(node.children)
            if below:
                kept.append(node.with_children(below))
    return kept


def _leaves(nodes):
    for node in nodes:
        if node.children is None:
            yield node
        else:
            yield from _leaves(node.children)


def _split(nodes, amount, rules, out):
    weights = [(2 if node.male else 1) if rules['bequest_split'] == 'male_double' else 1 for node in nodes]
    total = sum(weights)
    for node, weight in zip(nodes, weights):
        part = amount * weight / total
        if node.children is None:
            out[node.id] = part
        else:
            _split(node.children, part, rules, out)


def _spouses(family, people, root):
    found = set()
    for edge in family.edges:
        if edge.kind == 'spouse_of' and root.id in (edge.from_, edge.to):
            other = people.get(edge.to if edge.from_ == root.id else edge.from_)
            if other is not None and other.status != 'died_before_or_with':
                found.add(other.id)
    return sorted(found)


def _below(children, root):
    """Everyone under the root by `parent_of` edges."""
    found, queue = set(), [root]
    while queue:
        for child in children.get(queue.pop(), ()):
            if child not in found:
                found.add(child)
                queue.append(child)
    return found


def _others(family, root, spouses, tree, rule_set, below):
    """The first estate's heirs placed relative to the root, as heirs of the root's own hypothetical estate:
    the deceased's husband or wife is the root's father or mother, the deceased's parents the root's grandparents,
    and the deceased's other children the root's siblings. Raises `Refused` for a family that cannot be placed."""
    heirs = [h for h in family.estates[0].heirs if h.person not in below and h.person not in spouses
             and h.person != root.id]
    heirs.sort(key=lambda h: h.person)
    wives = [h for h in heirs if h.relationship == 'wife']
    if len(wives) > 1:
        raise _invalid()  # which wife is the root's mother is not known
    # the family holds no gender for the deceased: a wife means a male deceased, a husband a female one
    gender = 'male' if wives else ('female' if any(h.relationship == 'husband' for h in heirs) else None)
    male_child = any(child.male for child in tree)
    distant_ignored = rule_set.rules['distant_kin'] == 'excluded'
    entries = []
    for heir in heirs:
        relationship = heir.relationship
        if relationship == 'husband':
            entries.append((heir.person, 'father'))
        elif relationship == 'wife':
            entries.append((heir.person, 'mother'))
        elif relationship in ('father', 'mother'):
            if gender is None:
                raise _invalid()  # the root's grandparents depend on a gender the family does not hold
            male = gender == 'male'
            entries.append((heir.person, ('grandfather' if male else 'maternal_grandfather') if relationship == 'father'
                            else ('paternal_grandmother' if male else 'maternal_grandmother')))
        elif relationship in SIBLING_OF_ROOT:
            entries.append((heir.person, SIBLING_OF_ROOT[relationship]))
        elif male_child or (distant_ignored and relationship in DISTANT_TO_ROOT):
            continue  # a relative the root's own estate has no code for, shut out by a son or not an heir
        else:
            raise _invalid()
    return entries


def _factor(family, people, root, children, rule_set, below=frozenset()):
    """The descendants' total in the root's own hypothetical estate (phase 1): its spouses, its kept children
    and the deceased's other heirs placed relative to the root."""
    entries = []
    spouses = _spouses(family, people, root)
    for spouse in spouses:
        gender = people[spouse].gender
        if gender == root.gender:
            raise _invalid()
        entries.append((spouse, 'wife' if gender == 'female' else 'husband'))
    for child in children:
        entries.append((child.id, 'son' if child.male else 'daughter'))
    entries.extend(_others(family, root, set(spouses), children, rule_set, below))
    counts = {}
    for _person, relationship in entries:
        counts[relationship] = counts.get(relationship, 0) + 1
    if is_impossible(counts, root.gender):
        raise _invalid()
    solved = solve(entries, rule_set.rules)
    return sum((solved.final[child.id] for child in children), Fraction(0))


def _amounts(family, amount, unit=None):
    """Gift and voluntary bequest fractions of the estate per person (nonzero entries only). With `unit`, each
    person's summed gift and summed bequest is rounded half up to the nearest 1/unit of the estate."""
    sums = ({}, {})
    for source, target in ((family.gifts, sums[0]), (family.bequests, sums[1])):
        for item in source:
            if item.amount_minor:
                target[item.branch] = target.get(item.branch, 0) + item.amount_minor
    if unit is None:
        return tuple({k: Fraction(v, amount) for k, v in target.items()} for target in sums)
    return tuple({k: Fraction((2 * v * unit + amount) // (2 * amount), unit) for k, v in target.items()}
                 for target in sums)


def _discover(family, rule_set, non_blocked):
    """The branches the step grows: (roots, branches, beneficiaries, excluded). `non_blocked` maps each
    first-estate heir to whether they count as an heir (`_counted_heirs`). Raises `Refused` for a bad lineage."""
    rules = rule_set.bequest
    people = {p.id: p for p in family.persons}
    children = _children_map(family)
    roots = _roots(family, rules)
    seen = {p.id for p in roots}
    excluded = []

    def forbid(person, root):
        queue = [person]
        while queue:
            parent = queue.pop()
            for child in children.get(parent, ()):
                if (child in seen or child not in people
                        or people[child].relationship not in LINEAGE.get(people[parent].relationship, ())):
                    raise _invalid()
                seen.add(child)
                excluded.append({'person': child, 'branch': root, 'reason': 'ancestor'})
                queue.append(child)

    def grow(parent, depth, root, limit):
        nodes = []
        for child in children.get(parent.id, ()):
            person = people.get(child)
            if child in seen or person is None or person.relationship not in LINEAGE.get(parent.relationship, ()):
                raise _invalid()
            seen.add(child)
            if person.status == 'died_before_or_with':
                nodes.append(_Node(person, grow(person, depth + 1, root, limit)))
                continue
            heir = non_blocked.get(child, False)
            if heir and rules['bequest_excluded_if_heir']:
                excluded.append({'person': child, 'branch': root, 'reason': 'heir'})
            elif limit is not None and depth + 1 > limit:
                excluded.append({'person': child, 'branch': root, 'reason': 'depth'})
            elif heir:
                raise _invalid()
            else:
                nodes.append(_Node(person))
            forbid(child, root)
        return nodes

    branches = []
    for root in roots:
        tree = _kept(grow(root, 0, root.id, _limit(rules, root.relationship)))
        if tree:
            branches.append((root, tree))
    excluded.sort(key=lambda item: (item['branch'], item['person']))
    beneficiaries = []
    for _root, tree in branches:
        beneficiaries.extend(node.id for node in _leaves(tree))
    return roots, branches, beneficiaries, excluded


@dataclass(frozen=True)
class OffsetFact:
    """One offset the family must answer: a lifetime `gift` or a voluntary `bequest` for a person."""
    kind: str
    person: str


def _asked(branches, rules):
    asked = []
    for root, tree in branches:
        if rules['bequest_offsets'] != OWN_ONLY:
            asked.append(OffsetFact('gift', root.id))
        for leaf in sorted(_leaves(tree), key=lambda node: node.id):
            asked.append(OffsetFact('gift', leaf.id))
            asked.append(OffsetFact('bequest', leaf.id))
    return tuple(asked)


def _counted_heirs(allocations, rules):
    """Who counts as an heir. Under `if_share`, an unblocked heir whom the fixed shares leave with nothing does not."""
    if_share = rules['bequest_excluded_if_heir'] == 'if_share'
    return {a.person: a.rule != 'blocked' and (a.share > 0 or not if_share) for a in allocations}


def _ordinary_heirs(family, rule_set):
    from . import core  # core imports this module: the ordinary solve is needed only here
    people = {p.id: p for p in family.persons}
    estate = family.estates[0]
    evaluation = core._solve_estate(estate, rule_set, core._places(estate, people, family.edges))
    return _counted_heirs(evaluation.result.allocations, rule_set.bequest)


def offset_facts(family, rule_set):
    """The gifts and voluntary bequests the rule set asks the family for, in a fixed order; () when none."""
    if rule_set.bequest is None or rule_set.bequest['bequest_offsets'] not in OFFSETS:
        return ()
    from .facts import facts_refusal
    if facts_refusal(family, rule_set) not in (None, 'facts_required'):
        return ()  # an answered fact already refuses the family: no offsets are worth asking
    from . import core
    try:
        if core.later_estate_may_owe(family, rule_set):
            return ()  # refused whatever the offsets are
        _roots_found, branches, _beneficiaries, _excluded = _discover(
            family, rule_set, _ordinary_heirs(family, rule_set))
    except Refused:
        return ()
    return _asked(branches, rule_set.bequest)


def apply(family, rule_set, ordinary, proof, places_for):
    """The first estate's Result and proof with the Obligatory bequest taken out first.

    `ordinary` is the Result of the first estate's heirs alone; `places_for` maps a list of (person,
    relationship) to the places of its distant descendants. Raises `Refused` with an existing reason."""
    rules = rule_set.bequest
    people = {p.id: p for p in family.persons}
    estate = family.estates[0]
    heirs = [(h.person, h.relationship) for h in estate.heirs]
    non_blocked = _counted_heirs(ordinary.allocations, rules)
    roots, branches, beneficiaries, excluded = _discover(family, rule_set, non_blocked)
    nonzero = [item for item in (*family.gifts, *family.bequests) if item.amount_minor]
    if not branches:
        if nonzero:  # with no kept branch there is no valid recipient
            raise _invalid()
        if not roots:
            return ordinary, proof
        evidence = _evidence(rules, Fraction(0), [], [], excluded)
        return ordinary, dict(proof, obligatory_bequest=evidence)

    # gifts and voluntary bequests: who may receive, and what the estate amount must be
    gifts, voluntary = {}, {}
    if nonzero:
        if rules['bequest_offsets'] == 'none':
            raise _invalid()
        recipients = set(beneficiaries)
        given = recipients if rules['bequest_offsets'] == OWN_ONLY else recipients | {r.id for r, _ in branches}
        if any(item.branch not in given for item in family.gifts if item.amount_minor):
            raise _invalid()
        if any(item.branch not in recipients for item in family.bequests if item.amount_minor):
            raise _invalid()
        if family.estate.amount_minor is None:
            raise Refused('facts_required')
        if family.estate.amount_minor == 0:
            raise _invalid()
        gifts, voluntary = _amounts(family, family.estate.amount_minor)
    if rules['bequest_offsets'] in OFFSETS:
        answered = ({('gift', item.branch) for item in family.gifts}
                    | {('bequest', item.branch) for item in family.bequests})
        if any((fact.kind, fact.person) not in answered for fact in _asked(branches, rules)):
            raise Refused('facts_required')  # a missing entry is unknown, never zero

    exact = _compute(rules, rule_set, heirs, branches, beneficiaries, excluded, family, people, ordinary, places_for,
                     gifts, voluntary)
    if _is_safe(*exact):
        return exact[0], dict(proof, obligatory_bequest=exact[1])
    if not nonzero:
        raise UnsafeBequestFraction('the bequest fractions exceed the safe integer bound')
    gifts, voluntary = _amounts(family, family.estate.amount_minor, OFFSET_UNIT)
    result, evidence = _compute(rules, rule_set, heirs, branches, beneficiaries, excluded, family, people, ordinary,
                                places_for, gifts, voluntary)
    if not _is_safe(result, evidence):
        raise UnsafeBequestFraction('the bequest fractions exceed the safe integer bound')
    evidence['offsets_rounded'] = {'numerator': 1, 'denominator': OFFSET_UNIT}
    return result, dict(proof, obligatory_bequest=evidence)


def _numbers(value):
    if isinstance(value, dict):
        if set(value) == {'numerator', 'denominator'}:
            yield value['numerator']
            yield value['denominator']
            return
        value = value.values()
    elif not isinstance(value, (list, tuple)):
        return
    for item in value:
        yield from _numbers(item)


def _is_safe(result, evidence):
    """True when every number `apply` emits (allocation shares, base, bequest, remainder, unallocated and every
    fraction body of the evidence) is within the contract's safe-integer bound."""
    values = [result.unallocated, *(a.share for a in result.allocations)]
    numbers = [n for v in values for n in (v.numerator, v.denominator)]
    for param in result.steps[0].params.values():
        if isinstance(param.value, Fraction):
            numbers.extend((param.value.numerator, param.value.denominator))
        elif isinstance(param.value, int):
            numbers.append(param.value)
    numbers.extend(_numbers(evidence))
    return all(abs(n) <= MAX_SAFE for n in numbers)


def _compute(rules, rule_set, heirs, branches, beneficiaries, excluded, family, people, ordinary, places_for,
             gifts, voluntary):
    # the share each root would have inherited, if alive
    entries = heirs + [(root.id, root.relationship) for root, _ in branches]
    solved = solve(entries, rule_set.rules, places_for(entries))
    cap = CAPS[rules['bequest_cap']]
    hypothetical = {root.id: solved.final[root.id] for root, _ in branches}
    factor = {}
    if rules['bequest_method'] == 'two_phase':
        children = _children_map(family)
        factor = {root.id: _factor(family, people, root, tree, rule_set, _below(children, root.id))
                  for root, tree in branches}
    sized = {key: value * factor.get(key, 1) for key, value in hypothetical.items()}
    total = sum(sized.values(), Fraction(0))
    scale = cap / total if total > cap else Fraction(1)

    entitlement, branch_of, rows = {}, {}, []
    for root, tree in branches:
        capped = sized[root.id] * scale
        offset = min(capped, gifts.get(root.id, Fraction(0)))
        part = {}
        _split(tree, capped - offset, rules, part)
        for person in part:
            branch_of[person] = root.id
        entitlement.update(part)
        rows.append({'root': root.id, 'line': root.relationship, 'hypothetical': fraction_body(hypothetical[root.id]),
                     'factor': None if root.id not in factor else fraction_body(factor[root.id]),
                     'capped': fraction_body(capped), 'offset': fraction_body(offset)})

    if rules['bequest_offsets'] == APPROVAL and any(
            voluntary.get(p, Fraction(0)) > max(Fraction(0), entitlement[p] - gifts.get(p, Fraction(0)))
            for p in beneficiaries):
        raise _invalid()  # the heirs' approval of a bequest above the part is not modelled

    credit, top_up, pay = {}, {}, {}
    for person in beneficiaries:
        credit[person] = gifts.get(person, Fraction(0)) + voluntary.get(person, Fraction(0))
        top_up[person] = max(Fraction(0), entitlement[person] - credit[person])
        pay[person] = voluntary.get(person, Fraction(0)) + top_up[person]
    paid = sum(pay.values(), Fraction(0))
    if paid > cap:
        competing = rules['bequest_competing']
        if competing == 'refused':
            raise Refused('facts_required')
        if competing == 'obligatory_first':
            due = {p: max(Fraction(0), entitlement[p] - gifts.get(p, Fraction(0))) for p in beneficiaries}
            over = {p: pay[p] - due[p] for p in beneficiaries}
            shrink = (cap - sum(due.values(), Fraction(0))) / sum(over.values(), Fraction(0))
            pay = {p: due[p] + over[p] * shrink for p in beneficiaries}
        else:
            pay = {p: pay[p] * cap / paid for p in beneficiaries}
    bequest = sum(pay.values(), Fraction(0))

    people_rows = [{'person': p, 'branch': branch_of[p], 'split': fraction_body(entitlement[p]),
                    'credit': fraction_body(credit[p]), 'top_up': fraction_body(top_up[p]),
                    'voluntary': fraction_body(voluntary.get(p, Fraction(0))), 'final': fraction_body(pay[p])}
                   for p in beneficiaries]
    evidence = _evidence(rules, bequest, rows, people_rows, excluded)

    # the remainder: the ordinary answer scaled down, the bequest in place of a blocked heir's row
    remainder = 1 - bequest
    shares = []
    for allocation in ordinary.allocations:
        if allocation.person in pay:
            shares.append((allocation, pay[allocation.person]))
        else:
            shares.append((allocation, allocation.share * remainder))
    in_list = {a.person for a in ordinary.allocations}
    unallocated = ordinary.unallocated * remainder
    base = lcm(1, unallocated.denominator, *(share.denominator for _a, share in shares),
               *(pay[p].denominator for p in beneficiaries if p not in in_list))
    allocations = []
    for allocation, share in shares:
        if allocation.person in pay:
            allocations.append(_bequest_row(allocation.person, share, base))
        elif allocation.kind == 'blocked':
            allocations.append(replace(allocation, share=share))
        else:
            allocations.append(replace(allocation, share=share, stage=Stage(STEP, base)))
    for person in beneficiaries:
        if person not in in_list:
            allocations.append(_bequest_row(person, pay[person], base))
    step = Step(STEP, MappingProxyType({'base': Param('int', base), 'bequest': Param('fraction', bequest),
                                       'remainder': Param('fraction', remainder)}))
    result = Result(ordinary.version, ordinary.school, 'calculated', None, tuple(allocations), unallocated,
                    (step, *ordinary.steps), ())
    return result, evidence


def _bequest_row(person, share, base):
    return Allocation(person, 'bequest', share, Stage(STEP, base), STEP, None, None, None, None, ())


def _evidence(rules, bequest, branches, beneficiaries, excluded):
    return {
        'method': rules['bequest_method'],
        'cap': fraction_body(CAPS[rules['bequest_cap']]),
        'bequest': fraction_body(bequest),
        'branches': branches,
        'beneficiaries': beneficiaries,
        'excluded': list(excluded),
        'proof': [{'key': key, 'citation': citation} for key, citation in PROOF_KEYS],
    }
