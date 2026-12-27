"use client";

import { useEffect, useState } from "react";

import { fetchFreeLimit } from "@/api/public-api";
import { localeConfig } from "@/i18n/catalog.generated";
import type { Locale } from "@/i18n/messages";

/** The free limit, read when the page is viewed: the export is built before the server's setting exists. */
export function FreeLimit({ locale, value, unknown }: { locale: Locale; value: string; unknown: string }) {
  // undefined while loading, null when the number could not be loaded.
  const [limit, setLimit] = useState<number | null | undefined>(undefined);

  useEffect(() => {
    const own = new AbortController();
    void fetchFreeLimit(own.signal).then((found) => {
      if (!own.signal.aborted) setLimit(found);
    });
    return () => own.abort();
  }, []);

  // The statement stands without its number, which is an ellipsis until it is known.
  const number = limit ? new Intl.NumberFormat(locale, { numberingSystem: localeConfig[locale].numberingSystem }).format(limit) : "…";

  return (
    <>
      <p data-free-limit="">{value.replace("{limit}", number)}</p>
      {limit === null ? <p data-limit-unknown="">{unknown}</p> : null}
      <noscript>
        <p>{unknown}</p>
      </noscript>
    </>
  );
}
