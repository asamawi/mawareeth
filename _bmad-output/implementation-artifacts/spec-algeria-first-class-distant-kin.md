---
title: 'Algeria step 1: first-class distant kin with equal shares, and an art. 222 sentence that names no School'
type: 'feature'
created: '2026-12-24'
status: 'done'
baseline_commit: '5d42cabde79f076da22ff23fd6c5f916baff44bd'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/presets/README.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Algeria's Family Code names only daughters' and son's daughters' descendants as distant kin (art. 168), sharing equally. No engine value does this: the current file lets aunts, uncles and the mother's father inherit, and gives males double. The app also tells users that art. 222 refers gaps to the default School, but the article names none.

**Approach:** Add a `distant_kin` rule value, `first_class_equal`, and a gap sentence for Algeria. Source: `dz-go-live-review-sheet.md` items 10, 11 and 24 (owner's decisions, 2026-12-24).

## Boundaries & Constraints

**Always:**
- Under `first_class_equal` the first class shares equally by head and excludes every other distant relative. When only other distant kin would inherit, alone or beside a spouse, the family is refused with the existing `distant_kin_unsupported`, and no share is shown.
- Every existing rule value, School and Country gives the same shares, blocking, refusals and proof as before.
- The sentence, in English: "{statute}, art. {article} refers matters it does not address to Islamic Sharia, and names no School. Using the {school} School is this app's choice. The article does not itself set this share." It exists in all 8 languages, with `review: pending`.

**Never:** Edit any preset version file or checklist, or register Algeria; the new value reaches a preset in step 4. Change Saudi Arabia's or any other Country's sentence. Change the date question or add the art. 172 question (steps 2 and 3). Push.

## I/O & Edge-Case Matrix

Rules: Maliki default, `spouse_radd = "last"`, `distant_kin = "first_class_equal"`.

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Equal shares | Daughter's son, daughter's daughter | 1/2, 1/2 | N/A |
| Beside a spouse | Wife, daughter's son, daughter's daughter | 1/4, 3/8, 3/8 | N/A |
| Nearer class excludes | Daughter's son, mother's father, paternal aunt | 1, 0, 0; the last two blocked by `nearer_distant_kin` | N/A |
| Ordinary heir present | Daughter, paternal aunt | 1, 0; the aunt blocked by `heirs` | N/A |
| Only other distant kin | Paternal aunt; mother's father; maternal uncle and aunt | No shares | `distant_kin_unsupported` |
| Spouse and other distant kin | Wife, paternal aunt | No shares | `distant_kin_unsupported` |
| Lone spouse | Wife | 1 | N/A |
| Algeria gap source | Preset whose `gap_provision` is the Algerian Code | New sentence with "Maliki" and art. 222 | N/A |
| Other gap sources | Saudi Arabia; Egypt, Jordan, Lebanon, Morocco, UAE | Unchanged | N/A |

</frozen-after-approval>

## Code Map

- `engine/rule_set.py:25` -- allowed `distant_kin` values.
- `engine/kinship.py:18` `RANKED_CLASSES` -- read by `_is_blocked` and by `single.py` `distant_relative`, `distribute_distant_kin` and `solve`. Joining it gives class blocking for free.
- `engine/single.py:469-477` `distant_relative` -- the `_equal` suffix applies to class 4 only, which this value never shares. `:546` `_share_ranked_classes` -- `male` weight compares with `ranked_classes_equal` only. `:1023-1030` `solve` -- where the refusal is raised; an unblocked relative outside class 1 means nobody nearer is there.
- `presentation/citations.py` `_NO_SCHOOL_STATUTES`, `_context`, `_gap`, `sources_of` -- choose the sentence by statute. `sources_of` has `default_school`; `_context` doesn't yet.
- `i18n/terms/*.json` (8), `web/src/i18n/fixtures/terms/qa{a,b}.json` -- terms. `citation.gap_school` shows the `school` placeholder kind.
- `i18n/tests.py:46`, `web/src/i18n/validate.ts:71`, `validate.test.ts:67` -- required-key lists. `web/src/i18n/catalog.generated.ts` is generated: `npm run i18n:write`.
- `engine/tests/test_jordan_uae_algeria_rules.py` `VALUE_MATRIX`, `JordanCorrectedValueTests`, and the test comparing labels with the engine over many families -- patterns to follow.
- `presentation/tests/test_citations.py:145`, `presets/test_algeria.py:535` -- gap sentence tests; the second expects the old one.
- No new refusal or proof code, so `contracts/` and `web/src/contracts/` don't change.

## Tasks & Acceptance

**Execution:**
- [x] `engine/rule_set.py`, `engine/kinship.py`, `engine/single.py` -- add `first_class_equal` -- items 10 and 11.
- [x] `engine/tests/test_jordan_uae_algeria_rules.py` -- test every engine matrix row, entry order, conservation, and that labels mirror the engine for the new value -- guards the shares.
- [x] `i18n/terms/*.json`, `qaa.json`, `qab.json`, `i18n/tests.py`, `web/src/i18n/validate.ts`, `validate.test.ts`, `catalog.generated.ts` -- add `citation.gap_provision_sharia` -- item 24.
- [x] `presentation/citations.py` -- use it for `dz_family_code_84_11`, passing the default School's name.
- [x] `presentation/tests/test_citations.py`, `presets/test_algeria.py` -- the new sentence in every locale; Saudi Arabia's and a School-naming Country's unchanged.
- [x] `presets/README.md` -- document the value, add its matrix row for Algeria (step 4 applies it).
- [x] `deferred-work.md` -- add that UAE art. 1 also names no School but shows the default-School sentence.

**Acceptance Criteria:**
- Given the full existing test suites, when they run, then only the Algeria gap-sentence expectation has changed.
- Given the new sentence, when any locale renders it, then no placeholder is left and the School is in that language.
- Given `git diff`, when it is inspected, then no file under `presets/<country>/` changed.

## Implementation Notes

- `npm run i18n:write` also regenerated `epic-12-copy-review-checklist.md` (the `catalog:citation` row now counts 5 strings).
- The full Django suite (fast and both slow groups) and the web checks passed on 2026-12-25, on `development` with Jordan registered and Algeria step 2 on top.

## Spec Change Log

## Review Triage Log

One combined read-only Codex pass covered all the review layers. It found no product bug.

| Finding | Verdict | Evidence and route |
|---|---|---|
| The rendering test for the no-School sentence covers 3 of 8 languages | medium | Patched: it loops over the published languages. |
| No calculated family repeats a first-class relationship | low | Patched: two daughters' sons and a daughter's daughter get 1/3 each. |
| No calculated family has two wives | low | Patched: 1/8, 1/8, 3/8, 3/8. |
| The proof condition of the first class is not asserted | low | Patched: `distant_kin_ranked` with `distant_class_1`. |
| The README does not say the app offers only part of the first class | low | Patched. |
| Extra School lookup for the other countries | false | `_gap` already looks up the same term. |
| The gap School could differ from the default School | false | The gate refuses such a preset. |
| The label test does not check availability | false | `_options` in `engine/queries.py` does not depend on `distant_kin`. |
| Spec wording about the checklist and `validate.test.ts` | false | Record only; the implementation notes state what changed. |
| "Blocked by a nearer distant relative of the same class" is wrong when the nearer relative is in another class | medium | Existing text that also affects the ranked-class countries. Deferred. |

No contract shape changed for other stories.

## Verification

**Commands:**
- `uv run python manage.py test engine presentation i18n presets` -- expected: all pass.
- `uv run python manage.py test api calc reports` -- expected: all pass (needs the test database).
- `cd web && npm run i18n && npm run typecheck && npm run lint && npm test` -- expected: all pass, generated catalogue current.
