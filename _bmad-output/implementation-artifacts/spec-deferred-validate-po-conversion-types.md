---
title: 'i18n check: refuse a .po msgstr that changes a placeholder conversion type, and ignore escaped %%'
type: 'bugfix'
created: '2026-12-22'
status: 'done'
baseline_revision: 'a1494ea806253af6fd1e8108296f5b9015fcaaf8'
review_loop_iteration: 0
followup_review_recommended: false
context: []
warnings: []
deferred:
  - summary: >-
      validatePo accepts a msgstr that replaces a python-format placeholder such as %(total)s with the brace form {total}, because poPlaceholders counts both forms as the same name and the conversion check compares only names that carry a conversion in both texts.
    evidence: |-
      Review pass 2026-12-22 (blind-hunter, edge-case-hunter, verification-gap). Pre-existing in the name check, and outside this spec's boundary (only names converted in both texts are compared). The page shows the literal "{total}" instead of the value. checkEdit already refuses it through conversionMismatch; the direct-file path does not.
    location: >-
      web/src/i18n/validate.ts:399
    severity: medium
  - summary: >-
      validatePo accepts a msgstr that adds a named placeholder the msgid does not have, such as %(unknown)d, which makes Django raise KeyError at render.
    evidence: |-
      Review pass 2026-12-22 (blind-hunter, edge-case-hunter). Pre-existing: validatePo has never checked extra names, and the spec put added names out of scope. A fix must allow the plural case where msgstr[0] uses a name from msgid_plural (the count) that the singular msgid lacks.
    location: >-
      web/src/i18n/validate.ts:393
    severity: medium
---

<intent-contract>

## Intent

**Problem:** The CI validator `validatePo` (`npm run i18n`) checks only that a msgstr keeps the msgid's placeholder names. A hand-edited `.po` that turns `%(total)s` into `%(total)d` passes, compiles into the `.mo`, and the Django page raises `TypeError` at render. Separately, `poPlaceholders` (and the review tool's `poConversions`) read an escaped `%%(x)s`, which is literal text, as a live `%(x)s` placeholder (deferred-work.md, source `spec-deferred-review-edit-placeholder-conversion.md`).

**Approach:** Move the conversion parser from `review-edit.ts` into `validate.ts` as an export, make it and `poPlaceholders` skip `%%` escapes, and have `validatePo` report a msgstr form whose conversion types for a named placeholder differ from those its source uses. `checkEdit` keeps its behaviour by importing the moved parser.

## Boundaries & Constraints

**Always:** Keep every existing `validatePo` and `checkEdit` error message and check unchanged; existing tests pass untouched. Compare each msgstr form with the same source the existing missing-placeholder check uses: form 0 (or a non-plural entry) against `msgid`, forms above 0 against `msgid_plural`. Compare per name, as sets of conversion types, with `i` and `u` counted as `d` and flags, width and precision ignored (the parser `review-edit.ts` already has). Check only names that carry a conversion in both the msgstr form and its source. A name missing from the msgstr is already reported by the missing check, and a name the msgstr adds is out of scope. `%%` is a literal percent sign: in a run such as `%%%(x)s` the last `%(x)s` is live, and in `%%(x)s` nothing is live. Brace placeholders (`{name}`) stay name-only. The new error line follows the existing format: `<file>: <code>: msgid <where>: placeholder %(<name>) uses <forms in msgstr> instead of <forms in source> of the msgid`, where forms are rendered as `%(name)t` joined by `, `, sorted.

**Never:** No change to any `.po`, `.mo`, `messages.ts`, `public-pages.ts` or term catalog text. No change to the `messages`, `public` or `catalog` checks. No new dependencies. No handling of `{{name}}` brace escapes.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Same conversion | msgid `%(total)s due`, msgstr `مستحق %(total)s` | No error | — |
| Changed conversion | msgid `%(total)s due`, msgstr `%(total)d dû` | One error naming `%(total)d` and `%(total)s` | Reported in the error list; the CLI exits non-zero |
| Integer aliases and flags | msgid `%(n)d`, msgstr `%(n)i` or `%(n)03d` | No error | — |
| Plural forms | msgid `%(count)d file`, msgid_plural `%(count)d files`, msgstr[1] `%(count)s fichiers` | Error for `form 1` | Reported |
| Singular without the name | msgid `One file`, msgid_plural `%(count)d files`, Arabic msgstr[0] `%(count)d ملفات` | No conversion error (name not in msgid) | — |
| Escaped placeholder in msgid | msgid `100%%(x)s`, msgstr `100%%` | No missing-placeholder error | — |
| Escaped in msgstr only | msgid `%(x)s`, msgstr `%%(x)s` | Missing-placeholder error for `{x}` (existing message) | Reported |
| Review tool, escaped | `checkEdit("%(x)s", "%%(x)s", "po")` | Refused: lacks `{x}` | Reason returned |

</intent-contract>

## Code Map

- `web/src/i18n/validate.ts:343-347` -- `poPlaceholders`: regex `/%\((name)\)[sdifr]|\{(name)\}/g`. Make it skip `%%`, for example by adding a `%%` alternative to the regex and ignoring those matches (left-to-right matching then handles runs of `%`).
- `web/src/i18n/validate.ts:352-389` -- `validatePo`: the per-form loop at 369-382 computes `source` and the missing check. Add the conversion comparison there, after the missing check.
- `web/src/i18n/review-edit.ts:185-208` -- private `poConversions` and `conversionMismatch`. Move `poConversions` to `validate.ts` as an export, with the same `%%` skip, and import it here. `conversionMismatch` and `checkEdit` stay in `review-edit.ts` with unchanged messages.
- `web/src/i18n/validate.test.ts:196-216` -- existing po-check tests and the `po()` and `registry()` helpers to reuse.
- `web/src/i18n/review-edit.test.ts:256-268` -- existing `checkEdit` conversion tests. They must pass unchanged.
- `web/scripts/i18n.mjs` -- the CLI behind `npm run i18n`, which calls `validatePo` on the real `locale/*/LC_MESSAGES/django.po` files. Read only.

## Tasks & Acceptance

**Execution:**
- `web/src/i18n/validate.ts` -- export `poConversions` (moved), make it and `poPlaceholders` skip `%%` escapes, add the per-form conversion check to `validatePo` -- closes the direct-file gap.
- `web/src/i18n/review-edit.ts` -- delete the local `poConversions` and import it from `./validate.ts` -- one parser for both paths.
- `web/src/i18n/validate.test.ts` -- add tests for the validatePo rows of the I/O matrix, asserting the exact new error line for the changed-conversion and plural cases.
- `web/src/i18n/review-edit.test.ts` -- add the escaped-placeholder `checkEdit` row.
- `_bmad-output/implementation-artifacts/deferred-work.md` -- remove the entry at lines 734-736 (`validatePo` conversion types and escaped `%%`), since this change resolves it.

**Acceptance Criteria:**
- Given the real catalogs in `locale/`, when `npm run i18n` runs, then it passes, so no published catalog is flagged by the new check.
- Given a published Locale's `.po` with a msgstr that uses `%(total)d` where the msgid uses `%(total)s`, when `validatePo` runs, then the error list contains the new line naming the file, Locale, msgid and both forms.

## Verification

**Commands:**
- `cd web && node --import ./src/test/loader.mjs --test src/i18n/validate.test.ts src/i18n/review-edit.test.ts src/i18n/pipeline.test.ts` -- expected: all pass
- `cd web && npm run i18n` -- expected: exit 0
- `cd web && npx tsc --noEmit -p .` -- expected: no errors
- `cd web && npx eslint src/i18n` -- expected: no errors

## Spec Change Log

## Review Triage Log

### 2026-12-22 — Review pass
- layers: blind-hunter, edge-case-hunter, verification-gap, intent-alignment and cross-story-contract, run as one combined read-only codex call (Codex tier: standard). Cross-story-contract reported "No contract shape changed".
- verdicts: 17 findings — high 0, medium 8, low 8, false 1, maybe-false 0 (patched 7, deferred 6 rows in 2 root causes, rejected 4)
- findings:
  - `medium` `defer` (blind-hunter) A msgstr that swaps `%(total)s` for `{total}` passes the conversion check. Pre-existing name-check behaviour, outside the spec's boundary; added to frontmatter `deferred` and to deferred-work.md.
  - `medium` `defer` (blind-hunter) An extra `%(unknown)d` in a msgstr passes and makes Django raise KeyError. Pre-existing (extra names were never checked); deferred with the plural caveat.
  - `low` `reject` (blind-hunter) An unsupported conversion such as `%(x)q` is silently ignored. Unlikely in hand-translated catalogs, and the fix adds a new malformed-format check (a new branch and message), not a direct correction.
  - `low` `patch` (blind-hunter) The two parsers repeat the conversion grammar and can drift apart. Fixed: one `PO_CONVERSION` pattern source builds both regexes.
  - `medium` `patch` (blind-hunter) The validator tests lacked a two-name swap, a dropped use of a repeated name, and the `u` alias. Fixed: tests added (same root cause as the verification-gap rows).
  - `low` `patch` (blind-hunter) The escape test compared identical strings, so it could not show an escaped conversion is ignored next to a live one. Fixed: `%(x)s` against `%(x)s %%(x)d` is asserted in both paths.
  - `medium` `defer` (edge-case-hunter) Brace substitution, same as the first row. Grouped with it.
  - `medium` `defer` (edge-case-hunter) Extra named placeholder, same as the second row. Grouped with it.
  - `low` `reject` (edge-case-hunter) Malformed `%(x)q`, same as the third row and rejected on the same reason.
  - `low` `patch` (edge-case-hunter) The Python length modifier (`%(x)ld`) was not recognised. Fixed: optional `[hlL]?` in the shared pattern, with a test.
  - `low` `reject` (edge-case-hunter) Mapping keys with hyphens (`%(invoice-total)s`) are not recognised. No catalog or Django code uses such keys, and widening the key grammar touches every placeholder path, not a direct correction.
  - `medium` `defer` (edge-case-hunter, claim) The claim "conversion sets differ" misses a percent-to-brace change. Same root cause as the first row; deferred with it.
  - `low` `patch` (verification-gap) An escaped conversion beside a live one of the same name was untested. Fixed with the tests above.
  - `medium` `patch` (verification-gap) Per-name comparison in validatePo was not tested independently (swap and repeated name). Fixed: both cases asserted with exact error lines.
  - `low` `patch` (verification-gap) The `u` to `d` normalisation was untested. Fixed: `%(n)u` against `%(n)d` asserted in both paths.
  - `medium` `defer` (verification-gap, other) Brace substitution passes validatePo but checkEdit refuses it. Same root cause as the first row.
  - `false` `reject` (intent-alignment) The tests exercise validatePo and checkEdit, not Django rendering. The deferred entry's surface is the CI check (`npm run i18n`, which `.github/workflows/django.yml` runs), and the tests and the `npm run i18n` run exercise that surface. The only remaining reference to the wrong command name was in the removed entry.

## Auto Run Result

Status: done

**Summary:** The CI i18n check (`npm run i18n`, `validatePo`) now reports a .po msgstr whose named placeholder uses different conversion types from its msgid. Each form is compared with its own source, per name; `i` and `u` count as `d`, and flags, width, precision and the `h`, `l` and `L` length modifiers are ignored. The parser was moved from the review tool into `validate.ts`, so both paths share one grammar. Both parsers now treat `%%` as a literal percent sign. Because `poPlaceholders` uses the full conversion grammar, `%(n)03d` and `%(x)x` count as placeholders, where before they read as missing.

**Files changed:**
- `web/src/i18n/validate.ts` -- shared `PO_CONVERSION` grammar, exported `poConversions`, `%%` skip in both parsers, per-form conversion check in `validatePo`.
- `web/src/i18n/review-edit.ts` -- imports `poConversions` instead of a local copy; `checkEdit` behaviour unchanged.
- `web/src/i18n/validate.test.ts` -- matrix rows plus swap, repeated-name, `u`, `ld` and mixed-escape cases with exact error lines.
- `web/src/i18n/review-edit.test.ts` -- escaped `%%`, mixed escape and `u` alias cases for `checkEdit`.
- `_bmad-output/implementation-artifacts/deferred-work.md` -- the resolved entry was replaced by the two narrower findings deferred in review.

**Review findings:** 17 in all. 7 were patched, at medium 2 and low 5 (tests, the shared grammar and the length modifier). 2 root causes (6 rows) were deferred: brace substitution and extra names, both medium. Rejected: malformed conversions and hyphenated keys (low: unlikely, and not a direct fix) and one false intent-alignment row (it was descriptive).

**Follow-up review recommended:** false. No high was patched, and no named risk remains unverified. Patched counts by verdict: high 0, medium 2, low 5. The two medium rows are test gaps with one root cause.

**Routing:** the implementation was done by a sonnet subagent. All five review layers ran as one codex call, and the 3-file review-fix patch went to codex at the light tier. The subagent saved `validate.ts` and `validate.test.ts` with CRLF line endings; they were restored to LF before review. No fallback agent was needed.

**Verification:** `node --import ./src/test/loader.mjs --test src/i18n/validate.test.ts src/i18n/review-edit.test.ts src/i18n/pipeline.test.ts src/i18n/review-ui.test.ts` gave 72 pass and 0 fail. `npm run i18n` exited 0, so no published catalog trips the new check. `npx tsc --noEmit -p .` exited 0, and so did `npx eslint src/i18n`.

**Residual risks:** the two deferred direct-file gaps (brace substitution and extra names). A .po committed with an `l`-modified or flagged placeholder that was earlier read as missing now passes the name check, which is correct Python behaviour.
