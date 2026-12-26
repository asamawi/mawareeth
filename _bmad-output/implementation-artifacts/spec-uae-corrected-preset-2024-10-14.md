---
title: 'UAE: corrected preset 2024-10-14, not registered'
type: 'feature'
created: '2026-12-26'
status: 'done'
baseline_commit: '2f9475f7635b7f1f3359efbbc206168a716fd9c2'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/ae-go-live-review-sheet.md'
  - '{project-root}/presets/README.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** `presets/ae/2025-04-15.toml` follows the repealed 2005 law in several rules. The owner's decisions of 2026-12-26 correct it, but two of them need a rule value and two questions the app doesn't have.

**Approach:** Add the missing rule value, questions and texts, then add version 2024-10-14 with every ticked decision and move the UAE tests to it. Leave it unregistered.

## Boundaries & Constraints

**Always:**
- The sheet's ticked options are the source for every value, article and drafted text. Copy its Arabic by script.
- New settings are optional and absent by default, so no other country or School changes.
- Item 3 (reading the official text) is not done: no `[[checks]]`, and `official-gazette-text` stays open. The other blockers close with their source, saying the Arabic read was unofficial.
- Citation articles hold numbers only. All new texts are `pending` review, in all 8 languages.

**Never:**
- Don't register the UAE, edit the old version file, commit, push or deploy.
- Don't change the shares, questions or texts of any other country or School.
- Don't say that UAE law requires refusing a Shia estate.

## I/O & Edge-Case Matrix

Every other question is answered "no", religion "Sunni". Shares follow the order listed.

| Scenario | Family or answer | Expected |
|---|---|---|
| Father's mother | Father, paternal grandmother | 5/6, 1/6 |
| Grandfather with siblings | Grandfather + full or paternal sibling, with or without a wife, mother or daughter | refused, `grandfather_siblings_unsupported` |
| Akdariyya | Husband, mother, grandfather, full (or paternal) sister | 1/3, 2/9, 8/27, 4/27 |
| Siblings already excluded | Son, grandfather, brother | 5/6, 1/6, 0 |
| Maternal sibling only | Grandfather, maternal brother | 1, 0 |
| Malikiyya | Husband, mother, grandfather, paternal brother, 2 maternal brothers | refused, `malikiyya_disputed` |
| Mushtaraka | Husband, mother, 2 maternal brothers, full brother | 1/2, 1/6, 1/9, 1/9, 1/9 |
| Distant kin | Daughter's son, maternal grandfather, paternal aunt | 1/2, 1/6, 1/3 |
| Spouse alone | Wife | refused, `no_heirs_unsupported` |
| Bequest | 3 sons, dead son's daughter | 1/8 to her |
| Inner estate | Wife, father, son, dead daughter's daughter | 17/144 to her, **not refused** |
| Heir left with nothing | Husband, parents, 2 daughters, dead son's son | 5/36 to him |
| Religion | not Muslim / Shia / not known | refused, each with its own text |
| Another law | yes | refused, `other_law_unsupported` |
| Death before 15 April 2025 | yes | refused, `death_before_law_unsupported` |
| Unanswered | religion or another law | `facts_required` |

</frozen-after-approval>

## Code Map

- `engine/rule_set.py` -- `RULE_SCHEMA`, the akdariyya check, `SETTING_SCHEMA`. `applies_from` is the pattern for a setting with no default.
- `engine/single.py` -- `SHARING`, `gf_meets_siblings`, `is_akdariyya`, the `grandfather_shares_with_siblings` tag, and `solve`, where refusals are raised.
- `engine/kinship.py` -- compares with `'blocks'`; the new value classifies like `shares`.
- `engine/bequest.py` -- solves the dead child's own estate through `solve`.
- `engine/facts.py`, `engine/queries.py` `_answered`, `api/anonymous_case.py` `_valid_answer_value`, `api/capacity.py` `build_country` -- treat `sect` as the only question that isn't yes/no.
- `engine/contracts/codes.py`, `contracts/codes.json`, `web/src/contracts/codes.ts` -- must stay identical.
- `web/src/api/case.ts` (`FactQuestion`, options, reasons), `web/src/i18n/messages.ts` (`REASONS`, legends in 8 languages), `web/src/app/[locale]/interview/country-facts.tsx` `optionLabel`.
- `presentation/citations.py` -- `_NO_SCHOOL_STATUTES`.
- `i18n/terms/*.json`; `npm run i18n:write` in `web/` regenerates the catalog. `qaa.json` and `qab.json` are updated by hand. `i18n/tests.py` and `web/src/i18n/validate.ts` hold key lists or counts.
- `presets/dz/2005-06-22.toml`, its checklist and `presets/test_algeria.py` -- the pattern to follow.
- `engine/tests/test_jordan_uae_algeria_rules.py` -- mirrors the README matrix.

## Tasks & Acceptance

**Execution:**
- [x] `engine/` and codes -- add `grandfather_with_siblings = "refused_except_akdariyya"`, with `grandfather_siblings_unsupported`; needs `akdariyya = true` -- item 6
- [x] `engine/bequest.py` -- the new value never refuses a dead child's own estate -- see Design Notes
- [x] `engine/`, `api/`, `web/` -- add setting `religion = "sunni_muslim_only"` with question `religion` (`sunni`, `shia`, `not_muslim`, `unknown`), and `other_law = "refused"` with question `other_law`; asked of each estate, after `sect` -- items 18 to 21
- [x] `i18n/terms/*.json`, `web/src/i18n/messages.ts` -- questions and refusals (item 21), the grandfather refusal, notice (29), statute name (30) -- 8 languages
- [x] `presentation/` -- a UAE gap sentence naming the issuing decree and "the most suitable solution" (item 4), and a reason for the father's mother that names no School in a country result (item 5)
- [x] `presets/ae/2024-10-14.toml` and its checklist -- values and citations in Design Notes; add blockers for items 5 and 29
- [x] `presets/ae/2025-04-15.checklist.toml` -- header comment: superseded, never registered
- [x] `presets/test_uae.py`, engine, API and web tests -- cover the matrix; keep one test that the old version stays off
- [x] `presets/README.md`, `deferred-work.md` -- UAE section, matrix, what registration still needs

**Acceptance Criteria:**
- Given the repo, when the registry loads, then the UAE isn't listed and `problems` is empty.
- Given a temporary copy with `registered = true` only, when the gate runs, then the only blocker named is `official-gazette-text`.
- Given a temporary copy with synthetic checks and that blocker closed, then `ae` 2024-10-14 is eligible as Beta, and the old version isn't.
- Given a country that sets neither new setting, when its questions are listed, then they are unchanged.
- Given any language, when a UAE source or reason is shown, then it has no English words and doesn't credit a School for a rule in the statute.

## Implementation Notes

- Built by a Claude subagent and reviewed once by Codex. The triage log has every finding; the review fixes are in the tree.
- Verified on 2026-12-26: 2,344 Django tests without `slow` (20 skipped), 22 slow tests, 1,204 web tests, typecheck, lint, i18n, preset immutability. 19 tests first failed on test databases that a stopped run had left dirty; their files passed on clean ones.
- `capacity_check --country ae@2024-10-14 --no-interview` passed locally (50 heirs: 733 ms at p95). It needs `SNAPSHOT_WRITE_VERSION=2` and `SNAPSHOT_WRITE_EXTENDED=1`. Not run on the server.
- Not run: browser (e2e) tests.
- The results page keeps its shared heading "School rules applied" above the UAE reasons.
- Not committed: the owner commits on request.

## Spec Change Log

## Review Triage Log

BH blind, EC edge case, VG verification gap, CS cross-story contract. One combined Codex review, 2026-12-26.

| Id | Finding | Verdict | Route | Evidence |
|---|---|---|---|---|
| BH1 | rollback gate lists only `answers`, not the new questions | medium | defer | Real, but the gate has worked this way for every added question (art. 172 in #153); the README and checklist carry the rollback rule |
| BH2 | API stores the new questions before registration | low | defer | Real through a hand-made request only; the web asks only what the pinned version asks. Same cause as BH1 |
| BH3 | shared and received cases carry the religion answer | medium | defer | Real, and already true of `sect`; the recipient page does not show the questions |
| BH4 | `applies_from` cites art. 1, not art. 5 | false | reject | Item 2 of the review sheet decides art. 1; the file comment gives art. 5 for the six months |
| BH5 | statute wording keyed on `gap_provision`, not the deciding rule | low | patch | The old UAE file cites a Maliki gap for the grandfather and would lose its School name |
| BH6 | art. 239 shown twice in the akdariyya | low | defer | `sources_of` gives one line per key; bequest keys already repeat this way in every Country |
| BH7 | grandfather reason says he shares with full and paternal siblings generally | medium | patch | Under this version only the akdariyya reaches it, and the refusal text says the law does not settle the rest |
| BH8 | notice omits divorce and missing relationships | false | reject | The notice is the owner's decided wording (item 29) and says not every distant relative can be entered |
| BH9 | no answer for a Muslim of neither sect | low | reject | The four answers are the owner's decision (item 21) |
| BH10 | other law has no "not sure" | low | reject | Yes or no is the owner's decision (item 21) |
| BH11 | mixed-sex mushtaraka row removed | medium | patch | Three brothers cannot tell equal shares from 2:1 |
| BH12 | bequest evidence assertions removed | medium | patch | Totals alone would hide wrong credit, top-up or exclusion evidence |
| BH13 | source sets hide missing keys | low | patch | All ten bequest keys render art. 179 |
| BH14 | gate test counts problems instead of naming them | low | patch | A duplicate could hide a missing one |
| BH15 | matrix module docstring calls decided items open | low | patch | Docstring is out of date |
| EC1 | new question stored before registration | low | defer | Same as BH2 |
| EC2 | unknown question gets yes/no options | false | reject | Callers check `FACT_QUESTIONS` first, and the behaviour is unchanged |
| EC3 | gap provision with a School-cited rule | low | patch | Same as BH5 |
| EC4 | art. 239 twice | low | defer | Same as BH6 |
| EC5 | test helper skips an error preview | low | reject | A later assertion fails on the same case |
| EC6 | test helper may leave questions unanswered | low | reject | The tests assert `available`, which needs every answer |
| EC7 | estate summary check combined with the heirs' check | low | patch | Two heirs satisfy the count alone |
| EC8 | English-word test covers distant kin only | low | patch | Refusals, reasons and the gap sentence are not checked |
| EC9 | bequest key can vanish | low | patch | Same as BH13 |
| EC10 | mixed-sex mushtaraka removed | medium | patch | Same as BH11 |
| EC11 | reversed order no longer compares rules | low | patch | Only shares are compared |
| EC12 | reversed bequest branches removed | low | patch | Deleted without a replacement |
| EC13 | gift credit evidence removed | medium | patch | Same as BH12 |
| EC14 | per-key gate assertions removed | low | patch | Same as BH14 |
| EC15 | unused helpers left behind | low | patch | `used_keys`, `MALIKI` and `proof_of` have no caller |
| EC16 | mushtaraka claim not discriminated | medium | patch | Same as BH11 |
| VG1 | bequest prompt with the religion question | medium | patch | Filed evidence: no test reaches `passing_answer` with a non-boolean question |
| VG2 | capacity harness never run for the UAE | medium | patch | Filed evidence: Algeria's test covers no religion question |
| VG3 | new mode with `akdariyya = false` | medium | patch | Filed evidence: the negative cases use `shares` |
| VG4 | mushtaraka split | medium | patch | Same as BH11 |
| VG5 | a later estate's refusal | medium | patch | Filed evidence: only the question list is checked |
| VG6 | estate summary | low | patch | Same as EC7 |
| VG7 | bequest citation keys | low | patch | Same as BH13 |
| VG8 | rollback gate | medium | defer | Same as BH1 |
| VG9 | art. 239 twice | low | defer | Same as BH6 |
| CS1 | rollback compatibility | medium | defer | Same as BH1 |
| CS2 | capacity harness does not read `country_facts` | low | reject | Existing harness scope: it measures time and size |
| CS3 | `available` UAE body in the web parser | low | patch | Add to the existing full-body loop |
| CS4 | `facts_required` body | low | patch | As CS3 |
| CS5 | `religion_shia_unsupported` body | low | patch | As CS3 |
| CS6 | `religion_not_muslim` body | low | patch | As CS3 |
| CS7 | `religion_unknown` body | low | patch | As CS3 |
| CS8 | `other_law_unsupported` body | low | patch | As CS3 |
| CS9 | `grandfather_siblings_unsupported` body | low | patch | As CS3 |
| CS10 | `citation_missing` body | low | patch | As CS3 |
| CS11 | answer write and conflict round trip | medium | patch | `parseAnswers` drops unknown values silently |
| CS12 | later-estate round trip | low | patch | As CS3, with a row for a later person |
| CS13 | public share round trip | low | reject | Uses the same `parseCase` and preview parser that CS3 and CS11 cover |
| CS14 | invitation round trip | low | reject | Same as CS13 |
| CS15 | shared contract fixtures lack the new values | low | reject | Those parsers take any code from the shared vocabulary, whose parity is tested |

## Design Notes

**Why the inner estate isn't refused:** `two_phase` divides the dead child's share among that child's heirs. The deceased's father is then a grandfather beside the child's siblings. How those two split never changes the grandchildren's portion, so refusing would only lose correct answers. I checked this in the engine for three families: sharing and blocking give the same result.

**Why a new `religion` question:** `sect` carries Lebanon's texts, and a separate question keeps a saved Lebanese answer from being reused.

| Key | Value | Article |
|---|---|---|
| `applies_from` | `2025-04-15` | 1 |
| `religion`, `other_law` | as above | 1 |
| `grandfather_with_siblings` | `refused_except_akdariyya` | 239 |
| `akdariyya`, `mushtaraka` | true | 239, 240 |
| `father_blocks_his_mother` | false | 216 |
| `malikiyya_disputed` | true | gap, Maliki |
| `spouse_radd`, `radd_position` | `excluded`, `radd` | 233 |
| `distant_kin` | `tanzil_equal` | 235, 236, 237, 238 |
| `bequest_method` | `two_phase` | 179 |
| `bequest_excluded_if_heir` | `if_share` | 179 |
| `bequest_offsets` | `credit_own_and_top_up` | 179 |
| other bequest keys | unchanged | 179 |
| `killing` | refused | 203 |
| `mixed_religion`, `unknown_death_order` | refused | 205 |
| `no_heirs`, `pregnancy` | refused | 241, 243 |
| `gap_provision` | issuing decree | 1 |

**Grandfather refusal, English draft:** "A grandfather and the deceased's full or paternal siblings are both here. The law does not settle how they share, so no shares are shown."

**Rollback:** once the UAE is live, a release without the new questions can't read a saved UAE case.

## Verification

**Commands:**
- `python manage.py test --exclude-tag slow`, then the slow groups -- expected: all pass
- `python scripts/check_preset_immutability.py origin/development` -- expected: exit 0
- the capacity command with `--country ae@2024-10-14` -- expected: within limits, or the gap reported
- in `web/`: tests, typecheck, lint and the i18n check -- expected: all pass

**Environment:**
- Python is `E:/mawareeth/.venv/Scripts/python.exe`. Set `DATABASE_SSL_MODE=disable PYTHONUTF8=1 DATABASE_URL=postgres://postgres:postgres@127.0.0.1:55433/<db>` with db `s_a`, `s_b`, `s_c` or `s_d` (a throwaway server), one per test run at a time, and `--keepdb`.
- While building, run only the affected tests. The full suites run afterwards, separately. Keep each command short, and run independent ones in parallel.
- Never run bare `python -` without input: it hangs. Search with `git grep`: plain `grep -r` crawls `web/node_modules`.
- Work in `E:/mawareeth` on the current branch. Don't commit, stage or switch branches.
