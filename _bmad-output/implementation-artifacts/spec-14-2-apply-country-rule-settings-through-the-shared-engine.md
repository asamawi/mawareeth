---
title: 'Story 14.2: Apply Country rule settings through the shared engine'
type: 'feature'
created: '2026-12-06'
status: 'done'
baseline_revision: '2cd234e383151c6c1399066501b78b642a2eb942'
review_loop_iteration: 0
followup_review_recommended: true
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-14-context.md'
warnings: ['oversized']
deferred:
  - summary: 'Distant-kin setting and the wife + daughter''s son fixture (Saudi arts. 231–235, family 3 of the spouse-last AC) move to story 14.3.'
    evidence: 'No distant-kin relationship exists in engine/contracts/codes.py RELATIONSHIPS; story 14.3 adds them with their lineage. A distant-kin algorithm cannot be designed or tested before that representation exists, and 14.3''s AC already requires every new relationship to be tested under the SA/LB rule sets of 14.1–14.2.'
    severity: medium
  - summary: >-
      Review (intent-alignment) found that the story's wife + daughter's son fixture (1/4, 3/4) is not tested; it needs the daughter's-son relationship from story 14.3.
    evidence: |-
      engine/contracts/codes.py RELATIONSHIPS has no daughter's-son code, so no Family can express the fixture. 14.3's AC requires every new relationship to be tested under the SA/LB rule sets, including the distant-kin-before-spouse-radd ordering.
    location: >-
      engine/tests/test_country_rules.py
    severity: medium
---

<intent-contract>

## Intent

**Problem:** A Country preset can already override the five School rule values, but the engine has no rule for two departures the Saudi preset needs: a spouse who takes the leftover estate when no other heir can (spouse-last radd), and an explicit no-akdariyya position. Nothing proves that preset values beat the default School in calculation, and no known-answer tests cover Country-shaped rule sets.

**Approach:** Add two rule keys to `engine/rule_set.py` `RULE_SCHEMA` — `akdariyya` (bool) and `spouse_radd` (`excluded` | `last`) — with built-in School values that keep every School answer unchanged. Read them in `engine/single.py` from rule values only. Reject combinations that are not an existing School mode or an SA/LB need. Add known-answer tests that build Country-shaped rule sets through `engine.parse_preset` and run them through `engine.calculate`.

## Boundaries & Constraints

**Always:**
- The engine stays pure and exact: standard library only, `Fraction` arithmetic, no preset-id or country branches, no new engine module per country. Positions are read from `rule_set.rules` values only.
- Every built-in School (`school_rule_set`) gives the same Result as before for every family. School values: `akdariyya` is `False` for hanafi and `True` for maliki/shafii/hanbali/jafari; `spouse_radd` is `excluded` for every School.
- `RuleSet` construction raises `ContractError('invalid_contract', …)` for `grandfather_with_siblings='shares'` with `akdariyya=False` (no School or SA/LB mode shares without akdariyya). `grandfather_with_siblings='blocks'` with either akdariyya value is valid; akdariyya cannot arise then.
- `spouse_radd='last'` applies only when, after fixed shares and residuaries, a remainder is left and the only groups that could take radd are spouse groups. The spouse group(s) then take the whole remainder in proportion. Otherwise radd and every column/step behave exactly as today. A spouse who takes radd is tagged with school rule code `radd` (never `radd_later_scholars`, whose text says "other than a spouse").
- Expectations in the Saudi-shaped tests are research-derived fixtures (comment each: "derived from research [8] art. N; checked at the owner gate"). Never edit an approved School fixture or School known answer to make a Country test pass.

**Never:** no distant-kin setting, algorithm or relationship (deferred to 14.3, see frontmatter); no new relationship, refusal, proof-rule or school-rule code; no catalog/i18n text change; no change to `calc/`; no real SA/LB preset file (14.8/14.9); no Basis, UI, API or snapshot change; no new `SETTING_SCHEMA` key (it stays reserved for Epic 15 Obligatory bequest).

## I/O & Edge-Case Matrix

Rule sets: **SA-shaped** = `parse_preset` with default_school `hanbali` and rules `{grandfather_with_siblings: 'blocks', mushtaraka: False, akdariyya: False, spouse_radd: 'last'}`, each statute-cited.

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| GF excludes brother | SA-shaped; grandfather, brother | grandfather 1, brother 0 (blocked by grandfather); Hanbali School gives 1/2, 1/2 | none |
| No akdariyya | SA-shaped; husband, mother, grandfather, sister | 1/2, 1/3, 1/6, 0; no allocation rule `akdariyya`; Hanbali School still gives its akdariyya answer | none |
| No mushtaraka | SA-shaped and Hanafi-default preset; husband, mother, maternal_brother ×2, brother | 1/2, 1/6, 1/6, 1/6, 0; Maliki/Shafii Schools still share | none |
| Spouse-last, wife + daughter | SA-shaped | wife 1/8, daughter 7/8 (same as Schools) | none |
| Spouse-last, wife alone | SA-shaped | wife 1, unallocated 0, steps include `radd`; wife tagged `radd`; Schools still give 1/4 + unallocated 3/4 | none |
| Spouse-last, husband alone | SA-shaped | husband 1 | none |
| Spouse-last, four wives alone | SA-shaped | each 1/4 | none |
| Spouse-last, spouse + radd heir | SA-shaped; husband, mother | husband 1/2, mother 1/2 (radd to mother only, as Schools) | none |
| Spouse-last, nothing left | SA-shaped; wife, son | wife 1/8, son 7/8; no radd step | none |
| Single setting differs | Hanbali default with only `spouse_radd='last'`, or only `akdariyya=False` + `grandfather_with_siblings='blocks'` | each changes only its distinguishing family | none |
| Unsupported combination | rules `grandfather_with_siblings='shares'`, `akdariyya=False` (direct `RuleSet` or `parse_preset`) | — | `invalid_contract` |
| Unsupported value | `spouse_radd='always'` or a non-bool `akdariyya` | — | `invalid_contract` |
| Later death | SA-shaped; two estates where the second estate is a lone wife | second layer gives the wife the whole inherited share | none |

</intent-contract>

## Code Map

- `engine/rule_set.py:16-22` -- `RULE_SCHEMA` (add `akdariyya: bool`, `spouse_radd: ('excluded', 'last')`). `:65-73` `_school_rules` (add School values). `:52-62` `RuleSet.__post_init__` (add the shares-without-akdariyya check after `_check`). `parse_preset` layers preset rules over School rules: no change beyond the schema.
- `engine/single.py:208-217` -- `is_akdariyya`: also require `self.rules['akdariyya']`. Only reached when `gf_mode` (grandfather shares).
- `engine/single.py:611-643` -- non-gf branch: `radd_groups = [g for g in groups if not g.is_spouse()]` when residual > 0 and no asaba/extra. Under `spouse_radd == 'last'` and no non-spouse group, radd_groups become the spouse groups. Then `spouse_total` (`:640`) must count only spouse groups *outside* radd_groups.
- `engine/single.py:693-718` -- radd columns: the `spouse` branch assumes the spouse is excluded. When the spouse groups are the radd groups, take the `not spouse` path (shorted base = sum of rounded stage parts).
- `engine/single.py:769-789` -- `_tag_school_rules`: radd members that are spouses get `radd`.
- `engine/core.py` -- `evaluate`/`calculate` pass `rule_set.rules` to `solve`; no change expected. `Result.school` stays `rule_set.school` (the default School).
- `engine/tests/test_core.py:285-334` -- `RuleSetTests` (preset helper over `contracts/fixtures/preset/zz-2026-01-01.json`, invalid-preset cases). Extend the invalid cases; keep existing assertions.
- `engine/tests/test_core.py:106-160` -- `KnownAnswerTests` with `family([...])` and `shares(fam, school)` helpers. School known answers stay untouched.
- `presets/registry.py:82-95` -- gate iterates `RULE_SCHEMA`, so the new keys must be cited in every registered version (none in production). Gap-cited values must equal the default School's value: works unchanged.
- `presets/testing/zz/2026-01-01.toml` -- unchecked fixture: add `akdariyya` and `spouse_radd` gap citations (`gap_school = "hanbali"`). `presets/testing/` is exempt from immutability.
- `presets/tests.py:22-30` -- TOML builder used by gate tests; check it derives cited keys from `RULE_SCHEMA` (if it hardcodes the five keys, add the two new ones).
- `presets/README.md:13` -- mentions rule keys generically; list the two new keys only if the file enumerates keys.
- `calc/test_engine_parity.py` -- parity of engine vs legacy `calc` for every School: must still pass untouched.

## Tasks & Acceptance

**Execution:**
- `engine/rule_set.py` -- add the two rule keys, School values and the combination check; update the module docstring if it lists rules. -- Country departures become rule data with School defaults.
- `engine/single.py` -- read `akdariyya` in `is_akdariyya`; implement spouse-last radd in `distribute` (groups, `spouse_total`, columns, steps) and the spouse `radd` tag. -- the only engine behaviour change.
- `presets/testing/zz/2026-01-01.toml`, `presets/tests.py`, `presets/README.md` -- cite the new keys where keys are listed. -- keeps the 14.1 gate and fixture consistent.
- `engine/tests/test_country_rules.py` -- new unittest module: build rule sets with `engine.parse_preset` from the `zz` contract fixture shape (statute-cited overrides), compute with `engine.calculate` over Family contracts (reuse the `family` helper from `test_core.py` by import), and cover every I/O-matrix row. Also assert every School's `akdariyya`/`spouse_radd` value as listed in Always, and, for each Sunni School, hardcoded known answers for the akdariyya family (Hanbali/Maliki/Shafii keep akdariyya: allocation rule `akdariyya`) and wife alone (1/4, unallocated 3/4). Build the later-death row with the helpers in `engine/tests/test_layered.py`. -- known-answer tests per setting and interaction.
- `engine/tests/test_core.py` -- add `akdariyya`/`spouse_radd` bad-value and shares-without-akdariyya cases to `test_invalid_presets`. -- validation.

**Acceptance Criteria:**
- Given the SA-shaped rule set from `engine.parse_preset`, when `engine.calculate` runs grandfather + full brother, then the grandfather gets 1 and the brother 0, and Hanbali `school_rule_set` still gives 1/2 each.
- Given every built-in School, when the existing engine, parity and API suites run, then all pass unchanged and no School fixture or contract fixture under `contracts/fixtures/` or `api/contracts/` is edited.
- Given the purity gate, when it runs, then `engine/` imports only the standard library and nothing in `engine/` mentions a preset id or country code.
- Given a lone wife under a rule set with `spouse_radd='last'`, when calculated, then her share is 1 with a `radd` step and the `radd` school-rule tag; under any School it stays 1/4 with 3/4 unallocated.

## Spec Change Log

## Review Triage Log

### 2026-12-06 — Review pass
- Reviewers: one combined read-only codex call (tier standard) covering blind-hunter, edge-case-hunter, verification-gap, intent-alignment and cross-story-contract (cross-story: no contract shape changed). Review fixes: codex failed (Windows sandbox setup error); the gemini fallback was blocked by the Claude Code permission classifier, so the run did not try hermes/qwen with edit rights and sent the fixes to the step-03 sonnet implementer instead.
- verdicts: 12 findings — high 0, medium 6, low 3, false 3, maybe-false 0
- findings:
  - `[false]` `[reject]` blind: direct `RuleSet` construction now requires the two new keys. By design every rule key is required (`test_a_rule_set_needs_every_rule`); outside `engine/rule_set.py` and tests no code constructs a `RuleSet`.
  - `[low]` `[reject]` blind: the no-akdariyya test changes grandfather blocking and akdariyya together, so it cannot prove the flag is read. `shares` with `akdariyya=False` is rejected at construction, so the flag in `is_akdariyya` is a defensive guard with no reachable distinguishing family; proving it would need a new code path.
  - `[medium]` `[patch]` blind: the spouse-only radd table and denominator are unasserted. Added `test_spouse_radd_table` (lone wife: base 4, radd 1, cells [1, 1]; four wives: base 4, radd 1, correction 4).
  - `[medium]` `[patch]` blind: the spouse `radd` tag test uses a Hanbali default, whose generic tag is already `radd`. Added a Maliki-default spouse-last lone-wife test asserting `radd`.
  - `[false]` `[reject]` edge: direct `RuleSet` callers with pre-change maps (same as blind row 1).
  - `[low]` `[patch]` edge (claim): the Hanafi answer for the akdariyya family is unasserted. Added `test_hanafi_has_no_akdariyya` (1/2, 1/3, 1/6, 0).
  - `[medium]` `[patch]` verification-gap: spouse-only radd table unverified (same root as blind row 3). Same patch.
  - `[medium]` `[patch]` verification-gap: spouse tag cannot distinguish radd positions (same root as blind row 4). Same patch.
  - `[medium]` `[patch]` verification-gap: the owner gate tests would pass if the new keys were skipped. Added `test_new_rule_keys_need_a_citation_and_an_owner_check` in presets/tests.py (missing citation and missing owner check each fail, per key).
  - `[medium]` `[defer]` intent-alignment: the wife + daughter's son fixture is not tested. The relationship does not exist until 14.3 (pre-existing gap in the vocabulary); recorded in frontmatter `deferred`.
  - `[low]` `[reject]` intent-alignment: the no-akdariyya fixture establishes the combined setting, not the flag alone (same as blind row 2).
  - `[false]` `[reject]` intent-alignment: Country pins do not yet reach calculation through Basis resolution, presentation or snapshots. The story's AC places the surface at `engine.calculate`; wiring a Country Basis to calculation is stories 14.4 and 14.6 in the epic order.

## Design Notes

Why rule keys and not settings: `RULE_SCHEMA` keys get School defaults, `parse_preset` already overlays preset values on them, and the 14.1 gate already forces each key to be statute-cited or gap-cited equal to the default School — that is the "explicitly permitted" precedence. `SETTING_SCHEMA` stays for Country-only data with no School counterpart (Epic 15).

Spouse-last radd, wife alone (base 4): stage 1/4; radd base = round(1/4 × 4) = 1; wife column 1 of 1; final 1; steps `base`=4, `radd`=1; no `unallocated` step.

Lebanon needs no new rule: Hanafi default already blocks siblings, has no mushtaraka and excludes the spouse from radd.

## Verification

**Commands:**
- `uv run python -m unittest engine.tests.test_purity engine.tests.test_core engine.tests.test_country_rules engine.tests.test_contracts engine.tests.test_queries engine.tests.test_layered` -- expected: OK
- `uv run python manage.py test presets calc.test_engine_parity api.test_snapshots api.test_contract_codes --noinput --keepdb --parallel 2 --exclude-tag slow` -- expected: all pass
- `uv run python manage.py check` -- expected: no issues

## Auto Run Result

Status: done

**Summary:** Country presets can now set two more rules in the shared engine. `akdariyya` (bool) and `spouse_radd` (`excluded` | `last`) join `RULE_SCHEMA`. The built-in Schools keep their answers: `akdariyya` is false only for Hanafi, and `spouse_radd` is `excluded` everywhere. A rule set where the grandfather shares with siblings but has no akdariyya is rejected with `invalid_contract`. Under spouse-last radd, when only spouses could take the remainder, they take all of it, with the correct radd step, table and `radd` tag. Saudi-shaped known-answer tests run through `parse_preset` and `calculate`: grandfather excludes brother, no akdariyya, no mushtaraka, spouse-last radd, each setting alone, a later death, and invalid values. Distant kin and the wife + daughter's son fixture are deferred to 14.3.

**Files changed:**
- `engine/rule_set.py` — two rule keys, School values and the shares-needs-akdariyya check.
- `engine/single.py` — akdariyya reads its rule; spouse-last radd groups, columns and tag.
- `engine/tests/test_country_rules.py` — new known-answer suite (16 tests).
- `engine/tests/test_core.py` — invalid-preset cases for the new keys.
- `presets/testing/zz/2026-01-01.toml` — gap citations for the new keys.
- `presets/tests.py` — rule keys derived from `RULE_SCHEMA`; gate test for the new keys.

**Review findings breakdown:** 12 findings. Patched: 6 rows in 4 groups (3 medium groups, 1 low). Deferred: 1 (daughter's-son fixture, to 14.3). Rejected: 5 (3 false, 2 low), each with its reason in the triage log.

**Follow-up review recommended:** true. Three medium entries were patched. The unverified risk is how spouse-last radd and the overridden grandfather/mushtaraka rules are presented: proof and school-rule texts still name Schools ("Hanafi school: the grandfather blocks..."), and Country citations replace them only in story 14.5. Patched counts by entry verdict: medium 3, low 1.

**Verification:** `python -m unittest` over engine purity, core, country_rules, contracts, queries and layered: 93 tests OK. `manage.py test presets calc.test_engine_parity api.test_snapshots api.test_contract_codes --keepdb --parallel 2 --exclude-tag slow`: 55 tests OK (1 skipped). `manage.py check`: no issues. The matrix audit found every I/O row covered by a passing test.

**Residual risks:** The full calc+api suite was not run here (the driver runs it per batch). Research-derived Saudi expectations are unchecked until the owner gate (14.8).
