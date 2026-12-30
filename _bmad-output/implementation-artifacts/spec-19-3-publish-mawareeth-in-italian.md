---
title: 'Publish Mawareeth in Italian'
type: 'feature'
created: '2026-12-29'
status: 'done'
baseline_revision: 'a3e7c5f9e99bb70584b8933ef118042ef18e274e'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-19-context.md'
  - '{project-root}/i18n/ADD_A_LOCALE.md'
  - '{project-root}/_bmad-output/implementation-artifacts/bmad-build-auto-result-19-3-publish-mawareeth-in-italian.md'
warnings: ['oversized']
deferred:
  - summary: >-
      Native Italian review of all AI-drafted text.
    evidence: |-
      i18n/terms/it.json, web/src/i18n/locales/it.*, locale/it/; review is pending in the registry and on every term.
  - summary: >-
      check-export reports version v3.0.0-dev for every page when its git lookup takes more than 5 seconds.
    evidence: |-
      web/scripts/app-version.mjs gitReleaseTags swallows the timeout; seen twice right after a build on a slow machine, passes when run again.
---

<intent-contract>

## Intent

**Problem:** A Italian-reading family member cannot use Mawareeth in Italian: there is no `it` registry entry, term catalog, web text or server text.

**Approach:** Follow `i18n/ADD_A_LOCALE.md` to add and publish `it` with the Beta label in one change, and prove it with server, PDF and browser tests.

## Boundaries & Constraints

**Always:**
- The owner confirmed the **Proposed** column of both term tables on 2026-12-29 (the result file in `context`). Use those terms word for word on screen, in proofs, emails, server messages and the PDF; in running text they may be inflected, never shortened or replaced.
- Registry entry after `es`: `code: "it"`, `direction: "ltr"`, `babel_locale: "it"`, `numbering_system: "latn"`, `own_name: "Italiano"`, `pdf_font_stack: ["Noto Sans", "Noto Naskh Arabic"]`, `default_currency: "EUR"`, `published: true`, `review: "pending"`.
- Formal address (Lei). Every term has `review: "pending"`. Placeholders match `en`.
- Forbidden in any `it` text: "legittima" as the name of the Obligatory bequest (a sentence that says it is NOT the legittima is allowed), "fratellastro", "sorellastra".
- The drafted text was prepared before the story (`terms.json`, `django.po`, and `<code>.messages.ts` and `<code>.public.ts`, already in the layout of `web/src/i18n/locales/`). Move it in as is; correct a string only where it breaks a rule here or its English meaning.
- "Mother or grandmother" in `proof.rule.grandfather_malikiyya` and `refusal.malikiyya_disputed` covers both grandmothers.

**Never:**
- Do not change the text of any other Locale, mark anything `reviewed`, or write `i18n/copy-review.json`.
- Do not add a Country preset or a web font. Do not put Arabic script in the `it` files.
- Do not weaken a test or a translation to make a check pass.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Switch Locale | The user picks Italiano in the nav | `/it/...` with `<html lang="it" dir="ltr">`; the item has `lang="it"` and is at least 44px high | — |
| Relationship label | A Case with a son | "Figlio (ابن)", the Arabic in `bdi lang="ar" dir="rtl"` | — |
| Schools agree | Wife, son, daughter; Compare basis | "Stesso risultato in tutte e quattro le scuole sunnite", the civil-law notice, the Beta pill and note, no "calculated under" line | — |
| Country law | A Country basis | The Country notice in Italian, no civil-law notice | — |
| Draft PDF | The same family with an amount | `lang="it"`; Beta note before the result table; term plus Arabic per row; `1.234.567,50 €`; dates like `29 dicembre 2026` | — |
| Currency | A new Case with no explicit currency; then one the user chose | EUR; the chosen currency is kept | — |
| Special characters | à è é ì ò ù È, in the web page and the PDF | Unchanged; every one is in the font stack | Glyph check names the character |
| Missing key | A `it` key missing or empty | `npm run i18n` names the file, `it` and the key | exit 1 |
| Long labels | Full results at 200% root font size, and at 320px width | The section grows; no card, badge or button clips | — |
| Widest PDF table | Bequest beneficiary note plus the longest relationship label | Amounts, fractions and headers do not wrap | — |

</intent-contract>

## Code Map

The German change (`git show cee18858`) is the closest template, with its reviewed tests and the shared journey; the Turkish one (`git show 1976f419`) is older; the web text files have since been split per Locale (`web/src/i18n/locales/<code>.*`, see `i18n/ADD_A_LOCALE.md`).

- `i18n/locales.json`, `i18n/__init__.py`, `i18n/tests.py` -- the registry, its reader and its tests.
- `locale/tr/LC_MESSAGES/` -- shape of the server text. Compile the `.mo` with Babel or `manage.py compile_catalog`; GNU gettext is not installed.
- `web/src/i18n/locale-distinct.test.ts` -- owner-table and forbidden-word tests; `web/src/api/case.test.ts` (~:220) -- strings that may be the same in two Locales.
- `api/tests.py`, `api/test_estate_currency.py`, `api/contracts/preview-presented-fixtures.tr.json` -- presented fixture, drift test and default currency.
- `reports/tests.py` -- `TurkishReportTests`, plus the widest-table test from Epic 18 retro item 95.
- `web/e2e/turkish-journey.spec.ts`, `web/e2e/{family.ts,accessibility,results,cases,interview}.spec.ts` and `web/src/{seo/seo.test.ts,app/[locale]/landing.test.tsx,app/[locale]/account/account-form.test.tsx}` -- journeys and lists of published Locales.
- `public_api/openapi.json` -- generated by `uv run python manage.py public_api_openapi`.
- `public_api/refusal_texts.py` -- needs the Locale's two refusal sentences, copied from the web text; without them the public API answers 503 for that Locale. (Learned in 19.1.)
- Published-Locale lists in tests: 19.1 switched the "unsupported language" example to `nl` and made the all-Locale loops in `presets/` and `presentation/tests/test_bequest_presentation.py` read `i18n.published_codes()`; check by search that nothing else lists the codes by hand.
- `mawareeth/tests.py` (`WebRootRedirectTests`) -- add this Locale's regional browser header and language cookie; `support/tests.py` -- the topics in this Locale.
- `web/src/api/case.test.ts` -- exact, path-specific allowances for the Italian values that match another Locale: `treeZoomStatus`, `heirNumbered`, `relativesNo`, `countryFacts.no`, `countryLawBeta`. Pin the literal; never exempt a whole Locale.
- Also learned in 19.2: use a browser header with the region alone in the redirect test; the 24-hours check in `landing.test.tsx` and `LONG_DATES` in `country-facts.test.tsx` are typed per Locale and need an `it` entry; report tests compare the term's `lang` and `dir` too; `Relation` in the `.po` is the arithmetic relation of two deaths, not kinship; `results.spec.ts` serves the Locale's own fixture to its axe loop when the file exists.

## Tasks & Acceptance

**Execution:**
- `i18n/terms/it.json`, `locale/it/LC_MESSAGES/django.po` + `.mo`, the `it` web text files, `i18n/locales.json`, `web/public/llms.txt` -- the Locale; then `npm run i18n:write` and the OpenAPI export.
- `api/contracts/preview-presented-fixtures.it.json`, `api/tests.py`, `api/test_estate_currency.py` -- fixture, drift test, presentation test, EUR default and a kept user choice.
- `reports/tests.py` -- `ItalianReportTests`, including the special characters, the Country-law case and the widest table.
- `i18n/tests.py`, `web/src/i18n/locale-distinct.test.ts`, `web/src/api/case.test.ts` and the published-Locale lists -- include `it`; owner-table equality, forbidden words, both grandmothers.
- `web/e2e/italian-journey.spec.ts` (new) -- calls the shared journey in `web/e2e/locale-journey.ts` for `it`.
- `web/e2e/accessibility.spec.ts`, `results.spec.ts`, `cases.spec.ts`, `interview.spec.ts`, `family.ts` -- include `it` in the published-Locale loops. Fix real violations; never exclude a rule.
- `_bmad-output/implementation-artifacts/deferred-work.md` -- a Story 19.3 section: native review of all AI-drafted Italian.

**Acceptance Criteria:**
- Given `it` published, when `npm run i18n` runs, then it prints `i18n ok` including `it`.
- Given any public page, then hreflang, the sitemap, `llms.txt` and the switcher include `it` / Italiano, with a localized title, description and Open Graph text.
- Given Italian, when axe runs on the Interview, tree, Share preview, Full results and account pages, then there is no serious or critical violation.
- Given the Italian text, when the distinctness tests run, then every relationship term equals the owner table and no forbidden word appears.

## Spec Change Log

## Review Triage Log

### 2026-12-29 — Meaning review of the Italian text (codex, read-only, against the English)

- `[medium]` `[patch]` three texts could mean the descendants died first; the banner said legal opinion for legal ruling; two grandfather texts and the missing-citation text were unclear; the beneficiary note shortened the Obligatory bequest — reworded.
- `[low]` `[patch]` five strings left the formal "Lei"; four death controls were masculine for every heir; two grammar slips — reworded.
- `[false]` `[reject]` `GrandMother` narrowed to the paternal side — it is defined as the paternal grandmother.
- `[low]` `[reject]` one relatives question without "persona defunta" — the proposed text was less natural.

### 2026-12-30 — Review pass

- layers: all five in one combined read-only codex call (tier deep, diff 180 kB; the generated terms, `.mo` and JSON fixture left out of the diff).
- findings:
  - `[medium]` `[patch]` the Maliki refusal could read as two brothers or two sisters, while the engine counts them together (edge-case) — "almeno due tra".
  - `[medium]` `[patch]` three loops in `test_bequest_presentation.py` stopped at ar, en, fr (verification-gap) — read from the registry.
  - `[medium]` `[patch]` page requests take their Locale from the page's `lang`, which will be `zh-Hans` (cross-story) — written into the spec of 19.4; Italian is not affected.
  - `[low]` `[patch]` the default case name read "Eredità di la persona defunta" (edge-case) — fixed, and the same error in German; test on the assembled names.
  - `[low]` `[patch]` the username broke the password-reset sentence (edge-case) — fixed in Italian, German and Spanish; test on the assembled sentence.
  - `[low]` `[patch]` the check that no public page names the Ja'fari School did not know the Italian word (blind) — uses each Locale's own term.
  - `[low]` `[reject]` the PDF generation stamp is a medium date, the matrix example a long one (intent) — the shared format of every Locale, as decided in 19.1.


## Verification

The implementer runs the first two groups, the build, the new journey spec and only the Django test classes that were edited; the full Playwright and Django commands run at verification. The first two groups may run side by side. Run Playwright and Django one after the other, two workers each: this machine is short of memory, and more is slower. Never start two Django runs at once.

**Commands:**
- `cd web && npm run i18n && npm run typecheck && npm run lint` -- expected: `i18n ok` including `it`; 0 errors
- `cd web && npm test` -- expected: all pass
- `uv run python manage.py test i18n presentation reports api public_api mawareeth support presets --noinput --keepdb --exclude-tag slow` -- expected: OK (leave out `api.test_capacity` and `api.test_preview_performance` if they fail only on timing, and say so)
- `cd web && WHATSAPP_NUMBER=+15555550100 npm run build && node scripts/check-export.mjs`, then `npx playwright test italian-journey turkish-journey accessibility results.spec cases.spec interview.spec --project=chromium --workers=2` -- expected: all pass
- `uv run python -m i18n.glyphs` -- expected: exit 0 in CI; locally it may report fonts that are not installed

## Auto Run Result

Status: done

**Summary.** Italian (`it`) is published with the Beta label: web, server text, emails, PDF labels, public API and SEO files. The owner-confirmed terms are used throughout.

**Files changed.**
- `i18n/locales.json`, `i18n/terms/it.json`, `locale/it/`, `web/src/i18n/locales/it.*` and the generated indexes, `web/public/llms.txt`, `public_api/openapi.json`, `public_api/refusal_texts.py`, `i18n/glyphs.py` -- the Locale.
- `locale/de/`, `locale/es/` -- the corrected default case name (German) and password-reset sentence (both).
- `api/contracts/preview-presented-fixtures.it.json`, `web/e2e/italian-journey.spec.ts` and tests in `api`, `i18n`, `mawareeth`, `presentation`, `reports`, `support` and `web`.

**Verification.** `npm run i18n`, typecheck, lint, 1269 unit tests and build pass. 825 Chromium tests passed before the review fixes; the 27 German, Spanish and Italian journey tests passed on the rebuilt export after them. Django on the final code: 2191 tests OK (26 skipped). `check-export` failed twice right after a build, because its git lookup for the version timed out; run again on the same export it passes.

**Not proven locally.** The real PDF tests and `python -m i18n.glyphs` need WeasyPrint's libraries and the Noto fonts; CI runs them.

**Open.** The two deferred entries above.
