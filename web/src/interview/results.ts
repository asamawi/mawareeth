import type { Case, CountryFact, CountryOffsets, CountryUpdate, Preview, PreviewResult } from "../api/case.ts";
import { previewReady, previewRows, type PreviewRow, type PreviewRows } from "./preview.ts";
import { servedCivilLawNotice, servedCountryNotice, servedLocaleBetaNotice } from "./notices.ts";
import { evidenceNotes, type ProofText } from "./table.ts";

/** One heir of the results: the server's presented share and, for a single-death case, the server's worded evidence. */
export type ResultEntry = { row: PreviewRow; proof: ProofText | null };

export type AvailablePreview = Extract<Preview, { status: "available" }>;
export type ChoosePreview = Extract<Preview, { status: "choose_school" }>;

/** Why a result has no numbers; the texts are the interview preview's. */
export type ResultsError = "failed" | "throttled" | "gone" | "replaced";

export type ResultsState =
  /** No live case. */
  | { kind: "empty" }
  /** The case lacks a deceased or heirs. */
  | { kind: "incomplete" }
  /** The case is complete and its preview is still on its way. */
  | { kind: "loading" }
  /** `refusals` holds each distinct presented refusal text, served by the API; the catalog sentence for `reason` is the fallback when there is none. */
  | { kind: "unavailable"; reason: string; refusals?: string[]; update?: CountryUpdate; facts?: CountryFact[]; offsets?: CountryOffsets; countryNotice?: string; civilLaw?: string; localeBeta?: string }
  /** No school is chosen and the schools differ: the visitor must choose before the results. */
  | { kind: "choose_school"; preview: ChoosePreview }
  | { kind: "error"; error: ResultsError }
  | { kind: "available"; preview: AvailablePreview };

/**
 * What the results page shows. `outcome` must already be reconciled with the case (`reconcile`):
 * numbers appear only for an available preview of this very case.
 */
export function resultsState(kase: Case | null, outcome: PreviewResult | null): ResultsState {
  if (kase === null) return { kind: "empty" };
  if (!previewReady(kase)) return { kind: "incomplete" };
  if (outcome === null) return { kind: "loading" };
  if (outcome.kind !== "preview") return { kind: "error", error: outcome.kind };
  const { preview } = outcome;
  if (preview.status === "available") return { kind: "available", preview };
  if (preview.status === "unavailable") {
    const refusals = [...new Set((preview.presented?.refusals ?? []).map((refusal) => refusal.text))];
    return {
      kind: "unavailable",
      reason: preview.reason,
      ...(refusals.length > 0 ? { refusals } : {}),
      ...(servedCountryNotice(preview.presented) ? { countryNotice: servedCountryNotice(preview.presented) } : {}),
      ...(servedCivilLawNotice(preview.presented) ? { civilLaw: servedCivilLawNotice(preview.presented) } : {}),
      ...(servedLocaleBetaNotice(preview.presented) ? { localeBeta: servedLocaleBetaNotice(preview.presented) } : {}),
      ...(preview.country_update ? { update: preview.country_update } : {}),
      ...(preview.country_facts ? { facts: preview.country_facts } : {}),
      ...(preview.country_offsets ? { offsets: preview.country_offsets } : {}),
    };
  }
  if (preview.status === "choose_school") return { kind: "choose_school", preview };
  // A "not ready" answer for a case this tab holds ready means the family changed.
  return { kind: "error", error: "replaced" };
}

/** Each heir's row joined to that heir's proof entry by heir id, in the server's order. */
export function resultEntries(preview: AvailablePreview): {
  entries: ResultEntry[];
  unallocated: PreviewRows["unallocated"];
  rounding: PreviewRows["rounding"];
  bequest: PreviewRows["bequest"];
} {
  const { rows, unallocated, rounding, bequest } = previewRows(preview);
  const notes = evidenceNotes(preview);
  const single = preview.presented?.evidence.length === 1;
  return { entries: rows.map((row) => ({ row, proof: single ? notes[row.heirId]?.[0]?.proof ?? null : null })), unallocated, rounding, bequest };
}

/** Identify successive deaths from the calculation basis, including fallback results. */
export function isLayeredPreview(preview: AvailablePreview): boolean {
  return Boolean(preview.basis.deaths);
}

/** Where a text comes from: the results dictionary, the interview's, or its refusal sentences by reason code. */
export type TextRef =
  | { from: "results"; key: "emptyCase" | "incompleteCase" | "loadFailed" | "loading" }
  | { from: "interview"; key: "previewUnavailable" | "previewThrottled" | "previewGone" | "previewExpired" | "previewFailed" | "countryLawGone" | "countryLawUncited" }
  | { from: "reason"; key: string }
  | { from: "text"; text: string };

/** What a state with no numbers shows: its texts in order, whether they are an alert, and whether Retry is offered. */
export type Presentation = { texts: TextRef[]; alert: boolean; retry: boolean };

/** The presentation of every state that has no numbers; `load_failed` is the case failing to load at all. */
export function presentationOf(
  state: Exclude<ResultsState, { kind: "available" | "choose_school" }> | { kind: "load_failed" },
): Presentation {
  switch (state.kind) {
    case "load_failed":
      return { texts: [{ from: "results", key: "loadFailed" }], alert: true, retry: true };
    case "empty":
      return { texts: [{ from: "results", key: "emptyCase" }], alert: false, retry: false };
    case "incomplete":
      return { texts: [{ from: "results", key: "incompleteCase" }], alert: false, retry: false };
    case "loading":
      return { texts: [{ from: "results", key: "loading" }], alert: false, retry: false };
    case "unavailable":
      // A pinned Country version the server no longer resolves has no refusal text of its own.
      if (state.reason === "preset_unavailable") {
        return { texts: [{ from: "interview", key: "previewUnavailable" }, { from: "interview", key: "countryLawGone" }], alert: false, retry: false };
      }
      if (state.reason === "citation_missing") {
        return { texts: [{ from: "interview", key: "previewUnavailable" }, { from: "interview", key: "countryLawUncited" }], alert: false, retry: false };
      }
      return {
        texts: [
          { from: "interview", key: "previewUnavailable" },
          ...(state.refusals?.length ? state.refusals.map((text): TextRef => ({ from: "text", text })) : [{ from: "reason", key: state.reason } as TextRef]),
        ],
        alert: false,
        retry: false,
      };
    case "error": {
      const key = {
        throttled: "previewThrottled",
        replaced: "previewGone",
        gone: "previewExpired",
        failed: "previewFailed",
      }[state.error] as "previewThrottled" | "previewGone" | "previewExpired" | "previewFailed";
      return {
        texts: [{ from: "interview", key }],
        alert: true,
        retry: state.error === "failed" || state.error === "replaced",
      };
    }
  }
}

/**
 * What a recipient reads when the shared or received preview is a refusal: the served refusal texts, else the
 * catalog sentence for the reason. Never numbers and never a control. Null when the preview is not a refusal.
 */
export function recipientRefusalLines(
  preview: Preview,
  interview: { previewUnavailable: string; countryLawGone: string; countryLawUncited: string; previewReasons: Record<string, string> },
): string[] | null {
  if (preview.status !== "unavailable") return null;
  if (preview.reason === "preset_unavailable") return [interview.countryLawGone];
  if (preview.reason === "citation_missing") return [interview.previewUnavailable, interview.countryLawUncited];
  const served = [...new Set((preview.presented?.refusals ?? []).map((refusal) => refusal.text))];
  const lines = served.length > 0 ? served : interview.previewReasons[preview.reason] ? [interview.previewReasons[preview.reason]] : [];
  return lines.length > 0 ? [interview.previewUnavailable, ...lines] : null;
}

/** The Country law's notice a refused shared or received preview serves, if any. */
export function recipientCountryNotice(preview: Preview): string | undefined {
  return preview.status === "unavailable" ? servedCountryNotice(preview.presented) : undefined;
}

/** The civil-law notice a refused shared or received preview serves, if any. */
export function recipientCivilLawNotice(preview: Preview): string | undefined {
  return preview.status === "unavailable" ? servedCivilLawNotice(preview.presented) : undefined;
}
