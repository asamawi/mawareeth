# Epic 20 Context: AI assistants can calculate with Mawareeth

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Let any client or AI assistant calculate with the real Mawareeth engine through a public API and an MCP server, so that assistants relay exact shares instead of guessing them. Use is keyless within a free limit, each result links to a prefilled Interview, and heavy users get a billable API key by opening a Ticket.

## Stories

- Story 20.1: Calculate a family through the public endpoint
- Story 20.2: Publish the OpenAPI document and code lists
- Story 20.3: Limit keyless use fairly and explain the limit
- Story 20.4: Link every result to a prefilled Interview
- Story 20.5: Let assistants connect through the MCP server
- Story 20.6: Issue, meter and revoke billable API keys
- Story 20.7: Explain the API, MCP setup and terms on one page
- Story 20.8: Prove the public surface meets capacity and observability gates

## Requirements & Constraints

**Calculation**
- Input: a family as relationship codes, an optional estate amount with currency, a Basis (a School, compare all Schools, or a live Country preset) and a Locale. No account. Person names are optional, only label that response, and are then dropped.
- Output per Heir: reduced fraction (numbers and text), percentage, amount if an estate was given, and no-share or blocked status. Plus proof steps, any School difference, Basis with preset version, Beta label state and disclaimer, all in the requested Locale. English when no Locale is named.
- Same input, engine and preset version must give the same fractions, statuses and proof ids as the web app.
- Unknown or ambiguous codes ("uncle") return a typed error listing candidates. Refusals (unsupported School, Malikiyya, Ja'fari, impossible family, unavailable preset pin) return a reason and never numbers or partial shares.
- Every result includes a Case link by default.

**Limits and keys**
- Free limit: 60 requests per IP per hour, one bucket shared by API and MCP, held as configuration. Commercial use is allowed within it.
- Over limit: 429 with `Retry-After`, the retry time and how to request a key through an "API access" Ticket. Counter store down: 503 before any engine work.
- Keys are issued, have their quota changed and are revoked by the owner in the Django admin; the secret is shown once, stored hashed, and never logged, emailed or put in a Ticket. Changes apply on the next request. Usage is shown and exportable per key per UTC month. Invoicing is manual; the product has no price, payment or invoice object.
- A revoked key gets 401 with a localized "API key revoked" error and is not downgraded to the free limit. An unknown key falls back to the per-IP free limit. Older text (including other acceptance criteria in 20.6 and 20.8, the requirements and the architecture) says revoked keys also fall back; the explicit owner decision for 401 is the one recorded here.

**Bounds, performance, privacy**
- At most 50 Heirs and 2 later deaths (exactly 50 and 2 must succeed), plus bounded body size, graph depth and MCP batch size, all enforced before engine work. Execution budget well inside 120 s.
- Public API p95 under 1 s (including admission and token writes) with both deployment slots running, covering compare-all and the largest preset. A miss blocks release of this wave.
- No Case or session is created by calculating. Only writes: admission and usage counters, prefill tokens. Logs, error reports, metric labels and token rows hold no bodies, names, family data, keys, IPs or prefill URLs.
- All code stays AGPL-3.0, with no secrets in the source tree.
- Usage terms: free within the limit, paid key above it, clients must show the disclaimer and attribution. Never shorten output by dropping disclaimer, proof or refusals.

## Technical Decisions

- New `public_api` app owns `/api/public/v1/` (`calculate/`, `relationships/`, `bases/`, `openapi.json`, `mcp/`), API keys, admission and prefill. Separate from the internal `/api/v1/`; breaking changes need a new version path.
- Calculate only through `presentation.present(outcome, basis, locale, currency)` over the pure core; no new calculation, comparison, rounding or formatting logic.
- Conventions: fractions are `{numerator, denominator}` integers, never floats; money is `{amount_minor, currency}` plus a server-formatted string; codes are stable snake_case; refusal is `{status:"refused", reason}`; input error is `{error: code, detail, candidates?}`.
- Endpoints are CSRF-exempt and never read or set the session cookie. Client IP comes only from headers Caddy strips and rebuilds.
- Admission: one atomic check-and-consume per external invocation, before parsing into the engine, on shared PostgreSQL counters (exact across workers and slots, survives deploys). A valid key uses its own quota. Billable usage counts admitted results and refusals, not validation errors, 429s or 503s. Reuse the existing admission service and window table. Existing cleanup timers remove expired rows.
- OpenAPI is generated from the same registries and catalog as the engine. CI fails when relationship, School or live-preset lists differ. Missing catalog names fail the build. Unchecked, future-dated or blocked presets never appear; a non-live Locale returns a typed error naming the live ones.
- MCP: stateless Streamable HTTP with JSON responses, a Django view in the existing image, protocol revision 2026-07-28, and the older Streamable HTTP revisions 2025-11-25, 2025-06-18 and 2025-03-26 for clients that open with `initialize` (owner decision, 2026-12-28; replaces "2026-07-28 only"). Validates `Origin` for all; `MCP-Protocol-Version`, `Mcp-Method`, `Mcp-Name` under 2026-07-28, which a request follows when `params._meta` holds its keys. No session or state for any revision; no HTTP+SSE transport and no 2024-11-05. GET and DELETE return 405. Tools `calculate_inheritance`, `list_relationships`, `list_bases` call the same functions as the API. Tool descriptions say: look up codes first, ask the user about ambiguous relatives, show the disclaimer, do not round or restate shares as rulings. CI uses the official MCP Python SDK client 2.3.0 in its default and legacy modes.
- Prefill: `PrefillToken` stores the name-free canonical family plus Basis behind a random 256-bit token (only its hash), expiring after 7 days. The URL holds only the token. GET shows a confirm page; only POST redeems. Redemption is a Case command service action: claim, create guest Case, delete payload, bump revision, atomically. Never replace an unsaved Case without asking.
- New tables (`PrefillToken`, `ApiKey`, `UsageCounter`, nullable Ticket-to-key reference) use additive migrations. Usage counters hold no IP or family data and have their own retention.
- New endpoints and timers emit redacted outcomes and low-cardinality counts; timer failure, 503 spikes and sustained over-limit surges alert the operator. API/MCP calls and opened prefill links are counted in the event registry without token, key or Case ids.
- Restore runbook checks the new tables, reapplies key revocations, removes expired tokens and confirms preset and catalog files match the release.

## UX & Interaction Patterns

- Rate limited (web and API page): "Too many requests; try again after {time}" in the visitor's Locale, polite live region, key-request route, typed input kept.
- Expired, unknown or used prefill link: "This case has expired", the 7-day lifetime explained, one new-Case action, no family data.
- Arrival from a link: tree, preview fractions, disclaimer, agreement fact and draft PDF path match the assistant's answer, in the stored Locale. A now-refused family shows the reason without numbers.
- API page at `/{locale}/api/` (route assumed), linked from the footer and rate-limit message: OpenAPI link, MCP setup by URL, examples, real free-limit value from the shared setting, usage terms, prices on request, and a key request that opens Contact with "API access" preselected. Static export, shared `ui.ts` components, `prefetch=false` on links, code blocks stay LTR in RTL, no live data or limit-consuming calls.
- WCAG 2.1 AA in every Locale.

## Cross-Story Dependencies

- 20.1 is the base; 20.2 must use the same code ids. Public endpoints stay off in production until 20.3 puts them behind admission.
- 20.4 adds the Case link to 20.1's response. 20.5 needs 20.1 to 20.4.
- 20.6 extends 20.3's admission; 20.7 reads 20.3's limit setting and links the 20.2 document and 20.5 server.
- 20.8 comes last. Release also requires a manual owner check that hosted Claude and a ChatGPT connector both pass the look-up, clarify, calculate, disclaimer and link sequence against the deployed server.
- Relies on the existing calculation core, presentation, Case command service, i18n validator, Locale and preset registries, Ticket topics and admission, and event registry.
