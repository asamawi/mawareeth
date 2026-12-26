"""Which Country rule keys decided an evidence heir, and the sources that cite them.

Reads only the evidence codes the engine already tags (`school_rule`, `rule`, `blocked_by`) and the preset's raw
`citations` map the caller passes in. It never reads the registry and never calls the engine."""
import i18n
from engine.rule_set import ALL_RULE_SCHEMA

from .money import PresentationError

GAP_PROVISION = 'gap_provision'
# Statutes whose gap provision names no School, so the default School is the app's choice, each with the sentence
# that says so in the article's own terms.
_NO_SCHOOL_STATUTES = {
    'sa_psl_m73': 'citation.gap_provision_no_school',
    'dz_family_code_84_11': 'citation.gap_provision_sharia',
    'ae_personal_status_41_2024': 'citation.gap_provision_sharia_suitable',
}
# The reasons that name the Schools holding a rule. Where the Country's own statute states the rule, each has a
# sentence that names no School, under `proof.school_rule_statute`.
_STATUTE_REASONS = {
    'grandfather_blocks_siblings': 'grandfather_blocks_siblings',
    'grandfather_shares_with_siblings': 'grandfather_shares_with_all_siblings',
    'mushtaraka': 'mushtaraka',
    'no_mushtaraka': 'no_mushtaraka',
    'father_blocks_his_mother': 'father_blocks_his_mother',
    'grandmother_inherits_with_her_son': 'grandmother_inherits_with_her_son',
}
# A statute under which the rule has a narrower meaning: the UAE grandfather shares only with the sister of akdariyya.
_NARROWER_REASONS = {
    ('ae_personal_status_41_2024', 'grandfather_shares_with_siblings'): 'grandfather_shares_with_siblings',
}
_RADD_REASONS = ('radd', 'radd_later_scholars')
_SCHOOL_RULE_KEYS = {
    'grandfather_blocks_siblings': 'grandfather_with_siblings',
    'grandfather_shares_with_siblings': 'grandfather_with_siblings',
    'mushtaraka': 'mushtaraka',
    'no_mushtaraka': 'mushtaraka',
    'father_blocks_his_mother': 'father_blocks_his_mother',
    'grandmother_inherits_with_her_son': 'father_blocks_his_mother',
    'radd_later_scholars': 'radd_position',
}
# The bequest rules a beneficiary's own evidence rests on (the group steps cite the others).
BEQUEST_KEYS = ('bequest_lines', 'bequest_cap', 'bequest_split')


def has_radd(allocations):
    """Whether the remainder of an estate was returned to some of its heirs."""
    return any(a.school_rule in _RADD_REASONS for a in allocations)


def used_keys(allocation, relationship, radd=False):
    """The rule keys an heir's evidence shows, deduplicated and in `RULE_SCHEMA` order. `radd` says that the
    remainder of the heir's estate was returned: a spouse left out of it rests on the spouse rule too."""
    found = set()
    code = allocation.school_rule
    if code == 'radd':
        found.add('spouse_radd' if relationship in ('husband', 'wife') else 'radd_position')
    elif code in _SCHOOL_RULE_KEYS:
        found.add(_SCHOOL_RULE_KEYS[code])
    if radd and code is None and relationship in ('husband', 'wife'):
        found.add('spouse_radd')
    if allocation.rule in ('akdariyya', 'distant_kin'):
        found.add(allocation.rule)
    if allocation.rule == 'distant_kin_ranked':
        found.add('distant_kin')
    if allocation.rule == 'grandfather_malikiyya':
        found.add('malikiyya_disputed')
    elif allocation.rule == 'grandfather_by_siblings_present' or allocation.condition == 'with_grandfather':
        found.add('grandfather_with_siblings')
    if allocation.rule == 'obligatory_bequest':
        found.update(BEQUEST_KEYS)
    # `heirs` marks only a distant relative shut out by nearer heirs or a spouse
    if allocation.blocked_by in ('heirs', 'nearer_distant_kin', 'not_an_heir'):
        found.add('distant_kin')
    return [key for key in ALL_RULE_SCHEMA if key in found]


def school_rule_text(locale, code, citations):
    """The reason of a school rule code where the Country's statute states the rule itself, or None for the
    usual text, which names the Schools that hold it."""
    if code not in _STATUTE_REASONS:
        return None
    # a version that rests the deciding rule on a School's gap still credits that School
    deciding = (citations or {}).get(_SCHOOL_RULE_KEYS[code])
    if not isinstance(deciding, dict) or 'statute_id' not in deciding:
        return None
    reason = _NARROWER_REASONS.get((deciding['statute_id'], code), _STATUTE_REASONS[code])
    return i18n.term(f'proof.school_rule_statute.{reason}', locale)


def _statute(locale, citation):
    return i18n.term('citation.statute', locale).format(
        statute=i18n.term(f"statute.{citation['statute_id']}", locale), article=citation['article'])


def _context(locale, citations, default_school):
    provision = citations.get(GAP_PROVISION)
    if not isinstance(provision, dict) or 'statute_id' not in provision:
        return None
    key = _NO_SCHOOL_STATUTES.get(provision['statute_id'], 'citation.gap_provision')
    return i18n.term(key, locale).format(
        statute=i18n.term(f"statute.{provision['statute_id']}", locale), article=provision['article'],
        school=i18n.term(f'school.{default_school}', locale))


def _gap(locale, key, school, context):
    text = i18n.term('citation.gap_school', locale).format(school=i18n.term(f'school.{school}', locale))
    return {'key': key, 'kind': 'gap', 'text': text, 'context': context}


def sources_of(locale, allocation, relationship, citations, default_school, radd=False):
    """The sources of one evidence heir of a Country answer: a statute or gap source per used rule key,
    or one gap source for the default School when no switchable rule decided the heir. `radd` is as in `used_keys`."""
    context = _context(locale, citations, default_school)
    keys = used_keys(allocation, relationship, radd)
    if not keys:
        return [_gap(locale, None, default_school, context)]
    found = []
    for key in keys:
        citation = citations.get(key)
        if not isinstance(citation, dict):
            raise PresentationError('citation_missing', key)
        if 'statute_id' in citation:
            found.append({'key': key, 'kind': 'statute', 'text': _statute(locale, citation), 'context': None})
        else:
            found.append(_gap(locale, key, citation['gap_school'], context))
    return found


def statute_source(locale, key, citations):
    """The statute source of one bequest rule key. A missing or non-statute citation raises
    `PresentationError('citation_missing', key)`: the bequest is never shown uncited."""
    citation = citations.get(key)
    if not isinstance(citation, dict) or 'statute_id' not in citation:
        raise PresentationError('citation_missing', key)
    return {'key': key, 'kind': 'statute', 'text': _statute(locale, citation), 'context': None}
