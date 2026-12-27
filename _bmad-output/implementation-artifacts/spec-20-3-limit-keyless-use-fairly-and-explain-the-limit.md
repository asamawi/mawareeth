---
title: 'Story 20.3: Limit keyless use fairly and explain the limit'
type: 'feature'
created: '2026-12-27'
status: 'done'
baseline_revision: 'b33c585bd7f0fc0e045c26ff41beb31116d4a9a4'
review_loop_iteration: 0
followup_review_recommended: false
context: ['{project-root}/_bmad-output/implementation-artifacts/epic-20-context.md', '{project-root}/AGENTS.md']
warnings: ['oversized']
deferred: []
---

<intent-contract>

## Intent

**Problem:** The public endpoints have no limit, so they are blocked in production, and a person who is limited is not told when to retry or how to ask for a key.

**Approach:** Put every public endpoint behind one admission call on the shared PostgreSQL window table (60 requests an hour for each IP address, one bucket). Answer 429 with the retry time and key instructions, 503 when the store fails. Count admitted calls as `api_call`, clean the windows with the existing timer, and route the endpoints in production. On Contact, the existing rate-limited state becomes a polite live region with a key-request action.

## Boundaries & Constraints

**Always:**
- Reuse `metrics.admission.admit`; no new table, no migration. One `admit` call for each external invocation.
- Order: read and validate the request, then admit, then any calculation, refusal, list or document. A validation error (400, 404, 405, 406, 413) never counts; results and refusals do.
- The scope is one constant that MCP (20.5) will share. The limit is a setting, default 60, at least 1.
- The client address comes only from the existing trusted `ClientThrottle.get_ident` (`NUM_PROXIES`, IPv6 by /64).
- No body, log line, metric or stored row holds the IP, a name, family data or an API key. Errors stay in English with a stable `error`.
- Endpoints stay sessionless: no `Set-Cookie`. Their only queries are the admission counter and the event count.
- A failed event count never changes the answer. An unrecognised `Authorization` header is ignored (per-IP limit).

**Never:** API keys, quotas, 401 (20.6). MCP or the `mcp_call` producer (20.5). Case link (20.4). API page, or preselecting the Contact topic from a URL (20.7). Capacity, alerts, store timeouts (20.8). No change to Contact's own limit or to the DRF throttles. No change to existing translations.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Within the limit | valid calculation, refusal, list or document request | unchanged 200; window +1; `api_call` +1 | N/A |
| Over the limit | request 61 in the window, any endpoint | no calculation; not counted as `api_call` | 429 `rate_limited`, `Retry-After`, body below |
| Invalid request | bad JSON, unknown code, amount with too many decimals, wrong method | as before; nothing counted, even over the limit | 400/405/413 as before |
| Store down | `admit` raises | no engine, list or document work | 503 `unavailable`; log outcome `admission_unavailable` |
| Spoofed header | client varies the left entries of `X-Forwarded-For` | same bucket | N/A |
| Two addresses | different trusted client entry | separate buckets | N/A |
| Concurrent | more parallel requests than the limit | exactly the limit are admitted | the rest 429 |
| Event store fails | `api_call` write fails | 200 as usual | redacted warning |
| Contact limited | 429 from the ticket endpoint | "Too many requests" text with the local time, `role="status"`, key action, typed input kept | N/A |

</intent-contract>

## Code Map

- `metrics/admission.py` -- `admit(scope, ident, limit, window_seconds)`, `AdmissionUnavailable`. Read-only.
- `support/views.py` -- `_ClientIdent` (only for `get_ident`) and the 429 precedent (`retry_after`, `retry_at` as `%Y-%m-%dT%H:%M:%SZ`).
- `api/throttling.py` `ClientThrottle.get_ident` -- trusted address.
- `public_api/views.py` -- `CalculateView.post`, `_ListView.get`, `OpenAPIView.get`; `_unavailable`, `_error_body`, `_log`.
- `public_api/calculate.py` -- `_case` still raises `RequestError` (amount decimals) after `_resolve`; a missing preset is a refusal. So admission belongs between `_case` and the first refusal or `family_from_session`. Its only caller is the view.
- `public_api/openapi.py` -- `ERROR_CODES`, `_errors`, `_list_operation`; `AdmissionError` is shared by 401 and 429. The document must not depend on the environment, so it never states the limit number. `test_openapi.py` reads error codes from `RequestError(...)` calls and `{'error': '...'}` literals.
- `metrics/events.py`, `metrics/DICTIONARY.md`, `metrics/tests.py` (`WIRED`, `PLANNED`) -- `api_call` is planned; `metrics.record.record(event, locale=, request=)`.
- `support/deletion.py` `purge` -- deletes `RateWindow` rows of scope `contact` only; `support/tests.py:1540` holds that other scopes survive. Run daily by `deploy/monitor.sh clear-sessions`.
- `mawareeth/settings.py` -- `PUBLIC_API_ENABLED` and its production guard; `public_api/tests/test_settings.py` tests it.
- `deploy/runtime.sh` -- `optional_app_keys`, `validate_optional_values`; an unlisted key is refused. `deploy/tests/test_compose_runtime.sh:445-465`, `deploy/README.md:11-22` and `:646`.
- `deploy/Caddyfile`, `deploy/caddy/edge/` -- already rebuild `X-Forwarded-For`. Read-only.
- `public_api/tests/base.py` -- `SimpleTestCase`, so any query fails. Keep that proof for everything but admission by patching the admission entry point there.
- `web/src/app/[locale]/contact/contact-form.tsx` -- `rate_limited` branch, `retryAt` state (unused in render), `role="alert"` global error. `web/src/i18n/messages.ts` `contact` has 8 Locales and `retryAt`. Tests: `contact-form.test.tsx:317`, `web/e2e/support-contact.spec.ts:103`.
- `support/topics.py` -- topic code `api_access`.

## Tasks & Acceptance

**Execution:**
- [x] `api/throttling.py`, `support/views.py` -- move `_ClientIdent` to `api/throttling.py` as `ClientIdent` and use it from Contact -- one trusted address reader.
- [x] `mawareeth/settings.py` -- add `PUBLIC_API_FREE_PER_IP_PER_HOUR` (env, default 60, integer of at least 1, else `ImproperlyConfigured`); remove the guard; `PUBLIC_API_ENABLED` defaults to on everywhere and can still be turned off.
- [x] `public_api/admission.py` -- `SCOPE`, the window, and one function that admits a request, records `api_call`, and otherwise raises a typed over-limit or unavailable error -- callable by MCP later.
- [x] `public_api/calculate.py`, `public_api/views.py` -- call it at the point the contract fixes; build the 429 and 503. `calculate` takes the admission callable as a required argument so no caller can skip it.
- [x] `public_api/openapi.py`, `public_api/openapi.json` -- `rate_limited` code, a `RateLimited` schema for 429 on all four paths; regenerate.
- [x] `metrics/events.py`, `metrics/DICTIONARY.md`, `metrics/tests.py` -- `api_call` wired, Story 20.3.
- [x] `support/deletion.py`, `support/tests.py`, `deploy/README.md` -- the purge also removes `public_api` windows; other scopes still survive.
- [x] `deploy/runtime.sh`, `deploy/tests/test_compose_runtime.sh`, `deploy/README.md` -- optional keys `PUBLIC_API_ENABLED` (`True`/`False`) and `PUBLIC_API_FREE_PER_IP_PER_HOUR` (1 to 6 digits, no leading zero), validated and passed to the app.
- [x] `public_api/tests/base.py`, `test_admission.py`, `test_openapi.py`, `test_settings.py` -- every API row of the matrix against PostgreSQL, a real concurrent test, and the schema of a real 429.
- [x] `web/src/app/[locale]/contact/contact-form.tsx`, `web/src/i18n/messages.ts`, `contact-form.test.tsx`, `web/e2e/support-contact.spec.ts` -- the limited text in a `role="status"` region that is always in the form, and a button (new text `requestApiKey`, 8 Locales) that selects the `api_access` topic and focuses the topic field without touching other input; hidden when that topic is not offered.
- [x] `_bmad-output/implementation-artifacts/deferred-work.md` -- native review of `contact.requestApiKey` in the 7 Locales other than English.

**Acceptance Criteria:**
- Given production settings and no override, when the URLs load, then the four endpoints are routed and each one consumes the same bucket.
- Given a full window, when the 429 is read, then its `detail` says when to retry, the limit, and to open a Ticket with the topic "API access" at the absolute Contact URL, and neither body nor logs hold the IP or anything from the request.
- Given a window stored before a restart or in another process, when the next request arrives, then it is still counted.
- Given a stale `public_api` window, when `purge_support_data` runs, then it is deleted and a current one is kept.
- Given a right-to-left Locale, when Contact is limited, then the text and action follow the page direction and the time is formatted for that Locale.

## Spec Change Log

## Review Triage Log

### 2026-12-27 — Review pass

Reviewer: one combined read-only codex call (deep tier) ran all five layers. The patches were applied by the parent, as the implementation subagent could only have been resumed in the background.

- verdicts: 48 findings — high 0, medium 2, low 33, false 13, maybe-false 0
- findings:
  - `[low]` `[reject]` blind-hunter: unavailable preset skips the currency decimals check — true, but the answer is a refusal, and the story counts refusals; checking would need a currency the missing preset cannot give
  - `[low]` `[reject]` blind-hunter: retry_at uses a second clock reading — only a counter delayed by seconds moves it, and only later, so a client never retries too early; `Retry-After` is unaffected
  - `[low]` `[reject]` blind-hunter: a slow event write uses the calculation budget — needs a 10 s database stall; store timeouts are Story 20.8
  - `[low]` `[reject]` blind-hunter: no budget check on the unavailable-preset refusal after admission — the refusal is correct and already built; a 503 would be worse
  - `[low]` `[reject]` blind-hunter: IPv6 /64 shares one allowance though the text says IP address — the existing rule for every limit here; ordinary clients never see it
  - `[low]` `[patch]` blind-hunter: the document does not explain the shared hourly limit — true; the description now says what counts and what the 429 gives
  - `[low]` `[reject]` blind-hunter: the key URL opens Contact with another topic selected — true; the 429 names the topic to choose, and Story 20.7 adds the preselection
  - `[false]` `[reject]` blind-hunter: the Contact key button does not say to wait — the text directly above it says to try again after the shown time
  - `[false]` `[reject]` blind-hunter: rotating DJANGO_KEY resets windows — a deploy keeps the key; a deliberate rotation is not one, and the keyed hash is what keeps addresses unreadable
  - `[low]` `[reject]` blind-hunter: window purge has no batch limit — one DELETE of one small row for each address and hour; no realistic daily volume nears the 240 s budget
  - `[medium]` `[patch]` blind-hunter: no endpoint test uses the real hour — confirmed; `HourTests` holds the clock and checks minutes 0, 59 and 60
  - `[low]` `[patch]` blind-hunter: the cookie assertion reads the wrong collection — confirmed; now `response.cookies`, on admitted, limited and unavailable answers
  - `[false]` `[reject]` blind-hunter: the patch file corrupts translations — the file and `messages.ts` are intact UTF-8; the reviewer decoded it wrongly
  - `[low]` `[reject]` edge-case-hunter: unavailable preset with too many decimals — the answer is a refusal, and the story counts refusals
  - `[low]` `[reject]` edge-case-hunter: retry_at after a slow counter — only later, never early; needs a delay of seconds
  - `[low]` `[reject]` edge-case-hunter: stalled event write — needs a 10 s database stall; store timeouts are Story 20.8
  - `[low]` `[reject]` edge-case-hunter: unavailable preset after the deadline — the refusal is correct and already built
  - `[low]` `[reject]` edge-case-hunter: IPv4-mapped IPv6 addresses share a /64 — Caddy and Cloudflare write IPv4 clients in IPv4 form; existing shared code
  - `[low]` `[reject]` edge-case-hunter: no client address at all — Caddy always sets the header and WSGI the peer; a shared bucket fails safe
  - `[low]` `[reject]` edge-case-hunter: HEAD consumes and has no body — `Retry-After` is still sent; ordinary clients send GET
  - `[low]` `[reject]` edge-case-hunter: purge passes its deadline on a large backlog — one DELETE of small rows; no realistic volume
  - `[low]` `[reject]` edge-case-hunter: malformed 429 on Contact — the server always sends both fields; existing fallback
  - `[false]` `[reject]` edge-case-hunter: submitting again at once gives another 429 — that is the limit, and the shown time says so
  - `[low]` `[patch]` edge-case-hunter: the test helper loses rows at midnight or by country — confirmed; it now sums
  - `[false]` `[reject]` edge-case-hunter: a thread may outlive its join — the status list would then be short and the test fails
  - `[low]` `[reject]` edge-case-hunter: claim: OPTIONS is not behind admission — true; it returns fixed framework metadata, with no engine, list or document work
  - `[low]` `[reject]` edge-case-hunter: claim: the 429 log holds the Heir count — a bare count, the field Story 20.1 fixed for this log line; no family data
  - `[false]` `[reject]` edge-case-hunter: claim: a rotated secret loses the window — a restart or deploy keeps the key
  - `[false]` `[reject]` edge-case-hunter: claim: MCP calls would count as api_call — no MCP caller exists; Story 20.5 owns that event and passes it
  - `[medium]` `[patch]` verification-gap: the one-hour window is replaced in every endpoint test — `HourTests` added
  - `[low]` `[patch]` verification-gap: the store-failure body is only partly checked — the whole body and its language are asserted on all four endpoints
  - `[low]` `[patch]` verification-gap: the cookie check misses the cookie collection — now `response.cookies`, on admitted, limited and unavailable answers
  - `[low]` `[patch]` verification-gap: the country of `api_call` is never asserted — test added for a vouched, an invalid and a missing country
  - `[low]` `[patch]` verification-gap: the Case link and the second submission are untested — the browser test fills it and checks the second request
  - `[low]` `[patch]` verification-gap: the off switch is checked for one route — now all four
  - `[low]` `[patch]` verification-gap: the retry constraints can weaken unseen — the header schema and its minimum are asserted
  - `[low]` `[reject]` verification-gap: other: admission and the event are inside the budget — needs a 10 s database stall; store timeouts are Story 20.8
  - `[low]` `[patch]` verification-gap: other: helper loses counts at midnight — it now sums
  - `[low]` `[reject]` verification-gap: other: retry_at from a later clock — only later, never early; needs a delay of seconds
  - `[false]` `[reject]` intent-alignment: MCP and `mcp_call` absent — no MCP server exists until Story 20.5, which the epic says uses this bucket
  - `[false]` `[reject]` intent-alignment: the localized state answers the Contact limit, not the API limit — UX-DR68 names Contact and the API page; the page arrives in Story 20.7
  - `[false]` `[reject]` intent-alignment: key route appears only after Contact is limited — the API answer names the URL and topic; preselection is Story 20.7
  - `[false]` `[reject]` intent-alignment: no deployment transition is exercised — the counter is a database row; a stored window from elsewhere is tested
  - `[false]` `[reject]` intent-alignment: Caddy is not in the address tests — the chains tested are those the two edge modes write; Caddy files are unchanged
  - `[false]` `[reject]` intent-alignment: no prefilled link in results — the epic gives the Case link to Story 20.4
  - `[low]` `[reject]` intent-alignment: unavailable preset with bad decimals is not tested together — the answer is a refusal, and the story counts refusals
  - `[low]` `[patch]` cross-story-contract: the admission 503 envelope is not fully checked — the whole body is asserted on all four endpoints
  - `[low]` `[reject]` cross-story-contract: HEAD 429 has no body or test — `Retry-After` is still sent; ordinary clients send GET

## Design Notes

Validation comes before admission because the story exempts validation errors from the count and allows only one atomic consume; "before parsing into the engine" is the building of the engine Family. The lists and the document are limited too: the story puts "the public endpoints from Story 20.1 and 20.2" behind admission, which replaces 20.2's zero-write rule for lists. UX-DR68 names the API page and Contact as the rate-limited surfaces; the API page does not exist until 20.7.

```json
{"error": "rate_limited", "detail": "Too many requests; try again after 2026-12-27T11:00:00Z. ...",
 "retry_after": 1520, "retry_at": "2026-12-27T11:00:00Z", "key_request_url": "https://<host>/en/contact/"}
```

Event Locale: the calculation's Locale; for a list the one asked for (none is `en`, `all` is `unknown`); for the document `en`.

## Verification

**Commands:**
- `uv run python manage.py public_api_openapi --check` -- expected: exit 0
- `uv run python manage.py makemigrations --check --dry-run` -- expected: no changes
- `uv run python scripts/test_changed.py` -- expected: all pass
- `bash deploy/tests/test_compose_runtime.sh` -- expected: pass (GitHub Actions runs it if this host cannot)
- in `web/`: `npm run lint`, `npm run typecheck`, `npm run i18n`, `npm test`, then `npm run build` with `WHATSAPP_NUMBER=+15555550100` and `npx playwright test e2e/support-contact.spec.ts --project=chromium` -- expected: all pass

## Auto Run Result

Status: done

**Summary:** Every public endpoint is behind one shared admission call: 60 requests an hour for each IP address, exact across workers and slots. Over it, the answer is 429 with the retry time and key instructions; with the store down, 503. Admitted calls count as `api_call`, the daily purge removes old windows, and the endpoints are routed in production. Contact announces its limit politely and offers a key request.

**Files changed:**
- `public_api/admission.py` -- the one admission call, its bucket and its window.
- `public_api/calculate.py`, `public_api/views.py`, `public_api/lists.py` -- validate, admit, then work; the 429 and 503.
- `public_api/openapi.py`, `public_api/openapi.json` -- `rate_limited`, the 429 schema on all paths, and the limit explained.
- `api/throttling.py`, `support/views.py` -- one trusted address reader, shared with Contact.
- `mawareeth/settings.py`, `deploy/runtime.sh` -- the limit setting, the guard removed, two optional runtime keys.
- `metrics/events.py`, `metrics/DICTIONARY.md` -- `api_call` is wired.
- `support/deletion.py`, `deploy/README.md` -- the purge covers `public_api` windows; the new keys are documented.
- `web/src/app/[locale]/contact/contact-form.tsx`, `web/src/i18n/messages.ts` -- the polite limit text and the key action in 8 Locales.
- Tests: `public_api/tests/` (new `test_admission.py`), `metrics/tests.py`, `support/tests.py`, `deploy/tests/test_compose_runtime.sh`, `contact-form.test.tsx`, `web/e2e/support-contact.spec.ts`.
- `_bmad-output/implementation-artifacts/deferred-work.md` -- native review of the new text.

**Review:** 9 entries patched (high 0, medium 1, low 8), none deferred. Rejected:
- unavailable preset skips the currency decimals check: true, but the answer is a refusal, and the story counts refusals; checking would need a currency the missing preset cannot give.
- retry_at uses a second clock reading: only a counter delayed by seconds moves it, and only later, so a client never retries too early; `Retry-After` is unaffected.
- a slow event write uses the calculation budget: needs a 10 s database stall; store timeouts are Story 20.8.
- no budget check on the unavailable-preset refusal after admission: the refusal is correct and already built; a 503 would be worse.
- IPv6 /64 shares one allowance though the text says IP address: the existing rule for every limit here; ordinary clients never see it.
- the key URL opens Contact with another topic selected: true; the 429 names the topic to choose, and Story 20.7 adds the preselection.
- the Contact key button does not say to wait: the text directly above it says to try again after the shown time.
- rotating DJANGO_KEY resets windows: a deploy keeps the key; a deliberate rotation is not one, and the keyed hash is what keeps addresses unreadable.
- window purge has no batch limit: one DELETE of one small row for each address and hour; no realistic daily volume nears the 240 s budget.
- the patch file corrupts translations: the file and `messages.ts` are intact UTF-8; the reviewer decoded it wrongly.
- unavailable preset with too many decimals: the answer is a refusal, and the story counts refusals.
- retry_at after a slow counter: only later, never early; needs a delay of seconds.
- stalled event write: needs a 10 s database stall; store timeouts are Story 20.8.
- unavailable preset after the deadline: the refusal is correct and already built.
- IPv4-mapped IPv6 addresses share a /64: Caddy and Cloudflare write IPv4 clients in IPv4 form; existing shared code.
- no client address at all: Caddy always sets the header and WSGI the peer; a shared bucket fails safe.
- HEAD consumes and has no body: `Retry-After` is still sent; ordinary clients send GET.
- purge passes its deadline on a large backlog: one DELETE of small rows; no realistic volume.
- malformed 429 on Contact: the server always sends both fields; existing fallback.
- submitting again at once gives another 429: that is the limit, and the shown time says so.
- a thread may outlive its join: the status list would then be short and the test fails.
- OPTIONS is not behind admission: true; it returns fixed framework metadata, with no engine, list or document work.
- the 429 log holds the Heir count: a bare count, the field Story 20.1 fixed for this log line; no family data.
- a rotated secret loses the window: a restart or deploy keeps the key.
- MCP calls would count as api_call: no MCP caller exists; Story 20.5 owns that event and passes it.
- admission and the event are inside the budget: needs a 10 s database stall; store timeouts are Story 20.8.
- retry_at from a later clock: only later, never early; needs a delay of seconds.
- MCP and `mcp_call` absent: no MCP server exists until Story 20.5, which the epic says uses this bucket.
- the localized state answers the Contact limit, not the API limit: UX-DR68 names Contact and the API page; the page arrives in Story 20.7.
- key route appears only after Contact is limited: the API answer names the URL and topic; preselection is Story 20.7.
- no deployment transition is exercised: the counter is a database row; a stored window from elsewhere is tested.
- Caddy is not in the address tests: the chains tested are those the two edge modes write; Caddy files are unchanged.
- no prefilled link in results: the epic gives the Case link to Story 20.4.
- unavailable preset with bad decimals is not tested together: the answer is a refusal, and the story counts refusals.
- HEAD 429 has no body or test: `Retry-After` is still sent; ordinary clients send GET.

**Follow-up review recommended:** false (no high and one medium entry patched).

**Verification:** after the patches: `public_api_openapi --check` current; `makemigrations --check --dry-run` no changes; `scripts/test_changed.py` 1649 tests, OK, 3 skipped; `deploy/tests/test_compose_runtime.sh` passed (its symlink checks skip on Windows); web lint, typecheck and i18n clean, `npm test` 1207 passed, build OK, `support-contact.spec.ts` in chromium 33 passed. Not run: the full Django suite and other browser specs (GitHub Actions), and a real Caddy or two-slot deployment.

**Residual risks:**
- The public API goes live in production with the next deploy, before Stories 20.4 to 20.8. `PUBLIC_API_ENABLED=False` in `runtime.env` keeps it off.
- The window is a fixed clock hour, so up to 120 calls can fall around an hour boundary.
- Invalid requests are never counted, so only their size and parsing bounds limit them.
- Contact text in 7 Locales awaits native review.
