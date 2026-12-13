---
title: 'Deferred 15.2: keep bequest offsets within the safe-integer bound'
type: 'bugfix'
created: '2026-12-13'
status: 'done'
baseline_commit: 'e91a868fd80a5125830d4bd369e37c7997da941e'
baseline_revision: 'e91a868fd80a5125830d4bd369e37c7997da941e'
review_loop_iteration: 0
followup_review_recommended: false
context: []
warnings: ['oversized']
deferred:
  - summary: >-
      The safety check stops at the first estate: a later death can multiply a safe bequest share past the safe-integer bound.
    evidence: |-
      Codex reproduced a first-estate result that passes `_is_safe`, then reaches a final denominator of 10530000000000117 after a beneficiary's share passes to 13 sons; the Python presented-result parser rejects it. The guard runs inside `engine/bequest.py` `apply`, before `engine/core.py` layers later estates. Fix by checking the final layered result (and applying the same round-once fallback), or by a reviewed refusal.
    location: >-
      engine/core.py:186-200
    severity: medium
---

<intent-contract>

## Intent

**Problem:** Gifts and voluntary bequests enter the Obligatory bequest step as `amount_minor / estate_minor`. The `obligatory_first` abatement (`shrink`) divides by a sum of those fractions, so odd amounts give shares above the contract's safe-integer bound (2^53 - 1). Example: estate SAR 900000.01, gift 0.01, voluntary bequests 400000.01 and 200000.02 give 16200001889999971/72900009720000099. The preview, shared link, received view and PDF parsers then reject the result. Rounding to whole currency units does not help: in a simulation, about 42% of random families stayed unsafe.

**Approach (owner decisions 2026-12-13):** Calculate exactly, as today. Only when a number the step produces would pass the safe bound, recalculate once with each person's summed gift and summed voluntary bequest rounded to the nearest 1/10000 of the estate. The proof says that rounding happened. If a number is still unsafe after rounding, raise an internal error, which the API logs and serves as a 500. There is no new refusal reason or family-facing refusal copy.

## Boundaries & Constraints

**Always:**
- Every family whose bequest numbers are safe today gets a byte-identical result, proof and presented output. All existing expected values in tests and contract fixtures stay unchanged.
- Rounding unit: `Fraction(round_half_up(sum_minor * 10000 / estate_minor), 10000)`, with ties rounded up. It applies per person and per kind (gifts, voluntary), to the same sums `_amounts` builds today. A nonzero amount may round to 0.
- Rounding is all or nothing: on the fallback, every gift and bequest is rounded, not only the ones that caused the overflow.
- Validity checks stay on the raw `amount_minor`: recipient, nonzero, estate required and `bequest_offsets = 'none'` refusals. Rounding never turns a refusal into a result, or a result into a refusal, except through the arithmetic that follows it (for example the art. 371 approval comparison uses the rounded values on the fallback).
- "Unsafe" means any numerator or denominator above `MAX_SAFE` (from `engine/contracts/values.py`) in what `apply` emits: every allocation share, `base`, `bequest`, `remainder`, `unallocated` and every `fraction_body` in the evidence.
- The safety check also runs when there are no offsets. If such a result is unsafe, rounding is not possible, so the internal error is raised.
- When rounding happened, the evidence carries the extra key `offsets_rounded: {'numerator': 1, 'denominator': 10000}`. The key is absent otherwise, so existing proofs keep their bytes. Presentation then adds one `offset` step, after the offset steps and before `split`, with the new catalog term `bequest.step.offsets_rounded` (placeholder `unit`, formatted with `fmt.fraction`). It cites the `bequest_offsets` statute like the other offset steps.
- The internal error is a new `UnsafeBequestFraction(RuntimeError)` in `engine/bequest.py`. It is not a `Refused` and is not a `ContractError`, so `engine/core.py` does not catch it and the request ends in Django's logged 500. Its message holds no amounts or names.
- `engine/queries.py` `_qualifies` (the 15.6 School-result prompt) catches `UnsafeBequestFraction` and returns `False`, so a School preview never fails because of it.
- New copy goes in `i18n/terms/{ar,en,fr}.json` with `review: pending`, joins the `catalog:bequest` copy-review group (which stays pending), and is regenerated into the web catalog (`cd web && npm run i18n:write`). It is recorded in `deferred-work.md` for native and fiqh review.
- en text: "The exact gifts and bequests gave numbers too large to calculate, so each person's gifts and each person's voluntary bequests were rounded to the nearest {unit} of the estate." Write fr and ar drafts in the same register as the neighbouring `bequest.step.*` terms.

**Never:**
- Round when the exact result is safe, or round only some offsets.
- Add a refusal reason, a contract code, a contract version bump, a migration, a runtime setting or web UI code. The web gets only the regenerated catalog.
- Change any existing translation text or any existing test expectation.
- Approximate shares (no denominator limiting) or guard the later-death layering beyond the bequest step.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Safe exact | Any existing test family with offsets (for example `cap_split(amount=900, gifts=[('G',300)])`) | Same result and evidence as before; no `offsets_rounded` key; no rounding step | None |
| Review example | `cap_split`-style family under `obligatory_first`, estate 90000001, gift 1, voluntary bequests 40000001 and 20000002 | Result calculated; every number at most `MAX_SAFE`; evidence has `offsets_rounded` 1/10000; credits are multiples of 1/10000; the presented steps include the rounding step | None |
| Rounded to zero | The review example, where the gift of 1 minor unit rounds to 0 | The gift is treated as 0 on the fallback, so no offset is credited for it | None |
| Still unsafe | A rule set whose bequest numbers exceed the bound even with rounded offsets (forced in tests by patching the module's bound or unit) | `UnsafeBequestFraction` raised from `engine.calculate` | API: 500 and logged, no amounts in the log |
| Prompt query | School case whose qualifying calculation raises `UnsafeBequestFraction` | The law does not qualify; the School preview is served normally | Caught in `_qualifies` |

</intent-contract>

## Code Map

- `engine/bequest.py:204-211` `_amounts` -- builds the per-person offset fractions. Add a rounded variant (or a `unit` argument) here.
- `engine/bequest.py:310-435` `apply` -- refactor the arithmetic from line 351 to line 435 into a helper that takes `gifts, voluntary` and returns `(result, evidence)`. `apply` calls it exactly, checks safety, and only if unsafe and `nonzero` offsets exist calls it again with the rounded amounts and marks the evidence. Unsafe again, or unsafe with no offsets: raise. The `facts_required`, `invalid_family` and approval `Refused` raises keep their order.
- `engine/bequest.py:442` `_evidence` -- where `offsets_rounded` is added on the fallback.
- `engine/proof.py:43` `fraction_body`; `engine/contracts/values.py:10` `MAX_SAFE` -- reuse.
- `engine/core.py:186-200` -- calls `bequest_module.apply` and catches only `Refused`. Leave it unchanged.
- `engine/queries.py:272-277` `_qualifies` -- add `UnsafeBequestFraction` to the caught errors there (returns `False`).
- `presentation/bequest.py:77-93` -- the offset steps. Append the rounding step when `evidence.get('offsets_rounded')`.
- `i18n/terms/en.json:925-937` -- neighbouring `bequest.step.offset_*` terms to copy the shape from. `i18n/copy-review.json:1426` holds the `catalog:bequest` group. `i18n/tests.py` checks parity and placeholders.
- `engine/tests/test_bequest.py:302-350` -- `cap_split`, `rules(bequest_competing=...)` and the offset tests to extend.
- `presentation/tests/test_bequest_presentation.py` -- the presentation tests to extend.

## Tasks & Acceptance

**Execution:**
- `engine/bequest.py` -- add `UnsafeBequestFraction`, `OFFSET_UNIT = 10000`, a safety check over the emitted numbers, and the exact-then-rounded fallback as described in the Code Map -- fixes the overflow without changing any safe result.
- `engine/queries.py` -- catch `UnsafeBequestFraction` in `_qualifies` -- keeps School previews working.
- `presentation/bequest.py` -- add the rounding step -- so the family can see that rounding happened.
- `i18n/terms/{ar,en,fr}.json`, `i18n/copy-review.json`, `web/src/i18n/*` (generated by `npm run i18n:write`) -- add the term `bequest.step.offsets_rounded`, pending review -- the copy.
- `engine/tests/test_bequest.py` -- tests for every matrix row except the prompt query. The review example asserts that every number is safe, that `offsets_rounded` is present, and that the credits are k/10000. Add one test that an existing safe family's evidence has no `offsets_rounded`. The still-unsafe row patches the bound or unit -- covers the matrix.
- `engine/tests/test_queries.py` (or the existing prompt test module) -- the prompt-query row, by patching `bequest.apply` to raise -- covers `_qualifies`.
- `api/test_offsets.py` -- one test on the existing `zy` fixture (`obligatory_first`, under `PRESETS_ALLOW_UNCHECKED`): the review amounts (estate 90000001, gift 1 to G, voluntary bequests 40000001 to G and 20000002 to H, the son's gift 0) are stored through the existing offset and estate commands. The preview then returns 200 with the rounding step, and every fraction in the body is at most `MAX_SAFE`. If those amounts stay safe for this family, pick amounts that a direct engine check shows unsafe, and record them in the test -- covers the first acceptance criterion.
- `presentation/tests/test_bequest_presentation.py` -- evidence with `offsets_rounded` gives the rounding step with the unit text and the `bequest_offsets` source; evidence without it gives no such step -- covers presentation.
- `_bmad-output/implementation-artifacts/deferred-work.md` -- under Story 15.2, add `resolved_by` to the unsafe-integer entry, pointing to this spec. Add a new entry for native and fiqh review of `bequest.step.offsets_rounded` (all three drafts), and note that the later-death layering outside the bequest step is not guarded -- the handoff.

**Acceptance Criteria:**
- Given unsafe exact amounts stored on a `zy` case, when the preview is requested, then it returns 200, every fraction in the body is at most `MAX_SAFE`, and the presented bequest steps include the rounding text in the request's locale.
- Given any existing engine, presentation or contract fixture, when the suites run, then no expected value or locked fixture changes (`uv run python scripts/contract_fixtures_lock.py` leaves `contracts/` unchanged).

## Design Notes

The fallback is "exact first, round once, else fail": no result that is safe today changes. A one-cent edit can switch rounding on, which is why the proof says so whenever it happens. The 1/10000 base left a margin of about 24,000 times below `MAX_SAFE` in a 20,000-family simulation with three beneficiaries. The two-phase factor (Morocco) can multiply the denominators further, hence the final check and the 500.

## Verification

**Commands:**
- `uv run python manage.py test engine presentation i18n engine.tests.test_queries api.test_offsets api.test_bequest_prompt presets --noinput --keepdb --parallel 2 --exclude-tag slow` -- expected: all pass.
- `uv run python scripts/contract_fixtures_lock.py; git diff --stat contracts/` -- expected: no change under `contracts/`.
- `cd web && npm run i18n && npx tsc --noEmit -p . && npm test` -- expected: pass.

## Spec Change Log

## Review Triage Log

### 2026-12-13 — Review pass
- verdicts: 17 findings — high 0, medium 1, low 13, false 3, maybe-false 0
- findings:
  - `[low]` `[reject]` blind: rounding can make an exactly admissible voluntary bequest fail the art. 371 approval check — real, but reached only when the exact numbers already overflow and the amount sits within 1/10000 of the part; the fix needs an extra exact-decision branch. The spec says the approval check uses rounded values on the fallback.
  - `[low]` `[reject]` blind: rounding can push a within-cap case into `facts_required` under `bequest_competing = 'refused'` — same narrow window as the row above. No shipped preset uses `refused`; the fix adds branching.
  - `[low]` `[reject]` blind: if every offset rounds to zero, "no gifts recorded" and the rounding step both show — unreachable in practice: the overflow comes from the abatement over voluntary bequests above the cap, which cannot round to zero.
  - `[medium]` `[defer]` blind: the guard stops at the first estate, and a later death can multiply a safe share past the bound — pre-existing layering arithmetic outside the bequest step the deferred item names; recorded in frontmatter `deferred` and in deferred-work.md.
  - `[low]` `[patch]` blind: the API test stops at the Django response — added `parse_presented_result` on the served body and an exact rounding-step assertion (`api/test_offsets.py`).
  - `[low]` `[patch]` blind: the presentation test accepts any unit or statute — now asserts the exact catalog text with the formatted 1/10000 and source key `bequest_offsets` in ar/en/fr.
  - `[low]` `[patch]` blind: the documented HTTP 500 is unverified — the views serve a logged 503; the deferred-work handoff text is corrected to 503 (same root as the edge-case 503 row).
  - `[low]` `[reject]` edge: approval threshold crossed after rounding — same as the first blind row.
  - `[low]` `[reject]` edge: the `refused` rule gives `facts_required` after rounding — same as the second blind row.
  - `[low]` `[reject]` edge: all offsets round to zero give contradictory steps — same as the third blind row.
  - `[low]` `[patch]` edge: the error is served as 503, not 500 — confirmed at api/views.py:477-483; the deferred-work wording is fixed. The spec's intent block says 500, and that is recorded here instead of being edited.
  - `[low]` `[patch]` edge: the presentation test misses the unit and citation key — fixed with the blind row above.
  - `[low]` `[patch]` verification-gap: the rounded preview never reaches the strict parser — the API test now parses with the Python contract parser, which mirrors the web parser's integer bounds. `_is_safe` already covers the bequest step's `base`.
  - `[false]` `[reject]` verification-gap: the rounding proof is unverified through saved-case delivery and PDF — shared, received and report views call the same `presentation` builder; `bequest.build` has no delivery-dependent branch (`offer_prompt` only adds the 15.6 notice). The demonstration is a hypothetical future regression, not a defect.
  - `[low]` `[patch]` verification-gap: localized unit and citation unverified — fixed by the ar/en/fr loop in the presentation test.
  - `[false]` `[reject]` verification-gap other: deferred-work says 500 but the views return 503 — a duplicate of the patched 503 row, now corrected.
  - `[false]` `[reject]` intent-alignment: reading 2 (guard the final consumer boundary, including later deaths) diverges from the diff — the deferred item names the bequest step's fractions. The later-death part is real and deferred (row 4); this row adds no further defect.

## Auto Run Result

- **Summary:** The Obligatory bequest step calculates exactly. Only when a number it emits would pass 2^53 - 1 does it recalculate once, with each person's summed gifts and summed voluntary bequests rounded half up to the nearest 1/10000 of the estate. It then records `offsets_rounded` in the evidence, and presentation adds a cited rounding step before `split`. If the numbers are still unsafe, it raises `UnsafeBequestFraction`, which the existing preview and report handlers log by type only and serve as HTTP 503. The 15.6 School prompt treats that error as "does not qualify".
- **Files changed:**
  - `engine/bequest.py`: the exact-then-rounded fallback, the safety check and the error.
  - `engine/queries.py`: `_qualifies` catches the error.
  - `presentation/bequest.py`: the rounding step.
  - `i18n/terms/{ar,en,fr}.json`, `i18n/tests.py`, `web/src/i18n/{validate.ts,validate.test.ts,catalog.generated.ts}`: the new pending term and its required-key entry. The two validate files were needed beyond "only the regenerated catalog".
  - `epic-12-copy-review-checklist.md`: regenerated.
  - `engine/tests/test_bequest.py`, `engine/tests/test_queries.py`, `presentation/tests/test_bequest_presentation.py`, `api/test_offsets.py`: tests.
  - `deferred-work.md`: `resolved_by`, plus the copy and handoff entry.
- **Review:** 17 findings.
  - Patched (Codex, light tier): the 503 wording in deferred-work, the contract-parser check in the API test, and the ar/en/fr unit and citation assertions.
  - Deferred: one item, later-death layering overflow (medium).
  - Rejected: 3 false, and the rare rounding-boundary edge cases as low, each with its reason above.
  - Patched counts by verdict: high 0, medium 0, low 8 (3 fixes).
- **Follow-up review recommended:** false. No high or medium finding was patched.
- **Deviation from the intent block:** it says "Django's logged 500"; the actual behaviour is a logged 503 from the existing view handlers. The intent (logged internal error, no family-facing refusal) holds.
- **Verification:**
  - Django tests: `uv run python manage.py test engine presentation i18n engine.tests.test_queries api.test_offsets api.test_bequest_prompt presets --noinput --keepdb --parallel 2 --exclude-tag slow` ran against Postgres. It passed 636 tests before the patches and 636 after.
  - Contract fixtures: `scripts/contract_fixtures_lock.py` left `contracts/` unchanged.
  - Web checks: `npm run i18n`, `npx tsc --noEmit -p .` and `npm test` (1106 pass) all passed. The patches did not touch web files, so they were not rerun.
- **Residual risks:**
  - The later-death overflow is deferred.
  - Near the art. 371 limit and the cap, rounding can change the refusal outcome, but only in cases that previously could not be shown at all.
  - The ar/fr rounding text needs native review.
