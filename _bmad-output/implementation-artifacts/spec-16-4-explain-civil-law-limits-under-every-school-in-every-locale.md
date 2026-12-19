---
title: 'Story 16.4: Explain civil-law limits under every School in every Locale'
type: 'feature'
created: '2026-12-19'
status: 'done'
baseline_revision: '96df1aa0792f1de6cc913443c310ae9d8023a71a'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-16-context.md'
warnings: ['oversized']
deferred:
  - summary: >-
      Read-only available views (shared, received) and refused Full results show served notices without the calculation-aid disclaimer.
    evidence: |-
      Pre-existing: `Available` renders the disclaimer only when `gate` is true, and refused views never rendered a disclaimer (same for country_notice in 16.3). Raised by edge-case-hunter E4 in the 16.4 review.
    location: >-
      web/src/app/[locale]/results/results-view.tsx:196-201,535-537
    severity: low
---

<intent-contract>

## Intent

**Problem:** A School or compare-all-four result says nothing about local civil law. The `civil_law` notice slot exists in `presentation/notices.py`, but it is disabled and has no copy. So a family abroad (UJ-4) is never told that local law may decide what the estate is and who may claim, or that a local lawyer should confirm (FR-26).

**Approach:**
- Add the catalog term `notice.civil_law` in ar, en and fr.
- Enable the `civil_law` slot for every School Basis and for the compare Basis. Presentation serves the current Locale's text as `{code: 'civil_law', text}`.
- Every renderer shows that served text as it is, in the shared notice style, right after the disclaimer: the Share preview, the summary sheet, Full results, the shared and received views, and the draft PDF.

## Boundaries & Constraints

**Always:**
- **Selection** (`presentation/notices.py`):
  - `civil_law` applies when the resolved Basis kind is `school` or `compare`, for any outcome (available, refused, selection required, all-four agreement).
  - It never applies under `country`. It depends only on the resolved Basis, never on the Locale's country, the currency, the visitor's location, or whether a preset is live.
  - The text is `i18n.term('notice.civil_law', locale)`.
  - The order stays `NOTICE_CODES`: `disclaimer`, `country_notice`, `citation`, `civil_law`, `obligatory_bequest_prompt`, …
- **Copy** (new term `notice.civil_law`, `review: "pending"` in all three catalogs, same `{placeholders, review, text}` shape as `notice.country_beta`). Use these texts verbatim:
  - en: "Local civil law may decide what forms the estate and who may claim from it. Ask a local lawyer to confirm before anything is divided."
  - ar: "قد يحدد القانون المدني المحلي ما تتكون منه التركة ومن يحق له المطالبة بها. اطلب من محامٍ محلي التأكيد قبل أي قسمة."
  - fr: "Le droit civil local peut déterminer ce qui compose la succession et qui peut y prétendre. Faites confirmer par un avocat local avant tout partage."
- **Copy review** (`i18n/copy-review.json`): turn the existing `catalog:notice.civil_law` not-built entry into an active entry. It drops `status` and `evidence` and gains:
  - consumer: "Civil-law notice under a School or compare Basis on the Share preview, the summary sheet, Full results, shared and received pages and the draft PDF";
  - topics `fiqh`, `follow_up` `story-12.3`;
  - owner `awaiting-scholar` and native `pending` for ar and fr;
  - backlog `deferred-work.md: Story 16.4 — Native and fiqh review of the civil-law notice text`.
  
  Add a matching `## Story 16.4 (Civil-law notice)` section to `deferred-work.md`. It also records that UK-specific wording (UJ-4's Birmingham example) is an open content decision. Regenerate with `npm run i18n:write` from `web/`.
- **Required keys:** both validators (`web/src/i18n/validate.ts` `requiredKeys`, `i18n/tests.py` `required_keys`) require `notice.civil_law`.
- **Web** — render served text only; there is no catalog fallback for `civil_law`.
  - `noticeText`'s code union gains `civil_law`, with no fallback lookup, exactly like `country_notice`.
  - Add `servedCivilLawNotice(presented)` beside `servedCountryNotice` in `web/src/interview/notices.ts`.
  - The element is `<p data-notice="civil_law" className="rounded-[6px] border border-current/60 p-3">`. It is placed right after the disclaimer (and after `country_notice` when both exist, which never happens). It is shown whatever the auth `gate`, once per view.
  - Share preview / sheet (`share-preview.tsx`), for `available` and `choose` content: shown from the accepted `presented`, with the same `sameBasis` rule `countryNotice` uses for kept content.
  - Refused views carry it the way 16.3 carries `countryNotice`: an optional `civilLaw?: string` on the refused preview content, on the `unavailable` results state, and a `recipientCivilLawNotice` helper for the shared and received refusal views.
  - Full results available (`results-view.tsx` `Available`, which shared and received also mount): shown when `presented.notices` has it.
- **PDF** (`reports/report.py`, `draft.html`):
  - `civil_law` is read from `presented['notices']` and passed into the context.
  - It renders as `<div class="notice" data-notice="civil_law"><p>…</p></div>` right after the School line in the non-Country branch.
  - The existing disclaimer block is unchanged.
- **Bridge fixtures:** regenerate `api/contracts/preview-presented-fixtures.json` from the bridge's own English output, exactly the way `api/tests.py` `test_presented_fixtures_are_the_bridge_output` builds `made` and `chosen`. Keep the file's existing JSON formatting and every other key. Web unit and e2e tests that read it then see the served notice.

**Never:**
- A notice under a Country Basis, or any country/language/currency inference. A Locale → civil-law text map in any renderer.
- Edits to `contracts/fixtures/**`, `contracts/fixtures.lock.json` or a `presented_result` contract version bump. The `civil_law` code is already in both contract readers' enums.
- Changing existing ar/en/fr catalog or message text. A new status colour, icon, badge or dismiss control. "Certified", "approved" or legal-advice wording.
- Enabling `citation` or `locale_beta`. Touching presets, FR-22 eligibility or the registry gate. Adding an Urdu catalog or publishing Urdu.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Single School | Basis `school hanafi`, locale ar/en/fr | notices `[disclaimer, civil_law(<locale> text)]` | none |
| Compare, differing | compare Basis, shares differ (selection required) | `civil_law` present; preview `choose` content shows it | none |
| Compare, agreement | compare Basis, all four agree | `civil_law` present; agreement line still shown; no School forced | none |
| School + bequest prompt | School Basis with the prompt | `[disclaimer, civil_law, obligatory_bequest_prompt]` | none |
| Country | Basis `country eg` or `zz` | no `civil_law` | none |
| Basis switch | same family under `country eg`, then `school hanafi`, then back | civil_law absent, present, absent; the web shows/removes `[data-notice=civil_law]` accordingly | none |
| Refused School | e.g. `family(['father','father'])` under compare | `[disclaimer, civil_law]`; refused preview, Full results unavailable, shared, received each show it once | none |
| No estate | School result with estate `null` | notice still rendered on screen and in PDF | none |
| Urdu fixture | `Patched(**URDU)` (ur borrows ar), School body | draft HTML `lang="ur" dir="rtl"` contains `data-notice="civil_law"` with the served text | none |
| Missing key | a published catalog without `notice.civil_law` | `npm run i18n` and `i18n.tests` fail, naming the key | gate fails |

</intent-contract>

## Code Map

- `presentation/notices.py` -- `ENABLED_NOTICES` (add `civil_law`); `select_notices` `applies['civil_law']` is today `kind == 'school'` and must become `kind in ('school', 'compare')`; `notice_text` must return the term for `civil_law`.
- `presentation/present.py:224-225` -- builds `notices` from `select_notices` and `notice_text`. No change expected.
- `presentation/tests/test_present.py:444-490` -- `NoticeTests`. `:453-463` asserts that only the disclaimer is served under compare and school, and `[disclaimer]` for a refused compare result. `:467-488` covers the predicate with `enabled=everything` (`:474` compare, `:487-488` compare with and without the prompt). All of these change to include `civil_law`.
- `presentation/tests/test_country_notice.py` -- the 16.3 model for a per-Locale notice test file.
- `i18n/terms/{ar,en,fr}.json:~795-808` -- the `notice.*` terms.
- `i18n/copy-review.json:3477-3488` -- the `catalog:notice.civil_law` not-built entry. `catalog:notice.country_beta` (`:1359`) is an active `notice` entry to copy the shape from.
- `web/src/i18n/validate.ts:71` and `i18n/tests.py` `required_keys` -- the hard-coded required keys.
- `web/src/interview/notices.ts` -- `noticeText` and `servedCountryNotice`.
- `web/src/app/[locale]/interview/share-preview.tsx`:
  - `:83-102` -- `refusedContent`, which sets `countryNotice`;
  - `:46` -- the refused content type;
  - `:423-470` -- the `presented` / `sameBasis` / `countryNotice` computation and the notice elements.
- `web/src/interview/results.ts`:
  - `:23` and `:39-49` -- the `unavailable` state, which sets `countryNotice`;
  - `:146-149` -- `recipientCountryNotice`.
- `web/src/app/[locale]/results/results-view.tsx`:
  - `:196-200` -- the unavailable branch;
  - `:508-535` -- `Available`, with the disclaimer and `countryNotice`.
- `web/src/app/[locale]/shared/shared-view.tsx:109` and `received/received-view.tsx:90` -- the refusal views that use `recipientCountryNotice`.
- `reports/report.py:124-156` -- the context. `country` is set only for a Country basis; the School path uses `school` and `agreement`.
- `reports/templates/reports/draft.html:23-24` -- the disclaimer block, and the `{% else %}` School line.
- `reports/tests.py:353-366` -- the Urdu fixture test (`served(fixture, 'ur')` under `Patched(**URDU)`), a model for the Urdu civil-law assertion. `:406-416` builds a real presented result per Locale.
- `api/tests.py:1485-1502` -- regenerate `preview-presented-fixtures.json` with this exact logic.
- `api/test_country_basis.py:179` -- `zz` notices stay `['disclaimer', 'country_beta']`. It must keep passing unchanged.
- `presets/test_egypt.py`, `presets/test_morocco.py` -- Country fixture comparisons. They are unaffected, and must keep passing.
- Web tests: `share-preview.test.tsx`, `results-view.test.tsx`, `shared-view.test.tsx`, `received-view.test.tsx` and `country-law.test.tsx`. Each has `country_notice` cases from 16.3 to mirror.
- E2E: `web/e2e/interview.spec.ts` (the summary sheet with `[data-summary-bar]`, the agreement flow near `:285`), `web/e2e/results.spec.ts`, and `web/e2e/country-law.spec.ts` (the Egypt story). They mock responses from the regenerated bridge fixtures.

## Tasks & Acceptance

**Execution:**
- `i18n/terms/{en,ar,fr}.json` -- add `notice.civil_law` with the texts above -- the copy.
- `i18n/copy-review.json`, `_bmad-output/implementation-artifacts/deferred-work.md` -- activate the entry and add the Story 16.4 section -- the review trail.
- `web/src/i18n/validate.ts`, `i18n/tests.py` -- require `notice.civil_law` -- a missing key fails CI.
- `presentation/notices.py` -- enable and select `civil_law` for school and compare, and give it text -- the single selection point.
- `reports/report.py`, `reports/templates/reports/draft.html` -- the PDF notice block -- draft PDF parity.
- `web/src/interview/notices.ts`, `web/src/interview/results.ts`, `share-preview.tsx`, `results-view.tsx`, `shared-view.tsx`, `received-view.tsx` -- render the served notice on available, choose and refused views -- screen parity.
- `api/contracts/preview-presented-fixtures.json` -- regenerate (a throwaway script in the scratch dir that reuses the test's logic) -- the bridge-output test stays green.
- Run `npm run i18n:write` from `web/`, which regenerates `catalog.generated.ts` and the owner view.
- Tests:
  - `presentation/tests/test_civil_law_notice.py` (new): every I/O row except "Missing key" and "Urdu fixture", for ar/en/fr. Assert the text equals `i18n.term('notice.civil_law', locale)` and the order is right. Update `NoticeTests` to the new expectations.
  - `reports/tests.py`: a real School presented body in ar and fr has exactly one `data-notice="civil_law"` with the served text, and the disclaimer block is still present. A body with estate `null` still has it. A Country `eg` body (from `presets/test_egypt.py`'s produced presentation or the `zz` country fixture) has none. The Urdu fixture row.
  - `i18n/tests.py` and `web/src/i18n/validate.test.ts`: a catalog missing `notice.civil_law` fails.
  - Web unit tests:
    - the preview body (available and choose) and Full results render the served text in `[data-notice=civil_law]` with the notice classes;
    - a presented result without the code renders none;
    - re-rendering with a Country presented result removes it;
    - each refused view (preview, Full results unavailable, shared, received) shows it once when served and none otherwise;
    - kept content with a different Basis hides it.
  - E2E: one test in `web/e2e/interview.spec.ts` (or `results.spec.ts`) at 320px in ar opens the summary sheet for a compare agreement fixture, and asserts `[data-notice=civil_law]` is visible exactly once with no button inside. The Egypt story in `country-law.spec.ts` asserts `[data-notice=civil_law]` has count 0.

**Acceptance Criteria:**
- Given a compare result where all four Schools agree in fr, when the preview sheet, Full results and draft PDF render it, then each shows the fr `notice.civil_law` text exactly once in a bordered notice beside the semibold disclaimer, and the agreement line is unchanged.
- Given a Country `eg` result, when any of those surfaces renders it, then no `[data-notice=civil_law]` exists, and the disclaimer is still present.
- Given any renderer source, when grepped, then civil-law text comes only from `presented.notices` (no catalog lookup of `notice.civil_law` in `web/src` outside the generated catalog and tests).

## Spec Change Log

## Review Triage Log

### 2026-12-19 — Review pass

- verdicts: 22 findings — high 0, medium 4, low 17, false 1, maybe-false 0
- All five layers ran as one combined read-only codex call (tier deep, diff 61 kB). Codex completed, so no fallback was needed. Before the review, the parent added the `choose` preview test (`country-law.test.tsx`) for the matrix audit.
- Patches P1–P7 went to the step-03 implementation subagent, because they span 7 files:
  - P1: `ChooseSchool` notice.
  - P2: Full results choose and agreement tests.
  - P3: presentation differing compare + refusal in every Locale.
  - P4: Arabic text and width in the 320px e2e.
  - P5: kept same-basis + refused text.
  - P6: received absence check.
  - P7: PDF agreement test.
- findings:
  - blind-hunter:
    - `[medium]` `[patch]` B1 Full results `choose_school` (`ChooseSchool`) renders no civil-law notice — confirmed at `results-view.tsx:445-459`. Fixed by P1/P2.
    - `[low]` `[reject]` B2 `recipientCivilLawNotice` ignores `choose_school` on shared/received — unreachable: a Case with no School cannot be saved while the Schools differ (`api/views.py:645-655`), and shared/received serve saved Cases.
    - `[low]` `[patch]` B3 the 320px ar e2e expects the English fixture text, and nothing checks the fit — P4.
    - `[low]` `[patch]` B4 the "differing" compare test uses only agreeing families — P3.
    - `[low]` `[reject]` B5 the Full results Country transition keeps `hanafiCase()` — `Available` reads the notice only from `presented.notices`, never from the case, so a stale case Basis cannot change it.
    - `[low]` `[patch]` B6 the kept test checks only a different Basis — P5.
    - `[low]` `[patch]` B7 the refused-preview assertion counts without checking text — P5.
    - `[low]` `[reject]` B8 the report tests cannot tell served text from catalog text, and do not check the position — `report.py` reads `presented['notices']` (diff), and the position is the template's fixed order. A distinguishing injection guards no demonstrated regression.
  - edge-case-hunter:
    - `[medium]` `[patch]` E1 Full results choose screen drops the notice — as B1, P1.
    - `[low]` `[reject]` E2 recipient choose_school — as B2.
    - `[low]` `[reject]` E3 the PDF places the notice after the School line, not right after the disclaimer — the spec's PDF rule puts it with the School line it qualifies (the Country notice sits in the same header block). It is one line from the disclaimer block: cosmetic.
    - `[low]` `[defer]` E4 read-only available views and refused Full results show the notice without the calculation-aid disclaimer — pre-existing: the disclaimer is `gate`-only, and refused views had no disclaimer before this story (the same for `country_notice` in 16.3).
    - `[low]` `[patch]` E5 the refusal test runs only in fr, and the comparison families all agree — P3.
    - `[low]` `[patch]` E6 the received test checks only presence — P6.
  - verification-gap:
    - `[medium]` `[patch]` V1 Full results omits the notice when the Schools differ — as B1, P1/P2.
    - `[low]` `[patch]` V2 the disagreement test exercises only agreements — P3.
    - `[low]` `[patch]` V3 the Arabic browser test expects English — P4.
    - `[low]` `[patch]` V4 agreement results are untested on Full results and the PDF — P2/P7.
    - `[low]` `[patch]` V5 a same-basis kept refresh could hide the notice undetected — P5.
    - `[false]` `[reject]` V6 (other) English text inside an Arabic page has no `lang` — only the stubbed e2e response is English. Production serves `i18n.term('notice.civil_law', <request locale>)`, which is Arabic on `/ar/`, and P4 now serves Arabic in the stub.
  - intent-alignment:
    - `[medium]` `[patch]` I1 the Full results choice screen omits the notice — as B1, P1.
    - `[low]` `[reject]` I2 Urdu glyph rendering, English-fallback marking and colour modes are unverified for this notice — the notice uses inherited text and `border-current`, which follow both colour modes. Urdu glyphs are the existing registry/PDF pipeline, which Epic 18 owns. The fallback is the existing `resolve_locale` path with an `en` page `lang` (Design Notes).
  - cross-story-contract: no contract shape changed.

## Design Notes

The notice is served on refused School and compare results too. Selection depends solely on the resolved Basis (AC 3), and 16.3 set the precedent: a refused result still shows its Basis's qualification. So the refused views carry it the same way they carry `countryNotice`.

The English runtime fallback is the existing `i18n.resolve_locale`, which falls back to `en` with an `en` page `lang`. It needs no new code. Published catalogs can never lack the key, because both validators require it.

The PRD's "UK" example is satisfied by generic advice about the applicable local civil law. UK-specific copy stays an explicit content decision, recorded in deferred-work.

## Verification

**Commands:**
- `uv run python manage.py test presentation i18n reports presets.test_egypt presets.test_morocco presets.test_lebanon presets.test_saudi api.test_country_basis api.test_bequest_prompt --noinput --keepdb --parallel 2 --exclude-tag slow` -- expected: all pass
- `uv run python manage.py test api.tests --noinput --keepdb --parallel 2 --exclude-tag slow` -- expected: all pass, including the bridge-output fixture test
- `cd web && npm run i18n && npm test && npm run typecheck && npm run lint` -- expected: all pass, no drift, 0 lint errors
- `cd web && npm run build && npx playwright test e2e/interview.spec.ts e2e/results.spec.ts e2e/country-law.spec.ts e2e/shared.spec.ts e2e/french-journey.spec.ts --project=chromium` -- expected: pass
- `uv run python scripts/contract_fixtures_lock.py && git diff --exit-code contracts/` -- expected: no change

## Auto Run Result

Status: done

**Summary:** School and compare results now carry a civil-law notice (FR-26). It says that local civil law may decide what forms the estate and who may claim, and that a local lawyer should confirm.
- The catalog has `notice.civil_law` in ar, en and fr (`review: pending`, AI-drafted).
- Presentation enables the `civil_law` slot for every School Basis and for compare, including all-four agreement, selection required and refused results. It is never served under a Country Basis.
- Every renderer shows only the served text in the shared notice style. That covers the Share preview and summary sheet (available, choose, refused, and kept content only while the Basis is the same), Full results (available, choose_school, unavailable), the shared and received views, and the draft PDF (after the School line).
- Both validators require the key.
- No contract version bump, and `contracts/` is unchanged.

**Files changed:**
- `i18n/terms/{ar,en,fr}.json` — the `notice.civil_law` term.
- `i18n/copy-review.json`, `epic-12-copy-review-checklist.md` (generated), `web/src/i18n/catalog.generated.ts` (generated) — `catalog:notice.civil_law` is now active, owner awaiting-scholar, native pending.
- `deferred-work.md` — Story 16.4: native and fiqh review, plus the open UK-wording decision.
- `web/src/i18n/validate.ts`, `i18n/tests.py` — the required key.
- `presentation/notices.py` — selection for school/compare, and text.
- `reports/report.py`, `reports/templates/reports/draft.html` — the PDF notice block.
- `web/src/interview/notices.ts`, `web/src/interview/results.ts` — `noticeText` (served only), `servedCivilLawNotice`, `recipientCivilLawNotice`, and `civilLaw` on the unavailable state.
- `web/src/app/[locale]/interview/share-preview.tsx`, `results/results-view.tsx`, `shared/shared-view.tsx`, `received/received-view.tsx` — rendering.
- `api/contracts/preview-presented-fixtures.json` — regenerated bridge output. It only adds the notice.
- Tests:
  - `presentation/tests/test_civil_law_notice.py` (new) and `test_present.py`;
  - `reports/tests.py` (ar/fr, no estate, agreement, Urdu fixture, Country absent);
  - `i18n/tests.py` and `validate.test.ts` (missing key);
  - the web unit tests in `country-law.test.tsx`, `results-view.test.tsx`, `results.test.ts`, `shared-view.test.tsx` and `received-view.test.tsx`;
  - e2e: `interview.spec.ts` (320px ar summary sheet, Arabic text, within width) and `country-law.spec.ts` (Egypt has none).

**Review findings:** one pass, 22 findings: high 0, medium 4, low 17, false 1.
- **Patches applied (P1–P7):** 1 medium entry (the Full results choose_school screen omitted the notice: B1, E1, V1, I1), plus low test-gap patches:
  - differing compare and refusal in every Locale;
  - Arabic text in the e2e;
  - kept same-basis;
  - refused text;
  - received absence;
  - agreement on Full results and the PDF.
- **Deferred (1):** E4, pre-existing. Read-only and refused views show notices without the `gate`-only disclaimer.
- **Rejected, with reasons in the Review Triage Log:**
  - B2/E2: recipient choose_school is unreachable, because a Case cannot be saved without a School while the Schools differ.
  - B5: Full results reads only served notices, not the case.
  - B8: report text identity.
  - E3: the PDF position is next to the School line.
  - I2: Urdu glyphs and colour modes are existing pipelines.
  - V6 (false): production serves the request Locale's text.
- **Parent-side addition:** the `choose` preview test, for the matrix audit.

**Follow-up review recommendation:** false. This first pass patched 0 high entries and 1 medium entry.

**Verification (final tree):**
- `manage.py test presentation i18n reports presets.test_egypt presets.test_morocco presets.test_lebanon presets.test_saudi api.test_country_basis api.test_bequest_prompt` — 438 OK (6 skipped: no WeasyPrint on this host).
- `manage.py test api.tests` — 377 OK, including the bridge-output fixture test.
- `npm run i18n` OK. `npm test` 1146/1146. `typecheck` OK. `lint` shows 0 errors (25 pre-existing warnings). `npm run build` OK.
- `playwright` with interview, results, country-law, shared and french-journey (chromium) — 316 passed. The implementer saw one fake-clock toast test fail once, but it passed on rerun and in both of the parent's runs.
- `scripts/contract_fixtures_lock.py` — `contracts/` is unchanged.
- Codex ran the combined review (tier deep), so no fallback was needed. The implementation and patches were done by the sonnet subagent.

**Residual risks:**
- The ar and fr copy (and the AI-drafted en) need native and fiqh review, recorded in `deferred-work.md`. UK-specific wording is an open content decision.
- Real-PDF rendering of the notice skips on this host (no WeasyPrint). The HTML is asserted.
