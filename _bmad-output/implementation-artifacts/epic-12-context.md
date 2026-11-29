# Epic 12 Context: Honest pages and privacy-safe measurement

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Make the public pages truthful and the product measurable without tracking people. Terms and Privacy must describe the real product (AGPL-3.0, accounts, sharing, email, WhatsApp, retention); the owner's Arabic/French, proof, refusal and kinship-label review passes get honest recorded outcomes; product outcomes are counted as cookie-free, personal-data-free server aggregates the owner can inspect; and the owner gets a repeatable five-Heir usability test (SM-1). It also retires the legacy server-rendered results pages and the Google Analytics tag.

## Stories

- Story 12.1: Replace outdated legal claims and record legacy retirement decisions
- Story 12.2: Reconcile the Arabic and French copy backlog with owner review
- Story 12.3: Clarify proof and refusal wording without implying scholarly approval
- Story 12.4: Count product outcomes in privacy-safe server aggregates
- Story 12.5: Expose daily counts and document metric interpretation
- Story 12.6: Give the owner a repeatable five-Heir usability test

## Requirements & Constraints

- Terms states AGPL-3.0 and drops the all-rights-reserved/redistribution claims; fix typos (e.g. "webste") in copy and metadata in ar/en/fr. Wording stays calm and plain, keeps calculation-aid / not-fatwa / not-legal-advice and qualification advice, and never claims certified, official or court-approved status.
- Privacy covers accounts, sharing, email, WhatsApp, support Tickets, API use, retention and rights of families (including the Deceased). It separates existing features from planned ones (Tickets/API), states guest expiry 24h after last change, closed-Ticket retention 12 months, deletion on request within 30 days, and prefill expiry/redemption; it must not claim later features operate. Unresolved account/SavedCase retention and rights-request details stay owner questions, not invented policy.
- Owner decisions (2026-11-16): legacy results/new-results routes, views and templates are removed; any retired URL returns a plain localized "This page has moved" page linking to My cases, no redirect into a migrated case; migrated Saved cases must stay reachable via My cases first; calculation data is not deleted; other legacy HTML is not retired. Retained pages keep consuming Epic 8's PresentedResult with no independent arithmetic/formatting.
- GA script and initialization removed from all surviving templates, replaced by Cloudflare Web Analytics (cookie-free beacon); CSP allows only the Cloudflare beacon origin; Privacy discloses what it collects and describes the actual outcome. Owner-recorded decision records stay "open" until the owner records them.
- Review status must be honest: "owner-reviewed" plus date only after the owner reviews; items needing a qualified scholar stay "awaiting scholar review"; no test, AI edit or passing browser test marks review complete; no outside legal or scholarly sign-off is asserted. Law/translation Beta status is never removed by reviewed-language claims.
- Landing/about/FAQ state plainly that the Ja'fari school is not supported yet; four-Sunni-School agreement wording stays precise.
- Proof for shared fixed entitlements states group entitlement, eligible count and per-person share (e.g. two wives sharing 1/8 = 1/16 each) on screen and in the draft PDF; a single eligible heir is not described as a group. No change to shares, engine blocking/lineage decisions, or browser/PDF division logic.
- Measurement (FR-44): events are Case started, first preview with shares, Full results opened, PDF downloaded, Case saved, Basis chosen (kind/preset), Locale used, plus documented-only Ticket opened/first reply, API/MCP calls, prefilled links opened. Aggregates hold only UTC day, event, Locale, country, and Basis kind/preset where relevant; retained indefinitely. Never names, family payloads, IP/user/session/API-key/Case ids, tokens or URLs containing them; no cookies, fingerprinting or browser tracking storage.
- Failed saves/downloads, refused/no-share previews and rejected commands emit no success event. A failed count write is logged (redacted) and never blocks the user's action (product-event write-failure policy still needs owner confirmation); API admission counting stays fail-closed and independent.
- Usability pack (FR-45): identical synthetic five-Heir family and neutral script in Arabic and English, no real data; proposed family is male deceased with wife, mother, father, one son, one daughter (owner to confirm). Sheet captures anonymous participant code, language, device/input, action count, elapsed time, completion, assistance; target is five or fewer family-entry actions and typical Case under 3 minutes by median (owner decision). Unfinished/assisted attempts stay visible; no statistical claim; do not claim SM-1 achieved.

## Technical Decisions

- Django/PostgreSQL monolith; new `metrics/events.py` registry (stable codes, triggers, allowed dimensions, dedup scope) plus aggregate storage. Metrics must not import the engine.
- Counting uses atomic committed PostgreSQL increments (no per-process durable counters; safe across workers and both deployment slots). First-preview dedup uses a once-per-Case marker in server Case state, surviving reload/restore and concurrent completions; only existing wave-1 producers are wired now.
- Country dimension accepted only from Caddy's stripped/rebuilt trusted headers; CF-IPCountry trusted only when origin is reachable solely via Cloudflare. Missing, spoofed, non-ISO, XX, T1 map to `unknown`; no IP lookup.
- General UI copy lives in messages.ts / public-pages (`web/src/i18n/public-pages.ts`) and .po; catalog-owned text uses Epic 8's review field (AD-21). A keyed companion checklist records general-copy review status (assumption, not in the fiqh catalog). Epic 8's validator must still fail on missing/empty keys, broken named placeholders and generated drift; source changes after review are flagged for renewed review.
- Proof/presentation fields and cross-consumer fixtures extend existing versioned contracts only where needed.
- Owner measurement view is the existing Django admin, aggregate-only, no person-level drill-down, owner-only; empty range shows "no recorded events".
- Metric dictionary documents SM-2 (started to first-preview), 90-day-after vs 90-day-before wave comparison, unavailable baselines, events are not unique people; SM-C2 (delete/Undo) has no approved trigger, so record the gap and owner decision; business-day Ticket latency definitions go to Epic 13. Later-epic event contracts (Tickets, Country, API/MCP vs billable usage, prefill open vs redemption) are documented, not built.

## UX & Interaction Patterns

- Legal pages keep the existing shell: wrapped navigation, underlined footer links, surface band, muted note; keyboard access, visible focus, RTL, locale switching and the existing unavailable-page outcome for invalid Locale. No Contact/API link is activated before its owning epic ships.
- Landing, about, FAQ and legal info blocks keep the shipped card component unchanged (surface, line border, rounded.xl).
- Copy checklist must cover the Voice and Tone table and wave-1 copy: deceased, before/later death, edit status, breadcrumb, blocked, agreement, preview, Full results, disclaimer, law/translation Beta, smart prompt, Undo, refused add, 50-Heir limit. Relatives named plainly, defaults numbered in the current Locale, names optional, family never called wrong. Female-deceased Arabic wording is an explicit owner question.
- Add a French Interview browser journey alongside the existing Arabic/English ones: family entry, edit/delete/Undo, share preview, School choice where required, Full results; refused action and failed preview keep the family with understandable recovery text. Reuse shipped flows.
- Refusal/kinship text explains the reason plainly in the current Locale without blaming the family or showing shares as an answer; Malikiyya refusals must not just repeat the School name.

## Cross-Story Dependencies

- Depends on Epic 8 (catalog/registry, validator, PresentedResult, Case boundaries) and Epics 9-11 (shipped wave-1 flows and copy).
- Story 12.2 links proof/refusal/fiqh entries to Story 12.3; Story 12.3 catalog entries use 12.2's review conventions.
- Story 12.4 registry feeds Story 12.5's admin view and dictionary; Story 12.6's moderated protocol is the source for SM-1, not page-view data.
- Story 12.1's legal copy must match 12.4's measurement and the Cloudflare/GA outcome, and reference Epic 13 (Tickets) and Epic 14/20 (API) features only as planned.
- Event contracts for Epics 13, 14 and 20 (Tickets, Country, API/MCP, prefill) are handed over here; wave 1 stays releasable without those producers.
