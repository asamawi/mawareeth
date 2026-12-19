---
title: "Story 16.3: Show the selected Country law's notice in every Locale"
type: 'feature'
created: '2026-12-19'
status: 'done'
baseline_revision: '14909c8db52ca38caab1b2cf49eced3f809c056b'
review_loop_iteration: 1
followup_review_recommended: false
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-16-context.md'
warnings: ['oversized']
deferred: []
---

<intent-contract>

## Intent

**Problem:** A Country result carries no short notice about its law. The `country_notice` slot exists in `presentation/notices.py`, but it is disabled and has no copy, so the Share preview, the summary sheet, Full results and the draft PDF never show the law's qualifications.

**Approach:**
- Add catalog terms `preset.<id>.notice` (`{text, review}`) in ar, en and fr for every preset in the repo (`sa`, `eg`, `ma`, `lb`), plus `ae` from the PRD.
- Enable the `country_notice` slot. Presentation picks the resolved preset's term from the current Locale's catalog and puts it in `PresentedResult.notices` as `{code: 'country_notice', text}`.
- Every renderer shows that served notice as it is, with no country-to-notice mapping of its own.

## Boundaries & Constraints

**Always:**
- **Selection** (`presentation/notices.py`):
  - `country_notice` applies only when the resolved Basis kind is `country` and the resolved Locale's catalog has a non-empty `preset.<basis.preset_id>.notice`.
  - The text is that Locale's term. The term key comes only from `basis.basis.preset_id`, never from the visitor's location, the Locale's country or the currency.
  - When the term is missing (only possible for the test presets `zz`/`zy`), the code is left out entirely: no null text, no English text and no other preset's text.
  - `notice_text` takes the resolved basis, so it can build the key.
  - Order stays `NOTICE_CODES`: `disclaimer`, `country_notice`, …, `country_beta`.
- **English source texts**, verbatim from the PRD:
  - `ma`: "Family Code of 2004; a reform is pending."
  - `eg`: "A constitutional challenge to the bequest article has been reported."
  - `ae`: "Non-Muslims may follow a separate civil law."
  - `lb`: "Lebanese Sunni courts apply Hanafi rules; Shia families follow Ja'fari courts; changing sect changes the applicable law."
- **Saudi notice:** `sa` (no PRD text) is AI-drafted in all three Locales, with `review: "pending"`. English: "Personal Status Law of 2022 (Royal Decree M/73); where it is silent, the court applies Islamic law."
- **Review status:** ar and fr translations keep the meaning, and every new term is `review: "pending"`. Match the existing catalog punctuation (French spacing before `;` and `:` as in the existing fr terms).
- **Copy review:** `i18n/copy-review.json` gets one active entry, `catalog:preset`, with:
  - consumer: Country notice on Share preview, summary sheet, Full results and draft PDF;
  - topics `beta-law` and `fiqh`, `follow_up` `story-12.3`;
  - owner `awaiting-scholar` and native `pending` for ar and fr;
  - a backlog line in `deferred-work.md`.
  
  The old `catalog:notice.country_notice` not-built entry is retired (status `obsolete`, with evidence naming `catalog:preset`). Regenerate the owner view and `web/src/i18n/catalog.generated.ts` with `npm run i18n:write`.
- **Required keys:** both validators (`web/src/i18n/validate.ts` `requiredKeys`, `i18n/tests.py` `required_keys`) require `preset.{sa,eg,ma,lb,ae}.notice`. A Python test fails when a `presets/<iso2>/` directory (not `presets/testing`) has no `preset.<iso2>.notice` in every published catalog.
- **Web** (`share-preview.tsx` serves both the preview and the summary sheet; `results-view.tsx` serves Full results):
  - Render the served `country_notice` text in `<p data-notice="country_notice" className="rounded-[6px] border border-current/60 p-3">`, right after the disclaimer, whatever the auth `gate`.
  - Take it from the accepted `presented` only, the same way `country_beta` is taken, so a failed or stale request cannot change it, and a School or compare presentation shows none.
  - No catalog fallback for this code.
  - `noticeText`'s code union gains `country_notice`, with no fallback lookup for it.
- **PDF** (`reports/report.py`, `draft.html`):
  - `country.notice` is read from `presented['notices']` (code `country_notice`).
  - It renders as `<div class="notice" data-notice="country_notice"><p>…</p></div>` inside the Country header block.
  - The `.notice` CSS gains `border-radius: 6px`.
  - The existing disclaimer notice block stays unchanged and present.
- **Locked fixtures:** they are not edited. `presets/test_egypt.py` and `presets/test_morocco.py` compare the produced result to their fixture, with the `country_notice` entry removed, and separately assert that entry equals `{'code': 'country_notice', 'text': i18n.term('preset.<id>.notice', <locale>)}` at index 1.

**Never:**
- Notice text in preset TOML. A preset id → text map in any renderer, the API or the PDF.
- Activating or registering a preset, or touching `checklist.toml`, FR-22 eligibility or the registry gate.
- A new status colour, icon, badge or dismiss control. Any "certified", "approved" or legal-advice wording.
- A `presented_result` contract version bump, or edits to `contracts/fixtures/**` and `contracts/fixtures.lock.json`.
- Changes to existing ar/en/fr catalog or message text. Keys for Jordan or Algeria (no preset exists yet). Enabling `civil_law`, `citation` or `locale_beta` (story 16.4 owns `civil_law`).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Country result | Basis `country eg`, locale ar/en/fr | notices `[disclaimer, country_notice(<locale> text of preset.eg.notice), country_beta]` | none |
| Unrelated Locale | Basis `country ma`, locale en or ar | ma notice in that Locale's text | none |
| School / compare | Basis `school` or compare, any Locale | no `country_notice` | none |
| Basis switch | the same family presented under `country eg`, then `school hanafi` | the second result has no `country_notice`; the web shows no `[data-notice=country_notice]` | none |
| Test preset without copy | Basis `country zz` | no `country_notice` code; notices unchanged from today | none |
| Refused Country result | `country lb` with Shia sect refusal | disclaimer, plus `country_notice` (the law's qualification still applies), no shares | none |
| Missing key | a published catalog without `preset.eg.notice` | `npm run i18n` and `i18n.tests` fail, naming the key | gate fails |

</intent-contract>

## Code Map

- `presentation/notices.py` -- `NOTICE_CODES`, `ENABLED_NOTICES` (add `country_notice`), `select_notices` (`applies['country_notice']`), `notice_text(code, locale)`. The term lookup is `i18n.catalog(i18n.resolve_locale(locale)).terms` (`i18n/__init__.py:51-66`). `i18n.term` raises `KeyError`.
- `presentation/present.py:224-225` -- builds `notices` by calling `notice_text(c, fmt.locale)`. Pass `basis`.
- `presentation/tests/test_present.py:455-490` -- the notice tests. `:455` asserts `('disclaimer',)` for a `country sa` basis under the defaults, which now becomes `('disclaimer','country_notice')`.
- `i18n/terms/{ar,en,fr}.json` -- entries are `{"placeholders": {}, "review": "pending", "text": ...}` under `terms`.
- `i18n/copy-review.json:3400` -- the `catalog:notice.country_notice` not-built entry. `catalog:statute` and `catalog:bequest` are prefix-entry models.
- `web/src/i18n/validate.ts:70-75` and `i18n/tests.py:34-53` -- the hard-coded required-key lists.
- `web/src/interview/notices.ts` -- `noticeText`.
- `web/src/app/[locale]/interview/share-preview.tsx:411-466` -- disclaimer and `country_beta` rendering (`box` class).
- `web/src/app/[locale]/results/results-view.tsx:508-540` -- the same for Full results.
- `reports/report.py:124-153` -- the `country` context dict.
- `reports/templates/reports/draft.html:8,23-24` -- the `.notice` CSS, the disclaimer block and the Country header line.
- `presets/test_egypt.py:536` and `presets/test_morocco.py` (`FIXTURE_PATH`) -- the produced-equals-fixture tests. `presets/test_egypt.py:~720-737` is an API-level Egypt preview test, a good place to assert the served notice.
- `api/test_country_basis.py:179` -- `zz` notices stay `['disclaimer','country_beta']`. It must keep passing unchanged.
- `api/tests.py:1485` -- `preview-presented-fixtures.json` must stay byte-identical (it has no country cases).
- Web tests to extend: `web/src/app/[locale]/interview/country-law.test.tsx` (it already renders `country_beta`) and the results-view tests (`grep -l country_beta web/src --include=*.test.tsx`).
- E2E: `web/e2e/country-law.spec.ts:417` mocks the Egypt fixture (`egBlock`).
- Refused Country views drop `presented.notices` today, so a refused Country result (for example `facts_required`, which a Country preset often returns first) would lose its served notice. These paths need to carry it:
  - `web/src/app/[locale]/interview/share-preview.tsx:75-95` -- `refusedContent` builds `{kind:'refused', reason, refusals, update}` with no notices. The preview body (`:412`) reads `presented` only for `available`/`choose`.
  - `web/src/interview/results.ts:39-48` -- the `unavailable` state of Full results keeps refusals, update, facts and offsets, but not the notice. `web/src/app/[locale]/results/results-view.tsx:196-205` renders that state.
  - `web/src/interview/results.ts:132-142` -- `recipientRefusalLines`, used by `web/src/app/[locale]/shared/shared-view.tsx:108` and `web/src/app/[locale]/received/received-view.tsx:89`. Their available path reuses `Available` (`shared-view.tsx:114`, `received-view.tsx:95`).
- `presets/test_egypt.py:~772-807` -- `assertReport` and the draft/shared endpoint tests that render real Egypt bodies.

## Tasks & Acceptance

**Execution:**
- Start from attempt 1: `git apply _bmad-output/implementation-artifacts/spec-16-3-attempt-1.patch` (see the Spec Change Log KEEP list), then make the additions below.
- `presentation/notices.py` -- `notice_text('country_notice', locale)` with no basis returns `''` and must not raise.
- Refused Country views (see the Code Map) -- carry the served `country_notice` text from the accepted refused `presented.notices`:
  - `refusedContent` → the refused preview/sheet body;
  - `results.ts` `unavailable` state → the Full results unavailable branch;
  - `recipientRefusalLines`' callers → the shared and received refusal views.
  
  Each renders it in the same `<p data-notice="country_notice" className="rounded-[6px] border border-current/60 p-3">`, once. It is absent when the refusal has no such notice (School, compare, `preset_unavailable`, `citation_missing` with no presented result). Use the smallest change, an optional `countryNotice?: string` field on those internal state shapes, and keep every existing field and branch.
- `i18n/terms/{en,ar,fr}.json` -- add the five `preset.<id>.notice` terms (`review: "pending"`).
- `i18n/copy-review.json`, `_bmad-output/implementation-artifacts/deferred-work.md` -- add the `catalog:preset` entry and retire the old one. Add a `## Story 16.3` section that asks for native and fiqh review of all five notices in ar/fr, and owner review of the AI-drafted Saudi notice before `sa` goes live.
- `web/src/i18n/validate.ts`, `i18n/tests.py` -- add the required keys. Add the Python presets-directory coverage test.
- `presentation/notices.py`, `presentation/present.py` -- enable and select `country_notice` as specified.
- `reports/report.py`, `reports/templates/reports/draft.html` -- `country.notice`, its block, and the radius.
- `web/src/interview/notices.ts`, `share-preview.tsx`, `results-view.tsx` -- render the served notice.
- Run `npm run i18n:write` (from `web/`) to regenerate the catalog and the owner view.
- Tests:
  - `presentation/tests/test_present.py` (or a new `presentation/tests/test_country_notice.py`): every I/O row except "Missing key", for each of `sa`, `eg`, `ma`, `lb` × ar/en/fr, using a `ResolvedBasis` with that preset id and a stub country dict. Also: the text equals `i18n.term`; a `zz` basis has no code; the order is right.
  - `presets/test_egypt.py`, `presets/test_morocco.py`: the fixture comparison as specified. The Egypt API preview in at least ar and fr serves the notice.
  - `reports/tests.py`: for an eg Country body (from the produced presentation), the HTML has a `data-notice="country_notice"` notice div with the served text in ar and fr, the disclaimer notice block is still present, and a School body has no `data-notice="country_notice"`.
  - `i18n/tests.py`: required keys, and the presets-directory coverage.
  - `web/src/i18n/validate.test.ts`: a catalog missing `preset.eg.notice` fails.
  - Web unit tests: the preview/sheet body and Full results render the served text in `[data-notice=country_notice]` with the notice classes. A presented result without the code renders none. Re-rendering with a School presented result removes it.
  - `web/e2e/country-law.spec.ts`: in the Egypt story test, assert the notice is visible in the preview sheet at narrow width in ar, with no dismiss button inside it. Keep attempt 1's Full results assertion, and add one test that opens the Interview's summary sheet (the `[data-summary-bar]` → sheet flow) at 320px in ar with an Egypt available response carrying the notice. It asserts `[data-notice=country_notice]` is visible inside the dialog exactly once and has no button.
  - `presets/test_egypt.py`: extend `assertReport` (or the draft/shared endpoint tests) so the real draft and shared HTML for the Egypt story contains `data-notice="country_notice"` exactly once, with the served `body['presented']['notices']` text for that Locale. No injection.
  - `presentation`: `notice_text('country_notice', 'en')` with no basis returns `''`.
  - Web unit tests:
    - A Country→Country re-render (eg text, then ma text) shows only the new text.
    - For each refused view (preview body, Full results unavailable, shared, received), a refused Country response whose `presented.notices` holds `country_notice` shows it once, and one without it shows none.

**Acceptance Criteria:**
- Given a Country result for `eg` in fr, when Full results, the preview sheet and the draft PDF render it, then each shows the fr text of `preset.eg.notice` exactly once, in a bordered notice, with the semibold disclaimer still present.
- Given any renderer source file, when it is grepped for the preset ids `'eg'`, `'ma'`, `'lb'` or `'sa'` next to notice text, then none maps a country to a notice. The text comes only from `presented.notices`.
- Given a published catalog with an empty or missing `preset.<id>.notice`, when `npm run i18n` or `i18n.tests` runs, then it fails.

## Spec Change Log

### 2026-12-19 — Loopback 1 (review pass 1)

- **Triggering findings:** blind-hunter B3/B4, edge-case E3/E4/E5/E8, verification-gap other-finding 1, intent-alignment, and cross-story C1–C5.
  - A refused Country result carries `country_notice` from presentation (I/O row "Refused Country result"). But `refusedContent`, the Full results `unavailable` state and `recipientRefusalLines` drop `presented.notices`, so the preview/sheet, Full results, shared and received refusal views never show it.
  - The spec said only "the same way `country_beta` is taken", which left the refused views unspecified.
  - Folded in with the same loopback: B1/E1/V6 (`notice_text` without a basis raises), B6/E6/V2 (the PDF test injects the notice on a `zz` body, and no real Egypt report asserts it), B8/E7/V1 (the summary sheet is not exercised in e2e), and B12/V3 (no Country→Country re-render test).
- **Amended:**
  - The Code Map has the refused-view paths and `assertReport`.
  - Execution has three new tasks: re-apply attempt 1, make the `notice_text` default safe, and carry the notice on refused views.
  - Tests: the summary-sheet e2e, the real Egypt draft/shared HTML assertion, the Country→Country re-render, and the refused-view unit tests.
- **Known-bad state avoided:** a family whose Country result is refused (very often `facts_required` before the Country questions are answered) sees the refusal with no qualification of the selected law, and an untested sheet or PDF path could drop the notice unnoticed.
- **KEEP** (from `_bmad-output/implementation-artifacts/spec-16-3-attempt-1.patch`, which applies cleanly to the baseline; re-apply it first):
  - The catalog terms and their wording.
  - `copy-review.json` (`catalog:preset`, and the obsolete `catalog:notice.country_notice`), the `deferred-work.md` section, and the regenerated `catalog.generated.ts` and owner view.
  - Both required-key lists and `PresetNoticeCoverageTests`.
  - `presentation/notices.py` selection via `_country_notice`, and `present.py` passing `basis`.
  - `reports` `country.notice`, its block and the radius.
  - The web available-path rendering in `share-preview.tsx` and `results-view.tsx`, and `noticeText` with no fallback for `country_notice`.
  - All attempt-1 tests: `presentation/tests/test_country_notice.py`, the Egypt/Morocco fixture handling (pop index 1, then compare to the locked fixture), the Egypt API preview test, the reports test, the web unit tests, `validate.test.ts` and the e2e Full results assertion.
  - Attempt 1 passed every Verification command. Do not change the locked contract fixtures.

## Review Triage Log

### 2026-12-19 — Review pass

- verdicts: 35 findings — high 0, medium 19, low 13, false 3, maybe-false 0
- All five layers ran as one combined read-only codex call (tier standard, diff 54 kB). Codex completed, so no fallback was needed.
- findings:
  - blind-hunter:
    - `[low]` `[bad_spec]` B1 `notice_text('country_notice', locale)` with no basis raises `AttributeError` — folded into loopback 1. It must return `''`.
    - `[false]` `[reject]` B2 missing translation silently omitted — by design (Design Notes): the code is left out rather than invented, and both validators plus `PresetNoticeCoverageTests` fail for a real preset without copy, so only the test presets reach the omission.
    - `[medium]` `[bad_spec]` B3 the preview reads notices only from available/choose content, so a refused Country result loses its notice — loopback 1, refused views.
    - `[medium]` `[bad_spec]` B4 Full results renders the notice only in `Available` — loopback 1, refused views.
    - `[false]` `[reject]` B5 fixture comparisons strip the notice — deliberate. The locked fixtures stay valid contract data with no version bump, and the stripped entry is asserted to equal `i18n.term` at index 1, so the producer's full output is still checked.
    - `[medium]` `[bad_spec]` B6 the report test injects the notice onto a `zz` body — loopback 1: assert the notice in the real Egypt draft/shared HTML.
    - `[low]` `[reject]` B7 the Full results test pairs French copy with an English case — the component renders served text verbatim, which is what is under test. Locale selection is presentation's job and is tested there per Locale.
    - `[medium]` `[bad_spec]` B8 the e2e covers Full results, not the narrow preview sheet the spec asked for — loopback 1: a summary-sheet e2e.
    - `[low]` `[reject]` B9 any non-`testing` directory under `presets/` counts as a preset — no such directory exists, and a filter would add complexity for a hypothetical.
    - `[low]` `[reject]` B10 the preset key list is duplicated in Python and TypeScript — the existing pattern for every hard-coded key (statutes, bequest), and the Python directory test catches a new preset.
    - `[low]` `[reject]` B11 the PDF border is opaque with 3 mm padding — this is the PDF's existing notice component (3 mm ≈ 11 px, a print-safe slate border). The spec asked only for the radius.
    - `[low]` `[bad_spec]` B12 no Country→Country or failed-request notice test — loopback 1 adds the Country→Country re-render. Stale and failed handling reuses the accepted `presented`, already covered for `country_beta`.
  - edge-case-hunter:
    - `[low]` `[bad_spec]` E1 a missing basis guard — as B1.
    - `[false]` `[reject]` E2 missing production copy should raise — as B2. The validators gate it, and raising would break the test-preset paths.
    - `[medium]` `[bad_spec]` E3 the refused preview/sheet drops the notice — loopback 1.
    - `[medium]` `[bad_spec]` E4 the Full results unavailable state drops the notice — loopback 1.
    - `[medium]` `[bad_spec]` E5 shared/received refusal lines drop the notice — loopback 1.
    - `[medium]` `[bad_spec]` E6 the report test uses `zz` with an injected notice — as B6.
    - `[medium]` `[bad_spec]` E7 the e2e checks Full results, not the preview sheet — as B8.
    - `[medium]` `[bad_spec]` E8 refused presentations carry notices users cannot read — as B3.
  - verification-gap:
    - `[medium]` `[bad_spec]` V1 the narrow summary sheet is not exercised with a notice — as B8.
    - `[medium]` `[bad_spec]` V2 producer-to-report delivery is unverified — as B6.
    - `[low]` `[bad_spec]` V3 Country→Country and failed requests — as B12.
    - `[low]` `[reject]` V4 the shared fixtures no longer match the full producer output — as B5. Refreshing them needs the forbidden contract version bump, and the new entry is asserted explicitly and exercised through the browser in the Egypt e2e.
    - `[medium]` `[bad_spec]` V5 (other) refusal paths discard the notice — as B3.
    - `[low]` `[bad_spec]` V6 (other) optional basis dereferenced — as B1.
    - `[low]` `[reject]` V7 (other) PDF border and padding — as B11.
  - intent-alignment:
    - `[medium]` `[bad_spec]` I1 the intent covers any resolved Country result, the narrow sheet and the regenerated PDF, while the diff renders only available results and its sheet and PDF tests use direct mounts or injected bodies — loopback 1, all three.
  - cross-story-contract:
    - `[medium]` `[bad_spec]` C1 the Share preview and sheet drop refused-result notices — as B3.
    - `[medium]` `[bad_spec]` C2 Full results drops refused-result notices — as B4.
    - `[medium]` `[bad_spec]` C3 the shared view drops refused-result notices — as E5.
    - `[medium]` `[bad_spec]` C4 the received view drops refused-result notices — as E5.
    - `[medium]` `[bad_spec]` C5 no test sends the refused envelope with the notice — loopback 1, refused-view tests.
    - `[low]` `[reject]` C6 the Morocco browser envelope is stale — as V4.
    - `[low]` `[reject]` C7 shared/received available envelopes lack an integration test — both mount the same `Available` component (`shared-view.tsx:114`, `received-view.tsx:95`) with the parsed `presented` passed through unchanged, and the new Full results test covers that component.

### 2026-12-19 — Review pass (after loopback 1)

- verdicts: 31 findings — high 0, medium 4, low 22, false 5, maybe-false 0
- All five layers ran as one combined read-only codex call (tier deep, diff 75 kB). Codex completed, so no fallback was needed.
- Before this review, the parent added two tests the re-derivation had skipped: the shared-view refused-notice test, and the Country→Country re-render test.
- The implementation subagent's claim that `shared-view.test.tsx` holds null bytes was false: an empty grep pattern had matched every line.
- The patches went to the step-03 implementation subagent, because they span 6 files. Patch IDs:
  - P1: hide the kept notice on a different Basis.
  - P2: distinct pins in the Country→Country test, plus a kept-content test.
  - P3: a Country-pinned Full results refusal test.
  - P4: a received no-notice absence check.
  - P5: the serialized notice in a real Lebanon refusal response.
  - P6: the notice in the real-PDF Egypt test.
- findings:
  - blind-hunter:
    - `[false]` `[reject]` carried B5 — the fixture comparisons strip the notice.
    - `[low]` `[reject]` the Egypt e2e inserts the notice into its mocked response — browser specs mock the API by design. Server serialization is asserted by the Egypt API preview test and P5.
    - `[low]` `[patch]` the Country→Country test reuses one pin — P2.
    - `[low]` `[reject]` carried B7 — French copy in an English Full results test.
    - `[low]` `[patch]` the Full results "Country refusal" test is built on a compare fixture — P3.
    - `[low]` `[patch]` the received refusal without a notice has no absence check — P4.
    - `[low]` `[reject]` the reports test injects the Egypt notice — the real Egypt draft/shared HTML is now asserted in `presets/test_egypt.py` `assertReport`, so the injected test only checks the template block.
    - `[low]` `[reject]` `ae` is absent from the selection matrix — no preset `ae` exists, so no basis can resolve to it. Selection is generic over the id and covered for four real ids.
    - `[low]` `[patch]` the refusal is checked only in en for lb, by code — P5 asserts the localized serialized text in a real Lebanon refusal.
    - `[low]` `[reject]` carried B9 — presets directory detection.
    - `[low]` `[reject]` the shared `.notice` radius also rounds the disclaimer block — intentional, because DESIGN's notice component is rounded.md, and the change is cosmetic only.
    - `[false]` `[reject]` carried B2 — silent omission when copy is missing.
    - `[low]` `[reject]` narrow e2e only in ar — rendering is locale-agnostic (it shows the served text). The fr text is asserted at presentation and in the Egypt API preview in fr.
  - edge-case-hunter:
    - `[medium]` `[patch]` the kept preview shows the previous Country's notice beside a newly saved, different Basis while pending or failed offline (`share-preview.tsx:240-247`) — P1. The kept notice is shown only when the kept `presented.basis` equals the current `basis`.
    - `[false]` `[reject]` special-reason refusals drop the notice in the preview — `preset_unavailable` and `citation_missing` come with no presented result (a raised PresentationError, or no resolvable preset), so there is no notice to carry. The spec makes it absent there.
    - `[false]` `[reject]` a School or compare presentation containing `country_notice` — the server never emits it there: `select_notices` requires kind `country`.
    - `[low]` `[reject]` carried B9 — directory detection versus the registry's `ISO2_RE`.
    - `[false]` `[reject]` carried B5 — historical fixtures without the notice.
    - `[low]` `[reject]` the reports test uses `zz` — as above, the real Egypt HTML is covered by `assertReport`.
    - `[low]` `[patch]` the Full results refusal test uses compare — P3.
    - `[low]` `[patch]` no received absence check — P4.
    - `[low]` `[patch]` same pin in the Country→Country test — P2.
  - verification-gap:
    - `[medium]` `[patch]` the Country switch bypasses the preview lifecycle — P1 and P2 (the kept-content test with distinct Bases).
    - `[low]` `[patch]` the Full results refusal coverage uses compare — P3.
    - `[low]` `[patch]` downloaded PDFs are never checked for the notice — P6. It skips on hosts without WeasyPrint and runs in CI.
    - `[low]` `[reject]` the French browser path uses a notice-free fixture — rendering is locale-agnostic, and the fr notice text is asserted server-side.
    - `[low]` `[patch]` real Country refusals do not verify the serialized notice — P5.
    - `[low]` `[patch]` no received negative check — P4.
    - `[medium]` `[patch]` (other) the kept preview keeps the previous law's notice — as edge 1, P1.
    - `[low]` `[reject]` carried B9 — the coverage test and `presets/registry.py` define preset directories differently.
  - intent-alignment:
    - `[medium]` `[patch]` the stale-request lifecycle reads retained content while the current Basis has changed. The other divergences repeat rows already logged (the PDF border, carried B11; the fixtures, carried B5). Recipient refusal views had no disclaimer block before this story — P1 for the lifecycle.

## Design Notes

Leaving the code out when the copy is missing, instead of sending `text: null`, keeps the locked `country-answer.json` (`zz`) fixture and `api/test_country_basis.py` valid. It also means a renderer never shows an empty box. For real presets the validators make that case unreachable.

The locked Egypt and Morocco fixtures stay valid contract data: a PresentedResult without a country notice is still well-formed. Their tests therefore check the one new entry explicitly, rather than bumping the `presented_result` version for a content-only addition.

## Verification

**Commands:**
- `uv run python manage.py test presentation i18n reports presets.test_egypt presets.test_morocco presets.test_lebanon presets.test_saudi api.test_country_basis api.test_bequest_prompt --noinput --keepdb --parallel 2 --exclude-tag slow` -- expected: all pass
- `uv run python manage.py test api.tests --noinput --keepdb --parallel 2 --exclude-tag slow` -- expected: all pass (the preview fixtures are unchanged)
- `cd web && npm run i18n && npm test && npm run typecheck && npm run lint` -- expected: all pass, no drift
- `cd web && npx playwright test e2e/country-law.spec.ts --project=chromium` -- expected: pass (build `web/out` first if the config needs it)
- `uv run python scripts/contract_fixtures_lock.py && git diff --exit-code contracts/` -- expected: no change

## Auto Run Result

Status: done

**Summary:** A Country result now carries its law's short notice. The catalog has `preset.<id>.notice` terms in ar, en and fr for `sa`, `eg`, `ma`, `lb` and `ae`, all `review: pending`.
- Presentation enables the `country_notice` slot. It picks the resolved preset's term from the current Locale's catalog, and leaves the code out when there is no copy (the test presets).
- Every renderer shows only the served text in the shared notice style: the Share preview, the summary sheet, Full results, the shared and received views, and the draft PDF. No renderer maps a country to text.
- Refused Country results keep their notice in every view.
- A retained (pending or offline-failed) preview hides the notice once the current Basis differs.
- Both validators require the five keys. A Python test requires a notice for every `presets/<iso2>/` directory.
- No preset was activated, and there is no contract version bump. The locked fixtures are unchanged: their tests assert the one new entry explicitly.

**Files changed:**
- `i18n/terms/{ar,en,fr}.json` — the five notice terms (pending review). The en texts for eg, ma, ae and lb are the PRD's own. The Saudi notice is AI-drafted.
- `i18n/copy-review.json`, `epic-12-copy-review-checklist.md` (generated), `web/src/i18n/catalog.generated.ts` (generated) — the active `catalog:preset` entry, and `catalog:notice.country_notice` retired.
- `deferred-work.md` — native, fiqh and owner review of the notice text.
- `web/src/i18n/validate.ts`, `i18n/tests.py` — the required keys and presets-directory coverage.
- `presentation/notices.py`, `presentation/present.py` — `country_notice` selection and text. `notice_text` is safe without a basis.
- `reports/report.py`, `reports/templates/reports/draft.html` — the PDF notice block, plus a 6px radius on `.notice`.
- `web/src/interview/notices.ts`, `web/src/interview/results.ts` — `noticeText` has no fallback for `country_notice`. New helpers: `servedCountryNotice` and `recipientCountryNotice`. The `unavailable` state carries `countryNotice`.
- `web/src/app/[locale]/interview/share-preview.tsx` — the available, refused and kept-gated notice for the preview and the sheet.
- `web/src/app/[locale]/results/results-view.tsx`, `shared/shared-view.tsx`, `received/received-view.tsx` — the available and refused notices.
- Tests:
  - `presentation/tests/test_country_notice.py` (new) and `presentation/tests/test_present.py`;
  - `presets/test_egypt.py` (fixture handling, API preview, real draft/shared HTML), `presets/test_morocco.py` and `presets/test_lebanon.py` (serialized refusal notice);
  - `reports/tests.py` (the HTML block, and a real-PDF word check that skips without WeasyPrint);
  - `web/src/i18n/validate.test.ts`, `country-law.test.tsx`, `country-facts.test.tsx`, `results-view.test.tsx`, `shared-view.test.tsx`, `received-view.test.tsx`;
  - `web/e2e/country-law.spec.ts` (Full results and the summary sheet at 320px in ar).

**Review findings:**
- Pass 1: 35 findings, routed to one bad_spec loopback (refused views, plus folded test gaps). Attempt 1 is saved as `spec-16-3-attempt-1.patch` (git-ignored).
- Pass 2: 31 findings. 6 patches were applied (P1–P6): 1 medium entry (the kept preview showing the previous law's notice, P1) and 5 low. Nothing was deferred.
- Every rejected finding and its reason is in the Review Triage Log above:
  - the fixture stripping (deliberate, to avoid a version bump);
  - the silent omission of missing copy (gated by the validators);
  - the PDF border and padding (the existing PDF notice component);
  - presets-directory detection;
  - locale-agnostic rendering (French browser path, ar-only e2e);
  - the mocked e2e responses;
  - `ae` absent from the selection matrix (no `ae` preset exists).
- Parent-side fixes:
  - added the shared-view refused test and the Country→Country re-render test, which the re-derivation had skipped;
  - narrowed the real-PDF Arabic check to one undiacritised word, matching the existing pdftotext test's approach.

**Follow-up review recommendation:** false. Pass 2 patched 0 high, 1 medium and 5 low entries.

**Verification (final tree):**
- `manage.py test presentation i18n reports presets.test_egypt presets.test_morocco presets.test_lebanon presets.test_saudi api.test_country_basis api.test_bequest_prompt` — 425 OK (6 skipped).
- `manage.py test api.tests` — 377 OK (the preview fixtures are unchanged).
- `npm run i18n` OK. `npm test` 1136/1136. `npm run typecheck` OK. `npm run lint` shows 0 errors (25 pre-existing warnings). `npm run build` OK.
- `playwright test e2e/country-law.spec.ts --project=chromium` — 21 passed.
- `scripts/contract_fixtures_lock.py` — `contracts/` is unchanged.
- Codex ran both review passes, so no fallback was needed.

**Residual risks:**
- The ar and fr notice translations and the AI-drafted Saudi notice need native, fiqh and owner review before any preset goes live. This is recorded in `deferred-work.md`.
- The real-PDF notice assertion skips on this host (no WeasyPrint). It runs first in CI.
- During a pending or offline Basis change, the kept preview still shows the previous Country's Beta notice. That behaviour predates this story and was not changed.
