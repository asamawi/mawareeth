import type { PresentedResult } from "@/contracts/presented";
import { terms } from "@/i18n/catalog.generated";

/** A notice's text: the served one, else the catalog's `notice.<code>`, else none. */
export function noticeText(presented: PresentedResult | undefined, code: "disclaimer" | "country_notice" | "locale_beta" | "country_beta" | "obligatory_bequest_prompt", locale: string): string | null {
  const served = presented?.notices.find((notice) => notice.code === code)?.text;
  if (served) return served;
  // The Country notice is served by the presented result only: there is no catalog fallback for it.
  if (code === "country_notice") return null;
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
