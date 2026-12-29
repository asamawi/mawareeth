"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { apiKeyRequestPath } from "@/i18n/paths";
import { secondaryButton } from "../ui";

/** A UTC time as the API writes `retry_at`. */
const ISO_UTC = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?Z$/;
/** The limit's window is an hour; anything further ahead did not come from it. */
const MAX_AHEAD_MS = 2 * 60 * 60 * 1000;

/** The retry time a `retry_at` query value names, or null unless it is a real ISO UTC time in the next two hours. */
export function retryDate(value: string | null, now: number): Date | null {
  if (value === null || !ISO_UTC.test(value)) return null;
  const date = new Date(value);
  const ahead = date.getTime() - now;
  // The round trip refuses a day that does not exist, which Date would roll over into the next month.
  if (!(ahead > 0 && ahead <= MAX_AHEAD_MS) || date.toISOString().slice(0, 19) !== value.slice(0, 19)) return null;
  return date;
}

/** The rate-limited state, for a visitor sent here by the API's or MCP's 429 answer. */
export function RetryNotice({ locale, retryAt, requestKey }: { locale: string; retryAt: string; requestKey: string }) {
  const [time, setTime] = useState<string | null>(null);

  useEffect(() => {
    const date = retryDate(new URLSearchParams(window.location.search).get("retry_at"), Date.now());
    // Read the browser-only query after hydration: the export is static.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setTime(date ? date.toLocaleTimeString(locale) : null);
    if (!date) return;
    const over = setTimeout(() => setTime(null), date.getTime() - Date.now());
    return () => clearTimeout(over);
  }, [locale]);

  return (
    <div className="mt-6 flex flex-col items-start gap-3" data-retry-notice="">
      {/* The region is always in the page, so that a screen reader hears the text arrive. */}
      <p role="status" className="font-semibold empty:sr-only">
        {time === null ? null : retryAt.replace("{time}", time)}
      </p>
      {time === null ? null : (
        <Link href={apiKeyRequestPath(locale)} prefetch={false} className={secondaryButton}>
          {requestKey}
        </Link>
      )}
    </div>
  );
}
