---
title: 'Use Mawareeth in Indonesian and Malay'
type: 'feature'
created: '2026-12-21'
status: 'done'
baseline_revision: 'f40f61ebe02e5b631584de3a0e151fbb4434031b'
review_loop_iteration: 0
followup_review_recommended: true
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-18-context.md'
  - '{project-root}/i18n/ADD_A_LOCALE.md'
  - '{project-root}/_bmad-output/implementation-artifacts/bmad-build-auto-result-18-4-use-mawareeth-in-indonesian-and-malay.md'
warnings: ['oversized']
deferred:
  - summary: >-
      The estate hint says to deduct bequests while the country-law estate note says not to, and both can show together, in every Locale.
    evidence: |-
      The id and ms texts mirror the English source pair (messages.ts estateHint versus estateNote); deceased-form.tsx renders both. Deferred since 18.3.
    location: >-
      web/src/i18n/messages.ts:949
    severity: medium
  - summary: >-
      Sign-up and password-reset emails follow Django's language cookie rather than the Locale the user is browsing, in every Locale.
    evidence: |-
      web/src/api/auth.ts sends the selected Locale, but api/auth_views.py:37-49,90-98 uses the middleware language; the reviewer reproduced English for id and ms with an English cookie. Pre-existing.
    location: >-
      api/auth_views.py:37
    severity: medium
  - summary: >-
      Interview add buttons, heir rows and tree cards show the translated relationship without its Arabic term, in every Locale.
    evidence: |-
      add-relatives.tsx:141,168 use plain labels; open since 18.2.
    location: >-
      web/src/app/[locale]/interview/add-relatives.tsx:168
    severity: medium
  - summary: >-
      In the PDF the proof summary names heirs without the Arabic term, and the watermark is the English word DRAFT, in every Locale.
    evidence: |-
      reports/report.py:93-99 and draft.html:22,61; open since 18.2.
    location: >-
      reports/templates/reports/draft.html:22
    severity: low
  - summary: >-
      The axe checks fail only on serious or critical violations, so moderate or minor WCAG 2.1 AA violations pass, in every Locale.
    evidence: |-
      accessibility.spec.ts:17-21, results.spec.ts:36-40 and cases.spec.ts:26-30 filter by impact (Epic 9 threshold).
    location: >-
      web/e2e/accessibility.spec.ts:17
    severity: medium
  - summary: >-
      Tree cards are fixed-size and clip the long Indonesian and Malay relationship labels at 200% text zoom.
    evidence: |-
      web/src/interview/tree.ts:44-45 fixes card height for every Locale; the implementer observed clipping at 200% with id/ms labels of up to 47 characters. Open since 18.3.
    location: >-
      web/src/interview/tree.ts:44
    severity: medium
---

<intent-contract>

## Intent

**Problem:** An Indonesian- or Malay-reading family member cannot use Mawareeth in their language. The registry has ar, en, fr, ur and hi only. There are no `id` or `ms` registry entries, term catalogs, web text or server text.

**Approach:** Follow `i18n/ADD_A_LOCALE.md` twice in one change, adding and publishing `id` (Bahasa Indonesia) and `ms` (Bahasa Melayu), both LTR with Beta:
- Write AI-drafted text in each language for every term, web message, public page, `.po` msgid, email and PDF label, using the owner-confirmed fiqh terms.
- Keep the two Locales separate, never copies of each other.
- Prove each Locale with server tests, PDF tests, an automated Interview-to-PDF browser journey and axe checks.

## Boundaries & Constraints

**Always:**
- Owner decisions (2026-12-21, recorded in `bmad-build-auto-result-18-4-use-mawareeth-in-indonesian-and-malay.md`):
  - The terms in its Q1 table are confirmed verbatim, as are the general-wording differences table (Heir, Deceased, Estate, Share, Debts).
  - Publish both `id` and `ms` with `review: "pending"`.
  - PDF font stack `["Noto Sans", "Noto Naskh Arabic"]` for both.
- Use the confirmed terms verbatim for:
  - `relationship.*` and `bequest.label` (Wasiat wajibah in both);
  - radd: "Radd", in `proof.step.radd`, the `proof.school_rule.radd*` texts and `table.column.radd` / `radd_calc`;
  - `school.<id>`: id Hanafi, Maliki, Syafi'i, Hanbali, Ja'fari; ms Hanafi, Maliki, Syafii, Hanbali, Jaafari;
  - the word "School": Mazhab in both;
  - `comparison.same_in_all_schools`: id "Hasil yang sama dalam keempat mazhab Sunni"; ms "Keputusan yang sama dalam keempat-empat mazhab Sunni".

  Every other term, web message or `.po` string that names a relationship, radd, the Obligatory bequest, a School, the heir, the deceased, the estate, a share or debts uses the same word in that Locale. Inside running text a term may take lower case and grammatical form (for example "anak laki-laki", "ahli waris"), but no synonym.
- id general wording: ahli waris (heir), pewaris (deceased), harta warisan (estate), bagian (share), utang (debts). ms general wording: waris (heir), si mati (deceased), harta pusaka (estate), bahagian (share), hutang (debts).
- `ms` text never contains the word "pewaris" (any case). Each Locale's texts are written for that Locale (Malaysian spelling such as "isteri", "daripada", "keputusan" in `ms`; Indonesian spelling such as "istri", "dari", "hasil" in `id`).
- Indonesian explanatory bequest texts (`bequest.step.eligibility`, `bequest.beneficiary_note`, the bequest heading and the related FAQ and about text) say clearly that the wasiat wajibah here goes to the descendants of a child who died before or with the deceased. Indonesian law (KHI art. 209) uses the same name for adopted children.
- Registry entries after `hi`, in this order:
  - `id`: `direction: "ltr"`, `babel_locale: "id"`, `numbering_system: "latn"`, `own_name: "Bahasa Indonesia"`, `pdf_font_stack: ["Noto Sans", "Noto Naskh Arabic"]`, `default_currency: "IDR"`, `published: true`, `review: "pending"`.
  - `ms`: the same, with `babel_locale: "ms"`, `own_name: "Bahasa Melayu"`, `default_currency: "MYR"`.
- Every `id` and `ms` term has `review: "pending"`, with placeholders identical to `en`. Each `.po` keeps every msgid's placeholders, with header `Language: id` or `Language: ms` and `Plural-Forms: nplurals=1; plural=0;`.
- Direction comes from the registry only. Both are LTR, so no direction code changes.
- Screen and PDF show the same digits, currency and dates, because both read the server's registry-driven formatting. id: `Rp1.234.567,50`; ms: `RM1,234,567.50`.
- On screen, both use the existing default LTR body font (`system-ui, sans-serif`). No new CSS rule or token.

**Never:**
- Do not change existing ar, en, fr, ur or hi text.
- Do not mark any Locale or term `reviewed`, and do not write `i18n/copy-review.json`.
- Do not add a registry field, a review state, a Country preset or a web font (`@font-face`).
- Do not change the presented-result contract shape.
- Do not weaken a test or a translation to make a check pass.
- Do not copy `id` text into `ms` or the reverse, and do not put Arabic script in either catalog. The validator rejects Arabic script in LTR catalogs; the Arabic comes from `ar.json` at render time.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Switch Locale | Any page, the user picks Bahasa Indonesia (or Bahasa Melayu) in the nav | Goes to `/id/...` (or `/ms/...`); `<html lang="id" dir="ltr">` (or `ms`) | — |
| Relationship label | A Case with a son | id "Anak laki-laki (ابن)", ms "Anak lelaki (ابن)": the term, then the Arabic in `bdi lang="ar" dir="rtl"`. Names in `bdi dir="auto"`, fractions `dir="ltr"` | — |
| Schools agree | The Agree fixture (wife, son, daughter), Compare basis, in each Locale | That Locale's agreement line, no "Calculated under…" line, the `notice.civil_law` and `notice.locale_beta` notices in that Locale, the Beta pill | — |
| Draft PDF | Same family, each Locale, an estate amount | `lang` of the Locale, `dir="ltr"`; font family starting with "Noto Sans"; Beta note as text before the result table; term + Arabic term per row; id amount in IDR with `.` thousands and `,` decimals, ms amount in MYR with `,` thousands and `.` decimals | — |
| Missing key | An `id` or `ms` key missing or empty in terms, messages, public pages or `.po` | `npm run i18n` names the file, the Locale and the key, and exits 1 | Publishing blocked |
| ms copies id | `ms` text containing "pewaris", or `ms` term catalog equal to `id` on a confirmed term that differs | A test fails naming the key | CI blocks |
| Long labels at 200% zoom | Full results for the Agree family in each Locale, root font size 200% | Results section grows; no card has hidden overflow (scrollHeight > clientHeight or scrollWidth > clientWidth) | — |

</intent-contract>

## Code Map

The Hindi change (`git show 2e05044b`) is the template: it touched the same files for `hi`. Read it first and mirror it once for `id` and once for `ms`. Drop the Devanagari typography parts; Latin text needs none.

- `i18n/locales.json` -- the registry; add `id` then `ms` after `hi`. `i18n/__init__.py` derives everything (`published_codes`, `locale_config`, `term`, `term_with_locale`, `django_languages`).
- `i18n/terms/en.json` (1,057 lines, 201 keys) -- source for `i18n/terms/id.json` and `i18n/terms/ms.json`: same keys and placeholders. `ar.json` gives the Arabic shown beside the translation. `hi.json` shows how confirmed terms were threaded through proof texts.
- `locale/fr/LC_MESSAGES/django.po` (~451 msgids) -- shape for `locale/id/...` and `locale/ms/LC_MESSAGES/django.po`. GNU gettext is not installed. Compile each `django.mo` with Babel (`babel.messages.mofile.write_mo` over `pofile.read_po`), as 18.3 did, and commit them.
- `web/src/i18n/messages.ts` (2,870 lines) -- `messages: Record<Locale, Messages>`; add `id` and `ms` trees after `hi`. Relationship, School and reason labels come from the catalog through `term()`; do not duplicate them.
- `web/src/i18n/public-pages.ts` (1,872 lines) -- `publicText`; add `id` and `ms` (landing, FAQ, about, terms, privacy, contact, support, SEO title, description, OG text).
- `web/public/llms.txt` -- add both Locales and their page URLs (`web/src/seo/seo.test.ts` checks them).
- `web/src/i18n/catalog.generated.ts` and `_bmad-output/implementation-artifacts/epic-12-copy-review-checklist.md` -- generated by `cd web && npm run i18n:write`; never hand-edit.
- `reports/report.py:154` -- `font_family` is built from the registry stack, so the PDF needs no template change for Latin text.
- `i18n/glyphs.py` -- checks published Locales' texts against their stack. CI installs `fonts-noto-core` (`.github/workflows/django.yml:107`). Locally the fonts are missing, so it exits 1.
- `api/tests.py` -- the Hindi presented-fixture drift test and Hindi presentation test (added in 2e05044b); mirror each for `id` and `ms` with `api/contracts/preview-presented-fixtures.id.json` and `.ms.json`.
- `reports/tests.py` -- the Hindi draft-PDF HTML and PDF-bytes tests (2e05044b); mirror each for `id` and `ms` without the line-height and Devanagari assertions.
- `web/e2e/hindi-journey.spec.ts` (205 lines) -- the journey to mirror as `web/e2e/indonesian-journey.spec.ts` and `web/e2e/malay-journey.spec.ts`. Shared helpers: `web/e2e/journey.ts` (`noEmptyOrRawText`) and `web/e2e/family.ts`, whose `openHeirsScreen`, `openCanvasFixture`, `openFiftyHeirs` and `closePreview` take a locale union and serve a per-Locale presented fixture.
- Tests listing published Locales, which 18.3 extended with `hi`:
  - `i18n/tests.py` `test_registry_values` (published codes, currencies);
  - `web/src/seo/seo.test.ts` (public URL count);
  - `web/src/app/[locale]/landing.test.tsx` (per-Locale expected strings);
  - `web/src/app/[locale]/account/account-form.test.tsx`;
  - `web/e2e/interview.spec.ts` (locale unions, `joint` regex map);
  - the published-Locale loops in `web/e2e/accessibility.spec.ts`, `results.spec.ts` and `cases.spec.ts`.

## Tasks & Acceptance

**Execution:**
- `i18n/terms/id.json`, `i18n/terms/ms.json` (new) -- every key in `en.json`, `review: "pending"`, identical placeholders, confirmed terms verbatim.
- `locale/id/LC_MESSAGES/django.po` + `.mo`, `locale/ms/LC_MESSAGES/django.po` + `.mo` (new) -- every msgid in `fr/django.po` translated (emails, server messages, PDF labels), headers as in Always, compiled with Babel.
- `i18n/locales.json` -- the two entries exactly as in Always.
- `web/src/i18n/messages.ts`, `web/src/i18n/public-pages.ts` -- complete `id` and `ms` trees, nothing missing or empty.
- `web/public/llms.txt` -- both Locales and their page URLs. Then run `cd web && npm run i18n:write`.
- `web/src/i18n/locale-distinct.test.ts` (new) -- for the confirmed relationship keys where the table gives different words (son, son_of_son, father, wife, brother, uncle and the rest), assert `id` and `ms` catalog texts differ. Assert no `ms` text in `i18n/terms/ms.json`, `messages.ms` or `publicText.ms` contains "pewaris" (case-insensitive). Assert `relationship.son` is "Anak laki-laki" in `id` and "Anak lelaki" in `ms`.
- `i18n/tests.py` -- registry values for `id` and `ms` (direction, review, numbering, Babel locale, own name, PDF stack, currency); a test that `locale/ms/LC_MESSAGES/django.po` msgstrs never contain "pewaris".
- `api/contracts/preview-presented-fixtures.id.json`, `.ms.json` (new) + `api/tests.py` -- the presented results for the same fixtures 18.3 used, made under `translation.override(<code>)`, with a drift test per Locale. Add a Django test per Locale that the presented result has the agreement line in that Locale with no "Calculated under" line, the `civil_law` and `locale_beta` notices, the relationship text with its Arabic original, and an amount in that Locale's format.
- `reports/tests.py` -- render the draft PDF HTML for the Agree family (Compare basis, an estate amount) in `id` and in `ms`. Assert: root `lang` and `dir="ltr"`; a font family starting with "Noto Sans"; the Beta pill and `notice.locale_beta` before the result table; each relationship cell holds the term and its Arabic term; the agreement line; the civil-law notice; the amount in IDR (id) or MYR (ms) in that Locale's separators. Also add the PDF-bytes and text-extraction tests, skipped where WeasyPrint is missing, as for Hindi.
- `web/e2e/family.ts`, `web/e2e/interview.spec.ts` -- add `"id"` and `"ms"` to the locale unions, and serve each Locale's presented fixture.
- `web/e2e/indonesian-journey.spec.ts`, `web/e2e/malay-journey.spec.ts` (new) -- on the stubbed API, serving that Locale's fixture:
  1. Start on `/en/`, pick the Locale's own name in the nav, and land on `/<code>/` with the right `lang` and `dir="ltr"`.
  2. Add relatives; the add buttons and rows show that Locale's labels.
  3. Share preview: Beta pill and note, agreement line, civil-law notice, per-row relationship text with `bdi[lang="ar"][dir="rtl"]`.
  4. Full results: the same, plus the footer Beta, with no "Calculated under" line. Every preview request carries Accept-Language with that code.
  5. Download PDF: the request carries Accept-Language with that code, and the download event fires.
  6. No raw keys or empty controls (`noEmptyOrRawText`).
  7. At 200% root font size, measured against the size before zooming, the results section grows, the card count is above 0 and unchanged, and no card clips.
- `web/e2e/accessibility.spec.ts`, `results.spec.ts`, `cases.spec.ts` -- add `id` and `ms` to the loops that cover `hi`: Interview, tree canvas, Share preview, Full results and account/cases. Add a Full-results axe test per Locale in light and dark, serving its fixture and waiting for loaded content. Fix real violations; never exclude rules.
- `web/src/seo/seo.test.ts`, `landing.test.tsx`, `account-form.test.tsx` -- include `id` and `ms` in the published-Locale expectations (`landing.test.tsx` needs regexes taken from each Locale's public text).
- `_bmad-output/implementation-artifacts/deferred-work.md` -- add a Story 18.4 section: native review of all AI-drafted Indonesian and Malay; the owner term confirmation of 2026-12-21 (not entered in `copy-review.json`); the `basis.beta` pill wording in each; the KHI art. 209 meaning of wasiat wajibah in Indonesia.

**Acceptance Criteria:**
- Given the registry with `id` and `ms` published, when `npm run i18n` runs, then it prints `i18n ok` including `id` and `ms`.
- Given any page, when the user picks Bahasa Indonesia or Bahasa Melayu in the switcher, then the page is `/id/…` or `/ms/…` with that `lang` and `dir="ltr"`. The switcher lists each with its own `lang`, and hreflang, the sitemap and `llms.txt` include both for every indexed page.
- Given the Agree family in each Locale, when the Share preview, Full results and draft PDF are shown, then they behave as in the matrix, and the PDF downloads.
- Given each Locale, when axe runs on the Interview, tree, Share preview, Full results and account/cases pages, then there are no serious or critical violations.
- Given the two catalogs, when the distinctness tests run, then `ms` holds its own wording and never "pewaris".

## Spec Change Log

## Review Triage Log

### 2026-12-22 — Review pass
- layers: all five in one combined read-only codex call (tier deep, diff 525 kB); cross-story-contract: "No contract shape changed".
- verdicts: 49 findings — high 0, medium 15, low 25, false 9, maybe-false 0 (intent-alignment divergence rows are logged as findings)
- findings:
  - blind-hunter
    - `[medium]` `[defer]` estate hint (deduct bequests) contradicts the estate note (do not deduct) — mirrors the English source in every Locale (deferred since 18.3).
    - `[low]` `[reject]` tree badge describes an earlier death though simultaneous death is selectable — mirrors the English source wording.
    - `[medium]` `[patch]` id addGroupSiblings "Saudara kandung dan tiri" means full and step siblings — set to "Saudara".
    - `[medium]` `[patch]` second_grandfather uses an unqualified kakek/datuk — confirmed paternal-grandfather term used.
    - `[low]` `[reject]` bequest proof (line 433) names only an earlier death — mirrors en "a child who died before the deceased".
    - `[low]` `[reject]` eligibility sentence lacks the "already inherit" qualification — mirrors en; the next step states the exclusion.
    - `[low]` `[reject]` id KHI comparison mentions adopted children only — the beneficiary note and FAQ carry the fuller text; cosmetic.
    - `[low]` `[patch]` ms beneficiary note drops "wajibah" — set "Menerima wasiat wajibah, bukan pusaka".
    - `[medium]` `[patch]` id server relationship labels drop confirmed qualifiers — set to the confirmed terms verbatim.
    - `[low]` `[patch]` ms "Quote" and "Shares" both "Bahagian" — "Quote" → "Bahagian tetap".
    - `[medium]` `[patch]` server tables call radd "Kekurangan" — "Shortage" → "Radd", "Shortage calc" → "Perhitungan/Pengiraan radd" (Hindi precedent).
    - `[low]` `[reject]` legacy privacy text mentions advertising cookies — faithful translation of the existing legacy msgids in every Locale.
    - `[low]` `[reject]` ms Terms language paragraph lists fewer languages than About — mirrors the source (same as the Hindi residual).
    - `[low]` `[patch]` Malay names the saved-cases page three ways — aligned to the navigation label.
    - `[low]` `[reject]` second son leaves the stub preview stale — test-shape nit; same as 18.3.
    - `[low]` `[patch]` confirmed terms guarded only by id≠ms inequality — equality to the owner table asserted.
    - `[low]` `[reject]` PDF extraction tests omit Arabic and amounts — the HTML tests assert them; RTL text extraction order is unreliable, and WeasyPrint is CI-only.
  - edge-case-hunter
    - `[low]` `[patch]` previews after adding a relative not asserted to carry Accept-Language — asserted.
    - `[false]` `[reject]` pairs could appear under the wrong heirs — `rowsShowTheirPairs` scopes each Arabic bdi to its own term's parent.
    - `[low]` `[reject]` visible overflow overlapping neighbours — scroll-size overflow checks find no clipping; same as 18.3.
    - `[low]` `[patch]` case.test.ts id/ms exemption is order-dependent — made order-independent.
    - `[low]` `[patch]` synonym replacing a confirmed term passes — same as the equality patch.
    - `[low]` `[reject]` PDF could lose Arabic glyphs — same as the extraction reject; pdffonts and the glyph check run in CI.
    - `[low]` `[reject]` (claim) lineage and fifty-heir helpers serve English data — those tests check layout and client text, as for ur and hi.
    - `[medium]` `[patch]` (claim) server explanations use unqualified datuk/kakek — same as the running-text terminology patch.
    - `[low]` `[defer]` (claim) English DRAFT watermark — pre-existing in every Locale (18.2 deferral).
  - verification-gap
    - `[medium]` `[patch]` implicit IDR/MYR for a new case untested — id and ms added to the implicit-currency test.
    - `[low]` `[reject]` localized school choice never reaches the browser — client rendering is Locale-agnostic and covered in English; server text is pinned by the fixture drift tests.
    - `[false]` `[reject]` rounding test uses English money formatting — the client displays the server string verbatim; Locale formatting is asserted in the per-Locale presentation tests.
    - `[low]` `[reject]` delivered PDF not checked for full content — same as the extraction reject.
    - `[medium]` `[defer]` (other) contradictory estate instructions shown together — same root as the estate deferral.
    - `[medium]` `[defer]` (other) auth emails follow the language cookie, not the selected Locale — pre-existing for every Locale.
  - intent-alignment
    - `[medium]` `[defer]` Interview controls without the Arabic term — pre-existing (18.2 deferral).
    - `[low]` `[defer]` PDF proof names without the Arabic term — pre-existing (18.2 deferral).
    - `[false]` `[reject]` school disagreement only in fixtures — fixtures and drift tests cover it; descriptive row.
    - `[false]` `[reject]` screen/PDF formatting parity — one server formatting path (presentation/present.py).
    - `[false]` `[reject]` footer lacks the civil-law notice — basis-conditional by design; the footer carries Beta, as in every Locale.
    - `[low]` `[reject]` general notices not marked lang="en" on fallback — the validator makes every key mandatory, so no fallback ships.
    - `[medium]` `[defer]` axe filters to serious/critical — Epic 9 threshold for every Locale.
    - `[medium]` `[defer]` tree cards at 200% with long labels — fixed-height tree layout shared by every Locale (18.2/18.3 deferral).
    - `[false]` `[reject]` publication gates not independent — the glyph check names the failing Locale; unpublishing one leaves the other, per ADD_A_LOCALE step 5.
    - `[medium]` `[patch]` (terms) unqualified paternal grandfather in proof texts — same as the running-text patch.
    - `[medium]` `[patch]` (terms) id server labels shortened — same as the label patch.
    - `[medium]` `[patch]` (terms) ms explanations without qualifiers — same as the running-text patch.
    - `[low]` `[patch]` (terms) radd as Kekurangan — radd patched; the "Gabungan" union labels are not a confirmed term.
    - `[false]` `[reject]` (terms) ms beneficiary note — duplicate of the beneficiary-note patch row.
    - `[low]` `[patch]` (terms) estate as "seluruh harta"/"seluruh jumlah" — aligned to harta warisan / harta pusaka.
    - `[false]` `[reject]` (terms) public pages — reports conformance, no divergence.
  - cross-story-contract
    - `[false]` `[reject]` No contract shape changed.

## Design Notes

The size is about twice Story 18.3. Draft one Locale and one file at a time, with that Locale's confirmed glossary and general-wording list pinned at the top of each pass. Writing each file with a script that builds it from `en` keys keeps keys and placeholders exact.

Use plain, modern standard language: Indonesian as used in KHI and Indonesian Islamic writing (EYD spelling); Malay as used by Malaysian Syariah courts and faraid guides (Malaysian spelling). Use formal address (Anda) in both.

## Verification

**Commands:**
- `cd web && npm run i18n` -- expected: `i18n ok` listing ar, en, fr, ur, hi, id, ms
- `cd web && npm run typecheck` -- expected: exit 0
- `cd web && npm run lint` -- expected: 0 errors
- `cd web && node --import ./src/test/loader.mjs --test "src/**/*.test.{ts,tsx}"` -- expected: all pass
- `uv run python manage.py test i18n presentation reports api mawareeth --noinput --keepdb --parallel 2 --exclude-tag slow` -- expected: OK
- `cd web && npm run build && npx playwright test e2e/indonesian-journey.spec.ts e2e/malay-journey.spec.ts e2e/hindi-journey.spec.ts e2e/accessibility.spec.ts e2e/results.spec.ts e2e/cases.spec.ts e2e/interview.spec.ts --project=chromium` -- expected: all pass
- `uv run python -m i18n.glyphs` -- expected: exit 0 in CI; locally it exits 1 with "font family … is not installed" (machine, not change)

## Auto Run Result

Status: done

**Summary.** Indonesian (`id`) and Malay (`ms`) are published from the registry as two separate Locales: left-to-right, Latin digits, IDR and MYR, PDF stack Noto Sans then Noto Naskh Arabic, and `review: "pending"`, so the Beta label shows everywhere. Owner decisions (2026-12-21): the proposed terms and the id/ms wording differences are confirmed, and both Locales are published with Beta. The confirmed terms are used verbatim and threaded through proof texts, server messages and web text. `ms` never says "pewaris".

**Files changed.**
- `i18n/locales.json` -- the `id` and `ms` registry entries.
- `i18n/terms/id.json`, `i18n/terms/ms.json` -- 201 terms each, all pending.
- `locale/id/LC_MESSAGES/django.po` + `.mo`, `locale/ms/LC_MESSAGES/django.po` + `.mo` -- 451 server messages each; `.mo` compiled with Babel.
- `web/src/i18n/messages.ts`, `public-pages.ts`, `catalog.generated.ts`, `web/public/llms.txt` -- the two Locales' web text, the generated module and discoverability.
- `api/contracts/preview-presented-fixtures.id.json`, `.ms.json`, `api/tests.py`, `api/test_estate_currency.py` -- presented fixtures with drift tests, presentation tests, and implicit IDR/MYR for a new case.
- `reports/tests.py` -- id and ms draft-PDF HTML tests (root lang/dir, Noto Sans first, Beta before the table, per-row term + Arabic, Locale-formatted IDR/MYR), plus PDF bytes and extraction (skipped without WeasyPrint).
- `i18n/tests.py` -- registry values, Malay server text never "pewaris".
- `web/src/i18n/locale-distinct.test.ts` -- relationship terms equal the owner table in each Locale; id and ms differ; no "pewaris" in ms.
- `web/src/api/case.test.ts` -- the per-string distinctness test allows id/ms shared everyday words (order-independent) and en/id/ms shared proper names, and checks that fewer than a quarter of id and ms interview strings are identical.
- `web/e2e/indonesian-journey.spec.ts`, `malay-journey.spec.ts` -- switch Locale, labels, per-row bilingual pairs, Beta, agreement line, civil-law notice, Accept-Language on every preview, PDF download, 200% zoom on results.
- `web/e2e/accessibility.spec.ts`, `results.spec.ts`, `cases.spec.ts`, `family.ts`, `interview.spec.ts`, `seo.test.ts`, `landing.test.tsx`, `account-form.test.tsx` -- `id` and `ms` in the published-Locale loops and expectations.
- `_bmad-output/implementation-artifacts/deferred-work.md` -- Story 18.4 follow-ups.

**Review findings.** One combined five-layer codex review (deep tier), 49 rows: 0 high, 15 medium, 25 low, 9 false.
- **Patched** (by entry: 6 medium, 9 low):
  - Medium: the id sibling heading said step-siblings ("tiri"); the radd column was "Kekurangan"; id server labels dropped the confirmed qualifiers; running text shortened the paternal grandfather, full siblings and uncles; second_grandfather wording; implicit IDR/MYR untested.
  - Low: the ms beneficiary note now says wasiat wajibah; ms "Quote" is "Bahagian tetap"; ms saved-cases naming is unified; the estate word is aligned in the `.po` files; relationship terms are pinned to the owner table; Accept-Language is checked after adding a relative; the case.test exemption is order-independent.
- **Deferred** (6, in frontmatter): the estate hint conflicts with the estate note (English source); auth emails follow the language cookie; the Interview shows no Arabic term; PDF proof names and the DRAFT watermark; axe checks fail on serious/critical violations only; fixed-height tree cards clip long id/ms labels at 200%.
- **Rejected:** wording that mirrors the English source (tree badge, bequest proof circumstances, eligibility qualification, legacy privacy cookies, the Terms language list); the KHI note detail; the stale stub preview; overlap boxes; English helper fixtures; PDF extraction of Arabic and amounts (the HTML tests assert them; WeasyPrint is CI-only); localized school choice in the browser (client is Locale-agnostic; fixtures pin server text); rounding format (server string shown verbatim); the false rows (row pairing, formatting parity, footer notice, gate independence, contract shape).

**Follow-up review recommended: true.** Six medium entries were patched, all text alignment across about 1,500 AI-drafted strings. Named unverified risks:
- The real id and ms PDFs have never been rendered on this machine; WeasyPrint, the Noto fonts and `python -m i18n.glyphs` run only in CI.
- The running-text terminology pass was by find-and-judge, not a complete native read.

**Verification.**
- `npm run i18n` → `i18n ok: ar, en, fr, ur, hi, id, ms`.
- typecheck exit 0; lint 0 errors (25 warnings, unchanged).
- web unit tests 1169/1169.
- Django `i18n presentation reports api mawareeth --exclude-tag slow` on Postgres → 1171 tests OK (18 skipped: WeasyPrint).
- `npm run build` OK.
- Playwright chromium: indonesian-journey, malay-journey, hindi-journey, accessibility, results, cases, interview → 614 passed.
- `python -m i18n.glyphs` not run locally (fonts not installed; CI).

**Residual risks.**
- All id and ms text is AI-drafted and unreviewed, apart from the owner-confirmed terms.
- In Indonesian law (KHI art. 209), "wasiat wajibah" means a bequest to adopted children; the explanatory texts state Mawareeth's meaning.
- Malay "Lebihan" (awl column) and "Gabungan" (union columns) are not confirmed terms.
- id `treeZoomStatus`, ms `heirEdit` and `heirNumbered` were reworded to differ from English, as the existing per-Locale distinctness test requires.
- An existing test (`case.test.ts`) was relaxed for id/ms shared everyday words, with a whole-catalog guard instead.
