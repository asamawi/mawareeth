import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

import type { Case } from "../api/case.ts";

const contracts = join(dirname(fileURLToPath(import.meta.url)), "..", "..", "..", "api", "contracts");

export type PreviewFixture = { title: string; case: Case; response: unknown };

const legacy = (JSON.parse(readFileSync(join(contracts, "preview-fixtures.json"), "utf8")) as { fixtures: PreviewFixture[] }).fixtures;
const presented = (JSON.parse(readFileSync(join(contracts, "preview-presented-fixtures.json"), "utf8")) as {
  presented: Record<string, unknown>;
}).presented;

const LEGACY_FIELDS = ["shares", "unallocated", "proof", "table", "schools"];

/** A body as the preview endpoint serves it: without the legacy fields no browser code reads. */
export function slim<T>(body: T): T {
  if (typeof body !== "object" || body === null) return body;
  return Object.fromEntries(Object.entries(body).filter(([key]) => !LEGACY_FIELDS.includes(key))) as T;
}

/**
 * The shared preview fixtures with their legacy fields (shares, proof, table) and the
 * PresentedResult (English): the server's internal body, for tests of the evidence itself.
 */
export const legacyPreviewFixtures: PreviewFixture[] = legacy.map((fixture) =>
  fixture.title in presented ? { ...fixture, response: { ...(fixture.response as object), presented: presented[fixture.title] } } : fixture,
);

/** The shared preview fixtures as the server serves them: slim, with the PresentedResult. */
export const previewFixtures: PreviewFixture[] = legacyPreviewFixtures.map((fixture) => ({ ...fixture, response: slim(fixture.response) }));

/**
 * What the server serves when no School is chosen and all four refuse for different reasons: the legacy
 * `unavailable` envelope (outer reason is the Hanbali one) with the compare-Basis presentation naming each reason.
 */
export function mixedRefusalFixture(): PreviewFixture {
  const base = previewFixture("Impossible family");
  const legacyBody = base.response as { basis: Record<string, unknown> };
  const presentedBody = presented["Impossible family"] as Record<string, unknown>;
  const refusals = [
    { school: null, reason: "manasikhat_unsupported", text: "Successive deaths of this kind are not supported yet." },
    { school: null, reason: "invalid_family", text: "This family is not possible, so no shares are shown." },
  ];
  return {
    ...base,
    title: "All four refuse for different reasons",
    response: {
      status: "unavailable", madhab: null, reason: "invalid_family", revision: 7,
      basis: { ...legacyBody.basis, madhab: null },
      presented: { ...presentedBody, basis: { kind: "compare" }, state: "refused", comparison_outcome: "all_refused", school_line: null, refusals },
    },
  };
}

export function previewFixture(title: string, source: PreviewFixture[] = previewFixtures): PreviewFixture {
  const fixture = source.find((item) => item.title === title);
  if (!fixture) throw new Error(`no preview fixture titled ${title}`);
  return fixture;
}
