---
title: 'Algeria: corrected preset 2005-06-22, not registered'
type: 'feature'
created: '2026-12-25'
status: 'done'
baseline_commit: '5bf5b5d996bf3b900528a4804a82ea26e4065893'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/dz-go-live-review-sheet.md'
  - '{project-root}/presets/README.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** `presets/dz/2005-02-27.toml` gives some wrong shares and cites some wrong articles. The engine now has every rule Algeria needs, but no version file uses them.

**Approach:** Add version 2005-06-22 with the owner's decisions of 2026-12-24, move the Algeria tests to it, and update the notice and README. Leave it unregistered.

## Boundaries & Constraints

**Always:**
- The review sheet's ticked decisions are the source for every value and article.
- Combined citations hold numbers only ("167, 168, 180" and "169, 170"), because the text is shown unchanged in all eight languages.
- The checklist records no owner check: the owner has not confirmed reading the gazette (item 3). Decisions go in blocker notes. The gazette blocker stays open; every other blocker is closed with its source, `resolved_on = 2026-12-24` and a citation key.
- Citation dates are 2026-12-24, described in the file as the research reading, not an owner check.
- Arabic from the sheet is inserted by script. New texts are marked `pending` review.

**Never:**
- Don't register Algeria, edit `presets/dz/2005-02-27.toml`, push or deploy.
- No engine, API or interview change. If one proves necessary, stop and ask.
- Don't fix the two launch items about the "same class" wording and the unnamed children here.

## I/O & Edge-Case Matrix

Every other question is answered "no". Shares follow the order listed.

| Scenario | Family | Expected |
|---|---|---|
| Distant kin, equal | Daughter's son, daughter's daughter | 1/2, 1/2 |
| | Wife, daughter's son, daughter's daughter | 1/4, 3/8, 3/8 |
| Only other distant kin | Husband (or wife, or nobody), paternal aunt | refused, `distant_kin_unsupported` |
| First class shuts out the rest | Daughter's son, mother's father, paternal aunt | 1, 0, 0 |
| Heir left with nothing | Husband, father, mother, 2 daughters, dead son's son | refused, `heir_without_share_unsupported` |
| Not an heir | Father, mother, 2 daughters, dead son's daughter | 1/9, 1/9, 2/9, 2/9, 1/3 |
| Art. 172, less or nothing | 3 sons, dead son's son | 1/4 each |
| Art. 172, at least the share | the same | 1/3, 1/3, 1/3, 0 |
| Art. 172 unanswered | the same | refused, `facts_required` |
| Gift of a tenth to the grandson | the same | 17/60, 17/60, 17/60, 3/20 |
| Gift to the dead father | the same | not asked, not deducted: 1/4 each |
| Malikiyya | Husband, mother, grandfather, paternal brother, 2 maternal brothers | refused, `malikiyya_disputed` |
| Death before 14 June 1984 | any, answer "yes" | refused, `death_before_law_unsupported` |

**Notice (English and Arabic exactly as in item 25; the other six match):** "Family Code of 1984 (Law 84-11, as amended in 2005), for deaths on or after 14 June 1984; where it is silent, Islamic Sharia applies, and this app follows the Maliki School. A daughter's children can inherit by substitution (tanzil), as a son's children do. Wills to other people are not included in these shares."

</frozen-after-approval>

## Code Map

- `presets/jo/2019-07-02.toml` and its checklist -- the pattern for a corrected version. Jordan's checklist has owner checks; this one must not.
- `presets/dz/2005-02-27.toml` -- the starting values. Its checklist holds the 14 blockers; the sheet's last table maps each to its items.
- `presets/registry.py` -- `citation_problems`, `_gate_failures`. No change.
- `presets/test_algeria.py` -- loads the old file. `inherited_text()` patches in the art. 172 rule: no longer needed. `PIN`, `ROWS`, `ARTICLES`, `DIFFERING`, `passing_checklist`, `eligible_registry` and the app-path classes all need the new version, the date answer (with its `date`) and the art. 172 answer.
- `presets/test_jordan.py` -- how app tests answer the date question after pinning.
- `engine/tests/test_jordan_uae_algeria_rules.py` -- `VALUE_MATRIX` mirrors the README table; its `ae/dz` rows must split.
- `i18n/terms/*.json` `preset.dz.notice`; `npm run i18n:write` in `web/` regenerates the catalog and fixtures.
- `presets/README.md` -- the Algeria section, `first_class_equal` ("no version file uses it yet") and the matrix.

## Tasks & Acceptance

**Execution:**
- [x] `presets/dz/2005-06-22.toml` -- as the old file, except `applies_from = "1984-06-14"`, `distant_kin = "first_class_equal"`, `bequest_excluded_if_heir = "refused_if_no_share"`, `bequest_offsets = "credit_own_and_top_up"`, `bequest_excluded_if_inherited = "at_least_share"`. Citations are in Design Notes -- the owner's decisions
- [x] `presets/dz/2005-06-22.checklist.toml` -- blockers as above, `registered = false`, what remains before registration, and the rollback warning -- go-live record
- [x] `presets/dz/2005-02-27.checklist.toml` -- header comment only: superseded, never registered
- [x] `presets/test_algeria.py` -- move to the new file and cover the matrix; keep one test that the old version stays unregistered
- [x] `engine/tests/test_jordan_uae_algeria_rules.py`, `presets/README.md` -- matrix rows and the Algeria section
- [x] `i18n/terms/*.json` and the generated files -- the notice in 8 languages
- [x] `_bmad-output/implementation-artifacts/deferred-work.md` -- mark step 4 resolved; list what registration still needs

**Acceptance Criteria:**
- Given the repo, when the registry loads, then Algeria isn't listed and `problems` is empty.
- Given a temporary copy with `registered = true` and nothing else changed, when the gate runs, then it is refused, and the only blocker named is the gazette one.
- Given a temporary copy with synthetic checks and that blocker closed, when the gate runs, then `dz` 2005-06-22 is eligible as Beta.
- Given each language, when a distant relative's source is shown, then it has no English words in it.

## Implementation Notes

- The blocker `effective-date-2005-02-27` is `effective-date-2005-06-22` in the new checklist; the other 13 ids are unchanged.
- `credit_own_and_top_up`: a gift to the dead parent is not asked, the app refuses to store one (400 `person`), and the engine gives `invalid_family` if one is passed in (existing behaviour, as for Jordan).
- `web/src/i18n/fixtures/terms/qaa.json` and `qab.json` are not written by `i18n:write`; their copy of the notice was updated by hand.
- Local capacity check with `--country dz@2005-06-22 --no-interview` (Windows, thread contention writer): all workloads within limits. The server run is still needed.

## Spec Change Log

## Review Triage Log

Reviewer: one combined Codex call (blind-hunter, edge-case-hunter, verification-gap, cross-story-contract, and a check against the review sheet). Findings that several layers filed with the same claim share a row. Every rule value, article and translation matched the decisions.

| Finding | Claim | Verdict | Route | Evidence |
|---|---|---|---|---|
| blind 1, 2; decisions 1 | README and checklist say only Malikiyya rests on Maliki | medium | patch | Sheet items 4 and 24 name two more dependencies. |
| blind 3 | README calls art. 129 "simultaneous deaths" | medium | patch | Art. 129 is about an unknown order; a child who died with the grandparent opens tanzil. |
| blind 4; decisions 5 | the daughter's depth is credited to art. 169 and the decision | low | patch | Sheet item 14: the support is the fatwa and the app's relationships. |
| blind 5 | checklist omits both slots | low | patch | Sheet step 9 says both. |
| blind 6; decisions 3 | required-topics source omits arts. 131, 132, 221, 222 | low | patch | The note relies on them. |
| decisions 2 | item 12 sits under the distant-kin blocker | low | patch | It rests on art. 170. |
| decisions 4 | Civil Code art. 4 read only in an unofficial copy | low | patch | Sheet item 1. |
| blind 7 | matrix test lacks two Algeria rows | low | patch | The README has them. |
| blind 8; edge 5 | the eligibility test rebuilds the checklist as text | low | reject | It asserts its own anchor and fails loudly; the gate reads no other top-level field. |
| blind 9; edge 4 | the English-word test is a short list | low | patch | Every article must now be numbers only. |
| blind 10; edge 1 | the notice test reads a planning file | medium | patch | `.dockerignore` leaves the file out of images. |
| blind 11; edge 9 | a future optional rule would break the citation test | medium | patch | `ALL_RULE_SCHEMA` includes optional rules. |
| blind 12 | the published examples are not tests | medium | patch | Sheet item 12 gives both. |
| edge 2 | a reversed translation would pass | low | reject | Meaning needs a native reader; all texts stay `pending`. |
| edge 3 | zip hides missing heirs | low | patch | One-word fix. |
| edge 6 | another version could set the rule unnoticed | low | patch | The filter hides it. |
| edge 7; gap 3 | the rejected gift is not shown to leave the case unchanged | medium | patch | Only the error text was checked. |
| edge 8; contract 6 | offsets compared by person only | low | patch | A missing kind would pass. |
| gap 1; contract 5, 7 | no web test holds both new facts at once | medium | patch | They were tested separately. |
| gap 2 | the capacity harness is not tested with both questions | medium | patch | Jordan covers the date only. |
| gap 4; contract 9 | the served notice is tested in three languages | medium | patch | Five were missing. |
| gap other; contract 10 | the rollback gate can't see question codes | medium | defer | Already logged in `deferred-work.md` for Jordan and Morocco; the checklist carries the warning. |
| contract 1, 3 | no shared web fixture of the whole preset | low | reject | The web app reads no preset file, and article text is any non-empty string there. |
| contract 8 | "same class" wording | medium | defer | Already logged as a fix before launch. |

## Design Notes

| Citation | Article |
|---|---|
| `grandfather_with_siblings`, `akdariyya`, `mushtaraka`, `father_blocks_his_mother` | 158, 175, 176, 161 |
| `malikiyya_disputed` | gap, Maliki |
| `spouse_radd`, `radd_position` | 167 |
| `distant_kin` | 167, 168, 180 |
| `bequest_lines`, both depths, `bequest_ancestor_blocking` | 169 |
| `bequest_method`, `bequest_cap` | 170 |
| `bequest_excluded_if_heir`, `bequest_offsets` | 171 |
| `bequest_split`, `bequest_excluded_if_inherited` | 172 |
| `bequest_competing` | 169, 170 |
| `applies_from` | 224 (publication; the day itself follows from art. 4 of the Civil Code) |
| `pregnancy`, `killing`, `mixed_religion`, `unknown_death_order`, `no_heirs` | 173, 135, 222, 129, 180 |
| `gap_provision` | 222 |

The rollback warning: once Algeria is live, a release older than #153 cannot read a saved case that holds the art. 172 answer.

## Verification

**Commands:**
- `python manage.py test --exclude-tag slow`, then the two slow groups -- expected: all pass
- `python scripts/check_preset_immutability.py origin/development` -- expected: exit 0
- `python manage.py` capacity command with `--country dz@2005-06-22` -- expected: within its limits, or the gap reported
- in `web/`: tests, typecheck, lint and the i18n check -- expected: all pass

**Environment:**
- `{project-root}` is `E:/mawareeth-algeria`, a worktree. Never touch `E:/mawareeth`, except to run its Python: `E:/mawareeth/.venv/Scripts/python`.
- Set `DATABASE_SSL_MODE=disable PYTHONUTF8=1 DATABASE_URL=postgres://postgres:postgres@127.0.0.1:55433/<db>` with db `s_a`, `s_b`, `s_c` or `s_d`: one per test run at a time.
- While building, run only the affected tests: `presets`, `i18n`, `presentation`, `api.test_country_basis`, `api.test_bequest_prompt` and `engine.tests.test_jordan_uae_algeria_rules`. The full suites run afterwards, separately.
- Search with `git grep`: plain `grep -r` crawls `web/node_modules`. Don't commit.
