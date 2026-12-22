---
title: 'Use Mawareeth in Urdu, right-to-left'
type: 'feature'
created: '2026-12-20'
status: 'done'
baseline_revision: '838e48be30ae5453cf51377bf6fa52345b851154'
review_loop_iteration: 0
followup_review_recommended: true
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-18-context.md'
  - '{project-root}/i18n/ADD_A_LOCALE.md'
warnings: ['oversized']
deferred:
  - summary: >-
      Interview add buttons and heir rows show the translated relationship without its Arabic term, in every Locale.
    evidence: |-
      web/src/app/[locale]/interview/add-relatives.tsx and heir-list.tsx render only the translated label. The epic AC for 18.2 names the Share preview, Full results, proof and PDF, which do show it; UJ-4 step 2 ("He enters the family; relationship names show in Urdu with the Arabic term beside them") reads wider. This predates 18.2 and applies to ar/en/fr too.
    location: >-
      web/src/app/[locale]/interview/add-relatives.tsx:141
    severity: medium
  - summary: >-
      The PDF proof summary names relationships without the Arabic term, in every Locale.
    evidence: |-
      reports/report.py:93-99 and draft.html:58-60 use the localized proof strings; 18.2 added the Arabic term to the shares table only.
    location: >-
      reports/templates/reports/draft.html:58
    severity: low
  - summary: >-
      The draft PDF watermark is the literal English word DRAFT in every Locale.
    evidence: |-
      reports/templates/reports/draft.html:20 `<div class="watermark" dir="ltr">DRAFT</div>`; this predates 18.2.
    location: >-
      reports/templates/reports/draft.html:20
    severity: low
---

<intent-contract>

## Intent

**Problem:** Bilal reads Urdu more comfortably than English or Arabic, but Mawareeth has no Urdu. The 18.1 pipeline can publish a Locale from the registry. Nothing exists yet for Urdu: no Urdu registry entry, catalog, web text or server text, and the validator rejects Arabic script in any catalog except `ar`.

**Approach:** Follow `i18n/ADD_A_LOCALE.md` to add and publish `ur` (RTL, Beta) in one change:
- Write AI-drafted Urdu for every term, web message, public page, `.po` msgid, email and PDF label, using the owner-confirmed fiqh terms.
- Make the Arabic-script check depend on direction.
- Add Urdu typography: Naskh face, `body-ur` line height 1.7, card text at least 0.9rem.
- Prove it with server tests, an Urdu PDF test, an automated UJ-4 browser journey and axe checks in Urdu RTL.

## Boundaries & Constraints

**Always:**
- Owner decisions:
  - 2026-11-16: Naskh only, no Nastaliq anywhere (no "Noto Nastaliq Urdu" or "Jameel Noori" in any stack). Latin digits (`numbering_system: "latn"`, CLDR `ur` default). A `body-ur` line height of 1.7.
  - 2026-12-20: the Urdu fiqh terms are confirmed as proposed in `_bmad-output/implementation-artifacts/bmad-build-auto-result-18-2-use-mawareeth-in-urdu-right-to-left.md` (table under "Q1"). Publish `ur` with `review: "pending"`.
- Use those confirmed terms verbatim for `relationship.*`, `bequest.label`, the radd terms, `school.<id>` names and the all-four-Schools agreement line ("چاروں سنی مسالک میں ایک ہی نتیجہ"). Write every other term so that it uses them consistently: proof steps, table columns and descriptions that name a relationship, radd, the Obligatory bequest or a School use the same word.
- Registry entry `ur`: `direction: "rtl"`, `babel_locale: "ur"`, `numbering_system: "latn"`, `own_name: "اردو"`, `pdf_font_stack: ["Noto Naskh Arabic", "Noto Sans"]`, `default_currency: "PKR"`, `published: true`, `review: "pending"`.
- Every `ur` term has `review: "pending"`. Placeholders are identical to the `en` term. The `.po` keeps every msgid's placeholders and plural forms (`Plural-Forms: nplurals=2; plural=(n != 1);`).
- Direction comes only from the registry. The RTL list is the registry's `rtl` entries (ar and ur). Never add an `ur` literal to direction logic.
- Urdu in the web and the PDF shows the same digits (Latin), the same currency (PKR) and the same date text, because both read the server's registry-driven formatting.

**Never:**
- Do not change existing ar, en or fr text. Do not mark any Locale or term `reviewed`, and do not record an owner or native review in `i18n/copy-review.json`.
- Do not add a registry field, a review state or a web font (`@font-face`). No Nastaliq face.
- Do not change the presented-result contract shape.
- Never weaken a test or an existing translation to make a check pass.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Switch to Urdu | Any page, the user picks اردو in the nav | Goes to `/ur/...`; `<html lang="ur" dir="rtl">`; layout mirrors through logical properties | — |
| Relationship label | Urdu Case with a son | "بیٹا (ابن)": the Urdu term, then the Arabic in `bdi lang="ar" dir="rtl"`. Names in `bdi dir="auto"`, fractions `dir="ltr"`, amounts isolated | — |
| Schools agree | UJ-4 family in Urdu, Compare basis, all four Sunni Schools agree | The agreement line in Urdu, no "Calculated under…" line, the `notice.civil_law` notice in Urdu, the Beta pill and note | — |
| Draft PDF | Same family, Urdu | `lang="ur" dir="rtl"`, Naskh font stack, Beta note as text before the result table, Urdu relationship + Arabic term, Latin digits, PKR when an amount is given | — |
| Urdu catalog script | `ur` term text in Arabic script | Validator accepts it (the Locale is `rtl` in the registry) | — |
| Arabic script in an LTR catalog | Arabic script in an `en`/`fr`/LTR fixture term | Validator still rejects it, naming the file, Locale and key | CI blocks |
| Missing Urdu key | A `ur` key missing or empty in terms, messages, public pages or `.po` | `npm run i18n` names the file, Locale and key and exits 1 | Publishing is blocked |
| Server fallback relationship label | A `relationship.*` term absent from a Locale's catalog at runtime | The presented `translated.text` is the English text and its `lang` is `en`, not the requested Locale | — |
| 200% text-only zoom | Urdu tree and results cards with root font size at 200% | Cards grow; no text is clipped (no element in a card has scrollHeight > clientHeight with hidden overflow) | — |

</intent-contract>

## Code Map

- `i18n/locales.json` -- the registry; add `ur` after `fr`. `i18n/__init__.py` (`published_codes`, `locale_config`, `term`, `django_languages`) derives everything. Django's default `LANGUAGES_BIDI` already includes `ur`.
- `i18n/ADD_A_LOCALE.md` -- the checklist this story follows step by step. Step 4 lists everything that must land in the same change as `published: true`.
- `i18n/terms/en.json` (1,057 lines) -- source for `i18n/terms/ur.json`: same keys, same placeholders. `i18n/terms/ar.json` gives the Arabic terms shown beside the translation.
- `web/src/i18n/validate.ts:27,195` -- `ARABIC_SCRIPT` and the "Arabic script in a non-Arabic catalog" rule in `validateCatalogs(catalogs, registry, codes)`. `registry` is in scope, so make the rule depend on the Locale's `direction`. Tests: `web/src/i18n/validate.test.ts`. Fixture `web/src/i18n/fixtures/terms/qab.json` carries Latin text only because of this rule (deferred-work.md:1110); it may stay as it is.
- `web/src/i18n/messages.ts:467` -- `messages: Record<Locale, Messages>`, trees `ar` (468), `en` (913), `fr` (1359). Add `ur`. Relationship, School and reason labels come from the catalog through `term()` (line 26), so do not duplicate them.
- `web/src/i18n/public-pages.ts:31` -- `publicText: Record<Locale, PublicPageText>`. Add `ur` (landing, FAQ, about, terms, privacy, contact, support, and SEO title, description and OG text).
- `web/public/llms.txt` -- add the `ur` Locale and its page links (`web/src/seo/seo.test.ts` checks every published URL appears).
- `web/src/i18n/catalog.generated.ts`, `_bmad-output/implementation-artifacts/epic-12-copy-review-checklist.md` -- generated by `cd web && npm run i18n:write`; never hand-edit.
- `locale/fr/LC_MESSAGES/django.po` (452 msgids) -- source shape for `locale/ur/LC_MESSAGES/django.po`. Commit the compiled `django.mo`, as for ar/en/fr. This covers emails (`api/invites.py`, `support/outbox.py`, `api/templates/api/password_reset_email.txt`) and server messages.
- `web/src/app/[locale]/globals.css:96-110` -- `body` and `[dir="rtl"] body` font stacks. The `[ASSUMPTION]` comment about Urdu is now settled and must be replaced. Lines 49-54 hold `--text-node-name: 0.84rem`, `--text-node-meta: 0.72rem` and `--text-badge: 0.68rem` inside the Tailwind `@theme` block. Check whether it is `@theme inline`: if so, the values are inlined into utilities, so a `:lang(ur)` variable override has no effect. Use selectors that win in Urdu (for example `html[lang="ur"] .text-node-meta { font-size: … }`) or another mechanism that measurably works. Test: `web/src/app/[locale]/tokens.test.ts` (asserts no `@font-face`).
- `web/src/app/[locale]/layout.tsx:55` -- `<html lang={locale} dir={directionOf(locale)}>`. `directionOf` (`web/src/i18n/messages.ts:12`) reads the registry; no change.
- `web/src/app/[locale]/interview/relationship-text.tsx` -- already renders "{translated} ({Arabic})" with `bdi`. `presentation/present.py:186-191` builds `translated`/`original` for the presented result. `translated.lang` is always `fmt.locale`, even when `i18n.term` fell back to English.
- `presentation/notices.py` -- `civil_law` applies to School/Compare bases; `locale_beta` applies when the registry review is `pending`. Both already work for `ur` once it is registered. No change expected.
- `presentation/formatting.py` -- Babel formatting with the registry numbering system. `ur` gives `Rs1,234,567.50` and `20 دسمبر، 2026` with Latin digits.
- `reports/report.py:150-155` and `reports/templates/reports/draft.html` -- the PDF context takes `direction` and the font stack from the registry. Tests: `reports/tests.py` (line ~462 checks the font stack per Locale).
- `i18n/glyphs.py:122` -- glyph check over published codes (Noto Naskh Arabic covers the Urdu letters ٹ ڈ ڑ ں ھ ہ ی ے). Locally it exits 1 because the fonts are not installed; CI (`django.yml`) installs them.
- `api/tests.py:1485` `test_presented_fixtures_are_the_bridge_output` and `api/contracts/preview-presented-fixtures.json` -- the pattern for a generated presented fixture with a drift test. The e2e journeys load fixtures through `web/e2e/api.ts` and `web/e2e/family.ts`.
- `web/e2e/french-journey.spec.ts` -- the model for a per-Locale journey on the stubbed API (`isFrench`, `noEmptyOrRawText`, add/edit/preview helpers). `web/e2e/accessibility.spec.ts` loops `for (const locale of ["ar", "en", "fr"])` (lines 24, 57, 123, 134) and `["en", "ar"]`. `web/e2e/results.spec.ts:37,373` and `web/e2e/cases.spec.ts:27` are the axe helpers for Full results and account/cases pages.
- Python tests that enumerate the published Locales (`i18n/tests.py`, `mawareeth/tests.py`, `presentation/tests/test_locale_formatting.py`, `reports/tests.py`) -- update any test that asserts the published list is exactly ar/en/fr.

## Tasks & Acceptance

**Execution:**
- `web/src/i18n/validate.ts` -- allow Arabic script in a catalog whose registry entry has `direction: "rtl"`; keep rejecting it for every `ltr` Locale, with the same error text. Add tests in `validate.test.ts`: an RTL non-`ar` Locale with Arabic text passes, and an LTR Locale with Arabic text fails naming the key.
- `i18n/terms/ur.json` (new) -- every key in `en.json`, Urdu text, `review: "pending"`, identical placeholders, and the confirmed terms used verbatim (see Always).
- `locale/ur/LC_MESSAGES/django.po` (new) + `django.mo` -- every msgid in `fr/django.po` translated into Urdu, with header `Language: ur` and the Plural-Forms above. Then run `uv run python manage.py compilemessages -l ur`.
- `i18n/locales.json` -- add the `ur` entry exactly as in Always.
- `web/src/i18n/messages.ts` and `web/src/i18n/public-pages.ts` -- add complete `ur` trees, with nothing missing or empty.
- `web/public/llms.txt` -- add the Urdu Locale and its page URLs. Then run `cd web && npm run i18n:write`.
- `web/src/app/[locale]/globals.css` -- in Urdu:
  - body font stack `"Noto Naskh Arabic", "Segoe UI", Tahoma, "Geeza Pro", system-ui, sans-serif` (Naskh first, no Nastaliq).
  - a `body-ur` line-height token of 1.7 applied to the Urdu body.
  - node-name, node-meta and badge text at least 0.9rem.
  - Replace the old `[ASSUMPTION]` comment with the owner decision.

  Keep ar exactly as it is. Extend `tokens.test.ts` to assert the Urdu stack, the 1.7 token, the 0.9rem minimums and the absence of "Nastaliq".
- `i18n/__init__.py`, `presentation/present.py` -- when the relationship term falls back to the fallback Locale, the presented `translated.lang` is that fallback Locale (`en`). Expose this through a small helper next to `term` that returns the text and the Locale it came from. Test it in `presentation/tests/test_present.py` with a patched catalog.
- `api/contracts/preview-presented-fixtures.ur.json` (new) + `api/tests.py` -- for the fixture "Agree: wife, son and daughter in every school" and one choose-school fixture, store the presented result the bridge makes under `translation.override('ur')`. Add a drift test in the style of `test_presented_fixtures_are_the_bridge_output`. Also add a Django test asserting the Urdu presented result has the Urdu agreement line, no "Calculated under" basis line, the `civil_law` and `locale_beta` notices, Urdu relationship text with the Arabic original, and Latin digits.
- `reports/tests.py` -- render the draft PDF HTML for the UJ-4 family (the Agree fixture, Compare basis, an estate amount) in `ur`. Assert:
  - `lang="ur"`, `dir="rtl"` and a Naskh-first font family;
  - the Beta pill and `notice.locale_beta` text appear before the result table;
  - Urdu relationship text with the Arabic term, the agreement line, the civil-law notice, Latin digits and the PKR amount.

  Also generate the PDF bytes once (this proves it is downloadable).
- `web/e2e/urdu-journey.spec.ts` (new) -- UJ-4 on the stubbed API, serving `preview-presented-fixtures.ur.json`:
  1. Start on `/en/`, pick اردو in the nav, and land on `/ur/` with `lang="ur"` and `dir="rtl"`.
  2. Add relatives; each button and row shows the Urdu term with the Arabic in `bdi[lang="ar"][dir="rtl"]`.
  3. Open the Share preview: Beta pill + note, agreement line, civil-law notice.
  4. Open Full results: the same, plus the footer Beta, and no "Calculated under" line.
  5. Press Download PDF: the PDF request is sent for Locale `ur` and succeeds (stubbed).
  6. Confirm no visible raw keys or empty controls (reuse `french-journey.spec.ts` helpers, moved to a shared module if needed).
  7. Set the root font size to 200%, then check that tree and results cards do not clip.
- `web/e2e/accessibility.spec.ts`, `web/e2e/results.spec.ts`, `web/e2e/cases.spec.ts` -- add `ur` to the axe loops that cover the Interview, tree canvas, Share preview, Full results and account/cases pages (wherever `ar` is covered for RTL). No serious or critical violations. Fix real violations rather than excluding rules.
- Python tests listed in the Code Map -- update the published-Locale expectations to include `ur`.
- `_bmad-output/implementation-artifacts/deferred-work.md` -- add a Story 18.2 section:
  - native review of all AI-drafted Urdu (terms, web, public pages, `.po`, emails, PDF);
  - owner confirmation of the fiqh terms recorded 2026-12-20 (not entered in `copy-review.json`);
  - Urdu `basis.beta` pill wording;
  - server-side `lang="en"` marking beyond relationship labels stays open (from 18.1).

**Acceptance Criteria:**
- Given the registry with `ur` published, when `npm run i18n` runs, then it prints `i18n ok` including `ur`. Removing any one `ur` key from terms, messages, public pages or `.po` makes it fail, naming the file, `ur` and the key.
- Given any page, when the user picks اردو in the switcher, then the page is `/ur/…` with `lang="ur" dir="rtl"`. The switcher lists اردو with `lang="ur" dir="rtl"`, and hreflang and the sitemap include `ur` for every indexed page.
- Given the UJ-4 family in Urdu, when the Share preview, Full results and the draft PDF are shown, then the relationship names, Beta label, agreement line and civil-law notice behave as in the matrix, and the PDF downloads.
- Given Urdu RTL, when axe runs on the Interview, tree, Share preview, Full results and account pages, then there are no serious or critical WCAG 2.1 AA violations.
- Given Urdu text on screen and in the PDF, when rendered, then the font stack is Naskh-first with no Nastaliq, digits are Latin, and the body line height is the `body-ur` 1.7 token.

## Spec Change Log

## Review Triage Log

### 2026-12-20 — Review pass
- layers: all five in one combined read-only codex call (tier deep, diff 342 kB); cross-story-contract: "No contract shape changed".
- verdicts: 54 findings — high 0, medium 24, low 22, false 8, maybe-false 0 (intent-alignment divergences and the contract layer's one result are logged as findings)
- findings:
  - blind-hunter
    - `[medium]` `[patch]` Malikiyya proof and refusal render "mother or grandmother" as والدہ یا دادی (paternal only) — wording widened to cover both grandmothers.
    - `[medium]` `[patch]` proof.blocked_by.* name nephews and cousins descriptively, not by the confirmed terms (breaks the Always rule) — aligned with the relationship.* terms.
    - `[low]` `[patch]` radd school-rule texts never name رد (radd_union "الجامعة/Calc Union" is not the radd term, so that part is rejected) — رد added to the two rule texts.
    - `[medium]` `[defer]` Interview add buttons and heir rows show no Arabic term — the same in ar/en/fr before this change; the epic AC names Share preview, Full results, proof and PDF; UJ-4 step 2 reads wider. Deferred as a cross-Locale FR-28 gap.
    - `[low]` `[patch]` PDF shares table drops the translated segment's lang/dir, so an English fallback renders as Urdu — segment wrapped in bdi with its lang/dir, with a test.
    - `[low]` `[reject]` Arabic original uses fallback-capable term() with lang ar — unchanged pre-existing line; the validator makes the ar catalog complete, so it cannot fall back in practice; the guard would add complexity.
    - `[low]` `[defer]` PDF proof summary shows relationship names without the Arabic term — pre-existing in every Locale.
    - `[medium]` `[patch]` Urdu relationship labels inside <small> render at about 0.8rem, below the 0.9rem minimum — Urdu small raised to 0.9rem, with a computed-size e2e check.
    - `[medium]` `[patch]` the PDF has no Urdu 1.7 line height (the AC covers screen and PDF) — html[lang="ur"] body line-height 1.7 added to draft.html.
    - `[low]` `[patch]` font synthesis not turned off — font-synthesis: none added to the Urdu web body and the PDF body.
    - `[low]` `[defer]` the PDF watermark is the literal English DRAFT — pre-existing in every Locale.
    - `[low]` `[reject]` the journey's added son leaves the stub's preview unchanged — test-shape nit; the preview and results tests check the served Urdu result; fixing needs new stubs.
    - `[low]` `[reject]` the browser fixture shows SAR while the report test uses implicit PKR — screen and PDF format the same server-presented money through one code path (presentation/present.py), so they cannot diverge; the fixture case is a legacy SAR case.
    - `[medium]` `[patch]` the Urdu Share-preview axe test serves the English presented fixture — openHeirsScreen serves the ur fixture for ur, and the Beta note is asserted before the scan.
    - `[medium]` `[patch]` the zoom test measures `before` after zooming and checks vertical overflow only — measured before zoom, growth asserted, horizontal overflow checked.
    - `[low]` `[patch]` Urdu axe coverage is narrower than the existing RTL loops in results.spec — ur added to the existing width/scheme loops.
    - `[false]` `[reject]` publishing without local glyph/PDF verification — CI (`django.yml`) runs the glyph check and the WeasyPrint tests on the same change; the checklist's step 5 is met by CI, as for 18.1.
  - edge-case-hunter
    - `[low]` `[reject]` present.py:191 Arabic original fallback — duplicate of the blind-hunter row above; rejected for the same reason.
    - `[low]` `[patch]` report.py:87 loses fallback lang/dir — same root cause as the PDF bdi patch.
    - `[low]` `[patch]` draft.html:31 fallback inherits Urdu lang — same root cause as the PDF bdi patch.
    - `[medium]` `[patch]` Malikiyya grandmother — same as above.
    - `[low]` `[reject]` stale three-heir preview — same as the blind-hunter row.
    - `[medium]` `[patch]` zoom: horizontal overflow and overlap escape — same as the zoom patch.
    - `[medium]` `[patch]` zoom: no card growth demonstrated — same as the zoom patch.
    - `[medium]` `[patch]` PDF test never awaits a download — page.waitForEvent("download") added.
    - `[low]` `[reject]` noEmptyOrRawText accepts a dangling aria-labelledby — the helper predates the change (moved from french-journey); unlikely, and the fix adds logic.
    - `[low]` `[reject]` the raw-key regex misses digits or embedded keys — pre-existing helper; no such key exists; rejected as a negligible nit.
    - `[medium]` `[defer]` add-relatives shows no Arabic — same as the blind-hunter defer.
    - `[medium]` `[patch]` PDF line height — same as above.
    - `[medium]` `[patch]` <small> below 0.9rem — same as above.
    - `[medium]` `[patch]` axe on the English preview — same as above.
    - `[low]` `[patch]` the narrow-width results axe loop excludes ur — same as the results.spec loop patch.
    - `[low]` `[reject]` the PDF bytes test does not prove the endpoint — the download endpoint is covered by the existing reports view tests for every Locale; the new e2e awaits the download.
  - verification-gap
    - `[medium]` `[patch]` report test cannot detect swapped Arabic terms per row — the test now parses each relationship cell.
    - `[low]` `[patch]` fallback metadata is verified only at the producer — the report test with a patched catalog asserts lang="en".
    - `[medium]` `[patch]` Urdu axe runs on the English preview — same as above.
    - `[medium]` `[patch]` the journey cannot detect a preview request that asks for the wrong Locale — the journey asserts the request's Locale header is ur.
    - `[low]` `[reject]` currency parity uses different cases — same code path, as in the blind-hunter row.
    - `[medium]` `[patch]` no rendered-PDF text check for Urdu, and no awaited download — Urdu PDF extraction test (CI) and download event added.
    - `[medium]` `[patch]` typography checks do not prove the rendered minimum or growth — covered by the <small> and zoom patches.
    - `[low]` `[patch]` the validator test cannot tell direction from an allowlist — synthetic qab toggled rtl/ltr.
    - `[low]` `[patch]` (other) PDF fallback metadata loss — duplicate of the PDF bdi patch.
    - `[medium]` `[patch]` (other) <small> 80% preflight — duplicate of the <small> patch.
    - `[false]` `[reject]` (other) validator OK, 201 keys, 452 msgids — informational; no defect claimed.
  - intent-alignment
    - `[false]` `[reject]` the whole five-language epic versus one Locale — the invocation resolves to one story per run (step-01); 18.3–18.5 are separate backlog stories.
    - `[medium]` `[defer]` relationship Arabic during family entry — same as the add-relatives defer.
    - `[medium]` `[patch]` vocabulary drift in proof phrases — same as the grandmother and blocked_by patches.
    - `[false]` `[reject]` separate tests instead of one continuous journey — urdu-journey.spec runs the steps in order on one file with shared fixtures; each step's surface is asserted.
    - `[false]` `[reject]` SAR versus PKR across the journey — same code path; see above.
    - `[medium]` `[patch]` typography proven by declarations — covered by the computed-size and zoom patches; the PDF line height is added.
    - `[false]` `[reject]` publication gates unverified — CI gates; see above.
    - `[low]` `[patch]` thinner Urdu axe coverage — same as the results.spec loop patch.
    - `[false]` `[reject]` fallback lang corrected only for relationships — by design; the validator makes every ur key mandatory, so no other runtime fallback ships; the wider server lang plumbing is already deferred from 18.1.
  - cross-story-contract
    - `[false]` `[reject]` No contract shape changed.

## Design Notes

The translation volume is large: about 1,000 term lines, 900 message lines, 370 public-page lines and 450 `.po` msgids. Draft it file by file and keep the confirmed terms as a fixed glossary at the top of each drafting pass, so every file uses the same words. "Runtime English fallback marked `lang="en"`" is met two ways. The validator makes every `ur` web, catalog and `.po` key mandatory, so no fallback can ship for Urdu. The one server field that carries a `lang`, the presented relationship label, now reports `en` when it fell back.

## Verification

**Commands:**
- `cd web && npm run i18n` -- expected: `i18n ok: ar, en, fr, ur`
- `cd web && npm run typecheck` -- expected: exit 0
- `cd web && npm run lint` -- expected: exit 0
- `cd web && node --import ./src/test/loader.mjs --test "src/**/*.test.{ts,tsx}"` -- expected: all pass
- `uv run python manage.py test i18n presentation reports api mawareeth --noinput --keepdb --parallel 2 --exclude-tag slow` -- expected: OK
- `cd web && npm run build && npx playwright test e2e/urdu-journey.spec.ts e2e/accessibility.spec.ts e2e/results.spec.ts e2e/cases.spec.ts e2e/french-journey.spec.ts --project=chromium` (the stubbed e2e server `e2e/serve.mjs` serves the built `web/out`) -- expected: all pass
- `uv run python -m i18n.glyphs` -- expected: exit 0 where the Noto fonts are installed (CI); locally it exits 1 with "font family ... is not installed", which is the machine, not the change

## Auto Run Result

Status: done

**Summary.** Urdu (`ur`) is published from the registry: right-to-left, Latin digits, PKR, a Naskh-first font stack, and `review: "pending"`, so the Beta label shows everywhere. Owner decisions (2026-12-20): the Urdu fiqh terms are confirmed as proposed, and Urdu is published with Beta. The confirmed terms are used verbatim and kept consistent in the proof texts. The catalog validator now allows Arabic script in any RTL catalog. The draft PDF shows "{translated} ({Arabic})" for each heir, in every Locale, matching the web. A relationship term that falls back to English is marked `lang="en"` on screen and in the PDF.

**Files changed.**
- `i18n/locales.json` -- the `ur` registry entry.
- `i18n/terms/ur.json` -- 201 Urdu terms, all pending.
- `locale/ur/LC_MESSAGES/django.po`, `django.mo` -- 451 server messages; the `.mo` is compiled with Babel `write_mo` because GNU gettext is not installed here.
- `web/src/i18n/messages.ts`, `public-pages.ts`, `catalog.generated.ts`, `web/public/llms.txt` -- the Urdu web text, generated module and discoverability.
- `web/src/i18n/validate.ts` (+ test) -- the Arabic-script rule depends on registry direction.
- `web/src/app/[locale]/globals.css` (+ `tokens.test.ts`) -- Urdu Naskh stack, `--line-height-body-ur: 1.7`, font-synthesis off, card and `small` text at least 0.9rem.
- `i18n/__init__.py`, `presentation/present.py` (+ test) -- `term_with_locale`, so a fallback relationship label carries `lang="en"`.
- `reports/report.py`, `reports/templates/reports/draft.html` (+ tests) -- the Arabic term beside each relationship, translated text in `bdi` with its own lang/dir, and Urdu line height 1.7 and font-synthesis off in the PDF.
- `api/contracts/preview-presented-fixtures.ur.json`, `api/tests.py` -- the Urdu presented fixture with a drift test and an Urdu presentation test.
- `web/e2e/urdu-journey.spec.ts`, `web/e2e/journey.ts` -- the UJ-4 journey: switch, Urdu labels, Beta, agreement line, civil-law notice, Accept-Language `ur`, PDF download event, 200% zoom.
- `web/e2e/accessibility.spec.ts`, `results.spec.ts`, `cases.spec.ts`, `family.ts`, `interview.spec.ts`, `french-journey.spec.ts` -- `ur` in the axe loops; the Urdu preview fixture is served for the Urdu Share preview axe test.
- `i18n/tests.py`, `landing.test.tsx`, `seo.test.ts`, `account-form.test.tsx` -- published-Locale expectations include `ur`.
- `_bmad-output/implementation-artifacts/deferred-work.md` -- Story 18.2 follow-ups (native review of all Urdu text, Beta pill wording, server-side `lang="en"` beyond relationship labels).

**Review findings.** One combined five-layer codex review (deep tier). 54 rows: 0 high, 24 medium, 22 low, 8 false.
- **Patched** (13 root causes, 11 of them medium):
  - the Malikiyya grandmother wording;
  - the `proof.blocked_by.*` terms;
  - رد in the radd rules;
  - PDF fallback lang/dir;
  - per-row bilingual report assertions and an Urdu PDF text-extraction test;
  - PDF line height and font-synthesis;
  - Urdu `small` at 0.9rem or more;
  - the zoom test (measured before zoom, horizontal overflow checked);
  - the awaited PDF download;
  - the Accept-Language `ur` check;
  - the Urdu Share-preview axe test on Urdu content;
  - `ur` in the existing results axe loops;
  - the validator direction-toggle test.

  Before review I also fixed the radd column labels (کمی → رد).
- **Deferred** (3, in frontmatter):
  - Interview add buttons and rows without the Arabic term (all Locales);
  - the PDF proof summary without the Arabic term;
  - the English DRAFT watermark.
- **Rejected:**
  - the Arabic-original fallback guard (the ar catalog must be complete);
  - the stale stub preview after the added son (test-shape nit);
  - SAR/PKR fixture parity (screen and PDF share one presentation path);
  - the dangling aria-labelledby and raw-key regex nits in the pre-existing helper;
  - the PDF-bytes versus endpoint test (endpoint covered by the existing view tests);
  - the five-Locale scope (one story per run);
  - publication gates (CI runs the glyph check and WeasyPrint);
  - the other false rows, as logged.

**Follow-up review recommended: true.** 11 medium entries were patched (0 high). Named unverified risk: the real Urdu PDF has never been rendered on this machine. WeasyPrint and the Noto fonts are missing, so the Urdu PDF extraction test, the PDF-bytes test and `python -m i18n.glyphs` all skip or fail locally. Shaping, glyph coverage and the reading order of digits and fractions in the Urdu PDF are proven only once CI runs them.

**Verification.**
- `npm run i18n` → `i18n ok: ar, en, fr, ur`.
- typecheck exit 0; lint 0 errors (25 warnings, unchanged).
- web unit tests 1160/1160.
- Django `i18n presentation reports api mawareeth --exclude-tag slow` → 1151 tests OK (12 skipped: WeasyPrint).
- after `npm run build`, Playwright chromium: `urdu-journey`, `results`, `cases`, `french-journey` → 184 passed; `accessibility` → 93 passed.
- `python -m i18n.glyphs` was not run, because the fonts are not installed locally (CI).

**Residual risks.**
- Tree cards are fixed-size boxes laid out in JS. At 200% text zoom they do not grow, but the test shows their text does not overflow; the growth assertion is on the results shares section.
- The en and fr PDFs now also show the Arabic term beside each relationship. This follows FR-28 parity with the web, but it is a visible change for those Locales.
- The Urdu Beta pill reads تجرباتی (to avoid بیٹا "son"), pending native review.
- All Urdu text is AI-drafted and unreviewed apart from the owner-confirmed fiqh terms.
