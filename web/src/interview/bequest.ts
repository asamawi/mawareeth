import type { Case } from "../api/case.ts";

/**
 * The names the Obligatory bequest block can show: every row's label, then a name or relationship for a person who has no row
 * (the child who died before, whose id the steps carry). A person with no name to show has none, never a raw id.
 */
export function bequestLabels(
  kase: Pick<Case, "persons">,
  labels: Record<string, string>,
  relationships: Record<string, string>,
): Record<string, string> {
  const found: Record<string, string> = { ...labels };
  for (const person of kase.persons ?? []) {
    if (found[person.id] !== undefined) continue;
    const name = person.name?.trim() || (person.relationship ? relationships[person.relationship] : undefined);
    if (name) found[person.id] = name;
  }
  return found;
}

/** The names of some persons in the order given; one with no name is left out. */
export function namesOf(ids: readonly string[], labels: Record<string, string>): string[] {
  return ids.flatMap((id) => (labels[id] === undefined ? [] : [labels[id]]));
}
