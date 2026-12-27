---
title: 'Story 20.5: Let assistants connect through the MCP server'
type: 'feature'
created: '2026-12-27'
status: 'done'
baseline_revision: 'f901e1ef6cba1efd952e30f1db32d08d84885328'
review_loop_iteration: 0
followup_review_recommended: true
context: ['{project-root}/_bmad-output/implementation-artifacts/epic-20-context.md', '{project-root}/AGENTS.md']
warnings: ['oversized']
deferred: []
---

<intent-contract>

## Intent

**Problem:** An AI assistant cannot use the public API as a tool: hosted assistants connect by URL to an MCP server, and Mawareeth has none. So they guess shares.

**Approach:** Add one stateless Streamable-HTTP MCP endpoint, a Django view at `/api/public/v1/mcp/` for protocol revision 2026-07-28 with plain JSON responses. Its three tools call the same functions as the public API, behind the same admission bucket.

## Boundaries & Constraints

**Always:**
- Only revision `2026-07-28` is served. No session, no `Mcp-Session-Id`, no SSE, no Case row. CSRF-exempt, never reads the session cookie, sets no cookie. `Mcp-Session-Id` and `Last-Event-ID` are ignored.
- Tools `list_relationships`, `list_bases`, `calculate_inheritance`, in that order, call `lists.relationships`, `lists.bases`, and `parse_request` + `calculate` + `prefill.link`. `structuredContent` equals the API's JSON body for the same input (the Case link differs per call), and one text block holds the same JSON.
- Validation comes before admission and admission before the engine, a list or a refusal. Each valid `tools/call` consumes exactly one unit of the bucket `public_api` and is counted as `mcp_call`, never `api_call`. Protocol calls (`server/discover`, `tools/list`), notifications and invalid calls consume nothing.
- A batch (a JSON array) holds 1 to 5 messages. The one set of headers must match every request in it. The whole envelope is checked before any work: one bad message rejects the batch, with no unit used. Then each call is admitted on its own, in order.
- Body limit, duplicate-key and JSON rules are those of `calculate/`.
- Logs hold the tool's fixed name, a fixed outcome code, the status, the latency and the Heir count. Never a body, a header value, a client name, an IP or an exception message.
- Tool descriptions and server `instructions` tell the assistant to: look up codes first; ask the user when a relative is ambiguous, never guess; show the disclaimer; not round shares and not restate them as rulings; give the Case link.
- The owner's connector acceptance (hosted Claude, ChatGPT) stays marked pending.

**Never:** Serving older revisions or `initialize`; SSE; prompts, resources or subscriptions; API keys (20.6); the API page (20.7); a new env variable; adding the MCP SDK to the production image; changing calculation, texts in any Locale, or `sprint-status.yaml`; recording a pass or fail for the owner's gate.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Discover | `server/discover` | 200: `supportedVersions`, `capabilities.tools`, `instructions`, `ttlMs`, `cacheScope: public` | no unit |
| List tools | `tools/list` | 200: three tools with `inputSchema`, `ttlMs`, `cacheScope` | no unit |
| Calculate | valid family | 200, `resultType: complete`, body as the API's, with `disclaimer`, fractions as text and numbers, `case_link` | one unit |
| Refusal | Ja'fari | 200, not `isError`, `status: refused` with reason, no shares | one unit |
| Input error | `uncle`; unknown key; bad Locale | 200, `isError: true`, `structuredContent` `{error, detail, candidates?}` | no unit |
| Bad Origin | present and not allowed, or `null` | 403, JSON-RPC error without id | before the body is read |
| Header missing or different from the body | `MCP-Protocol-Version`, `Mcp-Method`, or `Mcp-Name` on `tools/call` | 400, `-32020` | message names the supported version |
| Other version | header and `_meta` agree on another version | 400, `-32022`, `data {supported, requested}` | |
| `_meta` lacks the version or `clientCapabilities` | | 400, `-32602` | |
| Unknown method / unknown tool / non-object arguments | | 404 `-32601` / 400 `-32602` / 400 `-32602` | |
| Not a request | `id` null, boolean or fraction; a response; empty array; a repeated id in a batch; a non-notification without id | 400, `-32600` | |
| Malformed / too large body | | 400 `-32700` / 413 `-32600` | |
| Notification | `notifications/*` without id | 202, empty | nothing is done |
| GET, DELETE | | 405 with `Allow` | |
| Over the limit | single call | 429, `Retry-After`, JSON-RPC error: `message` is the API's detail, `data` the API's body | no work |
| Counter store down / unexpected failure | | 503, `-32603`, `data {error: unavailable, ...}` | logged by type only |
| Batch of 3 with 2 units left | 3 calculations | 200, array in order: 2 results, 1 over-limit error; `Retry-After` set | 3 counter steps |
| Batch where every answer has the same error status | | that status | |
| Batch over 5 | 6 messages | 400, `-32600` | no unit, no work |

</intent-contract>

## Code Map

- `public_api/views.py` -- reuse: `PublicView` (sessionless, no auth, `_Unparsed`, `handle_exception`), `_read` (raises `RequestError` codes `malformed_json`, `duplicate_key`, `too_large` with status 413), `_not_admitted` (status, outcome, body, headers), `_unavailable`, `_error_body`; `CalculateView.post` shows the `calculate(parsed, admit, link)` call and `build_absolute_uri(f'/{locale}/open/')`; `_AnyFormat` disables `?format=`. DRF renders JSON with `ensure_ascii=False`, so a lone surrogate echoed from the body (id, method, key) would crash the response: refuse such ids, never echo the rest.
- `public_api/admission.py` -- `admit(request, locale)` always records `api_call`; give it an `event='api_call'` keyword.
- `public_api/lists.py` -- `requested_locales(None|'all'|code)` raises `unsupported_locale`; the API validates the Locale before it admits, and admits with `locale or DEFAULT_LOCALE`.
- `public_api/request.py` -- `parse_request(arguments)`, `RequestError(error, detail, candidates, status)`, `heir_count`.
- `public_api/openapi.json`, `views.DOCUMENT` -- committed and checked in CI: take `CalculationRequest` and what it refers to as the `inputSchema` source (refs become `#/$defs/...`). `public_api/openapi.py` imports `views`, so MCP code belongs in its own module imported by `urls.py`. `ERROR_CODES` is checked against the app's source by `public_api/tests/test_openapi.py`: look at how before adding a code.
- `public_api/middleware.py` -- works through `view_class.sessionless`; nothing to change. `.as_view()` of an APIView is CSRF-exempt.
- `metrics/events.py` (`mcp_call` is `PLANNED`, `owner_epic: 20`), `metrics/DICTIONARY.md` lines 19 and 85-87, `metrics/tests.py:28-29` -- see how `prefill_opened` was wired.
- `public_api/tests/base.py`, `test_admission.py` (bucket, `no_work`, `calls`, concurrency), `test_prefill.py` -- patterns to follow; `public_api/tests/urls.py` routes only the app.
- `pyproject.toml` `[dependency-groups] test`, `uv.lock` -- CI installs `--group test`; the image uses `--no-default-groups`.
- MCP rules, read from the specification: `Mcp-Name` may be `=?base64?<base64 of UTF-8>?=` and must be decoded before comparing; every result carries `resultType` and `_meta["io.modelcontextprotocol/serverInfo"]`; request `_meta` keys are `io.modelcontextprotocol/protocolVersion` and `/clientCapabilities` (`/clientInfo` optional); own error codes must be outside -32768..-32000. SDK 2.3.0: `mcp.Client(url)` probes `server/discover`, then lists and calls; it reads a JSON-RPC error from a 4xx/5xx JSON body.

## Tasks & Acceptance

**Execution:**
- [x] `public_api/admission.py` -- the `event` keyword.
- [x] `public_api/mcp.py` (new), `public_api/urls.py` -- the view: Origin, envelope, dispatch, tools, statuses. Allowed Origins: the server's own, plus a constant with `https://claude.ai`, `https://claude.com`, `https://chatgpt.com`.
- [x] `public_api/views.py` -- share helpers only as far as needed; API behaviour is unchanged.
- [x] `metrics/events.py`, `metrics/DICTIONARY.md`, `metrics/tests.py` -- wire `mcp_call`, Story 20.5, tool calls only.
- [x] `pyproject.toml`, `uv.lock` -- `mcp==2.3.0` in the `test` group; no runtime pin may change.
- [x] `public_api/tests/test_mcp.py` (new) -- every matrix row; admission rows on PostgreSQL, with a concurrent batch.
- [x] `public_api/tests/test_mcp_client.py` (new) -- the official client over a live server: lists the tools, calls each, compares with the public API for the same input (a School, compare, a Country, a refusal), and the input-error, over-limit and 405 paths.
- [x] `_bmad-output/implementation-artifacts/wave-4-checklist.md` (new) -- the owner's connector run: exact URL, steps of the UJ-7 sequence, prompts to use, a table for each client with date, client version and result, all "pending"; what a failure means and where to look (log outcomes); wave 4 does not ship while either is not a pass.
- [x] `deploy/README.md` -- one line at `PUBLIC_API_ENABLED`: it also covers MCP.

**Acceptance Criteria:**
- Given the official Python SDK client 2.3.0, when it connects by URL with its defaults, then it lists three tools and each result equals the public API's for the same input.
- Given an ambiguous relative, when the client calls `calculate_inheritance`, then the tool error lists the candidate codes, and the input schema does not make a client reject the word before it is sent.
- Given a session cookie and a missing CSRF token, when a tool is called, then it works, no session query runs and no cookie is set.
- Given recognisable names, ids and header values, when calls succeed or fail, then none of them is in the logs.
- Given calls to the API and to MCP from one address, when the limit is reached through both, then both are refused, and each unit was counted once.
- Given the production dependency set, when it is resolved, then the MCP SDK is not in it.

## Spec Change Log

## Review Triage Log

### 2026-12-27 — Review pass
- verdicts: 79 findings — high 0, medium 3, low 70, false 6, maybe-false 0
- findings:
  - `[false]` `[reject]` blind: errors without a readable id omit `id` instead of `id: null` — the 2026-07-28 schema has `id?: RequestId`, optional and not nullable, and the transport asks for "no id"; omission is the conforming form.
  - `[low]` `[reject]` blind: any `notifications/*` name and scalar params are accepted — nothing is done for a notification, so nothing can go wrong; only a broken client sends it.
  - `[low]` `[reject]` blind: a request that also has a `result` member is executed — no client sends it; it is one paid, valid call, and a guard would add a rule for no gain.
  - `[low]` `[reject]` blind: `tools/list` ignores a cursor — the server never gives one out, so no client has one to send.
  - `[low]` `[reject]` blind: `locale: null` on a list means the default — assistants often send null for an optional argument; answering in English is the useful result, and the call was wanted.
  - `[low]` `[patch]` blind: the texts demand a Case link even when there is none — both texts now say to give it when there is one and never make one up.
  - `[low]` `[reject]` blind: Content-Type and Accept are not checked — the public API does not check Content-Type either; cross-site pages are stopped by Origin, and the revision makes JSON always acceptable.
  - `[low]` `[patch]` blind: a failure outside `_call` drops earlier answers — each request now catches its own failure.
  - `[low]` `[reject]` blind: several refusals share one `Retry-After` — all end with the same hour, so the values differ by a second at most.
  - `[low]` `[patch]` blind: the Origin test reads the constant it tests — origins are now literal.
  - `[low]` `[patch]` blind: the concurrency test counts any non-result as a refusal — exact statuses and codes are asserted.
  - `[low]` `[patch]` blind: the SDK comparison accepts an unusable token — a link from MCP is now redeemed in `test_prefill.py`.
  - `[low]` `[reject]` blind: the idna floor of httpx2 is overridden — true and only for tests; the client tests run on that exact pair, and the spec forbids changing the runtime pin. Listed as a residual risk.
  - `[low]` `[patch]` blind: checklist misreads missing lines and normal outcomes — table corrected.
  - `[low]` `[patch]` blind: checklist gives 60 as fixed — now the default, with the setting named.
  - `[false]` `[reject]` edge: error id omitted — as above, the schema makes `id` optional and not nullable.
  - `[low]` `[reject]` edge: notification with scalar params — as above.
  - `[low]` `[reject]` edge: mixed request and response — as above.
  - `[low]` `[reject]` edge: `tools/list` cursor — as above.
  - `[low]` `[reject]` edge: `locale: null` — as above.
  - `[low]` `[reject]` edge: Accept that refuses JSON — as above.
  - `[low]` `[reject]` edge: other Content-Type — as above.
  - `[low]` `[patch]` edge: a failed `tools/list` loses its id — carried now.
  - `[low]` `[patch]` edge: a later failure loses earlier answers — same fix.
  - `[low]` `[reject]` edge: different retry intervals — as above.
  - `[false]` `[reject]` edge: a batch can outlive the worker — five budgets of 10 s are 50 s, inside the worker timeout of 60 s (Dockerfile) and the 120 s bound; the largest family of 50 heirs takes a fraction of a second.
  - `[low]` `[patch]` edge: texts and a missing link — same fix as above.
  - `[low]` `[patch]` edge: a hung test thread goes unnoticed — asserted.
  - `[low]` `[patch]` edge: concurrency test classification — same fix as above.
  - `[low]` `[patch]` edge: unusable token in the SDK test — same fix as above.
  - `[low]` `[reject]` edge: the Gunicorn access log keeps User-Agent, address and Referer — true for every page of the site since before this story; the new log lines hold none of them, and no body, name or tool argument is in an access line. Listed as a residual risk.
  - `[low]` `[reject]` edge: a malformed CSRF cookie gets a new one — older behaviour of all public endpoints; the cookie identifies nobody, and an assistant sends no cookies.
  - `[false]` `[reject]` edge: errors without id are not revision-compatible — refuted by the schema, as above; the Python SDK is stricter than the revision and then shows a generic error.
  - `[low]` `[patch]` gap: the production switch is untested for MCP — `mcp/` added to the routing tests.
  - `[low]` `[patch]` gap: the Origin allowlist tests itself — same fix as above.
  - `[low]` `[patch]` gap: early errors against the SDK — the id omission is right (schema); the part about a failed `tools/list` with a known id is fixed and tested.
  - `[medium]` `[patch]` gap: the published calculation schema is checked only with simple families — Country, later deaths, links, offsets and the link opt-out are now validated against it.
  - `[low]` `[patch]` gap: MCP-issued links are never redeemed — same fix as above.
  - `[medium]` `[patch]` gap: partial batch failures are untested — a mixed batch with ids, data and units is now tested.
  - `[low]` `[patch]` gap: concurrency test — same fix as above.
  - `[low]` `[reject]` gap: access logs are outside the privacy test — older logging for the whole site, see above; this story changes nothing there.
  - `[low]` `[reject]` gap: nothing checks that the image lacks the SDK — the Dockerfile installs with `--no-default-groups`, and the exported production set is unchanged; a deploy workflow check guards an unlikely slip.
  - `[false]` `[reject]` gap, other: error id — as above.
  - `[low]` `[reject]` gap, other: idna below the declared floor — as above.
  - `[low]` `[reject]` gap, other: access-log atoms — as above.
  - `[low]` `[reject]` gap, other: malformed CSRF cookie — as above.
  - `[low]` `[reject]` intent: hosted connection is not exercised — by design the owner's manual gate; recorded as pending.
  - `[low]` `[reject]` intent: older clients are refused and small arrays accepted — both follow the named revision and the batch criterion; see Design Notes.
  - `[low]` `[reject]` intent: `uncle` candidates are uncles, while in UJ-7 the word means the asker's uncles — only the assistant can see that; the instructions tell it to ask, and the checklist tests it.
  - `[low]` `[reject]` intent: the assistant's own behaviour is only seen in the checklist — no server test can show it.
  - `[low]` `[patch]` intent: the checklist does not record whether agreement of the Schools is told — added to step 3.
  - `[low]` `[patch]` intent: opening an MCP link is only manual — now also tested on the server.
  - `[low]` `[reject]` intent: SessionMiddleware reads the cookie name before the view — it is lazy; no session is loaded, as for the whole public API since 20.1.
  - `[low]` `[reject]` intent: discovery and listing are free — the event registry defines `mcp_call` as a tool call, and they do no engine work.
  - `[low]` `[reject]` intent: no automated connector gate — the story makes it manual.
  - `[false]` `[reject]` contract: the Python SDK rejects errors without id — true of the SDK, but the wire form is the revision's; clients built on the schema would reject null.
  - `[low]` `[reject]` contract: the SDK cannot read a batch answer — it never sends a batch.
  - `[low]` `[reject]` contract: `locale: null` accepted beyond the schema — as above.
  - `[low]` `[patch]` contract: checklist misreads normal outcomes — same fix as above.
  - `[low]` `[patch]` contract: link left out by request — tested.
  - `[low]` `[patch]` contract: null link after a storage failure — tested.
  - `[low]` `[reject]` contract: unavailable Country pin — MCP passes the API's body through unread, and the API tests cover the variant.
  - `[low]` `[reject]` contract: missing-citation refusal — same reason.
  - `[low]` `[reject]` contract: Country facts with offsets — same reason.
  - `[low]` `[reject]` contract: obligatory bequest — same reason.
  - `[low]` `[reject]` contract: voluntary bequest — same reason.
  - `[low]` `[reject]` contract: `bequest_prompt` — same reason.
  - `[low]` `[reject]` contract: `schools_differ` with a prompt — same reason.
  - `[low]` `[reject]` contract: `schools_differ` with a refused School — same reason.
  - `[low]` `[reject]` contract: later deaths — same reason; their input is now checked against the schema.
  - `[low]` `[reject]` contract: unknown relationship with suggestions — same path as the tested ambiguous word.
  - `[low]` `[patch]` contract: one-message batch — tested.
  - `[low]` `[reject]` contract: one answer beside a notification — the same list path as the one-message batch.
  - `[medium]` `[patch]` contract: mixed successful and unavailable batch — same fix as the partial batch failure.
  - `[low]` `[patch]` contract: mixed 429 and 503 batch — tested.
  - `[low]` `[reject]` contract: bodies of a uniform 503 batch — the same function makes the single body, which is tested.
  - `[low]` `[reject]` contract: bodies of a uniform 429 batch — same reason.
  - `[low]` `[reject]` contract: body of a 405 — made by the shared base view, tested for the API.
  - `[low]` `[reject]` contract: `mcp_call` in the admin list — the list is generic over events.

## Design Notes

**Batch.** Revision 2026-07-28 lets a client send only one message for each POST, but the acceptance criteria speak of a batch that is admitted and bounded. So a small array is accepted and each call in it pays: a batch can then neither avoid the limit nor pay twice. Five calculations of at most 10 s stay well inside 120 s.

**Older clients.** Only 2026-07-28 is named by the epic and AD-22. A client that opens with `initialize` gets a 400 whose message names the supported version. Whether hosted connectors speak it is what the owner's gate tests.

**Annotations.** The lists are `readOnlyHint: true`. `calculate_inheritance` stores a name-free family for 7 days behind its link, so it is not declared read-only; it is `destructiveHint: false`.

**No `outputSchema`.** It is optional, and a client would check error results against it too.

## Verification

**Commands:**
- `uv lock --check` -- expected: exit 0
- `uv run python manage.py public_api_openapi --check` -- expected: exit 0
- `uv run python manage.py makemigrations --check --dry-run` -- expected: no changes
- `uv run python scripts/test_changed.py` -- expected: all pass

## Auto Run Result

Status: done

**Summary:** An assistant can connect by URL to `/api/public/v1/mcp/`, a stateless MCP endpoint of revision 2026-07-28 in plain JSON. It offers `list_relationships`, `list_bases` and `calculate_inheritance`, which return the public API's own bodies. Each tool call uses one unit of the same hourly bucket and is counted as `mcp_call`. The owner's run with hosted Claude and ChatGPT is prepared and still pending.

**Files changed:**
- `public_api/mcp.py` (new), `public_api/urls.py` -- the endpoint: Origin, headers, batch, tools and statuses.
- `public_api/admission.py` -- the event a call is counted as is now an argument.
- `metrics/events.py`, `metrics/DICTIONARY.md`, `metrics/tests.py` -- `mcp_call` is wired.
- `pyproject.toml`, `uv.lock` -- `mcp==2.3.0` for tests only, with the idna floor of its `httpx2` lowered to the pinned version.
- `public_api/tests/test_mcp.py`, `test_mcp_client.py` (new), `test_prefill.py`, `test_settings.py` -- the matrix, the official client over a live server, an MCP link redeemed, the routing switch.
- `_bmad-output/implementation-artifacts/wave-4-checklist.md` (new) -- the owner's connector run, all results pending.
- `deploy/README.md` -- `PUBLIC_API_ENABLED` also covers MCP.

**Review:** 79 findings from five layers, run as one combined codex call. Distinct entries patched: high 0, medium 2 (the published schema was checked only with simple families; a failure inside a batch was untested, and outside a tool it lost the paid answers), the rest low. Deferred: none. Every rejected finding and its reason is in the Review Triage Log above.

**Follow-up review:** recommended, because two medium entries were patched. The unverified risk is how clients that also speak older revisions react to our refusals: an `initialize` without `_meta` gets `-32602`, not `-32020`, and only the Python SDK has been run against the server.

**Verification (after the patches):**
- `uv lock --check` -- exit 0.
- `uv run python manage.py public_api_openapi --check` -- exit 0, current.
- `uv run python manage.py makemigrations --check --dry-run` -- exit 0, no changes.
- `uv run python scripts/test_changed.py` -- exit 0, 1727 tests OK, 3 skipped.

**Not verified:** hosted Claude and the ChatGPT connector (owner, after a deploy; wave 4 does not ship before both pass); the path through Cloudflare and Caddy.

**Residual risks:**
- A hosted connector that speaks only an older revision cannot connect.
- Hosted connectors call from their provider's addresses, so many users may share one bucket of 60 calls an hour.
- The Python SDK shows a generic error for refusals without an id (bad Origin, unreadable or too large body); the revision itself asks for that form.
- Tests run `httpx2` 2.18.2 with idna 3.15, below the 3.18 it declares; an upgrade of `httpx2` needs the override changed, or the idna pin raised.
- As for the whole site, the Gunicorn access log keeps the address and User-Agent of each request.
