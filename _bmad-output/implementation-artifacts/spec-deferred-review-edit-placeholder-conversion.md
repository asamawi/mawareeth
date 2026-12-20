---
title: 'Translation review tool: refuse a gettext edit that changes a placeholder conversion type'
type: 'bugfix'
created: '2026-12-20'
status: 'done'
baseline_revision: '3fa0c25266ae4677907ec8fc0e8ec0ab1c3f5a1b'
review_loop_iteration: 0
followup_review_recommended: false
context: []
warnings: []
deferred:
  - summary: >-
      An escaped `%%(x)s` in a .po edit is still read as an active `%(x)s` by `poPlaceholders` and `poConversions`, so turning a substitution into literal text passes the review tool.
    evidence: |-
      Review pass 2026-12-20 (blind-hunter, edge-case-hunter). Pre-existing in the name check (`web/src/i18n/validate.ts:333-337`); unlikely in practice and the page shows literal text rather than crashing. Rejected as low for this build; recorded so the CI validator work can pick it up.
    location: >-
      web/src/i18n/review-edit.ts:186
    severity: low
  - summary: >-
      The CI validator `validatePo` checks only missing placeholder names, not conversion types, so a hand-edited .po with `%(total)d` for `%(total)s` still passes `npm run i18n:check`.
    evidence: |-
      `web/src/i18n/validate.ts:367-368` compares `poPlaceholders` names only. Out of this spec's boundary (Never: no change to validatePo); the review tool now refuses such edits, the direct-file path does not.
    location: >-
      web/src/i18n/validate.ts:367
    severity: medium
---

<intent-contract>

## Intent

**Problem:** The local translation review tool's `checkEdit` compares only placeholder names for `.po` edits. An edit that turns `%(total)s` into `%(total)d` passes, compiles into the `.mo`, and the Django page then raises `TypeError` at render (deferred-work.md, "The translation review tool's `checkEdit` accepts a python-format edit...", source `spec-deferred-12-small-cleanups.md`).

**Approach:** For `kind === "po"`, `checkEdit` also requires that each named python-format placeholder in the edit uses the same conversion types as the English msgid, and returns a refusal reason naming the placeholder when it does not. The review server already turns any reason into an HTTP 400, so no server change is needed.

## Boundaries & Constraints

**Always:** Keep the existing name checks and their messages (`lacks {x}`, `adds {x}`) unchanged; existing tests must pass untouched. Treat `d` and `i` as the same conversion (Python formats them identically). Brace placeholders (`{name}`) carry no conversion type and stay name-only. Compare per name: the set of conversion types the edit uses for a name must equal the set the msgid uses for that name.

**Never:** No change to `messages`, `public` or `catalog` kinds. No change to `poPlaceholders` or `validatePo` in `web/src/i18n/validate.ts` (the CI validator is out of scope). No change to any `.po`, `messages.ts` or catalog text. No new dependencies.

## I/O & Edge-Case Matrix

| Scenario | English msgid | Edited text | Expected `checkEdit(..., "po")` |
|----------|---------------|-------------|--------------------------------|
| Same type | `Total: %(total)s` | `Total : %(total)s` | `null` |
| Changed type | `Total: %(total)s` | `Total : %(total)d` | string containing `%(total)` and `conversion` |
| d vs i | `%(n)d items` | `%(n)i éléments` | `null` |
| Name missing and type change elsewhere | `%(a)s %(b)s` | `%(a)d` | non-null; still names the missing `{b}` (`lacks {b}`) |
| Brace placeholder | `Ticket {number}` | `Ticket n° {number}` | `null` |
| Repeated name, one occurrence | `%(x)s and %(x)s` | `%(x)s` | `null` |
| Repeated name, extra type | `%(x)s` | `%(x)s %(x)d` | non-null, names `%(x)` |

</intent-contract>

## Code Map

- `web/src/i18n/review-edit.ts:187-207` -- `checkEdit`; the `kind === "po"` branch (lines 189-198) builds name sets with `poPlaceholders` and returns early with `null` when names match. Add the conversion-type comparison after the name check passes (name mismatches keep their current message and take precedence).
- `web/src/i18n/validate.ts:333-337` -- `poPlaceholders` regex `/%\(([A-Za-z_][A-Za-z0-9_]*)\)[sdifr]|\{([A-Za-z_][A-Za-z0-9_]*)\}/g`; read-only reference. Write a local helper in `review-edit.ts` that maps name → set of conversion characters using the same named-percent pattern (capture the conversion char).
- `web/scripts/review-ui.mjs:209-210` -- the server calls `checkEdit(english, text, kind)` and throws `HttpError(400, reason)`; read-only, shows the reason reaches the UI unchanged.
- `web/src/i18n/review-edit.test.ts:164-171, 256-259` -- existing `checkEdit` tests (node:test + `assert`); add the new cases here in the same style.

## Tasks & Acceptance

**Execution:**
- `web/src/i18n/review-edit.ts` -- in `checkEdit`'s `po` branch, after names match, compare per-name conversion sets (normalising `i` to `d`); on mismatch return `the placeholder %(<name>) uses a different conversion from the English text: <edit forms> instead of <msgid forms>` (e.g. `%(total)d instead of %(total)s`). -- stops a type change reaching the compiled `.mo`.
- `web/src/i18n/review-edit.test.ts` -- add a test `checkEdit refuses a changed gettext conversion type` covering every row of the I/O matrix. -- locks the behaviour.
- `_bmad-output/implementation-artifacts/deferred-work.md` -- remove the resolved entry (the `checkEdit` conversion-type item under the Story 12.6 / Epic 12 cleanup area) per the file's rule that completed items are removed. -- keeps the backlog current.

**Acceptance Criteria:**
- Given the review tool server, when a `po` edit changes `%(total)s` to `%(total)d`, then the save request answers 400 with the conversion reason and nothing is written (follows from `review-ui.mjs:209-210` once `checkEdit` returns a reason; covered by the unit test).
- Given any existing `checkEdit` test, when the suite runs, then it passes unchanged.

## Spec Change Log

## Review Triage Log

### 2026-12-20 — Review pass
- verdicts: 22 findings — high 0, medium 3, low 16, false 3, maybe-false 0
- findings:
  - `medium` `patch` blind: `%(total)s` → `{total}` passes because a name missing from the edit's conversion map is skipped — fixed: `conversionMismatch` iterates the union of names and treats a missing set as empty (`none` in the message).
  - `medium` `patch` blind: `{total}` → `%(total)d` passes because only English names are iterated — same fix (union of names).
  - `low` `patch` blind: flags/width/precision (`%(x)04d`) not collected — fixed: regex accepts `[#0 +-]*\d*(\.\d+)?`.
  - `low` `reject` blind: escaped `%%(x)s` counted as active — pre-existing in `poPlaceholders`, unlikely, fix adds a branch; recorded in `deferred`.
  - `low` `reject` blind: message shows `%(x)d` when the translator typed `%(x)i` — cosmetic; the message still names the placeholder and the expected form.
  - `low` `patch` blind: no test swaps conversions between two names — added `%(a)s %(b)d` → `%(a)d %(b)s` refused and reorder accepted.
  - `low` `patch` blind: refusal assertion does not check form order — asserts `%(total)d instead of %(total)s`.
  - `medium` `patch` edge: `{total}` replaces `%(total)s` — same root cause as row 1; fixed there.
  - `low` `patch` edge: brace → percent conversion introduced — same root cause as row 2; fixed there.
  - `low` `patch` edge: flags/precision — same as row 3.
  - `low` `patch` edge: unrecognised letters such as `%(x)x` — regex now covers `diouxXeEfFgGcrsa`, `i`/`u` normalised to `d`.
  - `low` `reject` edge: escaped `%%` — same as row 4.
  - `low` `reject` edge: `i` shown as `d` — same as row 5.
  - `false` `reject` edge (claim): "protection does not cover all named substitutions" — after the union/regex patch every `%(name)<flags><conv>` form is collected; the remaining `%%` case is row 4.
  - `false` `reject` edge (claim): AC says the unit test covers the HTTP 400 — the AC states it follows from `review-ui.mjs:209-210`; a server test now covers it anyway (row 16).
  - `low` `patch` verification-gap: no server test sends a po conversion change — added to `web/src/i18n/review-ui.test.ts`: 400, `/conversion/`, fr django.po and copy-review.json byte-identical.
  - `low` `patch` verification-gap: per-name vs global equality untested — row 6's assertions.
  - `low` `patch` verification-gap: subset/reorder untested — added `%(x)s %(x)d` → `%(x)s` refused, → `%(x)d %(x)s` accepted.
  - `low` `patch` verification-gap: diagnostic order unasserted — row 7.
  - `low` `patch` verification-gap (other): brace/percent names share the name check while the conversion check skipped absent sets — rows 1-2.
  - `low` `reject` verification-gap (other): formatted and escaped percent boundaries — formatted fixed (row 3); escaped is row 4.
  - `false` `reject` intent-alignment: the bare intent "deffered items" has several readings; the run resolved one open backlog item, the established pattern for deferred-work builds (`spec-deferred-*`). Descriptive only, no bad outcome. Cross-story-contract: "No contract shape changed".
- patches applied by the `codex` agent (owner routing: review fixes over at most 3 files); the step-03 sonnet implementer was not re-engaged.

## Verification

**Commands:**
- `cd web && npm test` -- expected: all tests pass, including the new `checkEdit` conversion test.
- `cd web && npm run typecheck` -- expected: no type errors.
- `cd web && npx eslint src/i18n/review-edit.ts src/i18n/review-edit.test.ts` -- expected: no errors.

## Auto Run Result

Status: done

**Change:** The local translation review tool's `checkEdit` now refuses a `.po` edit whose named python-format placeholders use different conversion types from the English msgid (per name; `i`/`u` count as `d`; flags, width and precision are recognised; a name used only as `{name}` on one side counts as no conversion). The review server already answers such a refusal with 400 and writes nothing.

**Files changed:**
- `web/src/i18n/review-edit.ts` -- `poConversions` and `conversionMismatch`; `checkEdit`'s po branch calls it after the unchanged name check.
- `web/src/i18n/review-edit.test.ts` -- new test covering every I/O matrix row plus swap, subset, reorder, brace and formatted cases.
- `web/src/i18n/review-ui.test.ts` -- server round-trip: a French conversion change answers 400 and leaves django.po and copy-review.json byte-identical.
- `_bmad-output/implementation-artifacts/deferred-work.md` -- removed the resolved entry.

**Review:** 22 findings; 14 rows patched (entries: 1 medium group, the rest low), 0 high. Rejected: escaped `%%` (low, pre-existing, deferred), `i` shown as `d` (low, cosmetic), two false claims, intent-alignment and contract layers with no defect. Deferred to frontmatter: escaped `%%` handling and the CI `validatePo` not checking conversion types.

**Follow-up review recommended:** false (patched: high 0, medium entries 1, low the rest).

**Verification:** `cd web && npm test` 1147 pass, 0 fail (after patches); `npm run typecheck` clean; eslint on the three touched files clean.

**Fallbacks:** none; review layers ran as one combined codex call. The harness launched the sonnet implementer and the codex agents asynchronously; the parent waited for each before continuing.

**Residual risk:** `npm run i18n:check` (`validatePo`) still accepts a conversion change made by editing a .po file directly (deferred, medium).
