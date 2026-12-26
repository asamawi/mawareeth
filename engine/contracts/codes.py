"""Vocabularies of the shared contracts. Identical to contracts/codes.json; a test keeps them equal."""

CONTRACT_VERSIONS = {"family": 1, "basis": 1, "result": 1, "comparison": 1, "presented_result": 7, "preset": 1, "catalog": 1}

RELATIONSHIPS = ('father', 'mother', 'husband', 'wife', 'son', 'daughter', 'son_of_son', 'daughter_of_son', 'grandfather', 'paternal_grandmother', 'maternal_grandmother', 'brother', 'sister', 'paternal_brother', 'paternal_sister', 'maternal_brother', 'maternal_sister', 'son_of_brother', 'son_of_paternal_brother', 'uncle', 'paternal_uncle', 'son_of_uncle', 'son_of_paternal_uncle', 'maternal_grandfather', 'son_of_daughter', 'daughter_of_daughter', 'son_of_son_of_son', 'daughter_of_son_of_son', 'paternal_aunt', 'maternal_uncle', 'maternal_aunt')
GENDERS = ('male', 'female')
SCHOOLS = ('hanafi', 'maliki', 'shafii', 'hanbali', 'jafari')
SUNNI_SCHOOLS = ('hanafi', 'maliki', 'shafii', 'hanbali')
BASIS_KINDS = ('compare', 'school', 'country')
PERSON_STATUSES = ('alive', 'died_before_or_with', 'died_later')
REFUSAL_REASONS = ('school_not_supported', 'malikiyya_disputed', 'manasikhat_unsupported', 'invalid_family', 'distant_kin_unsupported', 'facts_required', 'sect_shia_unsupported', 'sect_other_religion', 'sect_unknown', 'pregnancy_unsupported', 'killing_unsupported', 'mixed_religion_unsupported', 'unknown_death_order_unsupported', 'no_heirs_unsupported', 'heir_without_share_unsupported', 'bequest_family_unsupported', 'bequest_above_part_unsupported', 'death_before_law_unsupported', 'religion_shia_unsupported', 'religion_not_muslim', 'religion_unknown', 'other_law_unsupported', 'grandfather_siblings_unsupported')
ALLOCATION_KINDS = ('fixed', 'residue', 'bequest', 'blocked', 'refused')
PROOF_RULES = ('fixed', 'fixed_and_residuary', 'residuary', 'blocked', 'grandfather_best_option', 'mushtaraka', 'akdariyya', 'distant_kin', 'obligatory_bequest', 'grandfather_by_siblings_present', 'distant_kin_ranked', 'grandfather_malikiyya')
PROOF_CONDITIONS = ('male_descendant', 'female_descendant', 'descendant', 'no_descendant', 'siblings', 'no_descendant_or_siblings', 'spouse_and_father', 'with_son', 'with_son_of_son', 'with_daughter', 'with_brother', 'with_paternal_brother', 'with_grandfather', 'with_siblings', 'with_sister', 'with_maternal_siblings', 'no_mother', 'single', 'several', 'estate_exhausted', 'excluded_by_full_siblings', 'with_daughter_of_son', 'with_son_of_son_of_son', 'in_place_of_daughter', 'in_place_of_father', 'in_place_of_mother', 'distant_class_1', 'distant_class_2', 'distant_class_4', 'distant_class_4_equal')
BLOCKED_BY = ('male_descendant', 'descendant', 'father', 'grandfather', 'mother', 'son', 'daughters', 'brother', 'sisters', 'paternal_brother', 'paternal_sister', 'son_of_brother', 'son_of_paternal_brother', 'uncle', 'paternal_uncle', 'son_of_uncle', 'son_of_son', 'heirs', 'nearer_distant_kin', 'not_an_heir')
PROOF_OPTIONS = ('muqasama', 'third_of_remainder', 'sixth_of_estate', 'residue_after_shares')
SCHOOL_RULES = ('grandfather_blocks_siblings', 'grandfather_shares_with_siblings', 'mushtaraka', 'no_mushtaraka', 'radd', 'radd_later_scholars', 'father_blocks_his_mother', 'grandmother_inherits_with_her_son')
PROOF_STEPS = ('base', 'awl', 'radd', 'correction', 'unallocated', 'obligatory_bequest')
COMPARISON_OUTCOMES = ('agreement', 'difference', 'all_refused')
ERROR_CODES = ('invalid_contract', 'unsupported_version', 'invalid_basis', 'preset_unavailable')
REVIEW_STATES = ('reviewed', 'pending')
PARAM_TYPES = ('int', 'fraction', 'person', 'code', 'citation')
CITATION_KEYS = ('grandfather_with_siblings', 'mushtaraka', 'father_blocks_his_mother', 'malikiyya_disputed', 'radd_position', 'akdariyya', 'spouse_radd', 'distant_kin', 'bequest_method', 'bequest_lines', 'bequest_son_line_depth', 'bequest_daughter_line_depth', 'bequest_ancestor_blocking', 'bequest_excluded_if_heir', 'bequest_cap', 'bequest_split', 'bequest_offsets', 'bequest_competing', 'bequest_excluded_if_inherited')
FACT_QUESTIONS = ('died_before_law', 'sect', 'religion', 'other_law', 'pregnancy', 'killing', 'mixed_religion', 'unknown_death_order',
                  'child_spouse_alive', 'child_other_parent', 'child_parent_alive', 'child_half_siblings', 'child_already_inherited')
SECT_ANSWERS = ('sunni', 'shia', 'other_religion', 'unknown')
RELIGION_ANSWERS = ('sunni', 'shia', 'not_muslim', 'unknown')
