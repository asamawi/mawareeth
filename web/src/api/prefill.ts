/** The two endpoints behind a prefilled Case link. The token travels in POST bodies only. */
import { locales, type Locale } from "../i18n/catalog.generated.ts";
import { parseCase, write, type Case, type WriteOptions } from "./case.ts";

const PREFILL_URL = "/api/v1/case/prefill/";

type Failure = { kind: "unusable" } | { kind: "throttled" } | { kind: "failed" };
export type CheckResult = Failure | { kind: "ready"; locale: Locale };
export type RedeemResult =
  | Failure
  | { kind: "opened"; case: Case; locale: Locale }
  /** A live Case would be replaced; both are null when the server cannot read it. */
  | { kind: "exists"; caseId: string | null; revision: number | null };

/** The Case the visitor agreed to lose. */
export type Agreed = { caseId: string | null; revision: number | null };

const isLocale = (value: unknown): value is Locale => (locales as readonly unknown[]).includes(value);

async function failure(response: Response): Promise<Failure | null> {
  if (response.status === 429) return { kind: "throttled" };
  if (response.status === 404 || response.status === 410) {
    // Only the server's own codes mean the link is unusable; any other 404 is a fault to retry.
    const body = await response.json().catch(() => null);
    return { kind: ["unknown", "expired", "used"].includes(body?.error) ? "unusable" : "failed" };
  }
  return response.ok ? null : { kind: "failed" };
}

export async function checkPrefill(signal: AbortSignal, token: string, options: WriteOptions = {}): Promise<CheckResult> {
  return (await write<CheckResult>(signal, options, { method: "POST", url: PREFILL_URL, body: JSON.stringify({ token }) }, async (response) => {
    const error = await failure(response);
    if (error) return error;
    const body = await response.json();
    return body.status === "ready" && isLocale(body.locale) ? { kind: "ready", locale: body.locale } : { kind: "failed" };
  })) ?? { kind: "failed" };
}

export async function redeemPrefill(signal: AbortSignal, token: string, agreed: Agreed | null, options: WriteOptions = {}): Promise<RedeemResult> {
  const body = agreed ? { token, replace: true, case_id: agreed.caseId, revision: agreed.revision } : { token };
  return (await write<RedeemResult>(signal, options, { method: "POST", url: `${PREFILL_URL}redeem/`, body: JSON.stringify(body) }, async (response) => {
    if (response.status === 409) {
      const found = await response.json();
      return found.error === "case_exists"
        ? { kind: "exists", caseId: typeof found.case_id === "string" ? found.case_id : null, revision: typeof found.revision === "number" ? found.revision : null }
        : { kind: "failed" };
    }
    const error = await failure(response);
    if (error) return error;
    const found = await response.json();
    const kase = parseCase(found);
    return kase && isLocale(found.locale) ? { kind: "opened", case: kase, locale: found.locale } : { kind: "failed" };
  })) ?? { kind: "failed" };
}
