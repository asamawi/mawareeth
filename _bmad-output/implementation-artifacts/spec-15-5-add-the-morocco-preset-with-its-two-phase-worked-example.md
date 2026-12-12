---
title: 'Add the Morocco preset with its two-phase worked example'
type: 'feature'
created: '2026-12-12'
status: 'done'
baseline_revision: 'e9d85bfb6b9cb60aacc959e0b85d6a40cc44ec98'
review_loop_iteration: 0
followup_review_recommended: true
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-15-context.md'
  - '{project-root}/_bmad-output/implementation-artifacts/spec-15-4-add-the-egypt-preset-with-verified-bequest-examples.md'
  - '{project-root}/_bmad-output/implementation-artifacts/spec-15-1-calculate-a-shared-preset-driven-obligatory-bequest-before-inheritance.md'
warnings: [oversized]
deferred:
  - summary: >-
      The Interview cannot enter the husband or wife of a predeceased child, so a served Morocco case has no spouse in phase 1 and overstates the bequest; snapshots also drop such a spouse.
    evidence: |-
      engine/placement.py has no placement for a predeceased child's spouse and calc/adapters.py builds persons only from
      heir and died-before rows. Without the daughter's husband, commentary ex. 2 is served as 7/96 instead of 49/960.
      The served test patches api.preview.family_from_session to add him. api/snapshots.py:203-240 drops an edge to an
      unknown person (15.1 deferred item). Go-live blocker for Morocco (the preset is unregistered, so no user meets it yet).
    location: >-
      calc/adapters.py:49
    severity: high
  - summary: >-
      Phase 1 refuses a family whose deceased left no surviving spouse but a living parent, because the Family contract does not carry the deceased's gender.
    evidence: |-
      engine/bequest.py _others infers the deceased's gender from a wife or husband heir. The Interview knows the gender
      (api/anonymous_case.py deceased.gender) but calc/adapters.py does not pass it into the Family. A widowed deceased
      with a living father or mother and a predeceased child is refused invalid_family under two_phase. The fix carries
      the deceased's gender in the Family contract.
    location: >-
      engine/bequest.py:156
    severity: medium
  - summary: >-
      Phase 1 assumes the deceased's surviving spouse is the predeceased child's parent and that the other children are full siblings, as the commentary examples do.
    evidence: |-
      The Family has no parentage between the deceased's spouse and the children, so a stepparent takes a hypothetical
      mother's or father's share and a half-sibling is placed as a full sibling. Recorded as a checklist blocker; a fix
      needs new parentage facts in the Interview.
    location: >-
      engine/bequest.py:24
    severity: medium
  - summary: >-
      Morocco amounts are formatted in the locale's currency (SAR served, EUR in the French fixture), not MAD.
    evidence: |-
      calc/adapters.py hard-codes the currency for a session estate; pre-existing and deferred in 15.4 for eg and lb.
    location: >-
      calc/adapters.py:71
    severity: medium
  - summary: >-
      The 15.2 unsafe-integer offsets issue is reachable under Morocco: a huge estate with a one-cent gift gives an available preview that the TS and Python readers reject.
    evidence: |-
      Reproduced by the cross-story reviewer (estate 12345678901234.57, gift 0.01, wife numerator 134567900023456957):
      Full results, shared and received views show a failed load, and the Python readers and the capacity sampler
      reject the body. Already deferred in 15.2 (deferred-work.md:990); must be settled before go-live.
    location: >-
      web/src/contracts/values.ts:52
    severity: medium
---

<intent-contract>

## Intent

**Problem:** Morocco has no preset yet. The commentary's worked example (49/960), transcribed from the source, shows that the shared `two_phase` method undercounts the predeceased parent's heirs. It counts only the parent's spouse and children, but the commentary's phase 1 also gives shares to the parent's surviving parent, grandparents and siblings. The engine also cannot express four Moroccan positions: spouses sharing in radd (art. 349), no distant-kin inheritance (art. 349), the codified Malikiyya cases (arts. 362–363), and the heirs' approval of an excess voluntary bequest (art. 371).

**Approach:** Correct the `two_phase` heir set and add four generic rule values, each keyed only on its value. Add the immutable, unregistered `presets/ma/2004-02-05.toml`, with every rule cited. Prove it with known-answer tests on the real file: both commentary examples (13/144 and 49/960), each Maliki departure, and the served French preview, proof and draft PDF.

## Boundaries & Constraints

**Always:**
- **Phase 1 of `two_phase`: the root's own hypothetical estate.** The heirs are the people alive at the deceased's death (`alive` or `died_later`), placed relative to the root. The root is a predeceased son or daughter, and G is the deceased's gender (`family.root` person). The root's own spouses and kept first-generation children stay as they are now. Then:
  - The deceased's `husband` becomes the root's `father`, and the deceased's `wife` becomes the root's `mother`. More than one surviving wife: refuse `invalid_family`, because which wife is the parent is unknown.
  - The deceased's `father` becomes the root's `grandfather` if G is male, or `maternal_grandfather` if G is female. The deceased's `mother` becomes `paternal_grandmother` if G is male, or `maternal_grandmother` if G is female.
  - The deceased's other `son`/`daughter` become `brother`/`sister` (full siblings, as in the commentary). A `son_of_son` who is not the root's own child becomes `son_of_brother`.
  - **People without a code relative to the root:** a `daughter_of_son` or a daughter's child who is not the root's own child, a `son_of_son_of_son`/`daughter_of_son_of_son` who is not in the root's tree, and every other first-estate relationship. Such a person is ignored when the root has a kept male child. A brother's daughter or a sister's child is also ignored when `distant_kin = "excluded"`. Otherwise refuse `invalid_family`.
  - Other branch roots are not alive and take no part.
  - The estate is solved under the rule set's own rules. As now, the factor is the root's kept children's total, and the 1/3 cap applies after phase 1.
- **`spouse_radd = "included"`:** with no residuary heir and a remainder left, every fixed-share heir, spouses included, takes the remainder in proportion to their share. A lone fixed-share heir takes everything.
- **`distant_kin = "excluded"`:** distant kin (`DISTANT_KIN`, the maternal grandfather included) are never heirs: blocked, with the new `blocked_by: not_an_heir`, in `engine/single.py` and `engine/kinship.py`, and never `distant_kin_unsupported`. An estate that no ordinary heir takes stays unallocated (the treasury). The default `no_heirs` setting then refuses `no_heirs_unsupported`.
- **`grandfather_with_siblings = "shares_with_malikiyya"`:** the same as `shares` (arts. 354–361, mu'adda and akdariyya included), plus arts. 362–363.
  - Arts. 362–363 apply when the heirs are exactly: a husband; a mother or a grandmother; the grandfather; two or more maternal siblings; and one or more full or paternal brothers (their sisters may be present). There is no descendant and no father.
  - Then the husband takes 1/2, the mother or grandmother 1/6, and the grandfather the residue (new PROOF_RULES `grandfather_malikiyya`, option `residue_after_shares`). Every sibling is blocked by `grandfather`.
  - RuleSet requires `akdariyya = true` and `malikiyya_disputed = false` with this value. Every check reading `== 'shares'` treats the new value as `shares`.
- **`bequest_offsets = "credit_and_top_up_with_approval"`:** the same as `credit_and_top_up`, including offset questions and presentation. In addition, if any beneficiary's voluntary bequest exceeds max(0, entitlement − own gifts), refuse `invalid_family` (heirs' approval is not modelled).
- **Version file `presets/ma/2004-02-05.toml`:**
  - Header comments:
    - Law 70-03, the Family Code, published in BO 5184 on 2004-02-05. The version date is an agent choice; an open blocker confirms it.
    - Art. 400 Maliki default.
    - The source: the French text with commentary (idpbarcelona.net nor_loi_70_03.pdf, read 2026-12-12). The two-phase method, the spouse in radd and the daughter's line at one generation rest on commentary, not article text, and the comments say so.
    - Each `checked_on` is `2026-11-16` (a research check, not an owner check).
  - Fields: `id = "ma"`, `default_school = "maliki"`, `default_currency = "MAD"`. `[settings]` is empty.
  - Rules:
    - `grandfather_with_siblings = "shares_with_malikiyya"`, `akdariyya = true`, `mushtaraka = true`, `malikiyya_disputed = false`
    - `spouse_radd = "included"`, `radd_position = "radd"`, `distant_kin = "excluded"`
    - `bequest_method = "two_phase"`, `bequest_lines = "sons_and_daughters"`
    - `bequest_son_line_depth = "unlimited"`, `bequest_daughter_line_depth = 1`
    - `bequest_ancestor_blocking = "own_descendants"`, `bequest_excluded_if_heir = true`
    - `bequest_cap = "one_third"`, `bequest_split = "male_double"`
    - `bequest_offsets = "credit_and_top_up_with_approval"`, `bequest_competing = "proportional"`
  - Citations, all `ma_family_code_70_03`:
    - `grandfather_with_siblings` "354", `akdariyya` "361", `malikiyya_disputed` "362", `mushtaraka` "365"
    - `spouse_radd`, `radd_position` and `distant_kin` "349"
    - `bequest_method` "370", `bequest_lines` "369", both depths and `bequest_ancestor_blocking` "372"
    - `bequest_excluded_if_heir` and `bequest_offsets` "371", `bequest_cap` "369", `bequest_split` "372", `bequest_competing` "369" (it refers to art. 302)
    - `father_blocks_his_mother = { gap_school = "maliki" }`
    - `gap_provision` art. "400"
- **Checklist `presets/ma/2004-02-05.checklist.toml`:** `registered = false`, no `[[checks]]`. Open `[[blockers]]`, each with a short note:
  - the effective date;
  - official Arabic text against the French translation (the source predates the 2021 edition);
  - art. 372 lineage, including the exclusion of daughters' children's descendants;
  - phase-1 heir mapping: the deceased's spouse taken as the parent's parent, siblings taken as full;
  - art. 349 spouse radd (from commentary);
  - art. 371 order of accounting and approval;
  - arts. 369/302 proportional sharing;
  - simultaneous deaths (`died_before_or_with`);
  - the arts. 362–363 reading;
  - required topics: killer art. 333, religion art. 332, live birth art. 331, missing person art. 327, apostasy not found;
  - recheck the Moudawana reform by 2027-01, without adopting proposals;
  - the commentary examples to be confirmed by the owner.
- **Codes:** the new rule values, `grandfather_malikiyya` (PROOF_RULES) and `not_an_heir` (BLOCKED_BY) are additive in `engine/contracts/codes.py`, `contracts/codes.json` and `web/src/contracts/codes.ts`, with no version bump.
- **Copy:** `statute.ma_family_code_70_03` plus the new proof texts go in `i18n/terms/{ar,en,fr}.json` as `pending`, and are recorded in `deferred-work.md` and the epic-12 copy checklist.
  - en: "Moroccan Family Code (Law 70-03, 2004)"
  - fr: "Loi marocaine n° 70-03 portant Code de la famille (2004)"
- School, compare, `sa`, `lb`, `eg`, `zz` and `zy` results stay byte-for-byte unchanged. Only synthetic `two_phase` tests may change; each updated value carries its derivation.

**Never:**
- Edit `presets/sa|lb|eg|testing/*`, or add a required rule key (the immutable presets would lose their citations).
- Add a `preset_id == 'ma'` branch.
- Register the version, or add owner checks or reviewer fields.
- Represent the commentary as statute text.
- Change the Country label mechanism: Babel's "Maroc" plus the version date, as for Egypt. The epic's "Loi marocaine (Code de la famille 2004)" label is a recorded departure.
- Implement the Epic 16 reform notice.
- Fix 15.4's deferred items.

## I/O & Edge-Case Matrix

All rows run on the real Morocco file unless noted. "Maliki" means the comparison under `school_rule_set('maliki')`.

| Scenario | Input | Expected | Note |
|---|---|---|---|
| Commentary ex. 2 | male deceased: wife, 4 sons, 1 daughter, predeceased daughter D (husband alive) with 2 sons + 1 daughter; offsets zero | bequest 49/960; × 345,600: wife 40,995, each son 63,770, daughter 31,885, each grandson 7,056, granddaughter 3,528 | D hypothetical 7/80; her estate: husband 1/4, mother 1/6, children 7/12, siblings blocked |
| Commentary ex. 1 | female deceased: husband, mother, 1 son, 3 daughters, predeceased son S (wife alive) with 2 sons + 2 daughters | bequest 13/144; × 8,640: husband 1,965, mother 1,310, son 1,834, each daughter 917, each grandson 260, each granddaughter 130 | S hypothetical 1/6; his estate: father 1/6, maternal grandmother 1/6, wife 1/8, children 13/24 |
| Two wives | ex. 2 with two wives | `invalid_family` | phase-1 parent unknown |
| Unmapped kin, no son | living son, predeceased son S with one daughter, deceased's brother alive | `invalid_family` | the root has no male child |
| Unmapped kin, son | the same, S's child a son | calculated, the brother ignored in phase 1 | |
| Gift top-up | ex. 2, gift to one grandson below his part | credit + top-up | art. 371 |
| Excess bequest | voluntary bequest to a grandson above his part | `invalid_family` | approval |
| Within-part bequest | ex. 2, voluntary bequest to one grandson equal to his part | total stays 49/960, no top-up for him | `proportional` is unreachable here: recipients can only be beneficiaries, and any excess refuses. Third-party bequests (art. 302) are not modelled; record this in deferred-work |
| Inheriting grandchild | predeceased son with son, no living son | heir `son_of_son`, excluded `heir` | |
| Depth | predeceased son S → predeceased `son_of_son` → living `son_of_son_of_son` | qualifies (depth 2) | daughter-line depth as 15.4 (vocabulary) |
| Art. 349 radd | wife + grandmother + daughter | 3/19, 4/19, 12/19 | Maliki: wife 1/8 |
| Lone spouse | wife alone | 1 | |
| No distant kin | daughter + maternal grandfather | 1, 0 (`not_an_heir`) | |
| Only distant kin | maternal uncle | `no_heirs_unsupported` | |
| Spouse + distant kin | husband + maternal aunt | 1, 0 | |
| Art. 362 | husband, mother, grandfather, paternal brother, 2 maternal siblings | 1/2, 1/6, 1/3, all siblings 0 | Maliki: `malikiyya_disputed` |
| Art. 363 | the same with a full brother | 1/2, 1/6, 1/3, 0 | |
| Art. 361 | husband, mother, grandfather, full sister | 9/27, 6/27, 8/27, 4/27 | |
| Art. 360 | grandfather, full sister, paternal brother, paternal sister | 6/18, 9/18, 2/18, 1/18 | mu'adda |
| Art. 364 | mother, grandfather, full sister | 1/3, 4/9, 2/9 | |
| Art. 365 | husband, mother, 2 maternal siblings, full brother | 1/2, 1/6, 1/9 each | |
| Refused fact | killing = true | refusal, no numbers | |

</intent-contract>

## Code Map

- `engine/bequest.py`:
  - `_spouses`/`_factor` (:115-141): extend the phase-1 heir set here.
  - `offset_facts` (:237) and `apply` (:273, :285): accept the new offsets value; add the approval check after `entitlement`.
  - `_discover` gives `branches` (root plus its tree).
- `engine/rule_set.py:16-41` (schemas), `:104` (the `shares` → akdariyya check).
- `engine/single.py`:
  - `:136-186` the grandfather predicates; `:214` `is_malikiyya_family`; the classification of the `with_grandfather` siblings.
  - `distribute` `:601-790` (radd at `:766-786`).
  - `distant_relative`/`distribute_distant_kin` `:436-497`; `solve` `:977`.
- `engine/kinship.py:139-222`: the sibling and distant-kin blocking (interview queries).
- `engine/core.py:28` (rule→stage map), `:215` (the `no_heirs` refusal), `engine/proof.py:17`.
- `engine/contracts/codes.py:5-16`, `contracts/codes.json`, `web/src/contracts/codes.ts`, `calc/proof.py:30`, `api/test_contract_codes.py`.
- `presentation/citations.py:29-36`: map `grandfather_malikiyya` to `grandfather_with_siblings`; `not_an_heir` blocked rows cite `distant_kin`.
- `presentation/bequest.py:77`: treat the new offsets value as `credit_and_top_up`.
- `presentation/countries.py`: Babel name, unchanged.
- `engine/tests/test_bequest.py:247-290` `TwoPhaseTests`: the `family()` with wife W changes (S's mother W now takes 1/6: factor 17/24, hypothetical 7/16 × 17/24 = 119/384, under the cap). Update it with the derivation.
- **Templates:**
  - `engine/tests/test_egypt_rules.py` for generic-value tests under an inline rule set.
  - `presets/test_egypt.py` for the file tests, the matrix, citations in ar/en/fr, the gate, the temp-registry app path with a synthetic passing checklist, `render_html`, the fixture equality, budgets and logs.
  - `web/e2e/country-law.spec.ts` (the Egypt ar story).
- `i18n/terms/{ar,en,fr}.json` (`statute.*` :71, `proof.rule.*`, `proof.blocked_by.*`), `i18n/copy-review.json`, `web/src/i18n/*` via `npm run i18n`.
- `contracts/fixtures/presented_result/`, `scripts/contract_fixtures_lock.py`.

## Tasks & Acceptance

**Execution:**
- `engine/bequest.py`, `engine/rule_set.py`, `engine/single.py`, `engine/kinship.py`, `engine/core.py`, `engine/proof.py`, `presentation/citations.py`, `presentation/bequest.py`: the phase-1 heir set and the four values, as specified.
- `engine/contracts/codes.py`, `contracts/codes.json`, `web/src/contracts/codes.ts`, `calc/proof.py`, plus the parity tests and `web/src/contracts/contracts.test.ts` (parse each new code): the codes.
- `engine/tests/test_morocco_rules.py` (new): each value under an inline Maliki-based rule set, the phase-1 mapping rows (two wives, unmapped kin, G female/male grandparents), `blocked_by`/proof, reversed entry order, and unchanged School/`sa`/`eg`/`zz` results for the same families. `engine/tests/test_bequest.py`: update `TwoPhaseTests`.
- `presets/ma/2004-02-05.toml`, `presets/ma/2004-02-05.checklist.toml`, `presets/README.md`: as in Boundaries.
- `i18n/terms/{ar,en,fr}.json`, `i18n/copy-review.json`, `i18n/tests.py`, `web/src/i18n/*`: the copy, pending.
- `presets/test_morocco.py` (new, modelled on `test_egypt.py`):
  - The file, every matrix row on the real file, and the Maliki comparisons.
  - Both commentary examples asserting every per-person unit (never skipped).
  - Sources in ar/en/fr; the gate (production lists nothing, no problems).
  - The app path in `fr` for ex. 2: preview and `render_html` agree, with the bequest row citing art. 369/370, Beta and `ma 2004-02-05`; save, reopen and share keep the pin.
  - Budgets (engine under 200 ms, a 50-heir Morocco preview p95 under 1 s, parsed strictly); no answers in the logs.
- `contracts/fixtures/presented_result/country-bequest-ma-fr.json` (+ relock): the French presented ex. 2 from the real presentation; equality asserted in `test_morocco.py`.
- `web/e2e/country-law.spec.ts`: a mocked French Morocco preview and Full results from that fixture. Check the group row, the article citation, the remainder line, the proof steps, Beta and the pinned version, at 320px.
- `_bmad-output/implementation-artifacts/deferred-work.md`: a 15.5 entry covering the agent-chosen date, the research `checked_on`, the blockers, the new copy, the label departure, the phase-1 assumptions and `invalid_family` for approval.

**Acceptance Criteria:**
- Given the merged repo, when the production registry loads, then `ma` is neither listed nor resolvable, `problems` is empty, and the version file parses with the rules above.
- Given a test registry with a passing synthetic checklist, when commentary ex. 2 is pinned to `ma@2004-02-05` in French, then the preview, Full results (e2e), proof and draft PDF show the same shares, a separate bequest row of 49/960, the articles, Beta and the pinned version.
- Given any School, compare, `sa`, `lb`, `eg`, `zz` or `zy` case, when it is calculated, then the result is unchanged.
- Given both commentary families, when the known-answer tests run, then every per-person unit matches the transcription below.

## Spec Change Log

## Review Triage Log

### 2026-12-12 — Review pass
- Reviewers: one combined read-only codex call (tier deep, 158 kB diff; the generated web catalog, the French fixture and the proof packet were left out of the diff and read in the tree) covering blind-hunter, edge-case-hunter, verification-gap, intent-alignment and cross-story-contract. The patches went to the step-03 sonnet implementer because they touch more than 3 files.
- verdicts: 40 findings — high 4, medium 21, low 13, false 2, maybe-false 0
- findings:
  - `[high]` `[defer]` blind: the Interview cannot enter a predeceased daughter's husband, so the served ex. 2 is 7/96 without the test's adapter patch. The input gap is pre-existing (no placement and no adapter path for a predeceased child's spouse since 15.1). It is deferred as a go-live blocker; the preset is unregistered.
  - `[medium]` `[defer]` blind: a snapshot with that spouse cannot round-trip. This is the pre-existing 15.1 snapshot-decoder item, grouped with the row above.
  - `[medium]` `[defer]` blind: phase 1 refuses a spouse-free deceased with a living parent. The refusal is safe (no numbers). The root is that the Family contract carries no deceased gender, and the fix is a contract change. Deferred.
  - `[medium]` `[defer]` blind: the stepparent and half-sibling assumption. It is the commentary's own reading, recorded as a checklist blocker; the fix needs parentage facts. Deferred.
  - `[medium]` `[patch]` blind: an excluded distant relative breaks the arts. 362–363 family match. Fixed: under `distant_kin = excluded`, distant kin are ignored in the family test in `engine/single.py` and `engine/kinship.py`, with a new solver and Interview test (art. 362 family plus maternal aunt gives 1/2, 1/6, 1/3, siblings 0).
  - `[low]` `[patch]` blind: the malikiyya proof names arts. 362–363 but cites art. 354. Fixed: the ar/en/fr rule text is now generic (still pending review), and `grandfather_malikiyya` cites the `malikiyya_disputed` key (art. 362).
  - `[low]` `[patch]` blind: the "sisters' shares" option text appears on a rule that blocks every sister. Fixed: the option is null for `grandfather_malikiyya`.
  - `[low]` `[reject]` blind: proportional abatement is unreachable under Morocco. This is by design and recorded in the matrix: recipients can only be beneficiaries and any excess refuses. Third-party bequests are recorded in deferred-work.
  - `[medium]` `[defer]` blind: amounts show SAR or EUR, not MAD. Pre-existing `calc/adapters.py` currency (15.4 deferred).
  - `[low]` `[reject]` blind: the daughter-line depth test pins a refusal. The vocabulary has no relationship below a daughter's child (15.4 precedent); the refusal gives no numbers.
  - `[low]` `[reject]` blind: the Babel "Maroc" label replaces "Loi marocaine (Code de la famille 2004)". The architecture keeps display text out of preset files (presentation/countries.py), and the full statute name shows in every source. A per-preset label is new public surface, so this is a recorded departure.
  - `[medium]` `[defer]` edge: a stepparent is treated as the parent. Same as the blind row above.
  - `[medium]` `[defer]` edge: a half-sibling is treated as a full sibling. Same as above.
  - `[false]` `[reject]` edge: a sibling who outlives the root but dies before the deceased is omitted. Phase 1 presumes the root dies after the deceased (art. 370 commentary), so a sibling who died before the deceased was not alive then and is correctly no heir.
  - `[low]` `[reject]` edge: a branch spouse edge naming the deceased's own spouse. This is contradictory input; the guard would add a branch for a family no Interview can build.
  - `[low]` `[reject]` edge: offsets are asked before an unmappable family refuses. The refusal still gives no numbers, the case is rare, and the fix adds a validation path to `offset_facts`.
  - `[medium]` `[patch]` edge: excluded kin in the solver's Malikiyya check. Same fix as above.
  - `[medium]` `[patch]` edge: excluded kin in the Interview's Malikiyya check. Same fix as above.
  - `[low]` `[reject]` edge: approval with proportional is unreachable. Same as the blind row.
  - `[high]` `[defer]` edge claim: the served test injects the husband. Same root as the first row.
  - `[medium]` `[patch]` edge claim: the PDF is checked only as HTML. Fixed: a French Morocco ex. 2 case was added to the real-PDF extraction test in `reports/tests.py`. It is skipped on this host, where WeasyPrint is missing.
  - `[low]` `[patch]` edge claim: the regression suite omits eg and zz. Fixed: `test_the_eg_and_zz_presets_are_unchanged` pins their fractions for the same families.
  - `[high]` `[defer]` verification-gap: the worked example bypasses production entry and restore. Same root as the first row; it cannot be tested until an input path exists.
  - `[medium]` `[patch]` verification-gap: the PDF is verified as HTML. Same fix as the real-PDF case above.
  - `[medium]` `[patch]` verification-gap: approval is not exercised through the served route. Fixed: `test_a_bequest_equal_to_the_part_is_available_and_one_unit_over_is_refused` covers 49/960 at the entitlement, and `invalid_family` with no numbers and a 409 PDF at one minor unit over.
  - `[medium]` `[patch]` verification-gap: the new codes are checked below the response boundary. Fixed: served art. 362 and wife-plus-maternal-aunt previews are parsed strictly and assert `grandfather_malikiyya` and `not_an_heir` with their texts.
  - `[low]` `[patch]` verification-gap other: the citation test expects art. 354. Same fix as the citation row.
  - `[false]` `[reject]` intent-alignment: reading 1 includes Story 15.6. Build-auto implements one story per invocation, and 15.6 stays backlog for its own run.
  - `[high]` `[defer]` intent-alignment: the expectations live at product entry, private sharing, the PDF and Country selection. The entry half shares the first row's root and is deferred. The PDF half was patched. Sharing uses the existing pin flow (15.4 precedent), and Country selection is Epic 14's tested flow.
  - `[low]` `[reject]` intent-alignment: proportional is declarative. Same as the blind row.
  - `[medium]` `[defer]` cross-story: Full results and preview reject the unsafe-integer body. This is the pre-existing 15.2 item, recorded again as a go-live blocker.
  - `[medium]` `[defer]` cross-story: the shared-token view, same root.
  - `[medium]` `[defer]` cross-story: the received-invite view, same root.
  - `[medium]` `[defer]` cross-story: the Python result and presented readers, same root.
  - `[medium]` `[defer]` cross-story: the capacity sampler, same root.
  - `[medium]` `[patch]` cross-story: no served `grandfather_malikiyya` envelope. Same fix as the new-codes row.
  - `[medium]` `[patch]` cross-story: no served `not_an_heir` envelope. Same fix.
  - `[low]` `[reject]` cross-story: no layered envelope carries a new code. They are plain enum labels that the layer allocation parsers accept through the same code lists, and generic layer parsing is covered.
  - `[medium]` `[patch]` cross-story: no full approval-refusal envelope. Same fix as the served approval test.
  - `[low]` `[reject]` cross-story: shared and received views with the new evidence. They use the same strict presented parser as the preview, which now parses served bodies carrying both codes.

## Design Notes

**Source transcription** (idpbarcelona.net/docs/recerca/marroc/pdf/nor_loi_70_03.pdf, French text of Law 70-03 with commentary, pp. 107–108, read 2026-12-12). The examples are commentary under art. 370, not statute text.
- **Ex. 1:** "Une femme est décédée à la survivance de son époux, de sa mère, d'un fils, de trois filles, de deux petits fils et de deux petites filles d'un fils prédécédé… l'épouse de ce dernier est toujours en vie."
  - Phase 1: 1/4 husband, 1/6 mother, son 2, the deceased son 2, daughters 1 each (base 12).
  - The son's estate: 1/6 father, 1/6 "aïeule", 1/8 wife, children 13 (base 24; ×864: 26, 26, 13, 13). "78/864 qui, simplifié, donne 13/144."
  - Phase 2, ×8640: husband 1965, mother 1310, son 1834, daughters 917 ×3, grandsons 260 ×2, granddaughters 130 ×2.
- **Ex. 2:** "Une personne est décédée à la survivance d'une épouse, de quatre fils, d'une fille, de deux petits fils et d'une petite fille d'une fille prédécédée… l'époux de la fille décédée est toujours en vie."
  - Phase 1: 1/8 wife, sons 14 each, daughters 7 (base 80).
  - The daughter's estate: 1/6 mother, 1/4 husband (3/12), sons 98, daughter 49 of 4800; her siblings get nothing. "245/4800 qui, simplifié, donne 49/960."
  - Phase 2, ×345600: wife 40995, sons 63770 ×4, daughter 31885, grandsons 7056 ×2, granddaughter 3528.
- **Art. 349 radd example:** wife 1/8, grandmother 1/6, daughter 1/2: "en réduisant le dénominateur commun de 24 à 19."
- **Art. 371 (text):** "Lorsque le legs est inférieur à cette part, il faut le compléter : s'il lui est supérieur, l'excédent est subordonné à l'approbation des héritiers."
- **Art. 302:** legs "de même rang" exceeding the third share it "au prorata".

Why the method changed: 15.1 recorded the phase-1 heir set as an open point for 15.5. With spouse and children only, ex. 2 gives 7/80 × 3/4 = 21/320, not 49/960.

## Verification

**Commands:**
- `python scripts/contract_fixtures_lock.py` then `git diff --stat contracts/` -- expected: only the new fixture, the lock and codes.json change.
- `uv run python manage.py test engine presets presentation i18n reports api.test_offsets api.test_country_basis api.test_contract_codes api.tests calc.test_engine_parity calc.test_switch_gate --noinput --keepdb --parallel 2 --exclude-tag slow` -- expected: all pass.
- `uv run python scripts/check_preset_immutability.py HEAD` -- expected: pass.
- `cd web && npm run i18n && npx tsc --noEmit -p . && npm test` -- expected: pass.
- `cd web && npm run build && npm run test:e2e -- country-law.spec.ts --project=chromium` -- expected: pass.

## Auto Run Result

Status: done

**Summary:** Morocco is now a versioned Country law, `ma@2004-02-05` (Family Code, Law 70-03). It is off in production: the checklist is unregistered and has 12 open blockers. Every rule cites an article of the code, with Maliki for gaps under art. 400.
- **Source:** the commentary's two worked examples under art. 370 were transcribed from the French text with commentary (idpbarcelona.net nor_loi_70_03.pdf, read 2026-12-12). They pass unit by unit: ex. 2 gives 49/960, and every share matches the printed 345,600 units; ex. 1 gives 13/144 of 8,640 units.
- **Method fix:** the transcription showed that the shared `two_phase` method undercounted the predeceased parent's heirs. Phase 1 now places the deceased's spouse, parents, other children and son's sons relative to the predeceased child.
- **Four new generic rule values**, keyed only on the value, with no Morocco branch:
  - `spouse_radd = included` (art. 349: spouses share in radd);
  - `distant_kin = excluded` (no distant-kin inheritance; the treasury case is refused as no heirs);
  - `grandfather_with_siblings = shares_with_malikiyya` (arts. 362–363: the grandfather takes the residue and every sibling is blocked);
  - `bequest_offsets = credit_and_top_up_with_approval` (art. 371: a voluntary bequest above the beneficiary's part refuses, because heirs' approval is not modelled).

**Deviation from the spec:** the Family contract has no person for the deceased, so phase 1 infers the deceased's gender from a surviving wife or husband. A spouse-free family with a living parent of the deceased is refused (`invalid_family`), and this is deferred.

**Files changed:**
- `presets/ma/2004-02-05.toml`, `presets/ma/2004-02-05.checklist.toml`, `presets/README.md`: the version file, the unregistered checklist and the README note.
- `engine/bequest.py`, `engine/rule_set.py`, `engine/single.py`, `engine/kinship.py`, `engine/core.py`, `engine/proof.py`: the phase-1 heir set and the four values, in the solver and in Interview blocking.
- `engine/contracts/codes.py`, `contracts/codes.json`, `web/src/contracts/codes.ts`, `calc/proof.py`: the additive codes `grandfather_malikiyya` and `not_an_heir`, with no version bump.
- `presentation/citations.py`, `presentation/bequest.py`: citations for the new codes; the new offsets value is presented like `credit_and_top_up`.
- `i18n/terms/{ar,en,fr}.json`, `i18n/tests.py`, `web/src/i18n/*`: the statute name and the new proof texts, all pending review.
- `engine/tests/test_morocco_rules.py`, `presets/test_morocco.py` (new); `engine/tests/test_bequest.py` (`TwoPhaseTests`, with the derivation); `presentation/tests/test_citations.py`, `reports/tests.py`, `web/src/contracts/contracts.test.ts`, `web/e2e/country-law.spec.ts`: the tests.
- `contracts/fixtures/presented_result/country-bequest-ma-fr.json`, `contracts/fixtures.lock.json`: the French ex. 2 presented fixture, produced by the real presentation.
- `deferred-work.md`, `epic-12-copy-review-checklist.md`, `epic-12-proof-refusal-review-packet.md`: the handoff, and the regenerated copy checklist and proof packet.

**Review:** 40 findings (high 4, medium 21, low 13, false 2), from one combined deep codex pass.
- **Patched:** 7 fixes covering 17 findings (4 medium entries, 3 low entries), sent to the same sonnet implementer:
  - excluded distant kin no longer change the arts. 362–363 family match;
  - the malikiyya text is generic and cites art. 362;
  - the malikiyya option is null;
  - served approval tests (at the part, and one unit over);
  - served previews carrying the new codes, parsed strictly;
  - a French real-PDF case;
  - eg and zz regressions.
- **Deferred:** 5 items, listed in the frontmatter:
  - the missing Interview input for a predeceased child's spouse (high; a go-live blocker);
  - the deceased's gender missing from the Family;
  - the stepparent and half-sibling assumption;
  - currency;
  - the 15.2 unsafe-integer offsets.
- **Rejected:** 11 rows (9 low, 2 false), each with its reason in the triage log:
  - proportional abatement unreachable by design (3 rows);
  - daughter-line depth limited by the vocabulary;
  - the Babel label (a recorded departure);
  - contradictory spouse-edge input;
  - offsets asked before an unmappable family refuses;
  - layered, shared and received envelopes (2 rows);
  - the sibling who died before the deceased (false);
  - Story 15.6 (false).

**Follow-up review:** recommended, because four medium entries were patched. Unverified risks:
- The new French Morocco real-PDF test is skipped on this host, where WeasyPrint is missing. Its expectations may need adjusting where it runs.
- The excluded-kin filter in Malikiyya Interview blocking is new logic that has had only its own tests.

**Verification:**
- `scripts/contract_fixtures_lock.py`: only the new fixture, the lock and `codes.json` changed under `contracts/`. `check_preset_immutability.py HEAD`: exit 0.
- `manage.py test engine presets presentation i18n reports api.test_offsets api.test_country_basis api.test_contract_codes api.tests calc.test_engine_parity calc.test_switch_gate --keepdb --parallel 2 --exclude-tag slow`: 1061 ran, OK, 5 skipped (the real-PDF tests).
- `npm run i18n` ok; `npx tsc --noEmit` clean; `npm test` 1088 pass, 0 fail.
- `npm run build` ok; the country-law e2e on chromium: 17 passed, including the French Morocco story at 320px.
- Matrix audit: every row has a passing, unskipped test in `presets/test_morocco.py` or `engine/tests/test_morocco_rules.py` (77 Morocco tests ran, none skipped).

**Residual risks:**
- All new ar/fr/en copy (the statute name, the malikiyya text and the not-an-heir text) needs native and owner review.
- Morocco stays Beta and unregistered until the owner closes the blockers:
  - the effective date and the official Arabic text;
  - the art. 372 lineage;
  - the phase-1 heir mapping;
  - spouse radd;
  - the art. 371 order and approval;
  - arts. 369/302;
  - simultaneous deaths;
  - arts. 362–363;
  - the required topics;
  - the reform recheck by 2027-01;
  - the commentary examples.
- Served Morocco cases cannot include a predeceased child's spouse until the Interview has an input path for one, so phase 1 omits that spouse.
- The version date 2004-02-05 (BO 5184) was chosen by the agent, not the owner; a blocker confirms it.
