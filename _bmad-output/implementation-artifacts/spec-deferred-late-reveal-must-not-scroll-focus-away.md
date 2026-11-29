---
title: 'A late add-heir reveal must not scroll the page away from where focus has moved'
type: 'bugfix'
created: '2026-11-29'
status: 'done'
route: 'oneshot'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The deferred entry "In normal motion the smooth focus scroll can stop short" (Epic 11 follow-up review) blamed smooth scrolling. It is not the cause. After an heir is added, `StartCase` schedules a reveal (`web/src/app/[locale]/interview/start-case.tsx` ~340-376). In normal motion it runs on the new card's `transitionend`, or after 350 ms, and calls `section.scrollIntoView({ block: "nearest", behavior: "smooth" })` on the tree section. Under load it fires late, after the user has already tabbed on. The page is pulled back to the tree, and the focused control ends up off-screen. Evidence from a full chromium run of interview/accessibility/results (reproduced 1 of 1): the reveal's `scrollIntoView` was logged with `document.activeElement` = `editHeir:h3`, the last Heirs row. The failure is then `rowBottom 1433, toastTop 658, scrollY 2163`, the same numbers as the deferred entry.

**Approach:** When the reveal runs, scroll the page (`section.scrollIntoView`) only if focus is still on the element that was focused when the reveal was scheduled. Otherwise the user has moved on and their focus wins. The tree canvas's own `area.scrollBy` stays unconditional: it moves only the canvas, not the page. The reduced-motion path runs the reveal at once, so the same check is trivially true there; keep one code path. Keep the global `scroll-behavior: smooth`.

**Boundaries:** No change to the reveal's timing (350 ms or `transitionend`), the cancel logic (`pendingReveal`), or the canvas scrolling. No new copy or styles.

</frozen-after-approval>

## Implementation Notes

**Code map:**
- `web/src/app/[locale]/interview/start-case.tsx` ~340-376: the reveal effect. Record `document.activeElement` when the reveal is scheduled (in the effect). In `reveal()`, call `section.scrollIntoView` only when `document.activeElement` is still that element.
- `web/e2e/interview.spec.ts` ~2851-2854: remove the `test.fixme` (make it `test`) and delete the fixme comment above it. It describes the old diagnosis.
- Add an e2e test or extend the un-fixmed one so it is deterministic: add an heir, move focus to a Heirs row before the reveal fires, then assert the reveal did not scroll the page away. One way is to make the card's transition never end, so the 350 ms timer fires, then focus the last row and keep it in view. Use whatever is simplest and not timing-bound.
- If `start-case` has a unit test harness (look for `start-case.test.tsx` or similar), add a unit test there instead of, or as well as, the e2e test.
- Bookkeeping: remove the "smooth focus scroll can stop short" entry from `_bmad-output/implementation-artifacts/deferred-work.md` (Epic 11 follow-up review section). The reduced-motion failure that entry mentions (the row-clear poll near `interview.spec.ts:2840`, seen once in the epic gate) could not be tied to this cause: the reduced-motion reveal runs synchronously, and it passed in both full runs on 2026-11-29. Add a new deferred entry for it that says so.

**Verification:**
- `cd web && npm test && npm run typecheck && npm run lint` -- passes, lint 0 errors.
- `cd web && npm run build && npx playwright test e2e/interview.spec.ts e2e/accessibility.spec.ts e2e/results.spec.ts --project=chromium` -- the whole run passes, including both "in normal motion…" tests. Before the fix, en failed in every full run.

### Implementation

- `web/src/app/[locale]/interview/start-case.tsx`: the reveal effect records `document.activeElement` when it schedules, and `reveal()` calls `section.scrollIntoView` only while that element still has focus. Canvas `area.scrollBy`, timing and `pendingReveal` are unchanged.
- `web/e2e/interview.spec.ts`: removed `test.fixme` and the old diagnosis comment. Added "a late add-heir reveal does not scroll the page once focus has moved to a Heirs row". It is not timing-bound: card transitions are disabled, the 350 ms timer is captured instead of run, focus moves to the last Heirs row, then the captured reveal is run by hand and the test asserts no page-level `scrollIntoView` on `[data-tree]`. It fails (Received 1) with the check removed and passes with it. There is no start-case unit harness, so no unit test.
- `deferred-work.md`: removed the "smooth focus scroll can stop short" entry; added a new entry for the one-off reduced-motion row-clear failure, saying it could not be tied to this cause.
- Verification (from `web`): `npm test` 889 pass / 0 fail; `npm run typecheck` clean; `npm run lint` 0 errors (12 existing warnings); `npm run build` ok; playwright interview+accessibility+results chromium: 336 passed, 0 failed (4.5m), including both "in normal motion" tests.
- Parent re-ran verification: `npm test` 889 pass, 0 fail; typecheck clean; lint 0 errors; full chromium interview + accessibility + results 336 passed, 0 failed (the second clean full run; before the fix, en failed in every full run).

## Review Triage Log

Blind Hunter ran as one sonnet subagent. No codex, gemini, hermes or qwen agent type was registered in this session, so the routing rule's last fallback applied, and the review fix also went to a sonnet subagent.

- `low` (patched): the new e2e test was negative-only, so it would pass vacuously if the `[data-tree]` match drifted. Added a control case in which focus stays put and the page does scroll.
- `false`: the guard wrongly skips the scroll when focus moves inside the tree section. Focus inside the section means the browser has already scrolled it into view, so the reveal's page scroll is not needed. `area.scrollBy` moves only the canvas, which the intent keeps unconditional.
- `false`: the un-fixmed test has no fix aimed at its cause and no full-suite proof. Logging tied the failure to the late reveal (`activeElement` = `editHeir:h3` at `scrollIntoView`), and two full runs after the fix passed 336 of 336.
- `low` (rejected): the test relies on the literal 350 ms and the `data-tree` attribute, and covers only en. The control case now catches a drift, and the guard is locale-free.
- `low` (rejected): the `transitionend` path is not tested separately. Both paths call the same `reveal()`, where the guard lives.
