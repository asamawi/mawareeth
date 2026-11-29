---
title: 'Story 11.1 small cleanups: a loud presenter guard, an agreement parity test, the served single refusal and two stale references'
type: 'chore'
created: '2026-11-29'
status: 'done'
route: 'oneshot'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The Epic 11 follow-up review left five small 11.1 items in `deferred-work.md` (entry "Lower-priority 11.1 items"). None changes what a user sees today, but each is a trap for the next change.

**Approach:** Fix the five items directly. Do not change any contract, fixture or served shape.

1. **Presenter guard** (`presentation/present.py`, the `else` branch around line 176-188). `present()` drops `comparison_outcome` when a Sunni School Basis answer comes with fewer than four evaluations, which produces a PresentedResult that v4 refuses (`engine/contracts/presented.py:301-303`). In that case (School Basis, Sunni School, state `answer`, `len(out.evaluations) != len(codes.SUNNI_SCHOOLS)`), raise `PresentationError` (from `.money`, as at line 194) instead. A refused School stays as it is: `refused_outcome` gives one evaluation, and v4 accepts a refusal without an outcome. Add a test in `presentation/tests/test_present.py`.
2. **Agreement parity test** (`api/tests.py`, next to `test_presented_states_follow_the_legacy_status` around line 1502). The legacy decision (`_schools_agree`/`_signature` in `api/preview.py`) and `presented` (`compare(out).outcome`) decide agreement separately. Over `PREVIEW_FIXTURES`, assert both of these:
   - For a case with no School, `body.get('agreement') == 'all'` exactly when `presented['comparison_outcome'] == 'agreement'`.
   - For each Sunni School chosen on a case whose no-School body is `available` with agreement or is `choose_school`, an `answer` under that School reports `agreement` or `difference` to match.
3. **Served single refusal** (`web/src/app/[locale]/interview/share-preview.tsx` ~line 202-207 and `web/src/interview/results.ts` ~line 39-41). With exactly one distinct served refusal (`preview.presented.refusals`), show its served `text` instead of the client catalog sentence for `preview.reason`. Keep the catalog as the fallback when `presented` or its refusals are missing. Keep more than one refusal exactly as now. The texts come from the same catalog, so normally nothing visible changes; the served text is what every renderer shows. Update or add tests in `share-preview.test.tsx` and `results.test.ts` (or wherever `resultsState` is tested), including the fallback.
4. **Performance reference** (`api/test_preview_performance.py:41`). Index the chosen School by name, `dict(out.evaluations)[resolved.school]`, as `api/preview.py` does, not by `out.evaluations[0]`. Today's result is correct only because `outcome()` puts the chosen School first.
5. **Docstring** (`calc/adapters.py:170`, `present_calculation`): "v3" becomes "v4" (`CONTRACT_VERSIONS['presented_result']` is 4).

**Never:** bump a contract version, change fixtures under `contracts/`, change copy, or touch the Country Basis. Its API-level test belongs to Epic 14; keep that note as its own deferred entry.

</frozen-after-approval>

## Implementation Notes

**Bookkeeping:** remove the "Lower-priority 11.1 items" entry from `_bmad-output/implementation-artifacts/deferred-work.md`. In its place, keep a one-entry note that the Country Basis has no production path yet (`basis_from_madhab` builds only compare or school), so its API-level preview test belongs to Epic 14.

**Verification:**
- `uv run python manage.py test presentation.tests.test_present presentation.tests.test_parity engine.tests.test_contracts api.tests.PreviewTests api.test_preview_performance calc.test_switch_gate --noinput --keepdb --parallel 2 --exclude-tag slow` -- passes (adjust the class names if the parity test lives in another class).
- `cd web && npm test && npm run typecheck && npm run lint` -- passes, lint 0 errors.


### Implementation

- Presenter guard: `present()` now raises `PresentationError('incomplete_comparison', ...)` for a School Basis answer under a Sunni School with fewer than four evaluations; a refused School is untouched. New test `SchoolBasisComparisonTests.test_a_sunni_school_answer_without_all_four_evaluations_is_refused_loudly`. Surprise: `test_selected_school_output_is_unchanged_by_the_comparison` built exactly that one-evaluation Outcome; its "single" side now uses the Country Basis resolving to the same School (one evaluation, no comparison), same assertions.
- Parity: `api.tests.PreviewTests.test_legacy_agreement_matches_the_presented_comparison_outcome` over `PREVIEW_FIXTURES` (no-School cases), asserts `seen == {agreement, chosen_agreement, chosen_difference}`. A chosen School that refuses (Malikiyya) is skipped, since it is not an answer.
- Served single refusal: `resultsState` and the share preview now pass the served refusal texts whenever there is at least one (was more than one); the catalog sentence remains the fallback when `presented` or its refusals are missing. The refused-content derivation moved from the hook into an exported `refusedContent()` so it can be tested. Tests: `results.test.ts` (one refusal, fallback, updated Jafari expectation) and `share-preview.test.tsx`. Served text equals the catalog sentence for these fixtures.
- Performance reference: `dict(out.evaluations)[resolved.school]`. Docstring: v3 to v4.
- Bookkeeping: the "Lower-priority 11.1 items" entry in `deferred-work.md` is replaced by the Country Basis / Epic 14 note.
- Verification: the Python command ran 123 tests, OK. `npm test` 889 pass, 0 fail; `npm run typecheck` clean; `npm run lint` 0 errors (12 warnings, pre-existing kinds).

- Parent re-ran verification: Python 123 tests OK; `npm test` 889 pass, 0 fail; typecheck clean; lint 0 errors (12 pre-existing warnings).

## Review Triage Log

Blind Hunter ran as one sonnet subagent. No codex, gemini, hermes or qwen agent type was registered in this session, so the routing rule's last fallback applied.

- `false`: a single refusal could print twice. `share-preview.tsx:313-315` renders `refusals` or `reason`, never both, and `results.ts:92` does the same.
- `false`: `KeyError` in the perf reference. `outcome()` (`presentation/compare.py:28-31`) always evaluates the chosen School.
- `false`: `incomplete_comparison` could 500 a saved calculation. `present_calculation` and `api/preview.py` both pass `outcome()`, which evaluates all four Schools for a Sunni School Basis, so the guard is unreachable from production.
- `false`: the docstring disagrees with code. `CONTRACT_VERSIONS['presented_result']` is 4, and a grep finds no other "v3" PresentedResult mention.
- `false`: the relaxed test no longer covers the single-evaluation path. A one-evaluation Sunni School answer is now an error by design, and the Country Basis keeps the "selected output is unchanged" check.
- `low` (rejected): duplicated refusal derivation in `results.ts` and `share-preview.tsx`. It predates this change; both sides were updated together and are tested.
- `low` (rejected): no Arabic test of the served refusal, and a cast instead of `parsePreview` for the missing-`presented` fallback. The served text is passed through unchanged, whatever its locale.
- `low` (rejected): the parity test's extra previews and set-based check. The suite ran in 79 s, and the `seen` set assertion is the requested design (each branch must occur).
