"""The schools of law and the stable codes that go with them: refusal reasons and named school rules.

Where the schools differ in what they decide is held by the engine's rule sets (`engine.school_rule_set`).
"""
from django.utils import translation
from django.utils.functional import lazy

import i18n

HANAFI = 'hanafi'
MALIKI = 'maliki'
SHAFII = 'shafii'
HANBALI = 'hanbali'
JAFARI = 'jafari'

SUNNI = (HANAFI, MALIKI, SHAFII, HANBALI)
KNOWN = SUNNI + (JAFARI,)
DEFAULT = HANBALI

SCHOOL_NOT_SUPPORTED = 'school_not_supported'
MANASIKHAT_UNSUPPORTED = 'manasikhat_unsupported'

MALIKIYYA_DISPUTED = 'malikiyya_disputed'
DISTANT_KIN_UNSUPPORTED = 'distant_kin_unsupported'

# What a Country refuses: facts it needs asked, and situations its law does not cover.
COUNTRY_REASONS = ('facts_required', 'sect_shia_unsupported', 'sect_other_religion', 'sect_unknown',
                   'pregnancy_unsupported', 'killing_unsupported', 'mixed_religion_unsupported',
                   'unknown_death_order_unsupported', 'no_heirs_unsupported',
                   'heir_without_share_unsupported', 'bequest_family_unsupported', 'bequest_above_part_unsupported',
                   'death_before_law_unsupported', 'religion_shia_unsupported', 'religion_not_muslim',
                   'religion_unknown', 'other_law_unsupported', 'grandfather_siblings_unsupported')

# The school rules a proof can name where the schools diverge. Stable codes, never translated here.
GRANDFATHER_BLOCKS_SIBLINGS = 'grandfather_blocks_siblings'
GRANDFATHER_SHARES_WITH_SIBLINGS = 'grandfather_shares_with_siblings'
MUSHTARAKA = 'mushtaraka'
NO_MUSHTARAKA = 'no_mushtaraka'
RADD = 'radd'
RADD_LATER_SCHOLARS = 'radd_later_scholars'
FATHER_BLOCKS_HIS_MOTHER = 'father_blocks_his_mother'
GRANDMOTHER_INHERITS_WITH_HER_SON = 'grandmother_inherits_with_her_son'
SCHOOL_RULES = (GRANDFATHER_BLOCKS_SIBLINGS, GRANDFATHER_SHARES_WITH_SIBLINGS, MUSHTARAKA, NO_MUSHTARAKA, RADD,
                RADD_LATER_SCHOLARS, FATHER_BLOCKS_HIS_MOTHER, GRANDMOTHER_INHERITS_WITH_HER_SON)

def _refusal(reason):
    """The refusal sentence of a reason code in the active language, from the term catalog."""
    return lazy(lambda: i18n.term(f'refusal.{reason}', translation.get_language()), str)()


REASONS = {
    SCHOOL_NOT_SUPPORTED: _refusal(SCHOOL_NOT_SUPPORTED),
    MALIKIYYA_DISPUTED: _refusal(MALIKIYYA_DISPUTED),
}


LAYERED_REASONS = {
    MANASIKHAT_UNSUPPORTED: _refusal(MANASIKHAT_UNSUPPORTED),
}


# What else the engine refuses: distant kin under a School, and the Country reasons.
ENGINE_REASONS = {
    DISTANT_KIN_UNSUPPORTED: _refusal(DISTANT_KIN_UNSUPPORTED),
    **{reason: _refusal(reason) for reason in COUNTRY_REASONS},
}


class UnsupportedCase(Exception):
    """The engine refuses to give a number. `reason` is a stable code from REASONS or LAYERED_REASONS."""

    def __init__(self, reason):
        self.reason = reason
        super().__init__(reason)

    @property
    def message(self):
        known = {**REASONS, **LAYERED_REASONS, **ENGINE_REASONS}
        return str(known[self.reason] if self.reason in known else _refusal(self.reason))
