---
title: 'Story 20.6: Issue, meter and revoke billable API keys'
type: 'feature'
created: '2026-12-27'
status: 'done'
baseline_revision: '488f7a58076b978bd3cd3ca78f083238c4d87025'
review_loop_iteration: 0
followup_review_recommended: false
context: ['{project-root}/_bmad-output/implementation-artifacts/epic-20-context.md', '{project-root}/AGENTS.md']
warnings: ['oversized']
deferred:
  - summary: >-
      The manual restore runbook keeps the host timers stopped until the replays are done, but step 8 deploys with release.sh, which refuses to run a normal deploy while they are inactive.
    evidence: |-
      deploy/release.sh require_host_timers (called in normal mode) exits 2 when mawareeth-clear-sessions.timer or mawareeth-support-outbox.timer is not active; deploy/README.md stops both in step 0 and restarts them in step 10. It predates this story (Epic 13). On a host that keeps its slot records the sequence stops at step 8.
    location: >-
      deploy/README.md, Manual restore runbook, steps 0, 8 and 10
    severity: medium
  - summary: >-
      Decide what happens to an API key's name and contact reference when its holder asks for deletion, and say so in the privacy text.
    evidence: |-
      `ApiKey` rows are never deleted, and the contact reference is often an email address. The deletion-on-request
      procedure and the "Privacy facts" in deploy/README.md cover Tickets only. The owner can overwrite both fields on
      the key's page today, but nothing tells them to, and the admin log keeps the old name.
    location: >-
      public_api/models.py ApiKey; deploy/README.md, Deletion on request
    severity: medium
---

<intent-contract>

## Intent

**Problem:** A heavy user who asks through an "API access" Ticket can only be told no: there are no API keys, so nobody can exceed the free limit, be invoiced for use, or be stopped at once.

**Approach:** `public_api` gets API keys that the owner issues, changes and revokes in the Django admin. The one admission call reads the key, for the API and MCP alike. Each calculation answered for a key adds one unit to its UTC month, which the owner sees and exports. A restore reapplies revocations.

## Boundaries & Constraints

**Always:**
- A key is sent as `Authorization: Bearer <key>`, the scheme the published document already names. It is 256 random bits, and only its SHA-256 is stored. The secret is shown once, in the response to the admin form that issued it (`Cache-Control: no-store`). It never goes into a message, session, cookie, log, admin log entry, email, Ticket, URL or export.
- A quota is requests per hour. A valid key uses the same atomic counter and hourly window as the free limit, in a bucket of its own shared by API and MCP, and leaves the client address's bucket alone. The key row is read on every admission, never cached.
- Validation still comes before admission, and admission before any engine, list or document work. Protocol calls and invalid requests stay outside admission, whatever key they carry.
- A revoked key gets 401 at admission, on every endpoint and tool. It never falls back to the free limit, consumes nothing and is not counted. Revocation is final: there is no un-revoke; a new key is issued instead.
- An unknown, malformed or absent key, or another scheme, uses the free limit of the client address with no signal.
- Billable: one unit for each calculation answered with a result or a refusal (`status` calculated, schools_differ or refused). The lists and the document use the quota but are not results, so they are not billed. Validation errors, 401, 429 and 503 are not billed.
- A usage unit that cannot be stored means 503: the counter store fails closed, and a 503 is not billed.
- `UsageCounter` holds the key, the month and a count, nothing else. It is kept 24 months, in its own setting. Keys are never deleted.
- Admin pages, the exports and the usage views are for the owner only (`metrics.admin.is_owner`).
- Migrations are additive: the previous image must still run on the new schema.
- Logs keep fixed outcome codes only.

**Never:** A price, payment, tier or invoice object; self-service issuance; emailing a key; recovering a lost key; key ids or keys in metric labels or `DailyCount`; a new env variable; the API page (20.7) or capacity work (20.8); editing `sprint-status.yaml`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Valid key | quota 100, free limit used up | 200; key bucket +1, address bucket unchanged; usage +1 | |
| Valid key on a list, document or list tool | | 200; key bucket +1; usage unchanged | |
| Refusal with a key | Ja'fari; unavailable version | 200 `refused`; usage +1 | |
| Quota used up | quota N, request N+1 | 429 as today with `Retry-After`; `detail` names the key's quota, not the free limit | no usage |
| Quota changed | between two requests | the next request uses the new quota | |
| Revoked key | valid request, `locale: fr` | 401 `{error: key_revoked, detail}`, French "API key revoked", `Content-Language: fr`, `WWW-Authenticate: Bearer error="invalid_token"` | no unit, no usage, no work |
| Revoked key, list with `locale=all`, or the document | | 401 in English | |
| Revoked key, invalid request | `cousin` | 400 as today | |
| Revoked key, MCP tool call | | HTTP 401, JSON-RPC error `code: 401`, `message` the localized detail, `data` the API's body, same header | |
| Revoked key, MCP `tools/list` | | 200 as today | |
| Unknown, malformed or other-scheme credential | `Bearer x`, `Basic x`, well-formed unknown key | the free limit | |
| Key lookup fails | database error | 503 as when the counter store is down | no work |
| Usage write fails | after the calculation | 503 | not billed |
| MCP batch of 3 calculations with a key | quota left 2 | 2 results, one 429; usage +2 | |
| Replay after a restore | a revoked key restored as active | revoked again, with its original time | second run changes nothing |
| Replay of a key the backup does not hold | issued and revoked after the backup | stored as revoked, so it still gets 401 | |
| Replay of a malformed line | | non-zero exit, nothing changed | names the line number only |

</intent-contract>

## Code Map

- `public_api/admission.py` -- `admit(request, locale, event)` is the only admission; raises `OverLimit(retry_after)` / `Unavailable`. Extend it: read the key, choose bucket and limit. Module docstring describes the bucket.
- `metrics/admission.py` -- `admit(scope, ident, limit, window)`: atomic upsert, subject stored as HMAC. Read-only. Keep scope `public_api` for keys with the key's hash as ident (64 hex cannot be an address), so `support/deletion.py` `purge()` already removes the windows.
- `public_api/views.py` -- `_not_admitted(error, request)` builds the 429/503 `(status, outcome, body, headers)`; `CalculateView.post`, `_ListView.get`, `OpenAPIView.get` each catch the admission errors and set `Content-Language`; docstring lists the queries.
- `public_api/mcp.py` -- `_call`/`_listed` admit per tool call; `_call` turns `_not_admitted` into JSON-RPC (`RATE_LIMITED = 429` is our own code; add one for 401). `_respond` sets `Content-Language: en` for protocol text. `post` turns a uniform failure into the HTTP status.
- `public_api/calculate.py` -- `calculate(request, admit, link)` calls `admit()` once on each path, after validation and before the engine; do not change engine work.
- `public_api/prefill.py` -- pattern for token hashing, regex pre-check, purge.
- `public_api/openapi.py` -- `ERROR_CODES` (a test reads the codes from the source), `DESCRIPTION` ("Errors are in English"), `_errors` (401 exists with `AdmissionError`, used by calculate only), `_list_operation`, `security` on calculate only. Regenerate `openapi.json` with `manage.py public_api_openapi`.
- `public_api/tests/base.py` -- patches `admission.admit` for SimpleTestCase; any new database step needs the same patch. `test_admission.py` -- `AdmissionTestCase`, query-count test, `ConcurrentTests`. `test_mcp.py`, `test_mcp_client.py`.
- `support/models.py` `Ticket`; `support/admin.py` `TicketAdmin` (owner-only pattern, `get_fields`, `TicketAdminForm.clean`); `support/topics.py` `api_access`. `support` imports `public_api.admission`; `public_api` models and key code must not import `support` at module level.
- `support/deletion.py` `export_lines`/`parse_lines`/`replay`, and `support/management/commands/{export,replay}_support_deletions.py` -- the ledger pattern to follow.
- `metrics/admin.py` -- `is_owner`, read-only admin. Admin strings may be plain English (support's are not in the catalogs).
- `locale/*/LC_MESSAGES/django.po` (8) -- tests demand the same msgids in fr, tr, id and ms and an up-to-date `.mo`; compile with `manage.py compile_catalog`. Append entries only; keep each file's line endings.
- `deploy/monitor.sh` `cmd_clear_sessions` (header comment lines 21-30 too) and `deploy/tests/test_monitor.sh` ~1797-1900 (docker stub answers by command) -- daily purge and ledger copy to `$state_dir`.
- `api/management/commands/restore_check.py`, `api/test_release_restore_checks.py`; `deploy/README.md` restore step 9 (~615-639), retention table and commands (~641-662), `clear-sessions` (~699), capacity note (~1433).

## Tasks & Acceptance

**Execution:**
- `public_api/models.py`, `public_api/migrations/0002_*.py` -- `ApiKey` (`name`, `contact_reference`, `key_hash` unique, `quota_per_hour` >= 1, `created_at`, `revoked_at` null) and `UsageCounter` (`api_key` PROTECT, `month` first day, `count`, unique together). `__str__` holds no secret or hash.
- `support/models.py`, `support/migrations/0007_*.py` -- nullable `Ticket.api_key`, `SET_NULL`.
- `public_api/keys.py` (new) -- key format (`mwr_` + 43 URL-safe characters), generate and hash, read from the header, record usage as an atomic upsert for the current UTC month, revoke (never moves an existing time), export and replay of revocations (`key_hash<TAB>revoked_at`), usage purge.
- `public_api/admission.py`, `views.py`, `mcp.py` -- key-aware admission, `KeyRevoked`, the 401 answers, the keyed 429 text, billing after a calculation is answered.
- `public_api/openapi.py`, `openapi.json` -- `key_revoked`, 401 and `security` on all four operations, the 429 and 401 descriptions, how keys and quotas work, the localized exception to English errors.
- `locale/*/LC_MESSAGES/django.{po,mo}` -- "API key revoked." in 8 languages; record the seven drafts for native review in `deferred-work.md`.
- `public_api/admin.py` (new) and its templates -- issue form (name, contact reference, quota, optional Ticket number that must exist with topic `api_access`, prefilled from `?ticket=`); the page that shows the secret once; change form with name, contact, quota and a revoke checkbox, linked Tickets, and monthly usage; CSV export for one key and for all keys (key id, name, `YYYY-MM`, requests; cells safe against formula injection); no delete. A stale form must not undo a revocation. Name and contact refuse text shaped like a key.
- `support/admin.py` -- show the Ticket's key as a link, or for an `api_access` Ticket a link to issue one; refuse a reply that contains text shaped like a key.
- `public_api/management/commands/` -- `export_api_key_revocations`, `replay_api_key_revocations` (`api_key_replay entries=N revoked=N created=N`), `purge_api_usage`; `mawareeth/settings.py` -- `PUBLIC_API_USAGE_RETENTION_MONTHS = 24`, a plain constant.
- `deploy/monitor.sh`, `deploy/tests/test_monitor.sh` -- the daily run copies validated revocations to `$state_dir/api-key-revocations.tsv` (0600, atomic, unchanged on failure) and purges old usage; both after the support cleanup timestamp.
- `api/management/commands/restore_check.py` and its test -- a line `api_keys active=N revoked=N usage_rows=N`.
- `deploy/README.md` -- issue, hand over (never by Ticket), change, revoke, replace and invoice; retention; commands; restore step with the replay and its check (a second replay prints `revoked=0 created=0`), and the residual risk of revocations since the last daily copy.
- `public_api/tests/test_keys.py` (new), `test_mcp.py`, `test_admission.py`, `test_openapi.py`, `support/tests.py` -- every matrix row; exact admission under concurrent requests with a key; concurrent usage counts; month boundary in UTC; no secret in logs, admin log, messages, session or stored rows; owner-only access; exports.

**Acceptance Criteria:**
- Given an open `api_access` Ticket, when the owner follows its link and issues a key, then the secret appears in that one response and nowhere else afterwards, the Ticket points to the key and holds no part of it, and the key works on the API and MCP.
- Given a non-owner staff member with every `public_api` permission, when they open a key page, a usage page or an export, then access is refused.
- Given a key with use in two UTC months, when the owner opens it, then both months are shown and the CSV holds the same numbers.
- Given the previous release's code on the new schema, when it creates a Ticket, then the insert succeeds.

## Spec Change Log

## Review Triage Log

### 2026-12-27 — Review pass
- verdicts: 120 findings — high 0, medium 10, low 73, false 37, maybe-false 0
- findings:
  - `[low]` `[reject]` blind-hunter: issuance has no guard against a repeated submission — the page warns; an extra key shows in the list and is revoked with one box. A one-time form token is more machinery than a single owner needs
  - `[low]` `[reject]` blind-hunter: a Ticket deleted between validation and update leaves an unlinked key — needs one of the single owner's own Tickets deleted within milliseconds; the key still works and is listed
  - `[false]` `[reject]` blind-hunter: issuing another key replaces the Ticket's reference — the spec asks for this: the Ticket points to the newest key. The runbook says to revoke the old one, and it stays in the key list
  - `[low]` `[reject]` blind-hunter: a stale form overwrites a newer quota, contact or name — real, as on any Django admin form, with one owner; the spec protects only revocation. A revision field is new state. The misleading comment in `save_model` was corrected (patch below)
  - `[low]` `[reject]` blind-hunter: issuance commits before the secret page renders — the template has no logic that can fail; the owner would see the error and revoke the key
  - `[false]` `[reject]` blind-hunter: key lookup and quota consumption are separate — the story promises the change for the next request; a request already past its lookup is not the next one
  - `[low]` `[reject]` blind-hunter: a failed usage write leaves a prefill row — a name-free row behind a token nobody holds, removed after 7 days; needs the database to fail between two writes
  - `[false]` `[reject]` blind-hunter: usage is committed before the response is rendered — the body is plain JSON types that the same renderer always writes; the spec accepts that a failed delivery is billed
  - `[low]` `[patch]` blind-hunter: a batch with two non-English languages is labelled `en` — `_respond` now names every language present
  - `[low]` `[reject]` blind-hunter: a mixed batch answers 200 with `WWW-Authenticate` — each member carries its own error; the header is only a hint and is allowed on any response
  - `[low]` `[patch]` blind-hunter: the all-usage export omits keys without usage, the README says every key — the README now says that the export holds keys with usage
  - `[low]` `[reject]` blind-hunter: exports use the key's current name — the key number is in every row and identifies it
  - `[false]` `[reject]` blind-hunter: nothing enforces the first day of the month — `record_usage` is the only writer and always writes the first day
  - `[false]` `[reject]` blind-hunter: replay accepts duplicate hashes with different times — the file is this program's own export and `key_hash` is unique
  - `[false]` `[reject]` blind-hunter: the host accepts impossible timestamps — the only producer formats a database time with strftime, which cannot give month 13
  - `[medium]` `[patch]` blind-hunter: an empty or older export replaces the revocations file — reachable: the restore starts timers around the deploy. `monitor.sh` now refuses an export that lacks a key the file holds
  - `[medium]` `[patch]` blind-hunter: no final revocation export for a planned rollback — step 0 now refreshes the revocations file as it does the deletion ledger
  - `[low]` `[reject]` blind-hunter: `restore_check` does not verify the file was applied — the replay's second run is the check, as the spec says; `restore_check` has no access to the host file
  - `[false]` `[reject]` blind-hunter: the revocation history is read into memory — about 90 bytes for each revoked key, all issued by hand
  - `[low]` `[patch]` blind-hunter: unknown credentials are tested only on a REST list — test added
  - `[low]` `[patch]` blind-hunter: MCP refusal billing is untested — test added for `refused` and `schools_differ`
  - `[low]` `[patch]` blind-hunter: the failed-lookup test does not assert that no work was done — the test now asserts that the mock was not called
  - `[low]` `[reject]` blind-hunter: thread joins do not assert termination — the pattern of the existing concurrency tests; a stuck thread fails the count assertion that follows
  - `[low]` `[patch]` blind-hunter: the purge command's test accepts a no-op — the command is now tested with an exact count
  - `[low]` `[reject]` edge-case-hunter: the Ticket disappears before issuance — needs one of the single owner's own Tickets deleted within milliseconds; the key still works and is listed
  - `[low]` `[reject]` edge-case-hunter: the issuance POST is repeated — the page warns; an extra key shows in the list and is revoked with one box. A one-time form token is more machinery than a single owner needs
  - `[false]` `[reject]` edge-case-hunter: two issuances for one Ticket at once — the spec asks for this: the Ticket points to the newest key. The runbook says to revoke the old one, and it stays in the key list
  - `[low]` `[reject]` edge-case-hunter: the secret template fails after commit — the template has no logic that can fail; the owner would see the error and revoke the key
  - `[low]` `[reject]` edge-case-hunter: an older form restores the previous quota — real, as on any Django admin form, with one owner; the spec protects only revocation. A revision field is new state. The misleading comment in `save_model` was corrected (patch below)
  - `[false]` `[reject]` edge-case-hunter: revocation between lookup and consumption — the story promises the change for the next request; a request already past its lookup is not the next one
  - `[false]` `[reject]` edge-case-hunter: quota reduced between lookup and consumption — the story promises the change for the next request; a request already past its lookup is not the next one
  - `[low]` `[patch]` edge-case-hunter: refused calls fill a quota that is raised later — real: refused calls count in the hour, so a raised quota may help only from the next hour. It ends by itself; changing the shared counter would alter the free limit. The README now says so
  - `[low]` `[reject]` edge-case-hunter: REST prefill stored, usage write fails — a name-free row behind a token nobody holds, removed after 7 days; needs the database to fail between two writes
  - `[low]` `[reject]` edge-case-hunter: MCP prefill stored, usage write fails — a name-free row behind a token nobody holds, removed after 7 days; needs the database to fail between two writes
  - `[false]` `[reject]` edge-case-hunter: REST rendering fails after billing — the body is plain JSON types that the same renderer always writes; the spec accepts that a failed delivery is billed
  - `[false]` `[reject]` edge-case-hunter: MCP batch rendering fails after billing — the body is plain JSON types that the same renderer always writes; the spec accepts that a failed delivery is billed
  - `[low]` `[patch]` edge-case-hunter: French and Turkish revoked errors in one batch — `_respond` now names every language present
  - `[low]` `[reject]` edge-case-hunter: a revoked and an invalid call share a batch — each member carries its own error; the header is only a hint and is allowed on any response
  - `[false]` `[reject]` edge-case-hunter: two rows for different days of one month — `record_usage` is the only writer and always writes the first day
  - `[false]` `[reject]` edge-case-hunter: repeated hash with conflicting times — the file is this program's own export and `key_hash` is unique
  - `[false]` `[reject]` edge-case-hunter: a revocation time in the future — the file is this program's own export and `key_hash` is unique
  - `[false]` `[reject]` edge-case-hunter: a revocation time before the key's creation — the file is this program's own export and `key_hash` is unique
  - `[false]` `[reject]` edge-case-hunter: an export with month 13 — the only producer formats a database time with strftime, which cannot give month 13
  - `[false]` `[reject]` edge-case-hunter: trailing blank records are dropped before validation — the exporter joins lines and cannot print a blank record
  - `[medium]` `[patch]` edge-case-hunter: a non-empty history exports no records — reachable: the restore starts timers around the deploy. `monitor.sh` now refuses an export that lacks a key the file holds
  - `[low]` `[reject]` edge-case-hunter: directory sync fails after the rename — only if the disk fails after the rename; the file then holds the new, valid export
  - `[low]` `[reject]` edge-case-hunter: the commands together exceed the unit's timeout — existing design of the unit; the new commands take a moment and a timeout fails the unit loudly
  - `[false]` `[reject]` edge-case-hunter: export exceeds memory — about 90 bytes for each revoked key, all issued by hand
  - `[false]` `[reject]` edge-case-hunter: replay exceeds memory — about 90 bytes for each revoked key, all issued by hand
  - `[low]` `[reject]` edge-case-hunter: a worker stays blocked after its join timeout — the pattern of the existing concurrency tests; a stuck thread fails the count assertion that follows
  - `[low]` `[reject]` edge-case-hunter: concurrent usage test straddles a month boundary — a test that fails only if it straddles midnight UTC at a month's end
  - `[low]` `[reject]` edge-case-hunter: claim: issuance always links the Ticket — needs one of the single owner's own Tickets deleted within milliseconds; the key still works and is listed
  - `[false]` `[reject]` edge-case-hunter: claim: the month is always its first day — `record_usage` is the only writer and always writes the first day
  - `[false]` `[reject]` edge-case-hunter: claim: the daily copy is replayable — the only producer formats a database time with strftime, which cannot give month 13
  - `[low]` `[reject]` edge-case-hunter: claim: the file is unchanged on any failure — only if the disk fails after the rename; the file then holds the new, valid export
  - `[medium]` `[patch]` edge-case-hunter: claim: a restore reapplies revocations (planned rollback uses the old copy) — step 0 now refreshes the revocations file as it does the deletion ledger
  - `[medium]` `[defer]` edge-case-hunter: claim: the runbook reaches the replay — pre-existing: `release.sh` `require_host_timers` refuses the normal deploy of step 8 while the runbook keeps the timers stopped
  - `[low]` `[patch]` verification-gap: one quota over REST and MCP together — test added: one quota across both transports and two addresses
  - `[low]` `[patch]` verification-gap: isolation of two customers' quota and billing — test added
  - `[low]` `[patch]` verification-gap: invalid credentials only on a REST list — test added
  - `[low]` `[patch]` verification-gap: a revoked credential in a mixed batch — tests added for a uniform and a mixed revoked batch
  - `[low]` `[patch]` verification-gap: revoked error through the official client — test added with the official client
  - `[low]` `[patch]` verification-gap: MCP refusals and comparison results — test added for `refused` and `schools_differ`
  - `[medium]` `[patch]` verification-gap: a failure after admission is not checked against billing — test added on both transports: 503, no usage
  - `[low]` `[patch]` verification-gap: the failed-lookup test proves nothing about work — the test now asserts that the mock was not called
  - `[low]` `[reject]` verification-gap: a failed usage write leaves a stored family unnoticed — a name-free row behind a token nobody holds, removed after 7 days; needs the database to fail between two writes
  - `[medium]` `[patch]` verification-gap: revocation in the admin is not followed by a live call — test added: use, revoke in the admin, refused at once on both transports
  - `[low]` `[reject]` verification-gap: a stale form overwrites a quota without failing the test — real, as on any Django admin form, with one owner; the spec protects only revocation. A revision field is new state. The misleading comment in `save_model` was corrected (patch below)
  - `[low]` `[reject]` verification-gap: issuance tested only with a stable Ticket and one submission — needs one of the single owner's own Tickets deleted within milliseconds; the key still works and is listed
  - `[low]` `[reject]` verification-gap: the key guard is only on the owner's reply — a Ticket stores what the visitor typed; altering it is a change to support intake that the story does not ask for. The product itself never puts a key there. The README now says to revoke such a key
  - `[low]` `[patch]` verification-gap: localized text sampled in three languages — test added over every published Locale
  - `[low]` `[patch]` verification-gap: the keyed 429 is not checked against its schema — the keyed body is now validated against the closed schema, on the API and as MCP data
  - `[low]` `[patch]` verification-gap: the purge command's assertion accepts a no-op — the command is now tested with an exact count
  - `[low]` `[reject]` verification-gap: no shared export fixture with the shell — both sides are tested against the same documented format; a shared fixture would couple a shell script to the Django tests
  - `[medium]` `[patch]` verification-gap: replay checks stop at database rows — test added: both kinds of replayed key get 401 on both transports
  - `[low]` `[patch]` verification-gap: the keyed window's renewal — test added
  - `[low]` `[patch]` verification-gap: database-error redaction in the three commands — test added for the three commands
  - `[medium]` `[defer]` verification-gap: other: the runbook stops timers that the deploy requires — pre-existing: `release.sh` `require_host_timers` refuses the normal deploy of step 8 while the runbook keeps the timers stopped
  - `[medium]` `[patch]` verification-gap: other: a planned rollback does not refresh the revocations — step 0 now refreshes the revocations file as it does the deletion ledger
  - `[low]` `[reject]` verification-gap: other: an inaccessible prefill row after failed billing — a name-free row behind a token nobody holds, removed after 7 days; needs the database to fail between two writes
  - `[low]` `[reject]` verification-gap: other: the stale-form test itself restores the old quota — real, as on any Django admin form, with one owner; the spec protects only revocation. A revision field is new state. The misleading comment in `save_model` was corrected (patch below)
  - `[low]` `[reject]` verification-gap: other: issuance neither locks the Ticket nor checks the update — needs one of the single owner's own Tickets deleted within milliseconds; the key still works and is listed
  - `[low]` `[patch]` verification-gap: other: mixed-language revoked calls declare English — `_respond` now names every language present
  - `[low]` `[patch]` verification-gap: other: the all-usage export omits keys without usage — the README now says that the export holds keys with usage
  - `[low]` `[patch]` verification-gap: other: refused attempts count toward a raised quota — real: refused calls count in the hour, so a raised quota may help only from the next hour. It ends by itself; changing the shared counter would alter the free limit. The README now says so
  - `[false]` `[reject]` intent-alignment: divergence noted: visitor submission and issuance are shown separately — a description, not a defect; it is the spec's reading, or is settled in a row above
  - `[false]` `[reject]` intent-alignment: divergence noted: one key for one owner action — a description, not a defect; it is the spec's reading, or is settled in a row above
  - `[false]` `[reject]` intent-alignment: divergence noted: lost-key replacement is two steps — a description, not a defect; it is the spec's reading, or is settled in a row above
  - `[false]` `[reject]` intent-alignment: divergence noted: the Ticket link is made after validation — a description, not a defect; it is the spec's reading, or is settled in a row above
  - `[false]` `[reject]` intent-alignment: divergence noted: revocation of a key in use is not observed live — a description, not a defect; it is the spec's reading, or is settled in a row above
  - `[false]` `[reject]` intent-alignment: divergence noted: one shared quota is not shown directly — a description, not a defect; it is the spec's reading, or is settled in a row above
  - `[false]` `[reject]` intent-alignment: divergence noted: 401 applies to admitted calls, not to protocol calls or invalid input — a description, not a defect; it is the spec's reading, or is settled in a row above
  - `[false]` `[reject]` intent-alignment: divergence noted: localization is seen at the Django client only — a description, not a defect; it is the spec's reading, or is settled in a row above
  - `[false]` `[reject]` intent-alignment: divergence noted: billing before final rendering — a description, not a defect; it is the spec's reading, or is settled in a row above
  - `[false]` `[reject]` intent-alignment: divergence noted: zero billing for failures is partly shown — a description, not a defect; it is the spec's reading, or is settled in a row above
  - `[false]` `[reject]` intent-alignment: divergence noted: visitor-written Ticket text is not checked for keys — a description, not a defect; it is the spec's reading, or is settled in a row above
  - `[false]` `[reject]` intent-alignment: divergence noted: keys without usage are not in the export — a description, not a defect; it is the spec's reading, or is settled in a row above
  - `[false]` `[reject]` intent-alignment: divergence noted: revocations since the last copy are lost — a description, not a defect; it is the spec's reading, or is settled in a row above
  - `[false]` `[reject]` cross-story-contract: host accepts an export that replay rejects — the only producer formats a database time with strftime, which cannot give month 13
  - `[false]` `[reject]` cross-story-contract: command substitution drops trailing records — the exporter joins lines and cannot print a blank record
  - `[low]` `[patch]` cross-story-contract: multilingual revoked batch is mislabelled — `_respond` now names every language present
  - `[low]` `[patch]` cross-story-contract: all-usage CSV drops keys without usage — the README now says that the export holds keys with usage
  - `[low]` `[reject]` cross-story-contract: REST 401 not validated against `AdmissionError` — the exact body is asserted and the document declares the same two fields
  - `[low]` `[patch]` cross-story-contract: keyed REST 429 not checked in full — the keyed body is now validated against the closed schema, on the API and as MCP data
  - `[low]` `[reject]` cross-story-contract: REST 503 from a failed lookup — built by the same line as the counter's 503, whose exact body is tested
  - `[low]` `[reject]` cross-story-contract: REST 503 from failed billing — built by the same line as the counter's 503, whose exact body is tested
  - `[low]` `[patch]` cross-story-contract: single MCP revoked error with id and version — test added with the official client
  - `[low]` `[reject]` cross-story-contract: revoked `list_relationships` — both list tools share `_listed`
  - `[low]` `[patch]` cross-story-contract: uniform revoked batch — tests added for a uniform and a mixed revoked batch
  - `[low]` `[patch]` cross-story-contract: multilingual uniform revoked batch — `_respond` now names every language present
  - `[low]` `[patch]` cross-story-contract: mixed revoked and invalid batch — tests added for a uniform and a mixed revoked batch
  - `[low]` `[patch]` cross-story-contract: keyed MCP 429 alone — the keyed body is now validated against the closed schema, on the API and as MCP data
  - `[low]` `[patch]` cross-story-contract: keyed MCP 429 inside a partly successful batch — the keyed body is now validated against the closed schema, on the API and as MCP data
  - `[low]` `[reject]` cross-story-contract: MCP 503 from a failed lookup — built by the same line as the counter's 503, whose exact body is tested
  - `[low]` `[reject]` cross-story-contract: MCP 503 from failed billing — built by the same line as the counter's 503, whose exact body is tested
  - `[low]` `[reject]` cross-story-contract: mixed batch with a billing failure — calls are answered one by one and the existing batch tests cover a failing member
  - `[low]` `[reject]` cross-story-contract: header-only CSV — the header row is written unconditionally and is asserted for full exports
  - `[low]` `[patch]` cross-story-contract: replay of an empty file — test added
  - `[low]` `[reject]` cross-story-contract: export through the host to replay — both sides are tested against the same documented format; a shared fixture would couple a shell script to the Django tests
  - `[low]` `[patch]` cross-story-contract: purge output with an exact count — the command is now tested with an exact count

### 2026-12-27 — Review pass (follow-up)
- verdicts: 29 findings — high 0, medium 13, low 14, false 2, maybe-false 0
- findings:
  - `[medium]` `[patch]` blind-hunter: step 0 run again after a partial restore replaces the revocations file with the restored database's — confirmed: the README's `mv` had no check, unlike `monitor.sh`; the replay and `restore_check` then pass and a revoked key works. Step 0 now merges into the file and never drops a line it holds; a note tells a restarted runbook to skip the deletion ledger export
  - `[medium]` `[patch]` blind-hunter: a second pass through step 5 overwrites the retained volume copy and the final backup — confirmed from the runbook text; the restart note now says to keep those of the first pass
  - `[medium]` `[patch]` blind-hunter: a missing revocations file skips the replay without a word — `[ -f ] &&` printed nothing; the replay now runs without that test, so a missing file fails with an error, and step 9 says what to do
  - `[medium]` `[patch]` blind-hunter: revoking a key does not tell the owner to copy it to the host — the README now gives the two existing commands that copy it to the host and off-site at once
  - `[low]` `[reject]` blind-hunter: while `monitor.sh` refuses the export, the two purges after it do not run — needs the timer to run on a restored database before the replay, which the runbook forbids; the unit fails and alerts, and the prefill alert fires after 36 hours. Reordering would hide nothing worth the change
  - `[low]` `[patch]` blind-hunter: a restore also reverts quota, name, contact and Ticket links — step 9 now says so
  - `[low]` `[reject]` blind-hunter: the restored id sequence lets a new key reuse the number of a lost one — needs a key issued in the hours between the backup and the loss; exports carry the name beside the number. Moving the sequence is new machinery
  - `[low]` `[reject]` blind-hunter: the owner cannot look up a key pasted into a Ticket — the list shows name and contact, and only the hash may be stored; a lookup by secret is a new admin feature for a rare case
  - `[low]` `[reject]` blind-hunter: a replay stub does not say whose key it was — the backup did not hold it, the key is already revoked and nothing remains to be done with it
  - `[medium]` `[patch]` blind-hunter: with the app down on an existing host, step 5 replaces a database that still holds the revocations — step 5 now reads them with one SQL statement first; a test runs that statement and compares it with the export
  - `[medium]` `[defer]` blind-hunter: name and contact reference of a key are kept for ever and are not in the deletion-on-request procedure — true; the spec settles that key rows are never deleted, but not what happens to the contact on a request. That is a policy decision for the owner, recorded in `deferred`
  - `[medium]` `[patch]` edge-case-hunter: step 0 run again on a restored, unreplayed database — same entry as the first row
  - `[medium]` `[patch]` edge-case-hunter: file absent or STATE wrong at the replay — same entry as the third row
  - `[low]` `[reject]` edge-case-hunter: an empty or stale file passes every check — step 0 and step 5 now refresh the file and cannot shrink it; the replay prints `entries=N`, and what is left is the residual risk that step 9 states
  - `[low]` `[reject]` edge-case-hunter: the superset refusal stops the purges — as the fifth row
  - `[low]` `[reject]` edge-case-hunter: standard input that is not UTF-8 gives a traceback — it exits non-zero before anything changes; the file is ASCII from this program
  - `[low]` `[reject]` edge-case-hunter: a mixed MCP batch answers 200 with `WWW-Authenticate` — carried: each member carries its own error; the header is only a hint and is allowed on any response
  - `[medium]` `[patch]` edge-case-hunter: claim: a restore reapplies revocations — same entry as the first row
  - `[medium]` `[patch]` verification-gap: step 0 overwrites the file with no guard and no test covers it — `test_monitor.sh` now takes step 0's commands from the README and runs them in sequence with `clear-sessions`: refresh, restored database (partly and wholly lacking), failed export, after the replay, no file
  - `[low]` `[patch]` verification-gap: the real export is never compared with the format the host accepts — a test now asserts the exact lines
  - `[low]` `[patch]` intent-alignment: divergence 1: the restore is tested only in parts — the sequence test above covers the file through the whole restore; a restore on a real host is still a pending wave-4 gate
  - `[medium]` `[patch]` intent-alignment: divergence 2: the manual path writes the same file without the protection — same entry as the first row
  - `[medium]` `[patch]` intent-alignment: divergence 3: nothing stops step 10 when the replay did not run — same entry as the third row
  - `[false]` `[reject]` intent-alignment: divergence 4: a revoked call in a mixed batch gets 200 — carried: a description; a batch has one HTTP status and each member carries its own error
  - `[false]` `[reject]` intent-alignment: divergence 5: the export lists only keys with usage — carried: a description; documented
  - `[low]` `[reject]` cross-story-contract: the 401 body is not validated against `AdmissionError` — carried: the exact body is asserted and the document declares the same two fields
  - `[low]` `[patch]` cross-story-contract: `monitor.sh` never receives the command's real output in a test — same entry as the format row above
  - `[low]` `[reject]` cross-story-contract: a mixed revoked batch puts `WWW-Authenticate` on a 200 — carried, as above
  - `[medium]` `[patch]` known gap (deferred by Story 20.8): the revocation export is not in the off-site backup — `backup.sh` now archives it, with the support deletion ledger, in `host-state.tar`; step 4 takes both from the newest run. Step 9 states the window that remains

## Design Notes

- **Revoked key:** the owner's decision of 2026-11-16 (401) overrides the older fallback text in the story, PRD and AD-23.
- **Billable vs admitted:** the published document calls only a calculation's answer "a result or a refusal"; the lists answer "the list". AD-23 and Epic 12 keep invocation counts and billable usage apart.
- **Order:** the usage unit is written after the answer is built and before it is sent. A later failure to deliver is still billed; that is accepted.
- **24 months** is an assumption (no document gives a period); it is one constant.
- **No key prefix is stored or shown:** only the hash is allowed, so keys are told apart by name and number.
- **Reloading the page that shows a secret** posts the form again and would issue a second key; the page says so.

## Verification

**Commands:**
- `uv run python manage.py makemigrations --check --dry-run` -- expected: no changes
- `uv run python manage.py public_api_openapi --check` -- expected: current
- `uv run python scripts/test_changed.py` -- expected: all pass (one run at a time, two workers)
- `bash deploy/tests/test_monitor.sh` (Git Bash) -- expected: passes, or fails only where it fails at the baseline for reasons of this machine

**Manual checks:**
- Read the diff for key material and for a log or message that could hold a key.

## Auto Run Result

Status: done

**Summary:** The owner issues, changes and revokes API keys in the Django admin, from an "API access" Ticket or on their own. A key sent as `Authorization: Bearer` replaces the free limit with its own hourly quota, on the API and MCP alike. Each calculation answered for it adds one unit to its UTC month, shown on the key's page and exported as CSV. A revoked key gets 401 "API key revoked" in the request's Locale; an unknown key gets the free limit. Revocations are copied to the host daily and replayed after a restore.

**Files changed:**
- `public_api/models.py`, `public_api/migrations/0002_apikey_usagecounter.py`; `support/models.py`, `support/migrations/0007_ticket_api_key.py` -- `ApiKey`, `UsageCounter` and the nullable `Ticket.api_key`; additive.
- `public_api/keys.py` (new) -- key format, lookup, usage, revocation, export, replay and purge.
- `public_api/admission.py`, `views.py`, `mcp.py`, `openapi.py`, `openapi.json` -- keyed admission, the 401 and keyed 429, billing, the published contract.
- `public_api/admin.py` and `public_api/templates/` (new), `support/admin.py` -- issue, the page that shows the secret once, change, revoke, usage, exports, the Ticket's link; a reply that holds a key is refused.
- `public_api/management/commands/` -- `export_api_key_revocations`, `replay_api_key_revocations`, `purge_api_usage`.
- `mawareeth/settings.py` -- `PUBLIC_API_USAGE_RETENTION_MONTHS = 24`.
- `deploy/monitor.sh`, `deploy/tests/test_monitor.sh`, `deploy/README.md`, `api/management/commands/restore_check.py` -- the daily copy and purge, the runbook, the restore line.
- `locale/*/LC_MESSAGES/django.{po,mo}`, `deferred-work.md` -- the 401 text in 8 languages, seven for native review.
- `public_api/tests/test_keys.py` (new), `test_mcp_client.py`, `test_openapi.py`, `test_prefill.py`, `base.py`, `support/tests.py` -- tests.

**Review:** 120 findings from five layers, run as one combined codex call (deep tier, diff over 60 kB). Distinct entries patched: high 0, medium 5, low 16. The medium ones: a run on a restored database could replace the revocations file with an older one; a planned rollback did not refresh that file; and three untested behaviours (no billing after an engine failure, revoking a key in use, replayed keys at the endpoints). Deferred: 1. Every rejected finding and its reason is in the Review Triage Log above.

**Follow-up review:** recommended, because five medium entries were patched. The unverified risk is the restore path: the refusal in `monitor.sh`, step 0 and the replay are tested apart, never as one restore on a host.

**Verification (after the patches):**
- `uv run python manage.py makemigrations --check --dry-run` -- exit 0, no changes.
- `uv run python manage.py public_api_openapi --check` -- exit 0, current.
- `uv run python scripts/test_changed.py` -- exit 0, 1984 tests OK, 3 skipped.
- `bash deploy/tests/test_monitor.sh` -- exit 0, passed; the promtool and amtool checks were skipped (not installed here).

**Not verified:** the admin pages in a real browser; a key through Cloudflare and Caddy; how hosted Claude and ChatGPT react to a 401; a real restore; the public API's p95 with a key (Story 20.8).

**Assumptions:** the quota is per hour, like the free limit; lists and the document use the quota but are not billed; usage is kept 24 months.

**Residual risks:**
- Refused calls count in the hour, so a raised quota may help only from the next full hour.
- A visitor who pastes a key into a Ticket has it stored there; the README says to revoke it.
- Revocations made since the last copy are lost if the host or its running app is lost.
- Usage written after a backup is lost in a restore.
- After a rollback to the previous image, keys are ignored: everyone has the free limit and nothing is billed.

### Follow-up review, 2026-12-27

Status: done

**Scope:** this story's own change (`488f7a58..3b87ced0`), judged against the code at `afe7bcf3`.

**Reviewer:** one combined read-only run of the five layers by a sonnet subagent, the last fallback: codex was at its usage limit, gemini refused an untrusted folder, hermes got a provider error (HTTP 404) and qwen's free model is no longer offered.

**Findings:** 29 (28 from the layers and the known gap): medium 13, low 14, false 2. Distinct entries patched: high 0, medium 5, low 3. Deferred: 1. The rejected findings and their reasons are in the Review Triage Log.

**Changed:**
- `deploy/README.md` -- step 0 merges into the revocations file instead of replacing it, and says what to skip when a restore is started again; step 4 takes the replay files from the newest backup; step 5 reads the revocations from the database when the app is down; the replay in step 9 fails loudly without its file; the remaining window is stated; revoking a key now ends with copying it off-site.
- `deploy/backup.sh` -- the host-state archive holds `api-key-revocations.tsv` and `support-deletions.tsv` when they exist.
- `deploy/tests/test_monitor.sh`, `deploy/tests/test_backup.sh`, `public_api/tests/test_keys.py` -- the restore sequence with the README's own commands, the archive and its extraction, the exact export lines and the runbook's SQL.

**Revocation backup gap: narrowed, not closed.** After the loss of the host, revocations made since the newest backup are lost; when an older dump than the newest is restored, also those made between the last daily copy and that backup. With healthy timers that is up to about 27 hours. Running `monitor.sh clear-sessions && backup.sh backup` after a revocation closes it for that key.

**Follow-up review:** not recommended: no high entry was patched.

**Verification:**
- `uv run python manage.py makemigrations --check --dry-run` -- exit 0, no changes.
- `uv run python manage.py public_api_openapi --check` -- exit 0, current.
- `uv run python scripts/test_changed.py --base HEAD` (before the commit, so only this pass's files) -- exit 0, 170 tests OK, 1 skipped.
- `bash deploy/tests/test_monitor.sh` -- exit 0, passed. The first run failed in the new sequence test, whose Docker stub did not answer `docker compose exec`; the test was corrected.
- `bash deploy/tests/test_backup.sh` -- exit 0, passed.

**Not verified:** a real restore, and a real Restic archive with the new files (the tests stub Restic and Docker); file modes and symlinks in the shell tests (this filesystem cannot hold them); the promtool rule tests (not installed here).
