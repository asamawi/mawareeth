---
title: 'Cite the distant-kin article for relatives nearer heirs exclude, with a corrected Saudi version'
type: 'bugfix'
created: '2026-12-24'
status: 'done'
baseline_commit: '0e5b6d69ac6ff94eb56875dac962ef567f55015d'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/presets/README.md'
  - '{project-root}/_bmad-output/implementation-artifacts/sa-go-live-review-sheet.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Under a Country law, a distant relative excluded by nearer heirs shows "Default School for gaps" as the source, although the law's own article decides it. Saudi Arabia's file cites only art. 235 (how distant kin share); art. 234 says when they inherit and art. 236 which of them excludes another.

**Approach:** Cite the country's `distant_kin` source for these relatives in every country. Add a new Saudi version with identical rules that cites arts. 234-236, left unregistered until the owner approves its launch.

## Boundaries & Constraints

**Always:** Shares, blocking, refusals and proof codes stay the same. The new Saudi file differs from `2022-06-17` only in its version date, comments and the `distant_kin` article. Its checklist carries over the owner's checks of 2026-12-23 (item on arts. 233-236 included) and has `registered = false`.

**Decision (owner, 2026-12-24):** the new Saudi version is dated 2025-02-21, the day the law's 2025 regulations were published. Its header says the rules have applied since 2022-06-17 and that the regulations change no share.

**Never:** Edit any existing version file. Unregister `2022-06-17`. Register the new version. Push. Stage or alter the uncommitted Egypt registration edits. Override a citation in code for one country.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Excluded by nearer heirs | EG or JO, son + daughter's son | The daughter's son cites art. 31 (EG) or arts. 301-310 (JO); no gap source | N/A |
| Excluded by a spouse | JO, wife + daughter's son | The daughter's son cites arts. 301-310 | N/A |
| Live Saudi version | SA 2022-06-17, son + daughter's son | Cites art. 235 | N/A |
| New Saudi version | Same family | Cites arts. 234-236 | N/A |
| Never an heir | MA, son + daughter's son | Art. 349, unchanged | N/A |
| Default School rests the rule | LB (`gap_school`) | The Hanafi gap source, now keyed `distant_kin` | N/A |
| No citation | Used `distant_kin`, no citation | No answer shown | `citation_missing` |

</frozen-after-approval>

## Code Map

- `presentation/citations.py` `used_keys` -- the `blocked_by in (...)` test; add `'heirs'`. `engine/single.py` `distant_relative` is the only place that sets it, so no ordinary heir is affected.
- `presentation/tests/test_citations.py` `UsedKeysTests.test_the_mapping` -- the mapping table.
- `presets/sa/2022-06-17.toml`, `.checklist.toml` -- copy from; do not edit.
- `presets/test_saudi.py` -- `VERSION_PATH` stays on the live version; `test_the_superseded_version_...` is the pattern for comparing versions; `CitationTests` for sources.
- `presets/test_{egypt,jordan,morocco,lebanon}.py` -- `CitationTests.sources` helpers.
- `web` renders the served sources; no change expected.

## Tasks & Acceptance

**Execution:**
- [x] `presentation/citations.py`, `presentation/tests/test_citations.py` -- map `heirs` to `distant_kin`, with a mapping row and the missing-citation case.
- [x] `presets/sa/2025-02-21.toml`, `.checklist.toml` -- the new version, a header saying why it exists and that the rules have applied since 2022-06-17.
- [x] `presets/test_saudi.py` -- both versions' source lines; same rules, settings and other citations; unregistered; eligible in a temporary registry when registered, where new cases get it and a case pinned to `2022-06-17` still resolves.
- [x] `presets/test_{egypt,jordan,morocco,lebanon}.py` -- the matrix rows in ar, en and fr.
- [x] `presets/README.md`, `deferred-work.md` -- Saudi paragraph; close the source-line entry.

**Acceptance Criteria:**
- Given the production registry, when it is listed, then Saudi Arabia is still `2022-06-17` and there are no problems.
- Given any existing family, when it is calculated before and after, then shares and proof codes are identical.

## Implementation Notes

- After the review fixes: `presentation presets` passes (510 tests) and the immutability check exits 0. The full non-slow suite passed on this change merged with Egypt (#148) and Jordan (2288 tests, 20 skipped) before three tests were added.

## Spec Change Log

## Review Triage Log

| Layer | Finding | Verdict | Evidence and route |
|---|---|---|---|
| blind-hunter | Live Saudi version cites art. 235 until the new one is registered | false | Real but intended: the frozen matrix requires it, and the owner accepted it on 2026-12-24. Release both together. |
| blind-hunter | Citation tests use the live rule set with substituted citations | medium | Same cause as the first verification gap. Patch. |
| blind-hunter | New citation cases omit `nearer_distant_kin` | low | One extra family covers art. 236. Patch. |
| blind-hunter | Header assertions depend on exact wording | low | Rejected: nobody meets this in use. |
| blind-hunter | Registration simulation depends on TOML spacing | low | Rejected: it fails loudly, and the count check is deliberate. |
| blind-hunter | Morocco case does not check the rule key | false | `presets/test_morocco.py` already asserts `['distant_kin']` for `not_an_heir`. |
| verification-gap | Preview not tested for the pinned Saudi version's citations | medium | Patch. |
| verification-gap | No successful full presentation of an excluded relative | medium | Patch. |

The edge-case and cross-story layers reported nothing.

## Design Notes

A case saved under `2022-06-17` keeps that version, so it cites art. 235 until its owner recalculates; the app already offers that when a newer version is registered. Releasing the fix and the registration together keeps new cases from ever showing art. 235 on this line.

## Verification

**Commands:** set `DATABASE_URL=postgres://postgres@127.0.0.1:5441/mydb_impl` (a temporary server, already running) and `PYTHONUTF8=1`. While building, run only `presentation presets`; the parent runs the full suite.
- `.venv/Scripts/python.exe -X utf8 manage.py test --parallel 4 --exclude-tag slow --noinput` -- expected: OK
- `.venv/Scripts/python.exe scripts/check_preset_immutability.py origin/development` -- expected: exit 0
