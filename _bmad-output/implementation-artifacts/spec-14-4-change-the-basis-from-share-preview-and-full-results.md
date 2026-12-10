---
title: 'Story 14.4: Change the Basis from Share preview and Full results'
type: 'feature'
created: '2026-12-06'
status: 'done'
baseline_revision: '75a30ea6b20913ebbbcf9066c6dee1e65cc1e428'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-14-context.md'
  - '{project-root}/_bmad-output/planning-artifacts/ux-designs/ux-mawareeth-2026-11-16/DESIGN.md'
warnings: ['oversized']
deferred:
  - summary: >-
      Interview relationship guidance under a Country pin uses the preset's default School, while the calculation uses the preset's full RuleSet.
    evidence: |-
      heir_options and the placement description take only a School code (api/anonymous_case.py case_school), as the spec chose. With a preset that overrides a blocking rule (for example Saudi grandfather-excludes-siblings, story 14.8), a sibling could be shown unblocked in the editor and then get no share. The test-only zz preset overrides nothing, so no family shows it today. Fix needs heir_options to take a RuleSet.
    location: >-
      api/anonymous_case.py case_school, heir_options callers
    severity: medium
  - summary: >-
      A Country-pinned case still offers Save, Share and autosave, which the server refuses with unsupported_content, and the web clients show a generic failure instead of the reason.
    evidence: |-
      api/views.py _prepare_save refuses every pinned case until story 14.6. web/src/api/saved-cases.ts saveCase, autosaveCase and createSavedCase map this 400 to a generic failure, and auth-gate.tsx shows a retryable-looking error. Story 14.6 lifts the refusal; until then a signed-in visitor cannot tell why saving fails.
    location: >-
      web/src/api/saved-cases.ts:42-105, web/src/app/[locale]/results/auth-gate.tsx:66-116
    severity: medium
  - summary: >-
      The draft PDF of a Country-pinned case shows the Country line and shares without the Country Beta notice.
    evidence: |-
      reports/views.py draft_pdf_response builds from preview.preview, which now serves the Country result; reports/report.py keeps only the disclaimer notice. Story 14.5 owns the PDF header (preset name, version date, Beta).
    location: >-
      reports/report.py:85-101
    severity: medium
---

<intent-contract>

## Intent

**Problem:** A Case can hold only a School (`madhab`) or compare. Nothing lists the live Country presets. The Basis command (`PATCH /api/case/`) takes only `madhab`, so it cannot return to compare. Preview evaluates a Country Basis with the default School's rules instead of the preset's rules.

**Approach:**
- Let the live session Case pin a Country version, or reset to compare, through the existing revision-aware `set_basis` command.
- Serve the registry's live choices from a new read-only endpoint.
- Evaluate a Country Basis with the preset's own RuleSet, and present it with a Country line and a Beta notice.
- Add a quiet "Calculate under a country's law" link that opens a Country list in Share preview, the summary sheet and Full results.

## Boundaries & Constraints

**Always:**
- **Session storage.** A session Case may carry an optional input `country: {preset_id, preset_version}`.
  - `madhab` is `None` whenever `country` is set.
  - Setting a School clears `country`. Compare clears both.
  - `export_snapshot` writes `country` only when present, so existing cases export byte-for-byte as before.
  - `read_snapshot` keeps a well-formed pin without checking eligibility, and drops a malformed one.
  - The Case dict that `get` returns gains a derived `basis` (the dumped Basis: compare, school or country).
- **The `set_basis` command (`PATCH /api/case/`).** The body has exactly one of the legacy `madhab` or a new `basis`.
  - The `basis` is parsed with `engine.contracts.basis.parse_basis`.
  - A Country basis is checked with `presets.registry.resolve`. When unavailable, return 400 `{'code': 'preset_unavailable'}`. A malformed basis returns 400 `{'code': 'invalid_basis'}`. A School outside `MADHABS` returns 400 as today. None of these writes.
  - Revisions, conflicts (409), expiry (404) and throttling stay as `respond_to_command` already does.
  - The metric `basis_chosen` records `basis_kind` and `basis_id` (school code, preset id, or none for compare), with no family data.
- **Live choices: `GET /api/presets/`.** It is `AllowAny` and `never_cache`.
  - Response: `{choices: [{preset_id, preset_version, name, version_label, beta}]}` from `registry.choices()` in registry order.
  - `name` is the Babel territory name of `preset_id.upper()` in the request Locale. `version_label` is Babel `format_date(..., format='long')`.
  - Both come from one helper, `presentation/countries.py` `country_label(preset_id, version, locale)`, which preview also uses.
  - An empty registry gives `{choices: []}`. An unexpected error gives 503, never invented choices.
  - The browser holds no preset list.
- **Preview under a Country pin** (`api/preview.py full_preview`):
  - Resolve with `registry.resolve` to get a `ResolvedBasis(CountryBasis, rule_set.school)`.
  - Evaluate only the preset's `rule_set`: `presentation.compare.outcome` takes an optional `rule_set` used for the Country Basis. Presentation stays registry-free.
  - The body is the single-School shape (`available`/`unavailable` with `reason`, `madhab: None`, `presented`). Its legacy `basis` block gains `country`.
  - An unavailable pin returns `{status: 'unavailable', reason: 'preset_unavailable', madhab: None, basis, presented: None}`. It never substitutes a version or a School.
  - Admissibility (`heir_options`) under a Country pin uses the preset's School (`basis_presets()`), else `None`.
- **PresentedResult.** For a Country `answer`, `school_line` is `{code: 'country', text}`. The text is catalog term `basis.country_line` with placeholders `{country}` and `{date}`, and it shows even when every School agrees.
  - Add notice code `country_beta` (catalog `notice.country_beta`, from EXPERIENCE.md line 66) to `NOTICE_CODES` and `ENABLED_NOTICES`. It applies only for a Country Basis whose version is Beta.
  - `present()` takes optional `country={'name', 'version_label', 'beta'}`.
  - Mirror the allowed codes in `engine/contracts/presented.py` and `web/src/contracts/presented.ts`. A Country answer requires the `country` line.
- **Saving.** `api/views.py _prepare_save`, shared by save, update and autosave, refuses a Country-basis Case with the existing 400 `unsupported_content` and writes nothing. Keep `_refuse_country` in snapshots. Story 14.6 lifts both after the rollback round-trip tests. The live session keeps its pin.
- **Web: `CountryLawLink`.**
  - Teal underlined text button, `min-h-11`, focus ring (the pattern of `death-breadcrumb.tsx:69`).
  - It sits in `SharePreviewBody` for every kind except `waiting` and `none`, which covers incomplete, refused and error.
  - It also sits on Full results in every non-empty state.
  - It is shown independently of the School prompt.
- **Web: `CountryLawList`.**
  - Opening it fetches the choices: a status line while loading.
  - A choice-card per choice (`school-choice.tsx:87` classes, 2px border, checked when the case is pinned to it). Each card shows the name, the version date, and a `badge-beta` pill when `beta`. One non-dismissible explanation sits under the cards whenever any card is Beta.
  - A secondary "Back to all four Schools" button.
  - Empty: "No country law is available yet." Failed: an explanation plus Retry.
  - Inside the summary sheet, the list replaces the sheet body: one `<dialog>`, never stacked. Elsewhere (in-flow preview, Full results), the link opens one `<dialog>` that holds the list.
  - Close or Escape returns to the opener: the sheet's preview mode, or focus on the link.
- **Choosing.** Choosing a card or Back calls `setBasis` (`web/src/api/case.ts`, built on `write()` like `setMadhab`), then refreshes. The interview flow uses the `choose` path (updated → settle, replaced → reconcile with conflict, gone → expired). Full results uses `reload`.
  - The list closes only on `updated`.
  - On failure, offline or `preset_unavailable`, the list stays with a `role=alert` message. The choice is never shown as applied, and obsolete responses are discarded by the existing revision guards. `previewKey` includes the basis.
- **Showing a Country result.** Under a Country result, preview and results show the `country` line. With `country_beta` they also show the Beta badge beside the notice text, with both non-dismissible. An unavailable pin shows "This country law is no longer available" with the link to the list.
- **Copy.** New UI copy goes in `web/src/i18n/messages.ts` (ar/en/fr). New catalog terms go in `i18n/terms/*.json` with `review: pending`, followed by `node web/scripts/i18n.mjs --write`. Record every new text in `deferred-work.md` for native review. "Beta"/"تجريبي" keeps its source-assumption status.

**Never:**
- No Interview Basis step. New Cases start on compare.
- No smart-prompt (FR-14), citations (14.5), saved or shared pins or recalculation (14.6), or required Country facts or refusals beyond today's (14.7).
- No real SA/LB preset. Production stays empty, because unchecked fixtures load only with `PRESETS_ALLOW_UNCHECKED`.
- No new model, table or migration. No engine changes, no preset-id branches anywhere, no Country gap-School prompt, no reimplementation of `SchoolChoice`.
- No hard-coded preset list in the browser. No family data in logs or metrics.

## I/O & Edge-Case Matrix

The fixture is `zz@2026-01-01` (Beta, Hanbali default), loaded with `PRESETS_ALLOW_UNCHECKED=True` (override settings and clear `registry._build`'s cache).

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| List | GET presets/ with the fixture loaded | one choice: zz, 2026-01-01, beta true, localized name and date | — |
| List empty | default settings | `{choices: []}`; web says no law is available | — |
| Pin | PATCH `{basis:{kind:country,preset_id:zz,preset_version:2026-01-01}, expected_revision:r}` | 200; revision r+1; case.basis is country; madhab is None | — |
| Country preview | pinned; wife + son | available; presented school_line code `country`; `country_beta` notice | — |
| Back | PATCH `{basis:{kind:compare}}` | 200; basis compare; preview back to agreement or choose_school | — |
| School after country | PATCH `{madhab:hanbali}` | country cleared | — |
| Unavailable choice | PATCH with zz@2025-01-01, or unchecked off | 400 preset_unavailable; revision unchanged | web keeps the list open with an alert |
| Stale | PATCH with an old expected_revision | 409 conflict; nothing written | web reconciles; the choice is not applied |
| Both keys or bad basis | `{madhab, basis}` / `{basis:{kind:x}}` | 400; nothing written | — |
| Pin becomes unavailable | pinned, then the fixture is unloaded | preview unavailable `preset_unavailable`, presented null | web shows "no longer available" and the link |
| Save under country | POST or autosave with a pinned case | 400 unsupported_content; nothing written | existing save-error UI |
| Old session | stored case without `country` | reads and exports exactly as before | — |

</intent-contract>

## Code Map

- `api/views.py:121-137` -- `CaseView.patch`, the `set_basis` command. `:177-223` `respond_to_command`. `:474-500` `_prepare_save` (shared with autosave `:538`). `:62-69` is the AllowAny never_cache pattern for the new presets view.
- `api/urls.py` -- add `presets/` next to `case/preview/`, before the catch-all `re_path`.
- `api/anonymous_case.py`:
  - `MADHABS:28`.
  - `get/read_snapshot:436-480` (reads `madhab`; add `country` and the derived `basis`).
  - `_save:518`.
  - `set_madhab:553` (clear `country`). Add `set_basis`.
  - `heir_options` callers `:469, :622, :750, :778-783`.
  - `export_snapshot:1253`.
- `api/preview.py` -- `basis(case):64` (add `country`), `full_preview:270-299` (`basis_from_madhab` from `calc/adapters.py:14`), `_body`. The view adds `revision` (`views.py:365`).
- `api/snapshots.py:91-94` -- `_refuse_country`. Keep it. v1 `decode` uses `basis_for_snapshot`, which ignores the `country` key. That is why `_prepare_save` must refuse first.
- `presets/registry.py:238-250` -- `choices()`, `resolve()`, `basis_presets()`, and `_build` (lru_cache). Tests toggle settings at `presets/tests.py:248-281`.
- `presentation/compare.py:22-32` -- `outcome` (add an optional `rule_set`). `presentation/present.py:189-262` -- `present`, `school_line` at `:231`. `presentation/notices.py` -- `NOTICE_CODES`, `ENABLED_NOTICES`, `notice_text`. `presentation/countries.py` (new).
- `engine/contracts/presented.py:249, 291, 310-323` -- school_line codes, notice codes, Country answer rule. `web/src/contracts/presented.ts:220, 255, 271-275` -- the mirror.
- `i18n/terms/{ar,en,fr}.json` (`basis.*` at the top), `i18n/copy-review.json:~3237` (beta-law topic, now built), `web/src/i18n/validate.ts:469`.
- `web/src/api/case.ts`:
  - `Case:134-160` (add `basis`).
  - `MadhabResult:275`, `write():607-646`, `setMadhab:684-710`. Add `setBasis` and `fetchCountryChoices`.
  - `PreviewBasis:965`, `parseBasis:1022` (accept `country`), `parsePreview:1110` (accept `unavailable` + `preset_unavailable` with `presented: null`).
- `web/src/interview/preview.ts:9-21` -- `previewKey` (add the basis). `:69-85` -- reconcile and acceptRevision.
- `web/src/interview/flow.ts:800-845` -- `choose`. `web/src/app/[locale]/interview/start-case.tsx:188-213` -- `perform("choose")`. `:869-880` -- controller mount.
- `web/src/app/[locale]/interview/share-preview.tsx`:
  - `PreviewContent:36-43`, `SharePreviewBody:264-387`.
  - notices `:354-379` (render `country_beta` like `locale_beta`), `AvailableShares:389-454`.
  - `SharePreviewSummary:610-790`: dialog, focus `:720-735`, Escape `:756`.
- `web/src/app/[locale]/results/results-view.tsx` -- `render:88-111`, `:144-164`, `Available:227-379` (school line `:286`), `linkClass:38`. `web/src/interview/results.ts:14-46`.
- `web/src/app/[locale]/interview/school-choice.tsx:85-101` -- choice-card classes. `web/src/ui.ts` -- buttons and focus. `globals.css:12,45` -- `accent-soft`.
- `web/src/i18n/messages.ts` -- `Messages` type `:42-392` (`interview` `:65-265`, `results` `:266+`), ar `:398`, en `:787`, fr `:1177`.
- Tests:
  - `api/tests.py:347-362` (PATCH), `:1374-1384`, `:1739-1830` (preview).
  - `api/test_case_commands.py:64-129`, `presentation/tests/test_present.py:448-605`.
  - `web/src/app/[locale]/interview/share-preview.test.tsx`, `results/results-view.test.tsx`, `web/src/api/case.test.ts`, `web/src/test/preview-fixtures.ts`.
  - e2e uses mocked routes: `web/e2e/api.ts`, `web/e2e/results.spec.ts`, `web/e2e/interview.spec.ts`.

## Tasks & Acceptance

**Execution:**
- `presentation/countries.py` (new), `presentation/compare.py`, `presentation/present.py`, `presentation/notices.py`, `engine/contracts/presented.py` -- Country label helper, preset rule set, `country` line and `country_beta` notice. -- present a Country result honestly.
- `i18n/terms/{ar,en,fr}.json`, `i18n/copy-review.json`, `web/src/i18n/catalog.generated.ts` -- `basis.country_line` and `notice.country_beta`. -- catalog-owned text.
- `api/anonymous_case.py`, `api/preview.py`, `api/views.py`, `api/urls.py` -- session `country`, `set_basis`, the PATCH `basis` body, the presets endpoint, Country preview, and the save refusal. -- server half.
- `api/test_country_basis.py` (new) plus updates to `api/tests.py`, `presentation/tests/test_present.py` and fixtures -- every matrix row. -- known answers.
- `web/src/contracts/presented.ts`, `web/src/api/case.ts`, `web/src/interview/preview.ts`, `web/src/interview/flow.ts`, `web/src/interview/results.ts` -- parsing, `setBasis`, `fetchCountryChoices`, and the preview key. -- client contract.
- `web/src/app/[locale]/interview/country-law.tsx` (new), `share-preview.tsx`, `start-case.tsx`, `results/results-view.tsx`, `web/src/i18n/messages.ts` -- link, list, sheet mode, dialog, Beta badge and copy. -- the UI.
- Web unit tests (`country-law.test.tsx` new, `share-preview.test.tsx`, `results-view.test.tsx`, `case.test.ts`) and one mocked e2e spec, `web/e2e/country-law.spec.ts`. The e2e covers: link → list → choose → Country line and Beta; Back → compare; Escape returns focus to the opener; and an axe check in RTL ar.
- `_bmad-output/implementation-artifacts/deferred-work.md` -- the new text for native review, and the saved/shared Country pin refusal that 14.6 lifts.

**Acceptance Criteria:**
- Given a new Case, when it starts, then its basis is compare, there is no Basis step, and the School prompt appears only when the Schools differ.
- Given Share preview (in flow and in the summary sheet) and Full results in prompt, refused, error, choose and available states, when they render, then the "Calculate under a country's law" link is present and works with keyboard and touch (44px).
- Given the Country list in ar, en and fr, when it renders, then it shows only server choices with name, date, Beta and Back. In the summary sheet it replaces the sheet body with no second dialog. Close or Escape restores focus to the opener.
- Given a Country choice is accepted, when preview and results refresh, then they show the Country line and the Beta notice and badge, even when the shares equal every School.
- Given the purity gate and every existing School fixture and parity test, when they run, then they pass unedited.

## Spec Change Log

## Review Triage Log

### 2026-12-06 — Review pass
- Reviewers: one combined read-only codex call (tier deep, diff 169 kB) covering blind-hunter, edge-case-hunter, verification-gap, intent-alignment and cross-story-contract. The step-03 implementer had been stopped (it left verification unfinished), so the parent applied the patches.
- verdicts: 48 findings — high 0, medium 14, low 31, false 3, maybe-false 0
- findings:
  - `[medium]` `[patch]` blind: a Country refusal with a populated presented result is rejected by the browser parser, so a family the law cannot calculate shows a generic failure. `parsePreview` now accepts an `unavailable` Country body whose presented basis is the same pin (and rejects a Country presented result on an unpinned case); test `a Country law that refuses the family is unavailable with its own refusal, only for the same pin`.
  - `[low]` `[reject]` blind: the Beta notice on a Country refusal is not rendered. A refusal shows no numbers; carrying the presented notices through the refused content of both surfaces adds plumbing, and refusals under the test-only preset are rare.
  - `[medium]` `[defer]` blind: relationship guidance uses the preset's default School while calculation uses its RuleSet. The spec chose the School for heir_options; a RuleSet-aware heir_options is needed once a real preset overrides blocking (14.8). Deferred.
  - `[low]` `[reject]` blind: preset eligibility is checked before revision reconciliation. Needs a stale tab and a law withdrawn at the same moment; moving the check into the command adds a branch.
  - `[low]` `[patch]` blind: `outcome` could evaluate a Country Basis without the preset RuleSet. It now raises `rule_set_required`; tests updated.
  - `[false]` `[reject]` blind: a Case with a non-null madhab and a Country basis is accepted. The server never produces it (`read_snapshot` clears madhab whenever a pin is read).
  - `[low]` `[patch]` blind: a Case without a served basis (older server) is treated as compare, so Back closes without resetting a School. New `caseBasis(kase)` derives School or compare from madhab; used by Share preview and Full results.
  - `[low]` `[patch]` blind: a standalone body with no choose callback rendered a no-op list. The link is now rendered only with `onChooseBasis` (or the sheet's opener); component test extended.
  - `[low]` `[patch]` blind: focus is lost when the list closes and the link is not rendered yet. Focus now falls back to the sheet heading.
  - `[low]` `[reject]` blind: Full results reloads silently when another tab wins the write. Same behaviour as the shipped School choice on Full results (`onChosen=reload` on replaced); the reload shows the winning Basis.
  - `[medium]` `[defer]` blind: a pinned case still offers Save/Share, which the server refuses; the client shows a generic error. The refusal is the spec's interim until 14.6; deferred with the client-side message.
  - `[medium]` `[patch]` edge: Country refusal with presented result (same as blind row 1). Same patch.
  - `[low]` `[patch]` edge: standalone body without a callback (same as blind row 8). Same patch.
  - `[low]` `[patch]` edge: legacy Case without basis (same as blind row 7). Same patch.
  - `[false]` `[reject]` edge: Case with madhab and a Country basis (same as blind row 6). Unreachable from the server.
  - `[low]` `[reject]` edge: stale revision plus unavailable preset (same as blind row 4).
  - `[low]` `[patch]` edge: focus target absent after a switch (same as blind row 9). Same patch.
  - `[false]` `[reject]` edge: the sheet closes when a conflicting tab chose the same Basis. The case then does hold that Basis, so closing is correct and nothing is reported as applied that is not.
  - `[low]` `[reject]` edge: the previous Basis's shares stay visible while the new preview is pending or offline. This is the shipped stale-preview behaviour for every case change (rows kept and muted under the revision guard); the preview key includes the pin.
  - `[medium]` `[defer]` edge: guidance vs RuleSet (same as blind row 3).
  - `[low]` `[patch]` edge: Country evaluation without a RuleSet (same as blind row 5). Same patch.
  - `[low]` `[reject]` edge (claim): a fresh incomplete Interview cannot open the Country list. The Interview shows no Share preview at all for a fresh prompt (the summary bar appears only for settled content, owner decision 2026-11-28); an open sheet keeps the link through a later prompt, and Full results offers it in the incomplete state.
  - `[medium]` `[patch]` edge (claim): Country refusal rejected by the parser (same as blind row 1). Same patch.
  - `[low]` `[reject]` verification-gap: no Interview journey for an incomplete case opening the picker (same as edge row 11).
  - `[low]` `[reject]` verification-gap: shares shown during a Basis switch are untested (same as edge row 8; shipped stale-preview behaviour).
  - `[low]` `[patch]` verification-gap: the HTTP test fixture cannot reveal a fallback to School rules. Closed by the `rule_set_required` patch: dropping the RuleSet in `_country_preview` now raises and fails the Country preview tests.
  - `[medium]` `[patch]` verification-gap: Country refusals never cross the browser boundary (same as blind row 1). Parser test added.
  - `[low]` `[patch]` verification-gap: the autosave-named test only hit manual Save. Added `test_a_linked_case_pinned_later_is_not_autosaved` (row unchanged after a 400 `unsupported_content`).
  - `[low]` `[reject]` verification-gap: conflict, offline and zoom/theme/French checks of the switching journey. Unit tests cover close-on-accept, refusal alerts and focus; the e2e covers en/ar with axe; the epic gate reruns the e2e specs.
  - `[medium]` `[defer]` verification-gap (other): the draft PDF of a pinned case carries the Country line without the Beta notice. Story 14.5 owns the PDF header; deferred, and the deferred-work note was corrected.
  - `[low]` `[reject]` intent-alignment: the incomplete Interview has no opener (same as edge row 11).
  - `[low]` `[reject]` intent-alignment: required-fact outcomes and the full a11y matrix are outside the Country tests. Required facts are 14.7 (`required_facts` returns `()`); no Country fact exists yet.
  - `[medium]` `[patch]` cross-story: `parsePreview` rejects a resolved Country refusal (same as blind row 1). Same patch.
  - `[low]` `[reject]` cross-story: Share preview drops the Beta notice on a refusal (same as blind row 2).
  - `[low]` `[reject]` cross-story: Full results drops the Beta notice on a refusal (same as blind row 2).
  - `[medium]` `[defer]` cross-story: the draft PDF drops the Country Beta notice (same as verification-gap other).
  - `[low]` `[reject]` cross-story: the capacity sampler would reject an unavailable pin. The harness samples no Country case; hypothetical.
  - `[low]` `[reject]` cross-story: the proof review packet would mislabel an unavailable pin. Its examples are built in and unpinned; hypothetical.
  - `[medium]` `[defer]` cross-story: manual Save/Share drop the `unsupported_content` reason (same as blind row 11).
  - `[medium]` `[defer]` cross-story: autosave drops the reason (same as blind row 11).
  - `[medium]` `[defer]` cross-story: Save as new drops the reason (same as blind row 11).
  - `[low]` `[reject]` cross-story: the exact revisioned Country `available` envelope is not sent through `fetchPreview`. The revision wrapper is shared and unchanged; parser and Django tests cover the body.
  - `[low]` `[reject]` cross-story: a reviewed-law Country preview envelope is untested at the boundary. `test_the_beta_notice_follows_the_version_being_unreviewed` covers the notice selection.
  - `[low]` `[reject]` cross-story: the unresolved-pin envelope is not sent through `fetchPreview`. Same shared wrapper; Django and parser tests cover the body.
  - `[medium]` `[patch]` cross-story: the resolved Country refusal envelope is untested (same as blind row 1). Parser test added.
  - `[low]` `[reject]` cross-story: a 409 body with a pinned Case is untested. `parseCase` reads the Country basis (tested), and the conflict body is the same `_with_snapshot` case.
  - `[low]` `[reject]` cross-story: the Undo snapshot round trip with a pin is untested. `export_snapshot` writes `country` and `read_snapshot` reads it (tested in both directions); restore uses the same pair.
  - `[low]` `[reject]` cross-story: the preset-list 503 body is not sent through the browser. The client treats any non-OK response as failure, tested with a 503.

## Design Notes

**Why the session gets a sibling `country` key and not a v2 `basis`.** The live session is a v1-shaped dict. A separate key keeps every existing session and export unchanged. Refusing saves keeps Country pins out of SavedCase until 14.6 adds the rollback round-trip checks that the epic requires before Country writes.

**Why Babel territory names.** Babel is already the Locale formatting source (`api/snapshots.py` `format_date`). It covers ar, en and fr without catalog entries per preset. A preset file holds no display text.

## Verification

**Commands:**
- `uv run python -m unittest engine.tests.test_purity engine.tests.test_contracts` -- expected: OK
- `uv run python manage.py test presets i18n presentation calc.test_engine_parity api.test_country_basis api.test_snapshots api.test_case_commands api.tests --noinput --keepdb --parallel 2 --exclude-tag slow` -- expected: all pass
- `cd web && node scripts/i18n.mjs && npm test` -- expected: no drift; all pass
- `cd web && npx tsc --noEmit` -- expected: no errors
- `cd web && npx playwright test e2e/country-law.spec.ts --project=chromium` (after the build the e2e config expects) -- expected: pass
- `uv run python manage.py check` -- expected: no issues

## Auto Run Result

Status: done

**Summary:** Users can now change the Basis of a live Case to a Country law, or back to the four Schools, from Share preview, its summary sheet and Full results.
- **Server:** the session Case holds an optional `country` pin and exposes a derived `basis`. `PATCH /api/v1/case/` accepts a `basis` body (compare, school or a live Country version checked by the registry; 400 `invalid_basis` / `preset_unavailable` with no write). `GET /api/v1/presets/` lists the live choices with Babel names and long dates. Preview evaluates a pin with the preset's own RuleSet, shows a `country` line and, for an unreviewed version, a `country_beta` notice; a pin the registry no longer holds is `unavailable` / `preset_unavailable` with no numbers. Saving a pinned case is refused (`unsupported_content`) until 14.6.
- **Web:** a quiet "Calculate under a country's law" link opens a list of server choices (name, date, Beta badge and explanation, Back to all four Schools). In the summary sheet the list replaces the body; elsewhere one dialog holds it. A choice is applied only after the revision-aware command succeeds.
- Production lists nothing: the only preset is the unchecked test fixture.

**Files changed:**
- `api/anonymous_case.py`, `api/views.py`, `api/urls.py`, `api/preview.py` — session pin, `set_basis` body, presets endpoint, Country preview, save refusal.
- `presentation/countries.py` (new), `presentation/compare.py`, `presentation/present.py`, `presentation/notices.py`, `engine/contracts/presented.py` — Country label, preset RuleSet (required), `country` line, `country_beta` notice.
- `i18n/terms/{ar,en,fr}.json`, `i18n/copy-review.json`, `i18n/tests.py`, `web/src/i18n/catalog.generated.ts`, `web/src/i18n/messages.ts`, `web/src/i18n/validate.ts` — new catalog terms and UI copy (`review: pending`).
- `metrics/events.py`, `metrics/DICTIONARY.md` — `basis_chosen` trigger text.
- `web/src/api/case.ts`, `web/src/contracts/presented.ts`, `web/src/interview/{flow,preview,results,notices}.ts` — parsing, `setBasis`, `fetchCountryChoices`, `caseBasis`, preview key.
- `web/src/app/[locale]/interview/country-law.tsx` (new), `share-preview.tsx`, `start-case.tsx`, `results/results-view.tsx` — link, list, sheet mode and dialog.
- Tests: `api/test_country_basis.py` (new), `api/tests.py`, `presentation/tests/test_present.py`, `presentation/tests/test_distant_kin.py`, `web/src/app/[locale]/interview/country-law.test.tsx` (new), `web/src/api/case.test.ts`, `results-view.test.tsx`, `flow.test.ts`, `validate.test.ts`, `web/e2e/country-law.spec.ts` (new), `web/e2e/api.ts`.
- `_bmad-output/implementation-artifacts/deferred-work.md`, `epic-12-copy-review-checklist.md` — native-review text and the 14.5/14.6 hand-offs.

**Review findings breakdown:** 48 findings.
- **Patched:** 6 entries. 1 medium: the browser parser now accepts a Country refusal for the same pin. 5 low: `outcome` requires the preset RuleSet (also closes the HTTP fixture gap), `caseBasis` for a Case without a served basis, no list without a choose callback, focus fallback to the sheet heading, and an autosave refusal test.
- **Deferred:** 3 entries, listed in frontmatter: RuleSet-aware relationship guidance, the generic save/autosave error for pinned cases, and the PDF Beta notice (14.5).
- **Rejected:** 3 false and 23 low rows. Each reason is in the triage log.

**Follow-up review recommended:** false. One medium entry was patched (a parser condition with its test) and no high. Patched counts by entry verdict: medium 1, low 5.

**Verification:**
- `engine.tests.test_purity engine.tests.test_contracts`: 29 OK.
- `manage.py test presets i18n presentation calc.test_engine_parity api.test_country_basis api.test_snapshots api.test_case_commands api.tests metrics --keepdb --parallel 1 --exclude-tag slow`: 659 run; 2 presentation tests needed the RuleSet the patch made required, then `presentation` re-ran 67 OK. `--parallel 2` crashed while pickling a failure on Windows, so the runs were serial.
- `node web/scripts/i18n.mjs`: ok. `npx tsc --noEmit`: clean. `npm test`: 1026/1026. `npm run build`: ok. `npx playwright test e2e/country-law.spec.ts --project=chromium`: 6 passed (en and ar, with axe). `manage.py check`: no issues.
- The implementer stopped before verifying. The parent fixed: a Babel date call (`babel.dates` has no `date`; `datetime` is banned in `presentation`, so Babel `parse_date` is used), the metrics dictionary line, four `api.tests` expectations for the derived `basis`, and a web test fixture carrying a School-only `comparison_outcome`.
- Matrix audit: every I/O row has a passing test in `api/test_country_basis.py`.

**Residual risks:**
- New ar/en/fr text needs native review.
- Relationship guidance under a pin follows the preset's default School (deferred).
- Pinned cases cannot be saved or shared until 14.6, and the client shows a generic error.
- The Interview summary-sheet journey is covered by component tests, not Playwright. Slow-tagged sweeps and the full calc+api suite run in the driver's batch.
