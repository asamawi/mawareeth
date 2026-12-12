---
title: 'Add the Egypt preset with verified bequest examples'
type: 'feature'
created: '2026-12-12'
status: 'done'
baseline_revision: 'f3cd1b758cfb50d9dd62558119b5be9effa2efe6'
review_loop_iteration: 0
followup_review_recommended: true
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-15-context.md'
  - '{project-root}/_bmad-output/implementation-artifacts/spec-14-8-deliver-the-saudi-arabia-preset-with-statute-backed-tests.md'
  - '{project-root}/_bmad-output/implementation-artifacts/spec-15-3-show-bequests-separately-with-cited-calculation-steps.md'
warnings: [oversized]
deferred:
  - summary: >-
      The Interview's blocked hints for a Country pin use the preset's default School, not the preset's rules.
    evidence: |-
      api/anonymous_case.py:497 case_school() maps a pin to its default School, and heir_options() is built from it.
      Under Egypt, a paternal aunt entered beside a maternal grandfather is not hinted as blocked, but Egypt blocks her.
      A full brother beside a grandfather is hinted as blocked, but Egypt gives him half. This predates 15.4: the same
      path serves sa (grandfather blocks vs Hanbali sharing). The fix is a pin-aware heir_options, which touches Epic 14's
      Interview contract.
    location: >-
      api/anonymous_case.py:497
    severity: medium
  - summary: >-
      A later-death result whose distant-kin estate has no scholars' table drops every proof panel in Full results, shared and received views.
    evidence: |-
      engine/single.py distribute_distant_kin returns table None for both tanzil_equal (sa, pre-existing) and the new
      ranked_classes. engine/proof.py:148 then gives a layered result no table, and web/src/interview/results.ts:56-65
      sets proof null on every layered card. Reproduced by the cross-story reviewer with a two-estate response.
    location: >-
      web/src/interview/results.ts:56
    severity: medium
  - summary: >-
      Country results with an estate are always labelled SAR; Egypt's EGP (and Lebanon's LBP) default_currency is unused.
    evidence: |-
      calc/adapters.py:70 hard-codes Currency('SAR', explicit=True) for any session estate, and presentation honours the
      explicit flag. Predates 15.4 (lb has the same gap).
    location: >-
      calc/adapters.py:70
    severity: medium
  - summary: >-
      The son's line "unlimited" depth stops at great-grandchildren, because no relationship code exists below them (and none below a daughter's child).
    evidence: |-
      engine/bequest.py:21 LINEAGE and the relationship vocabulary (Epic 14.3) end at son_of_son_of_son and
      daughter_of_daughter. Deeper branches are refused as invalid_family, with no numbers.
    location: >-
      engine/bequest.py:21
    severity: low
  - summary: >-
      The 15.2 unsafe-integer offsets issue is reachable under Egypt: a huge estate with a one-cent gift gives an available preview both readers reject.
    evidence: |-
      Probe: the story family with estate 90000000000000.01 and a 0.01 gift returned available with an unsafe numerator.
      Already deferred in 15.2 (deferred-work.md:990), and it must be settled before Egypt goes live.
    location: >-
      engine/bequest.py:341
    severity: medium
---

<intent-contract>

## Intent

**Problem:** The shared Obligatory bequest step (15.1–15.3) has no real Country behind it. Egypt is the first law that needs it, and the engine cannot yet express two of its inheritance rules: the art. 22 grandfather with siblings, and four ranked classes of distant kin with males taking double.

**Approach:** Add the immutable Egypt version `presets/eg/1946-08-01.toml` with an unregistered checklist, so it stays off in production. Add two generic rule values to the engine and cite every rule. Prove it with known-answer tests on the real file: the source-transcribed Dar al-Ifta fatwa 8330 family, the art. 76–79 boundaries, every setting that differs from Hanafi, and the served Arabic preview, Full results, proof and draft PDF.

## Boundaries & Constraints

**Always:**
- **Owner decisions (2026-12-12):**
  - The version date is `1946-08-01` (owner decision; an open blocker confirms it against the official source).
  - Art. 22 uses the *case reading* below, not "better of".
- **Version file `presets/eg/1946-08-01.toml`:**
  - Header comments: Laws 77/1943 and 71/1946, Law 1/2000 art. 3 Hanafi default, and the owner decisions.
  - Each `checked_on` is `2026-11-16`, the research access date. The comment says it is a research check, not an owner check, the same as `sa`.
  - Fields: `schema_version = 1`, `id = "eg"`, `version = "1946-08-01"`, `default_school = "hanafi"`, `default_currency = "EGP"`. `[settings]` is empty (every situation refuses by default).
  - Rules:
    - `grandfather_with_siblings = "by_siblings_present"` (new)
    - `akdariyya = false`, `mushtaraka = false`
    - `spouse_radd = "last"`, `radd_position = "radd"`
    - `distant_kin = "ranked_classes"` (new)
    - `bequest_method = "two_pass"`, `bequest_lines = "sons_and_daughters"`
    - `bequest_son_line_depth = "unlimited"`, `bequest_daughter_line_depth = 1`
    - `bequest_ancestor_blocking = "own_descendants"`, `bequest_excluded_if_heir = true`
    - `bequest_cap = "one_third"`, `bequest_split = "male_double"`
    - `bequest_offsets = "credit_and_top_up"`, `bequest_competing = "obligatory_first"`
  - Citations:
    - `eg_inheritance_77_1943`: `grandfather_with_siblings` art. "22"; `spouse_radd` and `radd_position` art. "30"; `distant_kin` art. "31".
    - `eg_wills_71_1946`: art. "76" for `bequest_method`, `bequest_lines`, both depths, `bequest_ancestor_blocking`, `bequest_excluded_if_heir`, `bequest_cap` and `bequest_split`; art. "77" for `bequest_offsets`; art. "78" for `bequest_competing`.
    - `{ gap_school = "hanafi" }` for `akdariyya`, `mushtaraka`, `father_blocks_his_mother` and `malikiyya_disputed`.
    - `gap_provision` cites `eg_law_1_2000` art. "3".
- **Checklist `presets/eg/1946-08-01.checklist.toml`:** `registered = false` and no `[[checks]]` (AI research is never an owner check). Open `[[blockers]]`, each with a short note:
  - effective-date (the owner chose 1946-08-01; confirm against the official source);
  - art. 76 full text and explanatory memorandum: son's-line depth and the first-generation daughter's line;
  - constitutional challenge to art. 76 (recheck by 2027-01);
  - Law 219/2017 effects;
  - simultaneous-death scope (`died_before_or_with`);
  - zero-residue heir status: a residuary heir left nothing still counts as an heir for exclusion;
  - arts. 77–79 competing bequests and abatement;
  - art. 22 case reading (owner decision);
  - arts. 31–38 class membership, degrees and sides;
  - mushtaraka and akdariyya as Hanafi gaps (check art. 10 and around it);
  - Hanafi gap default (Law 1/2000 art. 3);
  - required topics: killer art. 5, religion art. 6, unborn arts. 42–43, missing art. 45, apostasy not found;
  - fatwa 8330 known answer to be confirmed by the owner.
- **`grandfather_with_siblings = "by_siblings_present"`** (generic engine value, keyed only on the rule value):
  - Applies when a grandfather meets full or paternal siblings, with no father and no male descendant.
  - Siblings first block each other by the ordinary rules, as if there were no grandfather. Blocked siblings are not counted (no *mu'adda*).
  - **Case (a):** an unblocked residuary sibling group exists (it contains a brother, or the sisters are residuary with a female descendant). The grandfather joins that group as one more brother, at weight 2, and they share the residue after the fixed shares. Siblings with fixed shares keep them.
  - **Case (b):** no sibling is residuary. The sisters take their ordinary fixed shares (1/2, 2/3, and the paternal sister's completing 1/6), and the grandfather takes the residue.
  - **Floor:** in either case, if his amount is 0 or less than 1/6 of the estate, he takes 1/6 as a fixed share. In case (a) the sibling group gets what is left, which may be 0. In case (b) the shares go into *'awl* when they exceed 1.
  - There is no "better of" comparison, no third of the remainder and no akdariyya. RuleSet must not require `akdariyya` for this value.
  - Proof: the existing grandfather rule is reused with an accurate new rule text for this value (`proof.rule.grandfather_by_siblings_present`, new PROOF_RULES code). The option is `muqasama`, `residue_after_shares` (new PROOF_OPTIONS code) or `sixth_of_estate`.
- **`distant_kin = "ranked_classes"`** (generic):
  - Distant kin inherit only when no ordinary non-spouse heir is unblocked.
  - Class 1: `son_of_daughter`, `daughter_of_daughter`. Class 2: `maternal_grandfather`. Class 4: `paternal_aunt`, `maternal_uncle`, `maternal_aunt`.
  - The lowest present class excludes the others (`blocked_by: nearer_distant_kin`).
  - Within class 1, members share 2:1 by head.
  - Within class 4, the father's side takes 2/3 and the mother's side 1/3. If only one side is present, it takes all. Within a side, 2:1.
  - A spouse takes its share as if there were no descendant (wife 1/4, husband 1/2), and the class shares the rest. A spouse with no distant kin takes everything (`spouse_radd = "last"`).
  - Proof condition codes are `distant_class_1`, `distant_class_2` and `distant_class_4` (new PROOF_CONDITIONS), with a new rule text `proof.rule.distant_kin_ranked` (new PROOF_RULES code), so the tanzil text "takes the place of" is never shown for this method.
  - The value must work in `engine/kinship.py` blocking (interview queries) as well as in `engine/single.py`, and must not raise `distant_kin_unsupported`.
- **Codes:** the new rule values, PROOF_RULES, PROOF_OPTIONS and PROOF_CONDITIONS codes are additive in `engine/contracts/codes.py`, `contracts/codes.json` and `web/src/contracts/codes.ts`, with no version bump (precedent 14.3 `98907b2b`). Any catalog/manifest test that enumerates codes is updated.
- **Copy:** `statute.eg_inheritance_77_1943`, `statute.eg_wills_71_1946` and `statute.eg_law_1_2000`, plus the new proof rule, option and condition texts, go in `i18n/terms/{ar,en,fr}.json` as `pending` review. They are recorded in `deferred-work.md` and the epic-12 copy checklist.
  - en statute names: "Egyptian Inheritance Law 77/1943", "Egyptian Wills Law 71/1946", "Egyptian Law 1/2000 (personal status procedure)".
  - The `bequest_lines` source must read "Egyptian Wills Law 71/1946, art. 76".
- School, compare, `sa`, `lb`, `zz` and `zy` results are byte-for-byte unchanged.

**Never:**
- Edit `presets/sa`, `presets/lb`, `presets/testing/*`, or any merged version file.
- Add an `if preset_id == 'eg'`-style branch: the engine reads only rule values.
- Register the version or add owner checks, a `reviewed_by`/`reviewed_on`, or any date beyond those above.
- Reconstruct fatwa 8330 from its totals: use the transcribed family and units below.
- Change bequest arithmetic, the PresentedResult shape or version, or the 15.6 prompt.
- Fix the 15.2 deferred unsafe-integer offsets.

## I/O & Edge-Case Matrix

All rows run on the real Egypt file. "Hanafi" is the comparison under `school_rule_set('hanafi')`.

| Scenario | Input | Egypt output | Note |
|---|---|---|---|
| Fatwa 8330 | wife, 3 sons, 2 daughters, predeceased daughter D with 5 sons + 3 daughters; zero offsets confirmed | each fraction × 59,904: wife 6,760; each son 11,830; each daughter 5,915; each grandson 896; each granddaughter 448; bequest 5,824; remainder 54,080 | every per-person unit asserted, not totals alone; also hypothetical 7/72 ≤ 1/3, steps cited art. 76 |
| Story family (UJ-1) | wife, son Hassan, daughter Mona, son Karim predeceased with son + daughter | grandson 2/9, granddaughter 1/9 (cap 1/3 from 7/20); wife 1/12; Hassan 7/18; Mona 7/36 | Hanafi: no bequest |
| Within-branch blocking | living son L; predeceased son S → living son X → X's son Y | X 1/3 (S's 1/2 capped); L 2/3; Y excluded (`ancestor`), no row | |
| Separate branches | living son L; predeceased son S → son A; predeceased daughter D → daughter B | hypothetical S 2/5 + D 1/5 = 3/5, scaled to 1/3: A 2/9, B 1/9; L 2/3 | |
| Already an heir | predeceased son S with son G, no living son | G inherits as `son_of_son`, excluded from bequest (`heir`) | |
| Depth | predeceased daughter → predeceased daughter → child | excluded (`depth`), son-line equivalent at depth 2 qualifies | |
| Gift offset | Story family, gift to Karim's son | credit + top-up per `credit_and_top_up` | |
| Competing | voluntary bequest to a beneficiary pushing the total over 1/3 | obligatory first, the excess abated | art. 78 |
| Unknown offsets | offsets unanswered | `facts_required` refusal, no numbers | |
| Art. 22 (a) | grandfather + full brother | 1/2, 1/2 | Hanafi 1, 0 |
| Art. 22 (b) | grandfather + one full sister | sister 1/2, grandfather 1/2 | owner case reading |
| Art. 22 (b) | grandfather + two full sisters | 1/3, 1/3, grandfather 1/3 | |
| Art. 22 (a) | daughter + grandfather + full sister | daughter 1/2, grandfather 1/3, sister 1/6 | |
| Floor (a) | husband + mother + grandfather + two full brothers | 1/2, 1/6, 1/6, 1/12 each | |
| Floor (b) | husband + mother + grandfather + full sister | 'awl to 9: 1/3, 2/9, 1/9, 1/3 | no akdariyya |
| No mu'adda | grandfather + full brother + paternal brother | 1/2, 1/2, 0 | |
| Art. 30 | wife alone | 1 | Hanafi 1/4 + unallocated |
| Art. 30 + class 1 | wife + son of daughter | 1/4, 3/4 | |
| Class 1 2:1 | son of daughter + daughter of daughter | 2/3, 1/3 | `sa`: 1/2, 1/2 |
| Class order | maternal grandfather + son of daughter | 0, 1 | |
| Class order | maternal grandfather + paternal aunt | 1, 0 | |
| Class 4 sides | paternal aunt + maternal uncle + maternal aunt | 2/3, 2/9, 1/9 | |
| Spouse + class 4 | husband + paternal aunt + maternal uncle | 1/2, 1/3, 1/6 | |
| Refused facts | killing = true | refusal, no numbers | default settings |

</intent-contract>

## Code Map

- `engine/rule_set.py:16-41` `RULE_SCHEMA` (add the two values); `:102-103` the `shares`→akdariyya check (leave it as is: it is keyed on `shares`); `_school_rules` (unchanged).
- `engine/single.py`:
  - `:133` `grandfather_blocks_siblings`, `:170-181` `gf_meets_siblings`, `gf_shares_with_siblings`, `paternal_siblings_counted_out`: these assume the classical `shares`.
  - `quote_brother`/`quote_sister`/`quote_paternal_*` (`:294-320`, `:477-540`): the `with_grandfather` branches; under the new value, siblings classify as if no grandfather.
  - `quote_grandfather` `:331`.
  - `distribute` `:601-700`: `gf_mode`, the options list `:655-660`, and akdariyya.
  - `distant_relative` `:424-436`, `distribute_distant_kin` `:441-475`.
  - The refusal `:904-910`.
  - `solve` `:900`.
- `engine/kinship.py:60-68` (`DISTANT_KIN`, places), `:196-206` (`_is_blocked` for distant kin and `siblings_blocked`).
- `engine/core.py:28` (`'distant_kin': 'residue'` mapping), `engine/proof.py:17` (rule-key constants): read them to see whether new rule codes need mapping.
- `engine/bequest.py`: read-only. `apply`, `_discover` (exclusion reasons `heir`/`depth`/`ancestor`), and the competing step `:322-331`.
- `engine/contracts/codes.py:13-16` (PROOF_RULES/CONDITIONS/OPTIONS), `contracts/codes.json`, `web/src/contracts/codes.ts:15-17`; `api/test_contract_codes.py`.
- `presentation/citations.py` (`used_keys`, `sources_of`): check that the new rule codes map to the `grandfather_with_siblings` and `distant_kin` citation keys.
- `presets/registry.py` (gate, `citation_problems`), `presets/tests.py` (`:247` every version file cites a known statute term; `:311` the real repo has no problems and lists nothing), `presets/README.md`.
- **Template:** `presets/test_saudi.py` (story 14.8, `31884cd5`): `load_data`, `solved`, the ROWS/DISTANT matrices, citations in ar/en/fr, the gate, the app path through a temp registry with a synthetic passing checklist, and budgets.
- `engine/tests/test_bequest.py`: the family builders with lineage edges, offsets and the `all_none`/filled helpers. `api/test_offsets.py` `OffsetBase.lineage()`/`all_none()` for a served bequest case. `api/test_country_basis.py:298` `registry_with_versions` (temp-registry patch pattern), `reports.report.render_html` for PDF HTML.
- `engine/tests/test_distant_kin.py`, `engine/tests/test_country_rules.py`: reuse the families. Add a generic test for each new value with an inline rule set, separate from the Egypt file.
- `i18n/terms/{ar,en,fr}.json` (`statute.*` `:71`, `proof.option.*` `:315`, `proof.rule.*` `:350`, `proof.condition.*`), `i18n/copy-review.json`, `i18n/tests.py`. Regenerate `_bmad-output/.../epic-12-proof-refusal-review-packet.md` with `proof_review_packet` if new codes change it (the packet was already stale at the 15.3 baseline).
- `web/e2e/country-law.spec.ts:42-60`: the mocked bequest preview from `contracts/fixtures/presented_result/country-bequest.json`.

## Tasks & Acceptance

**Execution:**
- `engine/rule_set.py`, `engine/single.py`, `engine/kinship.py` (and `engine/core.py`/`engine/proof.py` if needed): the two generic values as specified. They are keyed only on rule values.
- `engine/contracts/codes.py`, `contracts/codes.json`, `web/src/contracts/codes.ts` (+ the code-parity tests): the new codes.
- `engine/tests/test_egypt_rules.py` (new): the generic values under an inline rule set (Hanafi defaults plus the new value). Every art. 22 and distant-kin row in the matrix, in reversed entry order too, checking `blocked_by`, proof rule/option/condition, and that every School, `sa` and `zz` result for the same families is unchanged.
- `presets/eg/1946-08-01.toml`, `presets/eg/1946-08-01.checklist.toml`, `presets/README.md` (Egypt note): as in Boundaries.
- `i18n/terms/{ar,en,fr}.json`, `i18n/copy-review.json`, `web/src/i18n/*` (only if web labels are needed): the statute names and proof texts, pending review.
- `presets/test_egypt.py` (new, modelled on `test_saudi.py`):
  - File tests: the exact rules and citations, Beta, `checked_on`, and the gap provision.
  - Every matrix row through `calculate`/`evaluate` on the real file. The fatwa test asserts each person's fraction × 59,904 equals the printed units and that the hypothetical is 7/72.
  - Hanafi comparisons.
  - `sources_of`/presented bequest sources in ar/en/fr, including "Egyptian Wills Law 71/1946, art. 76".
  - The gate: the real repo lists nothing and has no problems, and a registered copy lists failures.
  - The app path through a temp registry with a synthetic passing checklist and `today` 2026-12-01. The story family in `ar`: the preview and the shared/draft PDF HTML (`render_html`) show the same fractions, the bequest group row with the art. 76 citation, Beta and `eg 1946-08-01`. Save, reopen and share keep the pin.
  - Budgets: the engine is under 200 ms per matrix family. The 50-heir `api.capacity.Harness` case pinned to Egypt: 20 preview GETs, p95 under 1 s.
  - No answer values or names in the logs.
- `contracts/fixtures/presented_result/country-bequest-eg-ar.json` (+ relock with `scripts/contract_fixtures_lock.py`): the presented Arabic Egypt story family, produced by the real presentation. `presets/test_egypt.py` asserts the fixture equals the producer output.
- `web/e2e/country-law.spec.ts`: a mocked Egypt preview and Full results in `ar` from that fixture. Check the group row, the art. 76 citation, the beneficiary note, the remainder line, the proof steps, the Beta notice and the pinned version, RTL at 320px.
- `_bmad-output/implementation-artifacts/deferred-work.md`: a 15.4 entry covering the owner decisions, the research-date `checked_on`, the open blockers, the new pending copy, and the case-reading departure from the epic's "better of" wording.

**Acceptance Criteria:**
- Given the merged repo, when the production registry loads, then `eg` is neither listed nor resolvable, `problems` is empty, and `presets/eg/1946-08-01.toml` parses with the rules above.
- Given a test registry where a synthetic checklist passes the gate, when the story family is pinned to `eg@1946-08-01` in Arabic, then the preview, Full results (e2e), proof and draft PDF show the same shares, a separate bequest group row citing art. 76, Beta and the pinned version.
- Given any School, compare, `sa`, `lb`, `zz` or `zy` case, when it is calculated, then the result is unchanged.
- Given fatwa 8330's family, when the known-answer test runs, then it asserts every per-person unit against the source and is never skipped.

## Spec Change Log

## Review Triage Log

### 2026-12-12 — Review pass
- Reviewers: one combined read-only codex call (tier deep, 152 kB diff; the generated Arabic fixture and web catalog were left out of the diff file and read in the tree) covering blind-hunter, edge-case-hunter, verification-gap, intent-alignment and cross-story-contract. Patches went to the step-03 sonnet implementer because they touch more than 3 files.
- verdicts: 45 findings — high 0, medium 27, low 17, false 1, maybe-false 0
- findings:
  - `[medium]` `[defer]` blind: Interview hints use the default School for an Egypt pin — case_school() predates this story and serves sa the same way; deferred (pin-aware heir_options is an Epic 14 contract change).
  - `[medium]` `[defer]` blind: a ranked distant-kin estate with no table loses layered proof cards — tanzil_equal already returns table None; deferred.
  - `[medium]` `[defer]` blind: Egypt amounts show SAR — calc/adapters.py:70 hard-codes SAR; pre-existing (lb too); deferred.
  - `[medium]` `[patch]` blind: the grandfather text says "never less than a sixth" while 'awl pays 1/9 — fixed: ar/en/fr now say he takes a sixth as a fixed share, reduced with the others when shares exceed the estate (pending review).
  - `[low]` `[reject]` blind: a sibling zeroed by the floor cites the Hanafi gap, not art. 22 — rare zero-share row; the fix needs new cross-allocation citation branching.
  - `[low]` `[patch]` blind: the class 4 proof omits the side split — fixed: the condition text states 2/3 father's side, 1/3 mother's side, a lone side takes all, males double (pending review).
  - `[low]` `[reject]` blind: the daughter-line depth test expects invalid_family, never a depth exclusion — the matrix row's input cannot be expressed (no relationship below a daughter's child); the code refuses safely with no numbers, and the only fix is correcting the spec row.
  - `[low]` `[defer]` blind: "unlimited" son line stops at the relationship vocabulary — pre-existing 14.3/15.1 vocabulary; deferred.
  - `[low]` `[patch]` blind: the Egypt e2e rebuilds the envelope and checks six characters of the amount — fixed: the full group and remainder amount texts are asserted. The envelope sidecars keep their own parser tests (as in 15.3).
  - `[medium]` `[patch]` blind: Egypt PDF checks stop at HTML — fixed: an Arabic Egypt case was added to the real-PDF extraction test (skipped on this host, where WeasyPrint is missing).
  - `[medium]` `[patch]` blind: the 50-heir Egypt timing family reaches neither new path and skips response validation — fixed: the family adds a predeceased son with two children (a bequest branch), and every timed preview is parsed with parse_presented_result.
  - `[medium]` `[defer]` blind: the unsafe-integer offsets issue is reachable under Egypt — already deferred in 15.2; recorded again as a go-live blocker.
  - `[low]` `[reject]` edge: an exhausted sibling loses the art. 22 citation — as the blind row above.
  - `[medium]` `[patch]` edge: the floor text contradicts 'awl — fixed as above.
  - `[medium]` `[defer]` edge: Egypt amounts show SAR — as above.
  - `[low]` `[defer]` edge: deeper son-line branches cannot be calculated — as above.
  - `[medium]` `[defer]` edge: unsafe fraction under Egypt — as above.
  - `[low]` `[patch]` edge: the e2e checks only part of the amount — fixed as above.
  - `[low]` `[reject]` edge claim: the depth row is never reached — as the blind depth row.
  - `[false]` `[reject]` edge claim: the app path depends on the execution date — eligible_registry checks problems_on(today) against a synthetic checklist dated 2026-11-30, so any run date after that passes; no failing date can occur going forward.
  - `[low]` `[patch]` edge claim: the engine budget omits the offset, competing and depth families — fixed: within-branch, separate-branch, depth, gift-offset and competing families were added to the timed list.
  - `[low]` `[patch]` edge claim: the reversed loops compare only shares — fixed: they now compare blocked_by, rule, condition, option and kind per position.
  - `[medium]` `[defer]` verification-gap: Egypt Interview hints never exercise the pinned rules — the root is the pre-existing case_school(); deferred as above.
  - `[medium]` `[patch]` verification-gap: browser tests bypass the new proof codes — fixed: web/src/contracts/contracts.test.ts parses a result allocation and presented evidence carrying each of the six new codes.
  - `[medium]` `[patch]` verification-gap: the 50-heir check can pass with the new branches slow or malformed — fixed as the blind row above.
  - `[medium]` `[patch]` verification-gap: Arabic PDF assertions stop at HTML — fixed as above (the test is skipped here).
  - `[medium]` `[defer]` verification-gap other: a layered ranked estate loses its proof cards — as above.
  - `[medium]` `[patch]` verification-gap other: the floor text and the exhausted sibling's source — the floor text was fixed; the exhausted-sibling half was rejected as above.
  - `[medium]` `[defer]` intent-alignment: Interview blocking still uses Hanafi — as above.
  - `[medium]` `[patch]` intent-alignment: the new proof codes are tested through engine and helpers, not the browser boundary — fixed with the TS contract test.
  - `[low]` `[patch]` intent-alignment: the browser story is a reconstructed response — the amount assertions are fixed; the sidecars are as above.
  - `[medium]` `[patch]` intent-alignment: the report is checked at HTML — fixed with the real-PDF case.
  - `[low]` `[reject]` intent-alignment: the depth row shows a family refusal, not an exclusion — as the blind depth row.
  - `[low]` `[defer]` intent-alignment: class 3 and deeper son-line generations are outside the vocabulary — class 3 has no supported relationship (the spec names classes 1, 2 and 4); the son-line half is deferred as above.
  - `[low]` `[reject]` intent-alignment: the School regression compares shares, not full results — every existing School, compare, sa and lb test, the locked contract fixtures and calc parity pass unchanged on the full results.
  - `[medium]` `[defer]` cross-story: Full results, shared and received views drop layered proof for a table-less ranked estate — as above.
  - `[medium]` `[patch]` cross-story variant: grandfather muqasama has no full-boundary test — fixed with the TS contract test.
  - `[medium]` `[patch]` cross-story variant: grandfather residue_after_shares — the same fix.
  - `[medium]` `[patch]` cross-story variant: grandfather sixth_of_estate (the floor, with and without 'awl) — the same fix.
  - `[medium]` `[patch]` cross-story variant: distant_class_1 — the same fix.
  - `[medium]` `[patch]` cross-story variant: distant_class_2 — the same fix.
  - `[medium]` `[patch]` cross-story variant: distant_class_4 — the same fix.
  - `[medium]` `[defer]` cross-story variant: layered ranked result with table null — as the layered row above.
  - `[low]` `[reject]` cross-story variant: the Egypt bequest story's complete outer envelope — the revision, update, facts and offsets sidecars each have strict parser tests, and the parser merges them independently (15.3 precedent).
  - `[low]` `[reject]` cross-story variant: the Egypt offsets-unavailable response through the web — the TS suite already parses a Country offset refusal with the same envelope (web/src/api/case.test.ts:1470).

## Design Notes

- **Fatwa 8330, transcribed from the source** (dar-alifta.org/ar/fatwa/details/20658, read 2026-12-12; fatwa no. 8330, 2024-04-07, Prof. Shawki Allam).
  - The family: a wife, three sons, two daughters, and a predeceased daughter's five sons and three daughters. There are no other heirs.
  - Printed units: total 59,904; bequest 5,824 (each grandson 896, each granddaughter 448); remainder 54,080 (wife 6,760, each son 11,830, each daughter 5,915).
  - The base and the hypothetical shares are not printed. The derived 7/72 matches.
- **Story family check:** Karim's hypothetical share is 7/8 × 2/5 = 7/20 > 1/3, so the bequest is capped at 1/3. The heirs then share 2/3 under Hanafi rules: wife 1/8 → 1/12, sons:daughter 2:2:1 → Hassan 7/18, Mona 7/36. The total is 1.
- **The two new values are generic**, so Jordan (17.x) can reuse them. The names describe the method, not the country.

## Verification

**Commands:**
- `python scripts/contract_fixtures_lock.py` then `git diff --stat contracts/`: expected, only the new fixture and the lock change.
- `uv run python manage.py test engine presets presentation i18n reports api.test_offsets api.test_country_basis api.test_contract_codes api.tests calc.test_engine_parity calc.test_switch_gate --noinput --keepdb --parallel 2 --exclude-tag slow`: expected, all pass (the pre-existing stale proof-packet error is gone if the packet was regenerated, or else is recorded as pre-existing).
- `uv run python scripts/check_preset_immutability.py HEAD`: expected, pass.
- `cd web && npm run i18n && npx tsc --noEmit -p . && npm test`: expected, pass.
- `cd web && npm run build && npm run test:e2e -- country-law.spec.ts --project=chromium`: expected, pass.

## Auto Run Result

Status: done

**Summary:** Egypt is now a versioned Country law, `eg@1946-08-01`. The version date and the art. 22 case reading are the owner's decisions of 2026-12-12. It is off in production: the checklist is unregistered and has 13 open blockers, so production neither lists nor runs it. It applies the shared two-pass Obligatory bequest (Wills Law 71/1946 arts. 76–78) and the remainder rules of Law 77/1943, with Hanafi for gaps (Law 1/2000 art. 3). The engine gained two generic rule values, keyed only on the rule value, with no Egypt branch:
- `grandfather_with_siblings = by_siblings_present`: art. 22 by the siblings present. He shares as a brother with a residuary sibling group; otherwise the sisters keep their fixed shares and he takes the residue. He takes a fixed sixth whenever the method gives him less, with 'awl when the shares exceed the estate. There is no mu'adda and no akdariyya.
- `distant_kin = ranked_classes`: classes 1, 2 and 4, the nearest class first. Males take double. In class 4 the father's side takes 2/3 and the mother's side 1/3.

The Dar al-Ifta fatwa 8330 family, transcribed from the source, reproduces every printed unit of 59,904.

**Files changed:**
- `presets/eg/1946-08-01.toml`, `presets/eg/1946-08-01.checklist.toml`, `presets/README.md`: the version file, the unregistered checklist and the README note.
- `engine/rule_set.py`, `engine/single.py`, `engine/kinship.py`, `engine/core.py`, `engine/proof.py`: the two generic values, in the solver and in Interview blocking.
- `engine/contracts/codes.py`, `contracts/codes.json`, `web/src/contracts/codes.ts`, `calc/proof.py`: additive proof codes (2 rules, 1 option, 3 conditions), with no version bump.
- `presentation/citations.py`: the new rules cite `grandfather_with_siblings` and `distant_kin`.
- `i18n/terms/{ar,en,fr}.json`, `i18n/tests.py`, `web/src/i18n/*`: three statute names and the new proof texts, all pending review.
- `engine/tests/test_egypt_rules.py`, `presets/test_egypt.py` (new); `presentation/tests/test_citations.py`, `reports/tests.py`, `web/src/contracts/contracts.test.ts`, `web/e2e/country-law.spec.ts`: the tests.
- `contracts/fixtures/presented_result/country-bequest-eg-ar.json` and `contracts/fixtures.lock.json`: the Arabic Egypt presented fixture, produced by the real presentation.
- `deferred-work.md`, `epic-12-copy-review-checklist.md`, `epic-12-proof-refusal-review-packet.md`: the handoff, and the copy checklist and proof packet regenerated (the packet was stale since before 15.3).

**Review:** 45 findings (medium 27, low 17, false 1), from one combined deep codex pass.
- **Patched:** 8 fixes, sent to the same sonnet implementer, covering 23 findings (17 medium, 6 low). They fixed the grandfather floor text so it agrees with 'awl and stated the class 4 split. They extended the reversed-order proof checks, the engine budget families and the 50-heir Egypt case (now with a bequest branch, and every preview parsed strictly). They added a TS contract test for the six new codes, full amount assertions in the e2e, and an Arabic Egypt real-PDF case.
- **Deferred:** 5 items in the frontmatter, all pre-existing. The Interview hints use the default School for a pin. A layered table-less distant-kin result loses its proof cards. Amounts are always SAR. The relationship vocabulary limits son-line depth. The 15.2 unsafe-integer offsets.
- **Rejected:** 7 low and 1 false, each with its reason in the triage log:
  - the exhausted sibling's citation;
  - the depth row, whose daughter-line input cannot be expressed (no relationship below a daughter's child), so the family is refused with no numbers; correcting the spec row is the only fix;
  - the School regression compared by shares;
  - the outer browser envelope;
  - the Egypt offsets refusal through the web;
  - the registry-date claim (false).

**Follow-up review:** recommended (2 or more medium entries were patched). Unverified risk: the new Arabic Egypt real-PDF test is skipped on this host (WeasyPrint's native libraries are missing). Its digit-level expectations may need adjusting where it runs, because `pdftotext` may reorder RTL text.

**Verification:**
- `scripts/contract_fixtures_lock.py`: relocked; only the new fixture and the lock changed. `check_preset_immutability.py HEAD`: exit 0.
- `manage.py test engine presets presentation i18n reports api.test_offsets api.test_country_basis api.test_contract_codes api.tests calc.test_engine_parity calc.test_switch_gate --keepdb --parallel 2 --exclude-tag slow`: 977 ran, OK, 4 skipped (the real-PDF tests).
- `npm run i18n` ok; `npx tsc --noEmit` clean; `npm test` 1087 pass, 0 fail.
- `npm run build` ok; the country-law e2e on chromium: 16 passed, including the Arabic Egypt story.
- Matrix audit: every row has a passing test in `presets/test_egypt.py` or `engine/tests/test_egypt_rules.py`. The exception is the daughter-line half of the Depth row, whose input cannot be built: the test pins the safe `invalid_family` refusal, and the son-line half passes.

**Residual risks:**
- All new ar/fr copy (statute names, grandfather and class texts) needs native and owner review.
- Egypt stays Beta and unregistered until the owner closes the blockers: art. 76 limits, the constitutional challenge (recheck by 2027-01), Law 219/2017, simultaneous deaths, zero-residue heir status, arts. 77–79, art. 22, arts. 31–38, the mushtaraka and akdariyya gaps, the required topics and the effective date.
- The 15.2 unsafe-integer offsets must be settled before go-live.
