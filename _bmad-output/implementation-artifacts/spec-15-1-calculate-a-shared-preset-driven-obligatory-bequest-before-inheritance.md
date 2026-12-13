---
title: 'Calculate a shared preset-driven Obligatory bequest before inheritance'
type: 'feature'
created: '2026-12-11'
status: 'done'
baseline_revision: '2cf5d503d30c60dffa1b342dece501fd1a5638ae'
review_loop_iteration: 0
followup_review_recommended: true
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-15-context.md'
warnings: [oversized]
deferred:
  - summary: >-
      A descendant with no parent_of edge to a predeceased child is silently left out of every branch and gets zero.
    evidence: |-
      maybe-false: engine/bequest.py builds branches only from parent_of edges. Settle by checking whether any saved or
      legacy Case can hold a son_of_son/daughter_of_son with a predeceased son but no connecting edge (the 14.3 positioned
      add always creates the edge).
    location: >-
      engine/bequest.py:179
    severity: medium (unverified)
  - summary: >-
      Bequest results are not yet presentable: presenter, citations adapter, web preview parser, Interview rows, Full results proof, PDF and the scholars' table do not understand bequest rows (Story 15.3).
    evidence: |-
      presentation/present.py:175-202 raises KeyError for a bequest-only beneficiary; presentation/citations.py:55-71 gap-cites
      bequest rows; web/src/api/case.ts:1308-1331 rejects an extra person id; web/src/interview/preview.ts:115-158 drops kind;
      reports/report.py:60-82 and the ordinary table still show the paid beneficiary as blocked. Unreachable today: no
      bequest-enabled preset is eligible or in presets/testing. No served Country fixture carries a bequest envelope.
    location: >-
      presentation/present.py:175
    severity: medium
  - summary: >-
      The snapshot v2 decoder would drop a no-relationship spouse of a predeceased child (Stories 15.2/15.5 spouse input).
    evidence: |-
      api/snapshots.py:175-235 rebuilds living people from estate heir rows, so the person allowed by the family.py relaxation
      and its spouse_of edge are lost and the lossless re-encode rejects the snapshot. Unreachable until an input path
      creates such a person.
    location: >-
      api/snapshots.py:175
    severity: medium
  - summary: >-
      Before and with death share one status, died_before_or_with; the story asks for them separately (Story 15.2).
    evidence: |-
      engine/contracts/family.py PERSON_STATUSES has a single status; the bequest step treats both alike. Recorded in deferred-work.md.
    location: >-
      engine/contracts/family.py
    severity: low
---

<intent-contract>

## Intent

**Problem:** The pure engine cannot give an Obligatory bequest (wasiyya wajiba) to the descendants of a child who died before or with the Deceased. It refuses every Family that carries gifts or bequests. Egypt (15.4) and Morocco (15.5) need one shared, data-driven step before they can be authored.

**Approach:** Add an optional, all-or-none set of `bequest_*` rule keys to the rule-set shape. Add a pure `engine/bequest.py` step that runs on the first estate only when a rule set carries those keys. The step finds the branches and their eligible beneficiaries, computes each predeceased child's hypothetical share (two-pass, or two-phase through that child's own estate), applies the aggregate cap, offsets and split, and lets the ordinary solver divide the remainder. Every test uses synthetic rule sets. No School, Saudi or Lebanon answer changes.

## Boundaries & Constraints

**Always:**
- The bequest keys live in preset `[rules]` under a `bequest_` prefix, in a new `BEQUEST_SCHEMA` beside `RULE_SCHEMA`. They are all-or-none: a rule set with none of them applies no bequest. Every built-in School has none. `RULE_SCHEMA`, `CITATION_KEYS` and the `sa`/`lb` files stay unchanged and keep passing the registry gate.
- The keys and their values:
  - `bequest_method`: `two_pass` or `two_phase`.
  - `bequest_lines`: `sons` or `sons_and_daughters`.
  - `bequest_son_line_depth` and `bequest_daughter_line_depth`: an int of 1 or more, or `unlimited`. The generation is counted below the predeceased child, so the child's own child is 1. A bool is not an int here.
  - `bequest_ancestor_blocking`: `own_descendants`.
  - `bequest_excluded_if_heir`: bool.
  - `bequest_cap`: `one_third`.
  - `bequest_split`: `male_double` or `equal`.
  - `bequest_offsets`: `none` or `credit_and_top_up`.
  - `bequest_competing`: `refused`, `obligatory_first` or `proportional`.
- **Branches:**
  - A branch root is a first-estate person with status `died_before_or_with`, relationship `son`, or `daughter` when the lines are `sons_and_daughters`.
  - The branch tree follows `parent_of` edges from branch nodes only.
  - A living child (status `alive` or `died_later`) is a leaf and blocks its own descendants.
  - A predeceased child is an inner node. It is kept only if it has at least one eligible leaf.
  - A leaf deeper than the line's depth is ineligible.
  - With `bequest_excluded_if_heir`, a leaf that is a non-blocked first-estate heir is ineligible. A residuary heir whose share is 0 because the estate was exhausted counts as an heir.
  - A branch with no eligible leaf is dropped.
- **Two-pass:**
  - Solve the first-estate heirs plus each kept branch root, as if alive, under its relationship, to get each root's hypothetical share.
  - If the shares sum above the cap, scale each down in proportion to fit the cap.
  - Subtract any gift credited to the branch root, never going below 0.
  - Split recursively down the tree by the `split` weights (male 2 and female 1, or equal).
  - Then credit each beneficiary's own gifts and voluntary bequests.
- **Two-phase:** the same, except that each root's hypothetical share is first multiplied by the descendants' total in that root's own hypothetical estate. The heirs of that estate are the root's spouse or spouses (persons joined to the root by a `spouse_of` edge, either direction) and its kept first-generation children as `son`/`daughter`. The ordinary solver divides it under the same rules. That estate only sizes the bequest: the spouse gets no allocation.
- Hypothetical estates never change the Family, use a later-death slot or award a nested bequest.
- **Offsets** apply only with `credit_and_top_up`:
  - fraction = `amount_minor / estate.amount_minor`, summed per person;
  - credit = gifts + voluntary bequests;
  - top-up = max(0, entitlement − credit), never negative;
  - payment from the estate = voluntary + top-up.
  - If the payments sum above the cap, `bequest_competing` decides:
    - `refused` gives `facts_required`;
    - `obligatory_first` pays each obligatory part, max(0, entitlement − gifts), in full, then scales the excess down to fit the cap;
    - `proportional` scales every payment down to fit the cap.
- **Remainder:** B is the total paid. Each first-estate heir's share = (1 − B) × their ordinary share, and unallocated = (1 − B) × the ordinary unallocated. A beneficiary who is also a blocked heir keeps one allocation, the bequest. A beneficiary missing from the heir list gets a new allocation after the heirs. Later estates are solved unchanged and inherit through the existing running totals, so a `died_later` beneficiary passes on their bequest.
- **Result** (additive; Result v1 shape unchanged):
  - Bequest allocations have kind `bequest` and rule `obligatory_bequest`. `condition`, `blocked_by`, `school_rule` and `option` are null, and `citations` is `()`.
  - A Step `obligatory_bequest` with params `base` (int D = the lcm of the denominators of all nonzero shares and the unallocated share), `bequest` (B) and `remainder` (1 − B) comes first, before the ordinary remainder steps.
  - Every non-blocked allocation gets the stage `Stage('obligatory_bequest', D)`.
  - All fractions are exact and reduced, and allocations plus unallocated sum to 1.
- **Evidence:** the first estate's proof gains an `obligatory_bequest` entry with:
  - method, cap and B;
  - per branch: root, line, hypothetical share, two-phase factor or null, capped amount and branch offset;
  - per beneficiary: branch, split share, credit, top-up, voluntary and final share;
  - excluded persons with a reason code (`heir`, `depth` or `ancestor`);
  - an ordered list of typed proof keys (`eligibility`, `hypothetical_share`, `cap`, `offset`, `split`, `remainder`), each naming the `bequest_*` rule key it rests on, as its citation key.
- **Refusals** use existing codes only:
  - `invalid_family`:
    - gifts or bequests under a rule set without bequest keys (unchanged), or with `offsets=none`;
    - a gift or bequest credited to someone who is neither a beneficiary nor a branch root, or a voluntary bequest to a branch root;
    - an estate amount of 0 with a nonzero offset;
    - an impossible lineage: a child of a branch node whose relationship is not the code expected below its parent (`son`→`son_of_son`/`daughter_of_son`, `daughter`→`son_of_daughter`/`daughter_of_daughter`, `son_of_son`→`son_of_son_of_son`/`daughter_of_son_of_son`), or a person reached by two paths;
    - a beneficiary who is a non-blocked heir when `excluded_if_heir` is false (unsupported interaction).
  - `facts_required`: a nonzero offset with no estate amount.
  - A refusal from a hypothetical solve is returned with its own reason.
  - A refusal never carries shares.
- **Purity:** `engine/` stays standard-library only and names no country, preset id or country code. Gifts and bequests whose amounts are all 0 are confirmed zero and need no estate amount.

**Never:**
- Edit `presets/sa`, `presets/lb`, `presets/testing/zz` or any file under `contracts/fixtures/` or `api/contracts/`.
- Change a School, compare, Saudi or Lebanon answer.
- Add Egypt or Morocco presets or researched legal examples.
- Change presentation, the PDF, the web UI or Interview fact questions (15.2 and 15.3).
- Add a refusal reason or citation key.
- Apply the step to estates after the first.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Cap and split | two_pass, cap 1/3, male_double; wife + son; predeceased son S with grandson G and granddaughter H; amounts via a 900 estate | S hypothetical 7/16 > 1/3 → B = 1/3; G 2/9, H 1/9 (200/100 of 900); wife 1/8 × 2/3, son 7/8 × 2/3 (600 split ordinarily) | — |
| Several branches | two predeceased sons, each with one child; hypotheticals sum > 1/3 | one aggregate third split in proportion to the hypotheticals | — |
| Own-branch blocking | S predeceased: living child A (with child A1) and predeceased child P (with child P1) | A and P1 are beneficiaries; A1 is excluded with reason `ancestor`; other branches are unaffected | — |
| Depth | son depth 1 vs 2; great-grandson via a predeceased son_of_son | eligible at 2; excluded `depth` at 1, and the branch is dropped if empty | — |
| Daughter line | lines `sons` vs `sons_and_daughters`, predeceased daughter with son_of_daughter | a bequest only under `sons_and_daughters` | — |
| Excluded heir | grandson inherits (no living son) | no bequest for him; his branch is dropped if he is its only leaf | — |
| Two-phase vs two-pass | the same family; the root has a spouse | two_phase bequest = two_pass bequest × (1 − spouse share); the strategies differ | — |
| Offsets | gift 0 / partial / equal / excess; a gift to only one descendant; a voluntary bequest | top-ups never negative; an untouched sibling keeps their share | above the cap: `refused` → facts_required; otherwise abated |
| Missing estate | nonzero gift, `estate.amount_minor` null | refused `facts_required` | no shares |
| Not covered | School / SA / LB rule sets, same families | existing answers, no bequest | gifts still give invalid_family |

</intent-contract>

## Code Map

- `engine/rule_set.py:16-25` `RULE_SCHEMA`; `_check:51`; `RuleSet.__post_init__:72-84`; `parse_preset:107`. Add `BEQUEST_SCHEMA` (with a depth type), `_check` support for it, the all-or-none check and a `bequest` property (a mapping or None). `_school_rules` stays as it is.
- `engine/core.py`:
  - `KINDS:23`: add `obligatory_bequest: 'bequest'`.
  - `evaluate:150`: the gifts/bequests refusal is at `:174`.
  - `_solve_estate:104`: build Allocation/Stage/steps; the steps helper is `_steps:79`.
  - The first-estate loop is at `:189`. The later-death totals use `allocation.share`. The `no_heirs` check is at `:209`.
- `engine/single.py:900` `solve(entries, rules, places)`: reuse it for every hypothetical; it raises `Refused`. `engine/facts.py` is unchanged.
- `engine/contracts/family.py`: `Person.status`, the `parent_of`/`spouse_of` `Edge`, and `gifts`/`bequests` (`Amount(branch, amount_minor)`). The rule refusing a None-relationship person is in `parse_family` near "has no relationship". Relax it to allow an `alive` person joined by a `spouse_of` edge to a `died_before_or_with` person, so the two-phase strategy has a spouse to model. Mirror this in `web/src/contracts/family.ts:122`.
- `engine/contracts/codes.py`, `contracts/codes.json`, `web/src/contracts/codes.ts`: add `obligatory_bequest` to PROOF_RULES and PROOF_STEPS. The equality tests are `engine/tests/test_contracts.py:198`, `api/test_contract_codes.py` (which also needs `calc/proof.py:29,54` `RULES`/`STEPS` extended; that is legacy, no behaviour) and `web/src/contracts/contracts.test.ts`.
- `i18n/terms/{ar,en,fr}.json`: `proof.rule.obligatory_bequest` and `proof.step.obligatory_bequest`, required by `i18n/tests.py:38`. Regenerate `web/src/i18n/catalog.generated.ts` with `npm run i18n:write` in `web/`. `i18n/glyphs.py` checks the Arabic glyphs.
- `presets/registry.py:62-75` `citation_problems`, gate loop `:96`: treat `BEQUEST_SCHEMA` keys as known. Gate-check the cited bequest keys. A `gap_school` citation on a bequest key is a failure, because the default School has no bequest. `presets/README.md`: document the bequest keys.
- `engine/tests/test_country_rules.py:15` `preset(...)` builder; `engine/tests/test_core.py` `family`/`answer_all`; `engine/tests/test_layered.py` `layered_document`. `family()` builds root-relative heirs; bequest fixtures need explicit persons and edges, so write dict Families through `parse_family`.

## Tasks & Acceptance

**Execution:**
- `engine/rule_set.py` -- add the BEQUEST_SCHEMA, validation and the `bequest` property. -- preset-driven settings.
- `engine/bequest.py` (new) -- the pure step: branches and eligibility, hypothetical strategies (`two_pass`, `two_phase`), cap, offsets and competing bequests, split, evidence, and refusal reasons. -- one shared step.
- `engine/core.py` -- call the step for the first estate when `rule_set.bequest`; merge the allocations, scale the remainder, add the step and stage, and add the evidence; relax the gifts refusal only under bequest rules. -- remainder via the ordinary rules.
- `engine/contracts/family.py`, `web/src/contracts/family.ts` -- the spouse-of-predeceased relaxation, plus round-trip tests in `engine/tests/test_contracts.py` and `contracts.test.ts`. -- two-phase spouse input.
- Codes, `calc/proof.py`, i18n terms and the generated catalog -- the two new codes in every copy. -- one vocabulary.
- `presets/registry.py`, `presets/tests.py`, `presets/README.md` -- gate the bequest keys; test that a bequest-enabled unchecked preset parses, that a gap-cited bequest key fails the gate and that `sa`/`lb` still pass. -- go-live gate.
- `engine/tests/test_bequest.py` (new) -- every matrix row and the ACs below. -- synthetic fixtures.
- `_bmad-output/implementation-artifacts/deferred-work.md` -- record the new ar/en/fr terms for native review. Also record the open legal points for 15.4 and 15.5: whether the cap comes before or after offsets; the two-phase heir set (spouse and children only), and cap after phase two; before/with sharing one status; excluded_if_heir=false refused; the valuation base. -- handoff.

**Acceptance Criteria:**
- Given a synthetic bequest rule set, when `engine.calculate` runs any matrix family, then the allocations plus the unallocated share sum to exactly 1, every non-blocked share × D is an integer, `parse_result(dump_result(r))` round-trips, and permuting the persons, edges and heirs changes no share.
- Given every Sunni School, the SA-shaped and LB-shaped rule sets and the existing suites, when they run, then all pass unedited and a bequest family under them gives the ordinary answer.
- Given a `died_later` beneficiary with their own estate, when calculated, then their layer's `inherited` equals their bequest share and `final_shares` conserves the estate.
- Given incomplete or malformed bequest inputs (the matrix error rows and each impossible lineage), when evaluated, then the result is refused with the stated reason, with no allocations.

## Spec Change Log

## Review Triage Log

### 2026-12-11 — Review pass
- Reviewers: one combined read-only codex call (tier deep, 118 kB diff) covering blind-hunter, edge-case-hunter, verification-gap, intent-alignment and cross-story-contract. Codex could not write its report file (sandbox), so it returned the report as text. Patches went to the step-03 sonnet implementer, because they touch more than 3 files.
- verdicts: 54 findings — high 0, medium 25, low 21, false 6, maybe-false 2
- findings:
  - `[medium]` `[patch]` blind: nonzero offsets bypass validation when no branch is kept — fixed: validation now runs before the no-branch return; tests for gift and offsets=none.
  - `[medium]` `[patch]` blind: `forbid` accepts any relationship below a living leaf — fixed: LINEAGE check in `forbid`; LineageTests case.
  - `[low]` `[patch]` blind: a phase-two spouse who died before or with still takes a share — fixed: `_spouses` skips died_before_or_with; TwoPhaseTests case.
  - `[low]` `[reject]` blind: one person as both spouse and child of the root — only a hand-built malformed Family reaches it; the fix is a new guard.
  - `[false]` `[reject]` blind: `unlimited` depth is refused below great-grandchildren — no relationship code exists below that generation, so no valid Family person can be there.
  - `[maybe-false]` `[defer]` blind: a descendant with no parent edge silently gets zero — whether such Cases exist is unknown; deferred (medium, unverified).
  - `[medium]` `[defer]` blind: the ordinary table and proof rows still show a paid beneficiary as blocked — presentation of bequest evidence is Story 15.3; deferred.
  - `[low]` `[reject]` blind: the copied `unallocated` step's `rest` is a remainder fraction — by design the ordinary steps describe the remainder partition after the `obligatory_bequest` step; 15.3 renders the bases.
  - `[false]` `[reject]` blind: a fully offset beneficiary gets a zero `bequest` row — intended: they are eligible, and the evidence shows the credit that removed the top-up.
  - `[low]` `[reject]` blind: proof key list is the same for every outcome — cosmetic; exclusion reasons and amounts are in the evidence rows.
  - `[low]` `[reject]` blind: one-unit gift on an estate above ~6e13 minor units overflows safe integers — not met in normal use; the fix is a new guard.
  - `[medium]` `[patch]` edge: offsets validated after the no-branch return (same as the first blind row) — fixed as above.
  - `[medium]` `[patch]` edge: incompatible edge below a living node — fixed as above.
  - `[low]` `[patch]` edge: dead phase-two spouse — fixed as above.
  - `[low]` `[reject]` edge: spouse and child are the same id — as above.
  - `[false]` `[reject]` edge: configured depth beyond supported lineage — as above.
  - `[maybe-false]` `[defer]` edge: missing parent edge gives a zero bequest — as above.
  - `[low]` `[reject]` edge: rest step 3/4 beside original unallocated 1/2 — as above.
  - `[low]` `[reject]` edge: denominators beyond the contract range — as above.
  - `[medium]` `[patch]` edge claim: impossible edge under a living grandson returns allocations — fixed (forbid LINEAGE check).
  - `[medium]` `[patch]` edge claim: nonzero ineligible gift returns ordinary shares — fixed (pre-validation).
  - `[low]` `[patch]` edge claim: TS spouse test never dumps — fixed: asserts dumpFamily(parseFamily(doc)) equals the input.
  - `[medium]` `[patch]` verification-gap: no exhausted-residuary bequest test — added BranchTests case (husband, mother, two daughters; G excluded as `heir`).
  - `[medium]` `[patch]` verification-gap: obligatory_first never leaves a partial excess — added OffsetTests case (gift 100, voluntary 300: G 2/9, H 1/9).
  - `[false]` `[reject]` verification-gap: preview budget not exercised under bequest — measured a 50-heir, 8-branch family: two_pass 3.2 ms, two_phase 4.1 ms against 1.7 ms School, far inside the 200 ms engine budget; no eligible preset serves this path yet.
  - `[medium]` `[defer]` verification-gap: no served Country preview carries a bequest answer — Story 15.3 presentation; deferred.
  - `[medium]` `[patch]` verification-gap other: son-only family with a gift under offsets=none calculates — fixed with the first row.
  - `[medium]` `[defer]` verification-gap other: presentation keeps the ordinary table — deferred with the 15.3 item.
  - `[low]` `[patch]` intent: the AC's 1/2-entitlement example was not tested directly — added CapAndSplitTests case (X 2/3, G 2/9, H 1/9, bequest 1/3).
  - `[low]` `[defer]` intent: before and with are one status — contract limitation owned by Story 15.2; deferred and recorded in deferred-work.md.
  - `[false]` `[reject]` intent: stages use one original-estate base — matches the AC: the stage names the original-estate base, the ordinary steps the remainder base, and the evidence both.
  - `[medium]` `[defer]` cross-story: snapshot v2 decoder drops a spouse-of-predeceased person — unreachable until a spouse input exists; deferred.
  - `[medium]` `[defer]` cross-story: presenter KeyError for a bequest-only beneficiary — unreachable (no bequest preset served); Story 15.3; deferred.
  - `[medium]` `[defer]` cross-story: citations adapter gap-cites bequest rows — Story 15.3; deferred.
  - `[low]` `[reject]` cross-story: Python Result parser rejects huge denominators — same root as the overflow row.
  - `[low]` `[reject]` cross-story: TS Result parser rejects huge denominators — same root.
  - `[low]` `[reject]` cross-story: Python PresentedResult parser rejects huge denominators — same root.
  - `[low]` `[reject]` cross-story: TS PresentedResult parser rejects huge denominators — same root.
  - `[low]` `[reject]` cross-story: capacity harness would count that failure — same root.
  - `[medium]` `[defer]` cross-story: browser envelope parser rejects an extra beneficiary id — Story 15.3; deferred.
  - `[low]` `[reject]` cross-story: shared-link view fails on a huge-denominator answer — same root as the overflow row.
  - `[low]` `[reject]` cross-story: received-invite view fails likewise — same root.
  - `[medium]` `[defer]` cross-story: Interview preview rows drop `kind` — Story 15.3; deferred.
  - `[medium]` `[defer]` cross-story: Full results proof ignores the new step params — Story 15.3; deferred.
  - `[medium]` `[defer]` cross-story: draft PDF shows the paid beneficiary as blocked — Story 15.3; deferred.
  - `[medium]` `[defer]` cross-story coverage: no saved-snapshot fixture with the new Family variant — deferred with the snapshot item.
  - `[false]` `[reject]` cross-story coverage: enabled preset JSON fixture — the generic preset dumper copies the rules map unchanged and is not touched by this diff.
  - `[low]` `[reject]` cross-story coverage: no TS Result fixture with a bequest — codes equality tests cover the vocabulary; params use existing generic types.
  - `[low]` `[reject]` cross-story coverage: bequest plus later-death envelope not serialized in parser suites — layer serialization code is unchanged; engine tests assert the carried 2/9 and conservation.
  - `[medium]` `[defer]` cross-story coverage: no Country available envelope with a positive award — Story 15.3; deferred.
  - `[medium]` `[defer]` cross-story coverage: fully offset branch envelope — Story 15.3; deferred.
  - `[medium]` `[defer]` cross-story coverage: Country later death with an award — Story 15.3; deferred.
  - `[medium]` `[defer]` cross-story coverage: legacy proof with excluded branches — Story 15.3; deferred.
  - `[medium]` `[defer]` cross-story coverage: Country unavailable for an enabled bequest — Stories 15.3/15.4; deferred.

## Design Notes

Worked example (cap/split row), estate 900: the ordinary family wife + son + S gives the wife 1/8 and each son 7/16. S's hypothetical share is 7/16, which the cap reduces to 1/3 = 300. Split 2:1: G gets 200 (2/9) and H 100 (1/9). The remainder 600 goes to the wife and son by the ordinary rules: wife 75 (1/12), son 525 (7/12). D = 36. G and H are blocked heirs (son_of_son and daughter_of_son with a living son), so their blocked rows become the bequest rows.

The bequest keys sit in `[rules]` rather than a new preset section, so the preset contract needs no change: its "every rule key needs a citation" check already covers them.

## Verification

**Commands:**
- `uv run python manage.py test engine presets api.test_contract_codes api.test_country_basis i18n calc.test_engine_parity presentation --noinput --keepdb --parallel 2 --exclude-tag slow` -- expected: all pass.
- `uv run python -m i18n.glyphs` -- expected: exit 0.
- `cd web && npm run i18n && node --import ./src/test/loader.mjs --test src/contracts/contracts.test.ts src/i18n/*.test.ts` -- expected: catalog in sync; tests pass.

## Auto Run Result

Status: done

**Summary:** The pure engine now applies an optional, all-or-none set of `bequest_*` rules through one shared step (`engine/bequest.py`) on the first estate. The step finds branches and eligible descendants, computes each hypothetical share (two_pass, or two_phase through the predeceased child's own estate), applies the aggregate cap, branch and beneficiary offsets, competing-bequest rules and split, and scales the ordinary remainder. Results carry `bequest` allocations, an `obligatory_bequest` step and stage, and typed evidence. School, Saudi and Lebanon answers are unchanged.

**Files changed:**
- `engine/bequest.py` (new): the step.
- `engine/rule_set.py`: BEQUEST_SCHEMA, depth type, all-or-none check, `RuleSet.bequest`.
- `engine/core.py`: calls the step; gifts allowed only under bequest rules; later estates of beneficiaries.
- `engine/contracts/family.py`, `web/src/contracts/family.ts`: an alive spouse of a predeceased person may have no relationship.
- `contracts/codes.json`, `engine/contracts/codes.py`, `web/src/contracts/codes.ts`, `calc/proof.py`: `obligatory_bequest` proof rule and step.
- `i18n/terms/{ar,en,fr}.json`, `web/src/i18n/catalog.generated.ts`, `i18n/copy-review.json`, `epic-12-copy-review-checklist.md`: new terms; the `catalog:proof.step` group review was reset to pending (see risks).
- `presets/registry.py`, `presets/README.md`, `presets/tests.py`: bequest keys known, cited and gated; a gap citation on one fails.
- `engine/tests/test_bequest.py` (new, 48 tests), `engine/tests/test_contracts.py`, `web/src/contracts/contracts.test.ts`: tests.
- `deferred-work.md`: native review of the new terms and the open legal points for 15.4/15.5.

**Review:** 54 findings. 7 entries patched (4 medium, 3 low). 4 items deferred (see frontmatter). Every rejected finding and its reason is in the triage log.

**Follow-up review:** recommended. 4 medium entries were patched. Unverified risk: the new pre-validation of offsets and the lineage check in `forbid` were checked only by the implementer's own new tests. A second pass should confirm that no valid bequest family is now refused.

**Verification:**
- `manage.py test engine presets api.test_contract_codes api.test_country_basis i18n calc.test_engine_parity presentation --keepdb --parallel 2 --exclude-tag slow`: 445 tests OK. Postgres was started with pg_ctl first, because it was down.
- `npm run i18n`: exit 0.
- Web contract and i18n node tests: 76 pass.
- `python -m i18n.glyphs`: fails only because the Noto fonts are not installed here (environment); CI runs it.
- Timing: a 50-heir, 8-branch family took 3–4 ms.

**Residual risks:**
- The owner and native review of the five existing `proof.step` terms (ar, fr, dated 2026-11-30) was reset to pending. The group sha now includes the new term, and the validator requires the reset. Their text did not change. The owner must re-review the group with `npm run i18n:review-ui`.
- All legal positions are synthetic settings. Cap order, the two-phase heir set, valuation base and excluded_if_heir=false are open for 15.4/15.5.
- Bequest results are not yet presentable (15.3). No bequest preset is eligible or present in `presets/testing`, so no served path reaches them.
