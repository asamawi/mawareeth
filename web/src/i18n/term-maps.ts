// The parts of a Locale's message tree that come from its term catalog. No text of its own.
import type { MadhabId, PreviewReason, RelationshipId } from "../api/case.ts";
import type { TermKey } from "./catalog.generated.ts";

// The ids in the order the screens list them. The catalog owns the text of every one.
const RELATIONSHIPS = ["father", "mother", "husband", "wife", "son", "daughter", "son_of_son", "daughter_of_son", "grandfather", "paternal_grandmother", "maternal_grandmother", "brother", "sister", "paternal_brother", "paternal_sister", "maternal_brother", "maternal_sister", "son_of_brother", "son_of_paternal_brother", "uncle", "paternal_uncle", "son_of_uncle", "son_of_paternal_uncle", "maternal_grandfather", "son_of_daughter", "daughter_of_daughter", "son_of_son_of_son", "daughter_of_son_of_son", "paternal_aunt", "maternal_uncle", "maternal_aunt"] as const satisfies readonly RelationshipId[];
const MADHABS = ["hanafi", "maliki", "shafii", "hanbali", "jafari"] as const satisfies readonly MadhabId[];
const REASONS = ["manasikhat_unsupported", "school_not_supported", "malikiyya_disputed", "invalid_family", "distant_kin_unsupported", "facts_required", "sect_shia_unsupported", "sect_other_religion", "sect_unknown", "pregnancy_unsupported", "killing_unsupported", "mixed_religion_unsupported", "unknown_death_order_unsupported", "no_heirs_unsupported", "heir_without_share_unsupported", "bequest_family_unsupported", "bequest_above_part_unsupported", "death_before_law_unsupported", "religion_shia_unsupported", "religion_not_muslim", "religion_unknown", "other_law_unsupported", "grandfather_siblings_unsupported"] as const satisfies readonly PreviewReason[];

export function termMaps(terms: Record<TermKey, string>) {
  const term = (key: string): string => terms[key as TermKey];
  const relationshipTerms = () =>
    Object.fromEntries(RELATIONSHIPS.map((id) => [id, term(`relationship.${id}`)])) as Record<RelationshipId, string>;
  const madhabTerms = () =>
    Object.fromEntries(
      MADHABS.map((id) => [id, { name: term(`school.${id}`), description: term(`school.${id}.description`) }]),
    ) as Record<MadhabId, { name: string; description: string }>;
  const refusalTerms = () => Object.fromEntries(REASONS.map((id) => [id, term(`refusal.${id}`)])) as Record<PreviewReason, string>;
  return { term, relationshipTerms, madhabTerms, refusalTerms };
}
