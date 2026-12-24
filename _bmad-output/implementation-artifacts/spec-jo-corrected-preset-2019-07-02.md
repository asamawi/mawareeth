---
title: 'Jordan: corrected preset 2019-07-02, with the two 2019 engine rules and the date-of-death question'
type: 'feature'
created: '2026-12-24'
status: 'done'
baseline_commit: '98390b7b6b791fd61b65fe15952561b9c732f59d'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/jo-go-live-review-sheet.md'
  - '{project-root}/presets/README.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** `presets/jo/2019-06-02.toml` was built from the 2010 text, so it gives wrong shares under Law 15 of 2019. The app also never asks whether the death predates the law (art. 327).

**Approach:** Add two generic rule values and a generic date-of-death question, then a new Jordan version, 2019-07-02, that follows every ticked decision in the review sheet. Leave it unregistered.

## Boundaries & Constraints

**Always:**
- The review sheet's ticked decisions are the source for every value, article and check.
- New rule values and the question are generic: no engine branch on `jo`. Results for every other preset and School stay the same.
- A death before the law's date, or an unanswered date question, shows no shares.
- All 8 locales get the new question, refusal and notice, marked `pending` review.

**Never:**
- Don't register Jordan (`registered = false`), push, or deploy.
- Don't edit `presets/jo/2019-06-02.toml` or any other merged version file.
- No separate apostasy, missing-heir or double-relationship questions (accepted for Beta).
- Don't ask for or store an exact date of death: only yes or no.

## I/O & Edge-Case Matrix

All rows use Jordan 2019-07-02, with every other question answered "no".

| Scenario | Family | Expected |
|---|---|---|
| Spouse in the surplus | Wife, daughter | 1/5, 4/5 |
| | Husband, mother | 3/5, 2/5 |
| | Wife, mother, daughter | 3/19, 4/19, 12/19 |
| Spouse ahead of distant kin | Wife, daughter's son | 1, 0 (blocked) |
| Distant kin, equal | Daughter's son, daughter's daughter | 1/2, 1/2 |
| | Paternal aunt, maternal uncle, maternal aunt | 2/3, 1/6, 1/6 |
| | Mother's father, daughter's son | 0, 1 |
| Bequest, method B | Wife, 2 sons, dead son's son | grandson 35/144 |
| | 3 sons, dead son's daughter | granddaughter 1/8 |
| Heir left with nothing | Husband, mother, 2 daughters, dead son's son | 29/156, 29/234, 29/117, 29/117, 7/36 |
| Gift to the dead son | 3 sons, dead son's son | not asked, not deducted: 1/4 each |
| Family B can't place | Mother, son, dead son's son | refused, `bequest_family_unsupported` |
| Death before 2 July 2019 | any, answer "yes" | refused, `death_before_law_unsupported` |
| Question unanswered | any | refused, `facts_required` |
| Later deaths in the case | any | the date question is asked once, for the first estate only |

**Texts (English; other locales match):**
- Question: "Did the deceased die before 2 July 2019?"
- Refusal: "This country's law does not cover a death this early. The law in force on the day of death applies, and Mawareeth does not have it, so no shares are shown."
- Notice: "Personal Status Law 15 of 2019, for Muslim families and deaths on or after 2 July 2019; where it is silent, the court applies the preferred Hanafi opinion."

</frozen-after-approval>

## Code Map

- `engine/rule_set.py` -- `RULE_SCHEMA`, `SETTING_SCHEMA`. New values: `spouse_radd = "included_before_distant_kin"`, `distant_kin = "ranked_classes_equal"`. New optional setting `applies_from`: a valid ISO date string, no default (absent means not asked); `_check` needs a date kind.
- `engine/single.py` -- `DISTANT_METHODS` (22), `distant_relative` (455-486), `distribute_distant_kin` (505), `_share_ranked_classes` (526, weights), radd groups (805-809). `included_before_distant_kin` blocks like `before_distant_kin` and shares radd like `included`.
- `engine/kinship.py` -- `_is_blocked` (231, 235) must mirror `single.py`.
- `engine/facts.py` -- `asked_questions`, `asked_facts`, `ANSWER_REFUSALS`. New question `died_before_law`: asked when `applies_from` is set, person `None` only. "Yes" refuses.
- `engine/contracts/codes.py`, `contracts/codes.json`, `web/src/contracts/codes.ts` -- the three must match (`FACT_QUESTIONS`, `REFUSAL_REASONS`).
- `calc/schools.py` `COUNTRY_REASONS`; `api/contracts/interview.json` `previewReasons`; `api/anonymous_case.py` `_answer_orders` -- restrict the new question to person `None`.
- `api/preview.py` `country_facts`; `web/src/api/case.ts` `parseCountryFacts` (exact keys) -- carry the date as an extra `date` key on this fact only, so the legend isn't tied to Jordan.
- `web/src/app/[locale]/interview/country-facts.tsx` -- fills the legend with the date in the locale's own format.
- `web/src/i18n/messages.ts` -- `legends` and `REASONS`, 8 locales; `i18n/terms/*.json` -- refusal and `preset.jo.notice`. Run `npm run i18n:write` for `catalog.generated.ts` and the fixtures.
- `api/capacity.py` 212 -- already answers `False` to each question: no change expected.
- `presets/ma/2021-07-29.*`, `presets/eg/2017-12-31.checklist.toml` -- patterns for the new files. Egypt shows checks recorded with `registered = false`.
- `presets/test_jordan.py` -- expects the 2010 shares. `engine/tests/test_jordan_uae_algeria_rules.py` -- `VALUE_MATRIX` mirrors the README.
- Commit `55fd4c70` touched every layer for Morocco's questions: use it as the checklist, including the two `epic-12-*` review files.

## Tasks & Acceptance

**Execution:**
- [x] `engine/rule_set.py`, `single.py`, `kinship.py` -- add the two rule values -- arts. 312 and 310
- [x] `engine/facts.py`, the code vocabularies, `calc/schools.py` -- add the setting, question and refusal -- art. 327
- [x] `api/*`, `web/src/*` -- store, serve, parse and show the question with its date
- [x] `i18n/terms/*.json`, `web/src/i18n/messages.ts` -- texts in 8 locales, then regenerate
- [x] `presets/jo/2019-07-02.toml` -- corrected values: the two new ones, `two_phase`, `if_share`, `credit_own_and_top_up`, `applies_from = "2019-07-02"`. Cite art. 290 for akdariyya and malikiyya_disputed, 291 for father_blocks_his_mother, 327 for `applies_from`, and the articles behind the refusal settings where the sheet names one. `checked_on = "2026-12-24"`
- [x] `presets/jo/2019-07-02.checklist.toml` -- owner checks dated 2026-12-24 for every cited key and required topic; each old blocker closed with source, date and citation, from the sheet; `registered = false`, with a comment naming what remains before registration
- [x] `presets/jo/2019-06-02.checklist.toml` -- header comment only: superseded, never registered
- [x] `presets/test_jordan.py`, engine, API and web tests -- cover the matrix; test against the new file; keep a test that 2019-06-02 stays unregistered
- [x] `presets/README.md` -- new values, setting, matrix rows and the Jordan section

**Acceptance Criteria:**
- Given the repo as merged, when the registry loads, then Jordan isn't listed and `problems` is empty.
- Given a temporary copy with `registered = true`, when the gate runs on 2026-12-24, then `jo` 2019-07-02 is eligible and Beta with no problems.
- Given any preset without `applies_from`, when its questions are served, then the payload and results are unchanged.
- Given each locale, when the question shows, then its date is formatted for that locale and reads correctly right to left.

## Implementation Notes

## Spec Change Log

## Review Triage Log

Reviewers: one combined Codex call (blind-hunter, edge-case-hunter, verification-gap, cross-story-contract). Findings that several layers filed with the same claim share a row.

| Finding | Claim | Verdict | Route | Evidence |
|---|---|---|---|---|
| blind 1; edge 1; other 1; contract 2 | date answer survives a change to a law with another date | medium | defer | True in code (`facts.valid_answer` keys on question and person). Unreachable today: Jordan is the only dated preset. Patch adds a test that fails when a second date appears. |
| blind 2; edge 2 | date answer accepted before a country is chosen | low | reject | Only a hand-written API call can do it; the interview never shows the question without the pin. |
| blind 3; edge 3 | two conflicting date answers, the first wins | low | reject | `_clean_answers` and `set_answer` keep one answer per (question, person), so no stored case can hold two. Same for every question. |
| blind 4; gap 2; other 2 | interview blocked labels use the default School | medium | defer | `case_school` and `heir_rules.blocked_relationships` build School rules for every country. Existing behaviour. |
| blind 5 | placement flags use the default School | medium | defer | `_describe` does the same. Existing behaviour, same root cause. |
| blind 6 | a relative the spouse shuts out cites the Hanafi gap | medium | defer | True: `used_keys` has no key for `blocked_by = "heirs"`. Existing for all countries, but wrong as a reason in Jordan, because Hanafi would let the relative inherit. The fix changes sources shown for live countries. |
| blind 7; gap 8; contract 1 | rollback gate does not see the new question | medium | patch | True. The interview can store it only once Jordan is registered, so the code must reach both slots first: recorded in the checklist. A question-level gate is deferred. |
| blind 8; contract 3 | old question can stay on screen after a country change | low | defer | Same root cause as row 1: harmless while one dated preset exists. |
| blind 9; edge 4; other 3; contract 5 | preview date check accepts year 0000 | low | patch | True. `contracts/values.ts` already has a strict `isoDate`. |
| blind 10; edge 5 | preview parser accepts two date rows | low | reject | The server asks it once, for the first estate only. |
| blind 11 | `applies_from` passes the gate without a citation | low | defer | True by design for settings; Jordan cites art. 327 and has its check. |
| blind 12; edge 12 | README matrix contradicts Jordan | medium | patch | True: the "All" rows still name the old bequest values. |
| blind 13 | older rule tests still named Jordan | low | patch | True: rename only. |
| blind 14; edge 8 | gift test never supplies a gift | medium | patch | True. |
| blind 15; edge 7; gap 1 | later-death test uses a living heir | medium | patch | True: it passes without the restriction. |
| blind 16; edge 9 | recheck date, trigger and blocker notes no longer asserted | low | patch | True. |
| edge 6 | date question rendered without a date | low | reject | The parser refuses such a row. |
| edge 10 | reopened blockers not checked by the gate test | low | patch | True. |
| edge 11; gap 6 | approved families missing from the tests | medium | patch | True: four families from the review sheet. |
| gap 3; contract 6 | no shared preset fixture with a date | medium | patch | True. |
| gap 4; contract 9-12 | answered date row never parsed in a full preview | medium | patch | True. |
| gap 5 | served date never differs from the version date | medium | patch | True. |
| gap 7; contract 19 | served refusal text and 409 body not checked | medium | patch | True. |
| contract 4 | client keeps a date answer about a later death | low | reject | The server removes such an answer before it is served. |
| contract 7-8 | date answer write, reopen and conflict have no browser fixture | low | reject | Same code path as every other yes/no answer, already tested. |
| contract 13-16 | shared and received previews have no dated fixture | low | reject | Both call the same preview parser, and recipients get no questions. |
| contract 17-18 | `distant_class_4_equal` and the new refusal not parsed by the web contract | low | patch | True: one more row in an existing table. |
| contract 20 | capacity workload never run for Jordan | low | defer | Already required before registration (retro item 58). |

## Design Notes

- **Why a yes/no question:** every estate question refuses on "yes" and stores a boolean, so existing storage, sharing and capacity code works unchanged and no date of death is kept.
- **Why the first estate only:** later deaths come after the first one, so they are covered once the first is.
- **Rollout:** the new codes appear only for a pinned Jordan case, so nothing can store them until Jordan is registered.

## Verification

**Commands** (run independent ones in parallel; the full suite is `manage.py test --parallel auto`):
- `.venv/Scripts/python.exe manage.py test engine presets api calc presentation reports i18n --parallel auto` -- expected: all pass
- `.venv/Scripts/python.exe scripts/check_preset_immutability.py origin/development` -- expected: no violation
- in `web/`: `npm run i18n`, `npm run lint`, `npm run typecheck`, `npm test`, `npm run build` -- expected: all pass
- in `web/`: `npx playwright test e2e/country-law.spec.ts` -- expected: pass
