---
title: 'Keep each heir''s number when another heir of the same relationship is removed'
type: 'bugfix'
created: '2026-11-28'
status: 'done'
baseline_commit: '339126d9896b28e5e369ff6286d583730c174543'
route: 'dispatch'
review_loop_iteration: 1
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Unnamed heirs of one relationship are labelled by their current position (`unnamedOrdinal`), so removing "Wife 1" of three relabels the old "Wife 2" as "Wife 1" and the tree looks as if nothing was removed.

**Approach:** The server gives each heir row, and each died-before person, a `number` when it is created: per layer and relationship, the highest number currently used in that group, plus 1. The number is kept on every read, export, Undo restore and saved case, and sent to the browser. The browser labels unnamed heirs and died-before people by that number everywhere instead of by position.

**Decisions (human):**
- 2026-11-28: Numbers survive saving and reopening a case. They are stored in the saved-case family contract.
- 2026-11-28: A number is shown only when more than one unnamed heir of that relationship is in the layer. When only one remains it shows "Wife", even if its number is 3.
- 2026-11-29: Reuse at the top is accepted. Removing the highest-numbered heir and then adding one gives that number again (Wife 3 removed, then added, is Wife 3). Removing any lower number never renumbers anyone.
- 2026-11-29: Died-before people carry a stored number too, so a group that mixes them with living heirs keeps stable labels, including across save and reopen.
- 2026-11-29: The rollback risk is accepted. Saved cases written with numbers are not readable by the previous release; there is no write gate.

## Boundaries & Constraints

**Always:**
- The contract change is additive (AD-25). It is an **optional** `number` (an integer from 1 to 2^53−1) on each `family.estates[].heirs[]` entry, and on each `family.persons[]` entry whose status is `died_before_or_with` (refused on any other status), inside family contract version 1. There is no version bump, and every existing saved case and fixture still reads.
- In the first layer, living heirs and died-before people of one relationship share one numbering group: unique numbers, and a new number is the highest across both, plus 1.
- Writers emit `number` only when the row has one, so an old snapshot re-encodes byte-for-byte equal. The round-trip checks (`snapshots.py` decode, `case_commands.py` restore, `legacy_cases.py`) still hold for snapshots both with and without numbers.
- Rows and died-before people without a number get numbers 1..n per group, in stored order, the same way every time, when the session reads the case. They are written back on the next save.
- A row keeps its number when it is renamed, re-linked, gets an alias id, or moves to died-before and back. A relationship change takes the next number in the new group.
- In the browser, a missing, duplicate or invalid number in a group falls back to position for that group.
- The server and both contract parsers ship in one commit.

**Never:** No change to calculation, the preview basis, request payloads, or any other contract's version. A named heir still shows its name.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Remove first | 3 unnamed wives (1,2,3); remove 1 | Tree, list and announcements show Wife 2, Wife 3 | N/A |
| Remove to one | 2 unnamed wives; remove 1 | "Wife" | N/A |
| Add after remove | Wives 2,3; add a wife | Wife 4 | N/A |
| Top reuse | Wives 1,2,3; remove 3; add a wife | Wife 3 | N/A |
| Undo | Remove Wife 1, then Undo | Wife 1,2,3 | Restore round-trip passes |
| Save and reopen | Wives 2,3 saved, then reopened | Wife 2, Wife 3 | N/A |
| Old saved case | v1 family without numbers | Opens; backfilled 1..n | Decode check passes |
| Group add | 3 sons at once | Sons 1,2,3 | N/A |
| Later layer | Later death adds 2 daughters | 1,2 within that layer | Row not dropped by the parser |
| Died-before in group | Sons 1,2,3, son 2 marked died-before (unnamed); remove son 1 | Tree shows Son 2 (died before) and Son 3; the same after save and reopen | N/A |
| Died-before and back | Son 2 died-before, then alive again | Son 2 | N/A |
| Add beside died-before | Son 1 alive, son 2 died-before; add a son | Son 3 | N/A |
| Bad number | `number: 0`, `"2"`, or on an alive person, in a contract | Contract rejected | invalid_contract |

</frozen-after-approval>

## Code Map

- `api/anonymous_case.py`:
  - `_add_heir` :980 is the only place rows are created (single add :932; `bulk_add` in `case_commands.py:179`; later-death rows in `mark_deceased` :862/:869). The layer list is `selected[2]` :948.
  - `update_heir` :1134 handles the alias id, and :1139-1145 the died-before move.
  - The allow-lists in `_read_heirs` :213, `_read_died_before` :238 and `_read_deaths` :747-758 get `number`. The backfill and dedupe run per group, where layer 1's group is `heirs` plus `died_before`.
  - `export_snapshot` :1169 emits the number for rows and died-before people when present.
  - `_decorate` :692-702 builds `case['persons']` from the family contract persons, so it includes `number` when set.
- `api/case_commands.py:192` `restore` -- round-trip equality check (Undo).
- `engine/contracts/family.py`:
  - `LayerHeir`, and the heirs check `obj(h, hp, ('person','relationship'))` :146.
  - `Person`, and `_person` :81 `obj(...)`.
  - Both accept an optional `number`: add an optional-keys helper beside `obj` in `values.py` :35, or an optional parameter.
  - Validate with `integer(..., 1)`. Require uniqueness per relationship within each estate's heirs, and across layer 1's heirs plus the died-before persons of the same relationship (a person's relationship is relative to root).
  - `dump_family` emits the number only when set.
- `calc/adapters.py:18-46` `family_from_session` -- copy the number into estate heirs and died-before persons.
- `api/snapshots.py` -- `encode_v2` :89 and `decode` :149 carry the number into and out of rebuilt rows and died-before people.
- `web/src/contracts/family.ts` and `values.ts` -- mirror the parser and the dump exactly.
- `contracts/fixtures/family/` -- add one fixture with numbers on estate heirs and a died-before person. Keep the existing fixtures unchanged, so the "absent" case stays tested. Regenerate `contracts/fixtures.lock.json` with `scripts/contract_fixtures_lock.py`. Do not touch `contracts/manifest.json`.
- `api/legacy_cases.py:51` -- converted rows carry no numbers (the session read backfills them), and the round-trip check must still pass.
- `api/contracts/interview.json:44-52` -- document `number` on heir rows, died-before entries and persons, with the actual reuse rule.
- `web/src/api/case.ts`:
  - the `Heir` type :61, `parseHeirs` :310, and `ROW_KEYS` :324 with the row parse :352;
  - the `Person` type :177 and `parsePersons` :435, which take the person's number.
- `web/src/interview/tree.ts:196-198` -- died-before people take `number` from the person.
- `web/src/interview/answers.ts:226` `unnamedOrdinal` -- the single source of every label (the tree via `heirLabels`, `layers.ts` rowLabels/breadcrumb, `flow.ts:926` announcements).
- Tests that check exact row shapes: `api/tests.py` :714, :838, :3199; `api/test_case_commands.py` :188; `api/test_legacy_cases.py` :59, :83-93; `api/test_snapshots.py`; `api/test_saved_case_upgrade.py`; `mawareeth/release_gates.py:45-50`.

## Tasks & Acceptance

**Execution:**
- [x] `engine/contracts/values.py`, `engine/contracts/family.py`, `web/src/contracts/family.ts`, `web/src/contracts/values.ts` -- the optional, validated `number` on estate heirs and died-before persons.
- [x] `contracts/fixtures/family/*`, `contracts/fixtures.lock.json` -- a numbered fixture and the regenerated lock.
- [x] `calc/adapters.py`, `api/snapshots.py` -- carry the number through save and reopen.
- [x] `api/anonymous_case.py`, `api/case_commands.py` -- assign, keep, backfill, export, persons.
- [x] `api/legacy_cases.py`, `api/contracts/interview.json` -- keep the round-trip check passing; document the field.
- [x] `web/src/api/case.ts`, `web/src/interview/answers.ts`, `web/src/interview/tree.ts` -- parse and label.
- [x] tests -- update the shape tests. Add API and engine-contract tests for every row of the matrix. Add web tests for the `unnamedOrdinal` fallback, for later-layer rows and persons with `number` being kept by the parsers, and for tree labels after a removal, both with and without a died-before person. For an existing snapshot fixture, assert numbers are 1..n per group after a read; do not only strip them.

**Acceptance Criteria:**
- Given three unnamed wives, when Wife 1 is removed, then the tree, the heir list and the announcement name the others Wife 2 and Wife 3.
- Given a case saved with Wife 2, Wife 3 and an unnamed died-before Wife 4, when it is reopened, then all three keep their numbers.

## Implementation Notes

## Spec Change Log

- **Loop 1 (2026-11-29).**
  - **Triggered by:** review findings 1-3 (top reuse, died-before people without a number, rollback). The human decided them; see the Decisions list.
  - **Amended:** the frozen intent, with human sign-off: the approach, decisions, Always rules and matrix rows for top reuse and died-before people. Code Map: persons in the contract, adapters, `_decorate`, web `parsePersons`, `tree.ts`. Tasks: died-before tests, and a fixture backfill assertion. Also review patches 4 (one number bound, the contract's safe-integer range, shared by session and parsers) and 5 (assert 1..n on a fixture instead of only stripping numbers).
  - **Known-bad state avoided:** a group with an unnamed died-before member fell back to position, so the original bug survived; died-before numbers were lost on save and reopen; the docs claimed "never reused"; the session's 1e6 cap disagreed with the contract parsers, so a case could fail to reopen.
  - **KEEP from attempt 1** (`spec-fix-stable-heir-numbering-attempt-1.patch` in this folder; reuse its code where it still fits):
    - the `backfill` flag on `read_snapshot`/`decode`, with the round-trip checks reading `backfill=False`;
    - `export_snapshot`/`dump_family` emitting `number` only when set;
    - the `ROW_KEYS` and `parseHeirs` changes in `case.ts`;
    - `unnamedOrdinal`'s group-valid-else-position rule;
    - the `test_heir_numbers.py` structure;
    - the `numbered-heirs.json` fixture approach, regenerated through the lock script.

## Review Triage Log

Review pass 1. The combined four-layer review ran on a sonnet subagent: no codex/gemini/hermes/qwen agent type exists in this session, so the routing fallback chain fell through to sonnet.

| # | Finding | Verdict | Evidence | Route |
|---|---------|---------|----------|-------|
| 1 | Removing the highest-numbered heir, then adding, reuses its number (blind, edge, gap) | medium | `_next_number` takes the max over current rows; remove Wife 3 of 3, add, and you get Wife 3. Contradicts "never reused" in the frozen intent, `interview.json` and `case.ts` | intent_gap → human accepted reuse (loop 1) |
| 2 | Died-before people carry no number in the tree or the v2 contract, so a group with an unnamed died-before member falls back to position and the original bug returns (blind, edge, gap, contract) | medium | `tree.ts:200` pushes `kase.persons` without a number; `calc/adapters.py:44` persons have no number; `_fill_numbers` skips `died_before`; `update_heir` drops the number when a was_before row changes relationship | intent_gap → human chose to store it (loop 1, code reverted) |
| 3 | Rolling back to the previous release makes v2 saved cases written with `number` unreadable (contract) | medium | Old `parse_family` used `obj(h, ('person','relationship'))` exact keys, so a numbered heir is an unknown key and the case fails to open. Session v1 rows are safe (old reader allow-lists them) | intent_gap → human accepted the risk (loop 1) |
| 4 | `MAX_NUMBER` 1e6 cap in the session but not in the contracts, so the decode round trip refuses a case with a larger number (blind, edge, gap, contract) | low | Only reachable with tampered stored data (MAX_HEIRS=50), but the fix is a direct correction | patch → folded into the loop-1 spec |
| 5 | Snapshot fixture tests strip numbers, so backfill on those paths is unverified (gap, contract) | low | `unnumbered()`/`normalized()` in `test_snapshots.py`; positive coverage only in `test_heir_numbers.py` | patch → folded into the loop-1 spec |
| 6 | `update_heir` bare `next(... row in e[2])` can raise StopIteration (blind, edge) | false | Reached only when `not was_before`, so the row was found in a layer list; ids are unique, so equality matches only itself | reject |
| 7 | `normalized_on_read` warning silenced for repaired numbers (blind, edge) | low | Real but log-only; the fix adds comparison logic | reject (low, adds complexity) |
| 8 | `obj_optional` duplicates `obj`; the TS side differs in shape (blind) | low | Cosmetic, no named caller harm | reject |
| 9 | Numbered envelopes not asserted through the saved-open/share/received views (contract) | low | Decode-level reopen test exists (`test_a_saved_case_reopens_with_its_numbers`) | reject (covered at decode) |

Review pass 2 (loop 1 code; same combined sonnet fallback).

| # | Finding | Verdict | Evidence | Route |
|---|---------|---------|----------|-------|
| 10 | List rows, breadcrumb and announcements number from living heirs only; the tree adds died-before people, so sons 2 (died-before) and 3 read "Son 3" in the tree but "Son" in the list and toast (edge, gap, contract) | medium | `layers.ts:103,134` `heirLabels(layer.heirs)`; `flow.ts:933` `layerHeirs` returns `layer.heirs`; `tree.ts` adds persons with `number` | patch |
| 11 | `interview.json` documents `number` on heir rows only, not on `died_before` entries or `persons` (blind) | low | Code Map asked for all three; direct doc correction | patch |
| 12 | `update_heir` paths untested: died-before relationship change, later-layer relationship change (gap) | low | No test in `test_heir_numbers.py` covers them; code reads correct (group recomputed after `row.update`, `skip=row`) | patch (tests) |
| 13 | No numbered v2 snapshot goes through saved open, share view or received view; exported numbers never asserted exactly (gap, contract) | low | `test_snapshots.py` paths use unnumbered fixtures and `unnumbered()`; positive coverage at decode level only | patch (tests) |
| 14 | Legacy conversion tests pin numbers weakly (`>= 1`) (blind, gap) | low | `test_legacy_cases.py:90-93` | patch (tests) |
| 15 | Removing the top number then adding reuses it (blind, edge) | carried | Same as #1; human accepted reuse | reject (decided) |
| 16 | `normalized_on_read` silenced for repaired numbers (blind, edge, gap) | carried | Same as #7 | reject |
| 17 | `update_heir` bare `next(... row in e[2])` StopIteration (blind, edge) | carried | Same as #6 | reject |
| 18 | `obj_optional`/TS `obj`/`parsePersons` exact-key variants (blind) | carried | Same as #8 | reject |
| 19 | Backfill can exceed MAX_SAFE when a stored number is MAX_SAFE (edge) | low | Needs a tampered stored number at 2^53-1 with MAX_HEIRS=50; the next contract parse refuses it loudly; the guard adds a branch | reject (unlikely, adds complexity) |
| 20 | Contract accepts a number on a died-before person with null relationship (blind, edge) | low | Session died-before rows always carry a relationship; the number is harmless (no group) | reject (unreachable from the app) |
| 21 | `_fill_numbers` KeyError on a died-before row missing `relationship` in `decode` (edge) | false | Rows come from `read_snapshot`, whose `_read_died_before` only keeps entries with a valid relationship | reject |
| 22 | `unnamedOrdinal` ignores a named heir sharing a number (edge) | false | Server numbers are unique per group including named rows; a rename keeps the unique number | reject |
| 23 | `decode` calls private `_fill_numbers` and decorates out of order (blind) | low | Cosmetic, no caller diverges | reject |
| 24 | Long lines, no preview-envelope test with numbers (blind, contract) | low | Lint/format passes; `preview.py:70-75` allow-lists basis fields | reject |

## Verification

**Commands:**
- `DATABASE_NAME=<unused name> uv run python manage.py test --noinput --exclude-tag slow` (serial; the parallel runner fails on Windows) -- expected: all pass
- `uv run python -m unittest discover engine/tests` -- expected: all pass
- `cd web && npm test` -- expected: all pass
- `cd web && npx tsc --noEmit && npm run lint` -- expected: 0 errors
