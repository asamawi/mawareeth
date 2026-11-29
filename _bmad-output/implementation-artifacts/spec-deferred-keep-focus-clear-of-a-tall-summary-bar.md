---
title: 'Keep focus clear of a summary bar taller than a quarter of the viewport'
type: 'bugfix'
created: '2026-11-29'
status: 'done'
route: 'oneshot'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** When the Interview's fixed summary bar alone is taller than 25% of the viewport (for example 320x400 with WCAG text spacing), `--interview-obstruction` is capped at 25%. The scroll padding is then shorter than the bar, so a focused control can sit under it (WCAG 2.4.11). The 11.4 e2e currently codifies this as `Math.min(bar.height, 100)`.

**Approach:** Treat "the bar alone does not fit in 25% of the viewport" like compact landscape. Show the in-flow `SummaryOpenButton` instead of the fixed bar, so nothing fixed covers content. Switch back to the bar when the viewport grows enough for the last measured bar height to fit. Decision (owner, 2026-11-29): use the in-flow opener, not the whole bar rendered in flow.

**Decisions and boundaries:**
- The rule is `bar height > OBSTRUCTION_SHARE * window.innerHeight`, using the bar's last measured height (the bar is unmounted while the opener shows). Add a small exported helper in `web/src/interview/obstruction.ts`, e.g. `barFits(bar, viewport)`, beside `toastFloats`. The obstruction cap, the toast rules and `COMPACT_LANDSCAPE_QUERY` stay unchanged.
- Re-check on window resize, and (decision, owner, 2026-11-29, after review) whenever the preview's state changes (pending, ready, error, refused, idle): try the bar again, re-measure it, and give way to the opener again if it is still too tall, so a phone recovers the bar after a failure clears. Do not try to detect other content or text-spacing changes while the opener shows.
- A size-driven switch behaves exactly like a compact-landscape switch: an open sheet stays open and is not remounted. If focus was in the bar (chevron, Full results or Retry), it moves to the opener; if it was on the opener, it moves back to the chevron.
- There must be no flip-flop loop: one switch per measurement or resize, never one per render.
- Decision (owner, 2026-11-29): failure states follow the same rule. A failure bar too tall for 25% of the viewport (e.g. 234px at 375x800) becomes the opener, with Retry in the sheet; update the 9.11 e2e that expected the bar there.
- No new copy, no style changes to the bar or the opener, and no change to the shared/results pages.

</frozen-after-approval>

## Code Map

- See Implementation Notes (code map and implementation are already in place); the 9.11 test is in `web/e2e/interview.spec.ts` around line 2240-2280.

## Implementation Notes

- **Replan trigger (2026-11-29):** stopped at the failure-bar finding below; the user would notice it.


**Code map:**
- `web/src/app/[locale]/interview/share-preview.tsx:484-720` -- `COMPACT_LANDSCAPE_QUERY`, `SummaryOpenButton`, `SummaryBar` (registers `useObstruction("bar", box)`), and `SharePreviewSummary`, which picks `compact ? opener : bar` and carries focus through `carryFocus`/`subscribeCompact`. Make the choice `compact || tooTall`. Read the live height with `useObstructionHeight("bar")`, keep the last non-null value in state, and track `window.innerHeight` with a resize subscription.
- `web/src/interview/obstruction.ts` -- add the helper; keep `obstructionPx` as is.
- `web/src/interview/obstruction.test.ts` -- unit tests for the helper: at the limit, just over, and a zero viewport.
- `web/src/app/[locale]/interview/share-preview.test.tsx:495+` -- Story 11.4 compact tests with `stubCompact`. Add tests that drive the size rule with `setObstruction("bar", h)` and a stubbed `innerHeight` plus a `resize` event (happy-dom measures 0). Cover: tall shows the opener and no bar; growing the viewport brings the bar back; focus moves chevron → opener → chevron; an open sheet survives the switch.
- `web/e2e/interview.spec.ts:2880` -- rewrite "too tall at 320x400 with text spacing". Expect no `[data-summary-bar]`, a visible `[data-summary-open]`, the toast in `flow`, a scroll padding equal to the in-flow toast's registration (not a capped bar), and Undo still posting a restore. Resizing to 320x800 brings the bar back. Leave the 375x380 test at 2267 alone; its bar fits.
- Also check that the e2e tests at 320x640 (`interview.spec.ts:2788`, `accessibility.spec.ts:179`) still see the bar.

**Verification:**
- `cd web && npm test` -- all unit tests pass.
- `cd web && npm run typecheck && npm run lint` -- clean.
- `cd web && npx playwright test e2e/interview.spec.ts e2e/accessibility.spec.ts --project=chromium -g "320|compact|too tall"` -- passes.

### Implementation

- **Decisions:** `barFits(bar, viewport)` in `obstruction.ts` (`bar <= OBSTRUCTION_SHARE * viewport`). `SharePreviewSummary` keeps the last non-null `useObstructionHeight("bar")` in state and the viewport height in a `useSyncExternalStore` fed by a resize listener (read on subscribe/resize only, never on render); it shows the opener when `compact || !barFits(lastBar, viewport)`. Focus carry: a shared `rememberFocus` (focus in `[data-summary-bar]` or on the opener) runs on the media change, on resize, and during the render that sees a measurement flip the fit; the effect is now keyed on the combined `swapped` flag. Carry now covers Full results and Retry too, not only the chevron. No flip-flop: the rule reads the last measured height, which survives the unmount, so one switch per measurement or resize.
- **Files:** `web/src/interview/obstruction.ts`, `obstruction.test.ts`, `web/src/app/[locale]/interview/share-preview.tsx`, `share-preview.test.tsx`, `web/e2e/interview.spec.ts` (rewrote "too tall at 320x400 with text spacing").
- **Surprises:** (1) Subscribing to the obstruction registry to detect the carry hung an existing test, so the measurement-driven carry is read in render (one `react-hooks/refs` disable). (2) The Playwright server serves `web/out`; `npm run build` is needed before e2e or it tests stale code. (3) A bar in the failure state at 375x800 measures 234px (Retry wraps), above 25% of 800, so the opener now replaces it there. This breaks the 9.11 e2e "the obstruction follows the bar plus the floating toast, and the bar alone when the toast flows" at its last line (bar absent); left unchanged, owner decision needed. (4) "bar and toast at 375x800 in ar" is flaky on HEAD too (4 of 8 fail without this change).
- **Verification:** `npm test` 887 pass, 0 fail; `npm run typecheck` clean; `npm run lint` 0 errors, 12 pre-existing warnings; playwright `-g "320|compact|too tall"` 30 passed, 0 failed (after `npm run build`).

### Review fix and final verification

- Review fix (sonnet subagent): `SharePreviewSummary` tracks the previous `view.state`; on a change it resets `lastBar` to 0 (calling `rememberFocus` first when height alone shows the opener), so the bar is tried again and re-measured. New unit test: "a new preview state tries the bar again after a tall one, and focus follows to the chevron".
- 9.11 e2e "the obstruction follows the bar plus the floating toast…": the last check now accepts the opener when the failure bar is too tall (owner decision).
- Final (parent, after `npm run build`): `npm test` 888 pass, 0 fail; typecheck clean; lint 0 errors (12 pre-existing warnings); playwright `-g "320|compact|too tall|the obstruction follows"` 32 passed. With `--repeat-each=3`, the 9.11 test above failed 3 of 3 at the toast `toHaveCount(0)` (line 2274); a build of HEAD failed it 6 of 6 under `--workers=6` too, so it is pre-existing and was deferred.


Blind Hunter ran as one sonnet subagent; no codex, gemini, hermes or qwen agent type was registered in this session, so the routing rule's last fallback applied, and the review fix also went to a sonnet subagent.

- `medium` (patched, owner decision): a stale tall `lastBar` kept the opener after a failure cleared, until a resize. It now re-checks on every preview state change.
- `low` (rejected): `innerHeight` changes with the mobile URL bar and keyboard. Chrome 108+ and iOS Safari keep `innerHeight` when the keyboard opens; the URL-bar change only matters for a bar right at the threshold, and `obstructionPx` already uses the same measure.
- `false`: render-time `rememberFocus` and `setLastBar` replay under Strict Mode. Setting state during render is React's sanctioned pattern, and `rememberFocus` is idempotent: it writes the same value on replay. On the server, `measured` is null, so `document` is never read.
- `false`: `onResize` leaves `carryFocus` stale. Every path that changes `swapped` (media change, resize, measured fit flip, state-change re-check) calls `rememberFocus` first, which overwrites the flag before the effect reads it.
- `low` (rejected): the e2e assumes the 320x800 spaced bar is at most 200px, and there is no RTL e2e of the size swap. The assertion is the intended behaviour and passes; the swap logic is locale-free and covered by unit tests.
- `false`: `barFits` with `NaN`. Heights come from `getBoundingClientRect` and the viewport from `innerHeight`, which are never `NaN`. Duplicating the arithmetic in `toastFloats` is `low` and rejected.
- `low` (rejected): no announcement when the bar becomes the opener, and the compact + tall overlap is untested. This is the same behaviour as the existing compact swap (focus is carried when it was in the bar), and `swapped` is a plain OR.
