"""The pure calculation core and its shared contracts. Standard library only."""
from .core import Evaluation, calculate, evaluate, final_shares, thaw
from .bequest import OffsetFact
from .facts import Fact, FACT_QUESTIONS, RELIGION_ANSWERS, SECT_ANSWERS
from .rule_set import RuleSet, parse_preset, school_rule_set

__all__ = ['Fact', 'FACT_QUESTIONS', 'RELIGION_ANSWERS', 'SECT_ANSWERS', 'Evaluation', 'RuleSet', 'calculate', 'evaluate', 'final_shares', 'parse_preset', 'school_rule_set', 'thaw']

from .queries import (Options, Impact, relationship_options, change_impossible, deceased_gender_conflict, delete_impact, placement_options, Placement, refusal, fact_questions, required_facts, inherited_shares, offset_questions, required_offsets, share_changing_presets)

__all__ += ['Options', 'Impact', 'relationship_options', 'change_impossible', 'deceased_gender_conflict', 'delete_impact', 'placement_options', 'Placement', 'refusal', 'fact_questions', 'required_facts', 'inherited_shares', 'offset_questions', 'required_offsets', 'OffsetFact', 'share_changing_presets']
