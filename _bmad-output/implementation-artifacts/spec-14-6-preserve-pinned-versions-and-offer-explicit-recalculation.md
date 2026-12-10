---
title: 'Story 14.6: Preserve pinned versions and offer explicit recalculation'
type: 'feature'
created: '2026-12-06'
baseline_revision: '7416016dd979d6aaec3d2c08c128ad1cd9f0aa4c'
status: 'done'
review_loop_iteration: 1
followup_review_recommended: false
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-14-context.md'
warnings: ['oversized']
deferred:
  - summary: >-
      The release rollback gate checks only schema-version numbers, so it cannot tell that the baseline (pre-14.6) reader advertises schema 2 yet refuses a Country basis.
    evidence: |-
      mawareeth/release_gates.py:55 compares the rollback image's READ_VERSIONS only; the baseline api/snapshots.py _refuse_country rejects Country in schema 2.
      api/test_snapshots.py rollback rows run the new reader with SNAPSHOT_WRITE_VERSION=1, never the prior image.
      If production rolls back to a pre-14.6 image after Country rows are saved, those rows drop out of My cases and their shares 404.
      Settle by teaching the gate a per-image capability (e.g. a "country basis" reader flag) or by keeping SNAPSHOT_WRITE_VERSION=1 until every rollback image is 14.6+.
    location: >-
      mawareeth/release_gates.py:55
    severity: medium
---

<intent-contract>

## Intent

**Problem:** A Country-pinned working Case cannot be saved. `_prepare_save` and `api/snapshots.py _refuse_country` both refuse it with `unsupported_content`, so a pin never reaches a Saved case, a share link or a reopened case. Nothing tells an owner when a newer version of their Country preset exists. The PDF does not stamp the preset id and version.

**Approach:**
- Persist the pin through the schema-2 writer and both readers, refusing it only under writer 1.
- Every Country preview body says whether a newer current version of the same preset exists.
- The owner gets "A newer version exists. Recalculate?" with both dates. Accepting moves only the working Case through the existing Basis command, and only an explicit Save persists the new pin.
- Autosave refuses any pin change.
- Share views and the PDF show the pin and, for information only, the newer version.

## Boundaries & Constraints

**Always:**
- **Snapshots (`api/snapshots.py`).** The session/export shape keeps today's top-level `country: {preset_id, preset_version}` with `madhab: null`. The schema-2 shape uses `basis: {kind:'country', preset_id, preset_version}`.
  - `encode_v2` encodes an exported `country` as that Country basis. Today it would silently become compare, so this must change.
  - `decode(2, …)` turns a Country basis into `country` plus `madhab: None` before `read_snapshot`, and keeps the exact re-encode equality check.
  - Reading a pin never needs it to be resolvable. Use `parse_basis` for the Country kind, never `resolve_basis` against `basis_presets()`, so a saved case whose version is no longer eligible still opens with its pin. Its preview then returns `unavailable`/`preset_unavailable` (from 14.4) and substitutes nothing. School and compare snapshots keep today's `resolve_basis` path and errors.
  - `decode(1, …)` keeps the legacy `country` key as today.
  - Delete `_refuse_country`.
  - `lossless_v1` (the backfill) keeps the pin.
- **Writer gate.** `ensure_writable` also raises `unsupported_content` for a case with `country` when `write_version() == 1` (AD-20: Country writes need every active and rollback image to read schema 2), exactly like lineage. Remove the Country refusal from `api/views.py _prepare_save`. The `school_required` check applies only to a compare Basis, never to a Country pin.
- **Newer version (server).** Add `presets.registry.newer(preset_id, preset_version)`. It returns the current choice for that `preset_id` (`choices()`: newest eligible, not future-dated) when its version is later than the pin, otherwise `None`. A future-dated or ineligible version never counts.
  - `api/preview.py` adds a top-level `country_update` field to every body of a pinned case, unavailable bodies included. It is outside PresentedResult, so there is no contract bump.
  - The field is `{pinned: {preset_id, preset_version, version_label}, newer: {preset_id, preset_version, version_label} | null}`, with labels from `country_label`. It is `null` when there is no pin.
  - It is computed on every preview and never stored.
- **Autosave never changes a pin.** Inside its locked transaction, `SavedCaseAutosaveView` reads the linked row's pin with `decode(row.schema_version, row.snapshot, …, decorate=False, backfill=False).get('country')`. When the row's pin (or its absence) differs from the working Case's `country`, it answers 409 `{code:'pin_changed'}` and writes nothing. Explicit save (`POST saved-cases/`, with its existing compare-and-swap) and create-after-conflict persist the new pin.
- **Recalculate (web).**
  - When `country_update.newer` is set, the owner sees a notice in Share preview and Full results: "A newer version of {country} law exists ({newer date}). This case uses the version of {pinned date}. Recalculate?" Use the existing notice treatment, no new colour.
  - The "Recalculate" button calls the existing `setBasis` with `{kind:'country', preset_id, preset_version: newer.preset_version}` and the current revision. It reuses the `choose`/`reload` paths of `CountryLawHost`/`ResultsCountryLaw`.
  - Declining is doing nothing: there is no dismiss state, and the pin is kept.
  - On conflict, failure, offline or `preset_unavailable`, show the existing `role=alert` basis-failure text. The pin stays.
  - After a successful Recalculate on a linked case, autosave gets `pin_changed`. The autosave line then shows new copy, "Save to keep the new country law version in My cases.", and the state is not shown as a conflict or retried in a loop. Treat it like `unavailable` until the next explicit save succeeds. Explicit Save clears it.
- **Shared and received views** (`shared-view.tsx`, `received-view.tsx`). Under a pin, the shared-case-banner adds the Country line (the presented `school_line` text, or the `country_update.pinned` name and date when the result is unavailable). When `newer` is set it also adds informational text, "A newer version of this country law exists ({date}). Only the case owner can recalculate." There is never a button or a basis write.
  - An unavailable pin shows the existing "no longer available" copy, not the generic error.
  - Invitation, expiry and revocation checks are unchanged.
- **PDF (`reports/report.py`, `draft.html`).** Under a Country basis the header adds a stamp line from a new catalog term `basis.country_stamp`: "Version: {preset_id} {preset_version}" (raw id and ISO date). When `country_update.newer` is set, it adds a `basis.country_newer` line: "A newer version exists: {date}. This draft uses the version shown above." Session, share and received PDFs all render from the requested current inputs and the pin. School and compare PDFs are unchanged.
- **Copy.** New UI copy goes in `web/src/i18n/messages.ts` (ar/en/fr). New catalog terms go in `i18n/terms/{ar,en,fr}.json` with `review: pending`, then run `node web/scripts/i18n.mjs --write` and add the terms to `i18n/copy-review.json` as in 14.5. Record every new text in `deferred-work.md` for native review.
- **Round-trip matrix.** Add Country rows to `api/fixtures/snapshots/matrix.json` / `SnapshotTests.test_fixture_and_release_matrix`:
  - writer 2: save → list → open → share view → received view → PDF keeps the pin;
  - writer 1: Country save refused with `unsupported_content`, nothing written;
  - rollback: with `SNAPSHOT_WRITE_VERSION=1` (the rollback writer setting), a v2 Country row saved earlier still lists, opens, shares and renders a PDF with its pin, because readers do not depend on the writer. Re-saving it under writer 1 is refused with `unsupported_content` and leaves the row untouched. No reader turns a Country basis into compare or a School.

**Never:**
- No new model, table, migration or PresentedResult contract bump.
- No stored result, engine version or replacement table. No preset-id branches, and no engine change.
- No GET, preview, open, share view or autosave that changes a pin.
- No background recalculation and no dismiss state.
- Recipients get no Recalculate path.
- No real SA/LB preset. No required Country facts (14.7). Do not edit any merged preset file.

## I/O & Edge-Case Matrix

The fixtures are `zz@2026-01-01` (merged, Beta). Tests add `zz@2026-06-01` in a temp testing root, or `override_settings` plus a patched registry `_build`, the way `presets/tests.py` does.

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Save pin (w2) | pinned zz@2026-01-01, wife + son; POST saved-cases/ | row schema 2, `basis` is country zz 2026-01-01 | — |
| Save pin (w1) | same with SNAPSHOT_WRITE_VERSION=1 | 400 unsupported_content; no row | existing save-error UI |
| Reopen | open that row | session `country` pin restored; `case.basis` country; preview available | — |
| No newer | only 2026-01-01 eligible | `country_update.newer` null; no offer anywhere | — |
| Newer | 2026-06-01 eligible, today ≥ it | preview `country_update.newer.preset_version` is 2026-06-01; the case still calculates under 2026-01-01 | — |
| Future newer | 2026-06-01 dated after today | `newer` null | — |
| Recalculate | owner clicks Recalculate | PATCH basis to 2026-06-01 with expected_revision; working revision +1; preview under 2026-06-01; the saved row still holds 2026-01-01 | 409 conflict reconciles; pin unchanged |
| Autosave after recalc | linked case, working pin differs from the row | 409 pin_changed; row untouched; web shows the save-to-keep line | — |
| Explicit save after recalc | POST saved-cases/ with matching base revision | row pin 2026-06-01, revision +1 | stale base → 409 saved_case_conflict |
| Unavailable pin | the row's version no longer eligible | open succeeds with the pin; preview unavailable preset_unavailable; no substitution | web "no longer available" + link |
| Shared view | recipient opens a share of the pinned row with a newer version | banner: read-only, Country line, newer-version info text; no button | — |
| PDF | pinned case, newer exists | header: Country line, stamp "zz 2026-01-01", Beta, newer line | unavailable → 409 as today |
| School case | any School or compare save, autosave, PDF | byte-identical behaviour to today; `country_update` null | — |

</intent-contract>

## Code Map

- `api/snapshots.py`:
  - `:91-107` `_refuse_country` (delete), and `encode_v2` (read `country` from the exported case).
  - `:110-194` `decode`: v1 at `:118-125`; v2 basis at `:136-140`. Set `value['country']` and `madhab: None` at `:167`.
  - `:53-69` `lossless_v1`.
  - `:79-84` `ensure_writable` (add the Country refusal under writer 1).
- `api/views.py`:
  - `:525` `_prepare_save` (remove the Country refusal; scope `school_required` to compare).
  - `:450-463` `SavedCasesView.get` (the My cases list: add the row's `country` pin, see Tasks).
  - `:465` `SavedCasesView.post` (explicit save with compare-and-swap).
  - `:570-615` `SavedCaseAutosaveView` (add the `pin_changed` check before the write, inside the locked transaction, comparing to the row's decoded pin).
  - `:617`/`:705` create-after-conflict.
  - `:770` open.
  - `:821-948` share, received view and report endpoints (they already use `preview.preview(case)`, which carries `country_update`).
- `api/anonymous_case.py:453-505` `_read_country`/`read_snapshot` (keeps a well-formed pin), `:1313-1326` `export_snapshot` (emits `country`), `:1346-1352` saved link and `load_snapshot`.
- `api/preview.py:68-80` `basis(case)`, `:270-296` `_country_preview` (add `country_update` to available and unavailable bodies), `full_preview` `:299`. Use `presentation/countries.py country_label`.
- `presets/registry.py:226-250` `choices`, `resolve`, module-level helpers. Add `newer`.
- `reports/report.py:80-117` (Country header context from 14.5), `reports/templates/reports/draft.html:21-23`, `reports/views.py:35-60`.
- Web:
  - `web/src/api/case.ts` `parsePreview` (parse `country_update`; null when absent), `setBasis`, `caseBasis:543`.
  - `web/src/app/[locale]/interview/share-preview.tsx` and `country-law.tsx` (`CountryLawHost`, the choose path).
  - `web/src/app/[locale]/results/results-view.tsx:180-230` `ResultsCountryLaw`, `:296-371` `Available` (Country Beta at `:339`).
  - `web/src/interview/autosave.ts:111-235` (states; map `pin_changed`), `web/src/api/saved-cases.ts:42-105` (`autosaveCase` maps the 409 code), and the `AutosaveLine` that renders `autosaveUnavailable`.
  - `web/src/app/[locale]/shared/shared-view.tsx:86-93` banner, `web/src/app/[locale]/received/received-view.tsx:67` banner.
  - `web/src/api/saved-cases.ts:4,198` (`SavedCase` type and the strict list parser) and `web/src/app/[locale]/cases/cases-view.tsx:331` (the row's basis label, today `madhab` name or "schools agree").
  - `web/src/interview/results.ts:39` (`unavailable` projection for Full results, which today drops everything but reason/refusal) and the unavailable branch of `share-preview.tsx` (`:226`).
  - `web/src/i18n/messages.ts`.
- Tests:
  - `api/test_snapshots.py:83, 225, 444` (matrix, writer switch, the current Country refusal test, which must now expect success under w2 and refusal under w1) and `api/fixtures/snapshots/matrix.json`.
  - `api/tests.py:3620` (`SavedCaseTests`, `SavedCaseAutosaveTests`, `ShareTests`, `InviteTests`).
  - `api/test_country_basis.py:46`, `presets/tests.py`, `reports/tests.py:434` (`CountryReportTests`).
  - Web: `case.test.ts`, `saved-cases.test.ts`, `autosave.test.ts`, `shared-view.test.tsx`, `received-view.test.tsx`, `results-view.test.tsx`, `country-law.test.tsx`.
  - e2e: `web/e2e/country-law.spec.ts` and `web/e2e/api.ts` (stubs).
- `_bmad-output/implementation-artifacts/deferred-work.md:874` -- the 14.4 handoff naming 14.6. Mark it resolved.

## Tasks & Acceptance

**Execution:**
- `presets/registry.py` -- `Registry.newer(preset_id, version, today)` and the module helper -- the single authority on "newer".
- `api/snapshots.py` -- the Country pin through encode_v2/decode/lossless_v1, the writer-1 refusal, and removal of `_refuse_country` -- persistence.
- `api/views.py` -- drop the save refusal, add autosave `pin_changed`, scope `school_required`.
- `api/preview.py` -- `country_update` on pinned bodies.
- `reports/report.py`, `draft.html` -- the stamp and newer lines.
- `i18n/terms/*.json`, `i18n/copy-review.json`, `catalog.generated.ts`, `messages.ts` -- the new text.
- `web/src/api/{case,saved-cases}.ts`, `web/src/interview/autosave.ts`, share preview / results / Country-law components, shared and received views -- the offer, Recalculate, the autosave line and the banners.
- Tests: every matrix row. The server side goes in `api/test_country_basis.py` (new `PinnedSavedCaseTests`), `api/test_snapshots.py`, `presets/tests.py` and `reports/tests.py`. Then the web unit tests listed above, plus one e2e in `country-law.spec.ts`: a stubbed preview with `country_update.newer` shows the offer, and clicking Recalculate sends the PATCH with the newer version.
- `deferred-work.md` -- the new texts for native review, and close the 14.4 save-refusal entry.
- `api/views.py SavedCasesView.get`, `web/src/api/saved-cases.ts`, `cases-view.tsx` -- **My cases shows the pin.** Each list row gains `country: {preset_id, preset_version, version_label} | null` (null for School/compare rows; `version_label` from `country_label` in the request language). The strict parser accepts exactly that shape (null or an object with three strings). `cases-view.tsx` shows, for a pinned row, `countryName(locale, preset_id)` plus `version_label` instead of the madhab name or "schools agree"; School and compare rows render as today. Tests: an `api/test_country_basis.py` list assertion of the `country` field for a pinned row and `null` for a School row; a `saved-cases.test.ts` parser case (valid object, null, and a malformed object rejected); and a cases-view assertion that a pinned row never shows "schools agree".
- `share-preview.tsx`, `results-view.tsx` / `web/src/interview/results.ts` -- **The offer shows whenever `newer` is set**, for an `available` or `unavailable` (any reason, including `preset_unavailable` and `citation_missing`) owner preview, beside the existing refusal content. Carry `country_update` through the Full results unavailable projection. Never offer it on `not_ready`/`choose_school` or to recipients. Tests: share preview and Full results each render the offer on an unavailable pinned preview with `newer` set.
- `shared-view.tsx`, `received-view.tsx` -- the banner reads `country_update` from any preview status that carries it (including `not_ready`), not only `available`/`unavailable`.
- Surface-level tests (in addition to the above):
  - `web/e2e/country-law.spec.ts`: after Recalculate, the stubbed reload returns a revision-bearing preview whose `basis`, `presented.basis` and `country_update.pinned` all name the newer version; assert the new Country line and the shares are visible, not only that the offer is gone.
  - `reports/tests.py CountryReportTests`: in the existing real-PDF text-extraction test, assert the extracted text contains the stamp (`zz 2026-01-01`) and, with a newer version, the newer-version line.
  - `AutosaveLine` / the linked interview: a component test (or e2e in `cases.spec.ts`) where autosave returns the full 409 `{code:'pin_changed', detail}` body shows "Save to keep the new country law version in My cases." and does not retry, and an explicit Save clears it.
  - `presets/tests.py`: `newer()` skips a later, already-effective but checklist-ineligible version (returns the qualifying one or `None`), using the existing dated checklist setup.
  - `web/src/api/case.test.ts`: full envelopes with `country_update` for pinned `unavailable/preset_unavailable`, `unavailable/citation_missing`, `unavailable` with a presented refusal, and pinned `not_ready`.

**Acceptance Criteria:**
- Given a Country-pinned Case saved under writer 2, when it is listed, reopened, shared, received and downloaded as a PDF, then every surface shows the same pinned preset and version, and no result or engine stamp is stored.
- Given a newer eligible version, when the owner ignores the offer and keeps editing, then the Saved case's pin never changes (autosave answers `pin_changed`), and no GET changes the working or saved pin.
- Given every existing School, compare, lineage and snapshot test, when they run, then they pass unchanged apart from the replaced Country-refusal test.

## Spec Change Log

### 2026-12-07 — Review loop 1 (bad_spec)

- **Triggering findings:** (1) My cases labels a Country-pinned row "schools agree": the list response carries only `madhab` (`api/views.py:461`, `cases-view.tsx:331`), breaking the AC "when it is listed … every surface shows the same pinned preset and version". The fix needs a new list field, so it is not a patch. (2) The Recalculate offer renders only for `available` previews (`share-preview.tsx:408`, `results-view.tsx:368`), though the spec says the owner sees it whenever `country_update.newer` is set; Full results' unavailable projection drops `country_update`. (3) Several tests observed internal proxies (HTML instead of extracted PDF text, an e2e that kept the old pin after Recalculate, autosave `pin_changed` never driven to the visible line).
- **Amended:** Code Map (list view/parser/cases-view, results unavailable projection); Tasks & Acceptance (My cases `country` field; offer on unavailable owner previews; banners read `country_update` from any status; named surface-level tests).
- **Known-bad state avoided:** a Country case listed as a school agreement with no version; an owner whose pinned version is withdrawn or uncited seeing only a refusal while an eligible newer version exists; green tests while the PDF, the post-Recalculate result or the save-to-keep line are missing.
- **KEEP (attempt 1 passed all verification; re-derive by re-applying it, then add the amendments):** the full attempt is saved at `_bmad-output/implementation-artifacts/spec-14-6-attempt-1.patch` (apply with `git apply` from the repo root; it includes the two new fixtures `api/fixtures/snapshots/v{1,2}-country.json`). Keep in particular: `Registry.newer` + module helper; `_country_basis`/`parse_basis` pin reading in `decode` and `encode_v2` reading `country`; `ensure_writable(case, persist=…)` refusing Country only when persisting under writer 1, with `load_snapshot` not persisting; `_stored_pin` + the `pin_changed` check inside the autosave locked transaction; `country_update` built in `api/preview.py` for every pinned body; `CountryRecalculate` in `country-law.tsx` reusing `setBasis`; the autosave `pinChanged` state and `AutosaveLine` copy; shared/received banner lines; `basis.country_stamp`/`basis.country_newer` catalog terms, `copy-review.json`, regenerated catalog and `validate.ts` changes; matrix rows and `PinnedSavedCaseTests`; the deferred-work entries. New copy added by the amendments (if any, e.g. none is expected for the list label because it reuses `countryName` + `version_label`) must be recorded in `deferred-work.md` for native review.

## Review Triage Log

### 2026-12-07 — Review pass

Reviewers: one combined read-only `codex` call (tier deep, diff 96 kB) covering all five layers.

- verdicts: 47 findings — high 2, medium 9, low 31, false 5, maybe-false 0
- findings:
  - `[medium]` `[bad_spec]` blind-hunter: offer renders only on available results, not when the pinned version is unavailable and a newer one exists — confirmed `share-preview.tsx:408`, `results-view.tsx:368`; amended Tasks (offer on unavailable owner previews).
  - `[low]` `[reject]` blind-hunter: parser accepts `country_update` on a School answer — server never sends it there; the guard adds complexity for an unreachable case.
  - `[low]` `[reject]` blind-hunter: parser does not check `newer` is the same preset and later — server is the single authority (`Registry.newer`); unreachable in practice.
  - `[low]` `[reject]` blind-hunter: parser does not compare `country_update.pinned` with the result pin — both come from the same server body built from the same case; unreachable.
  - `[low]` `[bad_spec]` blind-hunter: e2e Recalculate stub keeps the old pin and only checks the offer disappears — confirmed `country-law.spec.ts:131`; amended Tasks (assert new Country line and shares).
  - `[low]` `[reject]` blind-hunter: `test_snapshots.py:232` compares encoder output with itself on one branch — test nit; the fixture round-trip equality elsewhere covers the codec.
  - `[medium]` `[defer]` blind-hunter: rollback test toggles the writer but runs the new reader — real (the baseline reader refuses Country), but the release-gate rollback-image check is pre-existing design; moot this pass (bad_spec loopback), re-triage next pass.
  - `[low]` `[reject]` blind-hunter: `_stored_pin` treats an unreadable row as unpinned — an unreadable row cannot be opened, so no working case links to it; before this story autosave overwrote such rows too.
  - `[low]` `[reject]` blind-hunter: v1 explicit Country `basis` encode fails after delisting — no writer ever produced a v1 Country basis (writer 1 refuses Country), so no such row exists.
  - `[false]` `[reject]` blind-hunter: tests depend on the live clock being after 2026-06-01 — today is 2026-12-07 and the clock only moves forward, so the future branch is never taken by mistake.
  - `[low]` `[bad_spec]` blind-hunter: PDF assertions inspect HTML or a stubbed renderer — confirmed `reports/tests.py:479`, `api/test_snapshots.py:267`; amended Tasks (extracted-PDF-text assertions).
  - `[low]` `[reject]` edge-case-hunter: unreadable linked snapshot vs unpinned working case — same as the `_stored_pin` row above.
  - `[low]` `[reject]` edge-case-hunter: v1 explicit Country basis encoding — same as above; no such row exists.
  - `[low]` `[reject]` edge-case-hunter: update on an unpinned/different/older preview — same as the parser rows above.
  - `[low]` `[reject]` edge-case-hunter: stale offer clickable while a new preview is pending — `setBasis` carries `expected_revision`; a stale click gets 409 and reconciles; the pin is unchanged.
  - `[medium]` `[bad_spec]` edge-case-hunter: unavailable/uncited old version with eligible newer gets no action — same root cause as the first row.
  - `[low]` `[reject]` edge-case-hunter (claim): `lossless_v1` marks an explicit-basis v1 Country row malformed — no such v1 rows exist (writer 1 never wrote Country).
  - `[high]` `[bad_spec]` edge-case-hunter (claim): My cases shows a Country row as a school agreement with no version — confirmed `api/views.py:461` emits only `madhab`, `cases-view.tsx:331` renders "schools agree" for null; amended Tasks (list `country` field + label).
  - `[false]` `[reject]` edge-case-hunter (claim): Share/WhatsApp save before creating the link, persisting a recalculated pin — that save is the explicit POST saved-cases owner action the intent names as the persistence path; no GET, preview or autosave moves the pin.
  - `[false]` `[reject]` edge-case-hunter (claim): ignoring the offer yields ordinary autosave success, not `pin_changed` — the saved pin stays unchanged either way, which is what the AC requires; `pin_changed` applies once the working pin moved.
  - `[low]` `[defer]` edge-case-hunter (claim): a Country row with lineage cannot open under writer 1 — pre-existing writer-1 lineage refusal in `load_snapshot`, the same for every lineage row; moot this pass, re-triage next pass.
  - `[low]` `[bad_spec]` verification-gap: Recalculate e2e can pass with results gone — same as the e2e row above.
  - `[medium]` `[defer]` verification-gap: rollback check runs the current reader — same as the rollback row above.
  - `[low]` `[bad_spec]` verification-gap: PDF stamp/newer lines unverified in PDF output — same as the PDF row above.
  - `[low]` `[bad_spec]` verification-gap: autosave `pin_changed` never driven to the visible line — amended Tasks (component/e2e test of the full 409 to the save-to-keep line).
  - `[low]` `[bad_spec]` verification-gap: `newer()` not tested against an ineligible later candidate — amended Tasks (`presets/tests.py`).
  - `[low]` `[reject]` verification-gap (other): backfill explicit-basis v1 Country row — no such rows exist.
  - `[false]` `[reject]` verification-gap (other): Share persists the pin before Save — see the Share row above.
  - `[medium]` `[bad_spec]` intent-alignment: list, PDF, recalculation and rollback expectations tested at internal surfaces — amended Tasks with surface-level tests; rollback part deferred as above.
  - `[low]` `[reject]` intent-alignment: `country_update` omitted rather than `null` without a pin — the parser treats absence as null, and omission keeps School/compare bodies byte-identical as the matrix row requires.
  - `[false]` `[reject]` intent-alignment: AC ties ignoring the offer to `pin_changed` — see the matching edge-case row; the pin never changes.
  - `[medium]` `[bad_spec]` intent-alignment: newer metadata supplied on unavailable bodies but action limited to available — same root cause as the first row.
  - `[high]` `[bad_spec]` cross-story-contract: My cases misreads a Country row as schools-agree — same as the My cases row above.
  - `[medium]` `[bad_spec]` cross-story-contract: Share preview drops the update on unavailable — same root cause as the first row.
  - `[medium]` `[bad_spec]` cross-story-contract: Full results unavailable projection drops the update — same root cause; amended Code Map (`results.ts:39`).
  - `[low]` `[bad_spec]` cross-story-contract: Shared view drops the update on pinned `not_ready` — confirmed `shared-view.tsx:87` filters by status; amended Tasks.
  - `[low]` `[bad_spec]` cross-story-contract: Received view drops the update on pinned `not_ready` — confirmed `received-view.tsx:68`; amended Tasks.
  - `[low]` `[reject]` cross-story-contract: backfill explicit-basis v1 Country — no such rows exist.
  - `[medium]` `[defer]` cross-story-contract: rollback release gate checks schema numbers only — same as the rollback row above.
  - `[low]` `[reject]` cross-story-contract: capacity worker counts `pin_changed` as a conflict — no capacity workload changes a pin; operator-only counter.
  - `[low]` `[bad_spec]` cross-story-contract: available+newer envelope not driven through recipient parsers — folded into the amended envelope tests.
  - `[low]` `[bad_spec]` cross-story-contract: available+`newer: null` after PATCH pairs with the old pin — same as the e2e row.
  - `[low]` `[bad_spec]` cross-story-contract: pinned `unavailable/preset_unavailable` full envelope untested across the boundary — amended Tasks (`case.test.ts` envelopes).
  - `[low]` `[bad_spec]` cross-story-contract: pinned `unavailable/citation_missing` with `country_update` untested — amended Tasks.
  - `[low]` `[bad_spec]` cross-story-contract: pinned `unavailable` with presented refusal plus update untested — amended Tasks.
  - `[low]` `[bad_spec]` cross-story-contract: pinned `not_ready` envelope untested — amended Tasks.
  - `[low]` `[bad_spec]` cross-story-contract: autosave 409 `pin_changed` full flow untested — same as the autosave row above.

### 2026-12-07 — Review pass (after loop 1)

Reviewers: one combined read-only `codex` call (tier deep, diff 126 kB) covering all five layers.

- verdicts: 41 findings — high 0, medium 5, low 31, false 5, maybe-false 0
- findings:
  - `[low]` `[reject]` blind-hunter: `encode_v2` prefers top-level `country` over an explicit `basis` — `export_snapshot` emits `country` and never an explicit basis, so no snapshot reaching the encoder carries both.
  - `[low]` `[reject]` blind-hunter: `_stored_pin` treats an unreadable row as unpinned — carried: an unreadable row cannot be opened, so no working case links to it; before this story autosave overwrote such rows too.
  - `[low]` `[reject]` blind-hunter: parser accepts `pinned` disagreeing with the result Basis — carried: both come from the same server body; unreachable.
  - `[low]` `[reject]` blind-hunter: parser accepts a `newer` of another country or an older version — carried: `Registry.newer` is the single authority; unreachable.
  - `[low]` `[reject]` blind-hunter: parser accepts `country_update` on a School/compare preview — carried: the server never sends it there.
  - `[false]` `[reject]` blind-hunter: tests depend on the clock being after 2026-06-01 — carried: today is 2026-12-07 and the clock only moves forward.
  - `[low]` `[reject]` blind-hunter: the two test preset versions have identical rules — the story asserts the pin and labels move; evaluating under a given version is covered by the 14.3–14.5 preset tests.
  - `[low]` `[reject]` blind-hunter: `test_snapshots.py:232` self-comparison branch — carried: test nit; the fixture round-trip equality covers the codec.
  - `[low]` `[patch]` blind-hunter: e2e PATCH stub ignores `expected_revision` — the stub now refuses a missing/stale revision and the full PATCH body is asserted.
  - `[low]` `[patch]` blind-hunter: the deferred-work 14.6 handoff says the offer never shows beside refusals — sentence corrected to match the code.
  - `[low]` `[reject]` edge-case-hunter: contradictory explicit basis and `country` in the encoder — same as the first row.
  - `[low]` `[reject]` edge-case-hunter: unreadable linked snapshot vs unpinned working case — carried (see above).
  - `[low]` `[reject]` edge-case-hunter: update unrelated to the displayed calculation — carried (see the parser rows).
  - `[low]` `[reject]` edge-case-hunter: offered version of another preset or not later — carried.
  - `[medium]` `[patch]` edge-case-hunter: My cases list is localized in the browser language, not the page locale — confirmed `saved-cases.ts:203` sends no `Accept-Language`; `listSavedCases` now takes the page locale and sends it, with a header assertion.
  - `[low]` `[reject]` edge-case-hunter: Full results Recalculate on a linked case gives no save-to-keep feedback there — Full results has no autosave coordinator (as for every 14.4 basis change there); the saved row keeps its pin by design and the line appears once the Interview autosave runs; adding coordinator wiring is new behaviour for a rare path.
  - `[low]` `[reject]` edge-case-hunter (claim): backfill skips an explicit v1 Country basis — carried: writer 1 never wrote Country, so no such row exists.
  - `[false]` `[reject]` edge-case-hunter (claim): leaving a pin for a disagreeing compare case answers `school_required`, not `pin_changed` — nothing is written either way and the stored pin is untouched; `school_required` is the existing refusal for an unsaveable compare case.
  - `[false]` `[reject]` edge-case-hunter (claim): ignoring the offer gives ordinary autosave success — carried: the stored pin never changes, which is the AC.
  - `[medium]` `[defer]` verification-gap: the rollback gate never runs the prior image's reader — carried; pre-existing release-gate design; deferred below.
  - `[low]` `[reject]` verification-gap: no linked Full results Recalculate + Save journey — same as the Full results row above; the autosave refusal-to-line path is covered by `autosave-line.test.tsx` and the server flow by `test_recalculate_then_autosave_waits_for_an_explicit_save`.
  - `[medium]` `[patch]` verification-gap: My cases date in the browser language — same root cause as the locale row; patched there.
  - `[low]` `[patch]` verification-gap: Recalculate e2e accepts a PATCH without a revision — same as the e2e row; patched there.
  - `[low]` `[patch]` verification-gap: PDF extraction checks the date but not the sentence — the real-PDF extraction test now also asserts the English newer-version sentence (the test is skipped on this machine without WeasyPrint).
  - `[false]` `[reject]` intent-alignment: matching-pin autosave contradicts the AC — carried: the stored pin stays unchanged.
  - `[low]` `[reject]` intent-alignment: `country_update` omitted instead of `null` without a pin — carried: the parser treats absence as null; omission keeps School bodies byte-identical as the matrix requires.
  - `[medium]` `[defer]` intent-alignment: rollback image vs writer-setting reading — same as the rollback gate row.
  - `[low]` `[reject]` intent-alignment: evidence lives at different boundaries — descriptive; the loop-1 surface tests landed (extracted PDF text, post-Recalculate e2e, autosave line); remaining gaps are logged as residual risks.
  - `[low]` `[reject]` intent-alignment: backfill of an explicit v1 Country basis — carried: no such rows exist.
  - `[false]` `[reject]` intent-alignment: a stale Full results Recalculate reloads without the conflict alert — the matrix row says "409 conflict reconciles; pin unchanged", which the reload does (the 14.4 `ResultsCountryLaw` conflict path).
  - `[medium]` `[defer]` cross-story-contract: rollback gate cannot tell readers that understand the Country variant — same as the rollback gate row.
  - `[low]` `[reject]` cross-story-contract: backfill explicit Country basis — carried.
  - `[low]` `[reject]` cross-story-contract: capacity preview harness ignores `country_update` and would fail a Country `not_ready` — no Country capacity workload exists; out of this story's consumers.
  - `[low]` `[reject]` cross-story-contract: capacity counts `pin_changed` as a conflict — carried: no workload changes a pin.
  - `[low]` `[reject]` cross-story-contract: shared parser does not cross-check update vs basis — carried (see the parser rows).
  - `[low]` `[reject]` cross-story-contract: pinned `available` share/received wrapper envelope untested — the share and invite wrappers hand the body to the same `parseServedPreview` the live tests cover, and `api/test_snapshots.py` drives both recipient routes on a saved pinned row.
  - `[low]` `[reject]` cross-story-contract: pinned `preset_unavailable` recipient envelopes — the shared/received component tests render the pinned unavailable banner; the server form is covered by `test_an_unavailable_pin_opens_and_substitutes_nothing`.
  - `[low]` `[reject]` cross-story-contract: pinned `citation_missing` null-newer live envelope — `case.test.ts` covers the refused variants with an update; null-newer is the same parser branch as the available null-newer case already tested.
  - `[low]` `[reject]` cross-story-contract: pinned refusal envelope on share/received — same parser path as above; recipients render the banner from `country_update` for any status.
  - `[low]` `[reject]` cross-story-contract: pinned `not_ready` skips the live revision envelope — the revision wrapper is status-independent and already tested; the received component test covers the pinned `not_ready` banner.
  - `[low]` `[reject]` cross-story-contract: compare row with `madhab: null, country: null` not driven through My cases — the render treats null and absent `country` the same, and the existing schools-agree row tests cover `madhab: null`.

## Design Notes

**Why `country_update` sits outside PresentedResult.** Newer-version availability is registry state on the day of the request, not part of the calculation. Keeping it beside `presented` (like `revision`) avoids a contract bump and keeps the PresentedResult deterministic for the same inputs and pin.

**Why autosave refuses instead of persisting.** AD-20 says autosave "never changes a pinned version", and the story says the SavedCase changes only through explicit save. Skipping the pin while saving the family would store a family under one version with shares the owner saw under another, so the whole autosave waits for the explicit Save.

**Why a pin is read without the registry.** AD-18 requires an unavailable pinned version to give a typed error, never a substitution. Rejecting the snapshot at decode would lock the owner out of their family. Reading the pin as is, and letting preview return `preset_unavailable`, keeps the family editable and the numbers absent.

## Verification

**Commands:**
- `uv run python -m unittest engine.tests.test_purity engine.tests.test_contracts` -- expected: OK
- `uv run python manage.py test presets presentation reports i18n api.test_country_basis api.test_snapshots api.tests --noinput --keepdb --parallel 2 --exclude-tag slow` -- expected: all pass
- `uv run python manage.py check` -- expected: no issues
- `cd web && node scripts/i18n.mjs && npm test && npx tsc --noEmit` -- expected: no drift; all pass; no errors
- `cd web && npm run build && npx playwright test e2e/country-law.spec.ts e2e/cases.spec.ts e2e/shared.spec.ts --project=chromium` -- expected: pass

## Auto Run Result

Status: done

**Summary.** A Country-pinned Case now saves under the schema-2 writer as `basis: {kind:'country', …}` and reads back without consulting the registry, so a withdrawn version still opens and previews as `unavailable/preset_unavailable`. Writer 1 refuses a Country save with `unsupported_content`. `Registry.newer` decides whether a later eligible, non-future version exists. Every pinned preview carries `country_update {pinned, newer}`. The owner sees "A newer version … Recalculate?" in Share preview and Full results, beside an available answer or a refusal; Recalculate goes through the existing `setBasis`. Autosave answers 409 `pin_changed` when the working pin differs from the row's, and the autosave line shows the save-to-keep copy until an explicit Save. My cases shows the country name and version for a pinned row. Shared and received banners add the Country line and the newer-version note (no button). The draft PDF stamps `preset_id preset_version` and, when one exists, the newer-version line.

**Files changed.**
- `presets/registry.py`: `Registry.newer` and its module helper.
- `api/snapshots.py`: the pin goes through `encode_v2`, `decode` and `lossless_v1`; `_refuse_country` is removed; `ensure_writable(persist=…)` refuses Country under writer 1.
- `api/views.py`: Country saves are allowed; `school_required` applies to compare only; autosave answers `pin_changed`; list rows carry `country`.
- `api/preview.py`: `country_update` on every pinned body.
- `reports/report.py`, `reports/templates/reports/draft.html`: the stamp and newer-version lines.
- `i18n/terms/{ar,en,fr}.json`, `i18n/copy-review.json`, `i18n/tests.py`, `web/src/i18n/{catalog.generated,messages,validate}.ts`: the new catalog terms and UI copy.
- `web/src/api/case.ts`: parses `country_update`.
- `web/src/api/saved-cases.ts`: maps `pin_changed`, the list `country` field, and list `Accept-Language`.
- `web/src/interview/{autosave,results}.ts`: the `pinChanged` state; the unavailable projection carries the update.
- `country-law.tsx`, `share-preview.tsx`, `results-view.tsx`, `autosave-line.tsx`, `cases-view.tsx`, `shared-view.tsx`, `received-view.tsx`: the offer, the autosave line, the list label and the banners.
- Fixtures: `api/fixtures/snapshots/{matrix,v1-country,v2-country}.json`.
- Tests:
  - server: `api/test_country_basis.py` (`PinnedSavedCaseTests`), `api/test_snapshots.py`, `presets/tests.py`, `reports/tests.py`
  - web unit: `case`, `saved-cases`, `autosave`, `autosave-line` (new), `cases-view`, `country-law`, `results-view`, `shared-view`, `received-view`, `validate`
  - e2e: `web/e2e/country-law.spec.ts`
- `_bmad-output/implementation-artifacts/deferred-work.md`, `epic-12-copy-review-checklist.md`: the new texts for native review; the 14.4 save-refusal handoff closed.

**Review findings.**
- **Loop 1: bad_spec loopback.** My cases labelled a Country case "schools agree", the offer was missing beside refusals, and several tests checked internal proxies. The spec was amended, the code reverted and re-derived from the saved attempt (`spec-14-6-attempt-1.patch`, gitignored), and the amendments added.
- **Pass 2: four patches.** The rows are in the triage log above.
  - My cases list localized by page locale (medium).
  - e2e PATCH revision asserted (low).
  - deferred-work handoff sentence corrected (low).
  - PDF extraction asserts the newer sentence (low).
- **Deferred:** one item, the rollback release gate (medium; see frontmatter `deferred`).
- **Rejected:** every other finding, each with its reason in the triage log. The main themes:
  - parser cross-checks of server-authored data
  - unreachable v1 explicit-basis Country rows
  - capacity harness Country workloads that don't exist
  - the matching-pin autosave reading of the AC
  - `country_update` omitted rather than `null` to keep School bodies byte-identical

**Follow-up review recommendation:** false. This pass patched no high entry and one medium entry (one high, zero medium, three low would be needed to trigger it; actual: high 0, medium 1, low 3).

**Verification.** All passed after the final patches:
- `unittest engine.tests.test_purity engine.tests.test_contracts`: OK.
- `manage.py check`: no issues.
- `manage.py test presets presentation reports i18n api.test_country_basis api.test_snapshots api.tests --keepdb --parallel 2 --exclude-tag slow`: 575 tests OK (3 skipped).
- `node scripts/i18n.mjs`: no drift.
- `npm test`: 1049/1049.
- `tsc --noEmit`: clean.
- `npm run build`: OK.
- Playwright `country-law`, `cases`, `shared` (chromium): 97 passed.
- Matrix test audit: every I/O row has a covering test that ran.

**Residual risks.**
- The real-PDF text-extraction test is skipped on this machine because WeasyPrint's native libraries are missing. The stamp and newer-version lines in actual PDF output are verified only in CI or on a machine with WeasyPrint.
- Rollback to a pre-14.6 image after Country rows exist would hide them (deferred).
- Full results Recalculate on a linked case shows no save-to-keep line until the Interview autosave runs.
- The new ar/fr copy awaits native review (recorded in `deferred-work.md`).
