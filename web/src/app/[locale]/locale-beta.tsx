"use client";

import { localeConfig } from "@/i18n/catalog.generated";
import { useNoticeTexts } from "@/interview/notice-context";

/**
 * The Locale Beta label (FR-29): the pill and the "not yet reviewed by a native speaker" note.
 * Shown only while the Locale's registry review is pending, and never with a hide control.
 * `text` is the served notice text; without it the catalog's own note is used.
 */
export function LocaleBeta({ locale, text, className = "" }: { locale: string; text?: string | null; className?: string }) {
  const catalog = useNoticeTexts();
  const config = (localeConfig as Record<string, { review: string } | undefined>)[locale];
  if (config?.review !== "pending") return null;
  const note = text || catalog["notice.locale_beta"];
  if (!note) return null;
  return (
    <p data-notice="locale_beta" className={`flex flex-wrap items-baseline gap-2 ${className}`.trim()}>
      <span data-badge-beta className="rounded-full border border-accent bg-accent-soft px-2 text-badge font-semibold text-accent">
        {catalog["basis.beta"]}
      </span>
      <span>{note}</span>
    </p>
  );
}
