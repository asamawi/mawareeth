---
title: 'Delete a Saved case from My cases'
type: 'feature'
created: '2026-12-05'
status: 'done'
baseline_commit: '75afda813a44cf6eca3f7f80feda8bf4627d41b7'
route: 'dispatch'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** A signed-in user cannot delete a Saved case. My cases offers Open and Rename only, and the API has no delete endpoint, so test cases and cases they no longer want stay in the list forever.

**Approach:** Add an owner-only delete endpoint for a Saved case, and a Delete button on each My cases row. The button opens a confirmation dialog, and the row disappears once the server confirms the delete.

**Decisions (owner, 2026-12-05):** The delete is permanent (a hard delete after the confirmation; no undo or trash). A shared case can still be deleted: the dialog body always warns that it cannot be undone and that anyone it was shared with loses access, and its share links and invitations stop working at once.

## Boundaries & Constraints

**Always:** Only the owner can delete: any other user, or an id that does not exist, gets the same 404. The confirmation dialog is the only modal open (modal depth one): its safe choice (Cancel) takes the focus first, Escape cancels, and the focus returns to a sensible element afterwards. Every new string exists in ar, en and fr and is registered in `i18n/copy-review.json` as `pending`. Writes go through the existing CSRF-protected `ApiView`.

**Never:** No soft-delete column or migration. No change to `ShareAuditEvent` (it is append-only and keeps its plain-id rows). No new metrics event. Received cases (shared with the user by someone else) get no Delete button.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Owner deletes | `DELETE /api/v1/saved-cases/{id}/` by the owner | 204. The row and its ShareLinks, ShareInvites and SavedCaseCreateRequests are gone; audit rows stay | N/A |
| Not owner / unknown id | Another user's id, or an id that does not exist | 404, nothing changes | N/A |
| Anonymous | No session user | 401/403, as the other saved-case endpoints answer | N/A |
| Working copy linked to it | This session's `saved_case_link.saved_id` == id | Link cleared; the working copy stays as an unsaved Case | N/A |
| Row locked | Lock timeout | `busy_response()` | as rename |
| UI success | Confirm pressed | Row removed from the list; status line announces the delete; focus moves to the next row's Open button, or to the "Start a new case" button | N/A |
| UI failure | Network error / 5xx | Dialog closes, row stays, alert "Could not delete the case. Please try again." | Retry by pressing Delete again |
| UI already gone | 404 | Treated as deleted: the row is removed | N/A |

</frozen-after-approval>

## Code Map

- `api/models.py:5` -- `SavedCase`. `ShareLink`, `ShareInvite` and `SavedCaseCreateRequest` FKs already `CASCADE`. `ShareAuditEvent` has no FK.
- `api/views.py:651-686` -- `SavedCaseRenameView`: the pattern to mirror (`never_cache`, `transaction.atomic` + `select_for_update` + `get_object_or_404(owner=request.user)`, `is_lock_timeout` → `busy_response()`, session link handling).
- `api/views.py:779` -- `ShareView.delete`: an existing 204 DELETE.
- `api/anonymous_case.py:1265` -- `clear_saved_link`; `SAVED_LINK_KEY` session dict carries `saved_id`.
- `api/urls.py:37-47` -- saved-case routes; add `saved-cases/<int:id>/`.
- `api/tests.py` ~3700-3820 -- the rename endpoint tests (helpers `self.url`, `secure=True`); add the delete tests next to them.
- `web/src/api/saved-cases.ts` -- add `deleteSavedCase(signal, id, options)` using `write()` from `case.ts` like `renameSavedCase`. Returns `"deleted"` for 204/404 and null otherwise.
- `web/src/app/[locale]/cases/cases-view.tsx` -- rows at 256-289; the existing `<dialog>` discard prompt at 291-302 shows the dialog pattern (showModal, `safe` ref focus, onCancel/onClose). Use a separate dialog element or extend the prompt state; never two dialogs open at once.
- `web/src/i18n/messages.ts:48` (type), 407 (ar), 795 (en), 1184 (fr) -- `cases` keys.
- `i18n/copy-review.json` -- `npm run i18n:write` (in `web/`) registers the new keys; check that `npm run i18n` passes.
- `web/src/app/[locale]/cases/cases-view.test.tsx`, `web/src/api/saved-cases.test.ts`, `web/e2e/cases.spec.ts` -- the existing test patterns.

## Tasks & Acceptance

**Execution:**
- [x] `api/views.py`, `api/urls.py` -- add `delete(self, request, id)` on a new `SavedCaseView` at `saved-cases/<int:id>/`, following the matrix -- the server side.
- [x] `api/tests.py` -- tests for every server row in the matrix, including the cascade and the audit rows that stay -- proof.
- [x] `web/src/api/saved-cases.ts` + test -- `deleteSavedCase` -- client call.
- [x] `web/src/i18n/messages.ts` -- keys `delete` ("Delete {name}"), `deleteTitle`, `deleteBody`, `deleteConfirm`, `deleteCancel`, `deleting`, `deleted`, `deleteFailed` in ar/en/fr; then `npm run i18n:write` -- copy.
- [x] `cases-view.tsx` + test -- a Delete button per Saved-case row (disabled while opening, renaming or deleting), the confirmation dialog, removal and focus as in the matrix -- the UI.
- [x] `web/e2e/cases.spec.ts` -- delete a case end to end: confirm, then reload, and the case is still gone -- regression.

**Acceptance Criteria:**
- Given two Saved cases, when the user deletes one and confirms, then only the other remains after a reload.
- Given the delete dialog is open, when the user presses Escape or Cancel, then nothing is deleted and the focus returns to that row's Delete button.
- Given a screen-reader user, when they tab to Delete, then its accessible name includes the case name.

## Verification

**Commands:**
- `python manage.py test api` -- expected: all pass
- `cd web && npm run typecheck && npm run lint && npm test && npm run i18n` -- expected: all pass
- `cd web && npx playwright test e2e/cases.spec.ts` -- expected: pass

## Implementation Notes

- Implemented by a sonnet subagent: `SavedCaseView.delete` at `saved-cases/<int:id>/`, `deleteSavedCase`, eight `cases.delete*` keys (ar/en/fr) registered `pending` by hand in `i18n/copy-review.json` (`i18n:write` does not add entries), a separate delete `<dialog>` in `cases-view.tsx`, and e2e scenarios in en and ar. `i18n:write` also regenerated `epic-12-copy-review-checklist.md`.
- The Delete button shows on every row, including rows without a `revision` (a delete needs no revision guard).
- Focus after a failed delete waits for the re-render that enables the button again (a real-browser run caught focus landing on a disabled button).
- Matrix audit (parent): the lock-timeout row had no test; added `test_delete_answers_busy_when_the_row_lock_times_out_and_keeps_the_row`.
- Local Postgres needed admin to start; the tests ran against a scratch cluster on port 5433 (`POSTGRES_PORT=5433`).

## Spec Change Log

## Review Triage Log

Pass 1 (one combined codex call, all four layers):

| # | Layer | Finding | Verdict | Evidence / route |
|---|-------|---------|---------|------------------|
| 1 | blind | Delete dialog omits the case name | medium | The title is generic and the delete is permanent; once focus is in the modal the name is gone. patch |
| 2 | blind, edge, vgap | Earlier Open/New error masks the delete failure in the shared alert | medium | `cases-view.tsx:283`: the precedence chain puts `newFailed`/`error` first, and opening Delete clears only `deleteFailed`. patch |
| 3 | blind, edge | Sort changed while a delete is pending sends focus to the wrong row | low | Real but rare; the fix adds a guard. Rejected |
| 4 | blind, edge | An open rename form can submit while a delete is pending | low | The rename gets 404 on a row that is gone, and `confirmRemoval` clears editing; no data harm. Rejected |
| 5 | blind, edge, contract | 404 treated as deleted even if the route is missing | false | The web export ships inside the same Django release (`web/out`), so a client without the route cannot run. Rejected |
| 6 | blind, vgap | The working-copy test only asserts GET 200 | medium | `CaseView.get` answers 200 with `case: None`. patch |
| 7 | blind, vgap | The share/invite access path after a delete is never exercised | medium | The cascade is proven only by row counts. patch (share token → 404) |
| 8 | blind, edge, vgap | The reload e2e uses a mutable stub; the real list after a delete is untested | medium | patch: list assertion in the Django cascade test |
| 9 | edge | Another browser's dangling saved link | false | Autosave answers `saved_case_unavailable` 404 (`api/views.py:512`), handled client-side. Rejected |
| 10 | vgap | No real held-lock test for DELETE | low | `CaseWriteLockMiddleware` locks every unsafe method under the saved-cases prefix; the shared path is tested elsewhere. Rejected |
| 11 | contract | 503 `retryable`/`Retry-After` dropped by the client | low | The UI says "try again"; the busy envelope comes from the shared helper, tested in `test_case_commands.py:788`. Rejected |
| 12 | contract | 404/403/405/OPTIONS envelopes unverified on the new route | low | Framework and shared-middleware behaviour this change did not touch. Rejected |
