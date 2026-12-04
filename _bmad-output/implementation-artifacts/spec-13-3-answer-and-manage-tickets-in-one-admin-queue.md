---
title: 'Story 13.3: Answer and manage Tickets in one admin queue'
type: 'feature'
created: '2026-12-04'
status: 'done'
baseline_revision: 'b1cadbeded3ac6b6587f89536cb0c4d2a91c8547'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-13-context.md'
warnings: ['oversized']
deferred: []
---

<intent-contract>

## Intent

**Problem:** Story 13.1 stores Tickets, their messages and an outbox, but the owner has no way to see them, answer a visitor, or close a Ticket, and nothing ever sets `first_reply_at`.

**Approach:** Register an owner-only Ticket admin in the `support` app: a list of open and closed Tickets, and a change page with the read-only message history (with delivery status) plus a state field and a reply textarea. Saving a reply commits a `reply` TicketMessage and its Outbox row (threaded to the acknowledgement) in the admin's transaction, then the existing 13.1 sender delivers it after commit. The sender sets `first_reply_at` once, at the first successful send of a reply.

## Boundaries & Constraints

**Always:**
- **Owner only.** Same rule as `metrics/admin.py:is_owner` (active superuser). Non-owner staff and anonymous users cannot list, view, change or reach Ticket history. No Ticket add, no delete, no bulk actions (`actions = None`). Only `TicketAdmin` is registered; TicketMessage and Outbox appear only as a read-only inline.
- **List.** Columns: number, topic, locale, state, created_at, first_reply_at, closed_at. Filters: state, topic, locale. Ordering newest first. Search by number only (never by email or message).
- **Change page.** Every Ticket field read-only except `state`. Message history inline (kind, created_at, body, delivery status, sent_at), oldest first, no add/change/delete. Body shown as escaped plain text (Django's default readonly rendering; never `mark_safe`/`format_html` with the body).
- **State.** Changing open → closed sets `closed_at = now`; closed → open clears `closed_at`. Saving without a state change leaves `closed_at` unchanged.
- **Reply.** A non-model form field `reply` (Textarea, optional, max 20,000 chars, stripped; whitespace-only counts as empty). When non-empty, in the same transaction as the Ticket save: create `TicketMessage(kind='reply', body=reply)` and its `Outbox` row with `to=ticket.email`, `reply_to=t-<reply_token>@<SUPPORT_REPLY_DOMAIN>`, `subject='Re: ' + acknowledgement outbox subject` (the acknowledgement's subject; if somehow absent, the rendered acknowledgement subject from `views._compose`), new `message_id=make_msgid(domain=SUPPORT_REPLY_DOMAIN)`, `in_reply_to` = message_id of the latest earlier outbound row of this Ticket, `references` = space-joined message_ids of all earlier outbound rows, oldest first. Register `transaction.on_commit(lambda: outbox.deliver(row.pk))`. Body is the owner's text verbatim (plain text email).
- **First reply.** In `outbox._finish`, on a successful mark to `sent`, if the row's TicketMessage kind is `reply`, run `Ticket.objects.filter(pk=…, first_reply_at__isnull=True).update(first_reply_at=now)` in the same `transaction.atomic()` as the mark. Never set it at save/queue time, for an acknowledgement, on retry scheduling, or on failure.
- **Threading headers.** `_send` adds `In-Reply-To` and `References` headers only when the row's fields are non-empty; Message-ID stays stable on retry (unchanged behaviour).
- **Migration.** One additive migration `support/migrations/0002_*`: `TicketMessage.kind` gains choice `reply` (max_length 16 already fits); `Outbox` gains `in_reply_to` CharField(255, blank, default '') and `references` TextField(blank, default ''). No other schema change.
- **Strings.** New admin-visible labels use `gettext_lazy` and get ar/en/fr entries in `locale/*/LC_MESSAGES/django.po`, compiled with `uv run python manage.py compile_catalog`. New ar/fr msgstrs are listed in `deferred-work.md` under `## Story 13.3` for native review.
- **Logs.** Only fixed outcome codes, Ticket/outbox ids and exception class names; never bodies, emails or tokens.

**Never:**
- No public Ticket view, API endpoint or Next.js page; no inbound webhook (13.4); no retention/deletion (13.5).
- No second outbound mechanism: replies go only through `support.outbox` (`deliver` after commit, `send_support_outbox` command for retries).
- No import from `engine`, `calc`, `presentation` or `api.case_commands` in `support` (BoundaryTests).
- No change to the 13.1 acknowledgement flow, endpoints or existing msgstrs.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Reply sent | Owner saves reply on Ticket with sent ack | `reply` message + outbox row committed; one email to visitor, subject `Re: <ack subject>`, Reply-To token address, In-Reply-To = ack Message-ID; `first_reply_at` set | — |
| SMTP down | Reply saved, send raises | Ticket + reply + outbox committed; row `pending` with `last_error`; `first_reply_at` stays null; inline shows `pending` | Retry via command; on later success `first_reply_at` set then |
| Second reply | first_reply_at already set | References lists ack and first reply ids; `first_reply_at` unchanged | — |
| Rollback | Exception inside the save transaction after the outbox row is created | No message, no outbox row, no email | — |
| Close / reopen | state → closed; later → open | `closed_at` set; then cleared | — |
| Blank reply | Reply whitespace-only, state unchanged | No message or outbox row created | — |
| Non-owner | Staff (non-superuser) or anonymous GET/POST on changelist/change/history | 403 (staff) / redirect to login (anonymous); nothing changes | — |
| Add / delete | Owner GET/POST add or delete URLs | 403; no rows created or deleted | — |

</intent-contract>

## Code Map

- `support/models.py` -- `TicketMessage.KINDS` (add `REPLY='reply'`), `Outbox` (add `in_reply_to`, `references`). `Ticket.state/closed_at/first_reply_at/reply_token` already exist.
- `support/migrations/0001_initial.py` -- base; new `0002` must depend on it. Generate with `uv run python manage.py makemigrations support`.
- `support/outbox.py:66-72` `_send` -- add threading headers. `:75-87` `_finish` -- set `first_reply_at` on SENT for reply rows, atomically with the mark (`row.ticket_message` gives kind and `ticket_id`; claim() returns the Outbox instance).
- `support/views.py:79-86` `_compose` and `:154-160` -- acknowledgement subject and outbox creation pattern to mirror for replies (`make_msgid`, reply_to format, `on_commit(lambda: outbox.deliver(row.pk))`).
- `support/admin.py` -- **NEW**. `TicketAdmin` + read-only `TicketMessageInline` + `TicketAdminForm` (ModelForm on Ticket, `fields=('state',)` plus extra `reply` field). Reuse `from metrics.admin import is_owner` for every `has_*_permission`. Put the reply creation in a small helper (e.g. `support/replies.py: queue_reply(ticket, text)`) that the admin's `save_model`/`save_related` calls, so tests can exercise it directly.
- `metrics/admin.py:10-14` `is_owner`; `:30-55` permission-method pattern to mirror.
- `metrics/tests.py:250-345` -- admin test pattern: `create_superuser`, staff with view permission, `force_login`, `reverse('admin:...')` under `translation.override('en')`, `secure=True`.
- `support/tests.py:36-66` `SupportCase` helpers (create a Ticket via `post()`), `:422-551` `OutboxTests` (outbox fixtures, `mail.outbox`, SMTP failure mocking).
- `locale/{ar,en,fr}/LC_MESSAGES/django.po` -- add new msgids; `calc/tests.py:1387-1415` checks compiled `.mo` matches `.po` (run `compile_catalog`).
- `_bmad-output/implementation-artifacts/deferred-work.md` -- append `## Story 13.3` entry (format of the Story 13.1 entry at line ~738).

## Tasks & Acceptance

**Execution:**
- `support/models.py` + `support/migrations/0002_*.py` -- add `reply` kind and the two Outbox fields -- threading metadata 13.4 relies on.
- `support/outbox.py` -- threading headers in `_send`; first-reply stamping in `_finish` -- first reply time only at successful send.
- `support/replies.py` -- **NEW** `queue_reply(ticket, text)` building the reply message and outbox row (subject, Reply-To, Message-ID, In-Reply-To, References) and registering the after-commit deliver; must be called inside a transaction -- single reply path.
- `support/admin.py` -- **NEW** owner-only `TicketAdmin` with list config, read-only inline history (delivery status column), `TicketAdminForm` with `reply`, `save_model` handling `closed_at` and calling `queue_reply` -- the admin queue.
- `locale/{ar,en,fr}/LC_MESSAGES/django.po` + compiled `.mo` -- new admin labels (e.g. "Reply to the visitor", its help text "Sent by email when you save.", "Delivery") -- catalog rule.
- `support/tests.py` -- **NEW** `TicketAdminTests` and `ReplyTests` covering every I/O-matrix row, plus: list shows both open and closed Tickets with number/topic/locale/first-reply; change page shows visitor message body escaped (a body containing `<script>` appears as `&lt;script&gt;`); a retry that succeeds after a failure sets `first_reply_at` exactly once; a later successful reply leaves it unchanged; an acknowledgement still never sets it; headers `In-Reply-To`/`References` present on the reply email and absent on the acknowledgement; search by email returns nothing.
- `_bmad-output/implementation-artifacts/deferred-work.md` -- `## Story 13.3` native-review entry listing the new ar/fr msgstrs.

**Acceptance Criteria:**
- Given an owner signed in to `/admin/`, when they open the support Tickets changelist, then open and closed Tickets are listed with number, topic, Locale, state, first-reply time and closing time, filterable by state.
- Given a Ticket change page, when the owner views it, then the visitor message, acknowledgement and replies appear oldest first with each outbound message's delivery status (`pending`/`sending`/`sent`/`failed`) and sent time, and no history row is editable.
- Given an owner reply saved while SMTP accepts mail, when the visitor's mailbox is inspected (`mail.outbox`), then one message arrives with the Ticket's Reply-To, subject `Re: <acknowledgement subject>`, `In-Reply-To` equal to the acknowledgement Message-ID, and the Ticket's `first_reply_at` is set.
- Given `uv run python manage.py makemigrations --check --dry-run`, when run, then it reports no changes.

## Design Notes

`first_reply_at` stamping in `_finish` (sketch):

```python
with transaction.atomic():
    done = held.update(status=Outbox.SENT, sent_at=now, ...)
    if done and row.ticket_message.kind == TicketMessage.REPLY:
        Ticket.objects.filter(pk=row.ticket_message.ticket_id, first_reply_at__isnull=True).update(first_reply_at=now)
```

The conditional `update` makes concurrent finishes safe: only the first sets it. Fetch `row.ticket_message` before the send (or `select_related` in `claim`) so no extra query races.

Admin save order: Django's `changeform_view` already wraps `save_model` + `save_related` in `transaction.atomic`, so `queue_reply` called from `save_model` commits atomically with the state change; `on_commit` fires after it.

## Verification

**Commands:**
- `uv run python manage.py makemigrations --check --dry-run` -- expected: "No changes detected".
- `uv run python manage.py test support metrics calc.tests --noinput --parallel 2 --exclude-tag slow` -- expected: pass (no `--keepdb`: migration added).
- `uv run python manage.py compile_catalog` then `git status` -- expected: `.mo` files updated alongside `.po`.

## Spec Change Log

## Review Triage Log

### 2026-12-04 — Review pass
- layers: blind-hunter, edge-case-hunter, verification-gap, intent-alignment, cross-story-contract, run as one combined read-only codex call (standard tier). Cross-story-contract: "No contract shape changed".
- patch routing: the codex light-tier patch call failed to start (`helper_unknown_error: setup refresh had errors`), no files changed. Gemini skipped (known to need authentication); fixes re-engaged the step-03 sonnet implementation subagent instead.
- verdicts: 23 findings — high 0, medium 4, low 15, false 4, maybe-false 0
- findings:
  - `[medium]` `[patch]` (blind) `save_model` saves the whole stale Ticket, so a `first_reply_at` stamped by the sender between load and save is overwritten with NULL — admin now saves `update_fields=['state', 'closed_at']` on change; test `test_admin_save_on_a_stale_ticket_keeps_first_reply_at`.
  - `[low]` `[reject]` (blind) Reply `In-Reply-To` may name a pending/failed earlier message — mail clients thread on missing parents; choosing only delivered parents adds branching for a cosmetic effect.
  - `[low]` `[reject]` (blind) Double-submitting the admin form queues two replies — owner-only, rare; a submission id adds a new form field and state.
  - `[low]` `[patch]` (blind) Inline reads the Outbox twice per row (inconsistent cells, N+1) — one `_row()` helper on `obj.outbox` plus `select_related('outbox')`.
  - `[low]` `[reject]` (blind) `References` grows with every reply — a Ticket has a handful of messages; bounding adds logic with no practical gain.
  - `[low]` `[reject]` (blind) No retry action for a `failed` reply — the story requires failures to stay visible (they do); a retry action is new surface.
  - `[medium]` `[patch]` (edge) Stale admin save clears `first_reply_at` — same root cause and fix as the first blind row.
  - `[low]` `[reject]` (edge) An old form submitted after another admin closed the Ticket reopens it — single-owner admin; optimistic locking adds a revision field.
  - `[low]` `[reject]` (edge) Duplicate POST sends two copies — same as blind double-submit row.
  - `[low]` `[patch]` (edge) Pending next to a sent time between the two inline reads — same fix as the blind inline row.
  - `[low]` `[reject]` (edge) Parent chosen from undelivered rows — same as blind In-Reply-To row.
  - `[low]` `[reject]` (edge) A Ticket with no acknowledgement row has no thread anchor — every Ticket gets one in 13.1's transaction; the fallback subject keeps the reply sendable.
  - `[low]` `[reject]` (edge) Oversized `References` — same as blind References row.
  - `[false]` `[reject]` (edge) Out-of-order finishes let a later reply set `first_reply_at` — the stamp is the time of the first successful SMTP handoff recorded, which is what the story defines; the conditional update keeps it once.
  - `[false]` `[reject]` (edge claim) Later replies use the previous reply, not the acknowledgement, as `In-Reply-To` — the spec requires the latest earlier outbound row; the acknowledgement-only expectation applies to the first reply.
  - `[medium]` `[patch]` (edge claim) Stale admin save can lose the original first-reply time — same root cause and fix as the first blind row.
  - `[low]` `[patch]` (verification-gap) History cells checked only by page-wide substrings — added `test_history_rows_are_oldest_first_with_their_own_delivery_cells`.
  - `[low]` `[patch]` (verification-gap) Serialized reply Message-ID not compared to the stored one — assertion added to the reply test.
  - `[low]` `[patch]` (verification-gap) Threading headers not checked after an SMTP-failure retry — assertions added to the retry test.
  - `[medium]` `[patch]` (verification-gap) No test of the admin-save / sender interleaving — covered by the stale-save test above.
  - `[low]` `[reject]` (verification-gap) No migration test for pre-0002 pending acknowledgements — the migration adds fields with default `''`, which `_send` skips; a migration-executor test is new infrastructure for a trivial AddField.
  - `[false]` `[reject]` (verification-gap other) Review diff omits the compiled `.mo` files — deliberate (binary); they are modified in the tree, match the `.po` files, and are committed.
  - `[false]` `[reject]` (intent-alignment) The tests cover sequential rather than overlapping admin/delivery operations — descriptive; the overlapping case is now covered by the stale-save test.

## Auto Run Result

- Status: done.
- Summary: an owner-only Ticket queue in Django admin (open and closed Tickets, filters, read-only message history with each email's delivery status and sent time, open/close with closing time). Owner replies are saved with their outbox row in the admin transaction and sent after commit through the 13.1 outbox, threaded with `Re:` subject, In-Reply-To and References. `first_reply_at` is set once, at the first successful send of a reply.
- Files changed:
  - `support/admin.py` (new) -- owner-only `TicketAdmin`, read-only history inline, reply field, state-only save.
  - `support/replies.py` (new) -- `queue_reply`, the single reply path.
  - `support/outbox.py` -- threading headers in `_send`; first-reply stamping in `_finish`.
  - `support/models.py`, `support/migrations/0002_outbox_in_reply_to_outbox_references_and_more.py` -- `reply` kind, `in_reply_to`, `references`.
  - `support/tests.py` -- `TicketAdminTests` (14 tests).
  - `locale/{ar,en,fr}/LC_MESSAGES/django.po` and `.mo` -- four admin labels.
  - `_bmad-output/implementation-artifacts/deferred-work.md` -- native review of the ar/fr labels.
- Review: 5 entries patched (1 medium, 4 low), 0 deferred, 10 low rejected and 4 false rejected, with reasons in the triage log.
- Follow-up review recommended: false. One medium entry patched; no high.
- Verification after patches: `makemigrations --check --dry-run` -- No changes detected; `manage.py test support metrics calc.tests --noinput --parallel 2 --exclude-tag slow` -- Ran 299 tests, OK; `compile_catalog` leaves the `.mo` files unchanged.
- Residual risks: admin double-submit can send a duplicate reply; there is no retry action for a terminally failed reply (the owner writes a new one); the ar/fr admin labels are AI-drafted.
