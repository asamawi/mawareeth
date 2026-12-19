---
title: 'Deliver the UAE preset with statute-backed tests'
type: 'feature'
created: '2026-12-20'
status: 'done'
baseline_revision: '07517ec4bbaab15d580412c2673e6e314b19e03d'
review_loop_iteration: 0
followup_review_recommended: true
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-17-context.md'
  - '{project-root}/_bmad-output/implementation-artifacts/spec-17-2-deliver-the-jordan-preset-with-statute-backed-tests.md'
warnings: ['oversized']
deferred:
  - summary: >-
      No log test checks that a family's gift or voluntary-bequest amounts stay out of application logs.
    evidence: |-
      The verification-gap reviewer found that api/views.py _set_offset accepts the amount and no test (api/test_offsets.py,
      the preset AppPathTests) captures logs around a nonzero offset write. Generic api code shared by every bequest preset
      (eg, ma, jo, ae); pre-existing, not caused by the UAE data release.
    location: >-
      api/views.py:197
    severity: medium
---

<intent-contract>

## Intent

**Problem:** No preset yet calculates under UAE Federal Decree-Law 41/2024. Its sons' and daughters' line obligatory bequest (art. 179), radd excluding spouses (art. 233), distant kin beside a sole spouse (arts. 234–238), akdariyya (art. 239) and mushtaraka (art. 240) need a cited, immutable data release that stays off in production until the owner checks it.

**Approach:** Add the immutable version `presets/ae/2025-04-15.toml` and an unregistered checklist listing every open blocker. Only existing rule values are used, so the engine does not change. Add the statute name to the ar/en/fr catalogs as `pending`. `preset.ae.notice` already exists (Epic 16.3) and is not touched. Prove the release with derived known-answer tests on the real file, modelled on `presets/test_jordan.py`, including the app path through a temp registry and a synthetic passing checklist.

## Boundaries & Constraints

**Always:**
- **Owner decision (2026-12-20):** the refusal of a non-Muslim deceased or a home-country-law election is deferred to a follow-up story. That story adds a religion/election question and UAE-neutral refusals, because the only existing religion refusal text names Lebanon's 1959 law. The same decision says a Shia deceased is refused under the UAE preset. The same follow-up delivers that refusal, because `sect = "sunni_only"` would serve Lebanon's text for `other_religion`. Both are open go-live blockers, and `[settings]` stays empty.
- **Version file fields:**
  - `schema_version = 1`, `id = "ae"`, `version = "2025-04-15"` (the digest's in-force date, confirmed by a blocker);
  - `default_school = "maliki"` ([ASSUMPTION]: art. 1 names only "Islamic Sharia");
  - `default_currency = "AED"`;
  - `[settings]` empty (killing, mixed religion, pregnancy, unknown death order and no heirs all refuse).
- **Header comments** cover the law, the art. 1 gap and the Maliki assumption, the owner decision above, the date source, and the research source (`statute-jordan-uae-r2-1.md`, uae.shushin.io unofficial translation). Every `checked_on` is `2026-11-16`, the research access date. A comment says this records the research check, not an owner check.
- **Rules:**
  - `grandfather_with_siblings = "shares"`, `akdariyya = true`, `mushtaraka = true`, `father_blocks_his_mother = true`, `malikiyya_disputed = true`;
  - `spouse_radd = "excluded"`, `radd_position = "radd"`, `distant_kin = "ranked_classes"`;
  - bequest: `bequest_method = "two_pass"`, `bequest_lines = "sons_and_daughters"`, `bequest_son_line_depth = "unlimited"`, `bequest_daughter_line_depth = "unlimited"`, `bequest_ancestor_blocking = "own_descendants"`, `bequest_excluded_if_heir = true`, `bequest_cap = "one_third"`, `bequest_split = "male_double"`, `bequest_offsets = "credit_and_top_up"`, `bequest_competing = "obligatory_first"`.
- **Citations:** statute `ae_personal_status_41_2024`, with these article strings:
  - `spouse_radd` and `radd_position` "233";
  - `distant_kin` "236";
  - `akdariyya` "239";
  - `mushtaraka` "240";
  - "179" for every bequest key;
  - `gap_provision` "1".
  - `{ gap_school = "maliki" }` for `grandfather_with_siblings` (no article found), `father_blocks_his_mother` and `malikiyya_disputed`. Each gap value equals Maliki's, as `presets/registry.py` requires.
- **Checklist `presets/ae/2025-04-15.checklist.toml`:** `registered = false`, no `[[checks]]`, `recheck_by = "2027-06"`, and a `recheck_trigger`. Open `[[blockers]]`, each with a short note:
  - the effective date 2025-04-15;
  - the official gazette text (every article comes from an unofficial translation, and the portals could not be read);
  - the Maliki default (art. 1);
  - the art. 240 mushtaraka split (the summary says males double, tradition and this file say equal; the engine has no 2:1 value);
  - the grandfather-with-siblings article (not found; Maliki gap);
  - the art. 179 "or were given the amount in life" offset wording;
  - the arts. 234–238 distant-kin class order and 2:1 (only classes 1, 2 and 4 are supported);
  - the non-Muslim and home-country-law refusal (owner decision, deferred);
  - the Shia refusal (owner decision 2026-12-20, deferred with it);
  - required topics: killer and religion art. 203 and simultaneous deaths art. 205, refused for now; unborn art. 243 refused (the medical-report reserve is not modelled); no heir goes to a charitable waqf under art. 241, refused (`no_heirs_unsupported`); apostate art. 179 and missing person art. 242 are not modelled, since no question exists yet;
  - the derived fixtures, checked at go-live;
  - the daughter's-line depth, limited by the relationship vocabulary (to son_of_daughter and daughter_of_daughter);
  - the statute-name wording and its owner review.
- **Copy:** `statute.ae_personal_status_41_2024`, `review: "pending"`:
  - en "UAE Federal Decree-Law 41/2024 on Personal Status";
  - ar "المرسوم بقانون اتحادي رقم 41 لسنة 2024 في شأن الأحوال الشخصية";
  - fr "Décret-loi fédéral n° 41/2024 sur le statut personnel (Émirats arabes unis)".
  - Record it in `deferred-work.md` and the epic-12 copy checklist counts for native and owner review, as 17.2 did.
- Every expectation is labelled as derived from the digest (no published UAE worked example exists) and is checked at go-live. Settings that agree with Maliki get regression tests only. Assert per-person shares, `blocked_by`, the `school_rule` tag where shown, bequest exclusion reasons and source keys, and that each total is 1 counting `unallocated`.
- Every School, compare, `sa`, `lb`, `eg`, `ma`, `jo`, `zz` and `zy` result stays byte-for-byte unchanged.

**Never:**
- Change `engine/`, `presentation/` logic, `calc/`, contract code or contract versions. Add no `ae` branch anywhere.
- Edit any merged version file, any other checklist, `presets/testing/*`, or the existing `preset.ae.notice` or any other existing message text.
- Register the version, or add `[[checks]]`, `reviewed_by` or `reviewed_on`.
- Add a `sect` setting, a new fact question or a refusal code (that is the deferred follow-up).
- Add a contract fixture or an e2e spec.

## I/O & Edge-Case Matrix

All rows run on the real UAE file through `calculate`. "Maliki" means `school_rule_set('maliki')`. The Deceased is male by default. "S†"/"D†" is a son or daughter who died before or with the Deceased (`died_before_or_with`). All values below were computed on the engine with these exact rules on 2026-12-20.

| Scenario | Input | UAE output | Maliki |
|---|---|---|---|
| Son's line, capped | wife W, son L, S† → son G + daughter Gd | G 2/9, Gd 1/9, W 1/12, L 7/12; branch S hypothetical 7/16, capped 1/3 | W 1/8, L 7/8, G and Gd 0 `son` |
| Daughter's line (contrast with jo) | son L, D† → son B + daughter Bd | B 2/9, Bd 1/9, L 2/3; branch D, line `daughter`, 1/3 | L 1, B and Bd 0 `heirs` |
| Both lines, aggregate cap | son L, S† → son G, D† → son B | G 2/9, B 1/9, L 2/3 (hypotheticals 2/5 and 1/5 scaled to 1/3) | L 1 |
| Grandchildren already heirs | W, father, mother, S† → G + Gd, no living son | W 1/8, father 1/6, mother 1/6, G 13/36, Gd 13/72; G and Gd excluded with reason `heir` | same shares |
| Daughter's son already an heir | W, D† → son B | W 1/4, B 3/4 (distant kin); B excluded with reason `heir` | refused |
| Gift offset | the son's-line family with a lifetime gift to the S branch | credit and top-up, as in the Jordan gift test | — |
| Competing | the son's-line family with a voluntary bequest past 1/3 | obligatory first, the excess abated | — |
| Unknown offsets | the son's-line family, offsets unanswered | `facts_required`, no numbers | — |
| Radd excludes spouse | wife, daughter | 1/8, 7/8, daughter tagged `radd` | the same shares, tagged `radd_later_scholars` |
| Lone daughter | daughter | 1, `radd` | 1, `radd_later_scholars` |
| Sole spouse + distant kin (art. 236) | husband, son_of_daughter | 1/2, 1/2 | refused `distant_kin_unsupported` |
| Class 1, 2:1 | son_of_daughter, daughter_of_daughter | 2/3, 1/3 | refused |
| Class 4 sides | paternal_aunt, maternal_uncle | 2/3, 1/3 | refused |
| No heir (art. 241) | wife alone | refused `no_heirs_unsupported` | wife 1/4, unallocated 3/4 |
| Akdariyya (regression) | husband, mother, grandfather, sister | 1/3, 2/9, 8/27, 4/27 | same |
| Mushtaraka (regression) | husband, mother, 2 maternal brothers, brother | 1/2, 1/6, 1/9 each to the three siblings, tagged `mushtaraka` | same |
| Grandfather + brother (regression) | grandfather, brother | 1/2, 1/2 | same |
| Refused facts | killing, mixed_religion, pregnancy, unknown_death_order = true | refusal, no numbers | — |

</intent-contract>

## Code Map

- `presets/jo/2019-06-02.toml` and `presets/jo/2019-06-02.checklist.toml`: templates for the layout, comments, citation inline tables and blocker notes.
- `presets/test_jordan.py` (858 lines): the template for `presets/test_uae.py`.
  - Helpers `load_data`, `solved`, `by_person`, `run`, `person_shares` and `proof_of`, the `ROWS` table, the family builders, and `presented_cap`.
  - `FileTests`, the row and bequest tests, `CitationTests`, `GateTests`, `passing_checklist`/`eligible_registry`, `AppPathTests`, `CurrencyTests` (`lifted()`) and the budget tests.
  - Copy its structure and swap `jo`→`ae`, Hanafi→Maliki and art. 279→179.
- `engine/tests/test_bequest.py:37` `doc(...)` and `:58` `filled(...)`: family builders and offset filling.
- `engine/bequest.py`: under `sons_and_daughters`, a `daughter` heads a branch with `line = 'daughter'`. The exclusion reasons are `ancestor`, `heir` and `depth`.
- `engine/rule_set.py:16-41,120-130`: the schemas and `_school_rules('maliki')` (`shares`, mushtaraka true, akdariyya true, malikiyya_disputed true, `radd_later_scholars`, distant kin `refused`).
- `presets/registry.py:62-125`: `citation_problems` and `_gate_failures`. A gap-cited value must equal the default School's, and a bequest key cannot be gap-cited. `REQUIRED_TOPICS` is at `:20`.
- `i18n/terms/{ar,en,fr}.json`: add `statute.ae_personal_status_41_2024` after `statute.jo_personal_status_15_2019` (en `:96`). `preset.ae.notice` (`:1031`) already exists and is not touched.
- `web/src/i18n/validate.ts:71`: the required-key list has every `statute.*` key, so add the new one there. `i18n/tests.py:44-52` follows the same pattern, so check whether statute keys are listed and mirror `jo`. `web/src/i18n/validate.test.ts`: mirror whatever 17.2 added for `statute.jo_…`. Regenerate `web/src/i18n/catalog.generated.ts` with `npm run i18n`.
- `presets/README.md:47-70` (value matrix) and `:91` (the Jordan section): update the UAE matrix rows that are now settled (`ranked_classes` for the UAE, `radd`, akdariyya art. 239, mushtaraka art. 240 [TO CONFIRM]), and add a UAE section.
- `engine/tests/test_jordan_uae_algeria_rules.py` `VALUE_MATRIX`: update only if a UAE row there contradicts the values above. Keep `open` rows that are still open.
- `_bmad-output/implementation-artifacts/deferred-work.md` (the `## Story 17.2 (Jordan preset)` section at `:1060` is the pattern) and `epic-12-copy-review-checklist.md`.
- `_bmad-output/implementation-artifacts/bmad-build-auto-result-17-3-deliver-the-uae-preset.md`: the earlier halt record, now resolved by the owner decision. Delete it.

## Tasks & Acceptance

**Execution:**
- `presets/ae/2025-04-15.toml`: the version file, as in Boundaries.
- `presets/ae/2025-04-15.checklist.toml`: the unregistered checklist with every blocker.
- `i18n/terms/{ar,en,fr}.json`, `web/src/i18n/validate.ts`, `web/src/i18n/validate.test.ts`, `i18n/tests.py` (only where 17.2 changed the equivalents), and the regenerated `web/src/i18n/catalog.generated.ts`: the statute name, pending.
- `presets/test_uae.py` (new), with a module docstring saying every expectation is derived from the digest, not a published example, and is checked at go-live:
  - file tests: exact rules, empty settings, citations, Beta, `checked_on`, the gap provision, and the comments recording the owner decision, the Maliki assumption and the date source;
  - checklist tests: unregistered, no checks, and the blocker ids including the non-Muslim and Shia refusal blockers;
  - every I/O matrix row with its Maliki comparison. The distant-kin, radd and both-lines rows also run on a reversed entry order;
  - the bequest proof: line `daughter` and `son` branches, hypothetical and capped values, exclusion reasons, and steps citing art. 179 in ar/en/fr;
  - the deciding rules citing their article in ar/en/fr (art. 233 on the radd row, art. 236 on the distant-kin row, art. 240 on mushtaraka), and a Maliki-gap heir giving the gap text with art. 1;
  - gate tests: the repo lists nothing and has no problems, and a registered copy with no checks names its failures;
  - the app path through `eligible_registry`, as `AppPathTests` in `test_jordan.py` does:
    - the presets list with Beta in every locale;
    - the served `preset.ae.notice` text in every locale;
    - the same per-person fractions in every locale for the daughter's-line family;
    - save, reopen and share keep `ae@2025-04-15`;
    - draft and shared PDF HTML;
    - the implicit AED currency;
    - refused facts giving no numbers and a 409 PDF;
    - no names or answer values in logs;
  - an engine budget under 200 ms per matrix family, and the 50-heir preview p95 under 1 s pinned to `ae`.
- `presets/README.md`, and `engine/tests/test_jordan_uae_algeria_rules.py` only if it contradicts the file: the UAE section and matrix rows.
- `_bmad-output/implementation-artifacts/deferred-work.md`: a `## Story 17.3 (UAE preset)` section covering:
  - the pending statute name;
  - the follow-up story for a UAE religion/election question, with a non-Muslim refusal, a home-country-law refusal and a Shia refusal (owner decision 2026-12-20), each with UAE-neutral copy;
  - the art. 240 2:1 mushtaraka value, if the owner confirms males double.
- `epic-12-copy-review-checklist.md`: the pending copy counts.
- Delete `_bmad-output/implementation-artifacts/bmad-build-auto-result-17-3-deliver-the-uae-preset.md`.

**Acceptance Criteria:**
- Given the merged repo, when the production registry loads, then `ae` is neither listed nor resolvable, `problems` is empty, and `presets/ae/2025-04-15.toml` parses with the rules above.
- Given a temp registry where a synthetic checklist passes the gate, when the daughter's-line family is pinned to `ae@2025-04-15` in each of ar, en and fr, then the preview and the draft PDF HTML show the same exact per-person shares, the bequest citing art. 179, Beta, the pin and the UAE notice, and save, reopen and share keep the pin.
- Given any School, compare, `sa`, `lb`, `eg`, `ma`, `jo`, `zz` or `zy` case, when it is calculated, then the result is unchanged and the existing suites pass with no expectation edited.

## Spec Change Log

## Review Triage Log

### 2026-12-20 — Review pass
- Reviewers: one combined read-only codex call (tier deep, 99 kB diff) covering blind-hunter, edge-case-hunter, verification-gap, intent-alignment and cross-story-contract. The cross-story-contract layer found no contract shape changed. The patches touched 2 files, so they went to codex (tier standard), and the parent ran the tests.
- verdicts: 22 findings — high 0, medium 5, low 15, false 2, maybe-false 0 (blind 12, edge 6, verification-gap 3, intent-alignment 1, cross-story-contract 0)
- findings:
  - `[medium]` `[patch]` blind: the report assertions search the whole HTML, so swapped beneficiary rows pass — `assertReport` now reads table rows with `reports.tests.RenderedReport` and matches relationship, fraction and amount per row.
  - `[low]` `[reject]` blind: the privacy test checks only some strings — the 15.4/17.2 precedent; names and question names are asserted. The offset-amount part is the deferred verification-gap row.
  - `[low]` `[reject]` blind: a refused preview might expose bequest or money fields — the shared refusal presentation is covered by the generic api and presentation suites; no ae-specific path exists (17.2 precedent).
  - `[low]` `[reject]` blind: share links are redeemed with the owner's client — public redemption is generic and covered in the api share tests; a second client is new setup for an ae-independent path.
  - `[low]` `[reject]` blind: the competing-bequest test has the same final shares as the baseline — under `proportional` the shares would differ, so the test does distinguish `obligatory_first`; the 17.2 precedent is the same.
  - `[low]` `[patch]` blind: the gift test asserts only the grandchildren — W and L were asked for from a hand derivation (see the patch result).
  - `[low]` `[patch]` blind: the mushtaraka siblings are all male, so equal and male-double splits agree — added the mixed-sex row (husband, mother, maternal brother, maternal sister, brother → 1/2, 1/6, 1/9 × 3).
  - `[low]` `[patch]` blind: distant-kin classes never compete — added son_of_daughter, maternal_grandfather, paternal_aunt → 1, 0, 0 with `nearer_distant_kin`, in both entry orders.
  - `[low]` `[reject]` blind: the engine budget omits the refusal paths — refusals stop before distribution and are cheaper; the 15.4/17.2 precedent.
  - `[low]` `[patch]` blind: the Arabic statute name is only checked as non-empty — it is now pinned exactly.
  - `[low]` `[patch]` blind: the "only radd_position differs" test allows any subset — it now asserts exactly `{radd_position, distant_kin}` and is renamed (the Design Notes sentence was imprecise: distant_kin also differs from Maliki's `refused`).
  - `[low]` `[patch]` blind: the README says "any depth" while the vocabulary stops at the daughter's children — one sentence was added.
  - `[low]` `[patch]` edge: the mixed-sex mushtaraka case — same fix as the blind mushtaraka row.
  - `[low]` `[patch]` edge: class precedence — same fix as the blind class row.
  - `[false]` `[reject]` edge: a test clock before the synthetic 2026-11-30 checks — the run date is 2026-12-20, CI clocks do not run backwards, and 17.2 has the same precedent.
  - `[medium]` `[patch]` edge: report rows can be swapped — same fix as the blind report row.
  - `[low]` `[reject]` edge: the privacy test is narrow — same as the blind privacy row.
  - `[false]` `[reject]` edge: no Maliki comparison on the gift and competing rows — the I/O matrix gives "—" for Maliki on those rows, so none is required.
  - `[medium]` `[patch]` verification-gap: PDF checks allow swapped grandchildren — same fix as the blind report row.
  - `[medium]` `[patch]` verification-gap: the akdariyya proof could lose art. 239 — added a citation test: the grandfather and sister carry the Maliki gap with art. 1 and art. 239 in ar/en/fr.
  - `[medium]` `[defer]` verification-gap: no log test checks offset amounts — `_set_offset` and its logging are generic api code shared by every bequest preset, with the gap also present in `api/test_offsets.py`. It is pre-existing and not caused by this data release.
  - `[low]` `[reject]` intent-alignment: the owner's "shia is to be refused" may mean an executable refusal now, while the diff defers it with the non-Muslim refusal — the parent told the owner before implementing that the Shia refusal joins the deferred follow-up (`sect = "sunni_only"` would serve Lebanon's 1959-law text for `other_religion`). The preset is unregistered, and the `shia-refusal` blocker stops go-live without it. Surfaced in the final report.

## Design Notes

The contrast with Jordan is the daughter's line: the same `son L, D† → son B` family gives B nothing under `jo` (no daughter branch) and 1/3 by bequest under `ae`. The both-lines hand reading: with S and D alive, the children of the deceased take 2/5, 2/5 and 1/5. The bequests are 2/5 + 1/5 = 3/5, so both are scaled by 5/9 to the 1/3 cap: G 2/9, B 1/9. The remaining 2/3 goes to L.

`radd_position = "radd"` (art. 233 sends the remainder to the fixed-share heirs) is the only core-rule value that differs from Maliki. It shows as the `radd` tag where Maliki shows `radd_later_scholars`, with the same numbers.

## Verification

**Commands:**
- `uv run python manage.py test presets i18n presentation reports engine calc.test_engine_parity api.test_country_basis api.test_estate_currency --noinput --keepdb --parallel 2 --exclude-tag slow` -- expected: all pass.
- `uv run python scripts/check_preset_immutability.py HEAD` -- expected: exit 0.
- `cd web && npm run i18n && npx tsc --noEmit -p . && npm test` -- expected: pass.

## Auto Run Result

Status: done

**Summary:** The UAE is now a versioned Country law, `ae@2025-04-15` (Federal Decree-Law 41/2024).
- It is data only, with no engine, presentation or contract change.
- It is off in production: the checklist is unregistered with 13 open blockers.
- Maliki fills the gaps under art. 1. That is an assumption, and a blocker confirms it.
- The preset applies:
  - the sons' and daughters' line two-pass Obligatory bequest (art. 179: any depth, a 1/3 cap shared across branches, 2:1, credit and top-up, excluded if an heir, before voluntary bequests);
  - radd excluding spouses (art. 233, the `radd` tag where Maliki shows `radd_later_scholars`);
  - ranked distant kin beside a sole spouse (art. 236);
  - akdariyya (art. 239);
  - equal mushtaraka (art. 240; "males double" is a blocker).
- No heir is refused as the art. 241 waqf case.
- Owner decision 2026-12-20: refusing a non-Muslim deceased, a home-country-law election and a Shia deceased is deferred to a follow-up story. Each is an open blocker and is recorded in deferred-work.md.
- The statute name is AI-drafted, pending review, in ar/en/fr. Every expectation is labelled as derived from the digest.

**Files changed:**
- `presets/ae/2025-04-15.toml`, `presets/ae/2025-04-15.checklist.toml`: the immutable version and the unregistered checklist with open blockers.
- `presets/test_uae.py` (new, 49 tests): file, rule-row, bequest-row, citation, gate, app-path (temp registry), currency and budget tests on the real file.
- `i18n/terms/{ar,en,fr}.json`, `i18n/tests.py`, `web/src/i18n/validate.ts`, `web/src/i18n/validate.test.ts`, `web/src/i18n/catalog.generated.ts`: `statute.ae_personal_status_41_2024`, pending, required in both validators.
- `presets/README.md`: the UAE section, the matrix row and the daughter's-line vocabulary limit.
- `_bmad-output/implementation-artifacts/deferred-work.md`, `epic-12-copy-review-checklist.md`: the 17.3 handoff, the follow-up refusal story and the pending copy count.
- `_bmad-output/implementation-artifacts/bmad-build-auto-result-17-3-deliver-the-uae-preset.md`: deleted (the halt it recorded was resolved by the owner decision).

**Review:** 22 findings (medium 5, low 15, false 2), from one combined deep codex pass. No contract shape changed.
- **Patched:** 8 entries (2 medium, 6 low), applied by codex (tier standard, 2 files):
  - per-row report assertions with `RenderedReport`;
  - the akdariyya Maliki-gap plus art. 239 citation test;
  - a mixed-sex mushtaraka row;
  - a distant-kin class-precedence row;
  - the Arabic statute name pinned;
  - the exact `{radd_position, distant_kin}` Maliki difference;
  - the README depth limit;
  - all four gift-offset shares (W 23/240, L 161/240, derived by hand).
  - The parent also fixed a positional `ROWS[6]` lookup that the new rows broke, and renamed three test names left over from Jordan.
- **Deferred:** 1 pre-existing item (no log test for offset amounts; generic api code), in the frontmatter.
- **Rejected:** 7 low and 2 false, with reasons in the triage log. The precedents from 15.4 and 17.2 cover the privacy, refusal, share-client, competing and budget rows. The clock claim is false, and so is the claim that the matrix requires Maliki comparisons on the offset rows. The Shia reading (an executable refusal now) was rejected because the deferral was stated to the owner before implementation, and the preset stays off.

**Follow-up review recommended:** true. Two medium entries were patched. The unverified risk is the patched test code itself: the `RenderedReport` row matching across ar/en/fr draft and shared reports, and the akdariyya mixed-source citation test, were added after review and never reviewed. The real-PDF path for `ae` is also not exercised on this host, where WeasyPrint is missing.

**Verification:**
- `manage.py test presets i18n presentation reports engine calc.test_engine_parity api.test_country_basis api.test_estate_currency --keepdb --parallel 2 --exclude-tag slow`: 863 OK after implementation, then 865 OK after the patches. 6 were skipped both times (the real-PDF tests).
- `check_preset_immutability.py HEAD`: exit 0.
- `npm run i18n`: ok (ar, en, fr). `npx tsc --noEmit`: clean. `npm test`: 1146 pass, 0 fail.
- Matrix audit: every I/O row has a passing test in `presets/test_uae.py`, and none is skipped.

**Residual risks:**
- Every UAE article comes from an unofficial translation. The owner must close 13 blockers before go-live, including the gazette text, the effective date, the Maliki default, art. 240, the grandfather article and the art. 179 offset wording.
- The non-Muslim, home-country-law and Shia refusals need the follow-up story before the preset can go live.
- The ar/fr statute name needs native and owner review.
