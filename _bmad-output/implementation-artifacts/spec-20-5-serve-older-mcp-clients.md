---
title: 'Story 20.5 follow-up: serve MCP clients that open with initialize'
type: 'feature'
created: '2026-12-28'
status: 'done'
baseline_revision: '2873f7fe02990726f8bc0f94c25395240de5177c'
review_loop_iteration: 0
followup_review_recommended: false
context: ['{project-root}/_bmad-output/implementation-artifacts/epic-20-context.md', '{project-root}/AGENTS.md']
warnings: ['oversized']
deferred:
  - summary: >-
      The official Python SDK 1.x ends its connection when a tool call is answered 429, 401 or 503, so the assistant sees no reason or retry time.
    evidence: |-
      Run by hand on 2026-12-28 with `mcp` 1.30.0: its transport calls `raise_for_status` on any 4xx but 202 and 404, without reading the body. Python 2.3.0 and the TypeScript SDKs show the body. The intent asks for the same limit and for 401 for a revoked key, so the statuses stay. Answering older clients at 200 with the same JSON-RPC error would show the reason, but it would change the rule for the status, `Retry-After` and the alert counts: the owner's choice.
    location: >-
      public_api/mcp.py, `_call`
    severity: medium
---

<intent-contract>

## Intent

**Problem:** The MCP server speaks revision 2026-07-28 only and refuses clients that open with `initialize`. The official TypeScript clients do so by default, and Anthropic documents that some Claude connections do too.

**Approach:** The same endpoint also serves the older Streamable HTTP revisions `2025-11-25`, `2025-06-18` and `2025-03-26`, without state: each request says by itself which rules it follows. The owner decided this on 2026-12-28; it replaces the "2026-07-28 only" rule, so the planning text changes first.

## Boundaries & Constraints

**Always:**
- Same URL, three tools, tool results, limit, keys, `mcp_call` event, billing, batch bound (1 to 5, every message checked before any work), body rules, Origin rule and redacted logs for all revisions. Tool answers of 429, 401 and 503 keep their HTTP status, `Retry-After`, code, message and data.
- Era of a request: `params._meta` with one of the two `io.modelcontextprotocol/` keys the server reads (`protocolVersion`, `clientCapabilities`) means 2026-07-28 rules, unchanged. Without them: `initialize` is the handshake whatever the version header says; any other request is older when `MCP-Protocol-Version` is an older served revision, or absent (the specification says to assume 2025-03-26).
- `initialize` answers with the requested revision when it is one of the three, else with `2025-11-25`. The result is `protocolVersion`, `capabilities {tools: {}}`, `serverInfo`, `instructions`.
- Older results have no `resultType`, `ttlMs`, `cacheScope` or `_meta`; a `ping` answer is exactly `{}`. `Mcp-Method` and `Mcp-Name` are not required and not compared.
- Stateless: no session id, cookie, stored state or need for an earlier `initialize`. GET and DELETE answer 405. `initialize`, its notification, `ping` and `tools/list` use no unit; each valid tool call uses one.
- What a 2026-07-28 client sends and gets stays the same, `server/discover` included; only the words of an error message that said that revision is the only one may change.
- CI runs the official Python client in default and legacy modes.

**Never:** The two-endpoint HTTP+SSE transport or revision 2024-11-05; SSE; sessions; new methods beyond `initialize` and `ping`; a new env variable; the revision or client name in a log line; saying that Claude or ChatGPT work; filling a gate result; editing `sprint-status.yaml`; npm packages in the repository.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Handshake | `initialize` for each served older revision | 200, that revision | no unit |
| Handshake, other version | `2024-11-05`, `2026-07-28`, unknown text | 200, `2025-11-25` | client may disconnect |
| Handshake, bad params | no object, or `protocolVersion` no string | 200, `-32602` | no unit |
| Handshake in an array | also alone in it | 400, `-32600` | no work |
| Handshake with 2026-07-28 `_meta` | | 404, `-32601` | unchanged |
| Initialized | notification with or without an older version header | 202, empty | |
| Notification, unserved version header | | 400, `-32602`, no id | |
| Ping, list | older header or none | 200, `{}` / the same three tools | no unit |
| Tool call | older header or none | 200, same `content`, `structuredContent`, `isError` as for 2026-07-28 | one unit if valid |
| Older request, unknown method or tool, arguments no object | single message | 200 with `-32601` / `-32602` / `-32602` | no unit |
| The same inside a batch | | 404 / 400 / 400, whole batch refused | no unit |
| No `_meta` keys, other version header | not `2026-07-28` | 400, `-32602`, `data {supported, requested}` naming the older revisions | logged `unsupported_version` |
| No `_meta` keys, header `2026-07-28` | not `initialize` | 400, `-32602` | unchanged |
| Batch of older calls | 1 to 5 | as today: each call admitted and answered on its own | |
| Bad Origin, over the limit, revoked key, store down | older client | 403, 429, 401, 503 as today | |

</intent-contract>

## Code Map

- `public_api/mcp.py` -- all server code. `_checked(message, headers)` holds the envelope rules and returns `(id, method, params)`; `_envelope` applies them to a batch; `_result` adds `resultType` and `_meta`; `_call` makes tool answers; `_answer` dispatches; `MCPView.post` logs, sets statuses and joins a batch. `_SERVED` and the module docstring state "only". Pass the era along with each checked request; keep one code path for tools.
- `public_api/log_metrics.py` -- `_ANSWERED` lists the outcomes counted as `ok`: the new outcomes `initialized` and `pong` must be in it. The line format does not change, so `deploy/monitor.sh` and the alerts stay correct. A refusal at status 200 (`unknown_method`) already counts as `invalid`.
- `public_api/load.py` -- `MCP_VERSION`; its calls stay on 2026-07-28. Nothing to change: the tool path is the same.
- `public_api/tests/test_mcp.py` -- `message`, `headers_for`, `send`, `MCPTestCase.rejected`, `MCPAdmissionTests` (window, `counted`). `test_an_older_client_is_told_the_version` states the old rule. `test_log_metrics.py` `EndpointTests` feeds real lines to the counter. `test_keys.py` has the revoked and billed MCP cases.
- `public_api/tests/test_mcp_client.py` -- `mcp.Client(url, mode='legacy')` opens with `initialize`; `test_a_client_of_an_older_revision_shows_the_version_that_is_served` states the old rule.
- `web/src/app/[locale]/api/page.tsx`, `page.test.tsx`, `examples.json`, `web/src/i18n/public-pages.ts` (`mcpProtocol`, 8 Locales, "{revision} only") -- the page's claim. `public_api/tests/test_page_examples.py` posts the examples.
- `_bmad-output/implementation-artifacts/wave-4-checklist.md` -- the outcome table under "If a step fails".
- `metrics/DICTIONARY.md` (`mcp_call`), `deploy/README.md` (`PUBLIC_API_ENABLED`, "Public API metrics"), `web/README.md` ("The API page") -- documentation.
- Planning: `epics.md` line ~359 (AD-22 copy), ~436 (stack list), Story 20.5 ~4024 to 4060; `ARCHITECTURE-SPINE.md` AD-22 ~224, stack table ~340, and its `.memlog.md`; `epic-20-context.md` ~50.
- Specification facts (read 2026-12-28): a server that supports the requested version MUST answer with it, else with another it supports, SHOULD be its latest. An unsupported version header MUST get 400; an absent one SHOULD be read as 2025-03-26. 2025-03-26 servers MUST accept batches, without `initialize`; 2025-06-18 removed batches. GET may answer 405 when there is no stream. A 2026-07-28 server that serves both eras goes by `_meta` or `initialize`.

## Tasks & Acceptance

**Execution:**
- [x] `_bmad-output/planning-artifacts/epics.md`, `.../ARCHITECTURE-SPINE.md`, `.../.memlog.md`, then `_bmad-output/implementation-artifacts/epic-20-context.md` -- record the owner decision of 2026-12-28 and the served revisions -- the plan leads the code.
- [x] `public_api/mcp.py`, `public_api/log_metrics.py` -- the older revisions as above.
- [x] `public_api/tests/test_mcp.py`, `test_log_metrics.py`, `test_keys.py` -- every matrix row, units, billing and logs for older requests.
- [x] `public_api/tests/test_mcp_client.py` -- run the tests of connecting, lists, calculations, input error, limit and revoked key in both client modes, and compare each with the public API.
- [x] `web/src/app/[locale]/api/examples.json`, `page.tsx`, `page.test.tsx`, `web/src/i18n/public-pages.ts`, `public_api/tests/test_page_examples.py` -- the page names the four revisions in all 8 Locales; a test holds its list equal to the server's.
- [x] `metrics/DICTIONARY.md`, `deploy/README.md`, `web/README.md`, `wave-4-checklist.md`, `deferred-work.md` -- documentation; native review of the changed page text is wanted. Results stay pending.
- [x] By hand, against a local server: the official TypeScript client 2.x (default, legacy, auto, pinned) and the latest TypeScript SDK 1.x, installed outside the repository and removed afterwards.

**Acceptance Criteria:**
- Given the official Python client in legacy mode, when it connects by URL, then it lists the three tools and each result equals the public API's for the same input.
- Given the official TypeScript clients in the settings that were refused, when they connect, then they list and call the tools.
- Given a client of 2026-07-28, when it sends any request, then status, code and result are those of before this change.
- Given an older client that connects, lists and calls one tool, when the counters are read, then one unit and one `mcp_call` are there, and no session row or cookie.
- Given the API page in any Locale, when it is read, then it names the served revisions, and no text says that only 2026-07-28 is served.

## Spec Change Log

## Review Triage Log

### 2026-12-28 — Review pass
- Layers ran as one read-only codex call (tier deep), no fallback. `intent` rows are the auditor's divergences.
- verdicts: 69 findings — high 0, medium 7, low 58, false 4, maybe-false 0
- findings:
  - `[low]` `[patch]` blind: `initialize` is served whatever its version header says, while the epic's criterion rejects a bad one — the handshake negotiates in its body; the criterion now says so.
  - `[low]` `[reject]` blind: a handshake without `capabilities` or `clientInfo` succeeds — nothing reads them; every SDK sends them, and a check would only add refusals.
  - `[low]` `[reject]` blind: a headerless call with `_meta: []` is served as older and paid — it is one valid tool call from its caller's point of view, and no client sends such a `_meta`.
  - `[low]` `[reject]` blind: one modern key exempts a notification from the version check — as before this change; nothing is done for a notification.
  - `[low]` `[reject]` blind: `notifications/initialized` with scalar params — nothing is done for it.
  - `[low]` `[patch]` blind: the docstring says any `io.modelcontextprotocol/` key — it now names the two.
  - `[low]` `[reject]` blind: error messages to modern clients changed — the old words said that only 2026-07-28 is served, which is no longer true; codes, statuses and data are asserted.
  - `[low]` `[patch]` blind: the SDK tests pass `mode='auto'` instead of using the default — the base class gives no mode again.
  - `[low]` `[patch]` blind: ids of older results are not compared — value and type are compared, with 0 and a string.
  - `[low]` `[patch]` blind: the log test looks for `'client'` in quotes — unique sentinels now.
  - `[low]` `[patch]` blind: billing totals hide a swapped charge — asserted after each step.
  - `[low]` `[patch]` blind: shapes inside an older batch are not checked — ping and calculation members are.
  - `[low]` `[reject]` blind: the page's example is only for 2026-07-28 — it is correct as shown; older clients are SDKs that make their own requests.
  - `[low]` `[reject]` blind: `unsupported_version` also covers an older version in modern `_meta` — no client sends that; the table names the usual cause.
  - `[low]` `[patch]` edge: `initialize` with an unserved header — same fix as the first row.
  - `[low]` `[reject]` edge: handshake without `capabilities` or `clientInfo` — as above.
  - `[low]` `[reject]` edge: `clientInfo` without name or version — as above.
  - `[low]` `[reject]` edge: scalar or array `_meta` — as above.
  - `[low]` `[reject]` edge: notification with one modern key — as above.
  - `[low]` `[reject]` edge: notification with scalar params — as above.
  - `[low]` `[reject]` edge: `tools/list` with a cursor that is no string — the server never gives a cursor out.
  - `[low]` `[reject]` edge: a request that also has `result` or `error` — one paid, valid call, and no client sends it.
  - `[false]` `[reject]` edge: the refusal of a notification has no `id` — the 2025-11-25 schema makes it optional and the transport asks for "no id"; the SDK's sender does not read that body.
  - `[low]` `[patch]` edge: ids of older results — as above.
  - `[low]` `[patch]` edge: client name in the log — as above.
  - `[low]` `[patch]` edge: SDK default — as above.
  - `[low]` `[reject]` edge: the SDK tests of the limit and the key do not call the API beside it — `test_mcp.py` and `test_keys.py` compare those bodies.
  - `[low]` `[patch]` gap: one modern key with an absent or older header is untested — tested for both keys.
  - `[medium]` `[patch]` gap: no test spends one limit from both generations — the shared-bucket test now mixes the API, modern, older and headerless calls.
  - `[low]` `[patch]` gap: which older calls are billed — as above, with a refusal and an input error.
  - `[low]` `[patch]` gap: `api_call` and the Locale of older calls — the unit test runs for both generations.
  - `[low]` `[patch]` gap: client identity in the log — as above.
  - `[low]` `[patch]` gap: SDK default — as above.
  - `[low]` `[patch]` gap: correlation fields — as above.
  - `[medium]` `[patch]` gap: a real client negotiates only 2025-11-25 — the SDK now negotiates each older revision in CI; by hand TypeScript SDK 1.11.0 and 1.17.0 did so by themselves.
  - `[low]` `[patch]` gap: older batch bound and member shapes — six messages are refused, and shapes are checked.
  - `[low]` `[patch]` gap: the revision list's separators and direction — the paragraph is compared in each Locale.
  - `[low]` `[reject]` gap, other: notification with one modern key — as above.
  - `[low]` `[reject]` gap, other: handshake fields — as above.
  - `[false]` `[reject]` gap, other: refusal without `id` — as above.
  - `[medium]` `[patch]` intent: CI connects with a real client at 2025-11-25 only, and no TypeScript client runs in CI — first part as above; the second is by the intent, run by hand.
  - `[low]` `[reject]` intent: `structuredContent` is sent to 2025-03-26 too — results of that revision may hold more fields, the intent wants the same answers, and SDK 1.11.0 reads them.
  - `[low]` `[patch]` intent: header rule of `initialize` — as the first row.
  - `[low]` `[reject]` intent: older calls work without a handshake — a server without state cannot know, and the specification names the revision to assume.
  - `[medium]` `[patch]` intent: shared limit is shown only for each generation alone — as above.
  - `[false]` `[reject]` intent: a listing uses a unit but is not billed — the metering rule of Story 20.6 for the API and MCP alike.
  - `[low]` `[reject]` intent: a revoked key inside a mixed batch gives HTTP 200 with a 401 member — the batch rule of Story 20.5, unchanged.
  - `[low]` `[reject]` intent: wording to modern clients — as above.
  - `[low]` `[reject]` intent: page example and restore probe are modern only — both work as shown.
  - `[low]` `[reject]` intent: a diff cannot show that the plan came first — true; one commit holds both.
  - `[false]` `[reject]` contract: the SDK's general adapter wants an `id` — as above.
  - `[medium]` `[patch]` contract: `-32022` lists only 2026-07-28, so a client without a common newer version does not fall back to `initialize` — it now lists all four, as the specification requires; a 2026-07-28 client never gets this error.
  - `[medium]` `[patch]` contract: 2025-03-26 through a real client — as above.
  - `[medium]` `[patch]` contract: 2025-06-18 through a real client — as above.
  - `[low]` `[reject]` contract: whole result of a handshake that offers another revision — the same line builds it.
  - `[low]` `[patch]` contract: ping through the SDK — in the new SDK test.
  - `[low]` `[reject]` contract: `schools_differ` at the two earlier revisions — tool bodies do not depend on the revision.
  - `[low]` `[reject]` contract: refusal with questions — same reason.
  - `[low]` `[reject]` contract: null Case link — same reason.
  - `[low]` `[reject]` contract: unknown method at 200 through the SDK — same envelope as the unknown tool, now tested.
  - `[low]` `[patch]` contract: unknown tool at 200 through the SDK — in the new SDK test.
  - `[low]` `[reject]` contract: malformed arguments at 200 — same envelope.
  - `[low]` `[reject]` contract: malformed handshake at 200 — same envelope; an SDK cannot send one.
  - `[low]` `[reject]` contract: unsupported version with an id through the SDK — an SDK sends only the version it was given.
  - `[low]` `[reject]` contract: body of an older 503 — made by the same function as the tested one.
  - `[low]` `[patch]` contract: a listing with a revoked key — added.
  - `[low]` `[reject]` contract: older batch of a ping and a revoked call — same status rule as the tested mixed batch.
  - `[low]` `[reject]` contract: older batch that is refused as a whole by the limit or the store — same reason.
  - `[low]` `[reject]` contract: older batch of different tools — answers are joined by the same loop.

## Design Notes

**HTTP status of protocol errors.** The older revisions do not tie JSON-RPC errors to HTTP statuses. Their clients read a 4xx as a failure of the connection: the Python client reads 404 as a lost session, and a client may answer 400 or 404 to `initialize` by trying the old HTTP+SSE transport. So a well-formed older request gets its error at 200. 429, 401 and 503 keep their status, because the limit, the keys, `Retry-After` and the alerts rely on it.

**`supportedVersions` stays `["2026-07-28"]`.** It names versions a client may put into `_meta`; the older ones are reached through `initialize`. The official Python server does the same. The `supported` list of `-32022` names all four since the review: a client without a common newer revision uses `initialize` only when an older one is listed. A client of 2026-07-28 never gets that error.

**2024-11-05.** It has only the HTTP+SSE transport, which is out of scope. A client that asks for it is offered 2025-11-25.

**Batches.** 2025-06-18 removed them, but the server already takes small arrays under 2026-07-28 for the bound; one rule serves all revisions.

## Verification

**Commands:**
- `uv run python scripts/test_changed.py --base HEAD` -- expected: all pass
- `uv run python manage.py public_api_openapi --check` -- expected: exit 0
- in `web/`: `npm run lint`, `npm run typecheck`, `npm test`, `npm run build`, `node scripts/check-export.mjs`, `npx playwright test e2e/api-page.spec.ts` -- expected: all pass

**Manual checks:**
- The TypeScript clients above, each: connect, list tools, call each tool, close.

## Auto Run Result

Status: done

**Summary:** Clients that open with `initialize` connect to the same MCP address. Revisions 2025-11-25, 2025-06-18 and 2025-03-26 are served beside 2026-07-28, without a session. Tools, answers, limit, keys, billing, batch bound and logs are the same code for all.

**How the revision is chosen:** a request whose `params._meta` holds `io.modelcontextprotocol/protocolVersion` or `/clientCapabilities` follows 2026-07-28. Otherwise `initialize` answers with the revision the client asked for, or with 2025-11-25 when that is not one of the three. Any other request follows its `MCP-Protocol-Version` header, and 2025-03-26 without one.

**Files changed:**
- `epics.md`, `ARCHITECTURE-SPINE.md`, its `.memlog.md`, `epic-20-context.md` -- the owner decision of 2026-12-28.
- `public_api/mcp.py` -- the older revisions. `public_api/log_metrics.py` -- `initialized` and `pong` count as `ok`.
- `public_api/tests/test_mcp.py`, `test_mcp_client.py`, `test_keys.py`, `test_log_metrics.py`, `test_page_examples.py` -- the matrix, the Python SDK in default and legacy modes and at each older revision, billing, revocation, logs, and the page's list against the server's.
- `web/src/app/[locale]/api/` (`examples.json`, `page.tsx`, `page.test.tsx`), `web/src/i18n/public-pages.ts` -- the page names the four revisions in 8 Locales.
- `deploy/README.md`, `web/README.md`, `metrics/DICTIONARY.md`, `wave-4-checklist.md`, `deferred-work.md` -- documentation. Every gate result stays pending.
- `public_api/load.py`, `deploy/monitor.sh` and the alerts needed no change: the log line has the same form, and the load run speaks 2026-07-28.

**Review:** 69 findings from five layers, in one read-only codex call. Distinct entries patched: high 0, medium 3 (the `supported` list of `-32022`; a real client at the two earlier revisions; one limit spent by both generations), low 12. Rejected: 39 rows, each with its reason in the log above. Deferred: 1, found by the client runs, not by the review.

**Follow-up review:** not recommended. Three medium entries were patched, but two are only tests, and the third was then checked with an official client (last row below), so no unverified risk that a review could settle is left.

**Official clients run against a local server (final code):**

| Client | Setting | Revision | Result |
|--------|---------|----------|--------|
| TypeScript client 2.6.0 | default | 2025-11-25 | connects, lists, calls all tools, pings, closes |
| TypeScript client 2.6.0 | `legacy` | 2025-11-25 | the same |
| TypeScript client 2.6.0 | `auto` | 2026-07-28 | connects, lists, calls all tools, closes |
| TypeScript client 2.6.0 | pinned to 2026-07-28 | 2026-07-28 | the same |
| TypeScript SDK 1.32.3 (latest 1.x) | default | 2025-11-25 | connects, lists, calls all tools, pings, closes |
| TypeScript SDK 1.17.0 | default | 2025-06-18 | connects, lists, calls `list_bases`, closes |
| TypeScript SDK 1.11.0 | default | 2025-03-26, no version header | the same |
| Python SDK 1.30.0 | default | 2025-11-25 | connects, lists, calls all tools, pings, closes |
| Python SDK 2.3.0 | default, `legacy` (CI) | 2026-07-28, 2025-11-25 | results equal the public API's |
| Python SDK 2.3.0 | made to know only a newer revision 2099-01-01 | 2025-11-25 | falls back to `initialize` |

With a revoked key and over the limit, run before the review fixes, which do not touch that path: the TypeScript clients show the server's message; Python 1.30.0 ends the connection (see `deferred`).

**Verification (after the patches):**
- `uv run python scripts/test_changed.py --base HEAD` -- exit 0, 439 tests OK, 1 skipped.
- `uv run python manage.py public_api_openapi --check` -- exit 0, current.
- in `web/`: `npm run lint` (0 errors, 27 warnings), `npm run typecheck`, `npm test` (1237 pass), `npm run build`, `node scripts/check-export.mjs`, `npx playwright test e2e/api-page.spec.ts` (14 pass) -- exit 0 each.

**Not verified:** hosted Claude and ChatGPT (the owner's gate, pending); the path through Cloudflare and Caddy; native review of the changed page sentence in 7 Locales.

**Residual risks:**
- A client that knows only 2024-11-05 is offered 2025-11-25 and disconnects.
- A request without `_meta` keys and version header used to be refused; it is now served as 2025-03-26, as the specification says.
