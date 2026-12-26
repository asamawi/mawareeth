import type { Case } from "../api/case.ts";
import { heirLabels, numberingGroup } from "./answers.ts";

/**
 * The names the Obligatory bequest block can show: every row's label, then a name or relationship for a person who has no row
 * (the child who died before, whose id the steps carry). An unnamed one takes the number the
 * family tree shows, so two dead sons are told apart. A person with no name to show has none, never a raw id.
 */
export function bequestLabels(
  kase: Pick<Case, "heirs" | "persons">,
  labels: Record<string, string>,
  relationships: Record<string, string>,
  numbered: string,
): Record<string, string> {
  const found: Record<string, string> = { ...labels };
  const own = heirLabels(numberingGroup(kase.heirs, kase.persons, true), relationships, numbered);
  for (const person of kase.persons ?? []) {
    if (found[person.id] !== undefined) continue;
    const name = person.name?.trim() || (person.relationship && relationships[person.relationship] ? own[person.id]?.trim() || relationships[person.relationship] : undefined);
    if (name) found[person.id] = name;
  }
  return found;
}

/** The names of some persons in the order given; one with no name is left out. */
export function namesOf(ids: readonly string[], labels: Record<string, string>): string[] {
  return ids.flatMap((id) => (labels[id] === undefined ? [] : [labels[id]]));
}
