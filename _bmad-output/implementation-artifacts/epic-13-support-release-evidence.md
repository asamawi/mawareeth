# Epic 13 support release evidence

Story 13.6. One row per check: what is checked, where the evidence comes from, and its status. `verified locally` rows
name the command and result. `host: unverified` rows need the shared host and have not been run. Thresholds and metric
names are configuration choices documented in `deploy/README.md` (Support metrics); none is a user-facing response SLA.

| Check | Evidence source | Status |
|-------|-----------------|--------|
| Contact, inbound, outbox, admin reply and deletion outcomes are counted with fixed codes and no content | `uv run python manage.py test support --noinput --parallel 2 --exclude-tag slow` (`SignalTests`) | verified locally |
| A signal write never changes an answer (DB error swallowed, 200ms lock timeout) | `SignalTests.test_a_signal_error_never_changes_the_answer_and_is_logged_by_class`, `test_a_locked_signal_row_gives_up_after_the_lock_timeout` | verified locally |
| Wrong inbound secret: 404, one signal upsert, no Ticket, message or session query | `InboundTests.test_wrong_absent_or_disabled_secret_is_404_for_every_method_touching_only_the_signal_table` | verified locally |
| Two outbox runners plus a Contact commit send each row exactly once | `SupportAcceptanceTests.test_concurrent_runners_and_a_contact_commit_send_each_row_exactly_once` | verified locally |
| Admission store failure gives 503 and creates nothing | `SupportAcceptanceTests.test_an_admission_store_failure_is_a_503_and_creates_nothing` | verified locally |
| SMTP timeout is 10 seconds in settings and on the SMTP backend connection | `SupportAcceptanceTests.test_the_smtp_timeout_is_ten_seconds_on_the_real_backend` | verified locally |
| SMTP down then up: one Message-ID, `first_reply_at` set once and only by the reply | `SupportAcceptanceTests.test_smtp_down_then_up_retries_one_message_id_and_first_reply_is_set_once_by_the_reply` | verified locally |
| A duplicate inbound delivery after a replay stores nothing new | `SupportAcceptanceTests.test_a_duplicate_inbound_delivery_after_replay_stores_nothing_new` | verified locally |
| Replay moves the Ticket number sequence past every Ticket and ledger number | `SupportAcceptanceTests.test_replay_moves_the_ticket_number_sequence_past_the_ledger` | verified locally |
| `restore_check` support line, unreplayed deletions and a sequence behind the ledger | `RestoreCheckSupportTests` | verified locally |
| `GET /health/ready/` reports `"support": "ok"`, 503 without detail on a failing support table, SMTP not touched | `uv run python manage.py test mawareeth.tests --noinput` (`OpsEndpointTests`) | verified locally |
| `support_metrics` output (empty, mixed, backlog, one-hour window, DB failure) | `SignalTests.test_metrics_*` | verified locally |
| `monitor.sh support-outbox` publishes the validated series in one write; malformed, empty or partial output leaves the file unchanged and exits 1 | `bash deploy/tests/test_monitor.sh` (support-outbox section) | verified locally |
| `clear-sessions` publishes `mawareeth-support-cleanup.prom` only on success | `bash deploy/tests/test_monitor.sh` (clear-sessions section) | verified locally |
| `monitor.sh support-drill start|stop` for each condition, refusals, history, lock | `bash deploy/tests/test_monitor.sh` (support-drill section) | verified locally |
| Each new alert fires at its threshold, stays silent below it, and fires for a `drill`-labelled series | `bash deploy/tests/test_monitor.sh` with `promtool` (run through the `prom/prometheus` image) | verified locally |
| UJ-5 Contact journey in ar, en and fr (acknowledgement, 400/429/503/network keep the text and show WhatsApp, keyboard only, RTL, axe light and dark, 320px) | `cd web && npx playwright test e2e/support-contact.spec.ts --project=chromium` | verified locally |
| Both slots running Contact and the timers during a `capacity_check` run, preview and lock budgets kept | `python manage.py capacity_check` on the host with both slots up | host: unverified |
| Each `support-drill` condition (backlog, rejections, unavailable, cleanup) received through the operator route | `monitor.sh support-drill start <condition>` on the host, firing and resolved emails kept | host: unverified |
| Inbound MX and Brevo webhook routing for `SUPPORT_REPLY_DOMAIN` | A real reply to a real acknowledgement appears on its Ticket. 2026-12-05 on production (`22454729`, slot blue): a reply to Ticket 1's acknowledgement, sent to `t-…@reply.mawareeth.com` (MX `inbound1/2.sendinblue.com`), was received by Brevo at 02:23:30Z (inbound event `58846c2c`). Brevo then called webhook `2722664` (type `inbound`, `inboundEmailProcessed`) and got a 200 at 02:23:56Z, and the app logged `support inbound outcome=stored reason=ok ticket=1`. The owner saw the reply on the Ticket in `/admin/` | verified on host |
| Restore rehearsal with replay and `restore_check` (`unreplayed=0 sequence_ok=1`) | Manual restore runbook steps 9 and 10 on a rehearsal volume | host: unverified |
| Pending mail resumes through the outbox after SMTP recovers | Break and restore the Brevo key on the host, watch `mawareeth-support-outbox.timer` | host: unverified |

## Findings recorded, not targets

- **SMTP acceptance ambiguity.** Delivery is at-least-once. If SMTP accepts a message and the process dies before the
  row is marked sent, the lease expires and the row is sent again with the same Message-ID. The visitor may see the
  same email twice; it is never lost.
- **The 10-second SMTP timeout as a bound.** `EMAIL_TIMEOUT = 10` applies to each socket operation, not to the whole
  send. Contact's after-commit send runs inside the request, so during an SMTP stall the worst-case Contact latency is
  roughly the connect timeout plus the send timeout, about 10 to 20 seconds. The Ticket is already committed by then.
  This is recorded as an observation, not a latency target, and is not a user-facing promise.
- **Open source-policy questions (Story 13.4).** The inbound webhook accepts mail from any sender (the Ticket is chosen
  only from the reply token), and attachments are dropped with a note to the visitor. Whether to restrict senders or to
  keep attachments is not decided.
- **UJ-5 behaviour change.** Contact now offers the WhatsApp link after a 400 (invalid or rejected) answer too, as the
  Story 13.6 acceptance criteria require; before, it showed the link only for rate limits, network and server failures.
  No text changed.
- **Inbound setup pitfalls (2026-12-05).** Brevo's web UI creates only transactional/marketing webhooks; an inbound
  parsing webhook is created through the API (`POST /v3/webhooks` with `type: inbound`, `events: [inboundEmailProcessed]`,
  `domain`) and is not listed in the UI. A transactional webhook pointed at the inbound URL sends flat event payloads,
  which the app rejects with 400. The URL must keep its trailing slash, or the app answers 404. Until an inbound webhook
  existed, Brevo bounced replies as "Address not found".
- **Local tooling.** `promtool` is not installed on the development machine; the rule tests were run through the
  `prom/prometheus` Docker image. CI installs `promtool` and `amtool` (see `deploy/README.md`).

Support release is not complete until every host row is verified.
