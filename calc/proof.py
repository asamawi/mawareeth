"""The vocabulary of a proof: why each heir gets what they get, as stable codes, and the label of each code.

The engine (`engine/proof.py`) builds the proof from these codes, with no language in it, so the same family under
the same school always gives the same proof. Every code has a label in each language in the term catalog
(i18n/terms); whoever shows a proof attaches the labels in the reader's language.
"""
from django.utils import translation

import i18n

from . import schools

# What an heir's share rests on.
FIXED = 'fixed'
FIXED_AND_RESIDUARY = 'fixed_and_residuary'
RESIDUARY = 'residuary'
BLOCKED = 'blocked'
GRANDFATHER_BEST_OPTION = 'grandfather_best_option'
MUSHTARAKA = 'mushtaraka'
AKDARIYYA = 'akdariyya'
DISTANT_KIN = 'distant_kin'
RULES = (FIXED, FIXED_AND_RESIDUARY, RESIDUARY, BLOCKED, GRANDFATHER_BEST_OPTION, MUSHTARAKA, AKDARIYYA, DISTANT_KIN, 'obligatory_bequest',
         'grandfather_by_siblings_present', 'distant_kin_ranked', 'grandfather_malikiyya')
# The rules a verse can stand behind: the heir's own entitlement, not a pooled or blocked one.
VERSE_RULES = (FIXED, FIXED_AND_RESIDUARY, RESIDUARY)

CONDITIONS = (
    'male_descendant', 'female_descendant', 'descendant', 'no_descendant', 'siblings',
    'no_descendant_or_siblings', 'spouse_and_father', 'with_son', 'with_son_of_son', 'with_daughter',
    'with_brother', 'with_paternal_brother', 'with_grandfather', 'with_siblings', 'with_sister',
    'with_maternal_siblings', 'no_mother', 'single', 'several', 'estate_exhausted',
    'excluded_by_full_siblings', 'with_daughter_of_son', 'with_son_of_son_of_son', 'in_place_of_daughter',
    'in_place_of_father', 'in_place_of_mother', 'distant_class_1', 'distant_class_2', 'distant_class_4',
    'distant_class_4_equal',
)

BLOCKED_BY = (
    'male_descendant', 'descendant', 'father', 'grandfather', 'mother', 'son', 'daughters', 'brother',
    'sisters', 'paternal_brother', 'paternal_sister', 'son_of_brother', 'son_of_paternal_brother',
    'uncle', 'paternal_uncle', 'son_of_uncle', 'son_of_son', 'heirs', 'nearer_distant_kin', 'not_an_heir',
)

OPTIONS = ('muqasama', 'third_of_remainder', 'sixth_of_estate', 'residue_after_shares')

SCHOOL_RULES = schools.SCHOOL_RULES

STEPS = ('base', 'awl', 'radd', 'correction', 'unallocated', 'obligatory_bequest')

VERSES = {
    'father': '4:11', 'mother': '4:11', 'son': '4:11', 'daughter': '4:11',
    'husband': '4:12', 'wife': '4:12', 'maternal_brother': '4:12', 'maternal_sister': '4:12',
    'brother': '4:176', 'sister': '4:176', 'paternal_brother': '4:176', 'paternal_sister': '4:176',
}
VERSE_CODES = ('4:11', '4:12', '4:176')

# The relationship id of every engine heir class, as the API names them.
RELATIONSHIPS = {
    'Father': 'father', 'Mother': 'mother', 'Husband': 'husband', 'Wife': 'wife', 'Son': 'son',
    'Daughter': 'daughter', 'SonOfSon': 'son_of_son', 'DaughterOfSon': 'daughter_of_son',
    'GrandFather': 'grandfather', 'GrandMother': 'paternal_grandmother',
    'MaternalGrandMother': 'maternal_grandmother', 'Brother': 'brother', 'Sister': 'sister',
    'PaternalBrother': 'paternal_brother', 'PaternalSister': 'paternal_sister',
    'MaternalBrother': 'maternal_brother', 'MaternalSister': 'maternal_sister',
    'SonOfBrother': 'son_of_brother', 'SonOfPaternalBrother': 'son_of_paternal_brother',
    'Uncle': 'uncle', 'PaternalUncle': 'paternal_uncle', 'SonOfUncle': 'son_of_uncle',
    'SonOfPaternalUncle': 'son_of_paternal_uncle',
}

# Every code of each kind, which is what the labels must cover.
VOCABULARY = {
    'rule': RULES,
    'condition': CONDITIONS,
    'blocked_by': BLOCKED_BY,
    'school_rule': SCHOOL_RULES,
    'option': OPTIONS,
    'step': STEPS,
    'verse': VERSE_CODES,
}


def label(kind, code):
    """The label of a code in the active language, from the term catalog, or None for no code."""
    if code is None:
        return None
    if kind not in VOCABULARY or code not in VOCABULARY[kind]:
        raise KeyError(code)
    segment = 'quran_' + code.replace(':', '_') if kind == 'verse' else code
    return i18n.term(f'proof.{kind}.{segment}', translation.get_language())
