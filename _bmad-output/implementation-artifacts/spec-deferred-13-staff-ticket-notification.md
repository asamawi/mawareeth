---
title: 'Epic 13 fix-now follow-up: content-free staff email for new Tickets and visitor replies'
type: 'feature'
created: '2026-12-05'
status: 'done'
route: 'dispatch'
baseline_commit: '9857e7f73c7c38429370d9dbbe284e0ed3545d36'
review_loop_iteration: 1
context: []
warnings: ['oversized']
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Nobody is told when support work arrives. Every support email goes only to the visitor, so a new Ticket or a visitor's email reply waits unseen until someone opens `/admin/`.

**Approach:** When a Contact submission creates a Ticket, or the inbound webhook stores a visitor email on a Ticket, queue one content-free email to the staff address `settings.SUPPORT_STAFF_EMAIL` (default `support@mawareeth.com`). It goes through the existing support outbox, in the same transaction as the Ticket change. It carries only the event, the Ticket number, the topic code and the admin link. Owner decision 2026-12-05: fix-now follow-up to Epic 13, content-free, sent to support@mawareeth.com. Owner decision 2026-12-05 (review pass 1): the staff notice is sent by the existing outbox timer (`send_support_outbox`, every 5 minutes), never inside the Contact or webhook request, so neither request's latency changes.

## Boundaries & Constraints

**Always:**
- The staff email holds no visitor content: no message text, email address, Case link, reply token or Locale-specific visitor text. Only these four things:
  - the event: "New Ticket" or "Visitor reply", with "(Ticket reopened)" when the reply reopened a closed Ticket;
  - the Ticket number;
  - the topic code;
  - the absolute admin link to the Ticket's change page, built with `request.build_absolute_uri` from the reversed admin route, as the admin deletion link is.
- It uses the outbox path: a `TicketMessage` of a new kind `staff_notice` plus an `Outbox` row in the same `transaction.atomic()`. No `on_commit` deliver is registered for it: the outbox timer sends it. Leases, retries, 24h give-up, payload purge, signals and metrics are all unchanged.
- `to=settings.SUPPORT_STAFF_EMAIL` and `reply_to=settings.DEFAULT_FROM_EMAIL`. Never use the Ticket's `t-<token>@` address, so a staff reply from Gmail can never be stored as a visitor email.
- A staff notice never threads into the visitor's conversation. `queue_message` excludes `staff_notice` rows from the acknowledgement lookup and from In-Reply-To/References. The notice itself has its own fresh Message-ID and no In-Reply-To or References.
- `first_reply_at` is set only by `REPLY`, as today. `_email_status` still reads only the acknowledgement.
- The text is plain English, not localized: it's an owner-facing operational email, like the Alertmanager emails. Subject: `Mawareeth support: new Ticket 12` / `Mawareeth support: visitor reply on Ticket 12`. The body is three lines (event, topic, admin link) plus "Do not reply; answer in the admin."

**Never:**
- Change any Contact or inbound HTTP response, status code or response body.
- Notify on a Contact replay (idempotent 200), a rejected or duplicate inbound item, an owner reply, an attachment notice, or a deletion email.
- Add a runtime.env key, new process, timer, thread or dependency.
- Touch the Privacy copy.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| New Ticket | valid Contact POST → 201 | acknowledgement row (sent after commit, as today) plus one pending staff row (`to` = staff address), both committed with the Ticket; the request makes exactly one SMTP send | the timer sends the staff row; a failed send retries like any outbox row; the 201 body is unchanged |
| Contact replay | same idempotency key → 200 | no new staff row | N/A |
| Visitor reply stored | inbound item, open Ticket → `stored` | one pending staff row "Visitor reply"; the webhook request makes no SMTP send for it | N/A |
| Reply reopens | inbound item on a closed Ticket | Ticket reopened; staff row says "(Ticket reopened)" | N/A |
| Duplicate / rejected inbound | same MessageId again, or unknown token | no staff row | N/A |
| Reply with attachments | `stored`, attachments present | attachment notice to the visitor plus one staff row | N/A |
| Later owner reply | admin reply after a staff row exists | the visitor email's In-Reply-To/References name only visitor-thread Message-IDs; `first_reply_at` is set on its send | N/A |
| Ticket deleted | retention or request deletion | the staff rows cascade away with the Ticket | N/A |

</frozen-after-approval>

## Code Map

- `support/models.py:40-46` -- `TicketMessage.KINDS`: add `STAFF_NOTICE = 'staff_notice'` (length 12, within max_length 16). The change is to choices only, so the migration is `AlterField` (`support/migrations/0006_*`, from `makemigrations`).
- `support/replies.py:13-30` -- `queue_message`: filter `earlier` with `.exclude(ticket_message__kind=TicketMessage.STAFF_NOTICE)`. Add `queue_staff_notice(ticket, event, admin_url)`. It holds the same `select_for_update` lock, creates the message and outbox row with fresh `make_msgid(domain=settings.SUPPORT_REPLY_DOMAIN)`, and does NOT register `on_commit` deliver (the timer sends it). The stored `TicketMessage.body` equals the email body, which is content-free.
- `support/views.py:164-176` -- `TicketCreateView._submit`: inside the existing atomic block, after the acknowledgement row, call `queue_staff_notice(ticket, 'new', request.build_absolute_uri(reverse('admin:support_ticket_change', args=[ticket.number])))`. `/admin/` sits inside `i18n_patterns` (`mawareeth/urls.py:92-93`); a reversed path follows the route. Leave the `logger.info(... outbox=%s)` line and `_answer` as they are.
- `support/inbound.py:122-138,210-225` -- `store_item`: add a required (no default) parameter carrying a callable that turns a Ticket number into the absolute admin URL, built in `InboundEmailView.post` from `request.build_absolute_uri(reverse('admin:support_ticket_change', args=[number]))`. After a `STORED` message, inside the same atomic block, queue a staff notice with event `reply` or `reply_reopened`. Duplicate and rejected paths queue nothing.
- `support/admin.py:52-70` -- `TicketMessageInline` already lists every kind. No change is needed beyond the new label `staff_notice`.
- `mawareeth/settings.py:410` (support block) -- `SUPPORT_STAFF_EMAIL = 'support@mawareeth.com'`, a plain constant like its neighbours; no env lookup.
- `support/tests.py` -- 41 assertions use `mail.outbox`, `Outbox.objects.count()` or `.all()`. Contact and inbound tests that count rows or emails must now expect the extra staff row: update the counts or filter by kind. Don't weaken what they check.
- `deploy/README.md` (Support section near line 677) -- add one sentence: each new Ticket and stored visitor reply also queues a content-free email to `SUPPORT_STAFF_EMAIL`, sent by the outbox timer. In the `MawareethSupportMailUndelivered` runbook (near line 978-980), say failed rows may be visitor or staff email: check `ticket_message__kind` (`staff_notice` = staff), and `SMTPRecipientsRefused` on a staff row means the staff mailbox refused mail (fix the address or the Google Workspace group).
- Do not change: `support/outbox.py` (`_send`, `_finish`), `support/deletion.py`, `support/signals.py`, `support_metrics`, `web/`.

## Tasks & Acceptance

**Execution:**
- [x] `support/models.py` + `support/migrations/0006_*` -- add the `STAFF_NOTICE` kind -- a distinct kind keeps it out of the visitor thread and the status checks.
- [x] `mawareeth/settings.py` -- add `SUPPORT_STAFF_EMAIL` -- configuration, not a literal in code.
- [x] `support/replies.py` -- exclude staff notices from threading; add `queue_staff_notice` -- one queuing path.
- [x] `support/views.py`, `support/inbound.py` -- queue the notice on `created` and on `stored` -- the two arrival events.
- [x] `support/tests.py` -- a new `StaffNoticeTests` class covering every I/O-matrix row. Assert the staff email body and subject contain none of: the visitor's message, email, Case link or reply token. Assert its `reply_to` is `DEFAULT_FROM_EMAIL`. Assert the admin URL is absolute. Fix the existing count assertions. Also: (a) Contact and the webhook make no SMTP send for the staff row (`mail.outbox` holds only visitor mail after the request; the staff row stays pending until `outbox.process()`); (b) after `outbox.process()`, assert the delivered staff email for all three events: exact `to`, exact `Reply-To`, exact subject and body, no `In-Reply-To`/`References`; (c) make the staff outbox insert fail and assert Contact and inbound each roll back everything (no Ticket/message/reopen), and a retry then stores exactly one staff row; (d) make only the staff send fail and assert Contact's `email` status follows the acknowledgement; (e) follow the emailed admin link with an authenticated owner client and assert it reaches that Ticket's change page.
- [x] `deploy/README.md` -- document the staff email.

**Acceptance Criteria:**
- Given a staff notice was sent, when the staff member replies to it from Gmail, then the reply goes to `noreply@` and never reaches the inbound webhook as a visitor email.
- Given SMTP is down, when a Ticket is created, then both the acknowledgement and the staff notice stay pending and are sent by the timer later; the Contact answer is unchanged.
- Given SMTP is slow, when a Ticket is created or a reply is stored, then the request makes no more SMTP sends than before this change.

## Implementation Notes

## Spec Change Log

- **Loop 1 (2026-12-05).** Trigger: review finding 1 (intent_gap). The `on_commit` deliver of the staff row added a second SMTP send to Contact (worst case 20-40 s, past the client's 15 s abort, then a duplicate Ticket on resubmit) and one per stored item to the webhook. Owner chose timer-only delivery. Amended: the frozen intent (owner decision), I/O matrix rows "New Ticket" and "Visitor reply stored", Code Map (no on_commit; reversed admin URL; required URL builder in `store_item`; runbook note), tests task (a)-(e) for review findings 2, 3, 5, 6, 7, 8, 9. Known-bad state avoided: Contact timing out on a saved Ticket because of a staff email. KEEP: the `staff_notice` kind and its migration; the threading exclusion in `queue_message`; `queue_staff_notice` holding the Ticket lock with a fresh Message-ID, `reply_to=DEFAULT_FROM_EMAIL` and no threading headers; the English subject/body; queuing inside the existing atomic blocks after the acknowledgement or stored message; the reopened flag; `StaffNoticeTests` and the updated count assertions. Deviation: the pass-1 code was not reverted (the auto-mode guard blocked discarding the working tree); it was kept, backed up at the session scratchpad as `staff-notice-pass1.patch`, and amended in place to the updated spec.

## Review Triage Log

Pass 1 (one combined Codex call, standard tier: blind-hunter, edge-case-hunter, verification-gap, cross-story-contract).

| # | Layer | Finding | Verdict | Evidence / route |
|---|-------|---------|---------|------------------|
| 1 | blind, edge, vgap-other | The staff notice's `on_commit` deliver adds a second bounded SMTP send inside the Contact request (and one per stored item in the inbound webhook). Contact's worst case goes from about 10-20 s to 20-40 s, past the web client's 15 s abort (`web/src/api/support.ts:16`). The Ticket is saved, but the visitor sees a network error, and the next submit makes a new idempotency key, so a duplicate Ticket follows. | medium | Real: `support/replies.py` registers `on_commit(deliver)`; the evidence file already records 10-20 s for one send. The frozen intent requires `on_commit` deliver → **intent_gap** (owner decision). |
| 2 | blind, edge | The admin path is a literal in two places, not `reverse('admin:support_ticket_change')`. | low | Real but works today: `/admin/` is inside `i18n_patterns` (`mawareeth/urls.py:92-93`), so the literal path redirects to the localized route. One source of truth avoids drift → patch. |
| 3 | edge | `store_item(..., base_url='/')` default can produce a relative link. | low | Real for a future caller; the only caller passes an absolute base. Making it required is a direct correction → patch. |
| 4 | blind, edge | Staff address is a constant with no deployment override. | false | The owner asked for a setting with this default; there is no SMTP-enabled staging deployment. |
| 5 | vgap | No test fails the staff outbox insert to prove the whole transaction rolls back (Contact and inbound). | medium (gap, pre-verified) | patch: add the targeted failure tests. |
| 6 | vgap, blind | The delivered staff email envelope (exact `to`, `Reply-To`, subject, body, no `In-Reply-To`/`References`) isn't asserted for all three events; only stored rows are. | medium (gap, pre-verified) | patch: assert on `mail.outbox` messages. |
| 7 | vgap | No test makes only one recipient fail and checks Contact's `email` status follows the acknowledgement. | low (gap, pre-verified) | `_email_status` filters on `ACKNOWLEDGEMENT` (`support/views.py:67-69`), so it's correct today; the test pins it → patch. |
| 8 | vgap | No test opens the emailed admin link as staff. | low (gap, pre-verified) | patch: follow the link with the existing authenticated admin client pattern. |
| 9 | vgap-other, blind | `MawareethSupportMailUndelivered` and its runbook say "a visitor's" email and treat `SMTPRecipientsRefused` as a bad visitor address; a refused staff mailbox would be misread. | low | Real (`deploy/README.md:978-980`). One sentence telling operators to check the row's message kind → patch. |
| 10 | edge | One Ticket's burst of replies can flood the staff inbox; per-Ticket rate limit. | low | Real but unlikely in everyday use, and the fix adds new state and branches → rejected. |
| 11 | cross-story-contract | No contract shape changed. | false | No API body changed; confirmed by the diff (responses untouched). |

Pass 2 (one combined Codex call, standard tier, after loop 1).

| # | Layer | Finding | Verdict | Evidence / route |
|---|-------|---------|---------|------------------|
| 12 | blind, edge | Rolling back to the previous release after staff notices exist lets an owner reply thread onto a staff Message-ID. | low | Real only after a rollback; the visitor's client sees an unknown reference, and the subject still threads it. Fixing needs a two-release rollout → rejected (unlikely, fix adds process). |
| 13 | blind, edge | The admin link takes the request's origin, not a configured one. | false | Host is validated against `ALLOWED_HOSTS`; Contact and the Brevo webhook both arrive at `www.mawareeth.com` through Caddy; the deletion link uses the same pattern (`support/admin.py:150`). |
| 14 | blind, edge | Staff address is a constant; staging would mail production. | false | Carried from #4: owner asked for this default; no SMTP-enabled staging exists. |
| 15 | blind, edge | Runbook step 3 requeues a failed staff row without updating its saved `to`, so a fixed address isn't used. | low | Real (`support/replies.py` copies the recipient into the row). Doc correction → patch. |
| 16 | blind, vgap-other | The runbook opening and the alert description still say only a visitor missed an email. | low | Real (`deploy/README.md:979`, `deploy/monitoring/mawareeth-alerts.yml:200`). Text correction → patch. |
| 17 | blind, edge | The admin-link test strips the origin before following the link. | low | Real: the origin is never asserted in that test. One assertion → patch. |
| 18 | edge | Request latency claim: two inserts and a lock query still run in the request. | false | The owner decision concerns SMTP; two indexed inserts inside an existing transaction (with the Ticket row lock already held) are negligible and change no response. |
| 19 | vgap | The timer command `send_support_outbox` is never run against a staff row. | medium (gap, pre-verified) | patch: queue via Contact, `call_command('send_support_outbox')`, assert staff delivery and `sent`. |
| 20 | vgap | The reopened-notice test copies the URL from the message into its expectation. | low (gap, pre-verified) | patch: assert the reopened notice's URL resolves to that Ticket's change page. |
| 21 | cross-story-contract | No contract shape changed. | false | Carried from #11. |

Pass-2 patches (#15, #16, #17, #19, #20) applied. Routing: codex (edit) failed to start a shell in its sandbox (`helper_unknown_error: setup refresh had errors`), no edits; gemini skipped (known unauthenticated, per the agent memory); hermes applied five of six items and skipped #15's runbook sentence, which the parent added by hand. Hermes's edits were checked line by line.

## Verification

**Commands:**
- `uv run python manage.py makemigrations --check --dry-run` -- expected: "No changes detected" after 0006 is committed.
- `uv run python manage.py test support --noinput --parallel 2` -- expected: all pass.
- `uv run python manage.py test --parallel 4 --exclude-tag slow --noinput` -- expected: all pass.
