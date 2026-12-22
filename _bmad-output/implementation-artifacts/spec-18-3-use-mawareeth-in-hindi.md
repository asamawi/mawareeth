---
title: 'Use Mawareeth in Hindi'
type: 'feature'
created: '2026-12-20'
status: 'done'
baseline_revision: 'a0bbdc4f78078652d32c1862e82445a41c78e4fe'
review_loop_iteration: 0
followup_review_recommended: true
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-18-context.md'
  - '{project-root}/i18n/ADD_A_LOCALE.md'
  - '{project-root}/_bmad-output/implementation-artifacts/bmad-build-auto-result-18-3-use-mawareeth-in-hindi.md'
warnings: ['oversized']
deferred:
  - summary: >-
      The privacy page says a Saved Case cannot be deleted, but My cases offers permanent deletion, in every Locale.
    evidence: |-
      The Hindi text at web/src/i18n/public-pages.ts:1772 faithfully translates the English source at line 668 ("it does not offer deleting one"); api/views.py:857-872 implements deletion. The source text is out of date in ar/en/fr/ur/hi alike.
    location: >-
      web/src/i18n/public-pages.ts:668
    severity: medium
  - summary: >-
      The privacy page lists the support form and tickets as planned features, though both are live, in every Locale.
    evidence: |-
      English source public-pages.ts:627,730 ("Planned features"); support/views.py:118-185 serves them. Hindi mirrors the source.
    location: >-
      web/src/i18n/public-pages.ts:730
    severity: medium
  - summary: >-
      The estate hint says to deduct bequests while the country-law estate note says not to, and the two can show together, in every Locale.
    evidence: |-
      English messages.ts:949 (estateHint "after debts, funeral costs and bequests") versus :1211 (estateNote "Do not deduct the Obligatory bequest or the voluntary bequests listed here"); deceased-form.tsx:135-138 shows both. Hindi mirrors the source.
    location: >-
      web/src/i18n/messages.ts:949
    severity: medium
  - summary: >-
      Interview add buttons, heir rows and tree cards show the translated relationship without its Arabic term, in every Locale.
    evidence: |-
      add-relatives.tsx:168, heir-list.tsx:149 and family-tree.tsx:141 render plain labels; already deferred by 18.2 for ar/en/fr/ur and now also true for hi.
    location: >-
      web/src/app/[locale]/interview/add-relatives.tsx:168
    severity: medium
  - summary: >-
      In the PDF the proof summary and the scholars' table name unnamed heirs without the Arabic term, and the watermark is the English word DRAFT, in every Locale.
    evidence: |-
      reports/report.py:41-58,93-98 and draft.html:22,44,61; deferred by 18.2 and unchanged here.
    location: >-
      reports/templates/reports/draft.html:22
    severity: low
  - summary: >-
      Tree cards are fixed-size boxes and do not grow at 200% text zoom; a long Hindi relationship with a name and a badge may overflow.
    evidence: |-
      web/src/interview/tree.ts:44-45,130,147 fix card height for every Locale; the Hindi zoom test shows no overflow for the Agree family's short labels only. Making cards grow is a tree-layout change for all Locales.
    location: >-
      web/src/interview/tree.ts:44
    severity: medium
  - summary: >-
      The axe checks fail only on serious or critical violations, so moderate or minor WCAG 2.1 AA violations would pass, in every Locale.
    evidence: |-
      web/e2e/accessibility.spec.ts:17-21 and results.spec.ts:36-40 filter by impact, the threshold set in Epic 9 for every Locale; the epic AC asks for no WCAG 2.1 AA violations.
    location: >-
      web/e2e/accessibility.spec.ts:17
    severity: medium
---

<intent-contract>

## Intent

**Problem:** A Hindi-reading family member cannot use Mawareeth in Hindi. The registry has ar, en, fr and ur only. There is no Hindi registry entry, term catalog, web text, server text or Devanagari typography.

**Approach:** Follow `i18n/ADD_A_LOCALE.md` to add and publish `hi` (LTR, Beta) in one change:
- Write AI-drafted Hindi for every term, web message, public page, `.po` msgid, email and PDF label, using the owner-confirmed fiqh terms.
- Add Devanagari typography on screen and in the PDF.
- Prove it with server tests, a Hindi PDF test, an automated Interview-to-PDF browser journey and axe checks in Hindi.

## Boundaries & Constraints

**Always:**
- Owner decisions (2026-12-20, recorded in `bmad-build-auto-result-18-3-use-mawareeth-in-hindi.md`):
  - The Hindi fiqh terms are confirmed as the **Proposed Hindi** column of the Q1 table. Do not use the Alternative column.
  - Publish `hi` with `review: "pending"`.
  - Font: the recommended Q2 stack.
  - Latin digits (epic context).
- Use the confirmed terms verbatim for:
  - `relationship.*`, `bequest.label` (अनिवार्य वसीयत);
  - radd: शेष-वापसी, in `proof.step.radd`, the `proof.school_rule.radd*` texts and `table.column.radd` / `radd_calc`;
  - `school.<id>` names: हनफ़ी, मालिकी, शाफ़ई, हंबली, जाफ़री;
  - the word "School": मसलक, in the descriptions and everywhere a School is named;
  - `comparison.same_in_all_schools`: "चारों सुन्नी मसलकों में एक ही परिणाम".

  Every other term, web message or `.po` string that names a relationship, radd, the Obligatory bequest or a School uses the same word. Never use सौतेला. Never use रद्द for radd.
- Registry entry `hi`, after `ur`: `direction: "ltr"`, `babel_locale: "hi"`, `numbering_system: "latn"`, `own_name: "हिन्दी"`, `pdf_font_stack: ["Noto Sans Devanagari", "Noto Sans", "Noto Naskh Arabic"]` (Naskh stays in the stack because the PDF prints the Arabic term beside each relationship), `default_currency: "INR"`, `published: true`, `review: "pending"`.
- Every `hi` term has `review: "pending"`, with placeholders identical to `en`. The `.po` keeps every msgid's placeholders, with header `Language: hi` and `Plural-Forms: nplurals=2; plural=(n != 1);`.
- Direction comes from the registry only; `hi` is LTR, so no direction code changes.
- Screen and PDF show the same digits (Latin), currency (INR, `₹`) and dates, because both read the server's registry-driven formatting.
- Hindi screen body font: `"Noto Sans Devanagari", "Nirmala UI", "Kohinoor Devanagari", "Mangal", system-ui, sans-serif`, with `font-synthesis: none` and a `--line-height-body-hi` token of 1.6. The PDF body in `hi` uses line height 1.6 and `font-synthesis: none`.

**Never:**
- Do not change existing ar, en, fr or ur text.
- Do not mark any Locale or term `reviewed`, and do not write `i18n/copy-review.json`.
- Do not add a registry field, a review state or a web font (`@font-face`).
- Do not change the presented-result contract shape.
- Do not weaken a test or a translation to make a check pass.
- Do not put Arabic script in `hi.json`: the validator rejects it in LTR catalogs. The Arabic comes from `ar.json` at render time.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Switch to Hindi | Any page, the user picks हिन्दी in the nav | Goes to `/hi/...`; `<html lang="hi" dir="ltr">` | — |
| Relationship label | Hindi Case with a son | "बेटा (ابن)": the Hindi term, then the Arabic in `bdi lang="ar" dir="rtl"`. Names in `bdi dir="auto"`, fractions `dir="ltr"` | — |
| Schools agree | The Agree fixture (wife, son, daughter), Compare basis, in Hindi | The agreement line in Hindi, no "Calculated under…" line, the `notice.civil_law` and `notice.locale_beta` notices in Hindi, the Beta pill | — |
| Draft PDF | Same family, Hindi, estate amount | `lang="hi" dir="ltr"`; Devanagari-first font family; Beta note as text before the result table; Hindi relationship + Arabic term per row; Latin digits; INR amount | — |
| Missing Hindi key | A `hi` key missing or empty in terms, messages, public pages or `.po` | `npm run i18n` names the file, `hi` and the key, and exits 1 | Publishing blocked |
| Arabic script in `hi.json` | Arabic letters in a `hi` term | Validator rejects it, naming file, Locale and key (existing LTR rule) | CI blocks |
| Stacked marks | Hindi body text with matras above and below (e.g. "कृपया", "पूर्ण") | Computed body line height ≥ 1.6; no text clipped in cards | — |
| 200% text-only zoom | Hindi tree and results cards with root font size at 200% | Results section grows; no card element has hidden overflow with scrollHeight > clientHeight or scrollWidth > clientWidth | — |

</intent-contract>

## Code Map

The Urdu change (`git show abe07141`) is the template: it touched the same files for `ur`. Read it first and mirror it, with LTR in place of RTL.

- `i18n/locales.json` -- the registry; add `hi` after `ur`. `i18n/__init__.py` derives everything (`published_codes`, `locale_config`, `term`, `term_with_locale`, `django_languages`).
- `i18n/terms/en.json` (1,057 lines, 201 keys) -- source for `i18n/terms/hi.json`: same keys and placeholders. `ar.json` provides the Arabic shown beside the translation. `ur.json` shows how the confirmed terms were threaded through the proof texts.
- `locale/fr/LC_MESSAGES/django.po` (~451 msgids) -- shape for `locale/hi/LC_MESSAGES/django.po`. GNU gettext is not installed. Compile `django.mo` with Babel (`babel.messages.mofile.write_mo` over `pofile.read_po`), as 18.2 did, and commit it.
- `web/src/i18n/messages.ts` -- `messages: Record<Locale, Messages>`; add the `hi` tree after `ur`. Relationship, School and reason labels come from the catalog through `term()`; do not duplicate them.
- `web/src/i18n/public-pages.ts` -- `publicText`; add `hi` (landing, FAQ, about, terms, privacy, contact, support, SEO title, description, OG text).
- `web/public/llms.txt` -- add the Hindi Locale and its page URLs (`web/src/seo/seo.test.ts` checks them).
- `web/src/i18n/catalog.generated.ts` and `_bmad-output/implementation-artifacts/epic-12-copy-review-checklist.md` -- generated by `cd web && npm run i18n:write`; never hand-edit.
- `web/src/app/[locale]/globals.css` -- `--line-height-body-ur` at line 4 sits in the theme block; add `--line-height-body-hi: 1.6` beside it. Urdu body rules are at ~108-130. Add an `html[lang="hi"] body` rule. The theme is inline, so overrides need selectors, not variables. Test: `web/src/app/[locale]/tokens.test.ts:36-40` (Urdu assertions to mirror).
- `reports/templates/reports/draft.html:6` -- the body font comes from `font_family` (`reports/report.py:154`, built from the registry stack). 18.2 added `html[lang="ur"] body` line height there; add the `hi` equivalent.
- `i18n/glyphs.py` -- checks published Locales' texts against their stack. CI installs `fonts-noto-core` (`.github/workflows/django.yml:107`), which includes Noto Sans Devanagari. Locally the fonts are missing, so it exits 1.
- `api/tests.py:~1500-1530` -- the Urdu presented fixture drift test and Urdu presentation test; mirror them for `hi` with `api/contracts/preview-presented-fixtures.hi.json`.
- `reports/tests.py:~1060-1110` -- Urdu draft-PDF HTML tests (per-row bilingual cells, Beta before the table, line height, fallback lang); mirror them for `hi`.
- `web/e2e/urdu-journey.spec.ts` (194 lines) -- the journey to mirror as `web/e2e/hindi-journey.spec.ts`. Shared helpers are in `web/e2e/journey.ts` (`noEmptyOrRawText`) and `web/e2e/family.ts`, whose `openHeirsScreen`, `openCanvasFixture`, `openFiftyHeirs` and `closePreview` take a locale union and serve the Urdu fixture for `ur`.
- Tests listing published Locales, which 18.2 extended with `ur`:
  - `i18n/tests.py` (published codes, currencies);
  - `web/src/seo/seo.test.ts` (16 public URLs, becoming 20);
  - `web/src/app/[locale]/landing.test.tsx` (per-Locale expected strings);
  - `web/src/app/[locale]/account/account-form.test.tsx`;
  - `web/e2e/interview.spec.ts` (`joint` regex map);
  - the `["ar","en","fr","ur"]` loops in `web/e2e/accessibility.spec.ts`, `results.spec.ts` and `cases.spec.ts`.

## Tasks & Acceptance

**Execution:**
- `i18n/terms/hi.json` (new) -- every key in `en.json`, Hindi in Devanagari, `review: "pending"`, identical placeholders, confirmed terms verbatim.
- `locale/hi/LC_MESSAGES/django.po` (new) + `django.mo` -- every msgid in `fr/django.po` translated into Hindi (emails, server messages, PDF labels), with the header above. Compile with Babel.
- `i18n/locales.json` -- add the `hi` entry exactly as in Always.
- `web/src/i18n/messages.ts`, `web/src/i18n/public-pages.ts` -- complete `hi` trees, nothing missing or empty.
- `web/public/llms.txt` -- the Hindi Locale and page URLs. Then run `cd web && npm run i18n:write`.
- `web/src/app/[locale]/globals.css` -- the `--line-height-body-hi: 1.6` token and an `html[lang="hi"] body` rule: the stack from Always, `line-height: var(--line-height-body-hi)`, `font-synthesis: none`, with a comment recording the owner font decision (2026-12-20) and its reason. Leave ar and ur untouched. Extend `tokens.test.ts` to assert the token, the stack order and `font-synthesis: none`.
- `reports/templates/reports/draft.html` -- `html[lang="hi"] body { line-height: 1.6; }` beside the Urdu rule.
- `api/contracts/preview-presented-fixtures.hi.json` (new) + `api/tests.py` -- the presented results for the Agree fixture and the same choose-school fixture 18.2 used, made under `translation.override('hi')`, with a drift test. Add a Django test that the Hindi presented result has:
  - the Hindi agreement line, with no "Calculated under" line;
  - the `civil_law` and `locale_beta` notices;
  - the Hindi relationship text with its Arabic original;
  - Latin digits.
- `reports/tests.py` -- render the draft PDF HTML for the Agree family (Compare basis, an estate amount) in `hi`. Assert:
  - `lang="hi"`, `dir="ltr"` and a font family that starts with "Noto Sans Devanagari";
  - the Beta pill and `notice.locale_beta` appear before the result table;
  - each relationship cell holds the Hindi term and its Arabic term;
  - the agreement line, the civil-law notice, Latin digits and an INR amount;
  - line height 1.6.

  Also add a PDF-bytes and text-extraction test, skipped where WeasyPrint is missing, as for Urdu.
- `web/e2e/family.ts`, `web/e2e/interview.spec.ts` -- add `"hi"` to the locale unions, and serve the Hindi presented fixture for `hi`.
- `web/e2e/hindi-journey.spec.ts` (new) -- on the stubbed API, serving the `hi` fixture:
  1. Start on `/en/`, pick हिन्दी in the nav, and land on `/hi/` with `lang="hi"` and `dir="ltr"`.
  2. Add relatives; the add buttons and rows show Hindi labels.
  3. Share preview: Beta pill and note, agreement line, civil-law notice, relationship text with `bdi[lang="ar"][dir="rtl"]`.
  4. Full results: the same, plus the footer Beta, with no "Calculated under" line.
  5. Download PDF: the request carries Accept-Language `hi`, and the download event fires.
  6. No raw keys or empty controls (`noEmptyOrRawText`).
  7. The body's computed line height is at least 1.6 × the font size.
  8. At 200% root font size, measured against the size before zooming, the results section grows and no card clips (vertical or horizontal).
- `web/e2e/accessibility.spec.ts`, `results.spec.ts`, `cases.spec.ts` -- add `hi` to the loops that cover fr (the LTR non-English Locale): Interview, tree canvas, Share preview, Full results and account/cases. Add a Hindi Full-results axe test in light and dark, serving the `hi` fixture. Fix real violations; never exclude rules.
- `i18n/tests.py`, `web/src/seo/seo.test.ts`, `landing.test.tsx`, `account-form.test.tsx` -- include `hi` in the published-Locale expectations (`landing.test.tsx` needs Hindi regexes taken from the Hindi public text).
- `_bmad-output/implementation-artifacts/deferred-work.md` -- add a Story 18.3 section:
  - native review of all AI-drafted Hindi;
  - the owner term confirmation of 2026-12-20 (not entered in `copy-review.json`);
  - the Hindi `basis.beta` pill wording;
  - the font decision, taken as the recommended default.

**Acceptance Criteria:**
- Given the registry with `hi` published, when `npm run i18n` runs, then it prints `i18n ok` including `hi`.
- Given any page, when the user picks हिन्दी in the switcher, then the page is `/hi/…` with `lang="hi" dir="ltr"`. The switcher lists हिन्दी with `lang="hi"`, and hreflang, the sitemap and `llms.txt` include `hi` for every indexed page.
- Given the Agree family in Hindi, when the Share preview, Full results and draft PDF are shown, then they behave as in the matrix, and the PDF downloads.
- Given Hindi, when axe runs on the Interview, tree, Share preview, Full results and account/cases pages, then there are no serious or critical violations.
- Given Hindi text on screen and in the PDF, when rendered, then the font stack is Devanagari-first, digits are Latin, the body line height is 1.6, and font synthesis is off.

## Spec Change Log

## Review Triage Log

### 2026-12-21 — Review pass
- layers: all five in one combined read-only codex call (tier deep, diff 385 kB); cross-story-contract: "No contract shape changed".
- verdicts: 56 findings — high 0, medium 24, low 21, false 11, maybe-false 0 (intent-alignment divergence rows are logged as findings)
- findings:
  - blind-hunter
    - `[medium]` `[defer]` Hindi privacy says saved cases cannot be deleted — faithful translation of the English source (public-pages.ts:668); the source is wrong in every Locale. Deferred.
    - `[medium]` `[defer]` privacy calls the live support form "planned" — same pre-existing source text in every Locale. Deferred.
    - `[medium]` `[defer]` estate hint (deduct bequests) contradicts the estate note (do not deduct) — the English source has the same pair (messages.ts:949,1211). Deferred.
    - `[medium]` `[patch]` proof.blocked_by.paternal_uncle says पिता की ओर के चाचा, not the confirmed दादा की ओर से चाचा — rewritten with the confirmed term.
    - `[medium]` `[patch]` proof conditions and blocked-by texts use descriptive phrases instead of confirmed terms — all aligned (सगे भतीजे, एक पोती, परपोते, पिता/माता की ओर से …) in hi.json and about 90 `.po` entries; .mo rebuilt, presented fixture regenerated.
    - `[false]` `[reject]` successive-death relations differ between screen and PDF — the English source does the same (screen "Tamathul", PDF "Equality"), as do ar and ur; Hindi mirrors it.
    - `[false]` `[reject]` औल in the proof versus अधिकता in the table — the English source pairs "Awl" with "Excess" in the same places.
    - `[medium]` `[defer]` Interview entry and tree show no Arabic term — pre-existing in every Locale (18.2 deferral). Deferred.
    - `[low]` `[defer]` PDF proof summary and scholars' table lack the Arabic term — pre-existing (18.2 deferral). Deferred.
    - `[low]` `[defer]` English DRAFT watermark — pre-existing (18.2 deferral). Deferred.
    - `[false]` `[reject]` the footer omits the civil-law notice — that notice is basis-conditional and shows on Full results and the PDF; the footer carries the Beta label, as in every Locale.
    - `[medium]` `[defer]` fixed-height tree cards cannot grow — tree layout constants shared by every Locale. Deferred.
    - `[low]` `[reject]` badges keep line height 1.3 — the overflow checks at 100% and 200% find no clipped card; a Hindi-only badge override adds complexity for no shown defect.
    - `[low]` `[patch]` the CSS comment calls the font stack an owner decision — reworded: the font is the recommended default pending owner confirmation.
    - `[false]` `[reject]` published without local PDF and glyph proof — CI (`django.yml`) installs fonts-noto-core and runs the glyph check and WeasyPrint tests on this change, as for 18.2.
  - edge-case-hunter
    - `[low]` `[patch]` later preview requests may drop Accept-Language `hi` — every Full-results preview request is now asserted to carry `hi`.
    - `[low]` `[reject]` the second son leaves the stub preview stale — test-shape nit; same as 18.2; fixing needs new stubs.
    - `[low]` `[reject]` duplicate Beta notices undetected — no code path renders two; negligible.
    - `[medium]` `[patch]` only the first Hindi/Arabic pair is checked — row-scoped pair assertions on the Share preview and Full results.
    - `[low]` `[reject]` visible overflow overlapping neighbours — overflow is detected by scrollHeight/scrollWidth on the cards; bounding-box overlap checks add complexity.
    - `[low]` `[patch]` zoom check passes with no cards — card count asserted > 0 and unchanged.
    - `[medium]` `[defer]` long named and blocked labels at 200% — same root cause as the fixed-height tree cards. Deferred.
    - `[medium]` `[patch]` Hindi Full-results axe scan may run before data — waits for the shares section and its first row.
    - `[medium]` `[patch]` Hindi cases and account axe scans may run before data — wait for the saved-case row and the filled username.
    - `[low]` `[patch]` report test does not pin the root lang/dir — asserts `<html lang="hi" dir="ltr">`.
    - `[low]` `[reject]` English fallback in the name column lacks lang — pre-existing in every Locale; the validator makes every hi key mandatory, so no fallback ships; fix needs new plumbing.
    - `[low]` `[patch]` PDF extraction could lose the Beta pill — asserts `basis.beta` before the heading.
    - `[medium]` `[patch]` (claim) proof texts not verbatim — same as the blind-hunter terminology patch.
    - `[low]` `[patch]` (claim) font comment — same as above.
    - `[low]` `[reject]` (claim) lineage and fifty-heir helpers serve non-Hindi presented data — those tests check layout and client text from messages.hi, as for ur.
    - `[false]` `[reject]` (claim) SAR in the browser versus INR in the PDF — screen and PDF format the same server-presented money through one code path (presentation/present.py); the browser fixture is a legacy SAR case (as 18.2).
    - `[low]` `[defer]` (claim) DRAFT watermark — duplicate of the deferral above.
  - verification-gap
    - `[false]` `[reject]` screen and report use different currencies — same code path, see above.
    - `[medium]` `[defer]` axe keeps only serious/critical — Epic 9 threshold for every Locale. Deferred.
    - `[medium]` `[patch]` axe scans before content arrives — same as the two wait patches.
    - `[medium]` `[defer]` tree cards' growth not established — same as the tree deferral.
    - `[medium]` `[patch]` font embedding and shaping unverified — the real-PDF test now checks pdffonts for Noto Sans Devanagari (CI); visual shaping stays a CI and native-review risk.
    - `[medium]` `[patch]` bilingual pairing not checked per site — per-row pairs on preview and results; Interview sites are the deferral above.
    - `[medium]` `[patch]` Full-results preview Accept-Language not asserted — asserted.
    - `[low]` `[reject]` fallback lang only checked in one cell — same as the name-column reject.
    - `[low]` `[reject]` (other) stale three-heir preview — same as above.
    - `[low]` `[reject]` (other) extended results loops serve the English fixture to hi — those tests check client-side labels and layout, as for ur.
    - `[medium]` `[defer]` (other) privacy text conflicts — same as the privacy deferrals.
  - intent-alignment
    - `[false]` `[reject]` registry and navigation — no divergence; the journey switches /en/ to /hi/.
    - `[medium]` `[defer]` Interview surfaces monolingual — same as the deferral.
    - `[medium]` `[patch]` terminology drift in proof prose — same as the terminology patch.
    - `[low]` `[defer]` PDF watermark and relationship names — same as the deferral.
    - `[false]` `[reject]` footer civil-law notice — by design; see above.
    - `[low]` `[reject]` fallback lang outside relationships — same as the name-column reject.
    - `[false]` `[reject]` currency parity — same code path.
    - `[medium]` `[patch]` Devanagari rendering unproven — pdffonts embedding check added; shaping is a named residual risk.
    - `[medium]` `[defer]` tree cards at 200% — same as the deferral.
    - `[medium]` `[defer]` WCAG threshold — same as the deferral.
    - `[low]` `[reject]` Hindi emails not tested directly — every msgid is translated with matching placeholders; email templates use the same gettext path already tested for other Locales.
    - `[false]` `[reject]` publication before gates — CI gates, as above.
  - cross-story-contract
    - `[false]` `[reject]` No contract shape changed.

## Design Notes

The size matches Urdu: about 1,000 term lines, 450 message lines, 370 public-page lines and 450 `.po` msgids. Draft one file at a time, with the confirmed glossary pinned at the top of each pass.

Hindi is LTR, so none of 18.2's RTL work applies. The Arabic term sits in `bdi lang="ar" dir="rtl"` inside LTR text, which the existing `relationship-text.tsx` already does.

Use plain standard Hindi (Devanagari, with the nukta in loanwords such as मसलक and वसीयत). Avoid heavy Sanskritization and Perso-Arabic forms that Hindi readers would not know.

## Verification

**Commands:**
- `cd web && npm run i18n` -- expected: `i18n ok: ar, en, fr, ur, hi` (order as printed)
- `cd web && npm run typecheck` -- expected: exit 0
- `cd web && npm run lint` -- expected: exit 0 errors
- `cd web && node --import ./src/test/loader.mjs --test "src/**/*.test.{ts,tsx}"` -- expected: all pass
- `uv run python manage.py test i18n presentation reports api mawareeth --noinput --keepdb --parallel 2 --exclude-tag slow` -- expected: OK
- `cd web && npm run build && npx playwright test e2e/hindi-journey.spec.ts e2e/urdu-journey.spec.ts e2e/accessibility.spec.ts e2e/results.spec.ts e2e/cases.spec.ts e2e/interview.spec.ts --project=chromium` -- expected: all pass
- `uv run python -m i18n.glyphs` -- expected: exit 0 in CI; locally it exits 1 with "font family … is not installed" (machine, not change)

## Auto Run Result

Status: done

**Summary.** Hindi (`hi`) is published from the registry: left-to-right, Latin digits, INR, a Devanagari-first font stack, and `review: "pending"`, so the Beta label shows everywhere. Owner decisions (2026-12-20): the Hindi fiqh terms are confirmed as proposed, and Hindi is published with Beta. The font question was not answered separately, so the recommended stack is used, pending owner confirmation. The confirmed terms are used verbatim and threaded through the proof texts and server messages.

**Files changed.**
- `i18n/locales.json` -- the `hi` registry entry (PDF stack Noto Sans Devanagari, Noto Sans, Noto Naskh Arabic).
- `i18n/terms/hi.json` -- 201 Hindi terms, all pending.
- `locale/hi/LC_MESSAGES/django.po`, `django.mo` -- 451 server messages (emails, server text, PDF labels); `.mo` compiled with Babel.
- `web/src/i18n/messages.ts`, `public-pages.ts`, `catalog.generated.ts`, `web/public/llms.txt` -- Hindi web text, generated module and discoverability.
- `web/src/app/[locale]/globals.css` (+ `tokens.test.ts`) -- Devanagari stack, `--line-height-body-hi: 1.6`, font-synthesis off.
- `reports/templates/reports/draft.html` (+ `reports/tests.py`) -- Hindi PDF line height 1.6; Hindi report tests (root lang/dir, Beta before the table, per-row Hindi + Arabic, INR, Latin digits, fallback `lang="en"`, PDF bytes, text extraction, embedded Devanagari font via pdffonts).
- `api/contracts/preview-presented-fixtures.hi.json`, `api/tests.py` -- Hindi presented fixture with drift test, and a Hindi presentation test.
- `web/e2e/hindi-journey.spec.ts` -- switch to हिन्दी, Hindi labels, per-row bilingual pairs, Beta, agreement line, civil-law notice, Accept-Language `hi`, PDF download, line height, 200% zoom.
- `web/e2e/accessibility.spec.ts`, `results.spec.ts`, `cases.spec.ts`, `family.ts`, `interview.spec.ts` -- `hi` in the axe loops; Hindi Full results, My cases and account axe tests, each waiting for loaded content.
- `i18n/tests.py`, `seo.test.ts`, `landing.test.tsx`, `account-form.test.tsx` -- published-Locale expectations include `hi`.
- `_bmad-output/implementation-artifacts/deferred-work.md` -- Story 18.3 follow-ups.

**Review findings.** One combined five-layer codex review (deep tier). 56 rows: 0 high, 24 medium, 21 low, 11 false.
- **Patched** (by entry: 6 medium, 4 low): terminology drift in proof texts and the `.po` (aligned with the confirmed terms; fixture regenerated); per-row bilingual pairs in the journey; Accept-Language `hi` on Full results; axe waits for loaded content on Full results, and on My cases and account; embedded Devanagari font check in the real-PDF test; the font comment no longer claims an owner decision; zoom card-count guard; root lang/dir in the report test; Beta pill in the PDF extraction.
- **Deferred** (7, in frontmatter): privacy text says cases cannot be deleted; privacy calls support "planned"; estate hint versus estate note on bequests (all three mirror the English source in every Locale); Interview surfaces without the Arabic term; PDF proof names and DRAFT watermark; fixed-height tree cards at 200%; axe threshold of serious/critical only.
- **Rejected:** successive-death and awl label pairs (mirror the English source); the footer civil-law notice (basis-conditional by design); badge line height (no clipping shown); publication gates (CI runs the glyph check and WeasyPrint); SAR/INR fixture parity (one presentation path); the stale stub preview, duplicate-Beta, overlap-box, helper-fixture and fallback-name nits; email delivery tests (same gettext path).

**Follow-up review recommended: true.** Six medium entries were patched. Named unverified risk: the real Hindi PDF has never been rendered on this machine (WeasyPrint, Noto fonts and pdffonts are missing). Conjunct and matra shaping, the embedded-font check and `python -m i18n.glyphs` are proven only once CI runs them.

**Verification.**
- `npm run i18n` → `i18n ok: ar, en, fr, ur, hi`.
- typecheck exit 0; lint 0 errors (25 warnings, unchanged).
- web unit tests 1162/1162.
- Django `i18n presentation reports api mawareeth --exclude-tag slow` → 1157 tests OK (14 skipped: WeasyPrint).
- after `npm run build`, Playwright chromium: hindi-journey, urdu-journey, accessibility, results, cases, interview → 529 passed.
- `python -m i18n.glyphs` not run to success locally (fonts not installed; CI).

**Residual risks.**
- All Hindi text is AI-drafted and unreviewed, apart from the owner-confirmed fiqh terms. The `basis.beta` pill reads बीटा.
- The font stack is the recommended default; the owner may change it.
- To avoid confusion with radd, UI cancel and revoke actions use रहने दें and वापस लें, not रद्द.
- The Hindi about page lists Urdu and Hindi among the guided languages, which ar/en/fr text does not yet mention (Urdu precedent).
