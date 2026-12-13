---
title: 'Offer live bequest laws when a School result omits eligible descendants'
type: 'feature'
created: '2026-12-12'
status: 'done'
baseline_revision: '51240694b2cacefac67ca64e941f029ebeb21749'
review_loop_iteration: 0
followup_review_recommended: true
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-15-context.md'
  - '{project-root}/_bmad-output/implementation-artifacts/spec-14-4-change-the-basis-from-share-preview-and-full-results.md'
  - '{project-root}/_bmad-output/implementation-artifacts/spec-15-5-add-the-morocco-preset-with-its-two-phase-worked-example.md'
warnings: [oversized]
deferred: []
---

<intent-contract>

## Intent

**Problem:** Under a School or compare Basis, the descendants of an Heir who died before or with the Deceased get nothing, and nothing tells the family that a live Country law would give them an Obligatory bequest (FR-14, UJ-1). The `obligatory_bequest_prompt` notice slot exists, but it is disabled, it has no text, and it is chosen by a family heuristic instead of the engine.

**Approach:** Extend the AD-16 `share_changing_presets` query so that it returns only the candidate presets that award a positive bequest and change per-person shares. The preview runs it on the registry's current versions. Presentation selects the notice from the query's result, and the preview body lists the qualifying versions. The web shows a smart-prompt after the shares in preview and Full results, with one button per listed version and "Not now". A dismissal is stored as revision-checked Case state, keyed on the list it dismissed.

## Boundaries & Constraints

**Always:**
- **Engine (`engine/queries.py` `share_changing_presets`).** Add the keyword `require_bequest=False`. `rule_set` may be one RuleSet (as today) or a non-empty tuple of RuleSets (the baselines). Without `require_bequest`, a single RuleSet behaves exactly as now. With `require_bequest=True`:
  - The baselines are calculated on the family with its gifts and bequests removed. School calculations never receive offsets.
  - Each candidate is calculated on the family the way the Country preview builds it. Only the offsets that `offset_facts(family, candidate)` asks are kept. **An asked offset with no entry is taken as amount 0, for this query only.**
  - A candidate is returned only when all three hold:
    1. Its result is `calculated`, with no refusal.
    2. It has at least one allocation with `kind == 'bequest'` and a share above 0.
    3. Its `final_shares` differ from every baseline's `final_shares`.
  - Returned in input order. No preset-id branches. Cheap exit: a candidate with no bequest rules, or a family with no `died_before_or_with` person who has a `parent_of` edge, returns `()` with no calculation.
  - **A Country fact the candidate asks (`engine.facts.asked_facts`) with no valid stored answer is taken as its non-refusing answer, for this query only:** `False` for a yes/no question, `'sunni'` for `sect`. Stored valid answers are kept as they are, so an answered refusing value (for example `killing = True`) still refuses. (Owner decision, 2026-12-12.)
  - Candidates that still refuse (any reason, including an answered refusing fact or a nonzero stored offset without an estate) and candidates that need approval are excluded.
- **Shell (`api/preview.py`).** Add the helper `bequest_choices(case)` → a list of `{preset_id, preset_version, name, version_label, beta}`.
  - It returns `[]` when the case is not ready, is impossible, or has a Country pin.
  - Otherwise it builds the Family with all stored offsets. The baselines are the evaluated Schools: the chosen School, or all four under compare. The candidates are the rule sets of `registry.choices()`, in registry order. Labels come from `country_label`.
  - The list holds only what the engine returns. There is no hard-coded country list anywhere.
- **Dismissal state.** The session Case gets an optional `bequest_prompt_dismissed`: a sorted list of `{preset_id, preset_version}`, the list that was offered when the family dismissed it.
  - The prompt is **shown** when `bequest_choices` is non-empty and its pin set differs from the stored set. Otherwise it is hidden.
  - A family or Basis edit never clears the field. The prompt comes back only when the qualifying set changes, and Undo (which restores the earlier snapshot) restores the earlier state with no extra code.
  - `export_snapshot` writes the field only when present, so cases without it export byte-for-byte as before. `read_snapshot` keeps a well-formed list and drops a malformed one.
- **Command: `PATCH /api/case/` with body `{dismiss_bequest_prompt: true, expected_revision, case_id}`.** It goes through `respond_to_command`, with the same 409, 404 and throttle handling.
  - A body that also has `basis`, `madhab`, `answer` or `offset` → 400.
  - A value other than `true` → 400.
  - The server recomputes `bequest_choices`. When the list is empty (nothing shown) → 400 `{code: 'prompt_not_shown'}`, nothing written.
  - Otherwise it stores the pin set and the revision goes up by 1.
  - The command logs no family data.
- **Preview body.** When the prompt is shown, the served preview (school, compare available, agreement and `choose_school` bodies) carries `bequest_prompt: {choices: [...]}`. `present(...)` gets `bequest_prompt=True`, so `presented.notices` holds `{code: 'obligatory_bequest_prompt', text}`.
  - The rest of `presented` is unchanged: School shares are byte-identical.
  - The notice and `bequest_prompt` appear together or not at all.
  - The draft PDF, shared and received views never pass `bequest_prompt`, so they never show it.
- **Presentation (`presentation/notices.py`).** Enable `obligatory_bequest_prompt` in `ENABLED_NOTICES`. It applies when the Basis kind is `school` or `compare` and the caller passed `bequest_prompt=True`. Remove the `_has_descendants` heuristic. `notice_text` returns catalog `notice.obligatory_bequest_prompt`.
- **Saving.** In `_prepare_save` (save, update, autosave), remove `bequest_prompt_dismissed` from the export before `ensure_writable` unless `writer_content()` features include the new `bequest_prompt_dismissal` feature (v2 writer, extended). Never refuse a save because of it.
  - `reader_content()` always lists the feature.
  - `encode_v2` emits an optional 4th top-level key `prompts: {bequest_dismissed: [...]}` only when the case has the field.
  - `decode(2, ...)` accepts the key set `{deceased, family, basis}` or that set plus `prompts`. It validates strictly and round-trips the field.
- **Web.**
  - `web/src/api/case.ts`:
    - `parsePreview` accepts an optional `bequest_prompt`, whose choices are a non-empty array parsed like the presets choices.
    - A body whose notice and `bequest_prompt` disagree is a parse failure.
    - Add `dismissBequestPrompt(signal, caseId, revision)` on `write()`.
  - A new `BequestPrompt` in `country-law.tsx`:
    - A `<section>` with an accessible name, the notice text, and one full-width 44px outlined teal button per choice (name, version date, and `badge-beta` when Beta).
    - A 44px "Not now" text button.
    - Styling: `bg-accent-soft`, a 1px accent border, a 5px `border-s` accent edge, `rounded-node` (or the existing node radius), and visible focus.
  - Placement:
    - In `SharePreviewBody`, after the shares (after the School choice in `choose_school`), and in Full results `Available`, after the shares.
    - The `CountryLawLink` stays.
    - Inserting the prompt never moves focus, and the agreement and School-choice behaviour is unchanged.
  - Choosing a button calls the existing basis-choice path (`onChooseBasis` / results `choose`), with that version's pin.
  - "Not now":
    - It calls `dismissBequestPrompt`, then refreshes through the existing reconcile and reload.
    - On success the prompt disappears and focus moves to the country-law link.
    - On failure, conflict or offline, the prompt stays, with a `role=alert` message, and the dismissal is never shown as saved.
- **Copy.** Catalog `notice.obligatory_bequest_prompt` in `i18n/terms/{ar,en,fr}.json`, `review: pending`. UI strings go in `web/src/i18n/messages.ts`. All new text is recorded in `deferred-work.md` for native review. The drafts:
  - The notice:
    - en: "Some countries' laws give these grandchildren an Obligatory bequest: an extra share set aside for grandchildren whose parent died before or with the deceased. See the result under a country's law?"
    - ar: "في قوانين بعض الدول يحصل هؤلاء الأحفاد على وصية واجبة: حصة إضافية تُخصَّص للأحفاد الذين توفي والدهم قبل المتوفى أو معه. هل تريد رؤية النتيجة وفق قانون دولة؟"
    - fr: "Selon la loi de certains pays, ces petits-enfants reçoivent un legs obligatoire : une part supplémentaire réservée aux petits-enfants dont le parent est décédé avant le défunt ou en même temps que lui. Voir le résultat selon la loi d'un pays ?"
  - "Not now": "Not now" / "ليس الآن" / "Pas maintenant". Add a dismiss-failure message and a section label.

**Never:**
- No prompt under a Country Basis, in the PDF, or in shared and received views.
- No change to School or compare shares, `presented` rows, or any preset file. No registration of `eg` or `ma`.
- No browser eligibility logic. Never treat a refused candidate as qualifying.
- No new model or migration.
- Do not fix the deferred 15.4/15.5 items (spouse of a predeceased child, currency, unsafe integers).

## I/O & Edge-Case Matrix

The "registry" is a temp registry: the real `eg` file with a synthetic passing checklist (`presets/test_egypt.py` helpers), and/or `zy` under `PRESETS_ALLOW_UNCHECKED`. UJ-1: male deceased; wife, daughter, son, and a predeceased son K with a son and a daughter; no offsets stored.

| Scenario | Input / State | Expected | Error Handling |
|---|---|---|---|
| UJ-1 compare | registry eg; compare | `bequest_prompt.choices` = [eg 1946-08-01]; notice present; shares unchanged | — |
| UJ-1 School | the same under hanafi | prompt shown | — |
| No died-before | wife + son | no prompt | — |
| Grandchild inherits | predeceased son with a son, no living son | no prompt (the grandson inherits, so he is excluded) | — |
| Covering offsets | UJ-1 with stored gifts that cover each entitlement (estate set) | no prompt | — |
| Nonzero gift, no estate | UJ-1, gift 100 stored, estate null | no prompt (the candidate refuses) | — |
| Unanswered Country facts | UJ-1, none of eg's fact questions answered | prompt shown (taken as "no" for eligibility only) | — |
| Answered refusing fact | UJ-1 with `killing = True` stored for eg | no prompt (the candidate refuses) | — |
| Non-bequest preset | only `zz` or `sa` live (no bequest rules) | no prompt, even though shares change | — |
| Unregistered | production registry | no prompt | — |
| Country Basis | pinned to eg | no `bequest_prompt`, no notice | — |
| Dismiss | PATCH dismiss with the current revision | 200, revision +1; preview has no prompt; the link remains | — |
| Dismiss stale | old `expected_revision` | 409, nothing written | the web keeps the prompt with an alert |
| Dismiss with nothing shown | wife + son | 400 `prompt_not_shown` | — |
| Set changes | dismissed [eg], then zy also qualifies | prompt shows [eg, zy] | — |
| Edit, then Undo | dismissed; delete K (no prompt), then Undo | still dismissed (hidden) | — |
| Save and reopen | v2 extended writer; dismissed | still dismissed after reopen | — |
| Save, baseline writer | non-extended or v1 writer | save succeeds; the dismissal is dropped | — |
| Choose from the prompt | PATCH basis eg | Country preview with the bequest row; no prompt | stale or offline: the existing basis failure handling |

</intent-contract>

## Code Map

- `engine/queries.py:231-246` -- `share_changing_presets`, the AD-16 query to extend. `_rules` validation is at `:38`.
  - Use `engine.bequest.offset_facts` (`engine/bequest.py:295`) for the asked offsets, `Family.gifts`/`bequests` (`Amount(branch, amount_minor)`, `engine/contracts/family.py:52,77`) and `dataclasses.replace`.
  - Bequest rows are `Allocation.kind == 'bequest'` (`engine/bequest.py:438`). Use `final_shares`/`calculate` from `engine/core.py:228,243`.
- `engine/tests/test_queries.py:155-196` -- the existing tests for the query. Keep them; add the `require_bequest` ones.
- `api/preview.py`:
  - `_ready`, `_impossible`, `_resolved`, `asked_offsets`, `_country_preview` (the candidate Family pattern), `full_preview` (where `present(...)` is called for School and compare, about `:395`).
  - `preview()`, the served slimming that wraps `full_preview`. Make sure `bequest_prompt` survives it.
  - `family_from_session(case, names=False, offsets=True)` is in `calc/adapters.py:37`. `basis_from_madhab` is in `calc/adapters.py:14`. The School RuleSets come through `presentation.compare` / `engine` (see how `evaluate_outcome` builds them).
- `presets/registry.py:236-290` -- `choices()` returns items with `.id`, `.version`, `.beta` and `.rule_set`. Production lists nothing (eg and ma are unregistered).
- `presentation/notices.py` (whole file), `presentation/present.py:206-223` -- `present(out, basis, locale, currency, country=None)`. Add `bequest_prompt=False` and pass it on to `select_notices`. `presentation/tests/test_present.py:448-475` covers the notice selection; update it.
- `api/views.py`:
  - `CaseView.patch:126-158` -- add the `dismiss_bequest_prompt` branch next to `offset`. `_set_offset:171` is the pattern.
  - `respond_to_command:271`, `_prepare_save:574`.
- `api/anonymous_case.py`:
  - `get:463`, `read_snapshot:507`, `_save:637`.
  - `set_basis:692` / `set_offset:738` are the setter pattern. Add `dismiss_bequest_prompt(request, offered, case_id)`.
  - `export_snapshot:1459`.
  - `_clean_answers` is the validation pattern for the new field.
- `api/snapshots.py` -- `writer_content:105`, `reader_content:114`, `encode_v2:136`, `decode:150` (the strict key-set check is at about `:177`), `ensure_writable:79`.
- `mawareeth/release_gates.py` -- the reader and writer features check. Make sure the new feature passes its tests.
- `engine/contracts/presented.py:364-370`, `web/src/contracts/presented.ts:332-337` -- the notice code is already allowed. Text is nullable, so no contract change is expected.
- Web:
  - `web/src/app/[locale]/interview/country-law.tsx` -- `CountryLawLink:128`, `CountryLawList:152` (choice-card and `badge-beta` markup), `basisFailureText:78`, `useChooseThenClose:34`. Add `BequestPrompt`.
  - `web/src/app/[locale]/interview/share-preview.tsx` -- `SharePreviewBody:~310-460` (`offerCountryLaw:418`, the link at `:454`), the sheet at `:700-930`, `onChooseBasis` threading.
  - `web/src/app/[locale]/interview/start-case.tsx` -- `perform("choose")` and the controller mount. Wire `onDismissBequestPrompt` the way the basis and answer writes are wired.
  - `web/src/app/[locale]/results/results-view.tsx` -- `ResultsCountryLaw:203`, `choose:251`, `Available` (render after the shares), the `reload` path.
  - `web/src/api/case.ts` -- `write()`, `setBasis`, `fetchCountryChoices` (the choice parser), `parsePreview`, the `PreviewResult` types.
  - `web/src/i18n/messages.ts` -- the `interview` and `results` message types, with ar/en/fr.
  - `web/src/app/globals.css` -- the `accent-soft` and accent tokens.
- Tests and templates:
  - `api/test_case_commands.py`, `api/tests.py` (PATCH and preview), `api/test_snapshots*.py` or the existing snapshot tests (grep `encode_v2`).
  - `presets/test_egypt.py:588-640` -- the `passing_checklist` temp-registry helper and its setUp/cleanup.
  - `web/src/app/[locale]/interview/country-law.test.tsx`, `share-preview.test.tsx`, `results/results-view.test.tsx`, `web/src/api/case.test.ts`, `web/src/test/preview-fixtures.ts`.
  - `web/e2e/country-law.spec.ts`, `web/e2e/api.ts` (mocked routes).
  - Capacity and budgets: the budget tests in `presets/test_egypt.py`/`test_morocco.py` (engine under 200 ms, preview p95 under 1 s).

## Tasks & Acceptance

**Execution:**
- `engine/queries.py`, `engine/tests/test_queries.py` -- `require_bequest` and tuple baselines, as specified. Tests on inline rule sets and on `zy`: positive bequest kept; refusal excluded; non-bequest change excluded; unanswered offsets taken as 0; covering offsets excluded; inheriting grandchild excluded; tuple baselines; input order; the unchanged single-RuleSet behaviour.
- `api/preview.py` -- `bequest_choices`, the prompt decision against `bequest_prompt_dismissed`, and `bequest_prompt` with `present(..., bequest_prompt=True)` in the School and compare bodies.
- `presentation/notices.py`, `presentation/present.py`, `presentation/tests/test_present.py` -- the notice selection and text, as specified.
- `api/anonymous_case.py`, `api/views.py` -- the field (read, export, clean) and the `dismiss_bequest_prompt` command.
- `api/snapshots.py` (and the release-gate features if needed) -- the feature, the v2 `prompts` key, and stripping in `_prepare_save`.
- `api/test_bequest_prompt.py` (new) -- every matrix row through the served routes, with the temp registry and `zy`. Also: the body parsed strictly by the presented parser; save and reopen for both writer modes; another case unaffected; no answers or amounts in the logs; a 50-Heir compare preview with an eligible branch and the candidate query, p95 under 1 s and engine under 200 ms (reuse the existing budget helpers).
- `i18n/terms/{ar,en,fr}.json`, `i18n/copy-review.json` (mark the existing FR-14 entry built), `web/src/i18n/*` (via `npm run i18n`), `web/src/i18n/messages.ts` -- the copy.
- `web/src/api/case.ts`, `web/src/api/case.test.ts` -- the parse rules (including the agreement mismatch) and `dismissBequestPrompt`.
- `web/src/app/[locale]/interview/country-law.tsx` + test -- `BequestPrompt`: buttons, Beta, choose, Not now, alert, no focus move on mount.
- `share-preview.tsx`, `start-case.tsx`, `results-view.tsx` + their tests -- placement in preview, in the summary sheet and in Full results; dismissal wiring; focus to the link after a successful dismissal.
- `web/e2e/country-law.spec.ts` (and `web/e2e/api.ts` mocks) -- an Arabic UJ-1 story at 320px: the compare preview shows the prompt after the shares with the Egypt button; "Not now" sends the PATCH, the prompt disappears and the link remains; choosing Egypt sends the basis PATCH; Full results shows the prompt too. Build the mocked `presented` with the real presentation: add a fixture `contracts/fixtures/presented_result/compare-bequest-prompt-ar.json` and relock with `scripts/contract_fixtures_lock.py`.
- `_bmad-output/implementation-artifacts/deferred-work.md` -- a 15.6 entry:
  - the new copy, pending native review;
  - unanswered offsets taken as zero for eligibility only;
  - dismissal dropped by the baseline and v1 writers;
  - the key-equality reset semantics;
  - production shows no prompt until eg or ma is registered.

**Acceptance Criteria:**
- Given UJ-1 under compare with eg live, when the preview and Full results load, then the shares are unchanged and a prompt after them lists exactly "Egypt" with its version date and Beta.
- Given that prompt, when the family chooses Egypt, then the Case pins `eg@1946-08-01` through `set_basis`, the preview shows the separate bequest row with its citation, and no prompt appears.
- Given that prompt, when the family presses "Not now" and the command succeeds, then the prompt is gone after reload and after navigating between preview and Full results; the country-law link remains; and School shares are byte-identical.
- Given any School, compare or Country case with no qualifying candidate, when it is presented, then `presented` is byte-identical to before this story.
- Given the production registry, when any case is previewed, then no `bequest_prompt` is served.

## Spec Change Log

### 2026-12-12 — Owner decision on unanswered Country facts (resume after the intent-gap halt)
- **Trigger:** the review's high `intent_gap`. Every Country preset asks four refusal facts by default, and nothing asks them under a School Basis, so the rule excluding every refused candidate hid the prompt from UJ-1.
- **Amended (owner-authorized, intent contract included):**
  - Boundaries: an unanswered asked fact is taken as its non-refusing answer for the eligibility query only.
  - Two new matrix rows: unanswered facts give the prompt; an answered refusing fact hides it.
  - The Design Notes paragraph on Country facts.
- **Known-bad state avoided:** a feature whose prompt never appears for any family that has not yet chosen a Country law.
- **KEEP:**
  - Re-apply `_bmad-output/implementation-artifacts/spec-15-6-attempt-1.patch` (`git apply`) as the starting point. Everything in it except the eligibility rule and the test `test_unanswered_country_facts_mean_no_prompt` worked and passed.
  - Make the UJ-1 tests use an unanswered family, without the answer-first set-up.
  - Add the tests the review found missing: the engine-under-200 ms assertion in the 50-heir test, and the prompt in the `choose_school` state in both the preview and Full results.

## Review Triage Log

### 2026-12-12 — Review pass
- Reviewers:
  - The combined read-only `codex` call (tier deep, 189 kB diff) timed out with no output. Its three leftover processes were stopped.
  - The `gemini` fallback refused to start ("folder not trusted").
  - The `hermes` fallback ran all five layers. Its line numbers are diff-file lines, not file lines.
  - The parent added one finding of its own, from the implementer's report and its own check of `engine/rule_set.py:52-57`. No layer found it.
- verdicts: 50 findings — high 1, medium 0, low 13, false 36, maybe-false 0
- Attempted change saved as `_bmad-output/implementation-artifacts/spec-15-6-attempt-1.patch` (41 files; reverse-applies cleanly to the reverted tree), then reverted.
- findings:
  - `[high]` `[intent_gap]` parent: UJ-1 never gets the prompt. Every Country preset asks pregnancy, killing, mixed_religion and unknown_death_order by default (`COUNTRY_SETTING_DEFAULTS`, `engine/rule_set.py:52-57`; `presets/eg/1946-08-01.toml` declares an empty `[settings]`). Nothing asks those facts under a School or compare Basis, so the eg candidate always refuses `facts_required`. The intent contract's Boundaries exclude every refused candidate, "including `facts_required` from unanswered Country facts". The attempt's own test `test_unanswered_country_facts_mean_no_prompt` pins "no prompt" for UJ-1, against the matrix row "UJ-1 compare → prompt" and PRD UJ-1 step 4. The root cause is inside `<intent-contract>`, and the epic leaves more than one reading (see the Auto Run Result questions). Reverted and halted.
  - `[false]` `[reject]` blind: `registry.choices()` items may have `rule_set=None` — `PresetVersion.rule_set` is always the built RuleSet; the registry never lists an unbuilt version (`presets/registry.py:26-33, 236-242`).
  - `[false]` `[reject]` blind: an invalid school code in the compare baselines — the baselines iterate the fixed `SUNNI_SCHOOLS` constant or a `madhab` already validated against `MADHABS`.
  - `[false]` `[reject]` blind: duplicate pins break the dismissed-set comparison — `choices()` returns one current version per preset id (`registry.py:236-242`).
  - `[low]` `[reject]` blind: a malformed stored dismissal is dropped silently — the spec asks for exactly that; the prompt only shows again, and a log line adds code for no user harm.
  - `[false]` `[reject]` blind: the `offered` callable contract is unenforced — the only caller is the view's own `bequest_choices` wrapper; both sides sort.
  - `[false]` `[reject]` blind: `is not True` rejects `1` and `"true"` — the spec requires the JSON value `true`, and rejecting other values is required.
  - `[false]` `[reject]` blind: `PromptNotShown` when well-formed offered pins are cleaned to empty — offered pins come from the registry and are always well-formed.
  - `[false]` `[reject]` blind: decode rejects `prompts.bequest_dismissed: []` — no writer emits an empty list (the field is popped when empty), and the spec asks for strict validation.
  - `[false]` `[reject]` blind: `_offset_family` keys by branch but looks up by person — `Amount.branch` holds the person id (`api/snapshots.py` decode checks `person not in first`), and `OffsetFact.person` is the same id; the covering-offsets served test passed.
  - `[low]` `[reject]` blind: the `require_bequest` path validates with `_family` instead of `_rules` — candidates and baselines are RuleSets checked in the loop; no observed failure.
  - `[low]` `[reject]` blind: a future locale without the catalog term gives null notice text — the i18n required-key tests already fail a locale missing the key.
  - `[false]` `[reject]` blind: `parsePreview` strict notice/prompt coupling — it is the spec's own rule, and the server emits both or neither.
  - `[false]` `[reject]` blind: empty `choices` rejected — the server sends `bequest_prompt` only with a non-empty list.
  - `[low]` `[reject]` blind: an unmount during "Not now" skips the UI update — the next refresh reads the stored state; rare and harmless.
  - `[low]` `[reject]` blind: results refocus is called with and without an argument — both paths are typed and tested; no wrong focus demonstrated.
  - `[false]` `[reject]` blind: the client could send `dismissPrompt` with other fields — `Choice` objects are built by code that never combines them.
  - `[low]` `[reject]` blind: copy ships pending review — this is the project's standing pending-copy process, recorded in deferred-work and the copy checklist.
  - `[false]` `[reject]` blind: the test registry ignores `PRESETS_ALLOW_UNCHECKED` — `registry_of` passes `allow_unchecked` explicitly; the reviewer retracted this in its own trace.
  - `[low]` `[reject]` blind: `SchoolIsolationTests` strips the prompt before comparing — the shares are still compared byte for byte; the prompt's own eligibility has dedicated tests.
  - `[false]` `[reject]` blind: the rollback-feature README entry — the reviewer concludes it matches the `answers` and `offsets` behaviour.
  - `[false]` `[reject]` blind: the fixture locks `bequest: null` — correct for a compare answer, as the contract requires.
  - `[false]` `[reject]` edge: `rule_set=None` guard — same as the blind row.
  - `[false]` `[reject]` edge: `is not True` — same as the blind row.
  - `[false]` `[reject]` edge: empty dismissed list — same as the blind row.
  - `[false]` `[reject]` edge: OffsetFact key space — same as the blind row.
  - `[false]` `[reject]` edge: notice/prompt mismatch rejection — same as the blind row.
  - `[false]` `[reject]` edge: client Choice exclusivity — same as the blind row.
  - `[low]` `[reject]` edge: pending copy — same as the blind row.
  - `[false]` `[reject]` edge: test registry cache — same as the blind row.
  - `[low]` `[reject]` edge: missing-locale null text — same as the blind row.
  - `[low]` `[reject]` edge: silent malformed drop — same as the blind row.
  - `[false]` `[reject]` verification-gap: no recovery test for a proxy stripping one field — filed as defer; no intermediary in this stack strips JSON fields, and a parse failure takes the existing error path.
  - `[false]` `[reject]` verification-gap: empty-list decode — same as the blind row.
  - `[low]` `[reject]` verification-gap: no unit test for the `dismissPrompt` branch of `flow.ts` — pre-verified gap; the branch is covered through the share-preview and start-case component tests; moot after the revert.
  - `[low]` `[reject]` verification-gap: `_qualifies` catches only `ContractError` — any other exception is an engine bug, and the preview view already turns it into a 503, as for every engine error.
  - `[false]` `[reject]` verification-gap: test registry setup — the reviewer refuted it in the same entry.
  - `[false]` `[reject]` intent: OffsetFact key space — same as the blind row.
  - `[false]` `[reject]` intent: empty-list round trip — same as the blind row.
  - `[false]` `[reject]` intent: unspecified parse-failure consequence — the existing preview error handling applies.
  - `[false]` `[reject]` intent: `choose_school` placement — the reviewer found no divergence.
  - `[false]` `[reject]` intent: two focus mechanisms — the reviewer found both meet the spec.
  - `[false]` `[reject]` intent: copy status — the reviewer found it matches.
  - `[low]` `[reject]` intent: the 200 ms engine budget is not asserted in the 50-heir test — real, but moot after the revert; carried as a KEEP note for re-derivation.
  - `[false]` `[reject]` cross-story: `unavailable` with a prompt fails to parse — the server never sends it (all Schools refused gives no choices).
  - `[false]` `[reject]` cross-story: `not_ready` with a prompt — `full_preview` returns `not_ready` before any prompt is computed.
  - `[low]` `[reject]` cross-story: no UI test of the prompt in the preview's `choose_school` state — moot after the revert; carried as a KEEP note.
  - `[low]` `[reject]` cross-story: no test of the prompt in Full results `ChooseSchool` — moot after the revert; carried as a KEEP note.
  - `[low]` `[reject]` cross-story: `SchoolIsolationTests` strips the prompt — same as the blind row.
  - `[false]` `[reject]` cross-story: e2e covers only the compare-available story — unit tests cover the other variants; the e2e story is the spec's UJ-1 path, and its full envelope passes the strict parser.

### 2026-12-12 — Review pass (after the owner decision)
- Reviewers: one combined read-only `codex` call (tier deep, 210 kB diff), covering all five layers. It completed this time. The patches went to the step-03 sonnet implementer, because they touch more than 3 files.
- verdicts: 39 findings — high 0, medium 13, low 24, false 2, maybe-false 0
- findings:
  - `[medium]` `[patch]` blind: a repeat dismissal of an already-hidden prompt succeeds and bumps the revision — fixed: the new `preview.served_bequest_choices` (shown, not dismissed, not all-refused) feeds the command; an empty list gives 400 `prompt_not_shown` with no write; test added.
  - `[low]` `[reject]` blind: the dismissal is not bound to the displayed pins — it needs a law to go live between showing the prompt and pressing "Not now", and the fix adds request surface.
  - `[low]` `[reject]` blind: the notice copy should be conditional — it is the owner-approved copy (2026-12-12 decision) and shows no numbers; it is pending native review anyway.
  - `[low]` `[patch]` blind: `gone` survives a change of choices — fixed: `BequestPrompt` resets it when its pin set changes.
  - `[medium]` `[patch]` blind: Full results `choose_school` dismissal loses focus — fixed: `ChooseSchool` forwards the focus target; focus asserted in both states.
  - `[medium]` `[patch]` blind: a 409 reload drops the failure alert (against the spec's conflict rule) — fixed: a `dismissConflict` flag keeps the `role=alert` on the refreshed prompt; test added.
  - `[low]` `[reject]` blind: dismiss and choose alerts can both show — rare, both are accurate, and the fix adds state coupling.
  - `[medium]` `[patch]` blind: the PDF/shared suppression test pre-supplied the flag — fixed: a real saved case is opened through the share-token, received-invite and draft-PDF routes, dismissed and undismissed.
  - `[low]` `[patch]` blind: the Undo test is weak — fixed: it also asserts the restored case qualifies.
  - `[low]` `[patch]` blind: the baselines test cannot tell `all` from `any` — fixed: a candidate equal to exactly one baseline is excluded.
  - `[low]` `[patch]` blind: rollback negatives drop older features too — fixed: a reader with exactly `answers,country_basis,offsets` is refused.
  - `[low]` `[reject]` blind: the e2e choose story stops at the PATCH — the served Django test checks the Country preview after the choice and the facts.
  - `[low]` `[reject]` blind: the spec still describes the blocked attempt — the fix edits this build's spec; the Auto Run Result is rewritten at finalize.
  - `[medium]` `[patch]` edge: repeat dismissal — same fix as the first blind row.
  - `[medium]` `[patch]` edge: an all-refused (Ja'fari) case could be dismissed — same root, same fix (covered by construction; only the repeat path has its own test).
  - `[low]` `[reject]` edge: the live set changes between render and PATCH — same as the blind row.
  - `[false]` `[reject]` edge: a dismissal without `case_id` — the optional `case_id` is the existing behaviour of every case command in `respond_to_command`, not this story's.
  - `[low]` `[reject]` edge: the sheet's held preview keeps the prompt active while the next revision loads — choosing a law is an explicit, server-validated Basis choice, and harmless even if the family changed.
  - `[low]` `[reject]` edge: `choose_school` with a Country pin passes the parser — the server never emits it.
  - `[low]` `[reject]` edge: the e2e mock returns another preset's preview after the Egypt PATCH — mock fidelity only.
  - `[medium]` `[patch]` edge claim: the focus target is dropped in `choose_school` — same fix as the blind row.
  - `[false]` `[reject]` edge claim: a first-time choice shows questions before the bequest row — this is the owner decision: the facts panel asks before numbers show.
  - `[low]` `[reject]` edge claim: the baseline/v1 writer tests do not reopen — those saves carry no new field, so the existing reopen paths cover them.
  - `[medium]` `[patch]` verification-gap: shared and received routes lack a real exclusion test — same fix as the PDF/shared row.
  - `[medium]` `[patch]` verification-gap: no Full results focus assertion — same fix as the focus row.
  - `[medium]` `[patch]` verification-gap: no same-case 409 test in Full results — same fix as the 409 row.
  - `[low]` `[patch]` verification-gap: rollback isolation — same fix as the blind row.
  - `[low]` `[patch]` verification-gap: autosave starts with a persisted dismissal — fixed: an undismissed save, then dismiss, autosave and reopen.
  - `[low]` `[patch]` verification-gap: the 200 ms check times the query alone — fixed: the School evaluation, the family build and the query are timed together.
  - `[medium]` `[patch]` verification-gap other: `ChooseSchool` drops the focus target — same fix.
  - `[medium]` `[patch]` verification-gap other: the 409 reload unmounts the alert — same fix.
  - `[low]` `[reject]` intent: no single end-to-end journey from an unanswered preview to matching Full results and PDF — each hop is tested (served choice test, 15.4's Country PDF tests); not worth a new e2e here.
  - `[low]` `[reject]` cross-story: an old browser bundle rejects the new key — no law is live in production, so no prompt reaches an old tab before the next deploy.
  - `[low]` `[reject]` cross-story: the parser misses two impossible status pairings — the server never produces them.
  - `[low]` `[reject]` cross-story: the sheet's older offer stays actionable — same as the edge row.
  - `[low]` `[reject]` cross-story: the capacity sampler does not validate the outer prompt — a test harness; the browser parser and the served tests check it.
  - `[low]` `[patch]` cross-story: the previous v2 decoder rejects `prompts` — the gate refuses such a rollback; isolated by the rollback test fix.
  - `[medium]` `[patch]` cross-story: shared and received responses exposed `bequest_prompt_dismissed` — fixed: both routes drop it from the case; asserted in the route test.
  - `[low]` `[reject]` cross-story: the full prompt-bearing `choose_school` envelope is untested at the browser boundary — Django serves it for an eligible family and the parser and component tests cover the shape.

## Design Notes

**Why unanswered offsets count as zero for eligibility.** Under a School Basis no offsets are asked, so a strict reading ("a candidate refusing `facts_required` never qualifies") would hide the prompt for every eg and ma family. That contradicts UJ-1, where Mona sees the prompt with nothing recorded. Offsets can only reduce a top-up. The prompt claims only that the law gives these grandchildren a bequest, and shows no candidate numbers. Once the family chooses the law, the existing Country facts panel asks for the offsets. Recorded offsets are still applied, so offsets that cover the entitlement suppress the prompt (the "no positive top-up after offsets" AC). Unanswered *Country facts* get the same treatment, by owner decision (2026-12-12): every Country preset asks pregnancy, killing, mixed_religion and unknown_death_order by default (`engine/rule_set.py:52-57`), and nothing asks them under a School Basis. Without this the prompt could never show. An unanswered fact is taken as its non-refusing answer for eligibility only. An answered refusing value still hides the prompt. After the family chooses the law, the Country facts panel asks every question before any numbers show.

**Why the dismissal is keyed on the offered set.** The owner's rule is to keep the dismissal "until the family changes in a way that affects eligibility". Storing the dismissed set and comparing it with the current set gives that rule, and Undo restores the earlier state for free, because Undo restores a snapshot. Without this, every family write would need code to clear or restore the field.

**Compare baselines.** A candidate qualifies only if it differs from every evaluated School. When the Schools differ, a candidate that matched one of them would not be "a law that changes this family's shares".

## Verification

**Commands:**
- `uv run python manage.py test engine.tests.test_queries presentation api.test_bequest_prompt api.test_case_commands api.tests api.test_contract_codes presets i18n --noinput --keepdb --parallel 2 --exclude-tag slow` -- expected: all pass.
- `uv run python scripts/contract_fixtures_lock.py` then `git diff --stat contracts/` -- expected: only the new fixture and the lock change.
- `uv run python scripts/check_preset_immutability.py HEAD` -- expected: pass.
- `cd web && npm run i18n && npx tsc --noEmit -p . && npm test` -- expected: pass.
- `cd web && npm run build && npm run test:e2e -- country-law.spec.ts --project=chromium` -- expected: pass.

## Auto Run Result

Status: done

**Summary:** under a School or compare Basis, the preview and Full results now show a smart prompt after the shares. It appears when a live Country law would give an Obligatory bequest to the descendants of an Heir who died before or with the Deceased.
- **Choosing a law:** each listed law has a button that changes the Basis through the existing `set_basis` flow.
- **"Not now":** it stores a revision-checked dismissal for the Case. The dismissal is keyed on the offered set of laws: the prompt returns only when that set changes, and Undo restores it.
- **Who decides:** eligibility comes from the engine (`share_changing_presets(..., require_bequest=True)`). The registry provides the candidates, and nothing in the browser decides. Unanswered offsets count as 0 and unanswered Country facts as their non-refusing answer, for this check only. This follows the owner decision of 2026-12-12, taken after the first attempt halted on an intent gap. Recorded answers and offsets still apply.
- **Production:** no prompt shows until `eg` or `ma` is registered.

**Files changed:**
- `engine/queries.py`: `require_bequest`, tuple baselines, the candidate family with zero offsets and non-refusing facts. Tests in `engine/tests/test_queries.py`.
- `api/preview.py`:
  - `bequest_choices`, `shown_bequest_choices` and `served_bequest_choices`;
  - `bequest_prompt` on School and compare bodies;
  - `offer_prompt=False` for the save check, the PDF, the shared and received views, and the proof packet.
- `api/anonymous_case.py`: the `bequest_prompt_dismissed` field and the `dismiss_bequest_prompt` setter.
- `api/views.py`: the PATCH command (400 `prompt_not_shown`); shared and received responses drop the field.
- `api/snapshots.py`: the `bequest_prompt_dismissal` feature and the optional v2 `prompts` key. `_prepare_save` strips the field for the baseline and v1 writers.
- `deploy/README.md`, `mawareeth/tests.py`, `api/test_release_restore_checks.py`: feature lists and the rollback gate.
- `presentation/notices.py`, `presentation/present.py`: the `obligatory_bequest_prompt` notice, enabled and driven by the caller.
- `i18n/terms/{ar,en,fr}.json`, `i18n/copy-review.json`, `i18n/tests.py`, `web/src/i18n/*`: the copy, pending review.
- `web/src/api/case.ts`: the `bequest_prompt` parse (paired with its notice) and `dismissBequestPrompt`.
- `web/src/interview/flow.ts`, `start-case.tsx`, `share-preview.tsx`, `country-law.tsx` (`BequestPrompt`), `results-view.tsx`: the prompt UI, the dismissal, focus and the conflict alert.
- `api/test_bequest_prompt.py` (new): every matrix row, persistence, routes and budgets. Updated tests: `api/test_offsets.py`, the web unit tests and the Arabic 320px e2e story in `web/e2e/country-law.spec.ts`.
- `contracts/fixtures/presented_result/compare-bequest-prompt-ar.json` and the lock: the real presented compare body with the notice.
- `deferred-work.md` and `epic-12-copy-review-checklist.md`: the handoff and the copy.

**Review:**
- **First pass:** 50 findings; Codex timed out and Gemini refused, so Hermes reviewed. It halted on the intent gap about unanswered Country facts. That attempt was reverted and saved as `spec-15-6-attempt-1.patch`. The owner chose option 1.
- **Second pass:** 39 findings from one Codex call: medium 13, low 24, false 2.
- **Patched:** 11 fixes, covering 5 medium entries and 6 low entries:
  - Medium:
    - the dismissal predicate;
    - Full results focus;
    - the conflict alert;
    - the shared and received exposure of the dismissal;
    - real route suppression tests.
  - Low:
    - the `gone` reset;
    - the Undo test;
    - the all/any baselines test;
    - rollback isolation;
    - autosave of a first-time dismissal;
    - the combined 200 ms timing.
- **Deferred:** none.
- **Rejected:** 15 low and 2 false, each with its reason in the triage log:
  - the dismissal is not bound to the displayed pins;
  - conditional copy;
  - the double alert;
  - the end of the e2e story;
  - this spec's own text;
  - live-set race (edge duplicate);
  - the held-preview offer;
  - impossible parser pairings (2 rows);
  - the e2e mock;
  - reopening under the baseline writer;
  - the end-to-end journey;
  - the old bundle;
  - the capacity sampler;
  - the `choose_school` browser envelope;
  - `case_id` (false);
  - questions before numbers, by design (false).

**Follow-up review:** recommended, because 5 medium entries were patched on this pass. The unverified risk: the `dismissConflict` flag that carries the alert across a Full results reload, and `served_bequest_choices`, are new logic covered only by their own tests, and the interview sheet's conflict path was not re-checked by a reviewer.

**Verification:**
- **Django on Postgres:** the targeted suites (`engine.tests.test_queries presentation api.test_bequest_prompt api.test_case_commands api.tests api.test_contract_codes api.test_offsets api.test_release_restore_checks api.test_snapshots mawareeth presets i18n reports`, run with `--keepdb --parallel 2 --exclude-tag slow`) ran 1052 tests: OK, 7 skipped. The skips are the real-PDF tests, which need WeasyPrint.
- **Web:** `npm run i18n` ok; `tsc` clean; `npm test` 1106 pass; `npm run build` ok; the country-law e2e on chromium passed 20.
- **Fixtures and presets:** the fixture relock changed only the new fixture and the lock; `check_preset_immutability.py HEAD` exited 0.
- **Matrix audit:** every row has a passing, unskipped test in `api/test_bequest_prompt.py`.

**Residual risks:**
- All new ar/en/fr copy needs native and owner review. The section label and the failure message are agent drafts.
- The dismissal is dropped by the baseline and v1 snapshot writers, so after reopening under them the prompt can show again.
- An extended-v2 deploy needs a rollback slot that advertises `bequest_prompt_dismissal`.
- The prompt stays invisible in production until Egypt or Morocco is registered.
