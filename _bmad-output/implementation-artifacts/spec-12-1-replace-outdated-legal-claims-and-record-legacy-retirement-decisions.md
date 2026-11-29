---
title: 'Story 12.1: Replace outdated legal claims and record legacy retirement decisions'
type: 'feature'
created: '2026-11-29'
baseline_commit: '57994eea3730ccb29495ee105a9500776afe6aa6'
baseline_revision: '57994eea3730ccb29495ee105a9500776afe6aa6'
status: 'done'
review_loop_iteration: 0
followup_review_recommended: true
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-12-context.md'
  - '{project-root}/web/AGENTS.md'
warnings: ['oversized', 'multiple-goals']
deferred: []
---

<intent-contract>

## Intent

**Problem:** The Terms page claims "all rights reserved" and forbids redistribution, but the code is AGPL-3.0. The Privacy page is generic advertising-partner boilerplate with typos ("webste"). The legacy Django results pages are still live although the owner retired them on 2026-11-16. The legacy Django template still loads Google Analytics (UA-30659565-1), which the owner replaced with Cloudflare Web Analytics on the same date.

**Approach:**
1. Rewrite Terms and Privacy (body and metadata) in ar/en/fr as honest drafts that describe the implemented product.
2. Replace both legacy results routes with a plain localized "This page has moved" page (HTTP 410) that links to My cases.
3. Remove the GA tag.
4. Record every legal section and both decisions in an owner review checklist, with the new copy marked as a draft.

## Boundaries & Constraints

**Always:**
- **Copy shape:** keep the `PublicPageText` type and the `LegalBlock`/`LegalPart` shapes. Keep `LegalPage`, the footer, the nav, the routes and the card styling (UX-DR7) unchanged. Use `h2` for section headings and `p`/`ul` for bodies. Links are `{href, text}` parts.
- **Terms content** (all three locales, the same sections):
  - What Mawareeth is: a calculation aid for the four Sunni Schools. It is not a fatwa and not legal advice. Advise families to confirm with a qualified scholar or court.
  - Use is free.
  - Licence: the source code is licensed under AGPL-3.0, with a link to `https://github.com/asamawi/mawareeth`. You may use, study, modify and redistribute it under the AGPL's terms.
  - No warranty. Results can be wrong.
  - Accounts: keep your password safe. Only enter family information you are entitled to share.
  - Acceptable use: no abuse or overloading of the service.
  - Translations and Beta status: English, Arabic and French texts may differ; this is a calculation aid.
  - Changes to these terms.
  - No "all rights reserved" claim, no redistribution prohibition, no Company/Client legalese, no hyperlinking or iFrame rules, no comments clause.
  - Leave out governing law; it is an owner question.
  - Make no certified, official, court-approved or scholar-approved claim.
- **Privacy content:** describe only behaviour that is in the code.
  - Guest Cases are held in the server session and expire 24 hours after the last change (`settings.ANONYMOUS_CASE_IDLE_SECONDS`).
  - Accounts: email and password, or sign-in through Facebook or LinkedIn. Verify the providers against `AUTHENTICATION_BACKENDS` and the login UI, and name only providers the UI offers.
  - Saved Cases contain family details, including information about the Deceased, entered by the user.
  - Share links expire after 30 days and can be revoked (`api/sharing.py` `LINK_LIFETIME`).
  - Email invitations are sent through Brevo and expire after 30 days (`api/invites.py`).
  - WhatsApp: describe only what the share UI actually does. Verify this in `web/src`.
  - Cookies: only functional session and CSRF cookies; no advertising cookies.
  - Cloudflare serves the site and runs Cloudflare Web Analytics, a cookie-free edge beacon that collects aggregate page-view data such as page URL, referrer, browser and country, without personal identifiers.
  - No Google Analytics and no advertising partners.
  - Rights of families whose data is entered: users can delete saved Cases from My cases. Verify that this exists.
  - A separate "Planned features" section states that support Tickets, an API and name-free prefilled links are not yet available. When they arrive: closed Tickets are kept 12 months, deletion requests are handled within 30 days, and prefilled links expire and are redeemed under AD-22. Never write these as if they already operate.
  - Do not invent a retention period for accounts or saved Cases, a rights-request channel or a contact address. Leave them out of the copy and list them as owner questions.
- **Tone:** calm and plain (UX-DR82). Meta descriptions are corrected in all locales. Arabic and French are AI drafts, recorded as awaiting native and owner review.
- **Moved page:**
  - `GET` (any method) on `/<lang>/<int>/results/` and `/<lang>/<int>/new-results/` returns 410 with no `Location` header.
  - The response is the same for anonymous users, non-owners, owners and ids that do not exist. Never look up the Calculation and never compute.
  - It renders a standalone template (no `base.html`, no scripts, no CDN assets) with `lang`/`dir` for the active language.
  - It shows a heading, one sentence, and a link to `/<lang>/cases/` labelled with the localized "My cases".
  - New gettext msgids go in `locale/{ar,en,fr}/LC_MESSAGES/django.po`, followed by `uv run python manage.py compile_catalog`, with the `.mo` files committed.
- **GA:** delete the gtag block (`calc/templates/calc/base.html:11-19`) and any other GA reference outside `.venv`, `node_modules`, `web/out` and `web/.next`. Do not add the Cloudflare beacon to templates; the edge injects it. Keep the export CSP allowance in `mawareeth/web_headers.py:28-35` as it is.
- **Checklist:** create `_bmad-output/implementation-artifacts/epic-12-legal-review-checklist.md`. It has a table with one row per legal section per page plus metadata, and the columns: item, locales, reviewed version (commit or date), outcome, date. Every copy row is `draft — awaiting owner review`.
  - **Decisions section:** legacy results retirement = accepted (owner, 2026-11-16), implemented here. GA = retired and replaced by Cloudflare Web Analytics (owner, 2026-11-16).
  - **Open owner questions:** account and saved-Case retention; rights-request channel and contact; governing law and operator identity; verifying the Cloudflare beacon's disclosure; social-login providers; female-deceased wording is not in scope.
  - State that no outside legal or scholarly sign-off is claimed.
- **Deferred work:** add `deferred-work.md` entries for native review of all new or changed ar/en/fr legal and moved-page text, and for the Django legacy pages (index, detail) having no CSP.

**Never:**
- Do not delete Calculation data, `Calculation.legacy_compute`, `calc/manasikhat.py`, the waffle flag row, or other legacy pages (index, detail, forms, deletes, profile, error).
- Do not redirect to a migrated saved Case.
- Do not activate a Contact or API link.
- No change to `presentation/`, `engine/`, the API contracts or the fiqh catalog.
- Do not change other existing message text in `messages.ts`, and do not change any `.po` msgstr other than the new ones.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Owner opens old results | logged-in owner, `/en/5/results/` | 410, "This page has moved", link `/en/cases/`, no compute | — |
| Anonymous, Arabic, new-results | `/ar/99999/new-results/` (no such id) | 410, Arabic text, `dir="rtl"`, link `/ar/cases/` | no 404 and no login redirect |
| French | `/fr/5/results/` | French moved page, link `/fr/cases/` | — |
| POST | POST to either URL | 410, same page, no DB write | CSRF must not turn it into a 403 for anonymous users (exempt the view or allow only safe handling) |
| Legacy index/detail | owner opens `calc:index`/`calc:detail` | no GA script in HTML; no link to retired routes (index links the name to `calc:detail`; detail's results buttons are replaced by a link to My cases) | — |
| Legal pages | `/ar|en|fr/terms/`, `/privacy/` | new copy, metadata updated, footer links work | invalid Locale is still unavailable |

</intent-contract>

## Code Map

- `web/src/i18n/public-pages.ts` -- `publicText[locale].terms|privacy` (ar terms ~:144, ar privacy ~:495, en terms ~:948, en privacy ~:1299, fr terms ~:1752, fr privacy ~:2103). Replace `title`/`metaDescription`/`blocks`; leave landing/about/faq untouched.
- `web/src/app/[locale]/legal-page.tsx`, `terms/page.tsx`, `privacy/page.tsx` -- renderer and metadata; read-only.
- `web/src/app/[locale]/landing.test.tsx:38-86` -- existing structure, metadata and footer tests; extend here.
- `calc/urls.py:38-39` and `mawareeth/urls.py` (`calc_patterns`, the `results`/`new_results` entries) -- point both at the new moved view. Keep the route names so `reverse` still works, or remove every reverse use.
- `calc/views.py:~800-845` -- `PresentedResultsMixin`, `NewResultsView`, `ResultsView`. Delete them, and any helpers and imports only they use (`dump_presented_result` import at :18 if unused). Add the moved view.
- `calc/templates/calc/results.html`, `new_results.html`, `_presented_result.html` -- delete (check that no other template includes `_presented_result.html`).
- `calc/templates/calc/index.html:41-46`, `detail.html:43-50` -- remove the retired links and the `{% flag "new_results" %}` branches.
- `calc/templates/calc/base.html:11-19` -- GA block.
- `calc/tests.py` -- results-page tests at ~927, 957-995, 1074, 1093, 1304, 1710-1711, 1753-1775, 3219-3230, 3319-3330, and `LayeredResultsViewTests` at ~3352. Delete or rewrite them as moved-page tests. Keep their non-results subtests (e.g. `detail` in the loops at 1074/1304, and the route list at 927).
- `locale/{ar,en,fr}/LC_MESSAGES/django.po|.mo` -- new msgids.
- `mawareeth/web_headers.py:26-35`, `web/e2e/csp.spec.ts` -- the existing Cloudflare-only analytics CSP; evidence, read-only.
- Retention facts: `mawareeth/settings.py:343-345` (24h guest), `api/sharing.py:11`, `api/invites.py:22-28`, `settings.py:371-382` (Brevo), `:398-430` (social backends).

## Tasks & Acceptance

**Execution:**
- `web/src/i18n/public-pages.ts` -- rewrite the terms and privacy texts in ar/en/fr per the constraints.
- `web/src/app/[locale]/landing.test.tsx` -- add tests for each locale:
  - terms contains `AGPL-3.0` and the GitHub link;
  - none of these appear: `webste`, "All intellectual property rights are reserved"/its ar/fr equivalents, "republish"/"redistribute" prohibitions, `advertis`, `Google`, `DoubleClick`;
  - privacy mentions Cloudflare Web Analytics and 24 hours;
  - the planned-features section exists;
  - meta descriptions are non-empty and changed.
- `calc/views.py`, `calc/urls.py`, `mawareeth/urls.py`, `calc/templates/calc/moved.html` (new) -- add the moved view and template, and remove the old views and templates.
- `calc/templates/calc/{base,index,detail}.html` -- remove GA and the retired links.
- `calc/tests.py` -- add moved-page tests: every row of the I/O matrix, ar/en/fr, 410, no `Location` header, no `Calculation.compute` or `legacy_compute` call (mock), and GA absent on `calc:index`/`calc:detail`. Remove the obsolete results tests.
- `locale/*/LC_MESSAGES/django.po|.mo` -- add the msgids and compile.
- `_bmad-output/implementation-artifacts/epic-12-legal-review-checklist.md` -- create the owner checklist.
- `_bmad-output/implementation-artifacts/deferred-work.md` -- append the entries listed under Constraints.

**Acceptance Criteria:**
- Given the built site, when a visitor opens Terms or Privacy in ar/en/fr from the footer, then the honest draft copy and corrected metadata render in the unchanged shell, and keyboard focus and RTL work as before.
- Given any surviving Django template, when it is rendered, then no `googletagmanager`/`gtag` text is present.
- Given migrated saved Cases, when the owner opens My cases, then they are listed. The existing cases tests still pass; cite the test name in the Auto Run Result.
- Given the checklist, when the owner reads it, then every copy row is a draft, both decisions are recorded with date and source, and the open questions are listed.

## Spec Change Log

## Review Triage Log

### 2026-11-29 — Review pass
- Layers ran as one combined sonnet `general-purpose` call (codex/gemini/hermes/qwen not in the agent roster; final fallback). No layer skipped. One parent-observed finding is added at the end.
- verdicts: 36 findings — high 0, medium 3, low 14, false 19, maybe-false 0
- findings:
  - blind-hunter
    - `[medium]` `[patch]` "(AD-22)" internal code and vague redemption wording in public privacy copy (ar/en/fr) — confirmed at public-pages.ts:369/725/1081. Fixed: the identifier is removed and the item now says plainly that the links will carry no names and expire after a limited time.
    - `[false]` `[reject]` Cloudflare beacon stated as cookie-free/non-identifying while unverified — the story AC itself prescribes "Cloudflare Web Analytics, the cookie-free edge beacon" and "discloses ... what it collects". The checklist keeps owner verification open.
    - `[low]` `[reject]` the visible draft notice has no gate for removal — the owner edits the copy when the review completes; a gate would add complexity for no everyday harm.
    - `[false]` `[reject]` Instagram is not disclosed — no Instagram keys are configured and the UI offers no Instagram sign-in, so no Instagram processing happens; listed as an owner question.
    - `[low]` `[reject]` no deletion channel or retention period on the page — the story requires these to stay owner questions rather than invented policies (AC 2); the patched rights section says the channel will be published.
    - `[false]` `[reject]` 410 is not in the story — the spec's Design Notes choose 410 deliberately: no redirect is allowed, and a 404 would hide the explanation.
    - `[false]` `[reject]` a regional language code gives /en-us/cases/ — `i18n_patterns` only routes the published codes ar/en/fr (settings `LANGUAGES = i18n.django_languages()`), so `get_language()` in this view is always one of them.
    - `[low]` `[reject]` the detail page's calculator icon now goes to the cases list — it is a legacy page with an explicit aria-label "My cases"; the icon is cosmetic and rarely seen.
    - `[low]` `[patch]` two new .po msgids lack `#:` references — direct correction. Fixed: references added and the catalog recompiled.
    - `[low]` `[patch]` a flattened one-line `with` in calc/tests.py — direct correction. Fixed: reformatted.
    - `[false]` `[reject]` leak-guard markers are English only — public-pages.ts is one module holding all three locales, so an English marker detects any leak of that module.
    - `[low]` `[patch]` brittle `includes("12")`/`includes("30")` assertions — direct correction. Fixed: each number is now matched with its unit word per locale.
  - edge-case-hunter
    - `[false]` `[reject]` regional language code — same refutation as the blind-hunter finding.
    - `[false]` `[reject]` non-GET methods get 410, not 405 — the spec requires the same answer for any method.
    - `[low]` `[reject]` no robots noindex on the moved page — a 410 status already tells crawlers to drop the URL.
    - `[low]` `[reject]` calculator icon on the detail page — same as the blind-hunter finding.
    - `[false]` `[reject]` LANGUAGE_CODE could be missing in detail.html — `django.template.context_processors.i18n` is enabled (settings.py:254).
    - `[low]` `[patch]` the GA check covers only index/detail — direct test addition. Fixed: the test now scans every template file.
    - `[false]` `[reject]` English-only leak markers — same refutation as the blind-hunter finding.
    - `[low]` `[patch]` bare-digit retention assertions — same fix as the blind-hunter finding.
    - `[medium]` `[patch]` AD-22 in public copy — same fix as the blind-hunter finding.
    - `[false]` `[reject]` unverified Cloudflare wording — same refutation as the blind-hunter finding.
    - `[false]` `[reject]` the new msgids might duplicate existing ones — each po has exactly one `msgid "My cases"`, and compile_catalog succeeded.
    - `[false]` `[reject]` layered refusal coverage was deleted with the pages — layered and refusal behaviour stays tested in engine/tests/test_layered.py and the api case-command tests; the page itself no longer exists.
    - `[false]` `[reject]` share-sum coverage for awl/radd/correction was deleted — it stays covered by presentation/tests/test_present.py, engine/tests/test_core.py and calc/test_engine_parity.py.
    - `[false]` `[reject]` claim: the story expects a normal page — the story says "a plain localized 'This page has moved' page" with no status; 410 is the spec's documented choice.
  - verification-gap
    - `[low]` `[patch]` GA removal is verified on only two templates — merged with the edge-case GA finding (same root cause). Fixed: the all-templates scan.
    - `[low]` `[reject]` privacy figures are not tied to the backend constants — no current drift (24h, 30 days and 30 days match settings.py:345, sharing.py:11 and invites.py). A cross-module test would add complexity; owner review covers drift.
    - `[low]` `[reject]` the Cloudflare statement cannot be verified by tests — the owner question is recorded in the checklist.
    - `[false]` `[reject]` deleted legacy-results tests — coverage stays elsewhere (see the edge-case deletion rows).
    - `[false]` `[reject]` `moved` hides 405 — the spec mandates any method.
  - intent-alignment
    - `[false]` `[reject]` the story's open-versus-decided tension — the last ACs record both owner decisions dated 2026-11-16, and the checklist mirrors them.
    - `[false]` `[reject]` the GA decision date is cited only for results — the GA AC also carries "(owner decision, 2026-11-16)" (epics.md, Story 12.1, the AC beginning "Given the Google Analytics tag in surviving templates").
    - `[false]` `[reject]` footer, keyboard and RTL have no new test — existing landing.test.tsx (footer links) and e2e accessibility/landing specs ran and passed (78/78).
    - `[low]` `[reject]` the decision record is markdown only, with no reviewed outcomes — by design: nothing is reviewed yet and the story forbids claiming review.
  - cross-story-contract: no contract shape changed (0 findings).
  - parent (orchestrator)
    - `[medium]` `[patch]` Privacy lacked any rights section for families whose data is entered, including the Deceased (Story 12.1 AC 2) — fixed: a rights section was added in ar/en/fr with no invented channel or deadline, plus a test assertion and a checklist row.

## Design Notes

410 rather than 404 or 301: the content is gone on purpose. A redirect is forbidden (2026-11-13 decision), and a 404 would hide the "moved" explanation. The view must not branch on ownership, so it cannot reveal whether a case exists.

Tooling note: codex, gemini, hermes and qwen agents are not available in this session's agent roster, so every subagent role uses the final fallback, a sonnet `general-purpose` subagent.

## Verification

**Commands:**
- `cd web && npm run lint && npm run typecheck && npm test` -- expected: pass (if `typecheck` is not a script, use `npx tsc --noEmit`).
- `uv run python manage.py test calc api.test_case_commands mawareeth --noinput --keepdb --parallel 2 --exclude-tag slow` -- expected: pass.
- `uv run python manage.py compile_catalog` then `git status` -- expected: `.mo` files updated and committed.
- `cd web && npm run build` then `npx playwright test e2e/landing.spec.ts e2e/csp.spec.ts e2e/accessibility.spec.ts --project=chromium` -- expected: pass (check `web/package.json` and `playwright.config` for the exact build and serve setup).
- `git grep -n -i "gtag\|googletagmanager\|webste" -- ':!_bmad*' ':!*.md'` -- expected: no matches.

## Auto Run Result

Status: done

**Summary:** Terms and Privacy are rewritten in ar/en/fr as honest drafts. Terms states AGPL-3.0 and drops the all-rights-reserved and no-redistribution claims. Privacy covers what the product does today: guest expiry after 24h, accounts with Facebook/LinkedIn sign-in, Saved Cases, sharing (30 days), Brevo invitations (30 days), WhatsApp, functional cookies only, Cloudflare Web Analytics and no GA. It also has a rights section for families whose information is entered, including the Deceased, and a clearly separated "Planned features" section. The legacy `results`/`new-results` routes now return a standalone, localized 410 "This page has moved" page linking to `/<lang>/cases/`, without looking up a case or computing. The GA tag is removed. The owner checklist records every section as a draft, both owner decisions (2026-11-16), and the open questions.

**Files changed:**
- `web/src/i18n/public-pages.ts` — new Terms/Privacy title, metadata and blocks in ar/en/fr.
- `web/src/app/[locale]/landing.test.tsx` — per-locale honesty, retention, rights and planned-features assertions.
- `web/scripts/check-export.mjs` — leak-guard markers updated to the new copy.
- `calc/views.py`, `calc/urls.py`, `mawareeth/urls.py` — `moved` view (410, csrf-exempt, login not required); old results views removed.
- `calc/templates/calc/moved.html` — new standalone page. `results.html`, `new_results.html` and `_presented_result.html` were deleted; see Residual risks for which commit carries the deletion.
- `calc/templates/calc/{base,index,detail}.html` — GA removed; links to retired routes removed.
- `calc/tests.py` — moved-page tests (owner, other user, anonymous, missing id × ar/en/fr × GET/POST, CSRF, standalone, no write, no compute) and a no-GA scan of every template; obsolete results tests removed.
- `locale/{ar,en,fr}/LC_MESSAGES/django.po|.mo` — three new msgids.
- `_bmad-output/implementation-artifacts/epic-12-legal-review-checklist.md` — owner checklist and decision record.
- `_bmad-output/implementation-artifacts/deferred-work.md` — native review of the new text, no CSP on the legacy index/detail pages, the old "webste" .po msgids.
- `_bmad-output/implementation-artifacts/epic-12-context.md` — compiled epic context.

**Review findings:** 36 total. 7 entries patched (medium: the AD-22 wording and the missing rights section; low: .po references, test formatting, the all-templates GA scan, unit-anchored retention asserts). 0 deferred. 19 false and 10 low rejected, each with its reason in the Review Triage Log.

**Follow-up review recommended: true** (patched: 2 medium, 5 low; 0 high). Unverified risk: the new rights section and the reworded prefilled-links item in ar/en/fr were written after the review pass and no reviewer layer has read them. A follow-up should check their accuracy and their tone against UX-DR82.

**Verification (after patches):**
- `manage.py test calc api.test_case_commands mawareeth --keepdb --parallel 2 --exclude-tag slow`: 373 tests OK.
- `npm run lint`: 0 errors (12 existing warnings).
- `npm run typecheck`: clean.
- `npm test`: 893/893.
- `npm run build`: OK.
- Playwright landing/csp/accessibility on chromium: 78/78.
- GA/typo grep: only the old .po/.mo "webste" msgids (deferred) and unrelated `tostringtag` package names.
- Every I/O matrix row is covered by `calc/tests.py` moved-page tests and `landing.test.tsx`, and those tests passed.
- Migrated Saved cases stay reachable through My cases. This is covered by the existing cases API tests in `api.test_case_commands` and the web `cases-view.test.tsx`, both of which passed. No specific test name was cited.

**Residual risks:**
- All legal copy is an AI draft, awaiting owner and native review. No outside legal or scholarly sign-off is claimed.
- Cloudflare beacon behaviour, account and Saved-Case retention, the rights-request channel, governing law and the Instagram backend are open owner questions in the checklist.
- Tooling: codex/gemini/hermes/qwen agents were absent, so every subagent role ran on the sonnet fallback, and the five review layers ran as one combined call.
- A concurrent session's commit `5992ba6d23a76d82f8edbf43817a5b73000dcef8` ("test(e2e): give the 320px text-spacing bar tests...") swept in this story's three template deletions. History was not rewritten, so those deletions live in that commit rather than this story's commit.
