"""Rule sets: where the schools of law differ, as data the core reads (AD-17).

A School is a built-in rule set. A Country preset names a default School and overlays its own rule
values on that School's. The core never reads a school name to decide a position, except to refuse
Ja'fari, which it cannot calculate yet.
"""
from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping, Optional

from .contracts import codes
from .contracts.errors import ContractError
from .contracts.values import iso_date
from .contracts.preset import parse_preset as parse_preset_contract

# rule key -> the values it accepts: a tuple of codes, or `bool`.
RULE_SCHEMA = {
    'grandfather_with_siblings': ('blocks', 'shares', 'by_siblings_present', 'shares_with_malikiyya',
                                  'refused_except_akdariyya'),
    'mushtaraka': bool,
    'father_blocks_his_mother': bool,
    'malikiyya_disputed': bool,
    'radd_position': ('radd', 'radd_later_scholars'),
    'akdariyya': bool,
    'spouse_radd': ('excluded', 'last', 'included', 'before_distant_kin', 'included_before_distant_kin'),
    'distant_kin': ('refused', 'tanzil_equal', 'ranked_classes', 'ranked_classes_equal', 'first_class_equal',
                    'excluded'),
}
# The optional Obligatory bequest keys: all of them or none. A rule set with none applies no bequest.
# `DEPTH` is an int of 1 or more (a bool is not one), or `UNLIMITED`.
DEPTH = 'depth'
UNLIMITED = 'unlimited'
# A setting that is a real calendar date, written YYYY-MM-DD.
DATE = 'date'
BEQUEST_SCHEMA = {
    'bequest_method': ('two_pass', 'two_phase'),
    'bequest_lines': ('sons', 'sons_and_daughters'),
    'bequest_son_line_depth': DEPTH,
    'bequest_daughter_line_depth': DEPTH,
    'bequest_ancestor_blocking': ('own_descendants',),
    'bequest_excluded_if_heir': (True, False, 'if_share', 'refused_if_no_share'),
    'bequest_cap': ('one_third',),
    'bequest_split': ('male_double', 'equal'),
    'bequest_offsets': ('none', 'credit_and_top_up', 'credit_and_top_up_with_approval', 'credit_own_and_top_up',
                        'credit_own_and_top_up_with_approval'),
    'bequest_competing': ('refused', 'obligatory_first', 'proportional'),
}
# Bequest keys a rule set may leave out, and only beside the others. Absent, `RuleSet.bequest` holds None.
OPTIONAL_BEQUEST_SCHEMA = {
    # A dead child's branch takes nothing when its members already inherited from that child at least the child's share.
    'bequest_excluded_if_inherited': ('at_least_share',),
}
BEQUEST_KEYS = (*BEQUEST_SCHEMA, *OPTIONAL_BEQUEST_SCHEMA)
ALL_RULE_SCHEMA = {**RULE_SCHEMA, **BEQUEST_SCHEMA, **OPTIONAL_BEQUEST_SCHEMA}
# Coverage of a Country: which situations the law is known to handle. `refused` is the only mode enabled now.
SETTING_SCHEMA = {
    'sect': ('not_asked', 'sunni_only'),
    # No default for these two: absent means the question is not asked.
    'religion': ('sunni_muslim_only',),
    'other_law': ('refused',),
    'pregnancy': ('refused',),
    'killing': ('refused',),
    'mixed_religion': ('refused',),
    'unknown_death_order': ('refused',),
    'no_heirs': ('refused',),
    # The day the law took effect. No default: absent means the date of death is not asked about.
    'applies_from': DATE,
}
# What a preset's settings are laid over: an undeclared situation refuses, whatever `default_school` is.
COUNTRY_SETTING_DEFAULTS = {
    'sect': 'not_asked',
    'pregnancy': 'refused',
    'killing': 'refused',
    'mixed_religion': 'refused',
    'unknown_death_order': 'refused',
    'no_heirs': 'refused',
}


def _invalid(detail):
    return ContractError('invalid_contract', detail)


def _check(values, schema, what):
    for key, value in values.items():
        if key not in schema:
            raise _invalid(f'{what}.{key}: is not a known {what} key')
        accepted = schema[key]
        if accepted is bool:
            if not isinstance(value, bool):
                raise _invalid(f'{what}.{key}: must be a boolean')
        elif accepted == DEPTH:
            if not ((isinstance(value, int) and not isinstance(value, bool) and value >= 1) or value == UNLIMITED):
                raise _invalid(f'{what}.{key}: must be an integer of 1 or more, or {UNLIMITED}')
        elif accepted == DATE:
            iso_date(value, f'{what}.{key}')
        elif not any(type(value) is type(option) and value == option for option in accepted):
            raise _invalid(f'{what}.{key}: must be one of {", ".join(map(str, accepted))}')


@dataclass(frozen=True)
class RuleSet:
    """The positions one calculation follows. Immutable: `rules` and `settings` are read-only mappings."""
    school: str
    rules: Mapping[str, object]
    settings: Mapping[str, object]
    preset_id: Optional[str] = None
    preset_version: Optional[str] = None
    default_currency: Optional[str] = None

    def __post_init__(self):
        if not isinstance(self.school, str) or self.school not in codes.SCHOOLS:
            raise _invalid(f'rule_set.school: {self.school!r} is not a known school')
        rules, settings = dict(self.rules), dict(self.settings)
        _check(rules, ALL_RULE_SCHEMA, 'rules')
        _check(settings, SETTING_SCHEMA, 'settings')
        absent = [key for key in BEQUEST_SCHEMA if key not in rules]
        if absent and (len(absent) != len(BEQUEST_SCHEMA) or any(key in rules for key in OPTIONAL_BEQUEST_SCHEMA)):
            raise _invalid(f'rules.{absent[0]}: is required when any bequest rule is set')
        missing = [key for key in RULE_SCHEMA if key not in rules]
        if missing:
            raise _invalid(f'rules.{missing[0]}: is required')
        if rules['grandfather_with_siblings'] in ('shares', 'shares_with_malikiyya',
                                                    'refused_except_akdariyya') and not rules['akdariyya']:
            raise _invalid('rules.akdariyya: a grandfather who shares with siblings needs akdariyya')
        if rules['grandfather_with_siblings'] == 'shares_with_malikiyya' and rules['malikiyya_disputed']:
            raise _invalid('rules.malikiyya_disputed: the codified Malikiyya cases are not disputed')
        object.__setattr__(self, 'rules', MappingProxyType(rules))
        object.__setattr__(self, 'settings', MappingProxyType(settings))

    @property
    def bequest(self):
        """The Obligatory bequest rules as a read-only mapping, or None when the rule set has none."""
        if 'bequest_method' not in self.rules:
            return None
        return MappingProxyType({key: self.rules.get(key) for key in BEQUEST_KEYS})


def _school_rules(school):
    """The decisions of `calc/schools.py`, one rule value each."""
    return {
        'grandfather_with_siblings': 'blocks' if school == 'hanafi' else 'shares',
        'mushtaraka': school in ('maliki', 'shafii'),
        'father_blocks_his_mother': school in ('hanafi', 'maliki', 'shafii'),
        'malikiyya_disputed': school == 'maliki',
        'radd_position': 'radd_later_scholars' if school in ('maliki', 'shafii') else 'radd',
        'akdariyya': school != 'hanafi',
        'spouse_radd': 'excluded',
        'distant_kin': 'refused',
    }


def school_rule_set(school):
    """The built-in rule set of a School. An unknown School is an `invalid_contract` error."""
    if not isinstance(school, str) or school not in codes.SCHOOLS:
        raise _invalid(f'school: {school!r} is not a known school')
    return RuleSet(school, _school_rules(school), {})


def parse_preset(data):
    """A preset document as a RuleSet: contract-valid, only known keys and value types, and the
    preset's rules laid over the defaults of its `default_school`."""
    preset = parse_preset_contract(data)
    _check(preset.rules, ALL_RULE_SCHEMA, 'rules')
    _check(preset.settings, SETTING_SCHEMA, 'settings')
    rules = {**school_rule_set(preset.default_school).rules, **preset.rules}
    settings = {**COUNTRY_SETTING_DEFAULTS, **preset.settings}
    return RuleSet(preset.default_school, rules, settings, preset.id, preset.version, preset.default_currency)
