"""Whether a later estate may owe an Obligatory bequest, which is only calculated for the first estate.

A law that gives the bequest gives it in every estate, so a later estate that may owe one is refused instead of
being divided without it. The Family seldom says who the other parent of a child is, so an unknown parentage counts
as possible: a refusal is safe, a wrong share is not. Nothing here reads a country or a preset id.
"""
from .placement import ANCHORS, ROOT

CHILDREN = ('son', 'daughter')
SONS_LINE = ('son_of_son', 'daughter_of_son', 'son_of_son_of_son', 'daughter_of_son_of_son')
DAUGHTERS_LINE = ('son_of_daughter', 'daughter_of_daughter')
GRANDCHILDREN = SONS_LINE + DAUGHTERS_LINE
# relationship to a deceased -> what a child of that person is to the same deceased
CHILD_OF = {anchor: frozenset(rel for link, rel in entries if link == 'child')
            for anchor, entries in ANCHORS.items() if anchor != ROOT}
CHILD_OF['husband'] = CHILD_OF['wife'] = frozenset(CHILDREN)


class _Kin:
    """Who is, or may be, a child of whom, from the lineage edges and every estate's own relationships."""

    def __init__(self, family):
        self.gender = {p.id: p.gender for p in family.persons}
        self.known = {}  # parent -> children
        self.possible = {}
        self.parents = {}  # child -> known parents
        for edge in family.edges:
            if edge.kind == 'parent_of':
                self._add(edge.from_, edge.to)
        views = [(e.deceased, {h.person: h.relationship for h in e.heirs}) for e in family.estates]
        views[0][1].update((p.id, p.relationship) for p in family.persons
                           if p.status == 'died_before_or_with' and p.relationship is not None)
        for deceased, relatives in views:
            for person, relationship in relatives.items():
                if relationship in CHILDREN:
                    self._add(deceased, person)
                elif relationship in ('father', 'mother'):
                    self._add(person, deceased)
        for deceased, relatives in views:
            for parent, relationship in relatives.items():
                for child, theirs in relatives.items():
                    if theirs in CHILD_OF.get(relationship, ()) and self._may_be(parent, child):
                        self.possible.setdefault(parent, set()).add(child)

    def _add(self, parent, child):
        self.known.setdefault(parent, set()).add(child)
        self.parents.setdefault(child, set()).add(parent)

    def _may_be(self, parent, child):
        """Not when another parent of the same gender is known. The root's gender is not in the family."""
        return parent != child and not any(
            other != parent and self.gender.get(other) == self.gender[parent] for other in self.parents.get(child, ()))

    def children(self, person):
        return self.known.get(person, set()) | self.possible.get(person, set())


def _limit(rules, gender):
    depth = rules['bequest_son_line_depth' if gender == 'male' else 'bequest_daughter_line_depth']
    return None if depth == 'unlimited' else depth


def _unpaid_below(kin, person, gone, receiving, limit, seen):
    """Whether a living descendant below a dead child, through dead ones only and within the depth, gets nothing."""
    if limit == 0:
        return False
    for child in kin.children(person) - seen:
        seen = seen | {child}
        if child not in gone:
            if child not in receiving:
                return True
        elif _unpaid_below(kin, child, gone, receiving, None if limit is None else limit - 1, seen):
            return True
    return False


def may_owe(family, rules, estate, allocations):
    """Whether the later `estate`, divided as `allocations`, may owe a bequest under the `bequest_*` rules."""
    kin = _Kin(family)
    gone = {family.root, *(p.id for p in family.persons if p.status == 'died_before_or_with'),
            *(e.deceased for e in family.estates if e.order <= estate.order)}
    receiving = {a.person for a in allocations if a.share > 0}
    lines = CHILDREN if rules['bequest_lines'] == 'sons_and_daughters' else ('son',)
    for child in kin.children(estate.deceased) & gone:
        # the root's gender is not in the family, so its line is the wider one
        genders = [kin.gender[child]] if child in kin.gender else ['male', 'female']
        for gender in genders:
            if ('son' if gender == 'male' else 'daughter') in lines and _unpaid_below(
                    kin, child, gone, receiving, _limit(rules, gender), {estate.deceased, child}):
                return True
    # a listed grandchild who gets nothing, and whose parent is not a living descendant in this estate
    relatives = {h.person: h.relationship for h in estate.heirs}
    listed = GRANDCHILDREN if len(lines) == 2 else SONS_LINE
    for person, relationship in relatives.items():
        if relationship in listed and person not in receiving and not any(
                relatives.get(parent) in CHILDREN + GRANDCHILDREN for parent in kin.parents.get(person, ())):
            return True
    return False
