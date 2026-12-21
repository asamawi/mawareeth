---
title: 'Use Mawareeth in Turkish'
type: 'feature'
created: '2026-12-22'
status: 'done'
baseline_revision: 'e669e12113422794cac165e904bb376cbbeda5cd'
review_loop_iteration: 0
followup_review_recommended: true
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-18-context.md'
  - '{project-root}/i18n/ADD_A_LOCALE.md'
  - '{project-root}/_bmad-output/implementation-artifacts/bmad-build-auto-result-18-5-use-mawareeth-in-turkish.md'
warnings: ['oversized']
deferred:
  - summary: >-
      The privacy page says a Saved Case cannot be deleted and calls the live support form planned, in every Locale.
    evidence: |-
      The Turkish text faithfully translates the English source (public-pages.ts:668,730); cases-view.tsx:173,370 implements deletion and support/views.py serves tickets. Deferred since 18.3.
    location: >-
      web/src/i18n/public-pages.ts:668
    severity: medium
  - summary: >-
      Interview add buttons and heir rows show the translated relationship without its Arabic term, in every Locale.
    evidence: |-
      add-relatives.tsx:141-168 and heir-list.tsx:148-151 use plain labels; open since 18.2.
    location: >-
      web/src/app/[locale]/interview/add-relatives.tsx:168
    severity: medium
  - summary: >-
      The PDF watermark is the English word DRAFT and the proof headings omit the Arabic term, in every Locale.
    evidence: |-
      reports/templates/reports/draft.html:22,61; open since 18.2.
    location: >-
      reports/templates/reports/draft.html:22
    severity: low
  - summary: >-
      Fixed-height tree cards do not grow at 200% text zoom, so long Turkish relationship labels can clip.
    evidence: |-
      web/src/interview/tree.ts:44-45 fixes card height for every Locale; labels such as "Anne-baba bir erkek kardeşin oğlu" are long. Open since 18.3.
    location: >-
      web/src/interview/tree.ts:44
    severity: medium
---

<intent-contract>

## Intent

**Problem:** A Turkish-reading family member cannot use Mawareeth in Turkish. The registry has ar, en, fr, ur, hi, id and ms only. There is no `tr` registry entry, term catalog, web text or server text.

**Approach:** Follow `i18n/ADD_A_LOCALE.md` to add and publish `tr` (LTR, Beta) in one change:
- Write AI-drafted Turkish for every term, web message, public page, `.po` msgid, email and PDF label, using the owner-confirmed fiqh terms.
- Keep dotted and dotless i (İ, ı) intact wherever text is shown or cased.
- Prove it with server tests, PDF tests, an automated Interview-to-PDF browser journey and axe checks.

## Boundaries & Constraints

**Always:**
- Owner decisions (2026-12-22, recorded in `bmad-build-auto-result-18-5-use-mawareeth-in-turkish.md`):
  - The **Proposed** column of its Q1 table and of its general-wording table is confirmed verbatim. Never use the Alternative column.
  - Publish `tr` with `review: "pending"`.
  - PDF font stack `["Noto Sans", "Noto Naskh Arabic"]`.
- Use the confirmed terms verbatim for:
  - `relationship.*`;
  - `bequest.label` (Vacip vasiyet);
  - radd: "Redd", in `proof.step.radd`, the `proof.school_rule.radd*` texts, `table.column.radd` / `radd_calc`, and the `.po` msgids "Shortage" ("Redd") and "Shortage calc" ("Redd hesabı");
  - awl: "Avl", in `proof.step.awl` and the awl texts;
  - `school.<id>`: Hanefi, Maliki, Şafii, Hanbeli, Caferi (no circumflex);
  - the word "School": Mezhep (with its suffixed forms, e.g. mezhepte, mezhebe);
  - `comparison.same_in_all_schools`: "Dört Sünni mezhepte de aynı sonuç".
- General wording: mirasçı (heir), miras bırakan (deceased), tereke (estate), pay (share), borçlar (debts).
- Every term, web message or `.po` string that names a relationship, radd, awl, the Obligatory bequest, a School or the general words above uses the confirmed word in full. This includes the legacy `.po` relationship msgids ("Brother", " Brother", "GrandFather", "Uncle", "SonOfUncle" and the rest). In running text a term may take Turkish suffixes and lower case (for example "anne-baba bir erkek kardeşin", "baba tarafından dedenin"), but it is never shortened (no bare "dede" for the paternal grandfather, no bare "kardeş" for a full brother, no bare "amca" for the father's full brother) and never replaced by a synonym.
- Never use "üvey" (step-relative) and never "red" for radd.
- The Turkish explanatory bequest texts (`bequest.step.eligibility`, `bequest.beneficiary_note`, the bequest heading and the related FAQ and about text) say clearly that the vacip vasiyet goes to the descendants of a child who died before or with the deceased, and that it is a fiqh rule, not part of Turkish civil law.
- Registry entry after `ms`: `code: "tr"`, `direction: "ltr"`, `babel_locale: "tr"`, `numbering_system: "latn"`, `own_name: "Türkçe"`, `pdf_font_stack: ["Noto Sans", "Noto Naskh Arabic"]`, `default_currency: "TRY"`, `published: true`, `review: "pending"`.
- Every `tr` term has `review: "pending"`, with placeholders identical to `en`. The `.po` keeps every msgid's placeholders, with header `Language: tr` and `Plural-Forms: nplurals=2; plural=(n != 1);`.
- Direction comes from the registry only; `tr` is LTR, so no direction code changes.
- Screen and PDF show the same digits, currency and dates through the server's registry-driven formatting: `₺1.234.567,50`, `22 Aralık 2026`.
- On screen, `tr` uses the existing default LTR body font (`system-ui, sans-serif`). No new CSS rule or token.
- Casing: page `lang="tr"` makes CSS casing follow Turkish rules. No code casts translated text with locale-unaware `toUpperCase()`/`toLowerCase()` or Python `.upper()`/`.lower()`. Where new code must case Turkish text, it uses `toLocaleUpperCase("tr")` / `toLocaleLowerCase("tr")`. No other behaviour changes.

**Never:**
- Do not change existing ar, en, fr, ur, hi, id or ms text.
- Do not mark any Locale or term `reviewed`, and do not write `i18n/copy-review.json`.
- Do not add a registry field, a review state, a Country preset or a web font (`@font-face`).
- Do not change the presented-result contract shape.
- Do not weaken a test or a translation to make a check pass.
- Do not put Arabic script in `tr.json`; the Arabic comes from `ar.json` at render time.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Switch Locale | Any page, the user picks Türkçe in the nav | Goes to `/tr/...`; `<html lang="tr" dir="ltr">` | — |
| Relationship label | A Case with a son | "Oğul (ابن)": the term, then the Arabic in `bdi lang="ar" dir="rtl"`. Names in `bdi dir="auto"`, fractions `dir="ltr"` | — |
| Schools agree | The Agree fixture (wife, son, daughter), Compare basis | "Dört Sünni mezhepte de aynı sonuç", no "Calculated under…" line, the `notice.civil_law` and `notice.locale_beta` notices in Turkish, the Beta pill | — |
| Draft PDF | Same family, an estate amount | `lang="tr" dir="ltr"`; font family starting with "Noto Sans"; Beta note as text before the result table; term + Arabic term per row; amount `₺…` with `.` thousands and `,` decimals | — |
| Dotted and dotless i | Turkish text containing İ and ı (e.g. "Miras bırakan", "İptal"), on screen and in the PDF HTML | The characters are unchanged; any CSS-uppercased Turkish element keeps İ for i | — |
| Missing key | A `tr` key missing or empty in terms, messages, public pages or `.po` | `npm run i18n` names the file, `tr` and the key, and exits 1 | Publishing blocked |
| Forbidden words | `tr` text containing "üvey", or radd written as "red" | A test fails naming the key | CI blocks |
| Long labels at 200% zoom | Full results for the Agree family, root font size 200% | Results section grows; no card has hidden overflow (scrollHeight > clientHeight or scrollWidth > clientWidth) | — |

</intent-contract>

## Code Map

The Indonesian and Malay change (`git show cd7e30b1`) is the template. Mirror its per-Locale work once for `tr`.

- `i18n/locales.json` -- the registry; add `tr` after `ms`. `i18n/__init__.py` derives everything.
- `i18n/terms/en.json` (201 keys) -- source for `i18n/terms/tr.json`: same keys and placeholders. `ar.json` gives the Arabic shown beside the translation. `id.json` shows how confirmed terms were threaded through proof texts.
- `locale/fr/LC_MESSAGES/django.po` (~451 msgids) -- shape for `locale/tr/LC_MESSAGES/django.po`. Compile `django.mo` with Babel (`babel.messages.mofile.write_mo` over `pofile.read_po`); GNU gettext is not installed. The legacy msgids "Brother" … "SonOfPaternalUncle" (~line 658) and "Shortage" (~line 787) render server tables; translate them with the confirmed terms.
- `web/src/i18n/messages.ts` -- add the `tr` tree after `ms`. Relationship, School and reason labels come from the catalog through `term()`.
- `web/src/i18n/public-pages.ts` -- add `tr` (landing, FAQ, about, terms, privacy, contact, support, SEO title, description, OG text). The validator requires the same number of FAQ items and About bullets as other Locales; fold extra explanation into existing items.
- `web/public/llms.txt` -- add the Locale and its page URLs.
- `web/src/i18n/catalog.generated.ts`, `_bmad-output/implementation-artifacts/epic-12-copy-review-checklist.md` -- generated by `cd web && npm run i18n:write`; never hand-edit.
- `web/src/api/case.test.ts` (~220-240) -- per-string distinctness across Locales with proper-name exemptions; extend the exemption pattern only for genuinely identical proper names (e.g. "Beta"), order-independently.
- `web/src/i18n/locale-distinct.test.ts` -- 18.4's owner-table equality test; add a `tr` test parsing the 18.5 result file's Q1 Proposed column, plus a check that no `tr` text in `tr.json`, `messages.tr`, `publicText.tr` or the `tr` `.po` contains "üvey".
- Casing: `web/src/app/[locale]/interview/country-law.tsx:64-66` and `presentation/countries.py:14` uppercase only ASCII preset ids (safe). Search for any other casing of translated text before finishing.
- `api/tests.py` -- the id/ms presented-fixture drift and presentation tests; mirror for `tr` with `api/contracts/preview-presented-fixtures.tr.json`.
- `api/test_estate_currency.py` -- the implicit-currency test 18.4 extended with id/ms; add `tr` → TRY.
- `reports/tests.py` -- `IndonesianReportTests`/`MalayReportTests`; mirror as `TurkishReportTests`, adding a text with ğ ş ı İ ö ü ç to the HTML and extraction checks.
- `i18n/tests.py` -- registry values; add `tr`.
- `web/e2e/indonesian-journey.spec.ts` -- mirror as `web/e2e/turkish-journey.spec.ts`. Helpers in `web/e2e/journey.ts` and `web/e2e/family.ts` (locale unions, per-Locale presented fixture).
- Tests listing published Locales: `web/src/seo/seo.test.ts`, `web/src/app/[locale]/landing.test.tsx`, `web/src/app/[locale]/account/account-form.test.tsx`, `web/e2e/interview.spec.ts`, and the published-Locale loops in `web/e2e/accessibility.spec.ts`, `results.spec.ts`, `cases.spec.ts`.

## Tasks & Acceptance

**Execution:**
- `i18n/terms/tr.json` (new) -- every key in `en.json`, `review: "pending"`, identical placeholders, confirmed terms verbatim and in full in running text.
- `locale/tr/LC_MESSAGES/django.po` + `django.mo` (new) -- every msgid in `fr/django.po` translated, header as in Always, compiled with Babel.
- `i18n/locales.json` -- the `tr` entry exactly as in Always.
- `web/src/i18n/messages.ts`, `web/src/i18n/public-pages.ts` -- complete `tr` trees.
- `web/public/llms.txt` -- the Locale and page URLs. Then run `cd web && npm run i18n:write`.
- `web/src/i18n/locale-distinct.test.ts` -- `tr` relationship terms equal the owner table; no "üvey" in any `tr` text; `proof.step.radd` and `table.column.radd` contain "Redd" and no standalone word "red".
- `web/src/api/case.test.ts` -- keep the existing distinctness check passing; exempt only identical proper names, order-independently.
- `i18n/tests.py` -- registry values for `tr` (direction, review, numbering, Babel locale, own name, PDF stack, currency).
- `api/contracts/preview-presented-fixtures.tr.json` (new) + `api/tests.py` -- presented results for the same fixtures as 18.4 under `translation.override('tr')`, with a drift test. A presentation test: Turkish agreement line, no "Calculated under" line, `civil_law` and `locale_beta` notices, relationship text with its Arabic original, amount in Turkish format.
- `api/test_estate_currency.py` -- `tr` → TRY for a new implicit-currency case.
- `reports/tests.py` -- `TurkishReportTests`: draft PDF HTML for the Agree family (Compare basis, estate amount): root `lang="tr"` and `dir="ltr"`; font family starting with "Noto Sans"; Beta pill and `notice.locale_beta` before the result table; each relationship cell holds the term and its Arabic term; the agreement line; the civil-law notice; a TRY amount in Turkish separators; İ and ı present unchanged. PDF-bytes and extraction tests skipped where WeasyPrint is missing.
- `web/e2e/family.ts`, `web/e2e/interview.spec.ts` -- add `"tr"` to the locale unions and serve the `tr` presented fixture.
- `web/e2e/turkish-journey.spec.ts` (new) -- on the stubbed API, serving the `tr` fixture:
  1. Start on `/en/`, pick Türkçe in the nav, land on `/tr/` with `lang="tr"` and `dir="ltr"`.
  2. Add relatives; the add buttons and rows show Turkish labels. After adding, every recorded preview request still carries Accept-Language `tr`.
  3. Share preview: Beta pill and note, agreement line, civil-law notice, per-row relationship text with `bdi[lang="ar"][dir="rtl"]`.
  4. Full results: the same, plus the footer Beta, with no "Calculated under" line. Every preview request carries Accept-Language `tr`.
  5. Download PDF: the request carries Accept-Language `tr`, and the download event fires.
  6. No raw keys or empty controls (`noEmptyOrRawText`).
  7. A visible Turkish string containing İ or ı renders those characters unchanged (`textContent` comparison against `messages.tr`).
  8. At 200% root font size, measured against the size before zooming, the results section grows, the card count is above 0 and unchanged, and no card clips.
- `web/e2e/accessibility.spec.ts`, `results.spec.ts`, `cases.spec.ts` -- add `tr` to the loops that cover `id` and `ms`, including a Full-results axe test in light and dark serving its fixture and waiting for loaded content. Fix real violations; never exclude rules.
- `web/src/seo/seo.test.ts`, `landing.test.tsx`, `account-form.test.tsx` -- include `tr`.
- `_bmad-output/implementation-artifacts/deferred-work.md` -- add a Story 18.5 section: native review of all AI-drafted Turkish; the owner term confirmation of 2026-12-22 (not in `copy-review.json`); the `basis.beta` pill wording; "Karı" as the confirmed wife term; the vacip vasiyet as a fiqh-only term.

**Acceptance Criteria:**
- Given the registry with `tr` published, when `npm run i18n` runs, then it prints `i18n ok` including `tr`.
- Given any page, when the user picks Türkçe, then the page is `/tr/…` with `lang="tr" dir="ltr"`; the switcher lists Türkçe with `lang="tr"`, and hreflang, the sitemap and `llms.txt` include `tr` for every indexed page.
- Given the Agree family in Turkish, when the Share preview, Full results and draft PDF are shown, then they behave as in the matrix, and the PDF downloads.
- Given Turkish, when axe runs on the Interview, tree, Share preview, Full results and account/cases pages, then there are no serious or critical violations.
- Given the Turkish catalogs, when the distinctness tests run, then every relationship term equals the owner table and no forbidden word appears.

## Spec Change Log

## Review Triage Log

### 2026-12-22 — Review pass

- layers: all five in one combined read-only codex call (tier deep, diff 294 kB); cross-story-contract: "No contract shape changed".
- verdicts: 44 findings — high 0, medium 13, low 24, false 7, maybe-false 0 (intent-alignment divergence rows are logged as findings)
- findings:
  - blind-hunter
    - `[medium]` `[defer]` privacy says saved cases cannot be deleted — faithful translation of the English source, wrong in every Locale (deferred since 18.3).
    - `[medium]` `[defer]` privacy calls the live support form "planned" — same pre-existing source text in every Locale.
    - `[low]` `[reject]` legacy server privacy text mentions advertising cookies — faithful translation of the legacy msgids in every Locale.
    - `[low]` `[reject]` landing promises an explanation for every share though successive deaths have none — mirrors the English source.
    - `[low]` `[reject]` landing disclaimer on school disagreement versus choosing a school — mirrors the English source.
    - `[low]` `[reject]` bequest proof (line 433) names only an earlier death — mirrors en "a child who died before the deceased".
    - `[medium]` `[patch]` bequest steps shorten "Vacip vasiyet" to bare "vasiyet" beside "ihtiyari vasiyet" — confirmed term used in full.
    - `[medium]` `[patch]` .po "Daughter of son gets 1/2 when she has no other sibling/s" says "no other child" — translated faithfully; other "sibling/s" msgids checked.
    - `[low]` `[patch]` estate error says "decimal point" while the example uses a comma — "ondalık ayırıcı".
    - `[low]` `[reject]` default-school notice could be misread — follows the English sentence structure; cosmetic.
    - `[low]` `[patch]` post-add Accept-Language check satisfied by the initial request — baseline count and poll added.
    - `[false]` `[reject]` pair helper does not tie pairs to rows — each Arabic bdi is looked up inside its own term's parent element.
    - `[medium]` `[defer]` long Turkish labels in fixed-height tree cards at 200% — tree layout shared by every Locale (18.3 deferral).
    - `[low]` `[reject]` civil-law bequest test checks isolated words — the text is pinned by the catalog and fixture drift tests; low value.
  - edge-case-hunter
    - `[low]` `[patch]` no post-add preview request observed — same as the baseline patch.
    - `[low]` `[reject]` the added son leaves the stub preview stale — test-shape nit; same as 18.3 and 18.4.
    - `[false]` `[reject]` pairs could appear in the wrong heir rows — see the pair-helper refutation.
    - `[low]` `[reject]` zero-size elements escape the clipping check — no such element shown; adds complexity.
    - `[low]` `[reject]` duplicate owner-table keys — the table has 31 unique keys (checked when written).
    - `[medium]` `[patch]` Malikiyya proof says babaanne for a maternal-grandmother family — "anne, babaanne veya anneanne".
    - `[medium]` `[patch]` disputed-Maliki refusal says babaanne for the same family — same fix.
    - `[medium]` `[patch]` (claim) bequest term shortened — same as the vacip vasiyet patch.
    - `[low]` `[defer]` (claim) English DRAFT watermark — pre-existing in every Locale (18.2 deferral).
    - `[low]` `[patch]` (claim) post-add check already satisfied — same as the baseline patch.
  - verification-gap
    - `[low]` `[patch]` post-edit Turkish previews unverified — baseline patch; a matching four-heir stub is rejected as in 18.3/18.4.
    - `[low]` `[reject]` Turkish school choice never reaches the browser — client rendering is Locale-agnostic and covered in English; fixtures pin the server text.
    - `[low]` `[patch]` Turkish collation of saved cases unverified — Turkish ordering case added to the cases-view sort test.
    - `[low]` `[reject]` screen and PDF formatting checked on different cases — one server formatting path; dates use `format_datetime(…, locale)`.
    - `[medium]` `[patch]` (other) grandmother mismatch reproducible from engine tests — same as the babaanne patch.
    - `[medium]` `[defer]` (other) privacy deletion text — same as the privacy deferral.
  - intent-alignment
    - `[medium]` `[defer]` Interview add buttons and rows without the Arabic term — pre-existing (18.2 deferral).
    - `[low]` `[defer]` DRAFT watermark — same as the watermark deferral.
    - `[false]` `[reject]` footer lacks the civil-law notice — basis-conditional by design; the footer carries Beta, as in every Locale.
    - `[low]` `[patch]` Turkish sorting never exercised — same as the collation patch.
    - `[false]` `[reject]` screen/PDF formatting parity — one formatting path (presentation/present.py).
    - `[low]` `[reject]` Turkish fallback lang="en" untested — the validator makes every tr key mandatory; the fallback path is tested for ur and hi.
    - `[low]` `[reject]` journey PDF download uses synthetic bytes — real PDF bytes are tested in reports/tests.py (CI with WeasyPrint).
    - `[low]` `[reject]` TRY default held back by the legacy SAR snapshot hold — a pre-existing project-wide currency writer hold, the same for every Locale.
    - `[false]` `[reject]` published before verification — CI runs the glyph check and WeasyPrint tests on this change, as for 18.2 to 18.4.
    - `[medium]` `[patch]` (terms) babaanne narrowing — same as the babaanne patch.
    - `[medium]` `[patch]` (terms) shortened vacip vasiyet — same as the bequest patch.
    - `[low]` `[reject]` (terms) "ölen her kişi" in successive-estate instructions — refers to each of several people who died, not the single deceased; no confirmed term applies.
    - `[false]` `[reject]` (terms) generic "kız kardeş" in the Akdariyya text — the rule accepts full and paternal sisters (engine/single.py:243-252), so the generic word is correct.
  - cross-story-contract
    - `[false]` `[reject]` No contract shape changed.

## Design Notes

Story 18.4's review found the same drift in both its Locales: legacy `.po` relationship labels and running text shortened confirmed terms, radd translated as "shortage", and a step-relative word used for half-siblings. The Always rules above exist to prevent each of these on the first pass.

Use plain modern standard Turkish with formal address (siz). Write classical ferâiz words only where the owner table confirms them.

## Verification

**Commands:**
- `cd web && npm run i18n` -- expected: `i18n ok` listing ar, en, fr, ur, hi, id, ms, tr
- `cd web && npm run typecheck` -- expected: exit 0
- `cd web && npm run lint` -- expected: 0 errors
- `cd web && node --import ./src/test/loader.mjs --test "src/**/*.test.{ts,tsx}"` -- expected: all pass
- `uv run python manage.py test i18n presentation reports api mawareeth --noinput --keepdb --parallel 2 --exclude-tag slow` -- expected: OK (Postgres on localhost:5432)
- `cd web && npm run build && npx playwright test e2e/turkish-journey.spec.ts e2e/indonesian-journey.spec.ts e2e/malay-journey.spec.ts e2e/accessibility.spec.ts e2e/results.spec.ts e2e/cases.spec.ts e2e/interview.spec.ts --project=chromium` -- expected: all pass
- `uv run python -m i18n.glyphs` -- expected: exit 0 in CI; locally it exits 1 with "font family … is not installed" (machine, not change)

## Auto Run Result

Status: done

**Summary.** Turkish (`tr`) is published from the registry: left-to-right, Latin digits, TRY (`₺1.234.567,50`), PDF stack Noto Sans then Noto Naskh Arabic, and `review: "pending"`, so the Beta label shows everywhere. Owner decisions (2026-12-22): the Proposed terms are confirmed (including Redd, Avl, Karı and Koca, and School names without the circumflex), and Turkish is published with Beta. The confirmed terms are used verbatim and in full across proof texts, server messages and web text; "üvey" and "red" never appear; İ and ı are preserved.

**Files changed.**
- `i18n/locales.json` -- the `tr` entry.
- `i18n/terms/tr.json` -- 201 terms, all pending.
- `locale/tr/LC_MESSAGES/django.po` + `.mo` -- 451 server messages; legacy relationship and radd msgids use the confirmed terms; `.mo` compiled with Babel.
- `web/src/i18n/messages.ts`, `public-pages.ts`, `catalog.generated.ts`, `web/public/llms.txt` -- Turkish web text, the generated module and discoverability.
- `api/contracts/preview-presented-fixtures.tr.json`, `api/tests.py`, `api/test_estate_currency.py` -- presented fixture with drift test, a presentation test, and implicit TRY for a new case.
- `reports/tests.py` -- `TurkishReportTests` (root lang/dir, Noto Sans first, Beta before the table, per-row term + Arabic, Turkish TRY format, İ ı ğ ş ö ü ç preserved; PDF bytes and extraction skipped without WeasyPrint).
- `i18n/tests.py` -- registry values for `tr`.
- `web/src/i18n/locale-distinct.test.ts` -- relationship terms equal the owner table; confirmed bequest, radd and School wording; no "üvey" or "red".
- `web/src/api/case.test.ts` -- `tr` may share only "Maliki" and "Beta" with en/id/ms (order-independent).
- `web/src/app/[locale]/cases/cases-view.test.tsx` -- saved cases sort with Turkish collation.
- `web/e2e/turkish-journey.spec.ts` -- switch to Türkçe, labels, per-row bilingual pairs, Beta, agreement line, civil-law notice, Accept-Language `tr` before and after adding a relative, PDF download, İ/ı casing, 200% zoom on results.
- `web/e2e/accessibility.spec.ts`, `results.spec.ts`, `cases.spec.ts`, `family.ts`, `interview.spec.ts`, `seo.test.ts`, `landing.test.tsx`, `account-form.test.tsx` -- `tr` in the published-Locale loops and expectations.
- `_bmad-output/implementation-artifacts/deferred-work.md` -- Story 18.5 follow-ups.

**Review findings.** One combined five-layer codex review (deep tier), 44 rows: 0 high, 13 medium, 24 low, 7 false.
- **Patched** (by entry: 3 medium, 3 low):
  - Medium: Maliki proof and refusal said babaanne where either grandmother applies (now "anne, babaanne veya anneanne"); two `.po` msgids turned "no other sibling" into "no other child"; the bequest steps shortened "vacip vasiyet" to bare "vasiyet".
  - Low: the decimal-separator wording; a baseline for the post-add Accept-Language check; a Turkish collation test.
- **Deferred** (4, in frontmatter): privacy text on deletion and support (English source); Interview without the Arabic term; DRAFT watermark and PDF proof headings; fixed-height tree cards at 200%.
- **Rejected:** wording that mirrors the English source (legacy privacy cookies, landing explanations and disclaimer, bequest proof circumstances, default-school notice); the stale stub preview, zero-size elements, duplicate table keys and isolated-word test nits; Turkish school choice in the browser (Locale-agnostic client; fixtures pin the text); formatting parity and the SAR currency hold (one formatting path; project-wide hold); synthetic PDF bytes in the journey (real PDF tests run in CI); "ölen her kişi" (several deceased, no confirmed term applies); the false rows (row pairing, footer notice, publication gates, generic sister in Akdariyya, contract shape).

**Follow-up review recommended: true.** Three medium entries were patched, all meaning errors in AI-drafted fiqh text. Named unverified risks:
- Similar meaning errors may remain in the about 1,600 drafted strings that no reviewer read in full.
- The real Turkish PDF has never been rendered on this machine; WeasyPrint, the Noto fonts and `python -m i18n.glyphs` run only in CI.

**Verification.**
- `npm run i18n` → `i18n ok: ar, en, fr, ur, hi, id, ms, tr`.
- typecheck exit 0; lint 0 errors (25 warnings, unchanged).
- web unit tests 1176/1176.
- Django `i18n presentation reports api mawareeth --exclude-tag slow` on Postgres → 1181 tests OK (20 skipped: WeasyPrint/pdftotext).
- `npm run build` OK.
- Playwright chromium: turkish-journey, indonesian-journey, malay-journey, accessibility, results, cases, interview → 655 passed.
- `python -m i18n.glyphs` not run locally (fonts not installed; CI).

**Residual risks.**
- All Turkish text apart from the owner-confirmed terms is AI-drafted and unreviewed.
- "Karı" is the confirmed wife term and may read bluntly to some users.
- The vacip vasiyet is a fiqh-only rule with no basis in Turkish civil law; the explanatory texts say so.
- `heirNumbered` reads "{heir} no. {n}", reworded to satisfy the per-Locale distinctness test.
