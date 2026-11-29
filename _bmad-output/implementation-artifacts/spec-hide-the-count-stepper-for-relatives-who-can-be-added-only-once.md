---
title: 'Hide the count stepper for relatives who can be added only once'
type: 'feature'
created: '2026-11-29'
status: 'done'
baseline_commit: 'ce975fdcac00d7c94906739182dbb6c778bc77c9'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/web/AGENTS.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The Add relatives panel shows a count stepper (minus, count, plus) beside every relationship, including father, mother and husband, which a family can hold only once. Story 9.5 chose this to keep repeat rules out of the browser (AD-16): the stepper let a user pick "2 fathers" and then the server refused it. The owner wants no stepper where only one more can be added.

**Approach:** The engine reports how many more of each count-limited relationship the family can take. The server sends that as a new `room` map inside `heir_options`. The panel hides the stepper when `room` is 1 and otherwise caps it at `room`. The browser still holds no kinship table of its own.

## Boundaries & Constraints

**Always:**
- **Engine** (`engine/kinship.py`): a new pure `room(relationship, counts)` returns how many more of that relationship the family can hold, or `None` when kinship sets no count limit:
  - for each `SECOND_OF` relationship (father, mother, husband, grandfather, paternal and maternal grandmother): `max(0, 1 − count)`;
  - for wife: `max(0, MAX_WIVES − count)`;
  - for everything else: `None`.
- **Server** (`api/anonymous_case.py` `heir_options`): adds `'room': {relationship: n}` for every relationship whose `room` is not `None`, that is not in `invalid`, and has n ≥ 1. The empty-deceased early return gives `room: {}`. `edit_options` shares the function and so gets the key too; that is acceptable.
- **Contract**: describe `room` in `api/contracts/interview.json` and add it to every family in `api/contracts/heir-options-fixtures.json`, so the Python and web fixture tests keep comparing the full value.
- **Web client** (`web/src/api/case.ts`): `HeirOptions` gets `room: Partial<Record<RelationshipId, number>>`, and `noHeirOptions()` returns `room: {}`. `parseHeirOptions` reads `room` leniently: a missing key, or a `room` that is not a plain object, gives `{}` (an older server). Inside an object, keep only entries with a known relationship id and an integer ≥ 1, and drop the rest. The parser's existing strict checks on `blocked` and `invalid` stay as they are.
- **Panel** (`relatives.ts`, `add-relatives.tsx`): each `AddEntry` carries `room?: number`, taken from `heir_options.room`. That covers the spouse, parents and children entries too: the root placement is the active estate's first-layer family, and `heir_options` describes the same family.
  - When `room === 1`: no stepper is rendered, and the Add button has no `aria-describedby`. A press calls `onAdd(id, 1)`, which is today's single add.
  - Otherwise the stepper's maximum is `max(1, min(remaining, room ?? remaining))`, and every other 9.5 stepper rule is unchanged.
- The Add button, its label, drag, focus, outcomes and announcements are unchanged.

**Never:**
- Hard-code relationship ids or numbers in web code.
- Change the bulk-add command, snapshot writers or placement entries. `parsePlacement` uses an exact-key check, so a new placement key would break deployed clients.
- Change server refusals: the server stays the authority.
- Add or change translations.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Empty family, male deceased | no heirs | father, mother, grandfather, grandmothers: Add button only, no stepper; wife stepper max 4; son stepper max 50 | — |
| Two wives | 2 wives | wife stepper max 2 | — |
| Three wives | 3 wives | wife has no stepper | — |
| Four wives | 4 wives | wife not offered (already `invalid` `fifth_wife`) | — |
| Father present | father in family | no father button (placement already leaves it out) | — |
| Older server | `heir_options` without `room` | every entry shows the stepper as today | parsed as `room: {}` |
| Malformed room | `room: {father: "x", son: 2}` | `{son: 2}` kept; father shows a stepper | entry dropped |
| Capacity tighter | 48 heirs, `room` wife 3 | wife max 2 | — |

</frozen-after-approval>

## Code Map

- `engine/kinship.py:5-61` -- `SECOND_OF`, `MAX_WIVES`, `kinship_code`. Add `room` next to `kinship_code`. Tests go in `engine/tests/test_queries.py` or a sibling unittest file.
- `api/heir_rules.py:2-8` -- re-exports engine kinship helpers. Re-export `room` here and call it from `heir_options` as the existing `kinship_code` is called.
- `api/anonymous_case.py:324-349` `heir_options` -- add `room`. Python tests in `api/tests.py` compare `heir_options` exactly in places; add `room` to those expectations. Fixtures are loaded at `api/tests.py:2008`.
- `api/contracts/interview.json` -- the heir_options/edit_options description (around line 51). `api/contracts/heir-options-fixtures.json` -- add `room` to each family.
- `web/src/api/case.ts:98-121` (`HeirOptions`, `noHeirOptions`), `:396-409` (`parseHeirOptions`). Tests: `case.test.ts`, and the fixture test at `web/src/interview/answers.test.ts:471`.
- `web/src/interview/relatives.ts` -- `AddEntry`, `addGroups`. Set `room` from `options.room` in both `fromOptions` and `fromPlacement`. Test: the existing relatives test file.
- `web/src/app/[locale]/interview/add-relatives.tsx:141-186` -- per-entry `maximum` and conditional stepper. Test: `add-relatives.test.tsx`.
- `web/e2e/api.ts`, `web/e2e/family.ts`, `web/e2e/fixtures/*.json` -- mocked `heir_options`. Add `room` where a test needs it. `web/e2e/interview.spec.ts`: the 9.5 "refused pair of fathers" e2e uses the father stepper. Retarget it to a relationship that still has a stepper but is refused by the server, or replace it with a check that father has no stepper and that a bulk refusal still shows the alert (for example a mocked `over_capacity` for daughters).

## Tasks & Acceptance

**Execution:**
- [x] `engine/kinship.py` (+ unittest) -- `room()`.
- [x] `api/heir_rules.py`, `api/anonymous_case.py` (+ `api/tests.py`) -- `room` in `heir_options`.
- [x] `api/contracts/interview.json`, `api/contracts/heir-options-fixtures.json` -- document `room` and add it to the fixtures.
- [x] `web/src/api/case.ts` (+ test) -- type, default and lenient parse.
- [x] `web/src/interview/relatives.ts` (+ test) -- `room` on entries.
- [x] `web/src/app/[locale]/interview/add-relatives.tsx` (+ test) -- hide or cap the stepper.
- [x] `web/e2e/*` -- mocks updated; an e2e asserting there is no father stepper while daughter has one; the refused-fathers e2e updated as noted.

**Acceptance Criteria:**
- Given an entry with `room` 1, when the panel renders, then it has no minus, plus or count output, and Add sends one single add.
- Given an entry with `room` n ≥ 2, when plus is pressed repeatedly, then the count stops at `min(n, remaining)` and plus becomes `aria-disabled`.
- Given the web unit tests, lint, typecheck, build, the interview and accessibility e2e specs, and the api and engine Python tests, when run, then they pass.

## Implementation Notes

- Implemented by a sonnet subagent. Five files (`api/anonymous_case.py`, `api/contracts/interview.json`, `api/heir_rules.py`, `engine/kinship.py`, `web/src/interview/tree.ts`) came back with CRLF line endings; the parent converted them back to LF.
- The refused-fathers e2e became a refused bulk add of daughters (`over_capacity`). Its `caseGets` reread assertion was dropped, because only relationship and gender refusals reread the case.

## Spec Change Log

## Review Triage Log

### 2026-11-29 — Review pass (codex, gemini, hermes and qwen agents are not installed in this session, so all four layers ran as one combined read-only call on a sonnet subagent, the routing fallback)
- verdicts: 19 findings — high 0, medium 0, low 15, false 4, maybe-false 0
- findings:
  - `[low]` `[patch]` (blind) three test files lost their final newline — restored.
  - `[low]` `[patch]` (blind) the `parseHeirOptions` doc comment still says the whole value is strict — reworded: `blocked`/`invalid` strict, `room` lenient.
  - `[low]` `[patch]` (blind) the contract text "absent means no kinship limit" also covers full and invalid relationships — reworded.
  - `[low]` `[patch]` (blind, verification-gap, contract) no server-level test covers a wife room of 1–3 or father dropping out of `room` — an `api/tests.py` test added.
  - `[low]` `[reject]` (blind, edge-case) `parseRoom` keeps a room for an unlimited or invalid relationship (`son: 2`) — the server never sends that, and the browser must not hold its own table of limited relationships (AD-16).
  - `[low]` `[reject]` (edge-case) `fromPlacement` attaches a room to an entry listed in `invalid` — placement already leaves out impossible candidates, and the server never sends both.
  - `[low]` `[reject]` (blind, edge-case) with `remaining` 1 and no room the stepper still shows with both buttons disabled — this is the 9.5 behaviour and is about capacity, not this change.
  - `[low]` `[reject]` (blind) the `heir_options` comprehension is hard to read, and its `n >= 1` filter repeats the clamp — cosmetic only.
  - `[low]` `[reject]` (blind) `{blocked, invalid, room}` literals are repeated where `noHeirOptions()` could be used — mostly test fixtures; no caller diverges.
  - `[false]` `[reject]` (blind, edge-case, verification-gap) the rewritten e2e dropped the `caseGets` reread assertion — an `over_capacity` refusal does not reread (only relationship and gender refusals do), so asserting it would be wrong.
  - `[low]` `[reject]` (edge-case) the bulk `second_father` alert mapping lost its e2e — still covered by the `case.test.ts` lowest-index mapping test from 9.5. The engine no longer offers a father stepper, so the e2e path is unreachable.
  - `[low]` `[reject]` (blind) no new visual, RTL or axe check covers rows without a stepper — the accessibility e2e still runs over the panel and passes. The stepperless row is just the existing Add button.
  - `[false]` `[reject]` (edge-case) `edit_options` carries an unused `room` — the spec allows this.
  - `[false]` `[reject]` (edge-case, contract) e2e stubs in `accessibility.spec.ts` and `cases.spec.ts` omit `room` — the parser is lenient by design (older server); they read as `{}`.
  - `[low]` `[reject]` (verification-gap, contract) no test sends a non-empty `room` through a later estate or `edit_options` — `room` travels in the same `heir_options` object as `blocked`, so a regression there would break the existing blocked/invalid plumbing too.
  - `[low]` `[reject]` (verification-gap) older stepper tests mount with `room: {}` — that is the older-server state, which is still supported; explicit-room tests cover the new path.
  - `[low]` `[reject]` (contract) `fetchCase` whole-body tests use `room: {}` only — `parseHeirOptions` is tested directly with non-empty room and from the fixtures.
  - `[false]` `[reject]` (contract) share, received and invite envelopes carry only `room: {}` — read-only views that do not render the panel.

## Design Notes

This supersedes the 9.5 rule "no hiding the stepper for father or husband". AD-16 is still met: the browser reads `room` from the engine and holds no relationship table. `room` goes in `heir_options`, not in placement entries, because `heir_options` already covers every relationship and its parser accepts new keys.

## Verification

**Commands:**
- `uv run python -m unittest discover -s engine/tests -t .` -- expected: pass.
- `uv run python manage.py test api --noinput` -- expected: pass.
- `cd web && npm test && npm run lint && npm run typecheck` -- expected: pass; 0 lint errors, at most 12 warnings.
- `cd web && npm run build && npx playwright test e2e/interview.spec.ts e2e/accessibility.spec.ts` -- expected: pass.
