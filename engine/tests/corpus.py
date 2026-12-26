"""Families for tests that must hold for every family, without Django: the classical cases with their hand-checked
answers, every mix of the closest heirs, and a seeded sample of larger families.

A family is (sex of the deceased, [relationships]). The answers in frozen_answers.json were frozen from the retired
database calculation (see test_frozen_answers.py), so do not change the lists here without reading that file.
"""
import random
from fractions import Fraction as F
from itertools import product

from engine import school_rule_set
from engine.tests.test_core import FIXTURES, family

Father, Mother, Husband, Wife, Daughter, Son = 'father', 'mother', 'husband', 'wife', 'daughter', 'son'
Brother, Sister, GrandFather = 'brother', 'sister', 'grandfather'
GrandMother, MaternalGrandMother = 'paternal_grandmother', 'maternal_grandmother'
SonOfSon, DaughterOfSon = 'son_of_son', 'daughter_of_son'
PaternalSister, PaternalBrother = 'paternal_sister', 'paternal_brother'
MaternalSister, MaternalBrother = 'maternal_sister', 'maternal_brother'
SonOfBrother, SonOfPaternalBrother = 'son_of_brother', 'son_of_paternal_brother'
Uncle, PaternalUncle, SonOfUncle, SonOfPaternalUncle = 'uncle', 'paternal_uncle', 'son_of_uncle', 'son_of_paternal_uncle'

HANAFI, MALIKI, SHAFII, HANBALI, JAFARI = 'hanafi', 'maliki', 'shafii', 'hanbali', 'jafari'
SUNNI_SCHOOLS = (HANAFI, MALIKI, SHAFII, HANBALI)
ALL_SCHOOLS = SUNNI_SCHOOLS + (JAFARI,)
RULES = {school: school_rule_set(school) for school in ALL_SCHOOLS}

HEIR_SEX = {
    Father: 'M', Mother: 'F', Husband: 'M', Wife: 'F', Daughter: 'F', Son: 'M',
    Brother: 'M', Sister: 'F', GrandFather: 'M', GrandMother: 'F', MaternalGrandMother: 'F', SonOfSon: 'M',
    DaughterOfSon: 'F', PaternalSister: 'F', PaternalBrother: 'M', MaternalSister: 'F',
    MaternalBrother: 'M', SonOfBrother: 'M', SonOfPaternalBrother: 'M', Uncle: 'M',
    PaternalUncle: 'M', SonOfUncle: 'M', SonOfPaternalUncle: 'M',
}
ALL_HEIR_TYPES = list(HEIR_SEX)

# (title, schools, deceased sex, heirs, [expected fraction of the whole estate per heir] or a refusal reason code)
# The Malikiyya family, which only Maliki refuses.
MALIKIYYA = [Husband, Mother, GrandFather, MaternalBrother, MaternalBrother, PaternalBrother]

SCHOOL_FIXTURES = [
    ('grandfather, brother', (HANBALI,), 'M', [GrandFather, Brother], [F(1, 2), F(1, 2)]),
    ('grandfather, brother', (HANAFI,), 'M', [GrandFather, Brother], [F(1), F(0)]),
    ('grandfather, sister', (HANAFI,), 'M', [GrandFather, Sister], [F(1), F(0)]),
    ('grandfather, paternal brother', (HANAFI,), 'M', [GrandFather, PaternalBrother], [F(1), F(0)]),
    ('grandfather, paternal sister', (HANAFI,), 'M', [GrandFather, PaternalSister], [F(1), F(0)]),
    ('grandfather, paternal brother and sister', (HANAFI,), 'M',
     [GrandFather, PaternalBrother, PaternalSister], [F(1), F(0), F(0)]),
    ('wife, grandfather, brother', (HANAFI,), 'M', [Wife, GrandFather, Brother], [F(1, 4), F(3, 4), F(0)]),
    ('daughter, grandfather, sister', (HANAFI,), 'M', [Daughter, GrandFather, Sister], [F(1, 2), F(1, 2), F(0)]),
    ('no akdariyya', (HANAFI,), 'F', [Husband, Mother, GrandFather, Sister], [F(1, 2), F(1, 3), F(1, 6), F(0)]),
    ('no shared-sibling rule', (HANAFI,), 'F', [Husband, Mother, MaternalBrother, MaternalBrother, Brother],
     [F(1, 2), F(1, 6), F(1, 6), F(1, 6), F(0)]),
    ('radd, as Hanbali', (HANAFI,), 'M', [Wife, Mother, Daughter, Daughter, Daughter],
     [F(1, 8), F(7, 40), F(7, 30), F(7, 30), F(7, 30)]),
    ('grandfather, brother', (MALIKI, SHAFII), 'M', [GrandFather, Brother], [F(1, 2), F(1, 2)]),
    ('grandfather, sister, paternal brother, husband: pool under the half cap', (MALIKI, SHAFII, HANBALI), 'F',
     [Husband, GrandFather, Sister, PaternalBrother], [F(1, 2), F(1, 5), F(3, 10), F(0)]),
    ('grandfather, sister, paternal sister: pool equals the half cap', (MALIKI, SHAFII, HANBALI), 'M',
     [GrandFather, Sister, PaternalSister], [F(1, 2), F(1, 2), F(0)]),
    ('grandfather, two sisters, paternal brother: two-thirds cap', (MALIKI, SHAFII, HANBALI), 'M',
     [GrandFather, Sister, Sister, PaternalBrother], [F(1, 3), F(1, 3), F(1, 3), F(0)]),
    ('mushtaraka', (MALIKI, SHAFII), 'F', [Husband, Mother, MaternalBrother, MaternalBrother, Brother],
     [F(1, 2), F(1, 6), F(1, 9), F(1, 9), F(1, 9)]),
    ('mushtaraka, equal regardless of sex', (MALIKI, SHAFII), 'F',
     [Husband, GrandMother, MaternalBrother, MaternalSister, Brother, Sister],
     [F(1, 2), F(1, 6), F(1, 12), F(1, 12), F(1, 12), F(1, 12)]),
    ('no full brother, so no sharing, awl to 9', (MALIKI, SHAFII), 'F',
     [Husband, Mother, MaternalBrother, MaternalBrother, Sister], [F(3, 9), F(1, 9), F(1, 9), F(1, 9), F(3, 9)]),
    ('muqasama', (SHAFII,), 'F', MALIKIYYA,
     [F(1, 2), F(1, 6), F(1, 6), F(0), F(0), F(1, 6)]),
    ('malikiyya', (MALIKI,), 'F', MALIKIYYA,
     'malikiyya_disputed'),
    ('malikiyya with a grandmother', (MALIKI,), 'F',
     [Husband, GrandMother, GrandFather, MaternalBrother, MaternalBrother, PaternalBrother],
     'malikiyya_disputed'),
    ('one maternal brother is not the malikiyya', (MALIKI,), 'F',
     [Husband, Mother, GrandFather, MaternalBrother, PaternalBrother], [F(1, 2), F(1, 6), F(1, 6), F(0), F(1, 6)]),
    ('no paternal brother is not the malikiyya', (MALIKI,), 'F',
     [Husband, Mother, GrandFather, MaternalBrother, MaternalBrother], [F(1, 2), F(1, 6), F(1, 3), F(0), F(0)]),
    ('mother, daughter', (MALIKI, SHAFII), 'M', [Mother, Daughter], [F(1, 4), F(3, 4)]),
    ('wife, grandmother', (MALIKI, SHAFII), 'M', [Wife, GrandMother], [F(1, 4), F(3, 4)]),
    ('radd with a spouse, as Hanbali', (MALIKI, SHAFII), 'M', [Wife, Mother, Daughter, Daughter, Daughter],
     [F(1, 8), F(7, 40), F(7, 30), F(7, 30), F(7, 30)]),
    ('spouse alone', (MALIKI, SHAFII), 'M', [Wife], [F(1, 4)]),
    ('one grandmother and a son is not refused', (HANAFI, MALIKI, SHAFII), 'M', [GrandMother, Son], [F(1, 6), F(5, 6)]),
    ('mother blocks both grandmothers', SUNNI_SCHOOLS, 'M', [Mother, MaternalGrandMother, GrandMother, Son],
     [F(1, 6), F(0), F(0), F(5, 6)]),
    ('father, paternal and maternal grandmother', (HANBALI,), 'M', [Father, GrandMother, MaternalGrandMother],
     [F(5, 6), F(1, 12), F(1, 12)]),
    ('father blocks his mother', (HANAFI, MALIKI, SHAFII), 'M', [Father, GrandMother, MaternalGrandMother],
     [F(5, 6), F(0), F(1, 6)]),
    ('father, paternal grandmother', (HANBALI,), 'M', [Father, GrandMother], [F(5, 6), F(1, 6)]),
    ('father, paternal grandmother', (HANAFI, MALIKI, SHAFII), 'M', [Father, GrandMother], [F(1), F(0)]),
    ('father, maternal grandmother', SUNNI_SCHOOLS, 'M', [Father, MaternalGrandMother], [F(5, 6), F(1, 6)]),
    ('both grandmothers share one sixth', SUNNI_SCHOOLS, 'M', [GrandMother, MaternalGrandMother, Son],
     [F(1, 12), F(1, 12), F(5, 6)]),
    ('grandfather does not block the grandmother', SUNNI_SCHOOLS, 'M', [GrandFather, GrandMother], [F(5, 6), F(1, 6)]),
    ('grandfather does not block the maternal grandmother', SUNNI_SCHOOLS, 'M',
     [GrandFather, MaternalGrandMother], [F(5, 6), F(1, 6)]),
    ('wife, maternal grandmother', (HANAFI, HANBALI), 'M', [Wife, MaternalGrandMother], [F(1, 4), F(3, 4)]),
    ('wife, maternal grandmother', (MALIKI, SHAFII), 'M', [Wife, MaternalGrandMother], [F(1, 4), F(3, 4)]),
    ('mushtaraka with both grandmothers', (MALIKI, SHAFII), 'F',
     [Husband, MaternalGrandMother, GrandMother, MaternalBrother, MaternalBrother, Brother],
     [F(1, 2), F(1, 12), F(1, 12), F(1, 9), F(1, 9), F(1, 9)]),
    ('malikiyya with a maternal grandmother', (MALIKI,), 'F',
     [Husband, MaternalGrandMother, GrandFather, MaternalBrother, MaternalBrother, PaternalBrother],
     'malikiyya_disputed'),
    ('jafari', (JAFARI,), 'M', [Son], 'school_not_supported'),
]

MUADDA_FIXTURES = [
    ('full brother', [GrandFather, Brother, PaternalBrother, PaternalSister],
     [F(1, 3), F(2, 3), F(0), F(0)]),
    ('sister with a daughter', [Daughter, GrandFather, Sister, PaternalSister],
     [F(1, 2), F(1, 4), F(1, 4), F(0)]),
    ("sisters with a son's daughter", [DaughterOfSon, GrandFather, Sister, Sister, PaternalBrother],
     [F(1, 2), F(1, 6), F(1, 6), F(1, 6), F(0)]),
]

# The families the proof and table tests write out.
LITERAL_FAMILIES = [
    ('M', [GrandFather, Sister, PaternalBrother]),
    ('M', [Wife, Son]),
    ('M', [GrandFather, Brother]),
    ('M', [Wife, Wife, Son, Son, Son]),
    ('M', [Father, Daughter]),
    ('F', [Husband, Daughter, Daughter, Father, Mother]),
    ('M', [GrandFather, Brother, PaternalBrother]),
    ('F', [Husband, Mother, GrandFather, Sister]),
    ('M', [Son]),
    ('M', [Wife, Wife, Son]),
    ('M', [GrandFather, Brother, Brother, Brother, Brother]),
    ('F', [Husband, Mother, GrandFather, Brother, Brother, Brother]),
    ('M', [Wife, Mother, Daughter, Daughter, Daughter]),
    ('M', [Wife, GrandMother]),
    ('M', [Father, GrandMother, MaternalGrandMother]),
    ('F', [Husband, Sister, Sister]),
    ('M', [Mother, Daughter]),
    ('M', [Wife]),
    ('M', [Wife, Daughter]),
    ('M', [Wife, Mother, Daughter]),
    ('F', [Husband, Mother, MaternalBrother, MaternalSister, Brother]),
    ('F', [Mother, Daughter]),
    ('F', [Father, Daughter]),
    ('M', [Wife, Son, Son, Son]),
    ('M', [Father, Son, Brother]),
]


def build_family(_sex, types):
    """The Family of `types`, with ids h0..hn in order of entry. The deceased has no sex in a Family."""
    return family(types)


def family_types(rng, deceased_sex):
    """A random family, with only as many of each heir as the model allows."""
    types = []
    for cls in ALL_HEIR_TYPES:
        if (cls is Husband and deceased_sex != 'F') or (cls is Wife and deceased_sex != 'M'):
            continue
        if rng.random() > 0.3:
            continue
        if cls in (Father, Mother, Husband, GrandFather):
            count = 1
        elif cls is Wife:
            count = rng.randint(1, 4)
        else:
            count = rng.randint(1, 3)
        types += [cls] * count
    return types


def families():
    """Every type on its own and in a few common contexts, plus random families."""
    rng = random.Random(20261107)
    found = []
    for cls in ALL_HEIR_TYPES:
        sex = 'F' if cls is Husband else 'M'
        spouse = Wife if sex == 'M' else Husband
        for context in ([], [Mother], [Father, Mother], [Daughter, Daughter], [GrandFather], [spouse]):
            if cls in context:
                continue
            found.append((sex, [cls] + context))
        if cls not in (Father, Mother, Husband, GrandFather):
            found.append((sex, [cls, cls]))
    found.append(('M', [Wife] * 4))
    for _ in range(200):
        sex = rng.choice('MF')
        types = family_types(rng, sex)
        if types:
            found.append((sex, types))
    return found


def core_families():
    """Every mix of spouses, parents and up to three sons and three daughters."""
    spouses = [('M', count, 0) for count in range(5)] + [('F', 0, 0), ('F', 0, 1)]
    found = []
    for sex, wives, husband in spouses:
        for father, mother, sons, daughters in product((0, 1), (0, 1), range(4), range(4)):
            types = ([Wife] * wives + [Husband] * husband + [Father] * father + [Mother] * mother
                     + [Son] * sons + [Daughter] * daughters)
            if types:
                found.append((sex, types))
    return found


def fixture_families():
    """The hand-checked families and those of the proof and table tests, each once."""
    found = [('F' if Husband in types else 'M', types)
             for types in ([relationship for relationship, _share in expected] for _title, expected in FIXTURES)]
    found += [(sex, list(types)) for _title, _schools, sex, types, _expected in SCHOOL_FIXTURES]
    found += [('M', list(types)) for _title, types, _expected in MUADDA_FIXTURES]
    found += LITERAL_FAMILIES
    return list({(sex, tuple(types)): (sex, types) for sex, types in found}.values())


def core_family_reference(wives, husband, father, mother, sons, daughters):
    """The expected whole-group shares of a family of spouses, parents and children.

    Written separately from the engine, so that the two can only agree by being right. It
    follows the Hanbali position: awl, radd to non-spouse sharers, and Umariyyatan.
    """
    has_child = sons + daughters > 0
    fixed = {}
    if husband:
        fixed[Husband] = F(1, 4) if has_child else F(1, 2)
    if wives:
        fixed[Wife] = F(1, 8) if has_child else F(1, 4)
    spouse = sum(fixed.values(), F(0))
    if mother:
        if has_child:
            fixed[Mother] = F(1, 6)
        elif spouse and father:
            fixed[Mother] = (1 - spouse) / 3
        else:
            fixed[Mother] = F(1, 3)
    if father and has_child:
        fixed[Father] = F(1, 6)
    if daughters and not sons:
        fixed[Daughter] = F(1, 2) if daughters == 1 else F(2, 3)
    total = sum(fixed.values(), F(0))
    if total > 1:
        fixed = {cls: share / total for cls, share in fixed.items()}
        total = F(1)
    remainder = 1 - total
    shares = dict(fixed)
    if remainder:
        if sons:
            unit = remainder / (2 * sons + daughters)
            shares[Son] = 2 * unit * sons
            if daughters:
                shares[Daughter] = unit * daughters
        elif father:
            shares[Father] = shares.get(Father, F(0)) + remainder
        else:
            sharers = {cls: share for cls, share in fixed.items() if cls not in (Husband, Wife)}
            base = sum(sharers.values(), F(0))
            for cls, share in sharers.items():
                shares[cls] = share + remainder * share / base
    return shares
