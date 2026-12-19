---
title: 'Add the radd, distant-kin and parent''s-share settings Jordan, the UAE and Algeria need'
type: 'feature'
created: '2026-12-19'
status: 'done'
baseline_revision: '16a1ca0f1724ab173bd97e4a71d0b12b760c2080'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-17-context.md'
warnings: ['oversized']
deferred: []
---

<intent-contract>

## Intent

**Problem:** The Jordan, UAE and Algeria presets (Stories 17.2–17.4) must be pure data, but nobody has checked which of their rule values the shared engine already supports. Jordan's ordering, where a lone spouse takes the remainder ahead of distant kin (art. 312), has no rule value at all.

**Approach:** Record a value matrix for the three countries against the existing `RULE_SCHEMA`/`BEQUEST_SCHEMA` values. Prove the supported ones with distinguishing fixtures. Add one new value, `spouse_radd = "before_distant_kin"`, to the shared engine and its kinship mirror. Investigation already settled the other two candidates. The UAE's "distant kin share with a sole spouse" is the existing behaviour of `ranked_classes`/`tanzil_equal`: husband + daughter's son already gives 1/2 and 1/2. The "parent's share, capped at 1/3" reading is what `two_pass` computes. So both are covered by fixtures, not new values.

## Boundaries & Constraints

**Always:** The engine stays pure, exact (`Fraction`) and independent of entry order, and shares sum to 1 counting `unallocated`. Validation still fails unsupported values, and Epic 14.2's refusals stay in place. Every new fixture is labelled derived, never presented as a published example. The Jordan ordering is marked research [11][12], medium confidence, [TO CONFIRM]. The UAE class order, the 2:1 treatment and spouse-radd interaction, and the UAE art. 240 mushtaraka split are recorded as open, not guessed. Every existing School, compare, Saudi, Lebanon, Egypt and Morocco test passes unchanged.

**Never:** No new schema key, parser change, preset file, preset-table row, country-id or preset-id branch. No new proof code or user-facing text: a distant relative excluded by the spouse reuses `blocked_by = "heirs"`, and the spouse's radd reuses the existing `radd` tag. Do not add a "distant kin with sole spouse" value or a new bequest method, and do not touch `presets/<iso2>/*.toml` or the checklists.

## I/O & Edge-Case Matrix

Rule sets are built with the test helper `preset(default_school, **rules)` (`engine/tests/test_country_rules.py:16`). JO = `preset('hanafi', spouse_radd='before_distant_kin', distant_kin='ranked_classes')`; SA = existing Saudi shape (`spouse_radd='last'`, `distant_kin='tanzil_equal'`).

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Jordan lone wife vs distant kin | JO, `[wife, son_of_daughter]` | wife 1 (radd tag on wife), son_of_daughter 0 `blocked_by='heirs'`; SA gives 1/4, 3/4 | none |
| Jordan lone husband | JO, `[husband, paternal_aunt]` | husband 1, aunt 0 blocked | none |
| Jordan spouse with fixed heir | JO, `[wife, daughter]` | wife 1/8, daughter 7/8 (same as `last`) | none |
| Jordan without a spouse | JO, `[son_of_daughter, paternal_aunt]` | the same as the `ranked_classes` result without the new value | none |
| UAE sole spouse + distant kin | `preset('maliki', spouse_radd='excluded', distant_kin='ranked_classes')`, `[husband, son_of_daughter]` | husband 1/2, son_of_daughter 1/2 (existing value) | none |
| Algeria spouse radd | `preset('maliki', spouse_radd='last', distant_kin='ranked_classes')`, `[wife, son_of_daughter]` vs `[wife]` | 1/4, 3/4 (distant kin first) vs wife 1 | none |
| Parent's-share = two_pass | male deceased; wife, living son, predeceased son with a son and a daughter; `bequest_method='two_pass'`, lines `sons` | grandson 2/9, granddaughter 1/9, wife 1/12, son 7/12 (hand reading: father's 7/16 capped to 1/3, split 2:1, remainder 2/3 divided normally); `two_phase` on identical input asserted with its own computed numbers | none |
| Aggregate cap across branches | living son + two predeceased sons, each with one son, two_pass | each grandson 1/6, living son 2/3 | none |
| Unknown value | `spouse_radd='lone_first'` | `invalid_contract` on parse | ContractError |

</intent-contract>

## Code Map

- `engine/rule_set.py:16-25` -- `RULE_SCHEMA`; append `'before_distant_kin'` to the `spouse_radd` tuple. `_school_rules` stays unchanged.
- `engine/single.py:455-478` -- `Case.distant_relative`. Under the new value, block a distant relative with `'heirs'` when any unblocked spouse is present. Check this right after the `excluded` check and before the class/tanzil checks.
- `engine/single.py:800-806` -- radd group choice. `'before_distant_kin'` must behave like `'last'` here, so a spouse who is the only remaining heir takes the radd.
- `engine/kinship.py:228-239` -- `_is_blocked` mirror used by `queries.relationship_options`. Add the same spouse check (`c['husband'] or c['wife']`). `KinshipMirrorTests` (`engine/tests/test_distant_kin.py:221`) asserts the solver and the mirror agree.
- `engine/bequest.py:405-434` -- `_compute`: two_pass = root's share as if alive → aggregate cap scale → split → ordinary answer scaled by `1 - bequest`. Read-only reference for the equivalence fixture.
- `engine/tests/test_bequest.py:17` -- `BASE` bequest rules and helpers to reuse for bequest fixtures.
- `engine/tests/test_distant_kin.py:30-45,129-145` -- `shares()`/`SA`/`LB` helpers and the existing spouse/distant-kin expectations, which must stay unchanged.
- `presentation/citations.py:24-44` -- the spouse's `radd` row already cites `spouse_radd`. No change.
- `presets/README.md:23-37` -- rule-value documentation. Add the new value and the value matrix here.

## Tasks & Acceptance

**Execution:**
- `engine/rule_set.py` -- add `'before_distant_kin'` to `spouse_radd` -- the only new value the matrix needs.
- `engine/single.py` -- implement the spouse-first block in `distant_relative` and treat the value like `last` in radd group choice -- Jordan art. 312 ordering.
- `engine/kinship.py` -- mirror the spouse-first block in `_is_blocked` -- keep interview options consistent with the solver.
- `engine/tests/test_jordan_uae_algeria_rules.py` (new) -- add a module docstring stating every expectation is derived from the addendum §A digests and is not a published example, with the Jordan ordering [TO CONFIRM] (research [11][12], medium confidence). Then add: (a) a `VALUE_MATRIX` table (country, rule key, value, `supported`/`new`/`open`) for every value in the matrix below, and a test that every `supported`/`new` value parses through `parse_preset` while the `open` ones are only recorded; (b) every row of the I/O matrix, asserting shares, `blocked_by`, the spouse's radd tag and `sum(shares) + unallocated == 1`; (c) each Jordan fixture run on a shuffled entry order; (d) a test that the `KinshipMirrorTests` loop logic passes for JO; (e) a check that `calculate` on the bequest fixtures leaves the input family document unchanged (`copy.deepcopy` comparison).
- `engine/tests/test_distant_kin.py` -- add JO to the rule sets in `test_solver_consistency_under_both_distant_kin_rules` -- mirror coverage. Change no existing expectation.
- `presets/README.md` -- list the `spouse_radd` values with a one-line meaning for each, and add a "Jordan, UAE and Algeria value matrix" table matching `VALUE_MATRIX`, with open items marked [TO CONFIRM] -- the matrix AC's durable record.

**Value matrix (source for the table and README):** supported: Jordan `bequest_lines=sons` + unlimited son depth; UAE/Algeria `sons_and_daughters` with an integer or `unlimited` daughter depth; `bequest_cap=one_third`, `bequest_split=male_double`, `bequest_offsets=credit_and_top_up`, `bequest_excluded_if_heir=true`, `bequest_competing=obligatory_first`, `bequest_method=two_pass` (the parent's-share reading, proven by fixture); death before or with through `died_before_or_with`; `distant_kin=ranked_classes` (Jordan four-class 2:1; Algeria/UAE pending); a distant relative beside a sole spouse (UAE art. 236, existing behaviour); `spouse_radd=excluded` (UAE art. 233); `spouse_radd=last` (Algeria art. 167); `grandfather_with_siblings=shares` as the better-of-sharing value (Jordan art. 290), noting it requires `akdariyya=true`, a 17.2 question; `mushtaraka=true` (Jordan art. 296(d)). New: `spouse_radd=before_distant_kin` (Jordan art. 312). Open: the UAE art. 240 mushtaraka male-double split (no value; the tradition is equal); the UAE distant-kin class order and 2:1; the grandfather, mushtaraka and akdariyya articles for the UAE/Algeria; the no-heir waqf/treasury outcome, unborn reserve and simultaneous deaths, which stay Story 14.7 refusals.

**Acceptance Criteria:**
- Given the existing School, compare, Saudi, Lebanon, Egypt and Morocco suites, when they run after the change, then all pass with no expectation edited.
- Given JO and the Hanafi School, when `[wife, son_of_daughter]` is calculated, then JO gives the wife the whole estate and Hanafi refuses (`distant_kin_unsupported`). That makes it the distinguishing fixture against the default School.
- Given `queries.relationship_options` for a family with a wife under JO, when the options are listed, then every distant-kin relationship is in `blocked`, matching the solver.
- Given any rule set whose `spouse_radd` is not `before_distant_kin`, when any family is calculated, then the result is identical to before the change.

## Spec Change Log

## Review Triage Log

### 2026-12-19 — Review pass
- verdicts: 24 findings — high 0, medium 7, low 12, false 5, maybe-false 0 (layers run as one combined read-only codex call; cross-story-contract: no contract shape changed)
- findings:
  - `[medium]` `[patch]` blind: VALUE_MATRIX omits the UAE daughter depth and Algeria `sons_and_daughters` that the README claims — added `ae` unlimited daughter depth, `dz` lines and integer depth rows.
  - `[false]` `[reject]` blind: the parse test validates against Hanafi defaults, not each country's — value validation in `_check` is independent of the default School; the only cross-key coupling (`shares` needs `akdariyya`) is set explicitly.
  - `[low]` `[patch]` blind: open-items test checks only a count — now asserts the exact set of OPEN keys.
  - `[low]` `[patch]` blind: husband fixture lacks the spouse radd tag — added `school_rule == 'radd'`.
  - `[false]` `[reject]` blind: the permutation test keys by relationship, so repeats overwrite — none of its four fixtures repeats a relationship; multiple-spouse coverage was added separately (verification-gap row 1).
  - `[low]` `[patch]` blind: the mirror test accepts every `Refused` — now `self.fail` with the reason.
  - `[low]` `[reject]` blind: the UAE fixture has one distant relative, so it cannot tell class policies apart — the UAE class order is deliberately open [TO CONFIRM]; a multi-class UAE fixture would guess it.
  - `[low]` `[reject]` blind: the aggregate-cap fixture uses equal branches — `_compute` scales every branch by one factor, and unequal-branch scaling is already covered by `engine/tests/test_bequest.py` CapAndSplitTests; adding it here is new surface for a negligible risk.
  - `[medium]` `[patch]` blind: the immutability check covers only one document — grouped with verification-gap row 3; now covers all three bequest documents.
  - `[low]` `[patch]` blind: README says `before_distant_kin` always blocks with `heirs`, but `distant_kin = excluded` takes precedence with `not_an_heir` — reworded.
  - `[low]` `[patch]` edge: the mirror test silently skips refusals — same fix as the blind mirror row.
  - `[false]` `[reject]` edge: repeated relationships overwrite in the permutation test — same refutation as the blind row.
  - `[medium]` `[patch]` edge: the matrix lacks before/with death — added a `person_status = died_before_or_with` supported row (skipped by the parse test as a family-document status) and the README row.
  - `[low]` `[patch]` edge: husband radd tag and conservation missing on fixed-heir and Algeria fixtures — added both.
  - `[medium]` `[patch]` edge: the immutability test snapshots a dict that `run()` copies — grouped with verification-gap row 3.
  - `[low]` `[patch]` edge: README and VALUE_MATRIX rows differ, and the last open row lacks [TO CONFIRM] — synchronized. The parent restored the UAE sole-spouse supported row, which the patch had dropped.
  - `[low]` `[patch]` verification-gap: no multiple-wives coverage under the new value — added `test_multiple_wives_before_distant_kin` (1/2, 1/2, 0 by person identity across shuffles, radd tags, conservation).
  - `[low]` `[patch]` verification-gap: husband radd evidence unasserted — same fix as the blind husband row.
  - `[medium]` `[patch]` verification-gap: the immutability test observes an input detached from calculation — now snapshots the exact answered document that is parsed and calculated, for all three bequest documents.
  - `[medium]` `[patch]` intent-alignment: matrix completeness diverges (daughter-line rows, before/with death) — same fix as the blind matrix row.
  - `[low]` `[patch]` intent-alignment: the UAE spouse-radd interaction is open in the docstring but not in the matrix — added the `distant_kin_spouse_radd_interaction` OPEN row.
  - `[medium]` `[patch]` intent-alignment: the preservation assertion observes a pre-copy document — same fix as verification-gap row 3.
  - `[false]` `[reject]` intent-alignment: no direct recursion check — `engine/bequest.py` is unchanged by this diff, and Story 15.1's PurityTests in `engine/tests/test_bequest.py` cover non-mutation and non-recursion of hypothetical estates.
  - `[false]` `[reject]` intent-alignment: no full-suite or timing evidence in the diff — the parent ran the full verification suite (499 tests OK); the change adds one constant-time membership check per distant relative, so the 200 ms budget is not affected.

## Design Notes

The new value only changes who goes first. Under `last` a spouse beside distant kin takes the share as if there were no descendant, and the distant kin take the rest. Under `before_distant_kin` an unblocked spouse excludes every distant relative, so the case falls back to the ordinary distribution where the spouse is the only group, and the existing `last` radd branch gives the spouse the remainder. Fixed or residuary heirs other than spouses still block distant kin as before, and with them present the spouse gets no radd.

## Verification

**Commands:**
- `uv run python manage.py test engine presets presentation.tests.test_citations calc.test_engine_parity --noinput --keepdb --parallel 2 --exclude-tag slow` -- expected: all pass

## Auto Run Result

Status: done

**Summary:** Story 17.1 adds a value matrix for the Jordan, UAE and Algeria presets and exactly one new engine value, `spouse_radd = "before_distant_kin"` (Jordan art. 312, [TO CONFIRM]). Under it, an unblocked spouse excludes every distant relative, and a lone spouse takes the remainder by radd. Two candidates turned out to be existing behaviour, each proven by fixtures. The UAE's "distant kin beside a sole spouse" is already how `ranked_classes`/`tanzil_equal` work: husband + daughter's son gives 1/2 and 1/2. The "parent's share, capped at 1/3" reading is `two_pass`, which equals the hand reading on capped and uncapped inputs, while `two_phase` differs when the cap does not bind.

**Files changed:**
- `engine/rule_set.py` -- accept `before_distant_kin` for `spouse_radd`.
- `engine/single.py` -- the spouse-first block in `distant_relative`; the new value takes the radd like `last`.
- `engine/kinship.py` -- the same block in the `_is_blocked` mirror used by relationship options.
- `engine/tests/test_jordan_uae_algeria_rules.py` (new) -- `VALUE_MATRIX` and every I/O matrix fixture (derived, labelled).
- `engine/tests/test_distant_kin.py` -- JO added to the randomized solver/mirror consistency loop.
- `presets/README.md` -- the `spouse_radd` values and the value matrix table.

**Review:** 24 findings, triaged in the log above. 17 rows patched (7 medium, 10 low). They group into 2 medium entries (matrix completeness, input-preservation test) and the low fixes. 0 deferred. 7 rejected: 5 false and 2 low, with reasons in the log. The combined review layers and the patch ran through codex. The codex patch run could not start `uv` in its sandbox, so the parent ran its tests.

**Follow-up review recommended:** false. Patched entries: 0 high, 2 medium, the rest low. Two medium entries were patched, but both were test or documentation coverage gaps, with no engine logic change, and the full suite verified them. No specific unverified risk remains to name, so a follow-up pass is not warranted.

**Verification:** `uv run python manage.py test engine presets presentation.tests.test_citations calc.test_engine_parity --noinput --keepdb --parallel 2 --exclude-tag slow` -- 498 OK after implementation, 499 OK after the review patches. No existing expectation was edited.

**Residual risks:** The Jordan ordering, the UAE class order and spouse-radd interaction, and the UAE art. 240 split remain [TO CONFIRM] at the owner gate (Stories 17.2-17.4). `grandfather_with_siblings = shares` requires `akdariyya = true`, which Story 17.2 must settle for Jordan. No user-facing text was added.
