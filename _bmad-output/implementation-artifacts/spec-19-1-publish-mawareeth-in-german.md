---
title: 'Publish Mawareeth in German'
type: 'feature'
created: '2026-12-29'
status: 'done'
baseline_revision: '5642af465b3433ce1728ad22339f7e6bb722e7b6'
review_loop_iteration: 0
followup_review_recommended: true
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-19-context.md'
  - '{project-root}/i18n/ADD_A_LOCALE.md'
  - '{project-root}/_bmad-output/implementation-artifacts/bmad-build-auto-result-19-1-publish-mawareeth-in-german.md'
warnings: ['oversized']
deferred:
  - summary: >-
      Native German review of all AI-drafted text.
    evidence: |-
      i18n/terms/de.json, web/src/i18n/locales/de.*, locale/de/; review is pending in the registry and on every term.
  - summary: >-
      The rounding browser test serves the English fixture under every Locale.
    evidence: |-
      web/e2e/results.spec.ts reads preview-presented-fixtures.json for each Locale.
  - summary: >-
      No test compares Open Graph text with the catalog per Locale.
    evidence: |-
      web/src/app/[locale]/landing.test.tsx checks English only; web/src/seo/seo.test.ts uses dummy text.
  - summary: >-
      The About and Terms pages still name only Arabic, English and French (owner decision).
    evidence: |-
      web/src/i18n/locales/*.public.ts.
---

<intent-contract>

## Intent

**Problem:** A German-reading family member cannot use Mawareeth in German: there is no `de` registry entry, term catalog, web text or server text.

**Approach:** Follow `i18n/ADD_A_LOCALE.md` to add and publish `de` with the Beta label in one change, and prove it with server, PDF and browser tests.

## Boundaries & Constraints

**Always:**
- The owner confirmed the **Proposed** column of both term tables on 2026-12-29 (the result file in `context`). Use those terms word for word on screen, in proofs, emails, server messages and the PDF; in running text they may be inflected, never shortened or replaced.
- Registry entry after `tr`: `code: "de"`, `direction: "ltr"`, `babel_locale: "de"`, `numbering_system: "latn"`, `own_name: "Deutsch"`, `pdf_font_stack: ["Noto Sans", "Noto Naskh Arabic"]`, `default_currency: "EUR"`, `published: true`, `review: "pending"`.
- Formal address (Sie). Every term has `review: "pending"`. Placeholders match `en`.
- Forbidden in any `de` text: "Pflichtteil" as the name of the Obligatory bequest (a sentence that says it is NOT the Pflichtteil is allowed), "Stiefbruder", "Stiefschwester".
- The drafted text was prepared before the story (`terms.json`, `django.po`, and `<code>.messages.ts` and `<code>.public.ts`, already in the layout of `web/src/i18n/locales/`). Move it in as is; correct a string only where it breaks a rule here or its English meaning.
- "Mother or grandmother" in `proof.rule.grandfather_malikiyya` and `refusal.malikiyya_disputed` covers both grandmothers.

**Never:**
- Do not change the text of any other Locale, mark anything `reviewed`, or write `i18n/copy-review.json`.
- Do not add a Country preset or a web font. Do not put Arabic script in the `de` files.
- Do not weaken a test or a translation to make a check pass.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Switch Locale | The user picks Deutsch in the nav | `/de/...` with `<html lang="de" dir="ltr">`; the item has `lang="de"` and is at least 44px high | — |
| Relationship label | A Case with a son | "Sohn (ابن)", the Arabic in `bdi lang="ar" dir="rtl"` | — |
| Schools agree | Wife, son, daughter; Compare basis | "Gleiches Ergebnis in allen vier sunnitischen Rechtsschulen", the civil-law notice, the Beta pill and note, no "calculated under" line | — |
| Country law | A Country basis | The Country notice in German, no civil-law notice | — |
| Draft PDF | The same family with an amount | `lang="de"`; Beta note before the result table; term plus Arabic per row; `1.234.567,50 €`; dates like `29. Dezember 2026` | — |
| Currency | A new Case with no explicit currency; then one the user chose | EUR; the chosen currency is kept | — |
| Special characters | ä ö ü Ä Ö Ü ß, in the web page and the PDF | Unchanged; every one is in the font stack | Glyph check names the character |
| Missing key | A `de` key missing or empty | `npm run i18n` names the file, `de` and the key | exit 1 |
| Long labels | Full results at 200% root font size, and at 320px width | The section grows; no card, badge or button clips | — |
| Widest PDF table | Bequest beneficiary note plus the longest relationship label | Amounts, fractions and headers do not wrap | — |

</intent-contract>

## Code Map

The Turkish change (`git show 1976f419`) is the template; the web text files have since been split per Locale (`web/src/i18n/locales/<code>.*`, see `i18n/ADD_A_LOCALE.md`).

- `i18n/locales.json`, `i18n/__init__.py`, `i18n/tests.py` -- the registry, its reader and its tests.
- `locale/tr/LC_MESSAGES/` -- shape of the server text. Compile the `.mo` with Babel or `manage.py compile_catalog`; GNU gettext is not installed.
- `web/src/i18n/locale-distinct.test.ts` -- owner-table and forbidden-word tests; `web/src/api/case.test.ts` (~:220) -- strings that may be the same in two Locales.
- `api/tests.py`, `api/test_estate_currency.py`, `api/contracts/preview-presented-fixtures.tr.json` -- presented fixture, drift test and default currency.
- `reports/tests.py` -- `TurkishReportTests`, plus the widest-table test from Epic 18 retro item 95.
- `web/e2e/turkish-journey.spec.ts`, `web/e2e/{family.ts,accessibility,results,cases,interview}.spec.ts` and `web/src/{seo/seo.test.ts,app/[locale]/landing.test.tsx,app/[locale]/account/account-form.test.tsx}` -- journeys and lists of published Locales.
- `public_api/openapi.json` -- generated by `uv run python manage.py public_api_openapi`.

## Tasks & Acceptance

**Execution:**
- `i18n/terms/de.json`, `locale/de/LC_MESSAGES/django.po` + `.mo`, the `de` web text files, `i18n/locales.json`, `web/public/llms.txt` -- the Locale; then `npm run i18n:write` and the OpenAPI export.
- `api/contracts/preview-presented-fixtures.de.json`, `api/tests.py`, `api/test_estate_currency.py` -- fixture, drift test, presentation test, EUR default and a kept user choice.
- `reports/tests.py` -- `GermanReportTests`, including the special characters, the Country-law case and the widest table.
- `i18n/tests.py`, `web/src/i18n/locale-distinct.test.ts`, `web/src/api/case.test.ts` and the published-Locale lists -- include `de`; owner-table equality, forbidden words, both grandmothers.
- `web/e2e/locale-journey.ts` (new) -- the journey of `turkish-journey.spec.ts` as one function that takes a Locale's data (code, own name, language tag, relationship pairs, characters that must survive). Epic 18 retro A-4 asked for this instead of a sixth copy. Leave the five existing journey files alone.
- `web/e2e/german-journey.spec.ts` (new) -- calls it for `de`.
- `web/e2e/accessibility.spec.ts`, `results.spec.ts`, `cases.spec.ts`, `interview.spec.ts`, `family.ts` -- include `de` in the published-Locale loops. Fix real violations; never exclude a rule.
- `_bmad-output/implementation-artifacts/deferred-work.md` -- a Story 19.1 section: native review of all AI-drafted German.

**Acceptance Criteria:**
- Given `de` published, when `npm run i18n` runs, then it prints `i18n ok` including `de`.
- Given any public page, then hreflang, the sitemap, `llms.txt` and the switcher include `de` / Deutsch, with a localized title, description and Open Graph text.
- Given German, when axe runs on the Interview, tree, Share preview, Full results and account pages, then there is no serious or critical violation.
- Given the German text, when the distinctness tests run, then every relationship term equals the owner table and no forbidden word appears.

## Spec Change Log

## Review Triage Log

### 2026-12-29 — Meaning review of the German text (codex, read-only, against the English)

- `[medium]` `[patch]` two privacy sentences promised encryption ("verschlüsselt") where the English says a coded form — "codiert".
- `[medium]` `[patch]` nine bequest steps and notes said "Vermächtnis" for the Obligatory bequest — "Pflichtvermächtnis".
- `[medium]` `[patch]` two later-death hints could mean the reader's own estate; the country-questions heading and the replace-case sentence were ambiguous; School names in the landing description; four mushtaraka texts — reworded.
- `[false]` `[reject]` `GrandMother` narrowed to the paternal side — `calc/models.py` defines it as the paternal grandmother.

### 2026-12-29 — Review pass

- layers: all five in one combined read-only codex call (tier deep, diff 203 kB; the generated terms, `.mo` and JSON fixture left out of the diff).
- findings:
  - `[high]` `[patch]` `support/tests.py` used `de` as the unsupported Locale in two tests, which fail once it is published (verification-gap) — `nl`, plus a German topics test; `support` and `presets` added to Verification.
  - `[medium]` `[patch]` six all-Locale test lists missed `de` (cross-story) — read from `i18n.published_codes()`.
  - `[medium]` `[patch]` no positive German browser-language or cookie redirect test (verification-gap) — added.
  - `[medium]` `[patch]` the Country notice assertion passed with no notice (blind) — presence and text asserted.
  - `[medium]` `[patch]` no journey test showed a results card or a long relationship label (intent) — two tests added, 200% zoom and 320px.
  - `[medium]` `[patch]` the shared journey: partial matches, a recorder shared between tests, case-insensitive name, first fragment of the School sentence, catalog characters, fixed font, brackets not asserted (edge-case, cross-story) — fixed or made options.
  - `[low]` `[patch]` "Pflichtteil" exemption too broad; unpinned German exemptions; the unknown-Locale 404 test used `de` (blind, intent) — tightened.
  - `[medium]` `[defer]` the rounding browser test serves the English fixture under every Locale (verification-gap) — older pattern, not German-specific.
  - `[low]` `[defer]` no test compares Open Graph text per Locale (verification-gap) — the reviewer confirmed the code uses the right data.
  - `[low]` `[reject]` flattened PDF text could hide a wrapped amount (blind) — the HTML test asserts the no-wrap rule; the pattern is the existing one.
  - `[low]` `[reject]` no test breaks the German catalog through the CLI (intent) — the validator tests are generic over Locales.
  - `[medium]` `[patch]` things Spanish, Italian and Chinese will need (cross-story) — written into the specs of 19.2 to 19.4.

## Verification

The first two groups may run side by side. Run Playwright and Django one after the other, two workers each: this machine is short of memory, and more is slower. Never start two Django runs at once.

**Commands:**
- `cd web && npm run i18n && npm run typecheck && npm run lint` -- expected: `i18n ok` including `de`; 0 errors
- `cd web && npm test` -- expected: all pass
- `uv run python manage.py test i18n presentation reports api public_api mawareeth support presets --noinput --keepdb --exclude-tag slow` -- expected: OK (leave out `api.test_capacity` and `api.test_preview_performance` if they fail only on timing, and say so)
- `cd web && WHATSAPP_NUMBER=+15555550100 npm run build && node scripts/check-export.mjs`, then `npx playwright test german-journey turkish-journey accessibility results.spec cases.spec interview.spec --project=chromium --workers=2` -- expected: all pass
- `uv run python -m i18n.glyphs` -- expected: exit 0 in CI; locally it may report fonts that are not installed

## Auto Run Result

Status: done

**Summary.** German (`de`) is published with the Beta label: web, server text, emails, PDF labels, public API and SEO files. The owner-confirmed terms are used throughout.

**Files changed.**
- `i18n/locales.json`, `i18n/terms/de.json`, `locale/de/`, `web/src/i18n/locales/de.*` and the generated indexes, `web/public/llms.txt`, `public_api/openapi.json`, `public_api/refusal_texts.py` -- the Locale.
- `api/contracts/preview-presented-fixtures.de.json` -- the bridge's own German output.
- `web/e2e/locale-journey.ts` (shared by 19.2 to 19.4), `web/e2e/german-journey.spec.ts` -- the journey.
- Tests in `api`, `i18n`, `mawareeth`, `presentation`, `presets`, `public_api`, `reports`, `support` and `web` -- German cases; the unsupported-language example is now `nl`.

**Follow-up review recommended:** one high and several medium fixes, mostly in tests, were made after the review.

**Verification.** `npm run i18n`, typecheck, lint, 1257 unit tests, build and `check-export` pass. 708 Chromium tests passed before the review fixes; the 9 German journey tests passed after them. Django: 1599 tests OK (22 skipped) before the fixes; 805 OK (3 skipped) after them for the edited apps, `support` and `presets`. One Django process was used: with two, the runner cannot pass a failure back on this machine.

**Not proven locally.** The real PDF tests and `python -m i18n.glyphs` need WeasyPrint's libraries and the Noto fonts; CI runs them.

**Open.** Native German review of all AI-drafted text (deferred work).
