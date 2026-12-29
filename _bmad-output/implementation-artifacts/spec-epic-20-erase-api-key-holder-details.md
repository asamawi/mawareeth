---
title: "Epic 20 follow-up (not a numbered story): erase an API key holder's details on request"
type: 'feature'
created: '2026-12-27'
status: 'done'
baseline_revision: '9da4e903fbeb623d2982ed08c8002c7332b945ed'
review_loop_iteration: 0
followup_review_recommended: true
context: ['{project-root}/AGENTS.md']
warnings: ['oversized']
deferred: []
---

<intent-contract>

## Intent

**Problem:** An API key row is never deleted, so its name and contact reference (often an email address) stay for ever, also in the Django admin log. The deletion-on-request procedure covers Tickets only (Story 20.6, `deferred`).

**Approach:** The owner erases a key's personal details from its admin page, after a confirmation. The key is revoked, its name and contact reference are blanked and its admin log entries are rewritten; the anonymous row and its usage stay. The existing revocation export carries the erasure as an optional third column, so the replay of the restore runbook reapplies it.

## Boundaries & Constraints

**Always:**
- One transaction under the key's row lock: set `revoked_at` if it is null (an existing time never moves), set `erased_at` if it is null, `name` = `Erased`, `contact_reference` = `''`, and rewrite `object_repr` of every admin log entry of that key. `change_message` holds field labels only and stays.
- Hash, quota, creation and revocation times, usage rows and Ticket links stay. The key still gets 401; billing totals do not change.
- Erasing again, by the page or the replay, changes nothing that is already erased, keeps both times, and blanks details that came back.
- A stale or concurrent change form cannot bring a name or contact back, in the row or in the admin log.
- Owner only (`metrics.admin.is_owner`). GET never changes anything; only a POST with the CSRF token erases. No message, log entry, URL or export written by the erasure holds the old name or contact.
- The export line is `key_hash<TAB>revoked_at[<TAB>erased_at]`: no personal details. A file with two columns stays valid.
- On the host, neither the daily copy nor runbook step 0 may drop an erasure the file holds.
- The migration is additive: the previous image runs on the new schema.

**Never:** Deleting a key, its usage or its linked Tickets with this action; an undo; a visitor-facing or self-service path; editing `web/src/i18n/public-pages.ts` or `sprint-status.yaml`; a second host file or timer command.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Open the page | GET, active key with a Ticket | Shows the key, what goes, what stays, the linked Tickets; nothing changes | |
| Erase an active key | POST | Revoked and erased; 401 at the next API and MCP call; same usage and totals | |
| Erase a revoked key | POST | Erased, original `revoked_at` | |
| Renamed key | several log entries with different old names | None of them holds a name | |
| Repeat | POST on an erased key | Same row and times; says it was already erased | |
| Unknown key | GET or POST | 404 | |
| Not the owner | GET or POST | 403, nothing changes | |
| Stale change form | opened before, saved after the erasure | Name, contact and log stay erased | |
| Replay, details restored | old dump, 3-column line | Row and log erased again, original times; second run prints zeros | |
| Replay, key not in the dump | 3-column line | Stored as revoked and erased, name `Erased` | |
| Replay, malformed third column | | Non-zero exit, nothing changed | names the line number only |
| Daily copy lacks a held erasure | file has 3 columns, export has 2 | The file is unchanged, the unit fails and names the replay | |
| Step 0 against a restored database | same | The merged file keeps the erasure | |
| Step 0 with a new erasure | file has 2 columns, export has 3 | The merged file holds the erasure | |

</intent-contract>

## Code Map

- `public_api/models.py` `ApiKey` -- add `erased_at` like `revoked_at`; `__str__` is `name (#pk)`, which Django stores in `LogEntry.object_repr`.
- `public_api/migrations/0002_apikey_usagecounter.py` -- the last migration; add `0003`.
- `public_api/keys.py` -- `revoke`, `export_lines`, `parse_lines`, `replay` (returns `(entries, revoked, created)`), `_LINE`, `RESTORED_NAME`; times are kept to the second.
- `public_api/management/commands/{export,replay}_api_key_revocations.py` -- the output line `api_key_replay entries=N revoked=N created=N`.
- `public_api/admin.py` `ApiKeyAdmin` -- `get_fields`, `readonly_fields`, `save_model` (writes `form.changed_data` only), `get_urls` (own views behind `admin_view` and `is_owner`), templates in `public_api/templates/admin/public_api/apikey/`. Django 5.2 `changeform_view` wraps a POST in `transaction.atomic()`, calls `self.get_object()`, saves, then writes the log entry with `str(obj)`.
- `django.contrib.admin.models.LogEntry` -- find by content type of `ApiKey` and `object_id=str(pk)`.
- `public_api/admission.py` -- reads `revoked_at` on every admission. Read-only.
- `support/admin.py` `api_key_link` -- shows `str(key)`, computed. Read-only. `Ticket.__str__` is the default, so Ticket log entries hold no name.
- `api/management/commands/restore_check.py` -- line `api_keys active=N revoked=N usage_rows=N`; tested in `test_keys.py`.
- `deploy/monitor.sh` 495-521 -- `revocation_re`, the held-hash check, header comment 27-30. `deploy/tests/test_monitor.sh` ~1995-2061 -- tests, and step 0's two commands taken from the README (each must stay on one line).
- `deploy/README.md` -- step 0 `merge_revocations`; step 5 SQL (a test extracts it by pattern and compares it with the export); step 9 replay; retention table; commands; *Deletion on request*; *Privacy facts*; *API keys*.
- `deploy/backup.sh` 60 -- retention daily 7, weekly 4, monthly 6: a backup is gone after about 6 months at most. Read-only; it already archives the file.
- `public_api/tests/test_keys.py` -- `ReplayTests`, `AdminTests`, `CommandTests`; `support/tests.py`.

## Tasks & Acceptance

**Execution:**
- `public_api/models.py`, `public_api/migrations/0003_apikey_erased_at.py` -- nullable `erased_at` -- additive.
- `public_api/keys.py` -- `ERASED_NAME = 'Erased'`; `erase(pk, at=None, revoked_at=None)` (row lock; returns whether anything changed); export, parse and replay of the third column; replay returns `erased` too -- one code path for the page and the replay.
- `public_api/management/commands/` -- help texts and `api_key_replay entries=N revoked=N created=N erased=N`.
- `public_api/admin.py`, `public_api/templates/admin/public_api/apikey/erase.html` -- `<pk>/erase/` with confirmation, a link to it on the key's page, `erased_at` shown; name and contact read-only once erased; the change POST reads the row under its lock; one log entry "details erased" with the erased name; a success message that tells the owner to copy the erasure off-site.
- `api/management/commands/restore_check.py` -- add `erased=N` to the `api_keys` line.
- `deploy/monitor.sh`, `deploy/tests/test_monitor.sh` -- optional third column; refuse an export that lacks a held erasure; the matrix's host rows.
- `deploy/README.md` -- steps 0, 5 and 9 (with the residual risk and what a release older than this change does with the file); retention table; commands; *Deletion on request* for keys: a request counts only from the key's contact or its Ticket's address, look for a key **before** the Ticket is deleted because the link goes with it, erase the key and delete the Ticket, copy off-site at once; what erasure cannot retract (backups for about 6 months at most, a held run and a retained volume until removed, exported CSV files and invoices); *Privacy facts* for keys.
- `public_api/tests/test_keys.py` -- every matrix row for the app, including the lock against a concurrent change form.

**Acceptance Criteria:**
- Given a key that was issued from a Ticket, renamed and used in two months, when the owner erases it, then no table of the database apart from the Ticket's own holds its names or contact reference, and the usage page and CSV show the same counts.
- Given a dump taken before the erasure, when it is restored and the runbook's replay is run, then the same holds and the key gets 401 on the API and MCP.
- Given the previous release's code on the new schema, when it issues a key, then the insert succeeds.

## Spec Change Log

## Review Triage Log

### 2026-12-28 — Review pass
- verdicts: 69 findings — high 0, medium 14, low 39, false 16, maybe-false 0
- findings:
  - `[medium]` `[patch]` blind-hunter: recovery with an older release restores erased details and postpones their removal — step 9 now erases the details with two SQL statements when the release is older than erasure, before step 10 takes a backup and opens the edge; a test runs them, and they were run once through a real `psql`
  - `[medium]` `[patch]` blind-hunter: a missing `erased_at` column does not mean a restored copy; recent revocations are lost — step 5's statement now works without the `erased_at` column too; a test runs it on both schemas
  - `[false]` `[reject]` blind-hunter: the merge treats any extra column as an erasure — the merge reads only the output of the export command or of the runbook's SQL, both from typed columns; a failed export never reaches it
  - `[false]` `[reject]` blind-hunter: the host accepts impossible dates — the only producer formats a database time with strftime, which cannot give month 13 (settled in Story 20.6)
  - `[low]` `[reject]` blind-hunter: a different erasure time replaces the held one — erasure times never move in the database; a second time arises only if the owner erases again on a restored database, and either time replays the same erasure
  - `[low]` `[patch]` blind-hunter: the erasure time is read before the row lock — the clock is now read after the lock is held
  - `[false]` `[reject]` blind-hunter: replay accepts an erasure before the revocation and conflicting duplicates — the file is this program's own export, `key_hash` is unique, and no order of the two times changes what is erased
  - `[false]` `[reject]` blind-hunter: any authorized POST erases, with no confirmation value — the confirmation is the page with the CSRF token, the pattern of Django's own delete page; a key has one owner and one holder, so there is no other state to confirm
  - `[low]` `[patch]` blind-hunter: a repeated request omits the off-site reminder — both messages now give the off-site command
  - `[low]` `[reject]` blind-hunter: `restore_check` counts markers only — the runbook requires a second replay that prints `erased=0`, which counts exactly such rows and log entries
  - `[low]` `[patch]` blind-hunter: the off-site copy comes after the Ticket deletion, which may wait for the visitor — the copy is now step 3, "without waiting for the Ticket"
  - `[low]` `[reject]` blind-hunter: the privacy test clears earlier messages first — Django shows a pending message once, on the next page, to the owner who typed the name, and then drops it; clearing the owner's other messages would be new behaviour
  - `[low]` `[patch]` blind-hunter: the restore-check line is asserted only with `erased=0` — the test now asserts `active=1 revoked=2 erased=1`
  - `[low]` `[reject]` blind-hunter: one second of thread liveness is taken as lock contention — the pattern of the existing concurrency tests; the erased-form test beside it proves the outcome in a fixed order, and hooking the second statement is more machinery than it is worth
  - `[low]` `[patch]` edge-case-hunter: a concurrent revocation gets a later time than the erasure — the clock is now read after the lock is held
  - `[false]` `[reject]` edge-case-hunter: the third time precedes the second — the file is this program's own export, `key_hash` is unique, and no order of the two times changes what is erased
  - `[false]` `[reject]` edge-case-hunter: two records give one hash different erasure times — the file is this program's own export, `key_hash` is unique, and no order of the two times changes what is erased
  - `[false]` `[reject]` edge-case-hunter: the key's holder changes between the page and the POST — the confirmation is the page with the CSRF token, the pattern of Django's own delete page; a key has one owner and one holder, so there is no other state to confirm
  - `[low]` `[patch]` edge-case-hunter: the response is lost and the repeat gives no reminder — both messages now give the off-site command
  - `[low]` `[reject]` edge-case-hunter: an unread message with the old name is shown after the erasure — Django shows a pending message once, on the next page, to the owner who typed the name, and then drops it; clearing the owner's other messages would be new behaviour
  - `[false]` `[reject]` edge-case-hunter: a calendar-invalid erasure time — the only producer formats a database time with strftime, which cannot give month 13 (settled in Story 20.6)
  - `[low]` `[reject]` edge-case-hunter: manual and scheduled exports overlap across an erasure — pre-existing design of the daily copy; it needs a manual run at the minutes of the nightly timer, and the next run corrects the file
  - `[low]` `[reject]` edge-case-hunter: an export with a different erasure time for the same key — erasure times never move in the database; a second time arises only if the owner erases again on a restored database, and either time replays the same erasure
  - `[false]` `[reject]` edge-case-hunter: a malformed export with more fields replaces a valid line in step 0 — the merge reads only the output of the export command or of the runbook's SQL, both from typed columns; a failed export never reaches it
  - `[medium]` `[patch]` edge-case-hunter: recovery with an older release leaves the details accessible and in a new backup — step 9 now erases the details with two SQL statements when the release is older than erasure, before step 10 takes a backup and opens the edge; a test runs them, and they were run once through a real `psql`
  - `[low]` `[reject]` edge-case-hunter: an older checkout's daily run overwrites the erasures — the previous `monitor.sh` cannot be changed; the README says to copy the file aside before using it
  - `[low]` `[reject]` edge-case-hunter: an erased marker survives beside restored details and `restore_check` passes — the runbook requires a second replay that prints `erased=0`, which counts exactly such rows and log entries
  - `[low]` `[reject]` edge-case-hunter: a test worker outlives its join timeout — the pattern of the existing concurrency tests; the erased-form test beside it proves the outcome in a fixed order, and hooking the second statement is more machinery than it is worth
  - `[medium]` `[patch]` edge-case-hunter: the old SQL did not need the erasure migration — step 5's statement now works without the `erased_at` column too; a test runs it on both schemas
  - `[medium]` `[patch]` edge-case-hunter: claim: the runbook reapplies an exported erasure — step 9 now erases the details with two SQL statements when the release is older than erasure, before step 10 takes a backup and opens the edge; a test runs them, and they were run once through a real `psql`
  - `[false]` `[reject]` edge-case-hunter: claim: no table but the Ticket's own holds the contact — the outbox row is the Ticket's own: it is deleted with it, and the page and the procedure say that the Ticket is deleted separately
  - `[low]` `[patch]` edge-case-hunter: claim: backups hold the details for about 6 months at most — the README now says that the 6 months hold while the nightly backups run
  - `[low]` `[reject]` edge-case-hunter: claim: name and contact cannot be changed once erased (previous release) — only the owner, typing the details again after a rollback, could do it; the README says not to, and the next erasure or replay blanks them
  - `[medium]` `[patch]` verification-gap: replay of an already revoked key — test added: original revocation time, no detail left, `revoked=0 created=1 erased=1` in a mixed file
  - `[low]` `[patch]` verification-gap: replay does not verify usage and Ticket links — the same test compares both
  - `[medium]` `[patch]` verification-gap: unrelated admin history is not protected by a test — the same test keeps another key's entry and another model's entry with the same id
  - `[low]` `[patch]` verification-gap: rollback when the log entry fails — test added for the page and for the replay
  - `[low]` `[patch]` verification-gap: the restore-check counter is tested only at zero — the test now asserts `active=1 revoked=2 erased=1`
  - `[low]` `[patch]` verification-gap: the confirmation form is never submitted with CSRF enforcement — the test now takes the token from the form and posts with and without it, same origin
  - `[low]` `[reject]` verification-gap: pending messages that hold a name — Django shows a pending message once, on the next page, to the owner who typed the name, and then drops it; clearing the owner's other messages would be new behaviour
  - `[low]` `[patch]` verification-gap: the usage page and the aggregate CSV after erasure — the test now asserts the rendered rows and the whole aggregate CSV
  - `[low]` `[reject]` verification-gap: scheduling delay mistaken for contention — the pattern of the existing concurrency tests; the erased-form test beside it proves the outcome in a fixed order, and hooking the second statement is more machinery than it is worth
  - `[low]` `[patch]` verification-gap: another key's erasure could stand in for the held one — case added to `test_monitor.sh`
  - `[low]` `[patch]` verification-gap: the backup round trip uses only two columns — the fixture of `test_backup.sh` now holds a three-column line
  - `[medium]` `[patch]` verification-gap: the PostgreSQL fallback on the preceding schema — step 5's statement now works without the `erased_at` column too; a test runs it on both schemas
  - `[medium]` `[patch]` verification-gap: other: the unmigrated-schema failure is accepted by the instructions — step 5's statement now works without the `erased_at` column too; a test runs it on both schemas
  - `[low]` `[reject]` verification-gap: other: check and replacement of the file are not serialized — pre-existing design of the daily copy; it needs a manual run at the minutes of the nightly timer, and the next run corrects the file
  - `[medium]` `[patch]` verification-gap: other: the older-release workaround delays erasure past step 10 — step 9 now erases the details with two SQL statements when the release is older than erasure, before step 10 takes a backup and opens the edge; a test runs them, and they were run once through a real `psql`
  - `[low]` `[reject]` verification-gap: other: unread Django messages survive — Django shows a pending message once, on the next page, to the owner who typed the name, and then drops it; clearing the owner's other messages would be new behaviour
  - `[false]` `[reject]` intent-alignment: divergence noted: matching addresses in the Ticket and outbox — the intent keeps Tickets to their own deletion ("API keys as well as Tickets"); the procedure covers both
  - `[low]` `[reject]` intent-alignment: divergence noted: pending messages and older application versions — Django shows a pending message once, on the next page, to the owner who typed the name, and then drops it; clearing the owner's other messages would be new behaviour
  - `[false]` `[reject]` intent-alignment: divergence noted: an authorized POST is the confirmation — the confirmation is the page with the CSRF token, the pattern of Django's own delete page; a key has one owner and one holder, so there is no other state to confirm
  - `[medium]` `[patch]` intent-alignment: divergence noted: the older-release path restores details until a later deploy — step 9 now erases the details with two SQL statements when the release is older than erasure, before step 10 takes a backup and opens the edge; a test runs them, and they were run once through a real `psql`
  - `[low]` `[patch]` intent-alignment: divergence noted: usage table, aggregate CSV and replayed history are not compared — tests added, see verification-gap
  - `[false]` `[reject]` intent-alignment: divergence noted: invalid requests and protocol calls are not answered 401 — the unchanged rule of Story 20.6 for a revoked key
  - `[false]` `[reject]` intent-alignment: divergence noted: the procedure is owner-mediated and keeps the Ticket link — a description, not a defect; settled in a row above
  - `[medium]` `[patch]` cross-story-contract: the older replay command drops the erasure — step 9 now erases the details with two SQL statements when the release is older than erasure, before step 10 takes a backup and opens the edge; a test runs them, and they were run once through a real `psql`
  - `[low]` `[reject]` cross-story-contract: the older monitor can overwrite three-column records — the previous `monitor.sh` cannot be changed; the README says to copy the file aside before using it
  - `[medium]` `[patch]` cross-story-contract: step 5 cannot read the preceding schema — step 5's statement now works without the `erased_at` column too; a test runs it on both schemas
  - `[false]` `[reject]` cross-story-contract: step 0 can misread an invalid wider record — the merge reads only the output of the export command or of the runbook's SQL, both from typed columns; a failed export never reaches it
  - `[false]` `[reject]` cross-story-contract: the host accepts a time that replay rejects — the only producer formats a database time with strftime, which cannot give month 13 (settled in Story 20.6)
  - `[low]` `[patch]` cross-story-contract: the older-release instructions disagree with the required output — step 9 now says that such a release prints no `erased=`
  - `[low]` `[patch]` cross-story-contract: mixed two- and three-column replay input — the added replay test uses a mixed file
  - `[medium]` `[patch]` cross-story-contract: a previously revoked, newly erased record — test added, see verification-gap
  - `[low]` `[patch]` cross-story-contract: a marked-erased row whose details came back — the added replay test restores a name on such a row and replays again
  - `[low]` `[patch]` cross-story-contract: a positive erasure count in `api_keys` — the test now asserts `active=1 revoked=2 erased=1`
  - `[low]` `[patch]` cross-story-contract: a three-column record through the off-site archive — the fixture of `test_backup.sh` now holds one
  - `[low]` `[reject]` cross-story-contract: three-column SQL output through the real shell pipeline — checked once by hand: step 5's own lines were run through `psql` 18 and gave the exact format; the shell tests have no PostgreSQL
  - `[low]` `[patch]` cross-story-contract: a held erasure for one hash and an incoming one for another — case added to `test_monitor.sh`

## Design Notes

- **One file, not two:** an erased key is always revoked, so its line is already in the revocation export. A third column keeps one copy, one merge and one replay, and a restore cannot forget the second one.
- **Merge rule:** for each hash keep the first line, but let a line with an erasure replace one without.
- **Ticket links stay:** the Ticket holds the visitor's address until it is deleted itself; the page and the procedure say so.

## Verification

**Commands:**
- `uv run python manage.py makemigrations --check --dry-run` -- expected: no changes
- `uv run python scripts/test_changed.py --base HEAD` (before the commit, so only this change's files) -- expected: all pass; never two runs at once, never the full Django suite, at most two workers
- Leave the change uncommitted; the workflow commits it after review.
- `bash deploy/tests/test_monitor.sh` (Git Bash) -- expected: passes
- `bash deploy/tests/test_backup.sh` (Git Bash) -- expected: passes

## Auto Run Result

Status: done

**Summary:** The owner opens a key in the Django admin, follows *Erase the holder's details* and confirms. The key is revoked if it was active, its name becomes `Erased`, its contact reference is emptied, and every admin log entry of the key loses the name. Hash, number, quota, times, monthly usage and Ticket links stay, so it still gets 401 and billing totals do not change. The revocation export carries the erasure time as a third column, without personal details, and the replay of the restore runbook erases again.

**Files changed:**
- `public_api/models.py`, `public_api/migrations/0003_apikey_erased_at.py` -- nullable `ApiKey.erased_at`; additive.
- `public_api/keys.py`, `public_api/management/commands/{export,replay}_api_key_revocations.py` -- `erase`, and the optional third column in export, parse and replay.
- `public_api/admin.py`, `public_api/templates/admin/public_api/apikey/erase.html` -- the confirmation page; name and contact are read-only once erased; a change form reads the row under its lock; `erased_at` in the key list.
- `api/management/commands/restore_check.py` -- `erased=N` in the `api_keys` line.
- `deploy/monitor.sh`, `deploy/README.md` -- the daily copy and step 0 never drop an erasure; steps 5 and 9; the deletion-on-request procedure, retention and privacy facts for keys.
- `public_api/tests/test_keys.py`, `deploy/tests/test_monitor.sh`, `deploy/tests/test_backup.sh` -- tests.

**Review:** 69 findings from five layers, run as one combined read-only codex call (deep tier, diff over 60 kB). Implementation: a sonnet subagent. The patches were applied by the main session, because re-engaging the subagent would have run it in the background. Distinct entries patched: high 0, medium 4 (recovery with an older release; step 5 on a database without the new column; no test for the replay of a key that was revoked but not erased; no test that other admin history is left alone), low 14. Deferred: 0.

**Rejected findings and their reasons:**
  - `[false]` `[reject]` blind-hunter: the merge treats any extra column as an erasure — the merge reads only the output of the export command or of the runbook's SQL, both from typed columns; a failed export never reaches it
  - `[false]` `[reject]` blind-hunter: the host accepts impossible dates — the only producer formats a database time with strftime, which cannot give month 13 (settled in Story 20.6)
  - `[low]` `[reject]` blind-hunter: a different erasure time replaces the held one — erasure times never move in the database; a second time arises only if the owner erases again on a restored database, and either time replays the same erasure
  - `[false]` `[reject]` blind-hunter: replay accepts an erasure before the revocation and conflicting duplicates — the file is this program's own export, `key_hash` is unique, and no order of the two times changes what is erased
  - `[false]` `[reject]` blind-hunter: any authorized POST erases, with no confirmation value — the confirmation is the page with the CSRF token, the pattern of Django's own delete page; a key has one owner and one holder, so there is no other state to confirm
  - `[low]` `[reject]` blind-hunter: `restore_check` counts markers only — the runbook requires a second replay that prints `erased=0`, which counts exactly such rows and log entries
  - `[low]` `[reject]` blind-hunter: the privacy test clears earlier messages first — Django shows a pending message once, on the next page, to the owner who typed the name, and then drops it; clearing the owner's other messages would be new behaviour
  - `[low]` `[reject]` blind-hunter: one second of thread liveness is taken as lock contention — the pattern of the existing concurrency tests; the erased-form test beside it proves the outcome in a fixed order, and hooking the second statement is more machinery than it is worth
  - `[false]` `[reject]` edge-case-hunter: the third time precedes the second — the file is this program's own export, `key_hash` is unique, and no order of the two times changes what is erased
  - `[false]` `[reject]` edge-case-hunter: two records give one hash different erasure times — the file is this program's own export, `key_hash` is unique, and no order of the two times changes what is erased
  - `[false]` `[reject]` edge-case-hunter: the key's holder changes between the page and the POST — the confirmation is the page with the CSRF token, the pattern of Django's own delete page; a key has one owner and one holder, so there is no other state to confirm
  - `[low]` `[reject]` edge-case-hunter: an unread message with the old name is shown after the erasure — Django shows a pending message once, on the next page, to the owner who typed the name, and then drops it; clearing the owner's other messages would be new behaviour
  - `[false]` `[reject]` edge-case-hunter: a calendar-invalid erasure time — the only producer formats a database time with strftime, which cannot give month 13 (settled in Story 20.6)
  - `[low]` `[reject]` edge-case-hunter: manual and scheduled exports overlap across an erasure — pre-existing design of the daily copy; it needs a manual run at the minutes of the nightly timer, and the next run corrects the file
  - `[low]` `[reject]` edge-case-hunter: an export with a different erasure time for the same key — erasure times never move in the database; a second time arises only if the owner erases again on a restored database, and either time replays the same erasure
  - `[false]` `[reject]` edge-case-hunter: a malformed export with more fields replaces a valid line in step 0 — the merge reads only the output of the export command or of the runbook's SQL, both from typed columns; a failed export never reaches it
  - `[low]` `[reject]` edge-case-hunter: an older checkout's daily run overwrites the erasures — the previous `monitor.sh` cannot be changed; the README says to copy the file aside before using it
  - `[low]` `[reject]` edge-case-hunter: an erased marker survives beside restored details and `restore_check` passes — the runbook requires a second replay that prints `erased=0`, which counts exactly such rows and log entries
  - `[low]` `[reject]` edge-case-hunter: a test worker outlives its join timeout — the pattern of the existing concurrency tests; the erased-form test beside it proves the outcome in a fixed order, and hooking the second statement is more machinery than it is worth
  - `[false]` `[reject]` edge-case-hunter: claim: no table but the Ticket's own holds the contact — the outbox row is the Ticket's own: it is deleted with it, and the page and the procedure say that the Ticket is deleted separately
  - `[low]` `[reject]` edge-case-hunter: claim: name and contact cannot be changed once erased (previous release) — only the owner, typing the details again after a rollback, could do it; the README says not to, and the next erasure or replay blanks them
  - `[low]` `[reject]` verification-gap: pending messages that hold a name — Django shows a pending message once, on the next page, to the owner who typed the name, and then drops it; clearing the owner's other messages would be new behaviour
  - `[low]` `[reject]` verification-gap: scheduling delay mistaken for contention — the pattern of the existing concurrency tests; the erased-form test beside it proves the outcome in a fixed order, and hooking the second statement is more machinery than it is worth
  - `[low]` `[reject]` verification-gap: other: check and replacement of the file are not serialized — pre-existing design of the daily copy; it needs a manual run at the minutes of the nightly timer, and the next run corrects the file
  - `[low]` `[reject]` verification-gap: other: unread Django messages survive — Django shows a pending message once, on the next page, to the owner who typed the name, and then drops it; clearing the owner's other messages would be new behaviour
  - `[false]` `[reject]` intent-alignment: divergence noted: matching addresses in the Ticket and outbox — the intent keeps Tickets to their own deletion ("API keys as well as Tickets"); the procedure covers both
  - `[low]` `[reject]` intent-alignment: divergence noted: pending messages and older application versions — Django shows a pending message once, on the next page, to the owner who typed the name, and then drops it; clearing the owner's other messages would be new behaviour
  - `[false]` `[reject]` intent-alignment: divergence noted: an authorized POST is the confirmation — the confirmation is the page with the CSRF token, the pattern of Django's own delete page; a key has one owner and one holder, so there is no other state to confirm
  - `[false]` `[reject]` intent-alignment: divergence noted: invalid requests and protocol calls are not answered 401 — the unchanged rule of Story 20.6 for a revoked key
  - `[false]` `[reject]` intent-alignment: divergence noted: the procedure is owner-mediated and keeps the Ticket link — a description, not a defect; settled in a row above
  - `[low]` `[reject]` cross-story-contract: the older monitor can overwrite three-column records — the previous `monitor.sh` cannot be changed; the README says to copy the file aside before using it
  - `[false]` `[reject]` cross-story-contract: step 0 can misread an invalid wider record — the merge reads only the output of the export command or of the runbook's SQL, both from typed columns; a failed export never reaches it
  - `[false]` `[reject]` cross-story-contract: the host accepts a time that replay rejects — the only producer formats a database time with strftime, which cannot give month 13 (settled in Story 20.6)
  - `[low]` `[reject]` cross-story-contract: three-column SQL output through the real shell pipeline — checked once by hand: step 5's own lines were run through `psql` 18 and gave the exact format; the shell tests have no PostgreSQL

**Follow-up review:** recommended, because four medium entries were patched. The unverified risk is the restore path with a release older than erasure (step 9): its replay followed by the SQL was tested in parts, never as one restore on a host.

**Verification (after the patches):**
- `uv run python manage.py makemigrations --check --dry-run` -- exit 0, no changes.
- `uv run python scripts/test_changed.py --base HEAD` (before the commit) -- exit 0, 1266 tests OK, 3 skipped; `api.test_capacity` is left to GitHub Actions by the script.
- `bash deploy/tests/test_monitor.sh` -- exit 0, passed.
- `bash deploy/tests/test_backup.sh` -- exit 0, passed.
- By hand: the step 5 commands (unmigrated and migrated table) and the step 9 SQL for an older release, taken from the README, were run through `psql` 18 on a scratch database, since dropped -- correct lines, `COMMIT`, only the listed key erased.

**Not verified:** a real restore; a real Restic archive (the tests stub Restic and Docker); the page in a real browser; file modes and symlinks in the shell tests (this filesystem cannot hold them); the promtool and amtool checks (not installed here).

**Residual risks:**
- Backups made before an erasure hold the details for about 6 months at most while the nightly backups run (daily 7, weekly 4, monthly 6), longer if they fail; a run held with `restore-source` and a retained volume hold them until removed.
- An erasure not yet copied off-site is lost with the host. With healthy timers that window is up to about 27 hours; the page and the procedure give the command that closes it at once.
- After a rollback to the previous release, the daily copy fails while the file holds an erasure, and that release's admin could type details into an erased key again.
- A Ticket keeps the visitor's address until it is deleted itself.
