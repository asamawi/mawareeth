---
title: 'Algeria step 2: tie the date-of-death answer to the date its question named'
type: 'bugfix'
created: '2026-12-24'
status: 'in-review'
baseline_commit: '68468a02e625cc0f0bf93e350b4a9bb38a59c73a'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/presets/README.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** A country's law can make the app ask "Did the deceased die before {date}?". The case stores only yes or no, so after a switch to a country with another date the old answer is reused: "no" for Algeria (14 June 1984) would wrongly unlock Jordan's shares (2 July 2019). The interview can also keep the old country's question on screen after a switch and save the answer under the new country.

**Approach:** Keep the stored answer only while the law's date stays the same, and make each answer say which date it was about. This lets Algeria and Jordan use different dates (`dz-go-live-review-sheet.md` item 2, owner's decision of 2026-12-24).

## Boundaries & Constraints

**Always:**
- Changing the basis drops the `died_before_law` answer unless the old and new basis are both Country versions with the same `applies_from`. An old version that can no longer be resolved counts as a different date. Every other answer is kept, as today.
- An answer to `died_before_law` carries the `date` its question named. The server stores it only when that equals the pinned version's `applies_from`; otherwise it writes nothing. No other question accepts a `date`.
- The interview keeps earlier questions on screen while loading only when the case still has the same basis.
- A preset that sets `applies_from` must cite it, or the go-live gate refuses it.
- The stored case, saved snapshots, the engine's Family contract and the rollback features keep their shape. Answers and dates are never logged.

**Never:** Store a date of death. Reuse an answer across dates, even where one would imply the other. Edit a preset version file or checklist, or add Algeria's date (step 4). Add the art. 172 question (step 3). Push.

## I/O & Edge-Case Matrix

A and B are Country versions with different dates; A2 has A's date; N is a Country version without one.

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Other date | Answered under A, switch to B | B's question is unanswered; no shares | `facts_required` |
| Same date | Answered under A, switch to A2 | Answer kept | N/A |
| Through another basis | A, then a School, compare or N, then A | Asked again | `facts_required` |
| Other answers | `killing` answered under A, switch to B | `killing` kept | N/A |
| Matching date | Pinned A, answer with A's date | Stored | N/A |
| Wrong or missing date | Pinned B, answer with A's date or none | 400, nothing written | `date: invalid` |
| No dated question | Pinned N, a School or compare | 400, nothing written | `date: invalid` |
| Date on another question | `killing` with a `date` | 400, nothing written | `answer: invalid` |
| Old question on screen | A's question shown, switch to B, preview pending | A's questions disappear at once | N/A |
| Saved case | Saved under A with an answer, reopened | Answer kept | N/A |
| Uncited date | Registered preset, `applies_from` without a citation | Not eligible | Named in the gate's reasons |

</frozen-after-approval>

## Code Map

- `api/anonymous_case.py` `set_basis`, `set_madhab` -- the only two writers of the basis; both end in `_save`. `set_answer` -- validates against `_answer_orders`; follow `set_offset`, which takes a callable for what the pinned version asks. `load_snapshot` restores a saved case with its own pin and must not drop anything. `_clean_answers` stays as it is.
- `presets/registry.py` `resolve` raises `ContractError` when unavailable; the version's date is `item.rule_set.settings.get('applies_from')`. `citation_problems` -- where a missing citation is reported.
- `api/views.py` `_set_answer` -- checks the exact body keys.
- `web/src/api/case.ts` `setAnswer`, `CountryFact.date`; `web/src/interview/flow.ts` `Choice.answer`, `Deps.setAnswer`; `country-facts.tsx` `FactAnswer` and its `onAnswer` call; `results-view.tsx` `answer` passes it through.
- `share-preview.tsx` `lastFacts` / `keptFacts` -- add the basis and compare it; gifts questions share this state, so they follow the same rule.
- `presets/tests.py` `AppliesFromTests` -- the guard this change makes unnecessary.
- `presets/test_jordan.py`, `api/test_country_basis.py` -- helpers that post answers; those posting `died_before_law` need the date.

## Tasks & Acceptance

**Execution:**
- [x] `api/anonymous_case.py`, `api/views.py` -- drop the answer on a date change; require and check `date`.
- [x] `presets/registry.py` -- require the citation.
- [x] `web/src/api/case.ts`, `web/src/interview/flow.ts`, `country-facts.tsx`, `share-preview.tsx` -- send the date; hide questions kept from another basis.
- [x] `api/test_country_basis.py`, `presets/test_jordan.py`, `presets/tests.py` -- every server and gate matrix row, with temporary presets for A, A2, B and N; replace `AppliesFromTests` with the citation test.
- [x] `web` tests beside each changed file -- the request body with and without `date`, and the pending switch.
- [x] `presets/README.md`, `deferred-work.md` -- describe the rule; mark the entry "Before a second preset uses `applies_from`" and Algeria step 2 resolved.

**Acceptance Criteria:**
- Given two countries with different dates, when a visitor switches between them in either direction, then no share appears until the new question is answered.
- Given a case saved before this change, when it is opened, then it reads and re-saves byte for byte as before.

## Implementation Notes

- Jordan was registered on `development` (#151) while this was being built, so it is the first live country to ask this question. Release this change with it: a page opened on an older version gets a 400 when it answers, until it is reloaded. The capacity check of every deploy answers the question with its date.

## Spec Change Log

## Review Triage Log

One combined read-only Codex pass covered all four layers. Reports of the same defect share a row.

| Layer | Finding | Verdict | Evidence and route |
|---|---|---|---|
| blind-hunter, verification-gap, cross-story | The capacity harness answers `died_before_law` without a date | medium | `api/capacity.py` `build_country` gets a 400 for Jordan. Patch. |
| blind-hunter, edge-case, verification-gap | A dated country's shares stay on screen, muted, while another country loads or while offline | medium | `kept` in `share-preview.tsx` checks only the case. Patch for dated countries only; keeping muted shares on other switches is existing, intended behaviour. |
| blind-hunter, edge-case, verification-gap | Kept questions survive a switch made while the case is incomplete | medium | The invalidation sits below the readiness return. Patch. |
| blind-hunter, verification-gap | A kept result can offer the previous country's newer version after a switch | medium | Existing: `offer` in `share-preview.tsx` does not check `sameBasis`. Deferred. |
| blind-hunter, edge-case | The TypeScript answer type allows a missing or extra `date` | low | Rejected: the one control that builds it copies the served date, and the server refuses the rest. |
| edge-case | `set_answer` ignores a date given for another question | low | Rejected: the view, its only caller, already refuses it. |
| blind-hunter, edge-case, verification-gap | No test re-saves a case written before this change | medium | No incompatibility was found. Patch: a literal version 2 snapshot round trip. |
| blind-hunter, verification-gap | Switch tests use one preset ID and only `false` | low | Patch. |
| verification-gap, cross-story | Clearing a dated answer is untested | medium | Patch. |
| verification-gap | The date is not tested through the interview flow | low | Patch: one assertion in `flow.test.ts`. |
| cross-story | The `date: invalid` error is not tested through the web client | low | Rejected: the client treats every 400 alike and reads no field name. |

## Design Notes

Dropping the answer was chosen over storing its date: a stored date would change the saved-case format and what an older release can read after a rollback. A visitor who switches away and back is asked once more. No released country asks this question yet, so no visitor loses an answer.

## Verification

**Commands:**
- `uv run python manage.py test api presets engine --exclude-tag slow` with PostgreSQL -- expected: all pass.
- `cd web && npm run typecheck && npm run lint && npm test` -- expected: all pass.
