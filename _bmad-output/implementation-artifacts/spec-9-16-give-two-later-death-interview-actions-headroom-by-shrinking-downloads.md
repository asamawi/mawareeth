---
title: 'Story 9.16: Give two-later-death Interview actions headroom by shrinking what each one downloads'
type: 'feature'
created: '2026-11-29'
status: 'done'
route: 'dispatch'
baseline_commit: '7721faf8c4b4719c14fa52738b1a873811749b7f'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-9-context.md'
  - '{project-root}/web/AGENTS.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** On production, two-later-deaths Interview actions sit at the 1000 ms p95 capacity budget. Each of four deploys of the Epic 10–11 release missed it on one action, at 1009–1038 ms, so the release cannot ship.

The preview each action downloads is about 16.4 KB gzipped, against about 5 KB for a simple Case. About 12 KB of it is legacy fields (`shares`, `unallocated`, `proof`, `table`, and each School's body on a School choice) that no browser code reads any more. Every screen renders from `presented`.

**Approach:** The preview endpoint stops sending those legacy fields. The browser's strict preview parser accepts and requires the slimmer shape, and the capacity harness measures it. Displayed results stay exactly the same.

## Boundaries & Constraints

**Always:**
- `presented` (PresentedResult v4) is unchanged, so its contract version does not move.
- `status`, `madhab`, `agreement`, `basis`, `revision`, `reason` (on `unavailable`) and `rules` (on `choose_school`) stay, because the browser reads them.
- `api/preview.py` keeps building its internal bodies for the agreement, signature and refusal logic. It strips the fields only from what it returns.
- Every surface renders identical content before and after: the Share preview sheet, Full results (proof table and notes), the shared and received pages, School choice, refusals, rounding, unallocated, and the draft PDF.
- An older cached browser bundle that receives the slim body fails its parse and shows its existing preview error with Retry, never wrong numbers.
- The capacity network, device and render constants, the sample count and the 1000 ms budget are unchanged.
- **Decision (Ahmad, 2026-11-29):** the target is a two-later-deaths preview of at most 8 KB gzipped, with every two-later-deaths action's p95 at least 50 ms lower than on the baseline commit, in three consecutive local runs. This replaces the "at least 80 ms" in `epics.md`. Write responses stay a separate story. The spec is kept whole, at about 2,700 tokens, as one goal.
- **Renegotiated (Ahmad, 2026-11-29, after measurement):** the measured result is accepted instead. The 8 KB figure came from an estimate that left out `presented`, and delete's cost is mostly its cascade 409 write responses. The target is now: three consecutive local runs pass the gate; the two-later-deaths preview is at most 8.7 KB gzipped, down from about 16.4 KB; and the add, bulk_add and drop p95 are each at least 50 ms lower than on the baseline commit. If production still misses, trimming write responses is the next story.

**Never:**
- Change `presented` or its parsers.
- Trim write (`{case}`) responses or the Undo snapshot. That is out of scope.
- Change any user-facing text.
- Rewrite `api/contracts/preview-fixtures.json` wholesale. It stays the source the server's internal body is checked against.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Agreement, two later deaths | compare Basis, layered Case | `available` with status, madhab null, agreement, basis, presented. No shares, unallocated, proof or table. At most 8 KB gzipped | N/A |
| Chosen School | madhab set | `available` without the four legacy fields. Sheet, Full results and PDF unchanged | N/A |
| Schools differ | no madhab, shares differ | `choose_school` with status, basis, rules and presented, and no `schools` | N/A |
| Refused | all Schools refuse | `unavailable` with madhab, basis, reason and presented (unchanged) | N/A |
| Not ready | incomplete family | `{status: not_ready}` (unchanged) | N/A |
| Shared or received page | embedded preview | Same slim body. Page renders as before | N/A |
| Old bundle | previous web build, slim body | Parse fails | Existing preview error and Retry, no numbers |

</frozen-after-approval>

## Code Map

- **`api/preview.py`**
  - `preview(case)` (~240–290) returns `_body(...)` for a chosen School, `bodies[HANBALI]` plus `agreement`/`basis` on agreement, `unavailable` when every School refuses, and `choose_school` with `schools`, `rules` and `presented`.
  - Strip at these returns. `_body`, `compare`, `_signature`, `_proofs` and `_schools_agree` read the legacy fields internally, so keep them.
  - Update the module docstring that says the legacy fields are kept "for one release".
- **`web/src/api/case.ts`**
  - `parsePreview` `available` branch (~1579–1621) requires `shares`, `unallocated`, `proof` and `table`, and runs `parseProof`/`parseLayeredProof`/`parseTable`/`parseLayeredTable` and the layered sum-to-1 check.
  - `parsePresented` (~1545) matches `presented.rows` to the `shares` ids. Match them to the Basis heirs instead.
  - `choose_school` uses `hasExactKeys(status, basis, schools, rules, presented?)` and re-parses each School body (~1630–1655).
  - Drop the legacy requirements and the now-unused parsers and types. Keep `agreement === "all"` iff `madhab === null`.
- **`web/src/api/shares.ts:80` and `web/src/api/invites.ts:81`** call `parseServedPreview` on the embedded preview. No change is expected beyond the parser.
- **Readers already on `presented`; no change expected:** `web/src/interview/preview.ts` (`previewRows`, `basisKey`, `reconcile`), `web/src/interview/table.ts` (`tableOf`, `evidenceNotes`), `web/src/interview/results.ts`, `share-preview.tsx`, `school-choice.tsx` (`presented.comparison`, plus legacy `rules`), `results-view.tsx` and `inheritance-table.tsx`.
- **`reports/views.py:62` and `reports/report.py`** read only `status`, `reason`, `basis.estate` and `presented`. No change.
- **`api/views.py:356`** (adds `revision`) and **`:474`** (reads `status`). No change.
- **`api/capacity.py:187-204`** validates `status`, `revision` and `presented`. No change. It measures the real body.
- **Tests and fixtures to update:**
  - `api/tests.py`: `legacy_fields` (~1299), the fixture comparisons (~1365, 1428, 1499) and the `['table']`/`['proof']` reads (~1522–1592). Compare the slim served body; keep the internal-body checks where they test proof or table content.
  - `api/test_preview_performance.py:29`: `reference_preview` must match the new shape.
  - `reports/tests.py:25-33`: it builds bodies from the legacy fixture plus `presented`, which is fine as input.
  - Web test fixtures: `web/src/test/preview-fixtures.ts`, and `case.test.ts`, `preview.test.ts` and `layers.test.ts`.
  - e2e stubs in `web/e2e/family.ts`, `interview.spec.ts`, `results.spec.ts`, `shared.spec.ts`, `cases.spec.ts` and `accessibility.spec.ts` serve fixture bodies. `choose_school` is exact-keyed, so stubs must send the slim shape. Strip in one shared helper rather than editing each test.
- **Lesson from Story 9.15:** speeding the shared `sample()` path also speeds the gate's contention writer. Bytes are modelled, not slept, so this change should not, but compare conflict counts before and after.

## Tasks & Acceptance

**Execution:**
- [x] `api/preview.py` -- return the slim shape for `available`, `choose_school` and `unavailable`, and update the docstring -- the browser stops downloading about 12 KB nothing reads.
- [x] `web/src/api/case.ts` -- require the slim shape in `parsePreview` and `parseChoice`, match `presented.rows` to the Basis heirs, and remove the unused legacy parsers and types -- the parser matches what is served.
- [x] `api/tests.py`, `api/test_preview_performance.py` -- assert the slim served body and keep the internal content checks -- server regression safety.
- [x] `web/src/test/preview-fixtures.ts`, `web/src/api/case.test.ts`, `web/src/interview/*.test.ts`, and the e2e helper in `web/e2e/family.ts` (and the specs that use it) -- serve and expect the slim shape, and add a test that a legacy-shaped `choose_school` body with `schools` is refused -- client regression safety.
- [x] `_bmad-output/implementation-artifacts/epic-9-gate-evidence.md` -- record the three local `capacity_check` runs (two-later-deaths p95 per action and preview bytes) -- evidence for the gate.

**Acceptance Criteria:**
- Given the two-later-deaths Interview Case, when `SNAPSHOT_WRITE_VERSION=2 uv run python manage.py capacity_check --enforce-interview --samples 20` runs three times in a row, then each run passes, the preview is at most 8.7 KB gzipped, and the two-later-deaths add, bulk_add and drop p95 are each at least 50 ms lower than on this story's baseline commit (renegotiated 2026-11-29).
- Given any Case, when the Share preview sheet, Full results, the shared and received pages, School choice and the draft PDF render, then they show the same content as on the baseline commit.
- Given the existing suites, when run, then they pass, with no user-facing text change.

## Implementation Notes

- **Served and full bodies:** `preview()` serves `full_preview()` with the legacy fields and `schools` removed. The switch gate (`calc/test_switch_gate.py`) and the preview reference test still compare `full_preview` against the legacy reference, so proof and table parity stays covered.
- **Measurements:** the results are in `epic-9-gate-evidence.md`. Preview size went from 16.0–16.6 KB to 8.4–8.6 KB gzipped. add, bulk_add and drop p95 fell 52–86 ms; edit and undo fell 33–57 ms; delete fell 12–17 ms. Every run passed, and the conflict and autosave counts were unchanged.
- **Interruption:** the implementation subagent stopped once on a usage limit and was resumed. Local PostgreSQL was restarted with `pg_ctl` by the parent.
- **Playwright:** 423 passed, 2 skipped and 1 failed. The failure was the Story 11.4 test "bar and toast at 375x800 in ar", which ran alongside a slow Django suite; it passed 3 of 3 when rerun alone.

## Spec Change Log

## Review Triage Log

Review: one combined Sonnet call covering blind-hunter, edge-case-hunter, verification-gap and cross-story-contract (the routing fallback).

| # | Finding | Verdict | Route | Evidence |
|---|---|---|---|---|
| 1 | No served key-set test for `unavailable` (a chosen School, and every School refusing) | medium | patch | Refusal bodies were compared only via `served(fixture)`, which uses the same strip list. Added both to `test_the_served_body_leaves_out_the_fields_no_browser_reads`. |
| 2 | Nothing pins the layered preview's size or keys | medium | patch | The key-set test used only simple Cases. Added `test_the_two_later_deaths_preview_is_served_slim` (exact keys, ≤ 8,700 bytes gzipped). |
| 3 | `fiftyHeirFixture` slims the regenerated fixture again, masking a server that still sends legacy fields | low | patch | The fixture is now the server's slim body (keys checked), so `slimPreview` was dropped there and only `revision` is stripped, as in `fetchPreview`. |
| 4 | `basisPeople`: a `same_as` that points forward creates a phantom person | false | reject | The server rejects any `same_as` that does not point to an earlier layer (`api/anonymous_case.py:865`, `order_conflict`), and links are flattened to the earliest row (`:958-960`). |
| 5 | `basisPeople`: a death's `heir_id` missing from the Basis keeps an extra person | false | reject | Same invariant: a death's heir must be a person of an earlier layer (`:865`). A violation would still fail closed with Retry. |
| 6 | Refused or choice bodies with non-empty `presented.rows` are accepted | false | reject | The parser's state checks are unchanged from the baseline; `presented` and its parser are out of scope and unchanged. |
| 7 | `choose_school` `rules` are not cross-checked against `presented` | false | reject | The baseline did not do this either; nothing in this change touches it. |
| 8 | About 1,000 lines of proof and table mutation tests were deleted | false | reject | Those tests covered parsers that were deleted together with the fields they parsed. `presented` and its contract tests are unchanged. |
| 9 | Block-list strip in `preview()` would serve any future key | low | reject | Key sets are now pinned per variant (#1, #2), and the browser fails closed. An allow-list adds surface for no current defect. |
| 10 | The strip list is duplicated across server, tests and e2e | low | reject | The test copies are deliberate: they describe the served shape independently. |
| 11 | `preview()` still builds the full bodies | false | reject | That is by design (Boundaries: keep building internal bodies); the story targets bytes, not CPU. |
| 12 | e2e `slimmed()` ignores non-string bodies and rewrites error bodies | low | reject | Every stub goes through `json()`, which sends a string. `slimPreview` on an error body without legacy keys is a no-op. |
| 13 | `mixedRefusalFixture` carries `revision: 7` and would fail `parsePreview` directly | false | reject | It is a served-body fixture, used only through the fetch path, which strips `revision` (`case.test.ts:1139`, `results.test.ts:161`). |
| 14 | Share tests read the internal body instead of the endpoint | low | reject | The endpoint's `presented` amounts are checked by the fixture and parity tests; the internal checks are kept on purpose (spec Code Map). |
| 15 | An old cached bundle against the slim body is untested | low | reject | It cannot be tested in this repo. The baseline parser required `shares` and `schools` (checked at 7721faf8), so it fails closed with Retry. |
| 16 | e2e stubs never exercise the real served body | medium (unverified) | defer | This is pre-existing: e2e is stubbed. The server key-set tests now pin the shape the stubs mimic. |
| 17 | The size and latency ACs live only in the evidence document | low | reject | #2 now pins the size; latency is measured by the deploy gate itself. |

## Design Notes

**Routing:** no `codex`, `gemini`, `hermes` or `qwen` agent type is registered in this session, so investigation and the combined review ran on a Sonnet subagent, the routing rule's last fallback.

**Size sources** (gzipped, local two-later-deaths Case):

| field | size |
|---|---|
| proof | 6.8 KB |
| table | 4.2 KB |
| basis | 3.1 KB |
| shares | 1.2 KB |
| presented | 5.8 KB |
| **total** | **16.4 KB** |

Removing proof, table, shares and unallocated should leave about 4.2 KB.

**Why `basis` stays:** it is the only copy of the family identity that `basisKey` and `reconcile` use to reject a preview for another family. `presented.basis` has a different shape. Trimming it is not needed to reach 8 KB.

## Verification

**Commands:**
- `uv run python manage.py test api.tests api.test_preview_performance api.test_case_commands reports presentation --noinput --keepdb --parallel 2 --exclude-tag slow` -- expected: OK.
- `SNAPSHOT_WRITE_VERSION=2 uv run python manage.py capacity_check --enforce-interview --samples 20 --json <scratch>/cap-N.json` three times, plus once on the baseline commit -- expected: exit 0, and the AC target is met.
- `cd web && npm test && npx tsc --noEmit -p . && npm run lint` -- expected: pass, with at most 12 existing lint warnings.
- `cd web && npm run build && npx playwright test e2e/interview.spec.ts e2e/results.spec.ts e2e/shared.spec.ts e2e/cases.spec.ts e2e/capacity-journey.spec.ts e2e/accessibility.spec.ts --project=chromium` -- expected: pass, except the known `test.fixme` and the logged load-dependent Story 9.11 fake-clock test.
