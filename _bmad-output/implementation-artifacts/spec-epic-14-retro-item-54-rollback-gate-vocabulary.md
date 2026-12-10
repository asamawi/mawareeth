---
title: 'Epic 14 retro item 54: make the rollback gate check snapshot content, not only schema numbers'
type: 'bugfix'
created: '2026-12-10'
status: 'done'
baseline_commit: '301b0fdbd5c2ef1ac725e41f983517235ba8d8da'
route: 'dispatch'
review_loop_iteration: 1
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-14-retro-2026-12-10.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** `release_check` lets a candidate deploy whenever the rollback slot reads the candidate's schema number. Epic 14 writes schema-2 content that the production image (#128, `68ec6dd4`) cannot read: the 8 new relationship codes (savable under any School), a Country basis pin, and `family.answers`. A rollback to #128 would make those Saved cases unreadable, or drop heirs from schema-1 rows, and today's gate passes it (retro F-2).

**Approach:**
- Each image advertises on `/health/release/` the snapshot content its readers accept: the relationship vocabulary and content features.
- `release.sh` passes the prior slot's advertisement to `release_check`.
- The gate refuses a candidate whose writer can emit content the rollback slot cannot read.
- An image that advertises nothing counts as the pre-Epic-14 baseline, just as a missing `snapshot_reads` counts as schema 1 today.

## Boundaries & Constraints

**Always:**
- The gate compares what the candidate's *writer* can persist with what the rollback slot's *reader* accepts.
- Missing or unparseable advertisements fall back to the conservative baseline: the 23 relationship codes at `68ec6dd4` and no features.
- Error output names only gate names, never values, as today.
- Keep the existing `--rollback-reads` behaviour and its tests.

**Never:**
- No change to engine, preset or presentation behaviour, or to readers.
- No migration or backfill.
- No new relationship codes or features.
- Don't weaken the existing schema-number check.

## I/O & Edge-Case Matrix

| Scenario | Rollback slot advertises | Candidate writer | Result |
|---|---|---|---|
| Epic 14 over #128 | nothing (baseline) | writer 2, full vocabulary | `failed: rollback` |
| Epic 14 over Epic 14+ | full vocabulary, `country_basis`, `answers` | writer 2 | passes |
| Bootstrap | no rollback target | any | rollback check skipped (unchanged) |
| Malformed advertisement | invalid JSON or type | any | baseline assumed (may refuse) |
| Schema-number mismatch | reads `1` | writer 2 | `failed: rollback` (unchanged) |
| Staged writer off | nothing (baseline) | writer 2, extended writes off | passes; saving a new code, a pin or answers returns `unsupported_content` and writes nothing |
| Staged writer on, over #128 | nothing (baseline) | writer 2, extended writes on | `failed: rollback` |
| Capacity, staged writer off | later-death workload derives `paternal_aunt` | writer 2, extended writes off | that workload's autosave `skipped: unsupported_content`; the check does not fail |

**Decision (Ahmad, 2026-12-10): option A, staged writer.**
- Add a runtime setting `SNAPSHOT_WRITE_EXTENDED`, default off, validated like `SNAPSHOT_WRITE_VERSION`.
- While it is off, the persisting writer refuses, with the existing `unsupported_content`, any save that carries content outside the baseline: a relationship code outside the 23 baseline codes, a Country pin, or answers. The image advertises that its writer emits only baseline content.
- Live session, preview and results are unaffected.
- Turn it on with a `--rotate-config` deploy, once the rollback slot advertises the full content.

**Decision (Ahmad, 2026-12-10, after implementation testing): keep refusing derived codes, and adjust the capacity check.**
- Later deaths derive new codes for existing family members (the deceased's daughter is a later-deceased grandson's `paternal_aunt`). They count as content outside the baseline and are refused the same way. #128's schema-2 reader rejects unknown codes, so these rows are a real rollback hazard. During the window, a signed-in user cannot save such a later-death case.
- `capacity_check` must not abort a deploy because of this. When a workload's autosave setup save is refused with `unsupported_content` while the setting is off, that workload's autosave is reported as `"skipped": "unsupported_content"` and not measured. Other workloads are measured as before.
- Keep the window short. The runbook states the impact.

</frozen-after-approval>

## Code Map

- `mawareeth/release_gates.py:56` `rollback(reads)` -- extend to also take the target's vocabulary and features; compare with the writer's emittable content.
- `api/management/commands/release_check.py` -- add `--rollback-content` (or two flags) alongside `--rollback-reads`; same skip-when-absent behaviour.
- `mawareeth/ops_views.py:100` `release()` -- add the advertisement (e.g. `snapshot_relationships`: sorted codes; `snapshot_features`: `["answers","country_basis"]`) and what this image's writer emits.
- `deploy/release.sh:176` `json_snapshot_reads` and `:573-581` -- extract the new fields from `prior_body` with the same python3 `-I` pattern and baseline fallback; pass them to `release_check`.
- `api/snapshots.py` `READ_VERSIONS`, `write_version()`, `ensure_writable()` (`:79`) -- the source of truth for what the writer can persist. The staged write guard goes here; `ensure_writable(..., persist=True)` is called by `api/views.py` `_prepare_save` (`:549`).
- `engine/contracts/codes.py:5` `RELATIONSHIPS` -- the current vocabulary. Define the baseline constant once (gate side), with a comment naming `68ec6dd4`.
- Tests to extend:
  - `api/test_release_restore_checks.py:34-58` -- the rollback gate cases.
  - `deploy/tests/test_release.sh:159,555,597` -- these assert the exact `release_check` argv.
  - `mawareeth/tests.py` -- covers `/health/release/`.
- `deploy/README.md:1294-1304` -- the runbook paragraph on the rollback check; update it for content and the rollout.
- `api/capacity.py` `autosaving()` (`:363` setup save) and `interview_steps()` (drop target) -- the harness that runs in every production deploy; it must tolerate the staged writer. Covered by `api/test_capacity.py`.
- Don't touch: `presets/`, `engine/` behaviour, `presentation/`, the reader paths in `api/snapshots.py` `decode`.

## Tasks & Acceptance

**Execution:**
- [x] `mawareeth/ops_views.py` -- advertise the reader vocabulary and features, and the writer's emittable set -- so the prior slot can be measured.
- [x] `mawareeth/release_gates.py`, `api/management/commands/release_check.py` -- content-aware `rollback()` with a baseline for missing data.
- [x] `deploy/release.sh` -- extract and pass the advertisement; keep `json_snapshot_reads`.
- [x] `api/snapshots.py`, `mawareeth/settings.py`, `deploy/runtime.sh` (+ `deploy/tests/test_compose_runtime.sh`) -- the `SNAPSHOT_WRITE_EXTENDED` setting, its validation, and the guard in `ensure_writable(..., persist=True)`; the advertised writer set reflects it.
- [x] Tests -- the I/O matrix rows in `api/test_release_restore_checks.py`, a test that a baseline (#128-era) target rejects a writer that can emit `son_of_son_of_son`, the `/health/release/` payload in `mawareeth/tests.py`, and updated argv expectations in `deploy/tests/test_release.sh`.
- [x] `deploy/README.md` -- describe the content check, the rollout sequence and the window's impact.
- [x] `api/capacity.py`, `api/test_capacity.py` -- skip a refused workload's autosave while the setting is off; only drop relatives the writer accepts; test both off and on.

**Acceptance Criteria:**
- Given the deploy path, when `release.sh deploy` runs over a slot that does not advertise content, then `release_check` receives the baseline and fails `rollback` for a candidate whose writer can emit any of the 8 new codes, a Country pin or answers.
- Given `SNAPSHOT_WRITE_EXTENDED` off, when a signed-in user saves, autosaves or creates a Saved case holding `maternal_aunt`, then the response is the existing `unsupported_content` refusal and no row changes, while the same case still previews.
- Given two Epic 14+ images, when one is deployed over the other, then `release_check` passes.
- Given the existing gate suites, when run, then they stay green.

## Implementation Notes

- Implemented by the step-03 sonnet subagent. Its first verification left 17 failures: Country/preset save tests and two capacity tests.
- The Country and preset save tests assert post-rollout behaviour. They now run with `SNAPSHOT_WRITE_EXTENDED=True` beside `SNAPSHOT_WRITE_VERSION=2`; their expectations are unchanged.
- Capacity: the two-later-deaths family derives `paternal_aunt`. This exposed the intent gap recorded as the second decision above.
- The code was not reverted for that loopback. The existing implementation already matched the amended intent, so only the capacity harness, its tests and the runbook changed. The runbook's rollout was also corrected: no "later image" is needed, because a `--rotate-config` deploy of the Epic 14 image already has an Epic 14 rollback slot.
- Locally, `deploy/tests/test_release.sh` hit a 15-minute timeout on Windows Git Bash and is left to CI `deploy-shell`. `test_compose_runtime.sh` passed.

- Review patches (triage #2/#3, #6, #7, #8) were applied by the same sonnet subagent:
  - The capacity skip now requires the live case to hold content outside the writer's set (`Harness.refused_by_staged_writer`), and any other refusal still raises `SetupError`.
  - New tests: malformed advertisements pass with a staged writer; `/saved-cases/create/` refuses under both writers.
  - The runbook now notes the schema-2 prerequisite.
- Verification: 946 tests OK (5 skipped) across `api presets reports mawareeth` before the review patches; 387 OK (2 skipped) across the spec's verification set after them.

## Spec Change Log

- 2026-12-10, loop 1 (intent gap found in step-03 verification, before review). **Finding:** later deaths derive new relationship codes, so the staged writer refuses ordinary School later-death saves, and the deploy's `capacity_check` raised `SetupError` (`api/capacity.py:365`). **Amended:** second decision in the frozen block (Ahmad), capacity tasks, Code Map and matrix row. **Avoids:** a first Epic 14 deploy aborted by its own capacity check, and an undocumented user impact. **KEEP:** the content advertisement, baseline fallback, `rollback()` comparison, `ensure_writable` guard (heirs, died_before, deaths[].heirs) and `release.sh` flags.

## Review Triage Log

Review: one combined read-only Codex call (blind-hunter, edge-case-hunter, verification-gap, cross-story-contract), standard tier, on a 38.8 kB diff.

| # | Layer(s) | Finding | Verdict | Evidence | Route |
|---|---|---|---|---|---|
| 1 | blind | Gate checks future writes only; already-persisted extended rows could meet a baseline rollback slot | low | A baseline (#128) rollback slot exists only on the first Epic 14 deploy, when no extended row can yet exist: #128 cannot create one, and the staged writer refuses them. Fix (inventory the store) adds complexity. | reject |
| 2 | blind, edge, contract | Capacity skip accepts any `unsupported_content`, so a baseline workload broken for another reason would be skipped, not failed | medium | `api/capacity.py:364-373` checks only the code and the switch. A deploy gate could hide a broken save path. | patch |
| 3 | edge | A non-JSON 400 makes `response.json()` raise in the capacity skip check | low | `api/capacity.py:365` calls `.json()` unguarded. Fixed in the same lines as #2. | patch (with #2) |
| 4 | blind, edge, contract | An explicit empty `snapshot_relationships: []` is read as the baseline | false | No image can read zero relationship codes. Every image either omits the field (baseline) or lists its full vocabulary (`mawareeth/ops_views.py`). | reject |
| 5 | blind, edge | Content flags without `--rollback-reads` skip the gate | low | Manual invocation only; `release.sh` always passes `--rollback-reads` in normal mode (`deploy/release.sh:595`). The guard adds a branch. | reject |
| 6 | verification-gap, blind | Malformed advertisements are tested only with an extended writer; the baseline fallback is unproven | low | `api/test_release_restore_checks.py:91` (pre-verified gap). Test-only. | patch |
| 7 | verification-gap, blind | `/saved-cases/create/` staged refusal is untested | medium | It shares `_prepare_save` (`api/views.py:714`), but no test sends the staged 400 through that route (pre-verified). | patch |
| 8 | blind | Runbook doesn't say Country pins and answers also need schema 2 | low | `deploy/README.md:19`. Direct one-line correction. | patch |
| 9 | verification-gap, contract | Shell stub never passes a complete release body through extraction and the real parser; a new `release.sh` with an older candidate image would pass flags that image's `release_check` rejects | maybe-false | Whether `release.sh` is ever run with an older candidate than itself (deploying back to a pre-change image) is a host-procedure question. If so, the deploy aborts at `release_check` (medium). Settle by checking how `release.sh` is versioned relative to the candidate image on the host. | defer |
| 10 | verification-gap | Capacity command JSON never asserted with a skipped workload | low | `capacity_check.py:26` dumps the whole evidence dict, so the key cannot be dropped by serialization. | reject |
| 11 | verification-gap (other) | A linked case's pin change now gets 400 before 409 `pin_changed` while staged | low | Country is not selectable in production during the window (no eligible preset), so a pin change cannot occur there. | reject |
| 12 | contract | Web `saveCase`/`autosaveCase`/`createSavedCase` map `unsupported_content` to a generic failure and Retry | medium | `web/src/api/saved-cases.ts:44-47, 88-90`. Pre-existing (spec-14-4 deferred #2), now reachable for ordinary later-death cases during the window. | defer |
| 13 | edge | Backfill could rewrite a schema-1 row with extended relatives as schema 2 | low | Backfill runs only under writer 2 on schema-1 rows (`backfill_saved_cases.py:16,36`). Production already writes schema 2, and no schema-1 row can hold the new codes. | reject |
| 14 | contract | No complete release envelope per schema × switch combination goes through shell and gate | low | Each half is tested (`mawareeth/tests.py:359-372`, `deploy/tests/test_release.sh:870`); the field names are shared constants in one module. | reject |

## Design Notes

Advertising the exact vocabulary, rather than a version tag, covers the later presets' additions (Epics 15/17) without another gate change: any code the writer can emit and the target lacks fails the check. "Writer can emit" means the full `RELATIONSHIPS` plus `country_basis`/`answers` when the writer is 2, minus anything a write guard refuses.

## Verification

**Commands:**
- `.venv/Scripts/python.exe manage.py test api.test_release_restore_checks mawareeth api.test_snapshots api.test_country_basis api.test_capacity presets --noinput` -- expected: OK
- `bash deploy/tests/test_release.sh` -- expected: passes (runs in CI `deploy-shell`; locally only if bash tooling allows)
