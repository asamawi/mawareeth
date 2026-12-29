import type { PresentedResult } from "@/contracts/presented";
import type { TermKey } from "@/i18n/catalog.generated";

// The catalog strings client components fall back to; the layout passes these alone.
const NOTICE_KEYS = [
  "basis.beta", "notice.disclaimer", "notice.locale_beta", "notice.country_beta", "notice.obligatory_bequest_prompt",
  "notice.supplied_facts", "notice.supplied_facts_no_amount",
] as const satisfies readonly TermKey[];

/** The page Locale's catalog notices. */
export type NoticeTexts = Partial<Record<(typeof NOTICE_KEYS)[number], string>>;

export function noticeTexts(catalog: Record<TermKey, string>): NoticeTexts {
  return Object.fromEntries(NOTICE_KEYS.map((key) => [key, catalog[key]]));
}

/** A notice's text: the served one, else the catalog's `notice.<code>`, else none. */
export function noticeText(presented: PresentedResult | undefined, code: "disclaimer" | "country_notice" | "civil_law" | "locale_beta" | "country_beta" | "obligatory_bequest_prompt", catalog: NoticeTexts): string | null {
  const served = presented?.notices.find((notice) => notice.code === code)?.text;
  if (served) return served;
  // The Country notice and the civil-law notice are served by the presented result only: there is no catalog fallback for them.
  if (code === "country_notice" || code === "civil_law") return null;
  return catalog[`notice.${code}`] ?? null;
}

/** The supplied-facts notice: the family, and the estate amount when one was entered, were typed by the user. */
export function suppliedFactsText(catalog: NoticeTexts, withAmount: boolean): string | null {
  return catalog[withAmount ? "notice.supplied_facts" : "notice.supplied_facts_no_amount"] ?? null;
}

/** The Country law's notice the accepted presented result serves, or undefined when it serves none. */
export function servedCountryNotice(presented: { notices?: { code: string; text?: string | null }[] } | null | undefined): string | undefined {
  return presented?.notices?.find((notice) => notice.code === "country_notice")?.text || undefined;
}

/** The served Locale Beta note (FR-29), if the answer carries one with text. */
export function servedLocaleBetaNotice(presented: { notices?: { code: string; text?: string | null }[] } | null | undefined): string | undefined {
  return presented?.notices?.find((notice) => notice.code === "locale_beta")?.text || undefined;
}

/** The civil-law notice the accepted presented result serves, or undefined when it serves none. */
export function servedCivilLawNotice(presented: { notices?: { code: string; text?: string | null }[] } | null | undefined): string | undefined {
  return presented?.notices?.find((notice) => notice.code === "civil_law")?.text || undefined;
}
