---
title: 'Deferred 16.1: fix the flaky undo-toast obstruction e2e test'
type: 'bugfix'
created: '2026-12-19'
status: 'done'
route: 'oneshot'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The Playwright test `web/e2e/interview.spec.ts` "the obstruction follows the bar plus the floating toast, and the bar alone when the toast flows" (Story 9.11) fails intermittently. It failed the master CI run 50528201214 on `ef386eb3`, which blocked the Epic 16 deploy, after passing in PR #133's CI on the same tree. Story 16.1 deferred it as a race between the toast's 10 s timer and the preview timeout under `page.clock`.

**Approach:** Find the real cause and fix it in the test, unless the cause is a product bug. Keep the test's assertions: the obstruction is bar + gap + toast while the toast floats, the bar alone while it flows, and only the bar once the toast has gone.

</frozen-after-approval>

## Implementation Notes

**Root cause (measured, not the suspected race).** The Undo toast pauses its 10 s timer while it is hovered or focused (`web/src/app/[locale]/interview/undo-toast.tsx:70, 107-111`), as designed. The test clicks `[data-focus="add:son"]`, and Playwright leaves the pointer where it clicked. At 375×800 the floating toast can appear under that point, so the hovered toast never starts its timer, and `page.clock.fastForward(10_500)` cannot dismiss it.

- **Reproduction:** a probe logged `toast.matches(":hover")` just before the fast-forward over 30 runs. The toast was hovered in 17 runs, and exactly those 17 failed; all 13 unhovered runs passed. An earlier unprobed run failed 9 of 30, every time at `await expect(toast).toHaveCount(0)`.
- **The product is correct:** a person whose pointer rests on the toast should keep it on screen. No product change is needed.

**Fix (test only, `web/e2e/interview.spec.ts`).** After the click, `await page.mouse.move(0, 0)` parks the pointer on the navigation, which the toast never covers. The test then waits until the toast is not `:hover` before it measures anything, so the assumption is checked rather than hoped for.

**After the fix:** 50/50 passed with 2 workers and 80/80 with 6 workers (`--repeat-each`).

**Not reproduced:** CI's failure was the final `expect.poll` (the registered obstruction ≤ the bar's box), not `toHaveCount(0)`. In 160 local runs before and after the fix, every failure was `toHaveCount(0)`, and no run failed the final poll. A hover that ends partway through (the toast moving out from under the pointer on a resize) restarts the timer at a later fake time. That plausibly explains the CI variant, but it is not proven. Parking the pointer removes hover from the test entirely. If the final poll fails again, its trace will show a different cause.

**Files:** `web/e2e/interview.spec.ts` only.

**Review patch:** a second `:hover` check now runs just before the fast-forward, after the viewport resizes, so a pointer that ends up on the toast fails at that check instead of silently pausing the timer.

## Review Triage Log

Blind Hunter (Codex, standard tier; one pass, 5 findings):

- **maybe-false (medium if true), deferred.** The CI variant fails at the final obstruction poll, not at dismissal. Not reproduced in 160+ local runs. It would be settled by the trace of a recurrence (the registered obstruction, the bar's box and the preview state at failure).
- **low, rejected.** The final poll lets a zero obstruction pass while the bar is visible. This predates the change and is deliberate: the test comment calls it a bound because the registered height can lag the bar's new box under the fake clock. Tightening it would reintroduce that flake.
- **low, patched.** There was no hover check after the resizes and before the fast-forward. Added (see Implementation Notes).
- **low, patched.** Verification omitted the static build that `e2e/serve.mjs` serves. `npm run build` is now listed first.
- **false.** "`.claude/settings.local.json` is exposed in the worktree." It is not part of this change and is ignored by the user's global git ignore (`git check-ignore` matches `**/.claude/settings.local.json`).

## Verification

**Commands:**
- `cd web && npm run build` -- expected: success (`e2e/serve.mjs` serves `web/out`)
- `cd web && npx playwright test e2e/interview.spec.ts:2281 --project=chromium --repeat-each 50 --workers 2` -- expected: 50 passed
- `cd web && npx playwright test e2e/interview.spec.ts --project=chromium` -- expected: no regressions
- `cd web && npm run lint` -- expected: 0 errors
