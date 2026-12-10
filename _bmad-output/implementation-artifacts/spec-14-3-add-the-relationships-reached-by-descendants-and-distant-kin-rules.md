---
title: 'Story 14.3: Add the relationships reached by descendants and distant-kin rules'
type: 'feature'
created: '2026-12-06'
status: 'done'
baseline_revision: '58fd7da872ecbe9f99c244d381494f84ebe2f480'
review_loop_iteration: 0
followup_review_recommended: true
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-14-context.md'
warnings: ['oversized', 'multiple-goals']
deferred:
  - summary: >-
      A flat add can record a second maternal grandfather after the first is marked predeceased, while placement correctly withholds one.
    evidence: |-
      The flat heir_options and add path count living estate heirs only for every once-only relative (father, mother, grandfather...), while queries.placement_options also counts died_before_or_with persons in estate 1. The new code follows the existing pattern; the gap is pre-existing for all SECOND_OF relatives.
    location: >-
      api/anonymous_case.py:345-358, engine/queries.py:133-150
    severity: medium
  - summary: >-
      Later-death lineage derivation ignores recorded parent_of edges, so a positioned child of a daughter (or son) who dies later is offered as an optional relative instead of being linked.
    evidence: |-
      api/kinship.py derive works from relationship paths only ("unnamed descending branches are never presumed equal") and never reads case edges; the same happens for a son's positioned children. Pre-existing design, now reached by more codes.
    location: >-
      api/kinship.py:108-188, api/anonymous_case.py:916
    severity: medium
  - summary: >-
      Rolling the application back after saves that carry the new relationship IDs can make those cases unreadable (schema 2) or drop heirs (schema 1) on the previous image.
    evidence: |-
      mawareeth/release_gates.py compares reader schema numbers only; the previous whitelist and parse_family reject unknown relationship codes. Any vocabulary addition hits this; a vocabulary-aware rollback check is needed before release.
    location: >-
      mawareeth/release_gates.py:32-59, api/snapshots.py:110-135
    severity: medium
  - summary: >-
      presentation.compare.outcome builds the default School's rule set for a Country basis, so a tanzil preset would present a School refusal labelled as Country.
    evidence: |-
      Pre-existing: Country bases do not reach calculation yet; wiring a Country Basis through presentation is stories 14.4/14.6.
    location: >-
      presentation/compare.py:22-32
    severity: medium
  - summary: >-
      Draft, shared and received report clients discard the 409 refusal reason, so a PDF request refused after the case changed shows a generic unavailable state.
    evidence: |-
      web/src/api/case.ts:1222-1224, shares.ts:87-96 and invites.ts:85-94 drop `reason` for every refusal code; pre-existing, not specific to distant_kin_unsupported.
    location: >-
      web/src/api/case.ts:1222
    severity: low
---

<intent-contract>

## Intent

**Problem:** The relationship list has 23 codes. It cannot express a daughter's children, the maternal grandfather, a son's line below the grandchildren, or the distant kin (*dhawu al-arham*) that the Saudi three-class rule and Hanafi distant-kin rules reach. Story 14.2 deferred the distant-kin setting and the wife + daughter's son fixture to this story.

**Approach:** Add 8 relationship codes end to end: contracts, engine, API whitelist and lineage paths, catalog terms, and the web editor and tree. Teach the engine:
- Sunni rules for the third generation of the son's line.
- A `distant_kin` rule key: `refused` for every School, `tanzil_equal` for the Saudi-shaped rule set (arts. 232–236).

Distant kin who would inherit under a School give a typed refusal. They never get numbers the engine cannot back.

## Boundaries & Constraints

**Always:**
- **New codes** (gender, lineage path for `api/kinship.py PATHS`, anchor `(anchor, link)`, tree line):
  - `maternal_grandfather`: male, `mf`, `(mother, parent)`, grandparents line.
  - `son_of_daughter`: male, `ds`, `(daughter, child)`, grandchildren line.
  - `daughter_of_daughter`: female, `dd`, `(daughter, child)`, grandchildren line.
  - `son_of_son_of_son`: male, `sss`, `(son_of_son, child)`, new sixth line.
  - `daughter_of_son_of_son`: female, `ssd`, `(son_of_son, child)`, new sixth line.
  - `paternal_aunt`: female, `ffd`/`fmd` (father's full sister), `(grandfather, child)`, parents line.
  - `maternal_uncle`: male, `mfs`/`mms` (mother's full brother), `(maternal_grandfather, child)` and `(maternal_grandmother, child)`, parents line.
  - `maternal_aunt`: female, `mfd`/`mmd`, the same anchors as `maternal_uncle`, parents line.
  - Append the codes to `RELATIONSHIPS`; keep existing order and codes.
  - `maternal_grandfather` comes once: add it to `SECOND_OF` as `second_maternal_grandfather`.
- **Distant-kin set and classes.** The distant kin are `son_of_daughter`, `daughter_of_daughter`, `maternal_grandfather`, `paternal_aunt`, `maternal_uncle` and `maternal_aunt`. Each sits in one class with a place and a degree:
  - descendants: `son_of_daughter`, `daughter_of_daughter`; place = their daughter; degree 2.
  - fatherhood: `paternal_aunt`; place = father; degree 3.
  - motherhood: `maternal_grandfather` (degree 2) and `maternal_uncle`, `maternal_aunt` (degree 3); place = mother.
  - A daughter's child's place is the daughter it has a `parent_of` edge from. A daughter's child with no such edge shares one virtual daughter with the other unlinked daughter's children.
- **When distant kin are blocked.** If any ordinary heir other than a spouse is unblocked, every distant relative is blocked, with new `BLOCKED_BY` code `heirs`. This holds in every rule set.
- **New rule key** `distant_kin` in `engine/rule_set.py RULE_SCHEMA`, with values `('refused', 'tanzil_equal')`.
  - Every School has `refused`.
  - Under `refused`, if a distant relative is not blocked, the whole Result is refused with new `REFUSAL_REASONS` code `distant_kin_unsupported`. This applies in any layer, and no partial result is returned.
- **`tanzil_equal`** (only spouses and distant kin remain):
  1. A spouse takes its no-descendant share: husband 1/2, wives 1/4 together.
  2. Inside each class, only the lowest degree stays. Farther members are blocked with new `BLOCKED_BY` code `nearer_distant_kin`.
  3. Build a virtual family: one `daughter` per daughter place, plus `father` and/or `mother` if those places have members. Solve it with the same rules and no spouse.
  4. Each place gets (1 − spouse share) × its virtual fraction. Its members split that equally, with no 2:1 for males.
  5. Distant kin come before spouse radd: `spouse_radd='last'` applies only when no distant relative inherits.
  6. Each allocation has proof rule `distant_kin` (allocation kind `residue`) and a new condition: `in_place_of_daughter`, `in_place_of_father` or `in_place_of_mother`.
  7. The Result has exact allocations and no `unallocated`. The integer table may be `None` if `parse_result` accepts that. Do not add a step code.
- **Son's line, all Sunni Schools alike.** "Higher" means a nearer generation.
  - `son_of_son_of_son` is blocked by `son` or `son_of_son`; otherwise he is a residuary.
  - `daughter_of_son_of_son`:
    1. Blocked by `son` or `son_of_son`.
    2. Otherwise residuary with `son_of_son_of_son` (2:1).
    3. Otherwise 1/2 alone or 2/3 for several, when there is no higher female.
    4. Otherwise 1/6 (completing 2/3) when the higher females are exactly one daughter or exactly one `daughter_of_son` with no daughter.
    5. Otherwise blocked.
  - `daughter_of_son` who would be blocked by two or more daughters becomes a residuary with `son_of_son_of_son` (the "blessed relative").
  - Male-descendant facts include `son_of_son_of_son`. Female-descendant facts include `daughter_of_son_of_son`.
  - Add proof conditions and blocked-by codes only where no existing code fits, for example `with_daughter_of_son`, `with_son_of_son_of_son`, `son_of_son`.
- **Predeceased marker.** `died_before_or_with` persons stay anchors and never receive a share. No Obligatory-bequest arithmetic.
- **`engine/kinship.py` mirrors `single.py`** for every new code, including `nearer_distant_kin` under `tanzil_equal`, so `test_solver_consistency` keeps passing.
- **Catalog text.** Every new relationship, proof, refusal and kinship code gets text in ar/en/fr with `review: pending`. Run `node web/scripts/i18n.mjs --write`. Record the new text in `deferred-work.md` for native review.
- **Fixture comments.** Expectations are derived fixtures. Comment each: "derived from research [8] arts. 232–236; membership [TO CONFIRM] at the owner gate".

**Never:**
- No Hanafi qaraba, ranked 2:1 or 4-class arithmetic; no half-blood aunts or uncles, siblings' children as distant kin, or deeper daughter lines. Those are a handoff to Epics 15/17: record it in `deferred-work.md`.
- No Obligatory bequest.
- No new Family model, table or migration. Do not bump the family contract version.
- No edits to approved School fixtures or known answers.
- No preset-id or country branches in `engine/`.
- No Basis/UI Country selection (14.4), citations (14.5) or real SA/LB preset (14.8/14.9).
- No fiqh tables in the browser.

## I/O & Edge-Case Matrix

The SA-shaped rule set is 14.2's (`test_country_rules.py`) plus `distant_kin='tanzil_equal'`.

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Wife + daughter's son, SA | wife, son_of_daughter (edge from predeceased daughter) | 1/4, 3/4 (rule `distant_kin`) | none |
| Same family, each School | Hanafi/Maliki/Shafii/Hanbali | — | refused `distant_kin_unsupported` |
| Daughter's son + daughter's daughter of the same daughter, SA | — | 1/2 each | none |
| Children of two daughters, SA | d1→son_of_daughter, d2→daughter_of_daughter ×2 | 1/2; 1/4 each | none |
| Cross-class, SA | daughter_of_daughter, maternal_grandfather | 3/4, 1/4 | none |
| Nearer in class, SA | maternal_grandfather, maternal_uncle, maternal_aunt | 1, 0 (`nearer_distant_kin`), 0 | none |
| Fatherhood + motherhood, SA | paternal_aunt, maternal_uncle | 2/3, 1/3 | none |
| Distant kin blocked | mother + maternal_uncle; daughter + son_of_daughter | uncle 0 (`heirs`), mother 1; daughter 1, son_of_daughter 0 | Schools give the same, with no refusal |
| Spouse-last radd after distant kin, SA | husband, paternal_aunt | 1/2, 1/2 (no spouse radd) | none |
| Great-grandson | son_of_son_of_son, daughter | 1/2 each (daughter 1/2, him residue) | every Sunni School |
| Blocked great-grandchild | son_of_son, son_of_son_of_son, daughter_of_son_of_son | 1, 0, 0 | every Sunni School |
| Great-granddaughter completes 2/3 | daughter, daughter_of_son_of_son, father | 1/2, 1/6, 1/3 | every Sunni School |
| Great-granddaughter blocked | daughter ×2, daughter_of_son_of_son, brother | 1/3, 1/3, 0, 1/3 | every Sunni School |
| Blessed relative | daughter ×2, daughter_of_son, son_of_son_of_son | 1/3, 1/3, 1/9, 2/9 | every Sunni School |
| Second maternal grandfather | add maternal_grandfather twice | — | `second_maternal_grandfather` impossible, no mutation |
| Ja'fari | any new code | — | existing `school_not_supported` (not a KeyError) |
| Save/reopen | case with every new code and lineage edges | identical persons, edges and relationships after the schema-2 round trip | none |

</intent-contract>

## Code Map

- `contracts/codes.json`, `engine/contracts/codes.py:5-15`, `web/src/contracts/codes.ts:6` -- the three equal copies of RELATIONSHIPS, REFUSAL_REASONS, PROOF_RULES, PROOF_CONDITIONS and BLOCKED_BY. Tests: `engine/tests/test_contracts.py:198`, `web/src/contracts/contracts.test.ts:74`, `api/test_contract_codes.py:18`.
- `engine/kinship.py` -- `RELATIONSHIP_GENDERS:25`, `SECOND_OF:5`, `LATER_BLOCKERS:128`, `_is_blocked:140`, `_facts:190` (hardcoded key list), `BLOCKABLE:203`, `blocked:210` (returns empty for jafari).
- `engine/placement.py:15-30` -- `ANCHORS`. Add `daughter`, `son_of_son`, `maternal_grandfather` and `maternal_grandmother` anchors and the new candidates. Update the docstring, which says daughters' children are absent.
- `engine/single.py`:
  - `MALE:21`, `FIQH_ORDER:27`.
  - `Case.count/has:134-138`; `has_male_descendent:140`; `has_female_descendent:143`; `live_counts:177`.
  - `quote_*:231-503`: `quote_son_of_son:356`, `quote_daughter_of_son:363`.
  - `classify:222`; `distribute:520-768`. Residue and radd-group selection is at `:611-631`; plug distant kin in at the `residual > 0` branch, before the `spouse_radd=='last'` fallback.
  - `_tag_school_rules:771`; `solve:~800` (raises `Refused`, caught at `core.py:157`).
  - Keep distant kin out of `live` (they are always blocked when an ordinary heir exists), so `is_mushtaraka_family:187` and `is_akdariyya:210` are not affected.
- `engine/core.py` -- `KINDS:21` (rule → allocation kind; add `distant_kin: 'residue'`). `_refused:73`. The `evaluate:123` gender check at `:131` raises KeyError for unknown codes. Grouping daughter's children by `parent_of` edge needs `family.edges`, which reaches `_solve_estate:90`. Pass the grouping to `single.solve` as data (for example `(person, relationship, place)` tuples), not as edges.
- `engine/rule_set.py` -- `RULE_SCHEMA`, `_school_rules` (add `distant_kin`). `presets/testing/zz/2026-01-01.toml`: add a gap citation for `distant_kin`. `presets/tests.py` derives keys from RULE_SCHEMA.
- `engine/proof.py:18-54` -- `RELATIONSHIPS` gate (`:30`) and `VERSES` (`:22`): add the new codes, with no verses for distant kin.
- `engine/contracts/result.py:87-91,148-152` and `presented.py:213-219,259` -- code validation; check a `distant_kin` Result with a `None` table parses.
- `engine/tests/test_queries.py` -- `:113` runs every code in a later estate; `:203` checks `RELATIONSHIP_GENDERS` order equals codes; `:223` checks anchors; `:296-325` `test_solver_consistency`. `engine/tests/test_core.py:13` has the `FEMALE` set; add the new female codes.
- `api/anonymous_case.py:31-57` -- `RELATIONSHIPS` (code → gender) whitelist. `api/contracts/interview.json` -- relationships in the same order, plus `errorCodes.relationship` gaining `second_maternal_grandfather`.
- `api/kinship.py:8-21` -- `PATHS` (`api/tests.py:3411` checks it covers RELATIONSHIPS).
- `api/preview.py:30-54` -- `HEIR_CLASSES`. Legacy calc has no class for the new codes, so change the tests that require full coverage (`api/tests.py:1850,1863`, the HeirRulesEngine parity loops `:2009-2100`) to cover only the legacy codes. Keep the legacy entries.
- `api/tests.py:719,735` -- count 23 and interview order. `api/test_heir_rules_engine.py:12`. `api/contracts/heir-options-fixtures.json` -- regenerate with the existing generator or test helper; check `room`/`blocked` deltas only for new codes.
- `api/snapshots.py:110-170` -- the schema-2 encoder/decoder is data-driven. Add a round-trip test.
- `i18n/terms/{ar,en,fr}.json` -- `relationship.<code>` and proof/refusal keys, following the existing key names (for example `proof.condition.with_son_of_son` at ar.json:200). Validators: `i18n/tests.py:35` and `web/src/i18n/validate.ts:72`. Generated: `web/src/i18n/catalog.generated.ts`. `i18n/glyphs.py` -- the PDF glyph check must cover the new Arabic text.
- `web/src/api/case.ts:14-38,110` -- `RELATIONSHIP_IDS` and `KINSHIP_CODES`. `web/src/i18n/messages.ts:22` -- `RELATIONSHIPS` plus `fieldErrors.relationship.second_*` per locale (`:578,:965,:1355`).
- `web/src/interview/tree.ts:11-40` -- `LINES` and `LINES_ABOVE`. Add a sixth line; the deceased stays between lines 2 and 3. `web/src/interview/relatives.ts:14-35` -- `ADD_GROUPS` (new codes fall into "more"; put daughter's children with children).
- Web tests: `answers.test.ts:121,167,406-410,472`, `tree.test.ts:70-98`, `relatives.test.ts:25`, `relationship-fields.test.tsx:107`.
- `calc/` -- legacy; do not add new codes to it. `calc/test_engine_parity.py` must pass unchanged.

## Tasks & Acceptance

**Execution:**
- `contracts/codes.json`, `engine/contracts/codes.py`, `web/src/contracts/codes.ts` -- add the 8 relationships and the new refusal, proof-rule, condition and blocked-by codes. -- one vocabulary.
- `engine/rule_set.py`, `presets/testing/zz/2026-01-01.toml` -- add the `distant_kin` rule key, School value `refused`, and a gap citation. -- setting deferred from 14.2.
- `engine/single.py`, `engine/core.py`, `engine/proof.py` -- son's-line generation 3, distant-kin blocking, refusal and `tanzil_equal`, with place grouping from edges. -- calculation.
- `engine/kinship.py`, `engine/placement.py` -- mirror the blocking and add anchors. -- admissibility from one place.
- `engine/tests/test_distant_kin.py` (new) -- every matrix row, under each Sunni School and the SA-shaped rule set, plus a Hanafi-default (LB-shaped) rule set that gives the School answers. Add a later-death case where the second estate has distant kin. Extend `test_core.py` `FEMALE` and the invalid-preset `distant_kin` value case. -- known answers.
- `api/anonymous_case.py`, `api/contracts/interview.json`, `api/kinship.py`, `api/preview.py` plus API tests and fixtures -- whitelist, paths, kinship error, regenerated heir options, and a snapshot round-trip test. Add a positioned-add test for a daughter's child at a predeceased daughter, a maternal grandfather at the mother, and a great-grandson at a son_of_son. -- the command service accepts the new codes with no partial mutation.
- `i18n/terms/*.json`, `web/src/i18n/catalog.generated.ts`, `web/src/i18n/messages.ts`, `web/src/api/case.ts`, `web/src/interview/tree.ts`, `web/src/interview/relatives.ts`, plus web unit tests -- labels and editor or tree support. -- the editor adds and renders the new relatives.
- `_bmad-output/implementation-artifacts/deferred-work.md` -- record the native-review text, the Epics 15/17 handoff, and the depth limit (generation 3 of the son's line follows the 5→6 tree lines; deeper generations are a handoff).

**Acceptance Criteria:**
- Given the extended codes, when the engine, contract, API, i18n and web unit suites run, then every copy of the vocabulary agrees and every new code has non-empty ar/en/fr labels.
- Given a Case through `POST case/heirs/` with `anchor`, when a daughter's child is added at a predeceased daughter, then the response's persons, edges, placement and preview reflect it. When an impossible add is tried (a second maternal grandfather, or a wrong-gender anchor), then the Case revision is unchanged.
- Given every existing School fixture, parity and known-answer test, when they run, then they pass unedited.
- Given the purity gate, when it runs, then `engine/` stays standard-library only with no country or preset id.

## Spec Change Log

## Review Triage Log

### 2026-12-06 — Review pass
- Reviewers: one combined read-only codex call (tier deep, diff 213 kB) covering blind-hunter, edge-case-hunter, verification-gap, intent-alignment and cross-story-contract. Patches went to the step-03 sonnet implementer (more than 3 files).
- verdicts: 56 findings — high 0, medium 18, low 36, false 2, maybe-false 0
- findings:
  - `[low]` `[reject]` blind: a grandchild with edges from two daughters takes the first edge's place. A person cannot have two mothers, and neither the API nor derive records it. A guard adds a branch for an unreachable family.
  - `[medium]` `[patch]` blind: a later estate misses the later deceased's own daughters (stored as `daughter_of_son`) and pools their branches. `_places` is now estate-relative: layer `daughter` heirs plus female persons with a `parent_of` edge from `estate.deceased`, and root daughters only in estate 1. Added `test_later_estate_places_follow_the_later_deceaseds_own_daughters` (1/2, 1/4, 1/4).
  - `[low]` `[reject]` blind: linked and unlinked daughter's children get separate virtual daughters. The spec chose this (unlinked children share one virtual daughter); changing it would mean editing this build's spec.
  - `[medium]` `[defer]` blind: a flat add records a second maternal grandfather after the first is predeceased. This pattern already exists for every once-only relative; deferred.
  - `[medium]` `[defer]` blind: when a daughter dies later, her recorded child becomes an optional relative. derive never reads edges, for the son's line too; deferred.
  - `[low]` `[patch]` blind: when a daughter's child dies later, derive never proposes the deceased's spouse as maternal grandparent. The spouse branch now maps daughter's children to `maternal_grandfather`/`maternal_grandmother`; covered by `test_a_daughters_child_gets_siblings_and_a_maternal_grandparent`.
  - `[medium]` `[patch]` blind: daughter's children who die later cannot be linked as full siblings (only maternal or none was offered). They now get {full, maternal, none}; same test.
  - `[medium]` `[defer]` blind: an application rollback cannot read the new IDs (schema 2) or drops those rows (schema 1). The release-gate vocabulary check is missing for any vocabulary addition; deferred.
  - `[low]` `[reject]` blind: every tanzil beneficiary gets the same `in_place_of_daughter` condition whatever the branch. Tanzil is test-only until 14.8, and proof citations are 14.5. Carrying the branch would add proof parameters.
  - `[low]` `[patch]` blind: api/tests.py:1691 unioned `distant_kin_unsupported` into the fixture reasons. The union is removed, so the fixture must now supply it.
  - `[low]` `[reject]` edge: two candidate daughters (same as blind row 1).
  - `[medium]` `[patch]` edge: a later deceased's daughters have different root codes (same root cause as blind row 2). Same patch.
  - `[medium]` `[patch]` edge: a root daughter is wrongly used as a place in a later estate (same root cause as blind row 2). Same patch.
  - `[low]` `[reject]` edge: known and unknown branches are mixed (same as blind row 3).
  - `[medium]` `[defer]` edge: a flat add after a predeceased maternal grandfather (same as blind row 4).
  - `[medium]` `[defer]` edge: a recorded child becomes optional when the daughter dies later (same as blind row 5).
  - `[low]` `[patch]` edge: the later estate omits the maternal grandfather (same as blind row 6). Same patch.
  - `[medium]` `[patch]` edge: full siblings through a daughter (same as blind row 7). Same patch.
  - `[medium]` `[defer]` edge: a pre-change reader opens new IDs (same as blind row 8).
  - `[false]` `[reject]` edge (claim): the positioned-add response has no preview. The command never returned a preview; the accepted revision's preview comes from the preview GET, which reflects the new heir.
  - `[false]` `[reject]` edge (claim): the legacy sweeps exclude the new codes. Legacy calc has no class for them by design (Code Map), and engine `test_solver_consistency` sweeps every code.
  - `[low]` `[patch]` edge (claim): the son's-line cases did not run under SA/LB rule sets. `test_every_sunni_school` now also runs them under SA and LB.
  - `[medium]` `[patch]` verification-gap: no test for later-estate daughter branches (same root cause as blind row 2). Covered by the new layered test.
  - `[medium]` `[defer]` verification-gap: no cardinality test after the first grandfather is predeceased (same as blind row 4).
  - `[medium]` `[defer]` verification-gap: no derivation test for a daughter who dies later (same as blind row 5).
  - `[low]` `[patch]` verification-gap: no successful preview body with a new relationship and condition. Added `PreviewTests.test_a_served_preview_carries_a_new_relationship_and_condition`.
  - `[low]` `[patch]` verification-gap: tanzil was presented only under a School basis. Added `test_a_country_basis_round_trips_with_a_null_table` (ar, en, fr).
  - `[medium]` `[defer]` verification-gap (other): the rollback reader is untested with the new vocabulary (same as blind row 8).
  - `[low]` `[reject]` intent-alignment: the son's line stops at generation 3, not "any depth". Heirs at great-great-grandchild depth are rare; the limit follows the tree lines and is a recorded handoff. A generic depth model would be a new Family model.
  - `[low]` `[reject]` intent-alignment: the tests exercise engine, command and codec surfaces rather than the full editor flow. The editor reads the served placement and the catalog (data-driven); web unit tests cover lists, labels and tree lines; the epic e2e gate reruns the editor specs at epic close.
  - `[medium]` `[defer]` cross-story: the schema-1 rollback reader drops new-ID rows (same as blind row 8).
  - `[medium]` `[defer]` cross-story: the schema-2 rollback reader rejects new IDs (same as blind row 8).
  - `[low]` `[reject]` cross-story: the legacy switch-gate reference cannot take new codes. Legacy calc gets no new codes by design, and the gate's corpus is built from legacy classes.
  - `[medium]` `[defer]` cross-story: the Country outcome builder uses the default School's rule set. This predates the change; Country Basis wiring is 14.4/14.6.
  - `[low]` `[defer]` cross-story: the draft report client discards the 409 reason. This predates the change and affects every refusal code.
  - `[low]` `[defer]` cross-story: the shared report client discards the 409 reason (same root cause).
  - `[low]` `[defer]` cross-story: the received report client discards the 409 reason (same root cause).
  - `[low]` `[patch]` cross-story gap: selected-School `available`, single estate. Covered by the new served-preview test.
  - `[low]` `[reject]` cross-story gap: compare agreement, single estate. The parsers read the vocabulary from codes.ts, which the equality test pins, and the reviewer's probe passed these bodies. A fixture per envelope is not worth adding.
  - `[low]` `[reject]` cross-story gap: selected `available`, later estate. Same reason.
  - `[low]` `[reject]` cross-story gap: compare agreement, later estate. Same reason.
  - `[low]` `[reject]` cross-story gap: `choose_school`, single estate. Same reason.
  - `[low]` `[reject]` cross-story gap: `choose_school`, later estate. Same reason.
  - `[low]` `[reject]` cross-story gap: compare `unavailable`, single estate. Same reason; the Python presentation test covers all_refused.
  - `[low]` `[reject]` cross-story gap: selected `unavailable`, later estate. Same reason.
  - `[low]` `[reject]` cross-story gap: compare `unavailable`, later estate. Same reason.
  - `[low]` `[reject]` cross-story gap: decorated Case after a write or reopen. Same reason; the server command, snapshot and heir-options fixtures cover the new values.
  - `[low]` `[reject]` cross-story gap: direct and bulk duplicate errors. `KINSHIP_CODES` and the messages tests pin `second_maternal_grandfather`.
  - `[low]` `[reject]` cross-story gap: a later-death question with a new choice. `parseQuestions` is vocabulary-driven (probe passed).
  - `[low]` `[reject]` cross-story gap: the shared view wrapper with the new refusal. Same reason as the compare-agreement gap.
  - `[low]` `[reject]` cross-story gap: the received view wrapper with the new refusal. Same reason.
  - `[low]` `[reject]` cross-story gap: report 409 with the new reason. The shared helper is reason-agnostic.
  - `[low]` `[reject]` cross-story gap: Family/Result/Comparison interchange fixtures. Python round-trips cover them; the TS parsers are vocabulary-driven.
  - `[low]` `[patch]` cross-story gap: Country-basis PresentedResult with tanzil. Covered by the new Country-basis test.
  - `[low]` `[reject]` cross-story gap: a preset document with explicit `tanzil_equal`. The real SA preset is 14.8, and the rule key is schema-validated.
  - `[low]` `[reject]` cross-story gap: capacity sample. The harness parses through the same strict parsers; there is no capacity scenario for these families.

## Design Notes

Why School `refused` and not unallocated or computed: the epic enables only SA/LB-required settings and existing School modes. No School has a distant-kin mode today, and unsupported values must refuse without numbers. Lebanon (Hanafi default) therefore refuses as Hanafi does, which matches 14.9's "match the existing Hanafi corpus".

Tanzil by virtual family reuses the solved engine for the placed heirs, so cross-class co-inheritance comes from existing fixed-share and radd rules. Example (daughter_of_daughter + maternal_grandfather): the virtual family is daughter + mother, which gives 3/4 and 1/4 after radd.

## Verification

**Commands:**
- `uv run python -m unittest engine.tests.test_purity engine.tests.test_core engine.tests.test_country_rules engine.tests.test_distant_kin engine.tests.test_contracts engine.tests.test_queries engine.tests.test_layered` -- expected: OK
- `uv run python manage.py test presets i18n calc.test_engine_parity api.test_snapshots api.test_contract_codes api.test_heir_rules_engine api.test_case_commands api.tests --noinput --parallel 2 --exclude-tag slow` -- expected: all pass
- `cd web && node scripts/i18n.mjs && npx vitest run` -- expected: no drift; all pass
- `cd web && npx tsc --noEmit` -- expected: no errors
- `uv run python manage.py check` -- expected: no issues

## Auto Run Result

Status: done

**Summary:** Eight new relationships work end to end: `maternal_grandfather`, `son_of_daughter`, `daughter_of_daughter`, `son_of_son_of_son`, `daughter_of_son_of_son`, `paternal_aunt`, `maternal_uncle` and `maternal_aunt`. They are in the contracts, engine, API whitelist and lineage paths, the ar/en/fr catalog, and the web editor's lists and tree, which has a new sixth generation line.
- **Son's line:** the engine computes generation 3 the same way in every Sunni School, including the "blessed relative" case.
- **Distant kin:** a new `distant_kin` rule key is `refused` for every School. When distant kin would inherit, the whole Result refuses with `distant_kin_unsupported`. Otherwise they are blocked by `heirs`.
- **Saudi-shaped rules:** the test-only `tanzil_equal` value places each relative at the daughter, father or mother, and lets the nearer relative in a class win. It solves a virtual family with the existing engine and splits each place equally, before any spouse radd. Wife + daughter's son gives 1/4 and 3/4.
- **Predeceased people:** they stay anchors and get no share. There is no Obligatory bequest.

**Files changed:**
- `contracts/codes.json`, `engine/contracts/codes.py`, `web/src/contracts/codes.ts` — new relationship, refusal, proof-rule, condition and blocked-by codes.
- `engine/single.py`, `engine/core.py`, `engine/kinship.py`, `engine/placement.py`, `engine/proof.py`, `engine/rule_set.py` — son's line generation 3, distant-kin blocking, refusal and tanzil, estate-relative places, mirrored blocking, anchors.
- `engine/tests/test_distant_kin.py` (new), `engine/tests/test_core.py`, `engine/tests/test_queries.py` — known answers and consistency.
- `api/anonymous_case.py`, `api/kinship.py`, `api/contracts/interview.json`, `api/contracts/heir-options-fixtures.json`, `api/contracts/preview-fixtures.json`, `api/contracts/preview-presented-fixtures.json` — whitelist, lineage paths and derivation, kinship error, fixtures.
- `api/tests.py`, `api/test_case_commands.py`, `api/test_snapshots.py`, `api/test_contract_codes.py` — counts, positioned adds, derivation, served preview, schema-2 round trip.
- `calc/proof.py`, `calc/schools.py` — vocabulary lists that contract tests compare with codes.json (no calculation change; parity unchanged).
- `i18n/terms/{ar,en,fr}.json`, `i18n/copy-review.json`, `web/src/i18n/catalog.generated.ts`, `web/src/i18n/messages.ts` — labels (`review: pending`). Changing the group hashes moved three existing review records back to pending (texts unchanged).
- `presentation/tests/test_distant_kin.py` (new) — School refusal and Country-basis tanzil presentation.
- `web/src/api/case.ts`, `web/src/interview/tree.ts` and web tests — relationship ids, kinship code, sixth tree line.
- `presets/testing/zz/2026-01-01.toml` — `distant_kin` gap citation.
- `_bmad-output/implementation-artifacts/deferred-work.md`, epic-12 review packet and checklist — native-review text, the Epics 15/17 handoff, the depth limit, regenerated review packet.

**Review findings breakdown:** 56 findings.
- **Patched:** 7 entries. 2 are medium: estate-relative daughter places, and full siblings through a daughter. 5 are low: maternal grandparent derivation, the fixture union, son's line under SA/LB, the served preview test and the Country-basis presentation test.
- **Deferred:** 5 entries, listed in frontmatter. These are flat-add cardinality after a predeceased relative, derivation ignoring recorded edges, the rollback reader vocabulary, the Country outcome builder, and report clients dropping the 409 reason.
- **Rejected:** 2 false and 24 low. Each reason is in the triage log.

**Follow-up review recommended:** true. Two medium entries were patched. The unverified risk is the estate-relative tanzil place resolution and the new derive branches for daughter's children. Both were patched after the review pass, and no reviewer has looked at them since. Patched counts by entry verdict: medium 2, low 5.

**Verification:**
- Engine unittest over purity, core, country_rules, distant_kin, contracts, queries and layered: 117 OK.
- `manage.py test presets i18n presentation calc.test_engine_parity api.test_snapshots api.test_contract_codes api.test_heir_rules_engine api.test_case_commands api.tests --parallel 2 --exclude-tag slow`: 588 OK (1 skipped). The spec command's `--keepdb` was dropped; this change adds no migration.
- `node web/scripts/i18n.mjs`: no drift. `npx tsc --noEmit`: exit 0. `manage.py check`: no issues.
- The spec's `npx vitest run` is the wrong runner for this repo: it picks up the Playwright specs and fails to load them. The project's unit runner `npm test` gives 1004/1004 pass.
- Matrix audit: every I/O row has a passing test in `engine/tests/test_distant_kin.py` or `api/test_case_commands.py`/`api/test_snapshots.py`.

**Residual risks:**
- The tanzil class membership, degrees and expectations are derived and `[TO CONFIRM]` until the owner gate in 14.8.
- New ar/en/fr text needs native review.
- The slow-tagged sweeps and the full calc+api suite were not run here; the driver runs them per batch.
- Playwright e2e was not run; the epic gate runs it at epic close.
