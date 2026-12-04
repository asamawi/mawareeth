---
title: 'Story 13.4: Attach visitor email replies to the correct Ticket'
type: 'feature'
created: '2026-12-04'
status: 'done'
baseline_revision: '57a0eba467eff7dff1531a1e5fa71fa3a162d417'
review_loop_iteration: 0
followup_review_recommended: true
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-13-context.md'
warnings: ['oversized']
deferred: []
---

<intent-contract>

## Intent

**Problem:** Every support email goes out with Reply-To `t-<reply_token>@<SUPPORT_REPLY_DOMAIN>`, but nothing receives the visitor's answer, so the conversation breaks after the first email.

**Approach:** Add a Brevo inbound-parsing webhook at `POST /api/v1/support/inbound/<secret>/`. It authenticates by a rotatable path secret, picks the Ticket only from the reply token in `Recipients`, and stores each email once (keyed by its MessageId) as a `visitor_email` TicketMessage in that Ticket's admin history. A closed Ticket reopens. If the email had attachments they are dropped and a localized notice goes back into the thread. Django, gunicorn and Caddy logs redact the secret.

## Boundaries & Constraints

**Always:**
- **Auth first.** `settings.SUPPORT_INBOUND_SECRETS` is a tuple parsed from env `SUPPORT_INBOUND_SECRETS` (comma-separated; empty or unset = webhook disabled). Each entry must match `^[A-Za-z0-9_-]{32,128}$`, with at most 2 entries (current + previous, for rotation); anything else raises `ImproperlyConfigured`. It is optional in every environment. Compare the path secret with `hmac.compare_digest` against every configured entry, with no early exit. A wrong or absent secret, or none configured, returns 404 `{"error":"not_found"}` for every method, before any body read or DB query.
- **No session authority.** The view is an `ApiView` subclass (`api.tests.ApiRoutingTests` requires it) with `authentication_classes = []`, `permission_classes = [AllowAny]`, `throttle_classes = []` and a no-op parser. It never touches `request.session` or `request.user` and sets no cookie. POST only; any other method with a valid secret → 405.
- **Bounded input.** The request body is at most 2 MiB (Content-Length check plus a bounded read, as `support/views.py:TicketCreateView.initial` does) → 413 otherwise. The body must be UTF-8 JSON `{"items": [ {...}, ... ]}` with a non-empty list of objects → 400 `{"error":"invalid"}` otherwise.
- **Per-item rules** (Brevo item fields: `MessageId`, `Recipients` list of strings, `ExtractedMarkdownMessage`, `RawTextBody`, `RawHtmlBody`, `Attachments` list). An item that fails any rule is dropped with a logged reason and does not fail the batch:
  - `MessageId`: a non-empty string of at most 998 characters after stripping whitespace and `<>`; else `missing_message_id`.
  - `Recipients`: a list of at most 50 strings. Parse each with `email.utils.parseaddr` and lowercase it. Collect the distinct tokens of addresses that fully match `t-([0-9a-f]{32})@<SUPPORT_REPLY_DOMAIN>`. Zero tokens → `unknown_recipient`; more than one distinct token → `ambiguous_recipient`; no Ticket has that `reply_token` (including a deleted one) → `unknown_recipient`. Subject, `From`, `To`, `InReplyTo`, `References` and headers are never used to choose the Ticket.
  - Body: the first non-empty string of `ExtractedMarkdownMessage`, `RawTextBody`, or `strip_tags(RawHtmlBody)`, stripped. Store it as plain text, truncated to 20,000 characters. An empty body is still stored.
  - No sender check: `From` is ignored and not stored.
- **Atomic store.** Per item, in one `transaction.atomic()`: lock the Ticket (`select_for_update`); create `TicketMessage(kind='visitor_email', body, inbound_key=sha256_hex(normalized MessageId))` in a savepoint (an `IntegrityError` on `inbound_key` means `duplicate`, nothing else changes); if the Ticket is closed, set `state=open, closed_at=None`; if `Attachments` is a non-empty list, queue the attachment notice. The HTTP 200 is returned only after every stored item has committed.
- **Status policy.** 200 `{}` when every item ended `stored`, `duplicate` or a dropped reason (permanent; retrying cannot help). `DatabaseError` or any unexpected exception → 503 `{"error":"unavailable"}` with `Retry-After: 30` (earlier committed items dedupe on Brevo's retry). Never acknowledge an item that was not committed.
- **Attachment notice.** Refactor `support/replies.py` into `queue_message(ticket, text, kind)` (the current threading logic) with `queue_reply = kind REPLY`. Add `queue_attachment_notice(ticket)`, which renders under `translation.override(ticket.locale)` the new msgid "We received your email about Ticket %(number)s. Attachments are not accepted, so any files you attached were not kept. Please write the details in the text of your email." and queues it with kind `notice`. The notice must never set `first_reply_at` (`outbox._finish` stamps only REPLY; keep it so).
- **Admin stale-state fix.** `support/admin.py:TicketAdmin.save_model` must write `state`/`closed_at` only when `'state' in form.changed_data`. Otherwise a reply saved on a form opened before an inbound reopen would close the Ticket again. Replies still queue as before.
- **Migration.** One additive `support/migrations/0003_*`: `TicketMessage.inbound_key` CharField(64, null=True, blank=True, unique=True, editable=False); `kind` choices gain `visitor_email` and `notice`. No other change.
- **Log redaction.** Fixed outcome codes only: `support inbound outcome=<stored|duplicate|rejected> reason=<code> ticket=<number or ->`. Never log bodies, addresses, tokens, MessageIds or the secret. Every response from the view sets `response._has_been_logged = True`, so `django.request` never logs its path. A new `mawareeth/log_redaction.py` gives `redact(text)`, which replaces `/support/inbound/<segment>` with `/support/inbound/[redacted]`. Wire `RedactInboundSecret` (a `logging.Filter` that redacts the formatted message) onto the `console` handler in `LOGGING`. A gunicorn `RedactingLogger` (`mawareeth/gunicorn_logging.py`, subclass of `gunicorn.glogging.Logger`) redacts the access-log atoms `r` (request line), `U` (path) and `f` (referer) returned by `atoms()`; add `--logger-class mawareeth.gunicorn_logging.RedactingLogger` to the Dockerfile CMD. In `deploy/Caddyfile`'s global block, add `log default { format filter { wrap json; request>uri regexp ... } }` redacting the same segment. It must pass `caddy adapt --validate`.
- **Deploy config.** `SUPPORT_INBOUND_SECRETS` becomes an optional app key in `deploy/runtime.sh` (`optional_app_keys`; `validate_optional_values` enforces the same regex/2-entry rule) with a refusal case in `deploy/tests/test_compose_runtime.sh`. Document it in `deploy/README.md`: reply-domain MX routing to Brevo inbound parsing, the webhook URL `https://<DOMAIN>/api/v1/support/inbound/<secret>/`, two-step secret rotation (add new as second entry → `--rotate-config` deploy → switch Brevo URL → remove old → `--rotate-config`), and log redaction. Leave `deploy/runtime.env.example` unchanged (its strict schema allows no comments and the key is optional); document the key in the README only, including the production settings list at `:1097` as optional.
- **Strings.** The notice msgid gets ar/en/fr entries in `locale/*/LC_MESSAGES/django.po`, compiled with `uv run python manage.py compile_catalog`. List the AI-drafted ar/fr text in `deferred-work.md` under `## Story 13.4`.

**Never:**
- No Ticket choice from subject, threading headers or sender; never create a Ticket from inbound mail; never append to a Ticket other than the token's.
- No attachment download, storage or virus scanning; no use of Brevo `DownloadToken`.
- No new process, container, queue or thread; the notice goes only through `support.outbox` (`on_commit` deliver + existing retry command).
- No import from `engine`, `calc`, `presentation` or `api.case_commands` in `support`. No change to the 13.1 acknowledgement or existing msgstrs. No retention or deletion work (13.5) and no alerts (13.6).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Reply stored | Valid secret; one item, Recipients `[t-<token>@domain]`, open Ticket | 200; one `visitor_email` message with the extracted body; shows in admin inline | — |
| Duplicate / concurrent | Same MessageId posted twice (also as two threads racing) | Exactly one message; both requests 200 | IntegrityError → `duplicate` |
| Closed Ticket | Ticket closed with `closed_at` set | Message stored; state open, `closed_at` null | — |
| Attachments | Non-empty `Attachments` | Message stored; one `notice` outbox row in the Ticket locale, `Re:` subject, threaded; `first_reply_at` unchanged after it sends | — |
| Wrong secret / disabled | Wrong path secret, or `SUPPORT_INBOUND_SECRETS` empty; any method | 404; no DB rows; no `django.request` log naming the path | — |
| Rotation | Two secrets configured | Either secret accepted | — |
| Unknown / deleted token | Token matches no Ticket | 200; nothing stored; `rejected reason=unknown_recipient` | — |
| Ambiguous | Two different Ticket tokens in Recipients | 200; nothing stored; `ambiguous_recipient` | — |
| Subject spoof | Recipients name Ticket A, subject/InReplyTo name Ticket B | Stored on A only | — |
| No MessageId | Missing/empty MessageId | 200; nothing stored | `missing_message_id` |
| Malformed | Non-JSON, no `items`, empty list | 400; nothing stored | — |
| Too large | Body > 2 MiB | 413; nothing stored | — |
| DB failure | `DatabaseError` during store | 503 + Retry-After; no partial message; a retry stores it once | — |

</intent-contract>

## Code Map

- `support/models.py` -- `TicketMessage.KINDS` (add `VISITOR_EMAIL='visitor_email'`, `NOTICE='notice'`; max_length 16 fits), add `inbound_key`. `Ticket.reply_token` (unique, 32 hex), `state`, `closed_at`.
- `support/migrations/0002_outbox_in_reply_to_outbox_references_and_more.py` -- latest; `0003` depends on it. Generate with `uv run python manage.py makemigrations support`.
- `support/replies.py` -- `queue_reply` (whole file, 26 lines): threading (ack subject → `Re:`, In-Reply-To = latest earlier outbound, References = all) to generalise into `queue_message`.
- `support/outbox.py:76-87` `_finish` -- stamps `first_reply_at` only for `REPLY`; leave as is and test that a `notice` does not stamp it.
- `support/views.py:36-44` `_UnparsedBody`; `:95-113` bounded body read in `initial` + `handle_exception` for `_TooLarge`; `:79-86` `_compose` (ack subject). Mirror these for the webhook. **New** `support/inbound.py` holds the view and the item parser/store (keep parsing pure-functional for unit tests).
- `support/admin.py:103-111` `save_model` -- the stale-state fix.
- `api/urls.py:51-52` -- add `path('support/inbound/<str:secret>/', InboundEmailView.as_view(), name='support-inbound')` before the catch-all. `api/tests.py:133-148` `ApiRoutingTests` (ApiView subclass, catch-all last). `api/views.py:48` `ApiView`.
- `mawareeth/settings.py:404-412` -- support settings block; add `SUPPORT_INBOUND_SECRETS` (use `config(...)`, not `_required_production_setting`). `:481-516` `LOGGING` -- add `filters` + console handler filter.
- `Dockerfile:115` -- gunicorn CMD. gunicorn 26.2.0 `glogging.Logger.atoms(resp, req, environ, request_time)`. gunicorn imports `fcntl`, so its tests must `skipUnless` it imports (Windows dev); CI is Linux.
- `deploy/Caddyfile:1-10` global block (edge snippets define no `log`); Caddy 2.11.4 (`deploy/runtime-images.lock`). CI validates with `caddy adapt --validate` (`.github/workflows/django.yml:474-500`).
- `deploy/runtime.sh:60` `optional_app_keys`, `:288-305` `validate_optional_values`, `:444` snapshot passthrough (automatic). `deploy/tests/test_compose_runtime.sh:373-445` optional-key snapshot/refusal tests to mirror.
- `deploy/README.md:647` (upgrade-note style), `:1097` (production settings list).
- `support/tests.py:36-66` `SupportCase` helpers; `:422+` `OutboxTests` (mail.outbox, SMTP failure mocks); `TicketAdminTests` (13.3) for admin replies; `:781` `BoundaryTests`.
- `locale/{ar,en,fr}/LC_MESSAGES/django.po`; `calc/tests.py` checks compiled `.mo` matches `.po`.
- `_bmad-output/implementation-artifacts/deferred-work.md:825` -- `## Story 13.3` entry format.

## Tasks & Acceptance

**Execution:**
- `support/models.py` + `support/migrations/0003_*.py` -- new kinds, `inbound_key` -- dedupe schema owned by this story.
- `support/replies.py` -- `queue_message`, `queue_reply`, `queue_attachment_notice` -- one outbound path for replies and notices.
- `support/inbound.py` -- **NEW** `InboundEmailView` (auth in `initial` before anything; bounded body; catch-all `handle_exception` → 503 except 404/405/413/400 paths; `finalize_response` sets `_has_been_logged`) plus `parse_item` / `store_item` -- the webhook.
- `api/urls.py` -- route before the catch-all.
- `support/admin.py` -- state/closed_at saved only on state change.
- `mawareeth/settings.py` -- `SUPPORT_INBOUND_SECRETS` parsing/validation; LOGGING filter.
- `mawareeth/log_redaction.py`, `mawareeth/gunicorn_logging.py` -- **NEW** redaction helpers; `Dockerfile` CMD flag; `deploy/Caddyfile` global log filter.
- `deploy/runtime.sh`, `deploy/tests/test_compose_runtime.sh`, `deploy/README.md` -- optional key, validation, refusal test, operator docs.
- `locale/*/LC_MESSAGES/django.po` + `.mo`; `deferred-work.md` `## Story 13.4`.
- `support/tests.py` -- **NEW** `InboundTests` covering every I/O-matrix row (concurrency via two threads in `TransactionTestCase`, as existing support tests do), plus: no `Set-Cookie` on responses; `assertNoLogs('django.request')` on 404/400/503; logs captured from `mawareeth.support` contain neither the token, body, MessageId nor secret; stale admin form keeps an inbound-reopened Ticket open. `mawareeth/tests.py` -- `redact` / `RedactInboundSecret` tests and a gunicorn `RedactingLogger` test (skipped without `fcntl`).
- `support/tests.py` -- **NEW** end-to-end thread test: contact submission → owner admin reply → inbound visitor email (and a duplicate POST of it) → second owner reply. Assert the Ticket history is ack, reply, visitor_email, reply (plus the initial visitor message) with no duplicate, and that the second reply's `References` lists both earlier outbound Message-IDs (acknowledgement, first reply) and its `In-Reply-To` is the first reply's.

**Acceptance Criteria:**
- Given a visitor reply delivered by Brevo to the webhook with the correct secret, when the owner opens the Ticket in `/admin/`, then the reply appears in that Ticket's history as `visitor_email`, chosen only from the Recipients token.
- Given the acknowledgement, an owner answer, a visitor email reply (delivered twice) and a second owner answer, when the outgoing mails in `mail.outbox` are inspected, then all owner emails share one thread (`Re:` subject, References chain) and the Ticket holds exactly one copy of the visitor reply.
- Given `uv run python manage.py makemigrations --check --dry-run`, when run, then it reports no changes.
- Given the pinned Caddy image, when `caddy adapt --validate` runs on `deploy/Caddyfile` as CI does, then it succeeds.

## Spec Change Log

## Review Triage Log

### 2026-12-04 — Review pass
- layers: blind-hunter, edge-case-hunter, verification-gap, intent-alignment, cross-story-contract, run as one combined read-only codex call (deep tier, diff 70.6 kB). Patches re-engaged the step-03 sonnet implementation subagent (more than 3 files).
- verdicts: 34 findings — high 0, medium 5, low 24, false 4, maybe-false 1
- findings:
  - `[medium]` `[patch]` (blind) Stale browser form closes an inbound-reopened Ticket: admin re-loads the Ticket at POST, so the old `closed` value counts as a change — hidden `opened_state` field; state written only when the submitted state differs from it; test through the admin client.
  - `[low]` `[patch]` (blind) Skipping the Ticket UPDATE removed the row lock that serialized outbound queuing, so concurrent replies/notices can share a parent — `queue_message` locks the Ticket row first.
  - `[false]` `[reject]` (blind) Any IntegrityError counts as duplicate — the Ticket row is locked (FK cannot fail), every column is set and NULs are stripped; `inbound_key` is the only reachable constraint.
  - `[low]` `[reject]` (blind) Empty-secret URL falls to the API catch-all — it still returns 404 with no data and no secret; Brevo never calls it; a second route adds surface for a cosmetic envelope difference.
  - `[low]` `[patch]` (blind) `{"items":[null]}` returns 200 although the spec requires objects — non-dict items now 400; tests updated.
  - `[low]` `[patch]` (blind) Deep JSON nesting → RecursionError → retryable 503 — caught as invalid (400); tested.
  - `[low]` `[patch]` (blind) NUL-only extracted body beats a usable RawTextBody — candidates cleaned before the empty check; tested.
  - `[low]` `[patch]` (blind) Django drops empty comma entries that runtime.sh rejects — `_inbound_secrets(raw)` validates every split entry; `InboundSecretSettingTests` added.
  - `[low]` `[reject]` (blind) Each attachment notice sends SMTP synchronously within the request — bounded by EMAIL_TIMEOUT 10s, Brevo batches are small, and items already committed dedupe on retry; bounding per request adds new branching.
  - `[false]` `[reject]` (blind) Patch omits compiled `.mo` — deliberate (binary excluded from the review diff); the `.mo` files are modified in the tree, match the `.po` and are committed.
  - `[low]` `[reject]` (edge) Empty secret segment hits the catch-all — same as the blind empty-secret row.
  - `[low]` `[patch]` (edge) 405 `Allow` advertises OPTIONS — `http_method_names = ['post']`; test asserts `Allow: POST`.
  - `[maybe-false]` `[reject]` (edge) Chunked request without Content-Length reads empty and returns 400 — would need Brevo's actual request framing to settle; if true only low (Brevo would retry and alerting is 13.6), so rejected with this note.
  - `[low]` `[patch]` (edge) RecursionError → 503 — same fix as the blind row.
  - `[low]` `[patch]` (edge) Scalar-only items acknowledged — same fix as the blind `[null]` row.
  - `[low]` `[patch]` (edge) MessageIds differing in lone surrogates collapse to one key — `inbound_key` encodes with `surrogatepass`; tested.
  - `[low]` `[patch]` (edge) NUL-only extracted body skips fallbacks — same fix as the blind row.
  - `[low]` `[patch]` (edge) `strip_tags` SuspiciousOperation on deep HTML makes the batch a 503 loop — caught, HTML candidate treated as empty; tested.
  - `[false]` `[reject]` (edge) Non-`inbound_key` IntegrityError acknowledged — same refutation as the blind row.
  - `[low]` `[patch]` (edge) Settings accept interior empty entries — same fix as the blind row.
  - `[medium]` `[patch]` (edge) Gunicorn logger test would raise KeyError on Linux (missing RAW_URI/SERVER_PROTOCOL, float request time) — environ completed and `timedelta` passed.
  - `[low]` `[patch]` (edge) Concurrent reply-only saves share a parent — same fix as the blind lock row.
  - `[medium]` `[patch]` (edge) Stale admin form closes a reopened Ticket — same fix as the blind stale-form row.
  - `[low]` `[patch]` (edge) `Procfile` starts gunicorn without the redacting logger — `--logger-class` added.
  - `[medium]` `[patch]` (verification-gap) Stale-form test bypassed the admin POST — replaced by an admin-client test (same group as the stale-form rows).
  - `[low]` `[patch]` (verification-gap) No replay check for a later item failing in a batch — test: second notice fails → 503, item 1 committed, replay yields one message and one notice per item.
  - `[low]` `[patch]` (verification-gap) Bounded stream read untested — RequestFactory test with understated Content-Length → 413.
  - `[low]` `[reject]` (verification-gap) Caddy validation cannot prove the filter redacts — verified at runtime instead: pinned Caddy 2.11.4 with the same `log default` block, request to `/api/v1/support/inbound/<secret>/` through a dead upstream; the error log shows `/support/inbound/[redacted]/` and 0 secret occurrences. A CI runtime log harness is new infrastructure.
  - `[low]` `[patch]` (verification-gap) Thread test never rendered the admin history — it now GETs the change page and asserts the visitor email body and kind.
  - `[medium]` `[patch]` (verification-gap other) Gunicorn test KeyError on Linux CI — same fix as the edge row.
  - `[false]` `[reject]` (intent-alignment) Readings "whole epic" vs "next story of epic 13" — descriptive; `epic 13` was resolved to its next backlog story (13.4) per sprint-status, and 13.5/13.6/13.8 remain backlog.
  - `[low]` `[patch]` (cross-story) Non-object batch acknowledged with 200 — same fix as the blind `[null]` row.
  - `[low]` `[patch]` (cross-story) 405 envelope/Allow unverified — same fix as the edge Allow row.
  - `[low]` `[reject]` (cross-story) Absent-secret 404 variant falls to the catch-all envelope — same as the blind empty-secret row; no consumer parses this response.

## Design Notes

Policy choices the epic left open (recorded here and in the test fixtures, per the story's ASSUMPTION): ambiguous or unknown recipients and missing MessageId are dropped with 200, because Brevo retrying a permanently bad item cannot help. Only storage failures return 503. Dedupe is global by a sha256 of the normalised MessageId, which keeps the column fixed-length whatever the header's length. The notice reuses the reply threading so the visitor sees it in the same thread. It is its own `notice` kind so that the first-reply time stays owner-only.

Store sketch:

```python
with transaction.atomic():
    ticket = Ticket.objects.select_for_update().filter(reply_token=token).first()
    if ticket is None: return REJECTED, 'unknown_recipient'
    try:
        with transaction.atomic():
            TicketMessage.objects.create(ticket=ticket, kind=TicketMessage.VISITOR_EMAIL, body=body, inbound_key=key)
    except IntegrityError:
        return DUPLICATE, None
    if ticket.state == Ticket.CLOSED:
        Ticket.objects.filter(pk=ticket.pk).update(state=Ticket.OPEN, closed_at=None)
    if attachments: queue_attachment_notice(ticket)
```

## Verification

**Commands:**
- `uv run python manage.py makemigrations --check --dry-run` -- expected: "No changes detected".
- `uv run python manage.py test support mawareeth.tests api.tests.ApiRoutingTests calc.tests --noinput --parallel 2 --exclude-tag slow` -- expected: pass (no `--keepdb`: migration added).
- `uv run python manage.py compile_catalog` then `git status` -- expected: `.mo` files updated alongside `.po`.
- Caddy validation as in `.github/workflows/django.yml:474-500` with `CADDY_IMAGE` from `deploy/runtime-images.lock`, run via local Docker for the blue route -- expected: valid; skip with a note if Docker cannot pull.
- `bash deploy/tests/test_compose_runtime.sh` -- expected: pass; if it cannot run on this Windows host at baseline either, record that and rely on CI.

## Auto Run Result

- Status: done.
- Summary: visitor email replies now return to their Ticket. A Brevo inbound-parsing webhook at `POST /api/v1/support/inbound/<secret>/` authenticates by a rotatable path secret (constant-time, at most two secrets), chooses the Ticket only from the `t-<token>@<reply domain>` address in Recipients, and stores each email once (sha256 of its MessageId, unique) as a `visitor_email` message in the Ticket's admin history, atomically before acknowledging. Closed Tickets reopen; attachments are dropped and a localized `notice` goes back into the thread without setting the first-reply time. Unknown/ambiguous recipients, missing MessageId and malformed items are dropped with 200; storage failures return 503 so Brevo retries. Django, gunicorn and Caddy logs redact the secret.
- Files changed:
  - `support/inbound.py` (new) -- the webhook view, item parsing and atomic store.
  - `support/replies.py` -- `queue_message` (Ticket row lock + threading), `queue_reply`, `queue_attachment_notice`.
  - `support/models.py`, `support/migrations/0003_inbound_key_and_message_kinds.py` -- `inbound_key`, kinds `visitor_email` and `notice`.
  - `support/admin.py` -- hidden `opened_state`; state written only when the owner changed it.
  - `api/urls.py` -- the inbound route before the catch-all.
  - `mawareeth/settings.py` -- `SUPPORT_INBOUND_SECRETS` via `_inbound_secrets()`; redaction filter on the console handler.
  - `mawareeth/log_redaction.py`, `mawareeth/gunicorn_logging.py` (new) -- path-secret redaction for Python logging and gunicorn access logs.
  - `Dockerfile`, `Procfile` -- gunicorn `--logger-class`.
  - `deploy/Caddyfile` -- global `log default` filter redacting the secret in `request>uri`.
  - `deploy/runtime.sh`, `deploy/tests/test_compose_runtime.sh`, `deploy/README.md` -- optional key, validation, tests, operator docs (MX routing, webhook URL, two-step rotation, redaction).
  - `locale/{ar,en,fr}/LC_MESSAGES/django.po` and `.mo` -- the attachment notice.
  - `support/tests.py` -- `InboundTests`, `InboundThreadTests`; `mawareeth/tests.py` -- redaction, settings and gunicorn logger tests.
  - `_bmad-output/implementation-artifacts/deferred-work.md` -- native review of the ar/fr notice.
- Review: 34 findings; 22 patched (5 medium in two root-cause groups — stale admin form, gunicorn test — and 17 low), 0 deferred; rejected: 6 low (empty-secret catch-all x3, synchronous notice SMTP, Caddy CI runtime harness — verified manually instead), 1 maybe-false (chunked framing) and 4 false, with reasons in the triage log.
- Follow-up review recommended: true. Two medium entries were patched. The specific unverified risk: `mawareeth/tests.py` `test_gunicorn_access_log_atoms_are_redacted` and `RedactingLogger.atoms` have never run (skipped on Windows for lack of `fcntl`); the first Linux CI run must confirm gunicorn access logs redact the secret.
- Verification after patches: `makemigrations --check --dry-run` -- No changes detected; `manage.py test support mawareeth.tests api.tests.ApiRoutingTests calc.tests --noinput --parallel 2 --exclude-tag slow` -- Ran 399 tests, OK (skipped=1, the gunicorn test); `compile_catalog` leaves `.mo` in step with `.po`; `bash deploy/tests/test_compose_runtime.sh` -- passed; pinned Caddy 2.11.4 `caddy adapt --validate` (blue route, as CI) -- valid, upstream present; Caddy runtime log check -- secret redacted, 0 occurrences.
- Residual risks: real Brevo payloads and MX routing are untested here (13.6 verifies on the shared host); a chunked request without Content-Length would be read as empty (400); a webhook batch with many attachment items sends notices synchronously within the request; the ar/fr notice text is AI-drafted.
