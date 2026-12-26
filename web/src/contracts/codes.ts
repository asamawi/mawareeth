// Vocabularies of the shared contracts. Identical to contracts/codes.json; a test keeps them equal.

export const CONTRACT_VERSIONS = { family: 1, basis: 1, result: 1, comparison: 1, presented_result: 7, preset: 1, catalog: 1 } as const;

export const CODES = {
  relationships: ["father", "mother", "husband", "wife", "son", "daughter", "son_of_son", "daughter_of_son", "grandfather", "paternal_grandmother", "maternal_grandmother", "brother", "sister", "paternal_brother", "paternal_sister", "maternal_brother", "maternal_sister", "son_of_brother", "son_of_paternal_brother", "uncle", "paternal_uncle", "son_of_uncle", "son_of_paternal_uncle", "maternal_grandfather", "son_of_daughter", "daughter_of_daughter", "son_of_son_of_son", "daughter_of_son_of_son", "paternal_aunt", "maternal_uncle", "maternal_aunt"] as readonly string[],
  genders: ["male", "female"] as readonly string[],
  schools: ["hanafi", "maliki", "shafii", "hanbali", "jafari"] as readonly string[],
  sunni_schools: ["hanafi", "maliki", "shafii", "hanbali"] as readonly string[],
  basis_kinds: ["compare", "school", "country"] as readonly string[],
  person_statuses: ["alive", "died_before_or_with", "died_later"] as readonly string[],
  refusal_reasons: ["school_not_supported", "malikiyya_disputed", "manasikhat_unsupported", "invalid_family", "distant_kin_unsupported", "facts_required", "sect_shia_unsupported", "sect_other_religion", "sect_unknown", "pregnancy_unsupported", "killing_unsupported", "mixed_religion_unsupported", "unknown_death_order_unsupported", "no_heirs_unsupported", "heir_without_share_unsupported", "bequest_family_unsupported", "bequest_above_part_unsupported", "death_before_law_unsupported", "religion_shia_unsupported", "religion_not_muslim", "religion_unknown", "other_law_unsupported", "grandfather_siblings_unsupported"] as readonly string[],
  allocation_kinds: ["fixed", "residue", "bequest", "blocked", "refused"] as readonly string[],
  proof_rules: ["fixed", "fixed_and_residuary", "residuary", "blocked", "grandfather_best_option", "mushtaraka", "akdariyya", "distant_kin", "obligatory_bequest", "grandfather_by_siblings_present", "distant_kin_ranked", "grandfather_malikiyya"] as readonly string[],
  proof_conditions: ["male_descendant", "female_descendant", "descendant", "no_descendant", "siblings", "no_descendant_or_siblings", "spouse_and_father", "with_son", "with_son_of_son", "with_daughter", "with_brother", "with_paternal_brother", "with_grandfather", "with_siblings", "with_sister", "with_maternal_siblings", "no_mother", "single", "several", "estate_exhausted", "excluded_by_full_siblings", "with_daughter_of_son", "with_son_of_son_of_son", "in_place_of_daughter", "in_place_of_father", "in_place_of_mother", "distant_class_1", "distant_class_2", "distant_class_4", "distant_class_4_equal"] as readonly string[],
  blocked_by: ["male_descendant", "descendant", "father", "grandfather", "mother", "son", "daughters", "brother", "sisters", "paternal_brother", "paternal_sister", "son_of_brother", "son_of_paternal_brother", "uncle", "paternal_uncle", "son_of_uncle", "son_of_son", "heirs", "nearer_distant_kin", "not_an_heir"] as readonly string[],
  proof_options: ["muqasama", "third_of_remainder", "sixth_of_estate", "residue_after_shares"] as readonly string[],
  school_rules: ["grandfather_blocks_siblings", "grandfather_shares_with_siblings", "mushtaraka", "no_mushtaraka", "radd", "radd_later_scholars", "father_blocks_his_mother", "grandmother_inherits_with_her_son"] as readonly string[],
  proof_steps: ["base", "awl", "radd", "correction", "unallocated", "obligatory_bequest"] as readonly string[],
  comparison_outcomes: ["agreement", "difference", "all_refused"] as readonly string[],
  error_codes: ["invalid_contract", "unsupported_version", "invalid_basis", "preset_unavailable"] as readonly string[],
  review_states: ["reviewed", "pending"] as readonly string[],
  param_types: ["int", "fraction", "person", "code", "citation"] as readonly string[],
  citation_keys: ["grandfather_with_siblings", "mushtaraka", "father_blocks_his_mother", "malikiyya_disputed", "radd_position", "akdariyya", "spouse_radd", "distant_kin", "bequest_method", "bequest_lines", "bequest_son_line_depth", "bequest_daughter_line_depth", "bequest_ancestor_blocking", "bequest_excluded_if_heir", "bequest_cap", "bequest_split", "bequest_offsets", "bequest_competing", "bequest_excluded_if_inherited"] as readonly string[],
  fact_questions: ["died_before_law", "sect", "religion", "other_law", "pregnancy", "killing", "mixed_religion", "unknown_death_order", "child_spouse_alive", "child_other_parent", "child_parent_alive", "child_half_siblings", "child_already_inherited"] as readonly string[],
  sect_answers: ["sunni", "shia", "other_religion", "unknown"] as readonly string[],
  religion_answers: ["sunni", "shia", "not_muslim", "unknown"] as readonly string[],
};
