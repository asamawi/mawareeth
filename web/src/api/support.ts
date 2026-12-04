/**
 * Support Contact API — Story 13.2.
 *
 * fetchContactMeta  — GET /api/v1/support/contact/?locale={locale}
 *   Returns the topic list, a fresh form_token and the message character limit.
 *   Uses plain fetch with an Accept-Language header; never throws.
 *
 * submitTicket      — POST /api/v1/support/tickets/
 *   CSRF-bearing write via write<T>() from case.ts.
 *   Returns a typed union of success / field-error / rate-limit / network; never throws.
 */
import { write, type WriteOptions } from "./case.ts";

const CONTACT_META_URL = "/api/v1/support/contact/";
const TICKET_URL = "/api/v1/support/tickets/";
const TIMEOUT_MS = 15_000;

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

export type Topic = { code: string; label: string };

export type ContactMeta = {
  topics: Topic[];
  form_token: string;
  limits: { message_max: number };
};

export type TicketSuccess = {
  ticket: { number: number };
  email: "sent" | "pending";
};

export type FieldErrors = Record<string, string>;

export type TicketErrorPayload =
  | { kind: "invalid"; fields: FieldErrors }
  | { kind: "rejected" }
  | { kind: "too_large" }
  | { kind: "rate_limited"; retry_after: number; retry_at: string }
  | { kind: "network" };

export type TicketResult =
  | { ok: true; data: TicketSuccess }
  | { ok: false; error: TicketErrorPayload };

export type SubmitBody = {
  form_token: string;
  topic: string;
  message: string;
  email: string;
  case_link: string;
  website: string;
  locale: string;
  idempotency_key: string;
};

// ---------------------------------------------------------------------------
// fetchContactMeta
// ---------------------------------------------------------------------------

/**
 * Loads the topic list, a signed form_token and the message length limit.
 * Returns null on any network or server failure; never throws.
 */
export async function fetchContactMeta(
  signal: AbortSignal,
  locale: string,
): Promise<ContactMeta | null> {
  const controller = new AbortController();
  const abort = () => controller.abort();
  const timeout = setTimeout(abort, TIMEOUT_MS);
  signal.addEventListener("abort", abort, { once: true });
  if (signal.aborted) controller.abort();
  try {
    const url = `${CONTACT_META_URL}?locale=${encodeURIComponent(locale)}`;
    const response = await fetch(url, {
      signal: controller.signal,
      headers: {
        Accept: "application/json",
        "Accept-Language": locale,
      },
    });
    if (!response.ok) return null;
    const data = (await response.json()) as ContactMeta;
    if (
      !Array.isArray(data?.topics) ||
      typeof data?.form_token !== "string" ||
      typeof data?.limits?.message_max !== "number"
    ) return null;
    return data;
  } catch {
    return null;
  } finally {
    clearTimeout(timeout);
    signal.removeEventListener("abort", abort);
  }
}

// ---------------------------------------------------------------------------
// submitTicket
// ---------------------------------------------------------------------------

/**
 * POSTs a Contact submission and returns a typed result.
 * Returns null only when the CSRF/session layer failed (treated as network error by callers).
 */
export async function submitTicket(
  signal: AbortSignal,
  options: WriteOptions,
  body: SubmitBody,
): Promise<TicketResult | null> {
  return write<TicketResult>(
    signal,
    { ...options, timeoutMs: TIMEOUT_MS },
    { method: "POST", url: TICKET_URL, body: JSON.stringify(body) },
    async (response): Promise<TicketResult | null> => {
      if (response.status === 201 || response.status === 200) {
        const data = (await response.json()) as TicketSuccess;
        if (typeof data?.ticket?.number !== "number" || (data.email !== "sent" && data.email !== "pending")) {
          return { ok: false, error: { kind: "network" } };
        }
        return { ok: true, data };
      }
      if (response.status === 400) {
        const data = (await response.json()) as { error: string; fields?: FieldErrors };
        if (data?.error === "invalid" && data.fields) {
          return { ok: false, error: { kind: "invalid", fields: data.fields } };
        }
        return { ok: false, error: { kind: "rejected" } };
      }
      if (response.status === 413) return { ok: false, error: { kind: "too_large" } };
      if (response.status === 429) {
        const data = (await response.json()) as { retry_after: number; retry_at: string };
        return {
          ok: false,
          error: { kind: "rate_limited", retry_after: data.retry_after, retry_at: data.retry_at },
        };
      }
      return { ok: false, error: { kind: "network" } };
    },
  );
}

// ---------------------------------------------------------------------------
// confirmDeletion
// ---------------------------------------------------------------------------

const DELETION_URL = "/api/v1/support/deletion/confirm/";

export type DeletionResult = { kind: "deleted" } | { kind: "invalid" } | { kind: "retry" };

/**
 * POSTs the emailed token to delete the Ticket. 404 means invalid, expired or already used; anything else
 * that is not a 200 (or a failed write) is retryable. Never throws.
 */
export async function confirmDeletion(
  signal: AbortSignal,
  options: WriteOptions,
  token: string,
): Promise<DeletionResult> {
  const result = await write<DeletionResult>(
    signal,
    { ...options, timeoutMs: TIMEOUT_MS },
    { method: "POST", url: DELETION_URL, body: JSON.stringify({ token }) },
    async (response): Promise<DeletionResult> => {
      if (response.status === 200) {
        // Only the endpoint's own JSON counts: an HTML fallback page also answers 200.
        const data = (await response.json().catch(() => null)) as { deleted?: unknown } | null;
        return data?.deleted === true ? { kind: "deleted" } : { kind: "retry" };
      }
      if (response.status === 404) return { kind: "invalid" };
      return { kind: "retry" };
    },
  );
  return result ?? { kind: "retry" };
}
