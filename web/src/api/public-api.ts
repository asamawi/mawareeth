/**
 * The one thing the API page reads from the server — Story 20.7.
 *
 * fetchFreeLimit — GET /api/v1/public-api/
 *   The free limit of the public API, which the server holds as configuration. An internal
 *   endpoint: reading it does not count against the visitor's limit. Never throws.
 */
const URL = "/api/v1/public-api/";
const TIMEOUT_MS = 10_000;

/** Requests an hour for each IP address, or null on any failure or a value that is not a whole number of at least 1. */
export async function fetchFreeLimit(signal: AbortSignal, timeoutMs = TIMEOUT_MS): Promise<number | null> {
  const controller = new AbortController();
  const abort = () => controller.abort();
  const timeout = setTimeout(abort, timeoutMs);
  signal.addEventListener("abort", abort, { once: true });
  if (signal.aborted) controller.abort();
  try {
    const response = await fetch(URL, { signal: controller.signal, headers: { Accept: "application/json" } });
    if (!response.ok) return null;
    const limit = ((await response.json()) as { free_per_ip_per_hour?: unknown }).free_per_ip_per_hour;
    return typeof limit === "number" && Number.isSafeInteger(limit) && limit >= 1 ? limit : null;
  } catch {
    return null;
  } finally {
    clearTimeout(timeout);
    signal.removeEventListener("abort", abort);
  }
}
