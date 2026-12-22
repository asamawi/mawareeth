import type { PresentedResult } from "@/contracts/presented";
import { terms } from "@/i18n/catalog.generated";

/** A notice's text: the served one, else the catalog's `notice.<code>`, else none. */
export function noticeText(presented: PresentedResult | undefined, code: "disclaimer" | "country_notice" | "civil_law" | "locale_beta" | "country_beta" | "obligatory_bequest_prompt", locale: string): string | null {
  const served = presented?.notices.find((notice) => notice.code === code)?.text;
  if (served) return served;
  // The Country notice and the civil-law notice are served by the presented result only: there is no catalog fallback for them.
  if (code === "country_notice" || code === "civil_law") return null;
  const catalog = (terms as Record<string, Record<string, string> | undefined>)[locale];
  return catalog?.[`notice.${code}`] ?? null;
}

/** The supplied-facts notice: the family, and the estate amount when one was entered, were typed by the user. */
export function suppliedFactsText(locale: string, withAmount: boolean): string | null {
  const catalog = (terms as Record<string, Record<string, string> | undefined>)[locale];
  return catalog?.[withAmount ? "notice.supplied_facts" : "notice.supplied_facts_no_amount"] ?? null;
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
