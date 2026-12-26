"""The public relationship codes: the one source of them.

They are the engine's codes, except that the two the engine calls `uncle` and `son_of_uncle` say which uncle they
mean. The bare words are ambiguous in a request, so they are rejected with the codes they could stand for.
"""
import difflib

from engine.contracts.codes import RELATIONSHIPS

# Engine code -> public code, where the two differ.
RENAMED = {'uncle': 'full_paternal_uncle', 'son_of_uncle': 'son_of_full_paternal_uncle'}
PUBLIC_RELATIONSHIPS = tuple(RENAMED.get(code, code) for code in RELATIONSHIPS)
_ENGINE = {RENAMED.get(code, code): code for code in RELATIONSHIPS}

_UNCLES = ('full_paternal_uncle', 'paternal_uncle', 'maternal_uncle')
_COUSINS = ('son_of_full_paternal_uncle', 'son_of_paternal_uncle')
# Words that could mean more than one public code.
AMBIGUOUS = {
    'uncle': _UNCLES,
    'aunt': ('paternal_aunt', 'maternal_aunt'),
    'cousin': _COUSINS,
    'son_of_uncle': _COUSINS,
    'grandmother': ('paternal_grandmother', 'maternal_grandmother'),
    'grandparent': ('grandfather', 'maternal_grandfather', 'paternal_grandmother', 'maternal_grandmother'),
    'grandson': ('son_of_son', 'son_of_daughter'),
    'granddaughter': ('daughter_of_son', 'daughter_of_daughter'),
    'grandchild': ('son_of_son', 'daughter_of_son', 'son_of_daughter', 'daughter_of_daughter'),
    'child': ('son', 'daughter'),
    'parent': ('father', 'mother'),
    'spouse': ('husband', 'wife'),
    'sibling': ('brother', 'sister', 'paternal_brother', 'paternal_sister', 'maternal_brother', 'maternal_sister'),
    'half_brother': ('paternal_brother', 'maternal_brother'),
    'half_sister': ('paternal_sister', 'maternal_sister'),
    'nephew': ('son_of_brother', 'son_of_paternal_brother'),
}


class RelationshipError(ValueError):
    """`error` is `ambiguous_relationship` or `unknown_relationship`; `candidates` are public codes."""

    def __init__(self, error, candidates):
        super().__init__(error)
        self.error = error
        self.candidates = list(candidates)


def public_code(engine_code):
    return RENAMED.get(engine_code, engine_code)


def engine_code(term):
    """The engine's code for a public code. Anything else raises RelationshipError."""
    if term in _ENGINE:
        return _ENGINE[term]
    word = term.strip().lower().replace(' ', '_').replace('-', '_')
    if word in AMBIGUOUS:
        raise RelationshipError('ambiguous_relationship', AMBIGUOUS[word])
    close = difflib.get_close_matches(word, PUBLIC_RELATIONSHIPS, n=5)
    raise RelationshipError('unknown_relationship', close or PUBLIC_RELATIONSHIPS)
