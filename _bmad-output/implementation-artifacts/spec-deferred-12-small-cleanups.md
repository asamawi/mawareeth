---
title: 'Epic 12 deferred small cleanups: retire the webste msgids, browser-test the review UI, translate the Daily counts strings'
type: 'chore'
created: '2026-12-02'
status: 'done'
baseline_commit: '9802e0a7a6c6a703b2902211de172fd25c241218'
route: 'dispatch'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Three small Epic 12 leftovers in `deferred-work.md`. (1) Story 12.1: five dead "webste" msgids from the retired Django privacy page are still in `locale/{ar,en,fr}/LC_MESSAGES/django.po`. (2) Story 12.2: the browser JavaScript of the local translation review page (`web/scripts/review-ui.html`) has no automated test. (3) Story 12.5: the two Daily counts admin strings are English only.

**Approach:** Delete the five msgids, recompile the `.mo` files, and mark their copy-review entries obsolete. Add a Playwright spec that drives the review page against a temporary copy of the repo. Wrap the two admin strings in Django translation tags, with AI-drafted ar and fr entries that are tracked as pending review.

## Boundaries & Constraints

**Always:** Recompile with `python manage.py compile_catalog`; the existing `.mo` staleness test in `calc/tests.py` (~1388-1420) must pass. Every other `.po` entry stays byte-identical. Register new ar/fr msgstrs in `i18n/copy-review.json` as owner and native `pending` (AI drafts), with a backlog reference to this spec's deferred-work entry, then regenerate with `npm run i18n:write`. The review-UI test must never write to the real repository: it runs `startReviewServer` on a temp copy with a no-op `compile` command, exactly as `web/src/i18n/review-ui.test.ts` does. It must run in the existing `chromium` project of `npm run test:e2e`, which CI already runs.

**Never:** Run `makemessages` or otherwise regenerate or reorder the catalogs. Touch other dead `privacy.html`/`terms.html` msgids (their references are stale, and proving them unused is a separate clean-up). Change review-UI behaviour or its server. Mark any copy as reviewed. Change the admin page's markup or class names.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Catalog | `git grep -n -i webste -- locale i18n` | No msgid or msgstr hits; the 5 copy-review entries read `status: obsolete` with evidence | N/A |
| Admin, English | Daily counts list, empty and non-empty | Same text as today ("No recorded events for this selection." / "Total events in this selection: N") | N/A |
| Admin, Arabic/French | Same pages under `/ar/admin/…` and `/fr/admin/…` | The translated strings, with N inserted | N/A |
| Review page loads | Open the served page | Entry count shows and is greater than 0; the list renders entries | N/A |
| Arabic RTL | An Arabic textarea | `dir="rtl"`, `lang="ar"` | N/A |
| Search | Type a known key fragment into `#fSearch` | The list narrows to matching entries; the count drops | N/A |
| Edit, save, revert | Change a French text and save, then restore the original and save | The temp-copy source file changes, then returns to its original bytes; the page shows no error | N/A |
| Owner outcome | Pick an owner outcome and press "Record owner outcome" | The temp-copy `i18n/copy-review.json` records it for that key and locale | N/A |

</frozen-after-approval>

## Code Map

- `locale/{ar,en,fr}/LC_MESSAGES/django.po` -- the five "webste" entries (`git grep -n -i webste -- locale`): delete each whole entry (comment, msgid, msgstr), and nothing else.
- `calc/management/commands/compile_catalog.py` -- the `.mo` compiler to run afterwards (`.venv/Scripts/python manage.py compile_catalog`).
- `i18n/copy-review.json` ~3044+ -- the five `po:…webste` entries. Convert each to the obsolete shape used by `po:Rounding` (~3191): `key`, `status: "obsolete"`, `backlog`, `evidence`. `validateCopyReview` (`web/src/i18n/validate.ts:573`, obsolete rule at ~608) fails if a key is still present.
- `metrics/templates/admin/metrics/dailycount/change_list.html` -- add `{% load i18n %}`, `{% translate %}` for the empty text, and `{% blocktranslate with total=metrics_total %}…{{ total }}{% endblocktranslate %}` for the total. Add the two msgids with ar/fr/en msgstrs to the three `.po` files (append at the end, en msgstr = msgid). `metrics/tests.py:268-345` asserts the English text; keep it passing and add ar/fr assertions.
- `web/scripts/review-ui.mjs:31` -- `startReviewServer({ root, port, compile, token })` returns `{ port, token, close }`; the page embeds the token. Page controls: `scripts/review-ui.html` (`#count`, `#fSearch`, `#fLocale`, `#list`, `#status`; textareas with `lang`/`dir`; a "Record owner outcome" button next to a select with `aria-label="Owner outcome for <key> <locale>"`).
- `web/src/i18n/review-ui.test.ts:46-56` -- the temp-root setup to reuse (copy `web/src`, `web/scripts`, `package.json`, junction `node_modules`, copy `i18n`, `contracts`, `locale`, create `_bmad-output/implementation-artifacts`).
- `web/playwright.config.ts` -- `testDir: "e2e"`. The new `e2e/review-ui.spec.ts` lands in the `chromium` project and navigates by absolute URL to the review server. If Playwright cannot import `review-ui.mjs` (it imports `.ts` modules), spawn a small launcher with `node --import ./src/test/loader.mjs` that starts the server on the temp root and prints `{port, token}`.

## Tasks & Acceptance

**Execution:**
- [x] `locale/*/LC_MESSAGES/django.po` + `.mo` -- delete the five webste entries per language, then recompile.
- [x] `metrics/templates/admin/metrics/dailycount/change_list.html` + `locale/*/django.po` + `.mo` -- translate the two strings; AI-drafted ar and fr.
- [x] `i18n/copy-review.json` + `npm run i18n:write` output -- webste entries become obsolete; the two new msgids are added as pending, with consumer "Daily counts admin list (owner only)".
- [x] `metrics/tests.py` -- ar and fr assertions for both strings.
- [x] `web/e2e/review-ui.spec.ts` -- one test per review-page matrix row; temp root created in `beforeAll`, removed in `afterAll`.
- [x] `_bmad-output/implementation-artifacts/deferred-work.md` -- add a resolution line naming this spec under the 12.1 webste entry, the 12.2 review-UI entry, the 12.5 admin-strings entry, and the bundle entry dated 2026-12-02.

**Acceptance Criteria:**
- Given the review UI spec, when it runs, then the real repo's `i18n/` and `locale/` files are unchanged (`git status` clean for them afterwards).

## Implementation Notes

- Implemented by a Sonnet subagent. The spec said five "webste" msgids; each `.po` actually had four (privacy.html lines 34, 35, 36 and 38), and `i18n/copy-review.json` had four entries. All four were removed and marked obsolete.
- `metrics/tests.py`: the existing English assertions passed before only because the template was untranslated. The default locale is Arabic, so `reverse()` gave `/ar/` URLs; `cls.url` is now reversed under `translation.override('en')`.
- Playwright cannot import the `.ts` modules that `review-ui.mjs` imports, so `web/e2e/review-ui-server.mjs` is spawned with `src/test/loader.mjs` on the temp root.
- Parent verification (2026-12-02): `npm run i18n` exit 0; `npm test` 950/950; `npx playwright test e2e/review-ui.spec.ts --project=chromium` 5/5. md5 of `i18n/copy-review.json`, `web/src/i18n/messages.ts` and `locale/*/LC_MESSAGES/*` was identical before and after an e2e run.

## Review Triage Log

Pass 1 (combined Codex call: blind-hunter, edge-case-hunter, verification-gap, cross-story-contract).

| # | Layer | Finding | Verdict | Evidence / route |
|---|-------|---------|---------|------------------|
| 1 | edge, vgap | The owner-index admin test depends on the active language | medium | Run alone, `test_owner_index_links_to_daily_counts` fails (`/en/admin/metrics/dailycount/` not found): `cls.url` is pinned to en but `reverse('admin:index')` is not. Patch. |
| 2 | edge | The e2e launcher with no root argument serves the real repo | low | `startReviewServer({root: undefined})` falls back to `repoRoot`. The fix is a one-line guard. Patch. |
| 3 | blind, vgap | The owner-outcome e2e accepts a failing status and does not check the badge; `.nth(1)` picks the button by position | low | `toContainText("npm run i18n")` also matches "npm run i18n reported problems". Patch: assert "npm run i18n: ok", no `.bad`, the badge, and a row-scoped button. |
| 4 | blind, vgap | The search e2e covers key search only | low | The matcher also searches leaf text (`review-ui.html:149`). Patch: add a French-text query. |
| 5 | vgap | The `.mo` parity test does not catch extra (retired) keys | low | The gap predates this change. `compile_catalog` builds `.mo` only from current `.po` entries, and polib finds 0 "webste" msgids in all three `.mo`. Rejected. |
| 6 | edge, vgap | The review tool accepts `%(total)d` for `%(total)s`, so a bad edit would make the admin page raise TypeError | medium (unverified scope) | Predates this change: `checkEdit` (`web/src/i18n/review-edit.ts:186`) does not compare placeholder conversion types for any python-format msgid. Deferred. |
| 7 | blind, edge | e2e port not validated; teardown kills then waits 300 ms; restoration compares strings, not bytes | low | Test-harness robustness. A bad port fails loudly at `goto`; `rmSync` retries 5 times; a string compare after a utf8 decode catches any change a reviewer would see. Rejected. |
| 8 | edge | The spec says five webste entries; there were four | low | Records only; the Implementation Notes already state four. The fix edits this spec. Rejected. |
| 9 | contract | No contract shape changed | false | No JSON or contract change. |

Patches 1–4 applied. Codex failed to start its Windows sandbox for edits, and Gemini was skipped (no auth, unchanged since an hour earlier), so Hermes applied them; the parent checked every line. Afterwards: the owner-index test passes alone, `metrics` 53/53, review-ui e2e 5/5, the real files' md5 is unchanged, and the launcher exits 2 without a root.

## Verification

**Commands:**
- `.venv/Scripts/python manage.py test metrics calc.tests --noinput --exclude-tag slow` -- expected: pass (including the `.mo` staleness test)
- `cd web && npm run i18n` -- expected: exit 0
- `cd web && npm test` -- expected: pass
- `cd web && npx playwright test e2e/review-ui.spec.ts` -- expected: pass
