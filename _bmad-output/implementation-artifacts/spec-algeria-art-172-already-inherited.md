---
title: 'Algeria step 3: ask whether a dead child''s own children already inherited the parent''s share (art. 172)'
type: 'feature'
created: '2026-12-25'
status: 'done'
baseline_commit: 'a09b850b6ff21c81053b8f28340efc1fe732c942'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/presets/README.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Under Algeria's art. 172, grandchildren get no tanzil (Obligatory bequest) if they already inherited from their own dead parent at least what that parent would have received from the grandparent. The app never asks, so it can give them a share that isn't owed.

**Approach:** Add an optional bequest rule that a Country version can switch on. For each dead child whose descendants would take, the app then asks whether they already inherited that much from that child. Yes means no tanzil for that branch; no means the full tanzil (`dz-go-live-review-sheet.md` item 16, owner's decision of 2026-12-24).

## Boundaries & Constraints

**Always:**
- One question per dead child of the deceased (a branch root), about all of that child's descendants together. It is asked only when somebody in the branch would otherwise take.
- Until every such question is answered, no shares are shown (`facts_required`). There is no top-up for "less".
- The question shows the share to compare with, as a fraction of the estate (owner's decision, 2026-12-25): what the dead child would have received if alive, before the one-third limit.
- An excluded branch does not count when another branch is sized (owner's decision, 2026-12-25), as for a dead child with no children. The shares shown follow the same rule, so excluding one branch can raise the share shown for another.
- An excluded branch is asked for no gifts or wills and for no other child question. Amounts already entered for it are kept but not used.
- The result names the excluded descendants, says why, and cites the rule's own article.
- The rule is optional: a version without it behaves, and is served, exactly as today. When it is set, the gate requires a statute citation and an owner's check, as for every bequest rule.
- All 8 languages; new wording is marked for review.

**Never:** Edit a preset version file or checklist, or register Algeria (step 4 sets the rule). Compare amounts or ask for the inheritance's value. Calculate tanzil in a later estate (still refused). Change any result of Egypt, Morocco or Jordan. Push.

## I/O & Edge-Case Matrix

Algeria's rules with the new rule on. S = living son, D = dead son, G = D's son.

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Unanswered | 3 S, D with G | The question about D | `facts_required`, no shares |
| Less or nothing | The same, "no" | 1/4 each, G by tanzil | N/A |
| At least the share | The same, "yes" | S 1/3 each, G 0, reason shown with its article | N/A |
| Share shown | 3 S, D with G | The question names 1/4 | N/A |
| Above the limit | 1 S, D with G | The question names 1/2; "no" gives G 1/3 | N/A |
| Two branches | 2 S, two D each with a son; one "yes", one "no" | 1/3 each for both S and the other grandson; the other question names 1/3, not 1/4 | N/A |
| All excluded | The same, both "yes" | S 1/2 each | N/A |
| Gift entered first | Gift to G stored, then "yes" | As above; the gift is not used. "No" again uses it | N/A |
| Nobody would take | G is an heir, or D left no children | Not asked | N/A |
| Deeper line | D's son is dead too and left a son | One question, about D | N/A |
| Dead daughter | Dead daughter with a son | Asked in the same way | N/A |
| Rule off | Egypt, Morocco, Jordan | Not asked; same results | N/A |

</frozen-after-approval>

## Code Map

- `engine/rule_set.py` -- `BEQUEST_SCHEMA` is all-or-none, and published files must stay valid: add the key `bequest_excluded_if_inherited = "at_least_share"` as optional, in `ALL_RULE_SCHEMA`. `RuleSet.bequest` gives None when it is absent.
- `engine/contracts/codes.py` `FACT_QUESTIONS`, `engine/facts.py` `CHILD_QUESTIONS` -- add `child_already_inherited`, last. No answer refuses, so it has no `ANSWER_REFUSALS` entry.
- `engine/bequest.py` -- `_discover` grows the branches; `_open_branches`, `child_facts` (returns early unless `two_phase`), `offset_facts` and `apply` all use them. Remove a "yes" branch in one shared place, before child facts, offsets and sizing, and record its leaves in `excluded` with the reason `inherited`. `apply` already handles "no branches left".
- `api/preview.py` `country_facts` -- this question alone also carries `share` `{numerator, denominator}` (`dump_fraction`), as `died_before_law` carries `date`. Take it from the engine: the `hypothetical` of `_compute`, solved with this root and every other root not answered "yes".
- `api/preview.py` `asked_offsets` -- filters stored offsets to those asked, so an excluded branch's amounts drop out. `_clean_answers` and `_answer_orders` in `api/anonymous_case.py` need no change.
- `presets/registry.py` `citation_problems`, `_gate_failures` -- both loop over `BEQUEST_SCHEMA`; include the optional key.
- `presentation/bequest.py` `STEP_RULE`, `build` -- a new step `already_inherited` beside `excluded_heirs`; also `BEQUEST_STEPS` in `engine/contracts/presented.py` and `web/src/contracts/presented.ts`.
- `contracts/codes.json`, `web/src/contracts/codes.ts` -- generated vocabularies. `web/src/api/case.ts` `FactQuestion`, `CountryFact`, `parseCountryFacts` (strict: `share` on this question only). `country-facts.tsx` `legendText` fills `{name}` and `{share}`; the fraction stays left-to-right in Arabic and Urdu.
- `web/src/i18n/messages.ts` `countryFacts.legends`, `i18n/terms/*.json`, `i18n/tests.py`, `web/src/i18n/validate.ts` and its test, fixtures `qaa`/`qab`, `npm run i18n:write`.
- `api/capacity.py` `build_country` -- answers False, so the branch is still calculated: no change.

## Tasks & Acceptance

**Execution:**
- [x] `engine/` files above -- the rule, the question and the exclusion.
- [x] `presets/registry.py` -- citation and gate.
- [x] `presentation/bequest.py`, both contracts -- the step and its source.
- [x] `web/src`, `i18n/` -- the question and the step text in 8 languages.
- [x] `engine/tests/`, `presets/test_algeria.py`, `presets/tests.py`, `api/` and `web` tests -- every matrix row, on a temporary copy of the Algeria file with the rule set and cited to art. 172.
- [x] `presets/README.md`, `deferred-work.md` -- describe the rule; mark Algeria step 3 resolved; tell step 4 to set the rule and cite art. 172.

**Acceptance Criteria:**
- Given any existing preset file, when it is loaded and calculated, then its questions, shares and served answer are unchanged.
- Given an answer of "yes", when the visitor changes it to "no", then the full tanzil returns with the amounts entered before.

## Implementation Notes

- Every GitHub check of #153 passed on 2026-12-25, including both slow test groups. The full fast suite and the web checks also passed locally.

## Spec Change Log

## Review Triage Log

One combined read-only Codex pass (deep) covered all four layers. Reports of the same defect share a row.

| Layer | Finding | Verdict | Evidence and route |
|---|---|---|---|
| all | A "yes" stays after another answer, an heir or the estate amount changes the share it was compared with | false | Intended: the owner approved that the answer stays and the new share shows beside it (Design Notes). |
| blind-hunter, edge-case | A question can be answered while the refreshed share is still loading | low | Rejected: a brief window shared by every question; the new share then shows beside the answer. |
| blind-hunter, edge-case | The API stores the answer under a law that does not ask it | low | Rejected: the page never sends it, and every other question except the date works the same way. |
| blind-hunter, cross-story | An older release cannot read a saved case with the new answer; an open old page rejects the new fact | medium | Known. No version file asks the question yet; step 4 carries the rollback warning. |
| blind-hunter | Two unnamed dead sons are both labelled "Son" | medium | Existing: `bequestLabels` numbers nobody without a row, and Morocco and Jordan are affected. Deferred, before Algeria launches. |
| blind-hunter, edge-case, verification-gap | Under `two_phase`, a family that cannot be placed hides the question | low | Rejected: no country combines the two rules, and the family is refused, not miscalculated. |
| blind-hunter, edge-case, verification-gap | The engine refuses a Family that holds offsets of an excluded branch | false | The existing contract: callers pass only asked offsets, and the preview does. Codex traced every served path and found no failure. |
| blind-hunter | The capacity harness could time a refusal | false | It answers false and stores zero amounts. |
| blind-hunter, edge-case, cross-story | The result says no gifts are recorded while one is stored for an excluded branch | medium | `offset_none` in `presentation/bequest.py`. Patch. |
| blind-hunter | A stored gift that is no longer asked can block a currency change | low | Rejected: existing for any unasked amount, and rare. |
| blind-hunter, verification-gap | The bequest prompt can offer a law that would pay only a voluntary bequest | medium | Existing in `engine/queries.py` `_qualifies`. Deferred. |
| blind-hunter | The engine proof list omits the new rule | false | That list is fixed and omits `bequest_excluded_if_heir` too; the shown step cites its own article. |
| blind-hunter | One identical solve per dead child | low | Rejected: no budget problem shown. |
| edge-case, cross-story | The web parser accepts duplicate questions or an odd person id | low | Rejected: only a faulty server could send them, and the other questions are read the same way. |
| triage | Two Turkish sentences are ungrammatical | low | Found while reading the diff. Patch. |
| verification-gap | The gift test would miss a wrong amount or person | medium | Patch. |
| verification-gap | No app test with two dead children, or with a gift in an excluded branch beside another | medium | Patch. |
| verification-gap | No save, share or report test with the rule on | medium | Patch. |
| verification-gap | The bequest prompt is untested with the rule | medium | Patch. |
| verification-gap | The gate refusal of a `gap_school` citation on the new key is untested | low | Patch. |
| verification-gap | A stored answer is not proved harmless under versions without the rule | medium | Patch. |
| verification-gap, cross-story | The web never parses a result with the new step, nor sends the new answer | medium | Patch. The other listed envelope variants combine parts already tested; rejected as low. |

## Design Notes

The answer stays when the family or another answer changes the share shown, as with every other question. The question remains on screen with its answer and the new share, so the visitor can correct it.

A saved case holding the new question can't be read by an older release. That matters only once Algeria is live; step 4 adds the rollback warning.

## Verification

**Commands:**
- `uv run python manage.py test --exclude-tag slow` with PostgreSQL, then both slow groups -- expected: all pass.
- `cd web && npm run i18n && npm run typecheck && npm run lint && npm test` -- expected: all pass.
