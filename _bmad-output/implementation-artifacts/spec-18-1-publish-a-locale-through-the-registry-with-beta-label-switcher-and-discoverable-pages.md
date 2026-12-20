---
title: 'Publish a Locale through the registry with Beta label, switcher and discoverable pages'
type: 'feature'
created: '2026-12-20'
status: 'done'
baseline_revision: '5c7d74284d96bc0577e415541c2e9d815225c3f6'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-18-context.md'
warnings: ['oversized']
deferred:
  - summary: >-
      The RTL fixture Locale qab carries prefixed English text, because validateCatalogs rejects Arabic script in any non-ar catalog.
    evidence: |-
      web/src/i18n/validate.ts Arabic-script rule; already logged in deferred-work.md for Story 18.2 (Urdu needs it lifted).
    location: >-
      web/src/i18n/fixtures/terms/qab.json
    severity: low
  - summary: >-
      Country notices are read straight from the Locale catalog and bypass the i18n.term English fallback.
    evidence: |-
      presentation/notices.py _country_notice existed before this change; requiredKeys requires every preset.<id>.notice for published Locales, so it cannot ship missing.
    location: >-
      presentation/notices.py:25
    severity: low
  - summary: >-
      Server-side English fallback text is not marked lang="en" and is tagged with the requested Locale's lang.
    evidence: |-
      presentation/present.py:188 returns the fallback text with the requested Locale's lang; the spec defers per-string lang plumbing for PDF, email and presented text.
    location: >-
      presentation/present.py:188
    severity: medium
  - summary: >-
      Whether the Epic 12 public pages other than landing, about, terms and privacy (contact, support) should be indexed with hreflang and sitemap entries.
    evidence: |-
      Unverified: settled by the owner confirming the indexable set; if they should be, it is a medium gap in Story 18.1 AC4.
    location: >-
      web/src/seo/site.ts publicPages
    severity: medium (unverified)
  - summary: >-
      A published regional or script tag (en-CA, zh-Hans) resolves to its base Locale on the server and takes that Locale's review state.
    evidence: |-
      i18n/__init__.py resolve_locale strips subtags (existing behavior); no regional Locale is registered or planned in Epics 18-19.
    location: >-
      i18n/__init__.py:57
    severity: low
  - summary: >-
      The language switcher's 44px item height and narrow-screen layout are asserted by class name, not measured in a browser.
    evidence: |-
      web/src/app/[locale]/auth-form.test.tsx checks min-h-11; no Playwright bounding-box assertion exists for the switcher.
    location: >-
      web/src/app/[locale]/site-nav.tsx
    severity: low
  - summary: >-
      Results surfaces show the Locale Beta note only with a served notice; Country failures with presented null and the shared/received refusal views rely on the footer label alone.
    evidence: |-
      api/preview.py presented null paths; web/src/app/[locale]/shared/shared-view.tsx and received-view.tsx render no locale_beta notice. The footer label is on every page.
    location: >-
      web/src/app/[locale]/shared/shared-view.tsx
    severity: low
---

<intent-contract>

## Intent

**Problem:** The Locale registry (`i18n/locales.json`) already drives Django `LANGUAGES`, the Next.js locales and direction, the PDF font stacks, the sitemap and hreflang (Story 8.5). Several parts of the "publish a Locale" pipeline are still missing:
- The FR-29 Locale Beta label exists only as a notice code that is switched off.
- Footer, Full results, the summary sheet and the PDF show no Locale Beta label.
- The language switcher items lack `dir` and the 44px height.
- x-default is on the landing page only, and Open Graph locales are a hard-coded map.
- Nothing proves the pipeline with a fixture Locale, and no maintainer checklist exists.

**Approach:** Turn the existing pieces on and make them registry-driven: the `locale_beta` notice, a shared Beta component, switcher, SEO helpers and validator. Prove the pipeline with a separate test-only fixture registry (one Latin-LTR and one RTL fixture). Write a short maintainer checklist for adding a Locale.

## Boundaries & Constraints

**Always:**
- Owner decisions, 2026-12-20:
  - ar, en and fr are `review: "reviewed"` (commit 5c7d7428).
  - Registry `review: "pending"` is the "unreviewed" state of the epic text. There is no third state.
  - The fixture Locales live in a separate test-only registry, never in `i18n/locales.json` or `i18n/terms/`.
- The Beta pill text is the catalog term `basis.beta`. The note is a new catalog term `notice.locale_beta`, with en text "This translation has not yet been reviewed by a native speaker". ar and fr are AI drafts with `review: pending`, recorded in `deferred-work.md` for native review.
- The Beta label has no close or hide control anywhere.
- Every list of Locales (switcher, hreflang, sitemap, OG alternates, static params, Django `LANGUAGES`, glyph check) comes from the registry's published entries.

**Never:**
- Do not publish a real new Locale, and do not mark any Locale or term reviewed.
- Do not change existing ar/en/fr message text, except for adding the new keys.
- No new registry field and no new review state.
- Do not index more pages than today's `publicPages` (landing, which carries the FAQ, about, terms, privacy).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Reviewed Locale | ar/en/fr, any result, footer, PDF | No `locale_beta` notice, no Locale Beta pill or note anywhere | — |
| Unreviewed published Locale | fixture registry: Locale with `published: true, review: "pending"` | `select_notices` includes `locale_beta` with `notice.locale_beta` text. Footer, Full results, Share preview, summary sheet and PDF show pill `basis.beta` plus the note. The PDF shows it before the result table. | — |
| Rendering states | unreviewed Locale × presented status available / choose / refused / country | The Beta pill and note are present in each state that renders notices. A refused or empty result still shows the footer Beta. | — |
| Unpublished Locale | fixture Locale with `published: false` | Absent from `locales`, the switcher, hreflang, sitemap, `generateStaticParams` and Django `LANGUAGES` | — |
| Incomplete registry entry | fixture entry missing `babel_locale` / bad `direction` / empty `pdf_font_stack` / bad `default_currency` | `validateRegistry` error names the file, the Locale code and the field | Publishing blocked (CI `npm run i18n` exits 1) |
| Missing key | published fixture Locale missing `notice.locale_beta`, a `notice.civil_law` / `preset.<id>.notice` term, or a messages.ts leaf | Validator error names the file, the Locale and the key | CI blocks |
| Server term missing at runtime | `i18n.term(key, locale)` where the key is in the fallback catalog but absent or empty in the Locale's catalog | Returns the fallback-Locale (en) text, never blank or a KeyError | KeyError only when the fallback catalog also lacks the key |

</intent-contract>

## Code Map

- `i18n/locales.json`, `i18n/__init__.py` -- the registry and its loader (`registry()`, `published_codes`, `locale_config`, `django_languages`, `term`, `resolve_locale`). `mawareeth/settings.py:384` sets `LANGUAGES = i18n.django_languages()`.
- `presentation/notices.py` -- `NOTICE_CODES`, `ENABLED_NOTICES` (no `locale_beta` yet), the `locale_beta` predicate (`review == 'pending'`), and `notice_text` (no `locale_beta` text yet). Tests: `presentation/tests/test_present.py:466` (`test_enabled_notices_follow_their_predicates`, which already stubs an unreviewed Locale).
- `engine/contracts/presented.py:369`, `web/src/contracts/presented.ts:335` -- `locale_beta` is already a valid notice code. No contract change.
- `web/src/i18n/validate.ts` -- `requiredKeys` (line 70; add `notice.locale_beta`), `validateRegistry` (line 96), `validateCatalogs`, `validateTrees`, `generateModule` (line 391; publishes only `published` entries). Tests: `web/src/i18n/validate.test.ts`. Runner: `web/scripts/i18n.mjs`.
- `web/src/i18n/catalog.generated.ts` -- generated (`npm run i18n:write`). Exposes `locales`, `localeConfig[code].review`, `terms`.
- `i18n/terms/{ar,en,fr}.json` -- add `notice.locale_beta`. `basis.beta` already exists (the pill text).
- `web/src/app/[locale]/site-nav.tsx:103-128` -- the switcher `<ul>`. The current item is already a semibold `aria-current` span; other items are `Link`s with `lang` only.
- `web/src/app/[locale]/site-footer.tsx` -- static footer. It gets the Beta block for unreviewed Locales.
- `web/src/app/[locale]/results/results-view.tsx:514-545` -- the existing `country_beta` pill pattern (`data-badge-beta` classes) to reuse for `locale_beta`.
- `web/src/app/[locale]/interview/share-preview.tsx:427,483` -- `locale_beta` note already rendered without a pill. The summary sheet (`data-summary-sheet`, ~908) must show the same block.
- `web/src/interview/notices.ts` -- `noticeText(presented, "locale_beta", locale)`.
- `reports/report.py:120-160`, `reports/templates/reports/draft.html` -- the PDF context. It already reads the `country_beta` / `basis.beta` pattern; add `locale_beta` near the top of the body.
- `web/src/seo/site.ts` -- `publicPages`, `languageAlternates`, `publicUrls`, `pageMetadata` (x-default only on landing; `openGraphLocale` hard-coded). Tests: `web/src/seo/seo.test.ts`, `web/src/app/[locale]/landing.test.tsx:25`. Consumer: `web/src/app/sitemap.ts`.
- `web/src/app/[locale]/layout.tsx` -- `generateStaticParams` from `locales`; `<html lang dir={directionOf}>`.
- `i18n/glyphs.py:122` -- glyph check over `published_codes()`; CI step `.github/workflows/django.yml:110`.

## Tasks & Acceptance

**Execution:**
- `i18n/terms/{ar,en,fr}.json` -- add `notice.locale_beta` (`review: pending`, no placeholders). en: "This translation has not yet been reviewed by a native speaker". ar and fr: AI drafts. If `npm run i18n` requires it, also add the key to `i18n/copy-review.json` as pending -- it is the FR-29 note.
- `web/src/i18n/validate.ts` -- add `notice.locale_beta` to `requiredKeys`. Make the published-Locale checks also cover every key `requiredKeys` names for notices (already true; prove it in tests).
- `web/src/i18n/fixtures/test-locales.json` and `web/src/i18n/fixtures/terms/{qaa,qab}.json` (new) -- the test-only registry:
  - `en` and `ar`, as in the real registry but with `review: "reviewed"`.
  - `qaa`: Latin, ltr, own_name "Testish", `published: false`, `review: "pending"`, currency USD.
  - `qab`: RTL, own_name in Arabic script, `published: false`, `review: "pending"`.
  - Catalogs complete, copied from en/ar with a prefix so the text is distinguishable.
- `web/src/i18n/pipeline.test.ts` (new) -- the end-to-end proof over the fixture registry, with the fixture loaded and `published` toggled in memory:
  - `validateRegistry` names the Locale and field for each incomplete field.
  - `validateCatalogs` names the Locale and key for a missing `notice.locale_beta` / `notice.civil_law` / `preset.sa.notice`.
  - `generateModule` includes or excludes the fixtures by `published` and carries their `review` and `direction`.
  - The SEO helpers and the switcher list (below, both registry-parameterised) include or exclude them.
- `web/src/seo/site.ts`:
  - Let `languageAlternates`, `publicUrls` and `pageMetadata` take an optional locale list/config, defaulting to the generated `locales`/`localeConfig`.
  - Add x-default to every indexed page: landing → `${SITE_URL}/`; other pages → the fallback Locale's URL.
  - Derive the OG locale from the registry `babelLocale` (`new Intl.Locale(babel).maximize()` → `${language}_${region}`) instead of the map.
  - Update `seo.test.ts` and `landing.test.tsx` expectations.
- `web/src/app/sitemap.ts` -- alternates include x-default, through the same helper.
- `web/src/app/[locale]/site-nav.tsx` -- each switcher item (current span and links) gets `lang`, `dir={localeConfig[target].direction}`, and a 44px minimum height (`min-h-11 inline-flex items-center`). The current item stays semibold with `aria-current="true"` and is not a link. Extend `site-nav` tests if present, else assert in a new `site-nav.test.tsx`.
- `web/src/app/[locale]/locale-beta.tsx` (new) -- `LocaleBeta({ locale, text? })`. It renders nothing when `localeConfig[locale].review !== "pending"`. Otherwise it renders `<p data-notice="locale_beta">` with the `data-badge-beta` pill (`terms[locale]["basis.beta"]`, same classes as `results-view.tsx:541`) and the note (`text` ?? `terms[locale]["notice.locale_beta"]`). It has no hide control.
- `web/src/app/[locale]/site-footer.tsx` -- render `<LocaleBeta locale={locale} />` above the footer note.
- `web/src/app/[locale]/results/results-view.tsx` and `web/src/app/[locale]/interview/share-preview.tsx` -- render `LocaleBeta` with the `locale_beta` notice text where the presented notices include it: Full results, the Share preview (replace the plain `<p>` at 483) and the summary sheet. Update the existing `share-preview.test.tsx:114-126` assertions to the pill + note, and add results and summary-sheet tests. All of them use a stubbed unreviewed Locale config or a presented notice.
- `presentation/notices.py` -- add `locale_beta` to `ENABLED_NOTICES`. `notice_text('locale_beta', locale)` returns `i18n.term('notice.locale_beta', locale)`. Update `test_present.py`: real ar/en/fr give no `locale_beta`, and a stubbed pending Locale gives it with text.
- `i18n/__init__.py` -- `term(key, locale)` falls back to the fallback Locale's text when the key is absent or empty in the resolved Locale's catalog. Add a test in `i18n/tests.py` with a patched catalog.
- `reports/report.py`, `reports/templates/reports/draft.html` -- when the presented notices carry `locale_beta`, put `{'label': term('basis.beta'), 'text': ...}` in the context. Render it as real text in the first block of the PDF body, before the result table. Add a `reports/tests.py` case: a stubbed pending Locale has the note in the rendered HTML before the table, and en does not.
- `i18n/ADD_A_LOCALE.md` (new, ≤ 1 page) -- the maintainer checklist, reused by Epic 19:
  1. Add a registry entry with every field, `published: false`, `review: pending`.
  2. Add `i18n/terms/<code>.json`.
  3. Add the `messages.ts` and `public-pages.ts` trees.
  4. Add `locale/<code>/LC_MESSAGES/django.po` (+ `compilemessages`).
  5. Check the email and PDF templates and the fonts (`python -m i18n.glyphs`).
  6. Run `npm run i18n:write`.
  7. Flip to `published: true`.
  8. The Beta label stays until `review: reviewed`.
- `_bmad-output/implementation-artifacts/deferred-work.md` -- add an 18.1 section:
  - native review of the `notice.locale_beta` ar/fr drafts;
  - per-string `lang="en"` marking for server-side fallback text (PDF/email have no per-string lang plumbing);
  - native wording of the `basis.beta` pill per Locale.

**Acceptance Criteria:**
- Given the real registry, when the Interview-to-results journey, footer and PDF render in ar, en or fr, then no Locale Beta pill or note appears (existing e2e and unit tests stay green).
- Given the fixture registry with `qaa` published and pending, when the pipeline test runs, then publishing, the Beta label, the switcher entry (own name, lang, dir), hreflang (every published Locale plus x-default), the sitemap, and the missing-key failure each behave as in the matrix. With `qaa` unpublished, it is absent from all of them.
- Given any indexed public page in a published Locale, when its metadata is built, then it has a localized title, description and OG text, a self canonical, hreflang for every published Locale plus x-default, and the sitemap lists it once per published Locale with the same alternates.

## Spec Change Log

## Review Triage Log

### 2026-12-20 — Review pass
- layers: all five in one combined read-only codex call (tier deep, diff 158 kB); cross-story-contract: "No contract shape changed".
- verdicts: 49 findings — high 0, medium 13, low 33, false 2, maybe-false 1
- findings:
  - (blind-hunter)
  - `[false]` `[reject]` `i18n.term` returns fallback text without an emptiness check. — `parse_catalog` rejects empty text on load, so a loaded fallback catalog can't hold empty text.
  - `[low]` `[reject]` `LocaleBeta` renders nothing or an empty pill when the Locale's catalog lacks the strings. — `requiredKeys` requires `notice.locale_beta` and `basis.beta` for every published Locale, so this can't ship. A fallback branch would add complexity for a state CI blocks.
  - `[low]` `[reject]` A null-text `locale_beta` notice is treated differently across result states. — `notice_text('locale_beta', …)` always returns catalog text, so the server never sends null for this code.
  - `[false]` `[reject]` The PDF shows a served `locale_beta` without checking the registry. — The server selects the notice from the same registry (`presentation/notices.py`, `review == 'pending'`), so the PDF and the web agree by construction.
  - `[medium]` `[patch]` `openGraphLocale` throws RangeError for Babel ids with `_` (`ur_PK`). — Group A: `_` is normalised to `-` before `Intl.Locale`.
  - `[low]` `[patch]` `openGraphLocale` yields `xx_undefined` when `maximize()` has no region. — Group A: it returns the bare language when there is no region.
  - `[low]` `[patch]` OG `alternateLocale` can repeat values and include the page's own locale. — Deduplicated, with the primary dropped. Pipeline assertion updated.
  - `[low]` `[reject]` `publicUrls` casts fixture codes to the production `Locale` type. — Type-only. Only tests pass non-production codes, and widening the type ripples into the sitemap types for no runtime gain.
  - `[medium]` `[patch]` The switcher component rebuilds ownName/lang/dir instead of using the fixture-tested `switcherEntries` mapping. — Group B: one mapping for both branches; site-nav renders the entry fields.
  - `[low]` `[patch]` The footer test asserts no Beta for every published Locale, which breaks once a pending Locale is published. — Now asserts `hasBeta === (review === "pending")`.
  - `[low]` `[patch]` The switcher and SEO tests hard-code the three Locales and Arabic-only RTL. — Group C: expectations derive from `locales`/`localeConfig`.
  - `[low]` `[patch]` The pipeline test never renders the fixture through the real switcher or Beta component. — Group B.
  - `[low]` `[defer]` The RTL fixture `qab` carries prefixed English text, not RTL script. — Group D: `validateCatalogs` rejects Arabic script outside `ar` (existing rule, already logged for Story 18.2).
  - `[medium]` `[patch]` Checklist order: the glyph check runs while the Locale is unpublished, so it checks nothing. — Group E: reordered so publishing, the web trees and the glyph check happen together.
  - `[low]` `[patch]` The share-preview test lost its null-text `locale_beta` case. — Restored under the pending stub.
  - (edge-case-hunter)
  - `[low]` `[reject]` A blank catalog entry raises ContractError before the fallback runs. — This is a loud failure on malformed data that the validator already blocks at release, which is correct behavior.
  - `[medium]` `[patch]` Underscore Babel id makes `Intl.Locale` throw. — Group A.
  - `[low]` `[patch]` No region gives `_undefined`. — Group A.
  - `[low]` `[patch]` OG alternates are not deduplicated. — See the dedupe patch above.
  - `[low]` `[reject]` A null-text Beta notice is dropped on the refused and choose screens. — The server never sends null for `locale_beta`.
  - `[low]` `[reject]` A null-text Beta notice is dropped from the PDF. — Same as above.
  - `[low]` `[reject]` `LocaleBeta` has no English fallback for missing strings. — Required keys are blocked by CI.
  - `[low]` `[patch]` The footer test fails once a pending Locale is published. — See the footer-test patch above.
  - `[low]` `[patch]` The switcher test assumes three Locales. — Group C.
  - `[low]` `[patch]` The null-text share-preview test was deleted. — Restored.
  - `[low]` `[patch]` The pipeline test does not render the fixture. — Group B.
  - `[low]` `[defer]` `qab` has no RTL-script text. — Group D.
  - `[low]` `[reject]` The report test appends the notice by hand rather than through selection. — Selection is covered in `presentation/tests/test_present.py` (pending stub). The report test isolates rendering, and an extracted-PDF test is now added.
  - `[low]` `[patch]` The pipeline test does not call `sitemap()`. — Group F: `seo.test.ts` now asserts each `sitemap()` entry's full alternates mapping.
  - (verification-gap)
  - `[low]` `[reject]` The empty-translation test mocks past the strict parser. — The parser's rejection is the intended release gate. The fallback is still exercised for absent keys.
  - `[medium]` `[patch]` Fixture data never reaches the production switcher and Beta component. — Group B.
  - `[low]` `[patch]` No available envelope carrying `locale_beta` goes through `parsePreview`. — Added a raw-fixture → `parsePreview` → render case.
  - `[medium]` `[patch]` No extracted-PDF-text test for the Locale Beta note. — Added a WeasyPrint/pdftotext test with the existing skip guards.
  - `[low]` `[patch]` The sitemap x-default destination is not asserted. — Group F.
  - `[low]` `[defer]` Country notices read the catalog directly and bypass the term fallback. — The direct read in `presentation/notices.py:_country_notice` already existed. `requiredKeys` requires every `preset.<id>.notice` for published Locales.
  - `[medium]` `[patch]` `fr_CA`/`ur_PK` pass validation, then crash metadata. — Group A.
  - `[medium]` `[defer]` English fallback text is tagged with the requested Locale's `lang` (`presentation/present.py:188`). — Group G: per-string `lang="en"` for server fallback is deferred by the spec. It can't occur for published Locales, whose keys are complete.
  - `[low]` `[patch]` `copy-review.json` lists `catalog:notice.locale_beta` as not-built. — Updated to a built, pending entry.
  - `[medium]` `[patch]` Following the checklist, web trees for an unpublished code fail typecheck. — Group E.
  - `[medium]` `[patch]` `i18n.glyphs` excludes unpublished Locales, so checklist step 5 is a no-op. — Group E.
  - (intent-alignment)
  - `[low]` `[patch]` Several tests keep explicit three-language expectations. — Group C.
  - `[low]` `[patch]` The end-to-end fixture proof is helper-level. — Group B.
  - `[low]` `[reject]` The Beta journey is exercised with a mutated `en` config instead of the fixture Locales. — The generated module is a build artifact, so a fixture can't enter it without a separate build. The `en` stub drives the same component code.
  - `[low]` `[defer]` The RTL fixture is not own-script. — Group D.
  - `[low]` `[patch]` `web/scripts/check-export.mjs` keeps its own `{ar,en,fr}` list. — Now derived from the published registry entries.
  - `[maybe-false]` `[defer]` Epic 12 public pages other than landing/about/terms/privacy are not indexed. — It is unclear whether Epic 12 deliberately left contact and support noindex. Settled by the owner confirming the indexable set (if true: medium).
  - `[medium]` `[defer]` Runtime fallback is not marked `lang="en"` on server surfaces. — Group G.
  - `[medium]` `[patch]` The pending-Locale PDF text is not extracted in tests. — See the PDF test patch above.
  - `[medium]` `[patch]` The checklist sequence operates while the Locale is unpublished. — Group E.

### 2026-12-20 — Review pass (follow-up)
- layers: all five in one combined read-only codex call (tier deep, diff 186 kB); cross-story-contract: "No contract shape changed".
- verdicts: 44 findings — high 3, medium 5, low 34, false 1, maybe-false 1
- findings:
  - (blind-hunter)
  - `[high]` `[patch]` `check-export.mjs` now reads the registry, but the Docker web stage never copies it. — Group A: `COPY i18n/locales.json /i18n/locales.json` added to the web stage, plus `mawareeth/tests.py` `test_dockerfile_copies_the_registry_for_the_export_check`.
  - `[low]` `[patch]` `seo.test.ts` still asserts the exact `ar,en,fr,x-default` key list. — Now derived from `locales`.
  - `[false]` `[reject]` `i18n/tests.py:105` asserts exactly three published codes. — It asserts the production registry's content, which is meant to change in the same commit that publishes a Locale.
  - `[low]` `[reject]` The export-locales test checks the checker's source spelling. — CI executes the checker on the real export (`django.yml:426`), and a fixture-export harness would be new tooling.
  - `[low]` `[reject]` The `[a-z-]+` code regex in `mawareeth/tests.py:864` excludes region and script subtags. — This line already existed, and every registered and planned code is a bare language.
  - `[low]` `[patch]` carried — The pipeline test never renders the fixture through the real switcher or Beta component (first pass, group B: the component now uses the tested mapping).
  - `[low]` `[reject]` The pipeline publishes both fixtures together. — Each fixture's inclusion is asserted by code, and coupling would need deliberate code that no path suggests.
  - `[low]` `[patch]` The `tlh` OG case only asserts the result lacks `undefined`. — Now asserts `"tlh"` exactly.
  - `[medium]` `[patch]` An `Intl`-incompatible `babel_locale` passes validation and then breaks metadata generation. — Group B: `validateRegistry` rejects it with `field babel_locale must be a locale identifier`. `fr_CA.UTF-8` added to the pipeline cases.
  - `[low]` `[patch]` The language list does not wrap on narrow screens. — `flex-wrap` added.
  - `[low]` `[patch]` site-nav keeps an unused `localeConfig` import. — Removed.
  - `[low]` `[patch]` The civil-law doc comment sat above the new helper in `notices.ts`. — Each function has its own comment again.
  - `[low]` `[reject]` The PDF text test flattens pages. — The template puts the block in the first body block before the first table, and page-split extraction is extra harness for a layout no change suggests.
  - `[low]` `[patch]` Checklist rollback reverses only `published`. — Now also removes the web trees and `llms.txt` links, then regenerates.
  - `[low]` `[patch]` The checklist runs the Python glyph check from `web/`. — Commands now run from the repo root.
  - `[low]` `[reject]` carried — Null-text Beta notice on the refused and choose screens (first pass: the server never sends null for `locale_beta`).
  - (edge-case-hunter)
  - `[medium]` `[patch]` `fr_CA.UTF-8` reaches `Intl.Locale`. — Group B.
  - `[low]` `[defer]` A published regional tag (`en-CA`) resolves to its reviewed base Locale and loses `locale_beta`. — `resolve_locale` already strips subtags, and no regional Locale is planned (Epic 18/19 codes are bare languages).
  - `[low]` `[patch]` The language list overflows. — `flex-wrap`.
  - `[low]` `[reject]` The export test regex rejects uppercase or numeric subtags. — Same as above: the line already existed and no such code exists.
  - `[low]` `[reject]` The export check accepts stale unpublished directories. — The release image and CI build a fresh `out/`.
  - `[low]` `[patch]` Checklist rollback leaves the generated module out of step. — See the rollback fix above.
  - `[low]` `[patch]` Unused import. — Removed.
  - `[low]` `[reject]` The export test lost its executed code-set check. — CI runs the checker itself on the built export.
  - `[low]` `[patch]` carried — The pipeline does not render the fixture (first pass, group B).
  - (verification-gap)
  - `[low]` `[reject]` `check-export.mjs` is not executed against controlled fixtures. — CI and the image build execute it on the real export. A fixture harness is new tooling beyond the change.
  - `[low]` `[reject]` carried — The Beta component is exercised with a mutated `en` config, not fixture text (first pass: the generated module is a build artifact).
  - `[low]` `[defer]` The switcher's 44px target is checked by class, not measured. — Needs a Playwright bounding-box assertion; recorded as deferred.
  - `[low]` `[reject]` The PDF test does not pin the note to page one. — Same as the page-flattening row above.
  - `[low]` `[patch]` Country Beta and Locale Beta are never asserted together. — `test_present.py` now shows both notices, each with its own text, under the default enabled set.
  - `[high]` `[patch]` The release image build breaks: the registry is missing in the Docker web stage. — Group A.
  - `[medium]` `[patch]` Babel and Open Graph validation disagree. — Group B.
  - `[low]` `[defer]` Published regional tags lose their review state. — Same as the regional-tag row above.
  - `[low]` `[patch]` Lists still maintained by hand: the three-language test expectations and `web/public/llms.txt`. — `seo.test.ts` is now derived, and the checklist names `llms.txt` in the publish step. `landing.test.tsx:31-36` asserts the real published set.
  - `[low]` `[patch]` The Python required-key mirror omits `notice.locale_beta`. — Added to `i18n/tests.py`.
  - (intent-alignment)
  - `[high]` `[patch]` Registry-only publication: the Docker registry dependency and hand-kept test and `llms.txt` lists. — Group A, plus the derived-test and checklist patches.
  - `[medium]` `[patch]` A non-empty Babel id passes validation, then fails. — Group B.
  - `[low]` `[defer]` Locale Beta needs a served notice. Country failures with `presented: null` and shared or received refusal views show only the footer Beta. — The footer label is always present on those pages, so the warning is still visible.
  - `[low]` `[defer]` The switcher's measured size and layout are unverified. — Same as the 44px row above.
  - `[low]` `[reject]` The fixture URL space is not built. — `generateStaticParams` maps the generated `locales`, which `generateModule`'s fixture test shows excludes unpublished codes.
  - `[maybe-false]` `[defer]` carried — Indexable set beyond landing/about/terms/privacy (first pass, owner to confirm).
  - `[low]` `[patch]` carried — The end-to-end fixture proof is helper-level (first pass, group B).
  - `[medium]` `[defer]` carried — English fallback is not marked `lang="en"` (first pass, group G).
  - `[low]` `[patch]` The checklist misses rollback, working directory and the other publication files. — See the checklist patches above.

## Design Notes

The Locale Beta label is shown only when `review === "pending"`. The decision lives in one place per runtime: `presentation/notices.py` on the server and `LocaleBeta` on the web, both reading the registry. The web footer cannot see a presented result, so it reads `localeConfig`. Results surfaces use the server notice text, so screen and PDF match.

For this story, the web fallback for a missing message key is the type system plus the validator. `messages.ts` is `Record<Locale, Messages>`, and the validator rejects missing or empty leaves for every published Locale, so a missing web string cannot ship. Server text falls back to English through `i18n.term` and gettext. Per-string `lang="en"` marking there is deferred (see the deferred-work task).

## Verification

**Commands:**
- `cd web && npm run i18n` -- expected: `i18n ok: ar, en, fr`
- `cd web && npm run typecheck` -- expected: exit 0
- `cd web && npm run lint` -- expected: exit 0
- `cd web && node --import ./src/test/loader.mjs --test "src/**/*.test.{ts,tsx}"` -- expected: all pass (node reads `[locale]` in a path as a character class, so name the files by `**` glob)
- `uv run python manage.py test presentation i18n reports mawareeth --noinput --keepdb --parallel 2 --exclude-tag slow` -- expected: OK
- `uv run python -m i18n.glyphs` -- expected: exit 0 where the Noto fonts are installed (CI `django.yml`); locally it exits 1 with "font family ... is not installed" for every Locale, which is the machine, not the change

## Auto Run Result

Status: done

**Summary.** A Locale is published from `i18n/locales.json` alone:
- **Beta label (FR-29).** It is shown for Locales whose registry review is `pending`. Owner decision 2026-12-20: ar, en and fr are `reviewed`, so they show nothing new.
  - The note text is the new catalog term `notice.locale_beta`, with `basis.beta` as the pill.
  - It shows in the footer, Full results (available, choose-school and refused), the Share preview, the summary sheet and the start of the draft PDF, and has no hide control.
- **Language switcher.** Each item carries its own lang and dir, is at least 44px high (`min-h-11`), and comes from one registry mapping.
- **Indexed pages.** Every indexed page has x-default. Open Graph locales derive from the registry's Babel locale.
- **Registry gates.** The registry validator rejects Babel ids that `Intl` can't parse. `check-export.mjs` derives its Locale list from the registry, and the Docker web stage now copies the registry.
- **Fixture registry.** A test-only registry (`qaa` Latin LTR, `qab` RTL) proves the pipeline.
- **Server fallback.** `i18n.term` falls back to English for an absent key.
- **Checklist.** `i18n/ADD_A_LOCALE.md` is the maintainer checklist for Epic 19.

**Files changed.**
- Registry and catalogs: `i18n/terms/{ar,en,fr}.json` (new `notice.locale_beta`), `i18n/__init__.py` (term fallback), `i18n/copy-review.json` plus the regenerated `_bmad-output/implementation-artifacts/epic-12-copy-review-checklist.md`, `i18n/ADD_A_LOCALE.md` (new).
- Server: `presentation/notices.py` (`locale_beta` enabled, with text), `reports/report.py` and `reports/templates/reports/draft.html` (Beta block before the table).
- Web components: `web/src/app/[locale]/locale-beta.tsx` (new), `site-footer.tsx`, `site-nav.tsx`, `results/results-view.tsx`, `interview/share-preview.tsx`.
- Web helpers: `web/src/interview/notices.ts` and `results.ts` (served Locale Beta on refused and unavailable states), `web/src/seo/site.ts` (registry-parameterised, x-default everywhere, OG from Babel), `web/src/i18n/switcher.ts` (new), `web/src/i18n/validate.ts` (required key, Babel id check), `web/src/i18n/catalog.generated.ts` (regenerated).
- Build: `web/scripts/check-export.mjs` (list from the registry), `Dockerfile` (copies the registry).
- Fixtures: `web/src/i18n/fixtures/` (new test registry and catalogs).
- Tests: `web/src/i18n/pipeline.test.ts` (new); `i18n/tests.py`, `presentation/tests/test_present.py`, `reports/tests.py`, `mawareeth/tests.py`, `web/src/seo/seo.test.ts`, `landing.test.tsx`, `auth-form.test.tsx`, `results-view.test.tsx`, `share-preview.test.tsx`, `validate.test.ts`.
- Records: `_bmad-output/implementation-artifacts/deferred-work.md` (18.1 section).

**Review findings.**
- **First pass:** 49 findings (medium 13, low 33, false 2, maybe-false 1). Patched: 4 medium entries (OG/Intl crash, switcher mapping, checklist order, PDF-text test) plus the low ones. Deferred: 4. Rejected: 14, each with its reason in the triage log.
- **Follow-up pass:** run in the loop per Epic 17 retro item 92. 44 findings (high 3, medium 5, low 34, false 1, maybe-false 1).
  - Patched: 1 high entry (registry missing from the Docker web stage), 1 medium entry (Intl-incompatible Babel id passed validation), and the low ones.
  - Deferred: 3 new.
  - Rejected: 12, each with its reason in the triage log.
- The cross-story contract layer found no contract shape change in either pass.

**Follow-up review recommendation: false.**
- On this follow-up pass, the one patched high is a one-line `COPY` in the Docker web stage. The path is confirmed by reading (`/web/scripts/../../i18n/locales.json` = `/i18n/locales.json`; `.dockerignore` does not exclude `i18n/`), and a `mawareeth/tests.py` guard test now fails if it is removed.
- The remaining risk is that the image build itself was not run locally (Docker daemon not running). A third review pass would not settle that. CI's image-build job does.
- Patched counts on the follow-up pass: high 1, medium 1, low 13.

**Verification.**
- `cd web && npm run i18n` → `i18n ok: ar, en, fr`.
- `npm run typecheck` → 0, and `npm run lint` → 0.
- `node --import ./src/test/loader.mjs --test "src/**/*.test.{ts,tsx}"` → 1156/1156 pass.
- `uv run python manage.py test presentation i18n reports mawareeth --noinput --keepdb --parallel 2 --exclude-tag slow` → 326 tests OK (8 skipped). The skips include the new extracted-PDF-text test: WeasyPrint native libraries are missing locally, and CI has them.
- `uv run python -m i18n.glyphs` → exit 1 locally only because the Noto fonts are not installed (it fails the same way on the baseline). CI installs `fonts-noto-core`.
- Not run locally: `check-export.mjs` (needs a full export build) and the Docker image build. Both run in CI.

**Residual risks.**
- The Docker image build and the extracted-PDF-text test are unverified locally (see above).
- Per-string `lang="en"` on server-side English fallback is deferred.
- The RTL fixture uses Latin text, because the validator forbids Arabic script outside `ar`. Story 18.2 (Urdu) must lift that rule.
- Whether contact and support should be indexed needs owner confirmation.
