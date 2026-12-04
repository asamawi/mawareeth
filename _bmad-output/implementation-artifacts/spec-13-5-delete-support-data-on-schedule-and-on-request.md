---
title: 'Story 13.5: Delete support data on schedule and on request'
type: 'feature'
created: '2026-12-04'
status: 'done'
baseline_revision: '3c076b540652c8abe92cb0553c6d560d4f2fde30'
review_loop_iteration: 0
followup_review_recommended: true
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-13-context.md'
warnings: ['multiple-goals', 'oversized']
deferred: []
---

<intent-contract>

## Intent

**Problem:** Support Tickets, their messages, outbox payloads and Contact abuse windows are currently kept forever. A visitor cannot get their Ticket deleted, and a backup restore would bring deleted Tickets back.

**Approach:** Add one deletion path, `support/deletion.py`. It locks the Ticket, writes an opaque ledger row, and deletes the Ticket with everything that cascades from it. Three things use it:
- a bounded daily `purge_support_data` command for closed Tickets 12 months after closing, which also clears sent-mail payloads, old Contact windows and old ledger rows;
- an owner workflow in `/admin/` for deletion requests, verified either because the request came from the Ticket's own email or by a confirmation link sent to that address;
- a ledger export and replay that the restore runbook applies after a restore.

## Boundaries & Constraints

**Always:**
- **One deletion path.** `delete_ticket(pk, reason, requested_at=None)` runs in one `transaction.atomic()`. It does `select_for_update` on the Ticket and returns `False` if the Ticket is gone. Otherwise it creates `TicketDeletion(token_hash=sha256_hex(reply_token), number, reason, requested_at, deleted_at=now)` and then calls `ticket.delete()`, which removes the Ticket's messages, outbox rows, reply token and `inbound_key` dedupe data. Inbound store and `queue_message` already lock the same row, so a concurrent inbound email or reply either commits first and is deleted too, or finds no Ticket (13.4 `unknown_recipient`). An in-flight send's `_finish` then updates 0 rows (`skipped`), and a pending `on_commit` delivery claims nothing. Log only `support deletion outcome=deleted reason=<retention|request> ticket=<n>`.
- **Ledger** (`support.TicketDeletion`): `token_hash` CharField(64, unique), `number` BigIntegerField, `reason` (`retention`|`request`), `requested_at` (null), `deleted_at`. It holds no email, body, topic, locale or case link. Rows are pruned after `SUPPORT_DELETION_LEDGER_DAYS = 400`, which is longer than the oldest kept backup (Restic keeps 6 monthly).
- **Retention.** A Ticket is purged when `state='closed'` and `closed_at <= months_before(now, SUPPORT_CLOSED_TICKET_RETENTION_MONTHS=12)`, re-checked under the lock. A calendar month back from 29 Feb lands on 28 Feb. Open Tickets, Tickets with `closed_at` null and Tickets not yet due remain. Times are UTC. Running it twice is a no-op.
- **`purge_support_data`** (`--limit` default 500 Tickets, `--max-seconds` default 240) does five things in order:
  1. purges due Tickets, one transaction each;
  2. sets `body=''` on `Outbox` rows with `status='sent'` and `sent_at <= now - SUPPORT_SENT_PAYLOAD_DAYS (30)` (rows that are pending, sending or failed are never touched, and `message_id` stays for threading);
  3. deletes `metrics.RateWindow` rows with `scope='contact'` and `window_start < now - SUPPORT_CONTACT_WINDOW_HOURS (2)`;
  4. prunes the ledger;
  5. turns `link_sent` requests whose link has expired into `unverified`, clearing their token hash.

  It prints one line, `support_purge tickets=N payloads=N windows=N ledger=N links=N`. A `DatabaseError` raises `CommandError('database unreachable: <ExceptionClass>')`. All periods are settings constants in the support block of `settings.py`.
- **Request workflow (admin).** New Ticket fields: `deletion_request` (`''`|`unverified`|`link_sent`), `deletion_requested_at`, `deletion_token_hash` (CharField 64, null, unique, editable=False) and `deletion_link_expires_at`. `TicketAdminForm` gains a non-model `deletion` ChoiceField:
  - `record_unverified` sets `unverified` and keeps the first `deletion_requested_at`.
  - `send_link` creates `token = secrets.token_urlsafe(32)`, stores its sha256 and an expiry `now + SUPPORT_DELETION_LINK_DAYS (7)`, sets `link_sent` and `deletion_requested_at` if empty, and queues a `notice` through `queue_message`. The email body is rendered under `translation.override(ticket.locale)` and holds the link `request.build_absolute_uri(f'/{locale}/support/delete/') + '#' + token`. The stored `TicketMessage.body` is the same text with the link replaced by `[link]`, so the database never holds the raw token. Only the outbox body holds it, and it is cleared after delivery plus 30 days.
  - `delete_verified` deletes now (`reason='request'`). Its label says the request came from this Ticket's own email address.

  Choosing a deletion action together with a reply is a form error. After `delete_verified`, the change view redirects to the changelist with a success message and never renders the deleted object. The list adds `deletion_request` and `deletion_requested_at` to `list_display` and `list_filter`. `TicketDeletion` gets a read-only, owner-only admin (no add, change or delete; `token_hash` hidden).
- **Confirmation endpoint.** `POST /api/v1/support/deletion/confirm/` is an `ApiView` with `permission_classes=[CsrfProtectedWrites]` and a new `ClientThrottle` scope `support_deletion` at `20/hour` (added to `DEFAULT_THROTTLE_RATES`). It reads JSON `{"token": str}` of at most 200 characters. If the token's hash matches a `link_sent` Ticket whose link has not expired, it calls `delete_ticket(reason='request', requested_at=...)` and returns 200 `{"deleted": true}`. Every other case (unknown, expired, already used or malformed) returns 404 `{"error": "invalid"}` without saying which. A `DatabaseError` returns 503 `{"error": "unavailable"}` with `Retry-After: 30`. The view sets no cookie of its own and never logs the token.
- **Confirmation page** `/<locale>/support/delete/`, modelled on `invite-view.tsx`:
  - It takes the token from `location.hash` and then strips the hash with `history.replaceState`.
  - It shows a heading, an explanation and one button. GET never deletes, so link scanners cannot confirm.
  - The POST goes through `write()` from `api/case.ts`.
  - It shows a deleted, invalid/expired (with a Contact link) or retryable error state. A missing token shows the invalid state.
  - `robots.ts` disallows `/<locale>/support/` and `seo.test.ts` is updated to match.
- **Replay outside the backup.** `export_support_deletions` prints one line per ledger row: `<token_hash>\t<number>\t<reason>\t<deleted_at as YYYY-MM-DDTHH:MM:SSZ>`. `replay_support_deletions` reads the same format from stdin and validates every line before acting. Any malformed line aborts with `CommandError` and changes nothing. It inserts missing ledger rows (`ignore_conflicts`), deletes every Ticket whose `SHA256('reply_token')` (`django.db.models.functions.SHA256`) is listed, through the same cascade, and prints `support_replay entries=N deleted=N`. Running it again is safe.
- **Schedule and host copy.** `deploy/monitor.sh cmd_clear_sessions` (the daily timer) runs `purge_support_data` and then `export_support_deletions` after `purge_metric_markers`, with the same timeout and failure pattern. It checks every export line against `^[0-9a-f]{64}\t[1-9][0-9]{0,18}\t(retention|request)\t[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$` (empty output is valid), then writes `$state_dir/support-deletions.tsv` atomically with mode 0600. A failure leaves the old file untouched and exits 1.
- **Runbook** (`deploy/README.md` manual restore runbook):
  - New step 0, for a data rollback while the app still runs: refresh the export from the live database into `$STATE/support-deletions.tsv`.
  - Step 1 also stops `mawareeth-support-outbox` and `mawareeth-clear-sessions` (timer and service).
  - Step 9 runs `replay_support_deletions < "$STATE/support-deletions.tsv"` in the routed slot right after `restore_check` and requires exit 0.
  - Step 10 restarts those timers only after the replay.
  - It states that on a rebuilt host the ledger file is lost with the host, so deletions made after the chosen backup cannot be replayed (a residual risk).

  A new section, "Support data retention and deletion", documents the periods, the commands, the admin workflow, what deletion cannot retract (mail already handed to SMTP, the visitor's mailbox, WhatsApp chats, Brevo's own copies, which are a recorded retention question) and the privacy facts. The line at `:876` is updated to say that sent payloads are cleared after 30 days.
- **Privacy facts handoff.** The README section lists the facts for the legal page owner: closed Tickets are kept 12 months after closing; deletion on request is done within 30 days; requests go through Contact or by replying to the Ticket email; a request is honoured only from the Ticket's own email or after confirming a link sent to it; email goes through Brevo; WhatsApp chats stay in WhatsApp. A web test asserts that every locale's published privacy text has a support-Ticket statement containing `12` and `30`. The current text is future-tense and does not name the channel, so `deferred-work.md` records a hand-off to the Epic 12 legal-page owner. This story does not edit the privacy text.
- **Strings.**
  - The link email msgid is "We received a request to delete Ticket %(number)s and all its messages. To confirm, open this link and press the button: %(link)s\n\nThe link works for 7 days. If you did not ask for this, ignore this email and nothing will be deleted." It gets ar/en/fr entries in `locale/*/LC_MESSAGES/django.po`, compiled with `uv run python manage.py compile_catalog`.
  - The admin labels are lazy-translated, English only.
  - The page strings go in `web/src/i18n/messages.ts` (type plus ar/en/fr) under `supportDeletion`, and `npm run i18n` must pass.
  - The AI-drafted ar/fr text is listed in `deferred-work.md` under `## Story 13.5`.

**Never:**
- No public self-service deletion portal or request form beyond the confirmation page. No deletion from an unverified request. No GET that deletes.
- No new process, container, thread or timer: reuse the clear-sessions timer and `support.outbox`.
- No import from `engine`, `calc`, `presentation` or `api.case_commands` in `support`. No change to existing msgstrs or to the privacy text. No alerts (that is 13.6).
- Never purge `pending`, `sending` or `failed` outbox rows of a retained Ticket. Never put emails, bodies, tokens or token hashes in logs.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Retention due | Closed 12 months + 1 s ago, with messages, a sent outbox row and a pending outbox row | Ticket, messages and both outbox rows gone; ledger row `retention` | — |
| Not due / open | Closed 11 months ago; open Ticket closed and then reopened (`closed_at` null) | Both kept | — |
| Repeat run | Run purge twice | Second run deletes nothing | — |
| Reopened under lock | Ticket due, reopened before its row is locked | Kept (re-check under lock) | — |
| Payload | Sent 31 days ago / sent 29 days ago / failed 40 days ago | Only the first has its body cleared; `message_id` and status kept | — |
| Windows | `contact` window 3 h old; `contact` window 30 min old; other scope 3 h old | Only the first deleted | — |
| Verified admin delete | Owner chooses `delete_verified` on an open Ticket | Ticket deleted, ledger `request` with `requested_at`; redirect to changelist | — |
| Unverified | Owner chooses `record_unverified` | Nothing deleted; state `unverified` with time | — |
| Link sent | Owner chooses `send_link` | Outbox email in the Ticket locale with `/en/support/delete/#<token>`; stored message shows `[link]`; DB holds only the hash | — |
| Link confirm | POST the valid token with CSRF | 200; Ticket gone; second POST → 404 | — |
| Link expired / wrong | Token past expiry, unknown or malformed | 404 `invalid`; nothing deleted; purge marks an expired link `unverified` | — |
| Reply + delete | Reply text and a deletion action together | Form error; nothing sent or deleted | — |
| Concurrent inbound | Inbound for the token after deletion | 13.4 `unknown_recipient`; nothing recreated | — |
| In-flight send | Row claimed `sending`, Ticket deleted, then `_finish` runs | `skipped`; no row recreated; `first_reply_at` untouched | — |
| Replay | Restored DB has a Ticket listed in the export | Ticket and its pending outbox gone; ledger row reinserted; re-run deletes 0 | Malformed line → CommandError, nothing changed |
| DB down | `DatabaseError` in purge or confirm | CommandError naming only the class / 503 + Retry-After | — |

</intent-contract>

## Code Map

- `support/models.py` -- `Ticket` (`reply_token` 32 hex unique, `state`, `closed_at`), `TicketMessage` (CASCADE to Ticket), `Outbox` (OneToOne CASCADE to TicketMessage; `status`, `sent_at`, `body`). Add the Ticket deletion fields and the `TicketDeletion` model.
- `support/migrations/0003_inbound_key_and_message_kinds.py` -- latest; the new `0004_*` depends on it (`uv run python manage.py makemigrations support`).
- `support/replies.py:13-33` `queue_message(ticket, text, kind)` -- add an optional `stored_text` (defaults to `text`) that is used for `TicketMessage.body`, while `Outbox.body` keeps `text`. It already locks the Ticket row.
- `support/outbox.py:76-91` `_finish` -- guarded `update` by pk and claim token, so a deleted row yields `SKIPPED`. Leave it unchanged and test the race.
- `support/inbound.py` -- `store_item` locks by `reply_token` and returns `unknown_recipient` for a missing Ticket. Reuse its `_TooLarge`/bounded-read idea only if needed; the confirm body is tiny (read at most 1 KiB).
- `support/admin.py` -- `TicketAdminForm` (`reply`, `opened_state`), `TicketAdmin.save_model` (state, then `queue_reply`), `get_fields`, `list_display`, `list_filter`, owner-only permissions via `metrics.admin.is_owner`. Add `deletion`, run the deletion in `save_related` after `super()`, and override `response_change`.
- `support/views.py:88-113` -- the `TicketCreateView` pattern (CSRF permission, `_unavailable()`). **New** `support/deletion.py` holds `delete_ticket`, `purge`, `months_before`, `export_lines` and `replay` (pure functions that can be unit-tested), and `support/deletion_views.py` (or the end of `views.py`) holds `DeletionConfirmView`.
- `support/management/commands/send_support_outbox.py` -- the shape for the new `purge_support_data`, `export_support_deletions` and `replay_support_deletions` commands (`CommandError` on `DatabaseError`, one output line).
- `metrics/models.py:36` `RateWindow` (`scope`, `window_start`); `support/views.py:138` uses scope `'contact'`.
- `metrics/management/commands/purge_metric_markers.py` -- an existing retention command, called from monitor.sh.
- `api/urls.py:51-54` -- add `support/deletion/confirm/` before the catch-all. `api/tests.py` `ApiRoutingTests` requires an `ApiView` subclass. `api/throttling.py` `ClientThrottle`. `mawareeth/settings.py:353-355` `DEFAULT_THROTTLE_RATES`, `:404-426` support settings block.
- `api/invites.py:25` -- the `request.build_absolute_uri(f'/{language}/invite/') + '#' + token` link pattern.
- `deploy/monitor.sh:404-420` `cmd_clear_sessions` (docker exec with timeouts, `install_fail`), `atomic_write <file> <mode> <content>`, and the header comments at `:21-60` that list what the script touches (update them). `deploy/tests/test_monitor.sh:1694-1748` -- the clear-sessions tests and the docker stub (`docker-exec-output` is printed for every exec). Add the new `need` lines plus valid, empty and malformed export cases (mode 600, file kept unchanged on failure).
- `deploy/README.md:519-600` restore runbook (steps 1, 9, 10), `:620` clear-sessions bullet, `:876` failed-row note.
- `web/src/app/[locale]/invite/{page.tsx,invite-view.tsx,invite-view.test.tsx}` -- the token-in-hash and explicit-button pattern, plus its tests. `web/src/api/support.ts` -- add `confirmDeletion(signal, options, token)` using `write()`. `web/src/i18n/messages.ts:44-45` (type) and the ar `:391`, en `:771` and fr `:1152` blocks; `contact` path helpers in `web/src/i18n/paths.ts`. `web/src/app/robots.ts` `privatePages`; `web/src/seo/seo.test.ts:61`.
- `web/src/i18n/public-pages.ts:743` (en), `:1111` (fr) and the ar equivalent -- the current support-Ticket privacy bullet ("12 months", "30 days"). It is read-only here.
- `support/tests.py` -- `SupportCase`, `TicketAdminTests.make_ticket` (`:553-582`), `OutboxTests`, `InboundTests` (helpers for posting inbound items).
- `locale/{ar,en,fr}/LC_MESSAGES/django.po`; `calc/tests.py` checks that the compiled `.mo` files match the `.po` files.
- `_bmad-output/implementation-artifacts/deferred-work.md:831` -- the `## Story 13.4` entry format.

## Tasks & Acceptance

**Execution:**
- `support/models.py` + `support/migrations/0004_*.py` -- Ticket deletion-request fields and the `TicketDeletion` ledger -- the schema this story owns.
- `mawareeth/settings.py` -- `SUPPORT_CLOSED_TICKET_RETENTION_MONTHS`, `SUPPORT_SENT_PAYLOAD_DAYS`, `SUPPORT_CONTACT_WINDOW_HOURS`, `SUPPORT_DELETION_LEDGER_DAYS`, `SUPPORT_DELETION_LINK_DAYS`, and the throttle rate `support_deletion` -- documented retention settings.
- `support/deletion.py` (**new**) -- `delete_ticket`, `months_before`, `purge`, `export_lines`, `replay`, `issue_link`, `confirm_link` -- one deletion path.
- `support/replies.py` -- `stored_text` parameter and `queue_deletion_link(ticket, link)` -- the link email through the outbox.
- `support/management/commands/{purge_support_data,export_support_deletions,replay_support_deletions}.py` (**new**) -- scheduled cleanup, export and replay.
- `support/admin.py` -- deletion choice, `save_related` deletion, `response_change`, list columns and filter, read-only `TicketDeletion` admin -- the owner workflow.
- `support/views.py` (or a new module) + `api/urls.py` + `api/throttling.py` -- `DeletionConfirmView` -- link confirmation.
- `web/src/api/support.ts`, `web/src/app/[locale]/support/delete/{page.tsx,deletion-view.tsx,deletion-view.test.tsx}` (**new**), `web/src/i18n/messages.ts`, `web/src/app/robots.ts`, `web/src/seo/seo.test.ts` -- the confirmation page.
- `web/src/i18n/privacy-support-facts.test.ts` (**new**) -- the published privacy text states the 12-month and 30-day facts in every locale.
- `deploy/monitor.sh` + `deploy/tests/test_monitor.sh` -- purge and export in clear-sessions, the host ledger file and its tests.
- `deploy/README.md` -- the retention section, the runbook steps and the privacy facts.
- `locale/*/LC_MESSAGES/django.po` + `.mo`; `deferred-work.md` `## Story 13.5` (native review of the ar/fr email and page strings; privacy text hand-off; ticket-number sequence reuse after a restore, for 13.6).
- `support/tests.py` -- **new** `DeletionTests`, `PurgeTests`, `DeletionAdminTests`, `DeletionConfirmTests` and `ReplayTests`, covering every row of the I/O matrix. They also assert that no log captured from `mawareeth.support` contains the email, the token or the body, and that the confirm response sets no `Set-Cookie` other than CSRF.

**Acceptance Criteria:**
- Given an owner in `/admin/` sends a deletion link for an open Ticket, when the visitor opens the emailed `/<locale>/support/delete/#<token>` page and presses the button, then the Ticket and all its messages and outbox rows are gone, the ledger holds one `request` row without content, and the admin list no longer shows the Ticket.
- Given closed Tickets of various ages, when `uv run python manage.py purge_support_data` runs, then exactly the due ones are deleted and it prints the `support_purge ...` line.
- Given an export taken after deletions and a database reset to before them, when `replay_support_deletions` reads the export, then the deleted Tickets are gone again and no pending outbox row of theirs remains.
- Given `uv run python manage.py makemigrations --check --dry-run`, when run, then it reports no changes.

## Spec Change Log

## Review Triage Log

### 2026-12-04 — Review pass
- layers: blind-hunter, edge-case-hunter, verification-gap, intent-alignment, cross-story-contract, run as one combined read-only codex call (deep tier, diff 98 kB). Patches re-engaged the step-03 sonnet implementation subagent (more than 3 files).
- verdicts: 46 findings — high 0, medium 5, low 36, false 5, maybe-false 0
- findings:
  - `[medium]` `[patch]` (blind) Runbook step 0 exports the ledger before writers stop, so a deletion confirmed in between returns after rollback — step 0 now stops Caddy and the support/clear-sessions timers and services first, then exports from the still-running app, then step 1 stops the app slots.
  - `[low]` `[patch]` (blind) Rebuilt-host replay redirects a file that no longer exists — step 9 replays only when `$STATE/support-deletions.tsv` exists, otherwise skips and records the residual risk.
  - `[low]` `[reject]` (blind) The edge opens before replay, so a late inbound reply can land on a restored, deleted Ticket — replay deletes it minutes later with everything it gained; isolating the restored database from the edge is new runbook machinery, and 13.6 rehearses recovery.
  - `[low]` `[reject]` (blind) A Ticket closed on 29 Feb is purged one day after its clamped anniversary — the spec fixes the 28 Feb clamp; one day late once in four years is negligible.
  - `[false]` `[reject]` (blind) Direct delete trusts the owner's selection — this is the owner-decided verification path (2026-11-16): the owner attests the request came from the Ticket's own address. The label says exactly that.
  - `[false]` `[reject]` (blind) No overdue indicator for unverified requests past 30 days — an unverified request is owed no deletion (an unverified request deletes nothing). Requests are listed and filterable by `deletion_request` and `deletion_requested_at`.
  - `[medium]` `[patch]` (blind) The in-flight test never reaches SMTP — grouped with the claimed-send row below: `send_claimed` re-checks the claim before `_send`, and the test now runs claim, delete, `send_claimed` and asserts nothing is sent.
  - `[low]` `[reject]` (blind) The TSV drops `requested_at` — the spec fixes the export format. A replayed row loses only its audit timestamp, and the deletion itself is still reapplied.
  - `[low]` `[patch]` (blind) Any HTTP 200 counts as "deleted" — `confirmDeletion` requires `deleted === true` in the body; test added.
  - `[low]` `[patch]` (blind) Reloading the page loses the token — kept in sessionStorage as invite-view does; reload test added.
  - `[low]` `[reject]` (blind) The privacy test accepts any 12 and 30 numerals — matches the spec's check. The text belongs to the Epic 12 owner, and its wording hand-off is in deferred-work.
  - `[low]` `[patch]` (edge) A lone-surrogate token gives a 500 — tokens outside `[A-Za-z0-9_-]{1,200}` are rejected before hashing; tests cover `\ud800`, a space and a slash.
  - `[low]` `[reject]` (edge) `_finish` (outbox then Ticket) and deletion (Ticket then outbox) take locks in opposite order — PostgreSQL resolves the rare deadlock by aborting one side. Confirm returns a retryable 503 and purge retries the next day, and a deleted row cannot be resent; reordering `_finish` adds lock logic to the sender.
  - `[medium]` `[patch]` (edge) Deletion after claim but before SMTP still sends the content — `send_claimed` checks that the row still exists with its claim token before `_send`, and returns `skipped` otherwise.
  - `[low]` `[reject]` (edge) The admin ignores `False` returns when a Ticket vanished mid-save — that needs a concurrent deletion of the same Ticket during the owner's save; adding branches is not worth it.
  - `[low]` `[reject]` (edge) A negative `--limit` or non-finite `--max-seconds` — operator-only input, and the timer passes the defaults.
  - `[low]` `[reject]` (edge) The deadline is checked only between Tickets — the auxiliary steps are single bulk statements, and the timer has its own outer timeout.
  - `[low]` `[reject]` (edge) An expired link keeps its `deletion_link_expires_at` — cosmetic; the spec clears only the hash, and the value shows when the link lapsed.
  - `[low]` `[reject]` (edge) Reissuing a link while the old email is pending can deliver a stale link — the stale link shows "invalid or expired" and the newer email arrives too; superseding outbox rows adds machinery.
  - `[false]` `[reject]` (edge) An export line could be well-shaped but impossible — the export is produced by `export_lines` from DB datetimes and BigInt numbers, which always parse.
  - `[low]` `[reject]` (edge) A directory sync failure after rename reports failure — pre-existing `atomic_write` behaviour shared with every metrics file.
  - `[medium]` `[patch]` (edge) A deletion between the live export and the writer stop is lost — same group and fix as the blind runbook-order row.
  - `[low]` `[reject]` (edge) Public routing before replay — same as the blind edge-before-replay row.
  - `[low]` `[patch]` (edge) The missing ledger file on a rebuilt host — same group and fix as the blind rebuilt-host row.
  - `[low]` `[patch]` (edge) Reload loses the token — same group and fix as the blind reload row.
  - `[low]` `[reject]` (edge) A lost success response, then retry, shows "invalid" — the Ticket is deleted, as the visitor asked; distinguishing this needs server state for used tokens.
  - `[low]` `[reject]` (edge) A per-worker throttle cache allows 20 per worker — the same pattern every DRF throttle in the project uses, and a 256-bit token makes guessing moot.
  - `[false]` `[reject]` (edge claim) Direct delete accepts owner selection alone — same refutation as the blind owner-trust row.
  - `[low]` `[reject]` (edge claim) The privacy check uses numerals only — same as the blind privacy row.
  - `[low]` `[patch]` (edge claim) No test joins the emailed link to the confirm endpoint — the admin test now extracts the token from the email (`/fr/support/delete/#`) and POSTs it with CSRF to the endpoint, which deletes the Ticket; the web test asserts the URL.
  - `[low]` `[patch]` (verification-gap) The emailed link never reaches the real endpoint in a test — same group and fix as the row above.
  - `[medium]` `[patch]` (verification-gap) The in-flight outbox test skips SMTP — same group and fix as the claimed-send row.
  - `[low]` `[patch]` (verification-gap) The purge cutoff is derived from production code — `test_fixed_clock_cutoff` uses literal 2025-06-15 11:59:59 / 12:00:01 closures against `now=2026-06-15 12:00`.
  - `[low]` `[reject]` (verification-gap) No restore rehearsal joins export, writer stop and replay — the runbook order is fixed above. The shared-host rehearsal belongs to Story 13.6 (its ACs require deletion replay to be applied).
  - `[low]` `[reject]` (verification-gap) The privacy test does not tie the periods to their actions — same as the blind privacy row.
  - `[low]` `[reject]` (verification-gap other) Opposite lock order — same as the edge lock-order row.
  - `[false]` `[reject]` (intent-alignment) Readings "whole epic" vs "next backlog story" — descriptive; `epic 13` resolves to its next backlog story (13.5), as in 13.4's run; 13.6 and 13.8 stay in the backlog.
  - `[low]` `[patch]` (cross-story) `confirmDeletion` misreads status-only responses — the 200-without-`deleted` part is patched (same group as the blind 200 row). Showing the wait time for 403/429/503 is rejected: the visitor gets a retry state and a Contact link.
  - `[low]` `[reject]` (cross-story) The browser fixture for 503 has no `Retry-After` — the page shows a retry button and does not use the header.
  - `[low]` `[reject]` (cross-story) The CSRF 403 envelope is unexercised in the browser — standard DRF envelope; `write()` already re-fetches the session when the cookie is missing.
  - `[low]` `[reject]` (cross-story) The 429 envelope is unexercised — standard DRF throttle envelope, with no consumer field read.
  - `[low]` `[reject]` (cross-story) The 405 envelope is unexercised — framework default and no consumer; status is tested.
  - `[low]` `[reject]` (cross-story) The 406 envelope is unexercised — framework default; the only client always sends JSON Accept.
  - `[low]` `[reject]` (cross-story) The 415 envelope is unexercised — framework default and no consumer.
  - `[low]` `[reject]` (cross-story) The `?format=` 404 is unexercised — framework default and no consumer.
  - `[low]` `[reject]` (cross-story) The OPTIONS metadata is unexercised — framework default and no consumer.

## Design Notes

The replay identifier is `sha256(reply_token)`, never the Ticket number. A restore rewinds the Ticket sequence, so a number deleted after the backup can be reissued to a new visitor, and replaying by number would delete their Ticket. The reply token is random and unique, and its hash reveals nothing. The export lives in the host state directory, outside the database and outside `host-state.tar`, so a data rollback on the same host keeps it. Running the export from the daily timer bounds how much a broken database can lose, and runbook step 0 makes the export complete when the database can still be read.

Admin deletion sketch:

```python
def save_related(self, request, form, formsets, change):
    super().save_related(request, form, formsets, change)
    if form.cleaned_data.get('deletion') == 'delete_verified':
        deletion.delete_ticket(form.instance.pk, 'request', form.instance.deletion_requested_at or timezone.now())
        form.instance._support_deleted = True
```

## Verification

**Commands:**
- `uv run python manage.py makemigrations --check --dry-run` -- expected: "No changes detected".
- `uv run python manage.py test support mawareeth.tests api.tests.ApiRoutingTests calc.tests metrics --noinput --parallel 2 --exclude-tag slow` -- expected: pass (no `--keepdb`, because a migration is added).
- `uv run python manage.py compile_catalog` then `git status` -- expected: the `.mo` files are updated alongside the `.po` files.
- `cd web && npm run i18n && npm run typecheck && npm run lint && node --import ./src/test/loader.mjs --test "src/app/[locale]/support/**/*.test.tsx" src/seo/seo.test.ts src/i18n/privacy-support-facts.test.ts src/api/*.test.ts` -- expected: all pass.
- `bash deploy/tests/test_monitor.sh` -- expected: pass. If it cannot run on this Windows host at baseline either, record that and rely on CI.

## Auto Run Result

- Status: done.
- Summary: support data is no longer kept forever.
  - **Scheduled cleanup:** the daily `purge_support_data` command (run by the existing clear-sessions timer) deletes closed Tickets 12 months after closing. Each Ticket goes through one locked deletion path that writes an opaque ledger row (sha256 of the reply token, number, reason, times) and cascades to messages, outbox rows and dedupe keys. The command also clears sent-mail payloads after 30 days, removes Contact admission windows older than 2 hours, prunes ledger rows older than 400 days, and marks expired confirmation links unverified.
  - **Deletion on request:** owners handle requests in `/admin/`. They can record an unverified request (nothing is deleted), email a 7-day confirmation link that leads to the new `/<locale>/support/delete/` page (an explicit button, then a CSRF-protected throttled POST), or delete at once when the request came from the Ticket's own address.
  - **Restores:** the daily timer exports the ledger to a host file outside the database, and the restore runbook replays it before support processing resumes.
  - **Privacy facts:** documented in the README and handed off to the Epic 12 legal-page owner.
- Deviation from spec: replay hashes reply tokens in Python instead of with Django's `SHA256`. On PostgreSQL that function needs the `pgcrypto` extension, which is not installed. Matching is still by token hash, never by number.
- Files changed:
  - `support/models.py`, `support/migrations/0004_ticket_deletion.py` -- Ticket deletion-request fields; the `TicketDeletion` ledger.
  - `support/deletion.py` (new) -- `delete_ticket`, `months_before`, `purge`, request helpers, `confirm_link`, export, replay.
  - `support/deletion_views.py` (new), `api/urls.py`, `api/throttling.py`, `mawareeth/settings.py` -- the confirm endpoint, the `support_deletion` throttle, the retention settings.
  - `support/management/commands/{purge_support_data,export_support_deletions,replay_support_deletions}.py` (new) -- cleanup, export, replay.
  - `support/admin.py` -- the deletion choice, reply/deletion exclusivity, redirect after delete, list columns and filters, read-only owner-only ledger admin.
  - `support/replies.py` -- `stored_text` and `queue_deletion_link` (the stored message shows `[link]`).
  - `support/outbox.py` -- `send_claimed` skips a row deleted after its claim.
  - `web/src/app/[locale]/support/delete/*` (new), `web/src/api/support.ts`, `web/src/i18n/messages.ts`, `web/src/app/robots.ts`, `web/src/seo/seo.test.ts`, `web/src/i18n/privacy-support-facts.test.ts` (new) -- the confirmation page, its strings, robots, the privacy-facts check.
  - `deploy/monitor.sh`, `deploy/tests/test_monitor.sh` -- purge and ledger export in clear-sessions, a validated atomic 0600 host file, tests.
  - `deploy/README.md` -- the retention and deletion section, privacy facts, restore runbook steps 0/1/9/10.
  - `locale/{ar,en,fr}/LC_MESSAGES/django.po` and `.mo` -- the confirmation-link email.
  - `support/tests.py` -- `DeletionTests`, `PurgeTests`, `DeletionAdminTests`, `DeletionConfirmTests`, `ReplayTests`.
  - `_bmad-output/implementation-artifacts/deferred-work.md` -- `## Story 13.5`: native review of the ar/fr strings, the privacy text hand-off, Ticket-number reuse after a restore.
- Review: 46 findings, 21 patched. They fall into 7 root-cause groups: 2 medium (runbook export order; a claimed send after deletion) and 5 low. 0 deferred. Rejected: 20 low (leap-day clamp, edge-before-replay window, lock-order deadlock, operator-input guards, the privacy numeral check, framework error envelopes with no consumer, and others, with reasons in the triage log) and 5 false.
- Follow-up review recommended: true. Two medium entries were patched. The specific unverified risks are:
  - the new `send_claimed` pre-send check narrows but does not close the window between that check and the SMTP handoff;
  - the reordered restore runbook (steps 0, 1, 9, 10) has not been rehearsed on a host. Story 13.6 must rehearse it.
- Verification after patches:
  - `makemigrations --check --dry-run`: No changes detected.
  - `manage.py test support mawareeth.tests api.tests.ApiRoutingTests calc.tests metrics --noinput --parallel 2 --exclude-tag slow`: Ran 483 tests, OK (skipped=1, the gunicorn test that needs Linux).
  - `compile_catalog`: the `.mo` files match the `.po` files.
  - `bash deploy/tests/test_monitor.sh`: passed (promtool/amtool absent, static checks only).
  - `npm run i18n`: ok for ar, en and fr.
  - `npm run typecheck`: exit 0. eslint on the changed web files: clean.
  - Web deletion-view, seo and privacy-facts tests: pass. The spec's `[locale]` glob matched nothing under node, so those test files were run by explicit path.
- Residual risks:
  - On a rebuilt host, deletions made after the chosen backup cannot be replayed (the ledger file is lost with the host).
  - Between `release.sh deploy` and the replay, an inbound reply can reach a restored, deleted Ticket until the replay removes it.
  - Ticket numbers can be reissued after a restore (logged for 13.6).
  - The published privacy text is still future-tense and does not name the request channel (hand-off to the Epic 12 owner).
  - The Arabic and French strings are AI-drafted.
