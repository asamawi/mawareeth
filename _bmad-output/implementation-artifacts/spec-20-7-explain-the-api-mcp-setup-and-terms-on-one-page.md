---
title: 'Story 20.7: Explain the API, MCP setup and terms on one page'
type: 'feature'
created: '2026-12-27'
status: 'done'
baseline_revision: '1cb243f85c3d31dd97822660b1f7e274e5a0bd3c'
review_loop_iteration: 0
followup_review_recommended: false
context: ['{project-root}/_bmad-output/implementation-artifacts/epic-20-context.md', '{project-root}/AGENTS.md', '{project-root}/web/AGENTS.md', '{project-root}/web/README.md']
warnings: ['oversized']
deferred:
  - summary: >-
      The privacy text still lists an API and prefilled links as planned features, although they exist.
    evidence: |-
      The "Planned features" blocks of `privacy` in the 8 Locales. True since Stories 20.1 and 20.4; it is existing legal text, which this story may not change.
    location: >-
      web/src/i18n/public-pages.ts
    severity: medium
---

<intent-contract>

## Intent

**Problem:** The public API and MCP server are live, but no page says how to use them, what the free limit and the terms are, or how to ask for a key. A person who is limited has nowhere to read more, and a link cannot open Contact on the "API access" topic.

**Approach:** Add a static page `/{locale}/api/` in every live Locale with the OpenAPI link, MCP setup by URL, example requests, the free limit, the terms and a key request. The limit number comes from a small internal endpoint that reads the Django setting. The footer and the rate-limited messages (Contact and the API's 429) link to the page, and Contact preselects a topic named in its URL.

## Boundaries & Constraints

**Always:**
- The free-limit number shown is read at view time from `PUBLIC_API_FREE_PER_IP_PER_HOUR` by one GET to a new internal `/api/v1/` endpoint. That endpoint is sessionless and does no database query, admission or event count. No copy of the number in the web source, text or tests' expected page source.
- The page itself never requests `/api/public/v1/`. The OpenAPI link is a plain link the visitor chooses; the text says that opening it counts as one request.
- Terms say: free within the limit, commercial use included; a paid key above it; clients must show the disclaimer of every result and name Mawareeth as the source; prices are on request and not shown.
- MCP text gives `https://www.mawareeth.com/api/public/v1/mcp/` exactly, Streamable HTTP, protocol revision 2026-07-28 only, no sign-in, the three tools, and the optional key header. It names no assistant as working or tested.
- Keys: `Authorization: Bearer <key>`, an hourly quota of its own shared by API and MCP, a revoked key gets 401. Requested by Ticket on Contact with "API access" preselected.
- The rate-limited state shows the existing `contact.retryAt` text with the local time in a `role="status"` region that is always in the page, plus the key-request link.
- All page text is in `public-pages.ts` for all 8 Locales, so the i18n validator fails the build on a missing string. Shared classes from `ui.ts`, `prefetch={false}` on every `Link`, logical (start/end) spacing.
- Code blocks: `dir="ltr"`, `translate="no"`, scroll inside themselves on a narrow phone, reachable and scrollable by keyboard, with an accessible name. Copy buttons are real buttons with distinct accessible names; the outcome is announced politely, and a failed copy says so.
- The page is `noindex`, as every page outside the four public ones.
- Examples sent to the server are valid: a test posts the very examples the page shows.

**Never:** Any price or number for a key; storing anything typed or personal on the page; a "try it" call; a new environment variable or a build-time copy of the limit; changes to existing translated strings; changes to the limit, keys or MCP behavior; making the page indexable; capacity work (20.8); editing `sprint-status.yaml`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Limit loaded | setting 60, then 25 | the page shows 60, then 25, in the Locale's number format | |
| Limit call fails, is slow or malformed | network error, 5xx, `{}`; no JavaScript | the rest of the page is complete; the limit line says the number could not be loaded | no retry loop |
| Settings endpoint | GET with or without a session cookie | 200 `{"free_per_ip_per_hour": N}`, `Cache-Control` no-store, no `Set-Cookie`, 0 queries, visitor's free limit unchanged | other methods 405 |
| API or MCP 429 | over the limit | `key_request_url` = `https://<host>/en/contact/?topic=api_access`; new `api_page_url` = `https://<host>/en/api/?retry_at=<retry_at>`; `detail` names both | |
| Page opened from that link | `retry_at` in the future, at most 2 hours ahead | rate-limited state with the local time and the key-request link | |
| Other `retry_at` | absent, past, too far ahead, not an ISO UTC time | no rate-limited state; nothing from the URL is shown | |
| Contact limited | 429 from the ticket endpoint | as today, plus a link to `/{locale}/api/`; typed input kept | |
| Contact with a topic | `?topic=api_access` | that topic is selected once topics load; the visitor can change it | |
| Contact with another value | unknown, empty or not offered | the first topic, as today | |
| Copy | clipboard works / refuses | "copied" / "could not copy" announced | |

</intent-contract>

## Code Map

- `api/views.py` -- `ApiView` base (~67), `PresetsView` (~249) is the anonymous read-only pattern; add the settings view here with `authentication_classes = []` so the session is never read, and `never_cache`. `api/urls.py` -- add `public-api/` before the last catch-all.
- `public_api/views.py` `_not_admitted` (~90-114) -- builds the 429 body for API and MCP (`public_api/mcp.py` reuses it). `public_api/openapi.py` `RateLimited` (~394) -- add `api_page_url`; regenerate `openapi.json` with `uv run python manage.py public_api_openapi`.
- `public_api/tests/test_admission.py:135-150` -- asserts the 429 keys and URL; `test_mcp.py:410`; `test_mcp.py:18-60` shows the headers and `_meta` an MCP POST needs; `public_api/tests/base.py` `heirs`, `body`, `URL`.
- `support/topics.py` -- code `api_access`.
- `web/src/app/[locale]/contact/contact-form.tsx` -- topic default set in the `fetchContactMeta` effect; the limited state and `requestApiKey` button after the global error; `API_TOPIC`. Tests in `contact-form.test.tsx`, `web/e2e/support-contact.spec.ts`.
- `web/src/app/[locale]/site-footer.tsx`, `messages.ts` `footer` type (~467) and 8 Locales; `contact` type (~438).
- `web/src/i18n/public-pages.ts` -- `PublicPageText` type (~14) and 8 Locales; server-only text, so pass only the needed strings to client components. `web/src/i18n/validate.ts` `validateTrees` already covers it.
- `web/src/app/[locale]/terms/page.tsx`, `legal-page.tsx`, `ui.ts` -- page pattern. `pageMetadata` in `web/src/seo/site.ts` is for indexable pages only: give this page just `title` and `description`, robots stays inherited from `layout.tsx`. `SITE_URL` is there.
- `web/src/app/[locale]/results/share-panel.tsx:61` -- clipboard pattern. `web/src/app/[locale]/auth-form.tsx:25` -- reading `window.location.search` in an effect (static export). `web/src/i18n/paths.ts` -- path helpers. `web/src/api/support.ts` `fetchContactMeta` -- bounded fetch pattern that never throws; `localeConfig[locale].numberingSystem` in `catalog.generated.ts`.
- `web/scripts/check-export.mjs` `pages` -- every exported page Django links to; add `api`.
- `web/e2e/api.ts` -- stubs every `/api/v1/` request; `accessibility.spec.ts` -- axe pattern. Read-only: `mawareeth/web_headers.py` (noindex by default), `next.config.ts` (`/api/` rewrite does not touch `/{locale}/api/`).

## Tasks & Acceptance

**Execution:**
- [x] `api/views.py`, `api/urls.py`, `api/tests.py` -- the settings endpoint and tests of its matrix row, with two setting values.
- [x] `public_api/views.py`, `public_api/openapi.py`, `public_api/openapi.json`, `public_api/tests/test_admission.py`, `test_mcp.py` -- the two links in the 429 body, detail and schema.
- [x] `web/src/app/[locale]/api/examples.json`, `public_api/tests/test_page_examples.py` -- the calculate body and the MCP `tools/list` message with its headers as data; the Django test posts both and gets a calculated result and the three tools.
- [x] `web/src/i18n/public-pages.ts` (page text), `web/src/i18n/messages.ts` (`footer.api`, `contact.apiPageLink`) -- 8 Locales, plain wording.
- [x] `web/src/api/public-api.ts` -- loads the limit; null on any failure or a value that is not an integer of at least 1.
- [x] `web/src/app/[locale]/api/page.tsx` and its client parts (code block with copy, limit line, rate-limited state) -- curl examples built from `examples.json` and `SITE_URL`: calculate, relationships list, MCP `tools/list`.
- [x] `web/src/app/[locale]/contact/contact-form.tsx`, `site-footer.tsx`, `web/src/i18n/paths.ts` -- topic from the URL, the link in the limited state, the footer link.
- [x] Web unit tests beside each changed file, and `web/e2e/api-page.spec.ts` (with a stub in `e2e/api.ts`) -- the web rows of the matrix; in every Locale axe, `dir`, LTR code and no horizontal page scroll at 320 px; keyboard use; no request to `/api/public/`.
- [x] `web/scripts/check-export.mjs`, `web/README.md` -- the page is in the export checks; the README names the endpoint the page reads.
- [x] `_bmad-output/implementation-artifacts/deferred-work.md` -- native review of the new text in the 7 Locales other than English; owner choice whether the page should be indexable and in `llms.txt`.

**Acceptance Criteria:**
- Given the static export, when `/{locale}/api/` is opened in each of the 8 Locales, then it shows, in that Locale, one `h1`, the OpenAPI link, the MCP URL, examples, the free limit and the terms, and every page's footer links to it.
- Given the API page, when the visitor uses the key request, then Contact opens in the same Locale with "API access" selected.
- Given a page string removed from one Locale, when `npm run i18n` runs, then it fails and names the file, Locale and key.
- Given a right-to-left Locale, when the page renders, then text and buttons follow the page direction and code stays left to right.

## Spec Change Log

## Review Triage Log

### 2026-12-27 — Review pass

Reviewer: one combined read-only codex call (deep tier) ran all five layers; the parent added one finding from its own reading. The parent applied the patches, as the implementation subagent could only be resumed in the background.

- verdicts: 70 findings — high 0, medium 4, low 54, false 12, maybe-false 0
- findings:
  - `[low]` `[patch]` blind-hunter: the retry notice never expires — it now ends at the retry time, with a test
  - `[low]` `[reject]` blind-hunter: a changed `retry_at` in the same page is not read — the shown time stays true until it ends; following it needs a Suspense boundary for one rare navigation
  - `[low]` `[reject]` blind-hunter: the retry time has no date or zone — Contact shows the same form; the window is one hour, so only a reader near midnight could wonder
  - `[false]` `[reject]` blind-hunter: the recovery links always go to English — the API answers errors in English, as Story 20.3 fixed; the language menu keeps the query
  - `[low]` `[reject]` blind-hunter: a key holder over quota is offered "Request an API key" — the 429 text says "For a higher quota" and the link opens the right topic; a second state needs a new URL value and text in 8 languages
  - `[low]` `[patch]` blind-hunter: the limit statement disappears when the number cannot be loaded — the statement now always stands, with an ellipsis for the number, and the failure line follows it
  - `[low]` `[patch]` blind-hunter: the limit section is blank when scripts fail to load — same fix: the statement is in the static page
  - `[low]` `[reject]` blind-hunter: copy buttons do nothing without JavaScript — the code can be selected; showing them only after mounting adds state and moves the page
  - `[medium]` `[patch]` blind-hunter: the displayed commands are never checked — a test now reads the three rendered commands word by word and compares them with the examples the server test posts
  - `[low]` `[patch]` blind-hunter: the relationship example test accepts any 200 — it now expects the relationship list
  - `[low]` `[patch]` blind-hunter: an unknown placeholder is dropped silently — the page test now asserts the revision, the key header and the 401 in every Locale
  - `[low]` `[reject]` blind-hunter: overlapping copies can mix up their outcome — needs two pending clipboard writes that end differently
  - `[low]` `[patch]` blind-hunter: integers above 2^53 are rounded — `Number.isSafeInteger`
  - `[medium]` `[defer]` blind-hunter: the privacy text still calls an API planned — true since Stories 20.1 and 20.4; existing legal text, already recorded in `deferred-work.md`
  - `[false]` `[reject]` blind-hunter: the copy-review checklist has no entry for the page text — it lists chosen entries only; the native review is recorded in `deferred-work.md`
  - `[low]` `[patch]` edge-case-hunter: the deadline passes while the page is open — same fix as above
  - `[low]` `[reject]` edge-case-hunter: same-Locale navigation changes `retry_at` — the shown time stays true until it ends
  - `[false]` `[reject]` edge-case-hunter: several `retry_at` values — the server writes one; the first is still checked
  - `[low]` `[reject]` edge-case-hunter: midnight or a clock change — same form as Contact; one-hour window
  - `[low]` `[reject]` edge-case-hunter: the visitor's clock is ahead — a wrong device clock only hides the notice; the 429 itself gives the time
  - `[low]` `[reject]` edge-case-hunter: clipboard operations end in reverse order — needs two pending writes that end differently
  - `[low]` `[reject]` edge-case-hunter: copy buttons without hydration — the code can be selected
  - `[low]` `[patch]` edge-case-hunter: the limit section is empty when hydration fails — same fix as above
  - `[low]` `[patch]` edge-case-hunter: unsafe integers — `Number.isSafeInteger`
  - `[low]` `[patch]` edge-case-hunter: a placeholder absent from parts — values asserted in every Locale
  - `[false]` `[reject]` edge-case-hunter: an apostrophe in an example would break the command — no example has one, and the new command test fails if one is added
  - `[false]` `[reject]` edge-case-hunter: a null topic entry breaks Contact — `topics.listing()` never sends one
  - `[low]` `[reject]` edge-case-hunter: `topic` changes while Contact stays open — no link on Contact changes it
  - `[low]` `[reject]` edge-case-hunter: key holders are sent to request another key — see the same finding above
  - `[low]` `[reject]` edge-case-hunter: the page still advertises the API when `PUBLIC_API_ENABLED` is off — an emergency switch of the owner; a disabled state needs new text and a new field. Listed as a residual risk
  - `[low]` `[reject]` edge-case-hunter: the OpenAPI link answers 429 to a limited visitor — the text beside the link says that opening it counts as one request
  - `[false]` `[reject]` edge-case-hunter: claim: the static export has no limit number — by design, as the setting is known only at run time; the statement itself is now static
  - `[false]` `[reject]` edge-case-hunter: claim: some fractions round to integers — the endpoint sends an integer setting
  - `[medium]` `[patch]` verification-gap: the displayed curl commands can break unseen — command test added
  - `[low]` `[patch]` verification-gap: the relationship example accepts the wrong endpoint — asserts a known code
  - `[low]` `[patch]` verification-gap: missing substitutions pass — values asserted in every Locale
  - `[low]` `[patch]` verification-gap: the keyboard test skips Tab — it now reaches the copy button and the code by Tab
  - `[low]` `[patch]` verification-gap: the localized retry text is not checked — asserted in every Locale in the browser
  - `[low]` `[reject]` verification-gap: no test joins the server link and the page's time rules — the window is a one-hour constant and the page accepts two hours; a shared clock fixture is more machinery than the risk
  - `[low]` `[patch]` verification-gap: a 503 with a plausible limit is untested — case added
  - `[low]` `[patch]` verification-gap: the Contact link is checked in English only — asserted in every Locale in the browser
  - `[low]` `[patch]` verification-gap: the Contact link without the key topic is untested — asserted
  - `[low]` `[patch]` verification-gap: keyed 429 links are untested — asserted for the API and MCP
  - `[low]` `[patch]` verification-gap: batch 429 links are untested — asserted in the mixed batch
  - `[low]` `[patch]` verification-gap: the official client test ignores the links — asserted
  - `[low]` `[reject]` verification-gap: other: IPv6 clients share a limit by /64 — Story 20.3 kept this wording for the same rule; ordinary clients never see it
  - `[false]` `[reject]` verification-gap: other: the OpenAPI document does not hold the MCP endpoint — the page treats the API and the MCP server as two things throughout
  - `[low]` `[patch]` verification-gap: other: the notice outlives its deadline — same fix as above
  - `[low]` `[reject]` verification-gap: other: the page stays up when the API is off — see the same finding above
  - `[false]` `[reject]` intent-alignment: the limit is absent from the static export — the setting is known only at run time; the read is configuration, not live data
  - `[low]` `[patch]` intent-alignment: examples, shell text and clipboard are tested apart — the command test joins the first two
  - `[low]` `[reject]` intent-alignment: the recovery journey is tested in parts — each part asserts the same URL form
  - `[low]` `[reject]` intent-alignment: more quota and a new key share one request — see the same finding above
  - `[low]` `[patch]` intent-alignment: Tab order and the end of the notice are untested — both are now tested
  - `[false]` `[reject]` intent-alignment: the build command does not run the i18n validator — CI runs it before the build, as for every page, and TypeScript refuses a missing key in the build itself
  - `[false]` `[reject]` intent-alignment: the page is not in search — not asked for; recorded as an owner choice
  - `[low]` `[patch]` cross-story-contract: `fetchFreeLimit` misreads huge integers — `Number.isSafeInteger`
  - `[false]` `[reject]` cross-story-contract: the page refuses times from the tests' enlarged window — the product window is one hour
  - `[low]` `[reject]` cross-story-contract: keyed 429 on the lists and the document — the 429 body has one builder, `_not_admitted`, which every endpoint, tool, key and batch member uses; its keyed and batch forms are now asserted
  - `[low]` `[reject]` cross-story-contract: `list_bases` 429 — the 429 body has one builder, `_not_admitted`, which every endpoint, tool, key and batch member uses; its keyed and batch forms are now asserted
  - `[low]` `[reject]` cross-story-contract: keyed MCP list tools — the 429 body has one builder, `_not_admitted`, which every endpoint, tool, key and batch member uses; its keyed and batch forms are now asserted
  - `[low]` `[patch]` cross-story-contract: keyed MCP outer message — the keyed test asserts the links in the text
  - `[low]` `[reject]` cross-story-contract: one-element error array — the 429 body has one builder, `_not_admitted`, which every endpoint, tool, key and batch member uses; its keyed and batch forms are now asserted
  - `[low]` `[reject]` cross-story-contract: entirely limited batch — the 429 body has one builder, `_not_admitted`, which every endpoint, tool, key and batch member uses; its keyed and batch forms are now asserted
  - `[low]` `[reject]` cross-story-contract: entirely limited keyed batch — the 429 body has one builder, `_not_admitted`, which every endpoint, tool, key and batch member uses; its keyed and batch forms are now asserted
  - `[low]` `[patch]` cross-story-contract: mixed batch — links asserted
  - `[low]` `[reject]` cross-story-contract: mixed keyed batch — the 429 body has one builder, `_not_admitted`, which every endpoint, tool, key and batch member uses; its keyed and batch forms are now asserted
  - `[low]` `[reject]` cross-story-contract: batch with a limit and another error — the 429 body has one builder, `_not_admitted`, which every endpoint, tool, key and batch member uses; its keyed and batch forms are now asserted
  - `[low]` `[reject]` cross-story-contract: official client with a key over quota — the 429 body has one builder, `_not_admitted`, which every endpoint, tool, key and batch member uses; its keyed and batch forms are now asserted
  - `[medium]` `[patch]` parent: following the API page link from a limited Contact form loses the typed message — the link opens in a new tab

## Design Notes

The export is built before the runtime setting exists, so the number must come at view time. A dedicated `/api/v1/` read is the only way that neither rewrites the static files nor spends the visitor's free limit; it returns configuration, not live data about the visitor.

The page makes no limited call, so its rate-limited state comes from the 429 that sent the visitor there: the API and MCP answer link to the page with the retry time they already give.

## Verification

**Commands:**
- `uv run python manage.py public_api_openapi --check` -- expected: exit 0
- `uv run python scripts/test_changed.py` -- expected: all pass
- in `web/`: `npm run lint`, `npm run typecheck`, `npm run i18n`, `npm test` -- expected: all pass
- in `web/`: `npm run build` with `WHATSAPP_NUMBER=+15555550100`, then `node scripts/check-export.mjs` -- expected: ok
- in `web/`: `npx playwright test e2e/api-page.spec.ts e2e/support-contact.spec.ts e2e/accessibility.spec.ts --project=chromium` -- expected: all pass

## Auto Run Result

Status: done

**Summary:** `/{locale}/api/` explains the API, MCP setup, free limit and terms in 8 Locales, with copyable examples and a key request that opens Contact on "API access". The limit is read when the page is viewed, from a new internal endpoint that returns the Django setting. The footer, Contact's limited state and the API's own 429 link to the page; opened from the 429, it shows when to try again.

**Files changed:**
- `api/views.py`, `api/urls.py` -- `GET /api/v1/public-api/`: the setting, with no session, query or admission.
- `public_api/views.py`, `public_api/openapi.py`, `public_api/openapi.json` -- the 429 names Contact with the topic, and the API page with the retry time.
- `web/src/app/[locale]/api/` -- the page, its code blocks, limit line, rate-limited state and example data.
- `web/src/api/public-api.ts` -- loads the limit.
- `web/src/app/[locale]/contact/contact-form.tsx`, `site-footer.tsx`, `web/src/i18n/paths.ts` -- topic from the URL and the links.
- `web/src/i18n/public-pages.ts`, `web/src/i18n/messages.ts` -- the text in 8 Locales.
- `web/scripts/check-export.mjs`, `web/README.md`, `web/e2e/api.ts`, `web/e2e/csp.spec.ts` -- export check, documentation and test stubs.
- Tests: `api/tests.py`, `public_api/tests/` (new `test_page_examples.py`), web unit tests, `web/e2e/api-page.spec.ts`, `support-contact.spec.ts`.
- `deferred-work.md`, `epic-12-copy-review-checklist.md` -- open reviews; the regenerated footer count.

**Review:** patched findings: high 0, medium 3 in 2 entries (the displayed commands were unchecked; leaving a limited Contact form lost the message), low 26. One deferred (medium): the privacy text. Rejected:
- a changed `retry_at` in the same page is not read: the shown time stays true until it ends; following it needs a Suspense boundary for one rare navigation.
- the retry time has no date or zone: Contact shows the same form; the window is one hour, so only a reader near midnight could wonder.
- the recovery links always go to English: the API answers errors in English, as Story 20.3 fixed; the language menu keeps the query.
- a key holder over quota is offered "Request an API key": the 429 text says "For a higher quota" and the link opens the right topic; a second state needs a new URL value and text in 8 languages.
- copy buttons do nothing without JavaScript: the code can be selected; showing them only after mounting adds state and moves the page.
- overlapping copies can mix up their outcome: needs two pending clipboard writes that end differently.
- the copy-review checklist has no entry for the page text: it lists chosen entries only; the native review is recorded in `deferred-work.md`.
- same-Locale navigation changes `retry_at`: the shown time stays true until it ends.
- several `retry_at` values: the server writes one; the first is still checked.
- midnight or a clock change: same form as Contact; one-hour window.
- the visitor's clock is ahead: a wrong device clock only hides the notice; the 429 itself gives the time.
- clipboard operations end in reverse order: needs two pending writes that end differently.
- copy buttons without hydration: the code can be selected.
- an apostrophe in an example would break the command: no example has one, and the new command test fails if one is added.
- a null topic entry breaks Contact: `topics.listing()` never sends one.
- `topic` changes while Contact stays open: no link on Contact changes it.
- key holders are sent to request another key: see the same finding above.
- the page still advertises the API when `PUBLIC_API_ENABLED` is off: an emergency switch of the owner; a disabled state needs new text and a new field. Listed as a residual risk.
- the OpenAPI link answers 429 to a limited visitor: the text beside the link says that opening it counts as one request.
- claim: the static export has no limit number: by design, as the setting is known only at run time; the statement itself is now static.
- claim: some fractions round to integers: the endpoint sends an integer setting.
- no test joins the server link and the page's time rules: the window is a one-hour constant and the page accepts two hours; a shared clock fixture is more machinery than the risk.
- other: IPv6 clients share a limit by /64: Story 20.3 kept this wording for the same rule; ordinary clients never see it.
- other: the OpenAPI document does not hold the MCP endpoint: the page treats the API and the MCP server as two things throughout.
- other: the page stays up when the API is off: see the same finding above.
- the limit is absent from the static export: the setting is known only at run time; the read is configuration, not live data.
- the recovery journey is tested in parts: each part asserts the same URL form.
- more quota and a new key share one request: see the same finding above.
- the build command does not run the i18n validator: CI runs it before the build, as for every page, and TypeScript refuses a missing key in the build itself.
- the page is not in search: not asked for; recorded as an owner choice.
- the page refuses times from the tests' enlarged window: the product window is one hour.
- keyed 429 on the lists and the document: the 429 body has one builder, `_not_admitted`, which every endpoint, tool, key and batch member uses; its keyed and batch forms are now asserted.
- `list_bases` 429: the 429 body has one builder, `_not_admitted`, which every endpoint, tool, key and batch member uses; its keyed and batch forms are now asserted.
- keyed MCP list tools: the 429 body has one builder, `_not_admitted`, which every endpoint, tool, key and batch member uses; its keyed and batch forms are now asserted.
- one-element error array: the 429 body has one builder, `_not_admitted`, which every endpoint, tool, key and batch member uses; its keyed and batch forms are now asserted.
- entirely limited batch: the 429 body has one builder, `_not_admitted`, which every endpoint, tool, key and batch member uses; its keyed and batch forms are now asserted.
- entirely limited keyed batch: the 429 body has one builder, `_not_admitted`, which every endpoint, tool, key and batch member uses; its keyed and batch forms are now asserted.
- mixed keyed batch: the 429 body has one builder, `_not_admitted`, which every endpoint, tool, key and batch member uses; its keyed and batch forms are now asserted.
- batch with a limit and another error: the 429 body has one builder, `_not_admitted`, which every endpoint, tool, key and batch member uses; its keyed and batch forms are now asserted.
- official client with a key over quota: the 429 body has one builder, `_not_admitted`, which every endpoint, tool, key and batch member uses; its keyed and batch forms are now asserted.

**Follow-up review recommended:** false. Two medium entries were patched, but no specific unverified risk remains from them: the exported commands were parsed by a real shell and match the examples the server test posts, and the new-tab link is tested.

**Verification:** after the patches:
- `uv run python manage.py public_api_openapi --check`: current, exit 0.
- `uv run python scripts/test_changed.py --base HEAD` (uncommitted changes, two workers): 1074 tests, OK, 2 skipped.
- `npm run lint` 0 errors (27 warnings, in test files and older code); `npm run typecheck` and `npm run i18n` clean; `npm test` 1234 passed.
- `npm run i18n` with `api.copyFailed` removed from French failed with `web/src/i18n/public-pages.ts: fr: missing key api.copyFailed`; the string was restored.
- `npm run build` with the test WhatsApp number, then `check-export.mjs`: ok. Its first run, beside the Django tests, reported a wrong footer version: `git tag` has a 5 s limit and most likely hit it under load. The rerun on the same export passed.
- Playwright chromium: `api-page`, `support-contact` and `accessibility` 200 passed; `landing` 29 passed. The `csp` project first failed on the 8 new pages because its stub for `**/api/**` also caught `/{locale}/api/`; the stub is fixed and all 163 pass.
- The three commands of the exported English page, read by bash with a stand-in for curl: right URLs, headers and bodies.

Not run: the full Django suite and the other browser specs (GitHub Actions), the commands against a deployed server, a real screen reader, and hosted assistants.

**Residual risks:**
- The text in 7 Locales, the terms included, has had no native review.
- With `PUBLIC_API_ENABLED=False` the page and footer link still advertise the API.
- Hosted Claude and ChatGPT are untested against the server; the page names no assistant as working.
- The page is `noindex` until the owner decides otherwise.
