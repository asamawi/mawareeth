---
title: 'Story 13.6: Verify support delivery, alerts and recovery on the shared host'
type: 'feature'
created: '2026-12-04'
baseline_revision: '807dfc989c86d6969ffe781aea61bcb54b7cb5d1'
status: 'done'
review_loop_iteration: 0
followup_review_recommended: true
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-13-context.md'
warnings: ['multiple-goals', 'oversized']
deferred: []
---

<intent-contract>

## Intent

**Problem:** Support (Stories 13.1–13.5) can fail quietly. Today only two outbox series are published (failed rows, last successful run). Nothing shows a growing backlog, a webhook rejection spike (for example a wrong inbound secret after rotation), a cleanup timer that stopped, or Contact failing closed. Readiness ignores the support tables, `restore_check` does not look at support data, and a restore can reissue Ticket numbers that were deleted after the backup. No acceptance suite or release record ties delivery, alerts and recovery together.

**Approach:**
- Record redacted, low-cardinality support outcomes and durations in a small PostgreSQL counter table.
- Publish them, plus outbox backlog and cleanup freshness, through the existing node-exporter textfile path.
- Add four support alerts with runbooks, promtool rule tests, and a `monitor.sh support-drill` that fires each condition through the real operator route.
- Add the support tables to readiness and to `restore_check`, and make the deletion replay move the Ticket number sequence forward.
- Add backend acceptance tests and a Playwright UJ-5 Contact journey in ar, en and fr.
- Write a release evidence record that lists the host-only checks still unverified.

## Boundaries & Constraints

**Always:**
- Signal labels come from a fixed code vocabulary (`source`, `outcome`). Never record or print an email, Ticket content, Ticket number, Case data, reply token, MessageId, IP or secret path.
- Signals are operational, not product events. They do not use or write `metrics` FR-44 tables, models or `record.py`.
- A signal write never changes a request's answer. It is a separate savepoint with `SET LOCAL lock_timeout = '200ms'` (PostgreSQL only). Any error is swallowed and logged as `support signal outcome=unrecorded error=<class>`.
- Every new metric name, label value and threshold is documented in `deploy/README.md` as a configuration choice. None is described as a user-facing response SLA.
- Use the existing patterns: the `atomic_write` textfile files, the container-commands block in `monitor.sh`, the `alert_labels` promtool groups in `test_monitor.sh`, and the runbook anchors in the README.
- Migrations are additive (`support/migrations/0005_*`).

**Never:**
- No `prometheus_client`, no new HTTP metrics endpoint, no new process, container or thread. SMTP is not a readiness dependency (an outside SMTP outage must not take slots out of rotation; the outbox retries).
- No changes to user-facing text (no new translations). No new Locales, and no changes to Epic 8's registry or validator.
- Never push, merge, rebase, or edit existing alert expressions except to add the new rules.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Contact outcomes | created, replayed, invalid, rejected, rate_limited, unavailable, too_large | one `contact/<outcome>` count plus the duration | signal failure does not change the 201/4xx/503 |
| Inbound wrong secret | POST to `/support/inbound/<bad>/` | 404 as today; one `inbound/not_found` signal upsert; no Ticket, message or session query | signal error swallowed |
| Inbound valid | stored, duplicate, dropped items | request `inbound/accepted` and one `inbound_item/<stored|duplicate|dropped>` per item | 400/413/503 count `inbound/<invalid|too_large|unavailable>` |
| Outbox send | `send_claimed` | `outbox/<sent|retry|failed|skipped>` with the SMTP duration | — |
| Admin reply / deletion confirm | owner reply queued; confirm deleted/invalid/unavailable | `admin_reply/queued`; `deletion/<outcome>` | — |
| `support_metrics` | no signals in the last 60 minutes, empty outbox | prints the HELP/TYPE lines, `pending 0`, `oldest_pending_age_seconds 0`, no event series | `DatabaseError` → `CommandError('database unreachable: <class>')` |
| Backlog alert | oldest pending older than 2h for 10m, or more than 50 pending for 10m | `MawareethSupportOutboxBacklog` fires | silent below the thresholds |
| Webhook rejection alert | at least 20 inbound `not_found|invalid|too_large|unavailable` in the last hour, for 5m | `MawareethSupportWebhookRejections` fires | silent at 19 |
| Unavailable alert | any `contact|deletion|inbound` `unavailable` > 0 in the last hour, for 5m | `MawareethSupportUnavailable` fires | — |
| Cleanup stale | last successful clear-sessions run older than 36h | `MawareethSupportCleanupStale` fires (only while the series exists) | — |
| Support drill | `monitor.sh support-drill start backlog|rejections|unavailable|cleanup`, then `stop` | writes, then removes, `mawareeth-support-drill.prom` with a `drill="<condition>"` label so the matching alert fires; appends a history line on each | bad condition, or start while a drill is active → exit 2, nothing changed |
| Restore after deletions | backup restored, then ledger replayed | `restore_check` prints `support tickets=N pending=N failed=N ledger=N unreplayed=0 sequence_ok=1`; the next new Ticket number is greater than every ledger number | a Ticket whose token hash is in the ledger, or a sequence behind the ledger maximum → failure counted, exit 1 |

</intent-contract>

## Code Map

- `support/models.py` -- add `SupportSignal(window_start minute, source CharField(16), outcome CharField(16), count, duration_ms_total, duration_ms_max)`, unique on `(window_start, source, outcome)`. Latest migration is `0004_ticket_deletion.py`.
- **New** `support/signals.py` -- `SOURCES`/`OUTCOMES` vocabularies (reject unknown codes with `ValueError` in tests), `record(source, outcome, seconds=None)` doing a raw `INSERT ... ON CONFLICT DO UPDATE` modeled on `metrics/admission.py:35-53` `admit()` (count += 1, sum and max of ms), and `snapshot(now)` returning last-60-minute aggregates plus outbox `pending` (status pending or sending) and oldest pending age.
- `support/views.py:113-169` `TicketCreateView.post` and `handle_exception` (the 413) -- record each outcome with the duration from a `time.monotonic()` start (the replay path returns `_answer(existing, 200)` → `replayed`).
- `support/inbound.py:156-217` `InboundEmailView` -- `initial` raises `_NotFound` before anything is read. Record `not_found` in `handle_exception` (only the signal table), and record request and item outcomes in `post` and `_log` (`:141`).
- `support/outbox.py:94-106` `send_claimed` -- time `_send` and record the outcome. `support/admin.py` `save_model` reply path → `admin_reply/queued`. `support/deletion_views.py:14-44` → `deletion/<outcome>`.
- `support/deletion.py:72-94` `purge` -- also delete `SupportSignal` rows older than 2 days, and return `signals`. `support/management/commands/purge_support_data.py` prints `... links=N signals=N`.
- `support/management/commands/send_support_outbox.py` -- the shape for the **new** `support_metrics` command. It prints Prometheus text: `mawareeth_support_outbox_pending`, `mawareeth_support_outbox_oldest_pending_age_seconds`, `mawareeth_support_events_last_hour{source,outcome}`, `mawareeth_support_duration_seconds_last_hour_sum{source}`, `..._count{source}` and `..._max{source}`.
- `support/management/commands/replay_support_deletions.py` + `support/deletion.py` `replay` -- after replay on PostgreSQL, `SELECT setval(pg_get_serial_sequence('support_ticket','number'), GREATEST(max ticket number, max ledger number, 1))`. This closes the 13.5 "Ticket-number reuse after a restore" item.
- `mawareeth/ops_views.py:37-87` -- add `_support_ready()` (cheap `.exists()` on `Ticket`, `Outbox`, `SupportSignal`) to `_checks_pass`, and `"support": "ok"` to the ready JSON. Tests are in `mawareeth/tests.py:272-360`.
- `api/management/commands/restore_check.py` -- add the support line and failures from the matrix.
- `deploy/monitor.sh:457-499` `cmd_support_outbox` -- after `send_support_outbox`, run `support_metrics` in the same container. Validate every line with a strict regex (only the metric names above, label values `[a-z_]{1,16}`, numeric values) and write everything to `mawareeth-support.prom` in one `atomic_write`. A malformed line → `install_fail`, file unchanged.
- `deploy/monitor.sh:410-444` `cmd_clear_sessions` -- after the ledger write succeeds, `atomic_write "$textfile_dir/mawareeth-support-cleanup.prom" 0644` with `mawareeth_support_cleanup_last_success_timestamp_seconds <now>`. Its service needs `Environment=MAWAREETH_TEXTFILE_DIR` (see `sessions_service_content` `:449-455`; also update the `need` lines in tests).
- `deploy/monitor.sh` -- **new** `support-drill` subcommand inside the container-commands-free part (it only writes the textfile and `$drill_dir/support-drill-history`). Add it to usage `:813`, the dispatch `:811` and the header comment `:1-60`. Takes the monitor lock.
- `deploy/monitoring/mawareeth-alerts.yml:192-211` -- add the 4 rules after the existing support rules (`severity: warning`, `project: mawareeth`, `summary`, `description`, `runbook: 'deploy/README.md#runbook-<lowercase name>'`).
- `deploy/tests/test_monitor.sh` -- `:1175` `need "$alerts"` lines; `:1472-1484` promtool support groups (add fire/no-fire boundaries per new alert, including one with a `drill` label); `:1772-1800` support-outbox tests (docker stub output now includes `support_metrics` lines: valid, malformed, empty); clear-sessions tests `:1694-1748` (cleanup prom file written only on success); new support-drill tests.
- `deploy/README.md` -- `:653` Monitoring (metric list near `:687`), alerts table `:760-763`, runbooks `:920-930`, restore runbook `:519-611` (run `restore_check` and require `unreplayed=0 sequence_ok=1` before step 10 re-enables the outbox timer), and `:613` retention (signals kept 2 days).
- `support/tests.py` -- `SupportCase` (`:36`, a TransactionTestCase), `OutboxTests` (`:423`), `InboundTests` helpers (`:808-842`), `ReplayTests` (`:1500`). `:913` `test_wrong_absent_or_disabled_secret_is_404_for_every_method_without_touching_the_database` must become "touches only the signal table".
- `web/e2e/api.ts:36-130` -- `Stubs` and the `**/api/**` router; add `getContactMeta` and `postTicket` stubs. `web/src/api/support.ts` holds the URLs. `web/src/app/[locale]/contact/contact-form.tsx` is the page under test. `web/e2e/accessibility.spec.ts:16-21` `serious()` is the axe helper. Use `messages[locale]` from `web/src/i18n/messages.ts` for every expected string.

## Tasks & Acceptance

**Execution:**
- `support/models.py`, `support/migrations/0005_supportsignal.py`, `support/signals.py` (**new**) -- counter table and recorder.
- `support/views.py`, `support/inbound.py`, `support/outbox.py`, `support/admin.py`, `support/deletion_views.py` -- record outcomes and durations.
- `support/deletion.py`, `support/management/commands/{purge_support_data,replay_support_deletions,support_metrics}.py` -- signal retention, sequence advance, metrics command (**new**).
- `mawareeth/ops_views.py`, `api/management/commands/restore_check.py` -- readiness and restore checks.
- `deploy/monitor.sh`, `deploy/monitoring/mawareeth-alerts.yml`, `deploy/tests/test_monitor.sh` -- publish, alert, drill and their tests.
- `deploy/README.md` -- metrics, thresholds and cadence as configuration, runbooks for the 4 alerts, the support drill, restore steps, and a "Support release verification" section listing the host checks.
- `support/tests.py` -- **new** `SignalTests` (every matrix row; signal rows and `support_metrics` output contain none of the test email, token, body, Ticket number or secret; a signal DB error leaves the response unchanged), `SupportAcceptanceTests`:
  - two threads run `outbox.process()` while a Contact submission commits, and each row is sent exactly once;
  - an admission store failure gives 503 and no rows;
  - `settings.EMAIL_TIMEOUT == 10` and the SMTP backend's `get_connection().timeout == 10`;
  - with SMTP down then up, the retry sends with the same Message-ID, and `first_reply_at` is set once, by the reply only;
  - a duplicate inbound delivery after replay stores nothing new;
  - replay moves the sequence forward.
  Also `ReadinessTests` additions in `mawareeth/tests.py`, and restore_check support tests (in `support/tests.py` or `api/tests.py`).
- `web/e2e/support-contact.spec.ts` (**new**) -- the UJ-5 Contact journey (see the ACs).
- `_bmad-output/implementation-artifacts/epic-13-support-release-evidence.md` (**new**) -- the release evidence record (see Design Notes).

**Acceptance Criteria:**
- Given the stubbed API, when `web/e2e/support-contact.spec.ts` runs for ar, en and fr, then:
  - choosing "Question about my result" with no Case link and submitting shows the numbered acknowledgement;
  - a 400 field error, a 429 (the "try again after" text) and a 503 or network failure each keep the typed message and email and show the WhatsApp link;
  - the WhatsApp `href` is `wa.me` with that locale's greeting;
  - the form is completed with the keyboard only;
  - `dir="rtl"` holds for ar;
  - axe finds no serious or critical violations in light and dark;
  - at 320px width the page has no horizontal scroll.
- Given `uv run python manage.py support_metrics` after a mix of signals, when its output is fed to `promtool check metrics` style validation in `test_monitor.sh` via the docker stub, then `mawareeth-support.prom` holds the outbox gauges and the event series, and a malformed line leaves the file unchanged with exit 1.
- Given `promtool` is installed, when `bash deploy/tests/test_monitor.sh` runs, then each new alert fires at its threshold and stays silent below it, and a `drill`-labelled series fires it too.
- Given `GET /ready/` with the support tables present, then the JSON includes `"support": "ok"`; when a support table query fails, then 503 with no detail.

## Spec Change Log

## Review Triage Log

### 2026-12-04 — Review pass
- layers: blind-hunter, edge-case-hunter, verification-gap, intent-alignment, cross-story-contract, run as one combined read-only codex call (deep tier, diff 164 kB). Patches re-engaged the step-03 sonnet implementation subagent (more than 3 files).
- verdicts: 41 findings — high 0, medium 8, low 27, false 6, maybe-false 0
- findings:
  - `[medium]` `[patch]` (blind) Deletion replay can rewind the Ticket number sequence — `advance_sequence` now takes GREATEST(ticket max, ledger max, current last_value, 1) in one statement; test with a sequence ahead of every row.
  - `[low]` `[reject]` (blind) The unavailable alert gets no signal while PostgreSQL itself is down — the signal store and the admission store are the same database. When it is down, `/ready` fails on both slots and the public edge answers 503, which the Better Stack uptime probe alerts on. The support alert covers the case where only the support path fails closed.
  - `[medium]` `[patch]` (blind) The transaction-local lock_timeout leaks past the signal savepoint into later admin writes — `record` saves `current_setting('lock_timeout')` and restores it after the upsert; test inside an outer atomic block.
  - `[low]` `[patch]` (blind) A Contact insert failure raises with no signal — `post` records `contact/unavailable` with the elapsed time on any exception and re-raises; test added.
  - `[low]` `[reject]` (blind) Untimed 413 and pre-SMTP skips count in the duration count with 0 ms — both are rare. A separate timed-sample count adds a column and output series for a negligible skew of an operator-only average.
  - `[low]` `[patch]` (blind) Readiness does not probe TicketMessage and TicketDeletion — two `.exists()` probes added; the 503 test covers them.
  - `[low]` `[reject]` (blind) The cleanup alert cannot see a host whose first cleanup never succeeds — same documented "fires only while the series exists" pattern as `MawareethSupportOutboxStale`. A unit that fails is still covered by `MawareethSystemdUnitFailed`.
  - `[low]` `[reject]` (blind) The validator accepts a repeated `# TYPE` line — the only producer is `support_metrics`, which prints each family once; a whole-scrape uniqueness check is new machinery for output nothing generates.
  - `[low]` `[patch]` (blind) The backlog count and oldest age come from separate queries — one `aggregate(Count, Min)`.
  - `[low]` `[patch]` (blind) The backlog runbook looks for the drill label in `mawareeth-support.prom` — it now points to `mawareeth-support-drill.prom`.
  - `[low]` `[patch]` (blind) The drill history says "stopped" before the file is removed — the file is removed first, then the history line is written.
  - `[low]` `[patch]` (blind) `restore_check` loads every Ticket number into memory — it now uses database `Max` aggregates.
  - `[medium]` `[patch]` (edge) The sequence can be lowered below the current position — same group and fix as the blind sequence row.
  - `[medium]` `[patch]` (edge) A concurrent Ticket insert between the MAX read and setval can be overwritten — same group: a single statement that includes the sequence's own `last_value`.
  - `[false]` `[reject]` (edge) Replay can set the sequence to its maximum value — the target is the largest existing number, and a bigint sequence cannot be pushed to its maximum by real Ticket numbers.
  - `[medium]` `[patch]` (edge) A successful signal leaves a 200 ms lock_timeout on the admin transaction — same group and fix as the blind lock_timeout row.
  - `[low]` `[reject]` (edge) A database stall without a lock wait can delay the response — every request already depends on that database. Ticket and outbox work stalls the same way, and statement timeouts are a project-wide setting.
  - `[low]` `[patch]` (edge) A Ticket insert database error goes uncounted — same group and fix as the blind Contact row.
  - `[low]` `[reject]` (edge) Untimed events depress the average — same as the blind duration row.
  - `[low]` `[reject]` (edge) A signal bucket ahead of the reader's clock counts toward current alerts — writers and readers share one host clock; a future bucket needs clock skew inside one machine.
  - `[low]` `[patch]` (edge) Pending count and oldest age come from different queue states — same group and fix as the blind aggregate row.
  - `[low]` `[reject]` (edge) Repeated TYPE lines replace a good file — same as the blind validator row.
  - `[low]` `[reject]` (edge) A slow send plus metrics can exceed the unit's TimeoutStartSec — `send_support_outbox` stops claiming at `--max-seconds 240`, and each SMTP call is bounded at 10s. `support_metrics` is two small queries, which stays well inside the 420s unit timeout.
  - `[low]` `[reject]` (edge) A failing `date` leaves an undated drill history line — `date` is required up front with `require_command`. The line is an audit note, not state the drill relies on.
  - `[low]` `[patch]` (edge) History and active alert disagree when removal fails — same group and fix as the blind history row.
  - `[medium]` `[patch]` (edge claim) Replay can reissue a number — same group as the sequence rows.
  - `[low]` `[patch]` (edge claim) The shell fixture omits the duration count and max families — the fixture now carries every family with the command's exact HELP/TYPE text.
  - `[false]` `[reject]` (edge claim) The AC names `/ready/` but the route is `/health/ready/` — the AC's path is shorthand for the readiness view. The tests call the real route through `reverse`/the URL conf, and the fix would edit this spec.
  - `[medium]` `[patch]` (verification-gap) Replay's regression test misses a sequence already ahead — same group as the sequence rows; ahead-of-table test added.
  - `[low]` `[patch]` (verification-gap) The host validator never sees the command's real exposition — same group as the fixture row.
  - `[low]` `[patch]` (verification-gap) The rejected Contact branch can lose WhatsApp undetected — the rejected-response unit test now asserts the kept text and the link.
  - `[low]` `[patch]` (verification-gap) The wrong-secret test passes with zero writes — it asserts the exact `inbound/not_found` increment per variant, including the disabled secret.
  - `[low]` `[patch]` (verification-gap) Signal tests can flake at a minute boundary — the count helper sums across buckets, and the lock test pins `now`.
  - `[low]` `[patch]` (verification-gap) The missing-directory drill test exits on argument validation — it now runs `support-drill start backlog` and asserts the refusal and that nothing was written.
  - `[medium]` `[patch]` (verification-gap other) The restore runbook requires `restore_check` exit 0 before the replay that repairs it — step 9 now runs the replay first, then requires `restore_check` exit 0 with `unreplayed=0 sequence_ok=1`.
  - `[low]` `[patch]` (verification-gap other) The unavailable runbook says nothing was created — corrected: an inbound batch may store earlier items before a 503, and the retry stores each once.
  - `[low]` `[patch]` (verification-gap other) The Arabic e2e topic fixture omits "(API)" — copied the exact catalog msgstr.
  - `[false]` `[reject]` (intent-alignment) Readings "whole epic" vs "next story" vs "release complete" — descriptive. `epic 13` resolves to its next backlog story (13.6), as in the 13.4 and 13.5 runs. Host completion is recorded as `host: unverified` in the evidence record, which the story requires.
  - `[false]` `[reject]` (intent-alignment) 400% zoom is not covered — the 320 CSS px viewport test is the WCAG 1.4.10 reflow equivalent of a 1280 px window at 400% zoom.
  - `[false]` `[reject]` (cross-story) The 200 readiness envelope is not exercised through deploy fixtures — every consumer (release.sh probes, the Compose healthcheck, Caddy, Better Stack) reads only the HTTP status or the slot header, never the body. The added field cannot break them.
  - `[false]` `[reject]` (cross-story) The 503 envelope is not exercised through deploy fixtures — same: consumers act on the status only, and Django tests the exact redacted body.

## Design Notes

**Why a counter table:** the app has no Prometheus endpoint. Host metrics flow only through node-exporter textfiles that `monitor.sh` writes from `docker exec` output. A per-minute upsert table in the shared PostgreSQL works across workers and both slots, as `RateWindow` does. `support_metrics` sums the last 60 minutes, so every series is a gauge "in the last hour", and thresholds read naturally.

**Wrong-secret 404s are counted:** a mistyped or rotated Brevo secret drops every visitor reply silently, and that is the rejection spike most worth an alert. Story 13.4 kept that path database-free. This story adds exactly one bounded upsert on the signal table there (lock timeout 200ms, errors swallowed), and still nothing touches Tickets or sessions.

**Thresholds (configuration choices, documented):**
- The outbox timer runs every 5 minutes, with backoff 1m/5m/15m/1h then 3h.
- The backlog alert fires when the oldest pending row is older than 2h (past the first hour-long backoff), or more than 50 rows are pending, for 10 minutes.
- Rejections: at least 20 in an hour, for 5 minutes.
- Any `unavailable` outcome means Contact, deletion or inbound failed closed.
- Cleanup: the daily timer with up to 1h random delay and 3 starts in 2h, so 36h means a day was missed.

**Release evidence record** (`epic-13-support-release-evidence.md`) is a table. Each row has a check, its evidence source, and a status (`verified locally` with the command and result, or `host: unverified`). The host rows are:
- both slots running Contact and the timers during a `capacity_check` run, with the preview/lock budgets kept;
- each `support-drill` condition received through the operator route;
- inbound MX and Brevo webhook routing;
- a restore rehearsal with replay and `restore_check`;
- pending mail resuming through the outbox.

It also records:
- the SMTP ambiguity: at-least-once delivery after an accepted send then a crash;
- the 10-second SMTP timeout evaluated as a bound. It applies per socket operation, and Contact's after-commit send runs inside the request, so the worst-case Contact latency during an SMTP stall is roughly connect plus send timeouts, about 10–20s. This is recorded, not a target;
- open source-policy questions: any sender is accepted, and attachments are dropped.

It ends with: "Support release is not complete until every host row is verified."

## Verification

**Commands:**
- `uv run python manage.py makemigrations --check --dry-run` -- expected: "No changes detected".
- `uv run python manage.py test support mawareeth.tests api.tests.ApiRoutingTests calc.tests metrics --noinput --parallel 2 --exclude-tag slow` -- expected: pass (no `--keepdb`; a migration is added).
- `bash deploy/tests/test_monitor.sh` -- expected: pass (promtool may be absent locally; record that).
- `cd web && npm run typecheck && npm run lint && npx playwright test e2e/support-contact.spec.ts --project=chromium` -- expected: all pass (needs `npm run build` first if `web/out` is stale).

## Auto Run Result

- Status: done (local scope). The shared-host checks the story calls for are recorded as `host: unverified` in the release evidence record, which says the support release is not complete until they pass.
- Summary: support failures are now visible, and recovery is checkable.
  - **Signals:** a per-minute `SupportSignal` counter table records outcomes and durations for Contact, the inbound webhook (including wrong-secret 404s), outbox sends, admin replies and deletion confirms. Labels come from a fixed code vocabulary only. Each write is a savepoint with a 200 ms lock timeout that is restored afterwards, and errors are swallowed.
  - **Publishing:** `support_metrics` prints the outbox backlog and the last-hour series. The `monitor.sh support-outbox` run validates every line and publishes it with the existing outbox series. `clear-sessions` publishes cleanup freshness.
  - **Alerts:** `MawareethSupportOutboxBacklog`, `MawareethSupportWebhookRejections`, `MawareethSupportUnavailable` and `MawareethSupportCleanupStale`, each with a runbook. The thresholds are documented configuration choices.
  - **Drill:** `monitor.sh support-drill start <condition>` publishes a `drill`-labelled series so each condition fires through the real operator route; `stop` removes it.
  - **Readiness and restore:** readiness probes the five support tables. `restore_check` reports a `support` line and fails on unreplayed deletions or a Ticket number sequence behind the ledger.
  - **Sequence:** deletion replay moves the Ticket number sequence forward and never lowers it. This closes 13.5's number-reuse item.
  - **Tests:** backend acceptance tests (atomic commit with concurrent runners, fail-closed admission, the 10 s SMTP bound, retry recovery, inbound dedupe, first-reply time) and a Playwright UJ-5 Contact journey in ar, en and fr.
- Deviation from prior behaviour: Contact now offers the WhatsApp link after a 400 field error or a rejected submission too. This matches the epic UX rule that invalid input keeps the text and offers WhatsApp. No text changed.
- Files changed:
  - `support/models.py`, `support/migrations/0005_supportsignal.py`, `support/signals.py` (new) -- the counter table and recorder.
  - `support/views.py`, `support/inbound.py`, `support/outbox.py`, `support/admin.py`, `support/deletion_views.py` -- record outcomes and durations.
  - `support/deletion.py`, `support/management/commands/{purge_support_data,support_metrics}.py` -- 2-day signal retention, `advance_sequence` after replay, the metrics command (new).
  - `mawareeth/ops_views.py`, `api/management/commands/restore_check.py` -- the support readiness probes and the restore check.
  - `deploy/monitor.sh`, `deploy/monitoring/mawareeth-alerts.yml`, `deploy/tests/test_monitor.sh` -- publishing, the 4 alerts, `support-drill`, and their tests (promtool boundary and drill groups).
  - `deploy/README.md` -- metrics, thresholds, alerts, runbooks, the support drill, restore step 9 order, the "Support release verification" section.
  - `support/tests.py`, `mawareeth/tests.py` -- `SignalTests`, `SupportAcceptanceTests`, `RestoreCheckSupportTests`, readiness tests.
  - `web/e2e/support-contact.spec.ts` (new), `web/e2e/api.ts` -- the UJ-5 journey and the Contact stubs.
  - `web/src/app/[locale]/contact/contact-form.tsx`, `contact-form.test.tsx` -- WhatsApp after invalid or rejected submissions.
  - `_bmad-output/implementation-artifacts/epic-13-support-release-evidence.md` (new) -- the release evidence record.
- Review: 41 findings in one combined codex pass (deep tier). 22 were patched, in 9 root-cause groups:
  - 3 medium groups: the sequence rewind and concurrent overwrite; the `lock_timeout` leak into the admin transaction; the restore runbook requiring `restore_check` before replay.
  - 6 low groups.
  - 0 deferred.
  - Rejected: 13 low (database-down signal loss covered by readiness and Better Stack, untimed duration samples, the absent-series cleanup alert pattern, repeated TYPE lines, clock-skewed buckets, the unit timeout budget, `date` failure, database stalls) and 6 false (sequence maximum value, the `/ready/` shorthand, intent readings, 400% zoom equals the 320 px reflow, two readiness envelope gaps whose consumers read only the status). Reasons are in the triage log.
- Follow-up review recommended: true. Three medium entries were patched on a first pass. The specific unverified risks are:
  - the single-statement `setval(GREATEST(..., last_value))` has not been exercised against a concurrent Contact insert, so the race is only reasoned about;
  - the `lock_timeout` save-and-restore has not been checked on the real admin save path under row contention;
  - the reordered restore step 9 (replay, then `restore_check`) has not been rehearsed on a host.
- Verification after patches:
  - `makemigrations --check --dry-run`: No changes detected.
  - `manage.py test support mawareeth.tests api.tests.ApiRoutingTests calc.tests metrics --noinput --parallel 2 --exclude-tag slow`: Ran 510 tests, OK (skipped=1).
  - `bash deploy/tests/test_monitor.sh`: passed. promtool 3.16.0 ran through a Docker shim (`prom/prometheus`), and "promtool rule checks passed". amtool was not installed, so the route checks were skipped; CI runs them.
  - `npm run typecheck`: ok. `npm run lint`: 0 errors and 20 warnings, all in lines this story did not touch.
  - Contact unit tests: 11 of 11 pass. The `[locale]` path had to be given as the glob `src/app/*/contact/*.test.tsx`.
  - `npx playwright test e2e/support-contact.spec.ts --project=chromium` after `npm run build`: 27 passed.
  - Matrix test audit: every I/O row has a test that ran and passed.
- Residual risks:
  - All five host rows in the evidence record are unverified: the both-slot capacity run, each drill received through the operator route, Brevo MX and webhook routing, a restore rehearsal with replay, and mail resuming after an SMTP outage.
  - Contact's after-commit send runs inside the request, so an SMTP stall can make Contact take roughly 10–20 s. This is recorded as a bound, not a target.
  - At-least-once delivery after an accepted send followed by a crash remains documented SMTP ambiguity.
  - A database-wide outage cannot be counted in the signal table; it is caught by readiness and the uptime probe.
  - The implementer saw one unexplained hang of the Django suite while shell tests ran at the same time. It did not reproduce when run alone.
