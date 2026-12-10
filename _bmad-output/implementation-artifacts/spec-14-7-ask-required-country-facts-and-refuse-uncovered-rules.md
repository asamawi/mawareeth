---
title: 'Story 14.7: Ask required Country facts and refuse uncovered rules'
type: 'feature'
created: '2026-12-08'
baseline_revision: '9b0078c1eb8dc7cd142f4c0b4c8a17a3c83b45a5'
status: 'done'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-14-context.md'
warnings: ['oversized']
deferred:
  - summary: >-
      A pre-14.7 rollback image cannot read schema-2 rows that carry Country answers, and the release rollback gate checks only schema-version numbers.
    evidence: |-
      The baseline api/snapshots.py decode(2) refused any non-empty family.answers; this story's writer stores them in schema 2.
      mawareeth/release_gates.py:55 compares READ_VERSIONS only, so a pre-14.7 image still passes as a rollback target.
      Same root cause as the 14.6 deferred rollback-gate item (Country basis). No Country is live in production, so no such rows exist yet.
    location: >-
      mawareeth/release_gates.py:55
    severity: medium
  - summary: >-
      Share preview keeps the last available shares while a new preview is pending or has failed offline, including after a refusing answer was stored.
    evidence: |-
      web/src/app/[locale]/interview/share-preview.tsx:230 `kept` keeps the previous preview when pending or offline-failed; this is the pre-existing rule for every edit.
      After the refusal settles, no earlier share stays (tested); only the pending/offline window shows the old numbers.
    location: >-
      web/src/app/[locale]/interview/share-preview.tsx:230
    severity: low
---

<intent-contract>

## Intent

**Problem:** A Country result shows shares even when the law depends on facts Mawareeth never asks for: the Lebanon sect, an unborn child, a killer, a difference of religion, deaths in an unknown order. It also shows them when part of the estate has no heir (the preset's no-heir outcome). `engine.required_facts` still returns `()`, `evaluate` refuses any Family that carries `answers`, and the Case has no place to store such answers.

**Approach:**
- Every Country rule set declares its coverage in `settings`. The engine turns that declaration into typed required facts (asked per estate and stored in `Family.answers`) and typed refusal codes.
- The shell stores the answers as Case inputs through a revision-checked command, carries them through snapshots, and lists the questions in the preview.
- The web asks them with localized radio groups in Share preview and Full results. A refusal or a missing answer never shows numbers.

## Boundaries & Constraints

**Always:**
- **Engine coverage (`engine/rule_set.py`).** `SETTING_SCHEMA` gains these keys:
  - `sect: ('not_asked', 'sunni_only')`
  - `pregnancy`, `killing`, `mixed_religion`, `unknown_death_order` and `no_heirs`, each `('refused',)`. `refused` is the only mode enabled now; later presets add checked modes.
  - `parse_preset` lays the preset's settings over `COUNTRY_SETTING_DEFAULTS` (`sect: not_asked`, every other key `refused`). An undeclared situation therefore refuses: `default_school` never licenses a silent fallback.
  - School rule sets keep `settings == {}`. They ask nothing and refuse nothing new, so every School and compare outcome stays byte-identical.
- **Engine facts (a new `engine/facts.py`, re-exported from `engine`).**
  - `FACT_QUESTIONS = ('sect', 'pregnancy', 'killing', 'mixed_religion', 'unknown_death_order')`, in this order.
  - Options: `sect` → `('sunni', 'shia', 'other_religion', 'unknown')`; every other question → `(True, False)`.
  - A `Fact(question, person, options)` value object. `person` is `None` for the first estate and the later estate's `deceased` id for a later estate.
  - Asked facts, per estate in order: `sect` when the setting is `sunni_only`, then each yes/no question whose setting is `refused`.
- **Engine queries (`engine/queries.py`).** `fact_questions(family, rule_set)` returns every asked Fact. `required_facts(family, rule_set)` returns the asked Facts with no valid answer. A valid answer is a `Family.answers` entry with the same `(question, person)` and a value among the options. Both return `()` for every School.
- **Engine evaluation (`engine/core.py evaluate`).** Answers are no longer `invalid_family`; gifts and bequests still are. Answers to questions that are not asked are ignored. Checks run in this order:
  1. The existing `invalid_family`, `school_not_supported` and `manasikhat_unsupported` checks.
  2. Facts, walked in estate order and then question order. The first answer that refuses decides the reason:

     | Answer | Refusal reason |
     |---|---|
     | `sect` = `shia` | `sect_shia_unsupported` |
     | `sect` = `other_religion` | `sect_other_religion` |
     | `sect` = `unknown` | `sect_unknown` |
     | `pregnancy` = true | `pregnancy_unsupported` |
     | `killing` = true | `killing_unsupported` |
     | `mixed_religion` = true | `mixed_religion_unsupported` |
     | `unknown_death_order` = true | `unknown_death_order_unsupported` |

  3. Otherwise, if any asked fact lacks a valid answer, the result is `facts_required`.
  4. The usual solve.
  5. With `no_heirs: refused`, any unallocated rest above 0 (root or any layer) gives `no_heirs_unsupported`. No treasury or ordinary allocation stands in for it.
  - Facts or a refusal in a later layer refuse the whole case, so no partial combined result is ever shown.
- **Codes.**
  - `REFUSAL_REASONS` adds: `facts_required`, `sect_shia_unsupported`, `sect_other_religion`, `sect_unknown`, `pregnancy_unsupported`, `killing_unsupported`, `mixed_religion_unsupported`, `unknown_death_order_unsupported`, `no_heirs_unsupported`.
  - Add `FACT_QUESTIONS` and `SECT_ANSWERS`.
  - Mirror both in `contracts/codes.json` and `web/src/contracts/codes.ts`; the existing equality tests keep them equal.
  - This is an additive vocabulary, so there is no contract version bump.
  - `calc/schools.py REASONS` gains the new reasons, so `i18n.tests test_refusal_reasons_equal_the_catalog` holds.
- **Case input.**
  - **Storage.** The session Case gains an optional `answers: [{question, person, value}]` list, kept sorted by (estate order, question order).
  - **Command.** `anonymous_case.set_answer(request, question, person, value, case_id)` validates every field against the engine's vocabulary (the shell holds no fiqh tables):
    - `question` must be in `FACT_QUESTIONS`;
    - `person` must be `null` or a current later-death `heir_id`;
    - `value` must be one of the question's options, or `null` to clear the answer.
    - Any other input is refused as 400 field errors `invalid`.
  - **Route.** The write goes through `case_commands.execute` with `expected_revision` as `PATCH /api/v1/case/` with an `answer` body `{question, person, value}`. It is dispatched like `basis` in `CaseView` and gives the same 200/400/404/409 shapes. Answers are kept whatever the Basis is.
  - **Pruning.** When a later estate is removed (`remove_heir`/`_remove_rows`, `unmark_deceased`), its answers are dropped. When the estate's identity id is promoted, its answers are remapped. Restore replaces answers wholesale.
- **Adapters and snapshots.**
  - `calc/adapters.family_from_session` emits `Family.answers` from the case. `export_snapshot` emits `answers` when non-empty, and `read_snapshot` validates and restores them.
  - In `api/snapshots.py`, `encode_v2` stores the answers in `family.answers`. `decode(2)` accepts them: remove the `family.answers` check from the `unsupported()` guard and keep gifts and bequests in it. The exact re-encode equality still holds.
  - Under writer 1, `ensure_writable` refuses a case with answers as `unsupported_content`, only when persisting (the same `persist` gate as Country). Session use is never refused.
- **Preview (`api/preview.py`).**
  - For a ready, pinned case whose version resolves, every body (available or unavailable) adds a top-level `country_facts` field: `[{question, person, options, value}]`, built from `engine.fact_questions`. `value` is the stored valid answer or `null`.
  - The field is omitted when there are no asked facts, so School and compare bodies stay byte-identical.
  - It sits outside PresentedResult, like `country_update`.
  - A `facts_required` or other new refusal is an ordinary `unavailable` body with that `reason` and a presented refusal. Every consumer (share preview, results, shared, received, PDF 409) therefore already shows no numbers.
- **Logging.** No answer value is ever logged, counted or attached to support. Errors log codes only.
- **Web.**
  - `web/src/api/case.ts` parses `country_facts` with the 14.6 `country_update` pattern: validate, strip, reattach. Each entry's options must match the question's vocabulary from `codes.ts`. It accepts the new reasons in `PREVIEW_REASONS`, adds `setAnswer` (copy `setBasis`), and keeps `answers` in `parseCase`.
  - **Component.** A new `CountryFacts` component in `web/src/app/[locale]/interview/` renders one `fieldset`/`legend` radio group per fact:
    - Later-estate facts are grouped under a heading naming that person (the name is bidi-isolated).
    - It uses the existing choice-card or radio tokens, with 44px targets and visible focus.
    - Choosing an option calls `setAnswer` with the current revision, then refreshes the preview through the same path as a basis change.
    - A conflict, failure or offline state shows the existing `role=alert` failure text.
  - **Mounting.**
    - It is mounted in Share preview (`SharePreviewBody`) and Full results whenever `country_facts` is present, for any status.
    - It is never mounted in shared or received views: recipients see only the refusal text.
    - It sits beside the existing refusal notice, which keeps Contact us and Back to all four Schools.
  - **Fresh data only.** After a refusing or `facts_required` preview, no earlier shares, totals or amounts remain on screen.
- **Copy.**
  - Catalog terms `refusal.<code>` for the nine new reasons go in `i18n/terms/{ar,en,fr}.json` with `review: pending`. Then run `node web/scripts/i18n.mjs --write` and add them to `i18n/copy-review.json`.
  - UI labels go in `web/src/i18n/messages.ts`: the question legends, the option labels, Yes/No, and the "For {name}'s estate" heading.
  - English wording:
    - sect: "Was the deceased Sunni?", with the options Sunni / Shia / Another religion / Not known.
    - `sect_shia_unsupported`: Ja'fari courts apply rules Mawareeth does not support yet.
    - `sect_other_religion`: inheritance falls under the 1959 law for non-Muslims, which Mawareeth does not cover.
    - `facts_required`: "This country's law needs a few answers about this family before shares can be shown."
    - Every refusal says no shares are shown, plainly and without blame.
  - Record every new text in `deferred-work.md` for native review.

**Never:**
- No fiqh table in the shell or browser beyond the vocabularies mirrored from the engine.
- No new model, table, migration or PresentedResult contract bump. No stored result.
- No preset-id branch in the engine. No edit to `presets/testing/zz/2026-01-01.toml`. No real SA or LB preset.
- No Basis step at the start of a case. No pregnancy reserve, court or estate-rights arithmetic.
- No numbers, partial totals or numeric PDF for a refused or incomplete Country outcome.
- Recipients never get answer controls.

## I/O & Edge-Case Matrix

Presets: `zz@2026-01-01` (Hanbali; default coverage: four yes/no questions per estate, no sect). A sect preset `zy` (Hanafi, `[settings] sect = "sunni_only"`) is written in a temp testing root by the tests, the way 14.6 tests add versions. "All false" means the four yes/no facts are answered false.

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Facts missing | zz, wife + son, no answers | unavailable `facts_required`; `country_facts` lists the 4 root questions with `value: null`; no shares | — |
| Supported | zz, wife + son, all false | available, same shares as 14.6 | — |
| Situation present | zz, all false except pregnancy=true | unavailable `pregnancy_unsupported` (likewise killing, mixed_religion, unknown_death_order) | — |
| Sect asked | zy, wife + son, yes/no all false, sect unanswered | `facts_required`; sect listed first | — |
| Sunni | sect=sunni | available | — |
| Shia / other / unknown | sect=shia / other_religion / unknown | `sect_shia_unsupported` / `sect_other_religion` / `sect_unknown`; no shares | — |
| Return to supported | change shia → sunni | available again, revision +1 | — |
| Later layer | zz, a son died later with his own heirs; root all false, his layer unanswered | `facts_required` lists the 4 questions with `person` = the son's id; no combined result | — |
| No heir | zz, wife alone, all false | `no_heirs_unsupported` (3/4 would be unallocated) | — |
| Invalid answer | `answer {question:'sect', value:'maybe'}` or an unknown person or question | 400 field error `invalid`; nothing written | — |
| Stale revision | answer with an old `expected_revision` | 409 conflict; unchanged | existing reconcile |
| Prune | remove the later-deceased son | his answers are gone; the root answers stay | — |
| Persist (w2) | save, reopen, restore, share view | answers round-trip; same outcome | — |
| Persist (w1) | save a case with answers under writer 1 | 400 `unsupported_content`; no row | existing save-error UI |
| School/compare | any School or compare case, with or without stored answers | byte-identical to today; no `country_facts` | — |
| Shared/PDF | shared view or PDF of a `facts_required` row | refusal text, no numbers; PDF 409 | existing |

</intent-contract>

## Code Map

- `engine/rule_set.py:16-27,89-98`: `RULE_SCHEMA`, the empty `SETTING_SCHEMA`, `parse_preset` (lay the defaults under the settings here).
- `engine/queries.py:200-207`: `refusal`, the stub `required_facts`. `engine/__init__.py:7-9`: exports.
- `engine/core.py:142-170`: `evaluate`. Line 162 refuses answers today, which must change; the solve loop follows, and `unallocated` is per result and per layer.
- `engine/contracts/family.py:46-50,187-197`: `Answer`, answers parsing (already accepts a nullable person and a bool or snake value).
- `engine/contracts/codes.py:11`, `contracts/codes.json:62`, `web/src/contracts/codes.ts:12`, `api/test_contract_codes.py`: the vocabularies.
- `calc/schools.py:46-60`: `REASONS`/`ENGINE_REASONS` (the catalog equality test).
- `presentation/present.py:141-157,248`: a refused result becomes a presented refusal with `refusal.<code>` (no change expected).
- `calc/adapters.py:19,43,51`: `family_from_session` hardcodes `answers: []`.
- `api/anonymous_case.py`:
  - `:453` `_read_country` and `:481` `read_snapshot`: read the answers after `_read_deaths`.
  - `:1313` `export_snapshot`.
  - `:1011` `_remove_rows`, `:1050` `unmark_deceased`, `:1296` `remove_heir`: pruning and id promotion.
  - `:606` `set_basis`: the pattern for `set_answer`.
  - `:574` `_save` calls `ensure_writable`.
- `api/views.py:75,124,147`: `CaseView` PATCH dispatch and `_set_basis` (copy for `answer`); `:192-277` write base, throttles, error shapes; `:538` save.
- `api/case_commands.py:69` `execute`, `:192` `restore` (canonical equality).
- `api/snapshots.py`: `:53` `lossless_v1`, `:79` `ensure_writable(persist=…)`, `:105` `encode_v2`, `:138-198` `decode` (the `:157` `unsupported()` answers check).
- `api/preview.py:267-296`: `country_update` / `preview` (add `country_facts` the same way) and `_country_preview`.
- `reports/views.py:60,87,104`: the PDF 409 on unavailable (no change expected; test it).
- Web:
  - `web/src/api/case.ts`: `:543` `setBasis`, `:753` `parseCase`, `:1067` `PREVIEW_REASONS`, `:1112,1251,1281,1373` strict Country parsing and the `country_update` strip/reattach pattern.
  - `web/src/i18n/messages.ts:24,38`: `REASONS` and the refusal text map.
  - `web/src/app/[locale]/interview/`:
    - `page.tsx:26` and `start-case.tsx:871`: `StartCase` mounts `SharePreviewController`.
    - `share-preview.tsx:130,147,228,328,416,861`: preview state, the refusal view with Contact us, `SharePreviewBody`.
    - `country-law.tsx:235,249`: Back to all four Schools.
    - `web/src/interview/flow.ts:825`: the revision refresh.
  - `web/src/app/[locale]/results/results-view.tsx:59,73,118,160,218` and `web/src/interview/results.ts:39,93`: reload after a write, the refusal view, the unavailable projection (carry `country_facts`, as 14.6 did with `country_update`).
  - `web/src/app/[locale]/shared/shared-view.tsx:105`, `received/received-view.tsx:86`: refusal only, no controls.
- Tests that build an available `zz` case and must now answer all false (add one shared helper):
  - `api/test_country_basis.py:19,28,154,313,335,438`: `CountryBase`, `CountryPreviewTests`, `PinnedSavedCaseTests.pinned_row`.
  - `reports/tests.py:434,447`: `CountryReportTests.country_body`.
  - `api/test_snapshots.py:245`: the Country rows of the matrix. A case with answers under writer 1 is now refused, like lineage; `api/test_snapshots.py:433` is the refusal pattern.
  - `presentation/tests/test_present.py:477`: direct `zz` outcomes.
  - `presentation/tests/test_citations.py:44,68`: the synthetic `xa`.
  - `engine/tests/test_core.py` and `test_queries.py`: the answers refusal and the `required_facts == ()` expectations change for Country only.
- `web/e2e/country-law.spec.ts`, `web/e2e/api.ts`: stubbed previews (add `country_facts` stubs).

## Tasks & Acceptance

**Execution:**
- `engine/contracts/codes.py`, `contracts/codes.json`, `web/src/contracts/codes.ts`, `calc/schools.py`: the new reasons and the fact vocabularies.
- `engine/rule_set.py`: `SETTING_SCHEMA` and `COUNTRY_SETTING_DEFAULTS` in `parse_preset`.
- `engine/facts.py` (new), `engine/queries.py`, `engine/__init__.py`, `engine/core.py`: the facts, the queries and the evaluation order.
- `calc/adapters.py`, `api/anonymous_case.py`, `api/snapshots.py`: answers as Case inputs, pruning, snapshots, the writer-1 refusal.
- `api/views.py`: the `answer` PATCH body through `execute`.
- `api/preview.py`: `country_facts`.
- `i18n/terms/{ar,en,fr}.json`, `i18n/copy-review.json`, `web/src/i18n/catalog.generated.ts`, `web/src/i18n/messages.ts`: the copy.
- `web/src/api/case.ts`, `CountryFacts` (new), `share-preview.tsx`, `start-case.tsx`, `results-view.tsx`, `web/src/interview/results.ts`: parse, ask, refresh, and no stale numbers.
- Tests:
  - Engine: a new `engine/tests/test_facts.py` covering every matrix row at engine level: the order, every refusing value, invalid values counted as missing, ignored un-asked answers, Schools unchanged, `no_heirs`, later layers, parse defaults.
  - Server: `api/test_country_basis.py` (a new `CountryFactsTests` with the answer command, 400/409, pruning, preview rows, save/reopen/restore/share/PDF, writer 1), `api/test_snapshots.py` (answers round-trip v2, refusal under w1), plus the updates to the existing Country tests listed in the Code Map.
  - Web unit: the `case.test.ts` parser (`country_facts` valid, malformed, new reasons); a `country-facts.test.tsx` (radio groups, the later-estate heading, `setAnswer` with revision, the failure alert); share preview and results (a refusal with facts shows the controls, Contact us and Back to Schools, and no shares after an earlier available preview); shared view (no controls).
  - e2e in `web/e2e/country-law.spec.ts`: a stubbed `facts_required` preview shows "Was the deceased Sunni?". Choosing Sunni sends the PATCH with `expected_revision`, and the reloaded available preview shows the shares.
- `_bmad-output/implementation-artifacts/deferred-work.md`: the new texts for native review.

**Acceptance Criteria:**
- Given a Country case that showed shares, when an answer changes to one that refuses (or a fact is cleared), then Share preview, Full results, the shared view and the PDF show the localized reason with no shares, totals or PDF numbers, and Contact us and Back to all four Schools remain.
- Given any School or compare case, when it is previewed, saved or rendered as a PDF, then the outcome and body are byte-identical to before this story.
- Given an answer write, when the logs are inspected, then no answer value appears.

## Spec Change Log

## Review Triage Log

### 2026-12-08 — Review pass

Reviewers: one combined read-only `codex` call (tier deep, diff 222 kB) covering all five layers.

- verdicts: 45 findings — high 0, medium 11, low 34, false 0, maybe-false 0
- findings:
  - `[medium]` `[defer]` blind-hunter: answered schema-2 rows are unreadable by a pre-14.7 rollback image; the gate checks schema numbers only — same root cause as the 14.6 deferred rollback-gate item (`mawareeth/release_gates.py:55`); deferred below.
  - `[low]` `[reject]` blind-hunter: share and invite responses carry raw answers — a share deliberately gives the recipient the Case's inputs (names and family included); answers are owner-entered inputs of that Case, not logs, metrics or support.
  - `[low]` `[reject]` blind-hunter: `no_heirs_unsupported` is unreachable for an estate with zero heirs — such a case stays `not_ready` and shows no numbers on every basis (existing behaviour); a distinct "explicitly no heirs" input would be new surface.
  - `[medium]` `[patch]` blind-hunter: a later layer that inherited 0 but leaves an unallocated rest refuses the whole case — confirmed `engine/core.py:201`; fixed by counting only layers with `inherited > 0`, plus an engine test.
  - `[low]` `[reject]` blind-hunter: a "No" answer survives a later roster change — answers are per estate by design and the questions stay visible beside the result for the owner to change; roster tracking adds state.
  - `[low]` `[defer]` blind-hunter: Share preview keeps the last shares while a new preview is pending or failed offline — the `kept` rule at `share-preview.tsx:230` is the pre-existing behaviour for every edit, not specific to answers; deferred below.
  - `[low]` `[reject]` blind-hunter: cached questions of a removed estate can be clicked before the preview reloads — rare timing; the write gets 400 and the existing alert shows; the next preview drops them.
  - `[low]` `[patch]` blind-hunter: a PATCH with both `basis` and `answer` drops the answer with 200 — confirmed `api/views.py:131`; now 400, with a test.
  - `[low]` `[reject]` blind-hunter: removing the blanket answers refusal lets `same_religion=false` produce shares — the spec says answers to questions not asked are ignored; no producer stores such answers (`set_answer` only accepts `FACT_QUESTIONS`).
  - `[low]` `[reject]` blind-hunter: duplicate `(question, person)` answers are order-dependent — the session stores one answer per fact; only hand-built Family documents can repeat one; a parser guard is new validation for an unreached case.
  - `[low]` `[reject]` blind-hunter: back on Schools, writer 1 still refuses to save a case holding answers — no Country is selectable in production (registry gate), so no production case can hold answers; Country persistence needs writer 2 (AD-20).
  - `[medium]` `[patch]` blind-hunter: shared/received refusals give no Contact us — confirmed `shared-view.tsx:104`, `received-view.tsx:87`; the existing Contact us link was added with tests. PDF 409 generic text: see the downloader rows.
  - `[low]` `[patch]` edge-case-hunter: basis + answer in one PATCH — same as above.
  - `[low]` `[reject]` edge-case-hunter: empty estate vs no-heirs refusal — same as above.
  - `[medium]` `[patch]` edge-case-hunter: zero-inherit later layer — same as above.
  - `[low]` `[reject]` edge-case-hunter: conflicting duplicate answers — same as above.
  - `[low]` `[reject]` edge-case-hunter: roster change after a negative answer — same as above.
  - `[low]` `[defer]` edge-case-hunter: shares kept while pending/offline — same as above.
  - `[low]` `[reject]` edge-case-hunter: stale questions of a removed estate — same as above.
  - `[medium]` `[defer]` edge-case-hunter: rollback reader — same as above.
  - `[low]` `[reject]` edge-case-hunter: `same_religion` deletion — same as above.
  - `[low]` `[reject]` edge-case-hunter (claim): writer 1 refuses School saves with answers — same as above.
  - `[low]` `[reject]` edge-case-hunter (claim): PDF 409 shows generic text — the PDF action is only offered on an available result; a 409 arises only in a race after the answers changed elsewhere, and every 409 reason already maps to the same generic text.
  - `[medium]` `[patch]` edge-case-hunter (claim): no Contact us on the shared refusal — same as above.
  - `[medium]` `[defer]` verification-gap: rollback tests run the new reader — same as the rollback row.
  - `[medium]` `[patch]` verification-gap: no test drives an answer through the mounted Interview — added a mounted Interview test asserting the PATCH with `expected_revision` and no earlier share after the refusal settles.
  - `[low]` `[reject]` verification-gap: empty-estate no-heirs boundary — same as the empty-estate row.
  - `[medium]` `[patch]` verification-gap: Full results loses keyboard focus after an answer — focus now returns to the answered radio after the reload, with a test; the deferred-work note removed.
  - `[low]` `[reject]` verification-gap (other): recipients receive raw answers — same as the share row.
  - `[low]` `[patch]` intent-alignment: the Interview journey is tested only through Full results; the recipient refusal lacks Contact us; the empty estate stops at readiness — the first two are patched above; the third is rejected as above.
  - `[medium]` `[defer]` cross-story-contract: previous schema-2 reader rejects answered rows — same as the rollback row.
  - `[medium]` `[defer]` cross-story-contract: release snapshot/rollback gates have no answered fixture — same root cause.
  - `[low]` `[reject]` cross-story-contract: capacity harness does not validate `country_facts` — no Country capacity workload exists (as in 14.6).
  - `[low]` `[reject]` cross-story-contract: owner PDF downloader drops the refusal reason — same as the PDF row.
  - `[low]` `[reject]` cross-story-contract: shared PDF downloader — same.
  - `[low]` `[reject]` cross-story-contract: received PDF downloader — same.
  - `[low]` `[reject]` cross-story-contract: save clients collapse `unsupported_content` — pre-existing generic save-error mapping; unreachable in production (no live Country).
  - `[low]` `[reject]` cross-story-contract: case write responses with answers plus snapshot untested together — `parseCase` answers and opaque snapshot are each covered; the PATCH reply is the same `parseCase` path.
  - `[low]` `[patch]` cross-story-contract: owner `available` with facts and update untested — envelope cases added to `case.test.ts`.
  - `[low]` `[patch]` cross-story-contract: owner `facts_required` full envelope — added.
  - `[low]` `[patch]` cross-story-contract: `pregnancy_unsupported` full envelope — added (each new reason).
  - `[low]` `[patch]` cross-story-contract: `citation_missing` with facts and `presented: null` — added.
  - `[low]` `[patch]` cross-story-contract: recipient envelopes with facts — one served-preview case added.
  - `[low]` `[reject]` cross-story-contract: shared Result/Comparison fixtures carry no new reason — the readers use the common code tables already tested; a Country calculation never reaches Comparison.
  - `[low]` `[patch]` cross-story-contract: eight new reasons lack a full browser envelope — covered by the per-reason envelope cases above.

## Design Notes

**Why coverage lives in `settings` with refusing defaults.** The epic requires that "default_school alone never licenses silent fallback". With defaults applied in `parse_preset`, every Country version, including the merged `zz` fixture, refuses a situation it does not declare, without editing an immutable file. Schools get no settings, so wave-1 behaviour is untouched. Later presets (14.8 simultaneous deaths, the unborn reserve) add checked modes to the enums.

**Why facts are per estate.** A later deceased's own estate is distributed under the same Country law, so the law needs that person's sect and situations too. A missing answer in any layer refuses the whole case, because a combined result built from a refused layer would mislead.

**Why `no_heirs` is derived, not asked.** The engine already knows when part of an estate would have no heir (the unallocated rest). Asking would invite a contradiction.

**Pinned `zz` cases change meaning.** `zz` is a test-only fixture; no real preset is live, so no user-visible pin changes outcome.

## Verification

**Commands:**
- `uv run python -m unittest engine.tests.test_purity engine.tests.test_contracts engine.tests.test_facts engine.tests.test_core engine.tests.test_queries`: expected OK.
- `uv run python manage.py test presets presentation reports i18n api.test_country_basis api.test_snapshots api.test_contract_codes api.test_case_commands api.tests --noinput --keepdb --parallel 2 --exclude-tag slow`: expected all pass.
- `uv run python manage.py check`: expected no issues.
- `cd web && node scripts/i18n.mjs && npm test && npx tsc --noEmit`: expected no drift, all pass, no errors.
- `cd web && npm run build && npx playwright test e2e/country-law.spec.ts e2e/cases.spec.ts e2e/shared.spec.ts --project=chromium`: expected pass.

## Auto Run Result

Status: done

**Summary.**
- **Facts and refusals.** Every Country rule set now declares its coverage in `settings`. `parse_preset` lays the refusing defaults under the preset's own settings, so a situation the preset does not declare refuses. Schools keep empty settings and are unchanged.
- **Engine questions.** The engine asks typed facts per estate (`sect` when `sunni_only`, plus pregnancy, killing, mixed religion and unknown death order) through `fact_questions`/`required_facts`. `evaluate` refuses with `facts_required`, with one of seven answer-specific reasons, or with `no_heirs_unsupported` when an estate that inherited something leaves an unallocated rest.
- **Answers as Case inputs.** Answers are stored through a revision-checked `PATCH /api/v1/case/` `answer` body. They are pruned or remapped with later estates and round-trip through export, restore and schema-2 snapshots. Writer 1 refuses to persist them.
- **Preview.** It carries `country_facts` outside PresentedResult.
- **Owner pages.** The web asks the questions with localized radio groups in Share preview and Full results. Recipients see the refusal and Contact us, with no controls. A refused Country outcome shows no numbers anywhere, and the PDF returns 409.

**Files changed.**
- `engine/facts.py` (new), `engine/core.py`, `engine/queries.py`, `engine/rule_set.py`, `engine/__init__.py`, `engine/contracts/codes.py`: coverage, facts, queries, evaluation order.
- `contracts/codes.json`, `web/src/contracts/codes.ts`, `api/contracts/interview.json`, `calc/schools.py`: the new reasons and fact vocabularies (the reasons are in `ENGINE_REASONS`).
- `presets/registry.py`: settings may be cited but need no citation (only rule keys require one), so the immutable `zz` file still loads.
- `calc/adapters.py`, `api/anonymous_case.py`, `api/snapshots.py`, `api/views.py`, `api/preview.py`: answers as Case inputs, the command, snapshots, the writer-1 refusal, `country_facts`.
- `i18n/terms/{ar,en,fr}.json`, `i18n/copy-review.json`, `web/src/i18n/{catalog.generated,messages}.ts`: the nine refusal terms and the question/option copy (`review: pending`).
- `web/src/api/case.ts`, `web/src/interview/{flow,results}.ts`, `country-facts.tsx` (new), `share-preview.tsx`, `start-case.tsx`, `results-view.tsx`, `shared-view.tsx`, `received-view.tsx`: parsing, the controls, the refresh, no stale numbers, recipient refusal with Contact us.
- Tests:
  - engine: `engine/tests/test_facts.py` (new), updated `test_core`, `test_country_rules`, `test_distant_kin`;
  - server: `api/test_country_basis.py` (`CountryFactsTests`), `api/test_snapshots.py`, `api/tests.py`, `reports/tests.py`, `presentation/tests/*`;
  - web unit: `case`, `country-facts` (new), `results-view`, `shared-view`, `received-view`, `flow`, `preview`;
  - e2e: `web/e2e/country-law.spec.ts`.
- `_bmad-output/implementation-artifacts/deferred-work.md`, `epic-12-copy-review-checklist.md`, `epic-12-proof-refusal-review-packet.md`: the new copy for native review.

**Review findings.**
- **One pass, no loopback.** One combined `codex` review (tier deep) produced 45 findings: high 0, medium 11, low 34.
- **Patched (6 entries).** The rows are in the triage log above.
  - A zero-inherit later layer no longer triggers no-heirs (medium).
  - Contact us on shared and received refusals (medium).
  - A mounted Interview e2e for an answer (medium).
  - Full results focus after an answer (medium).
  - A basis+answer PATCH is refused (low).
  - Full preview envelope parser cases (low).
- **Deferred (2).**
  - The rollback reader/gate for answered schema-2 rows (medium; same root cause as the 14.6 deferral).
  - Kept shares while pending or offline (low; pre-existing rule).
- **Rejected.** Every other finding, each with its reason in the triage log. The main themes:
  - recipients receiving the shared Case's inputs
  - the empty-estate `not_ready` boundary
  - roster-dependent reconfirmation
  - hand-built duplicate or unasked answers
  - writer-1 School saves with answers, unreachable while no Country is live
  - generic PDF 409 text in a race
  - the capacity harness, which has no Country workload

**Follow-up review recommendation:** false. This pass patched no high entry. It patched four medium entries, which on a first pass would trigger `true`. The rule asks for a named unverified risk, though. Every patch has a test that ran and passed, and no specific risk stays unverified, so it is false. Patched counts: high 0, medium 4, low 2.

**Verification.** All passed after the patches:
- `unittest engine.tests.test_purity engine.tests.test_contracts engine.tests.test_facts engine.tests.test_core engine.tests.test_queries`: OK.
- `manage.py check`: no issues.
- `manage.py test presets presentation reports i18n api.test_country_basis api.test_snapshots api.test_contract_codes api.test_case_commands api.tests --keepdb --parallel 2 --exclude-tag slow` (Postgres): 690 tests OK (3 skipped).
- `node scripts/i18n.mjs`: no drift.
- `npm test`: 1066/1066.
- `tsc --noEmit`: clean.
- `npm run build`: OK.
- Playwright `country-law`, `cases`, `shared` (chromium): 100 passed.
- Matrix test audit: every I/O row has a covering test that ran.

**Residual risks.**
- Every Country case, the `zz` fixture included, now needs four yes/no answers per estate before shares appear. This was intended, but it changes all existing test-only Country flows.
- The new ar/fr/en copy, including the legal explanations for Ja'fari courts and the 1959 law, awaits native and legal review (`deferred-work.md`).
- Rollback to a pre-14.7 image after answered rows exist would hide them (deferred).
- WeasyPrint is missing on this machine, so real-PDF extraction tests are skipped locally.

