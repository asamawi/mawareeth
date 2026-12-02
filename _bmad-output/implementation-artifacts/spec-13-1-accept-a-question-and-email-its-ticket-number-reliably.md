---
title: 'Story 13.1: Accept a question and email its Ticket number reliably'
type: 'feature'
created: '2026-12-02'
status: 'done'
baseline_revision: '23738dfe301d92e2c9ecf51d3c6c953df8ce9b08'
review_loop_iteration: 0
followup_review_recommended: true
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-13-context.md'
warnings: ['oversized']
deferred: []
---

<intent-contract>

## Intent

**Problem:** A visitor who is confused by a result has no way to ask a question. There is no `support` app, no Contact endpoint, no way to send them a Ticket number reliably, and no shared PostgreSQL admission store for per-IP limits (AD-23, AD-24).

**Approach:** Add a `support` Django app with Ticket, TicketMessage and Outbox models. Add two session-boundary JSON endpoints: one gives the web app the topics and a signed form token, and one accepts a submission. An admitted, valid submission commits its Ticket, first message and acknowledgement outbox row in one transaction. A bounded after-commit send then goes through the existing Brevo SMTP settings. A management command, run by a systemd timer in the active slot, retries failed sends with backoff for 24 hours, then marks the row failed so the operator is alerted. Per-IP admission uses a new shared `RateWindow` table in `metrics`. It is atomic, works across workers and slots, and fails closed. The web Contact page is Story 13.2. Admin replies are 13.3, inbound mail is 13.4, and retention is 13.5.

## Boundaries & Constraints

**Always:**
- **One transaction.** The Ticket, its first visitor `TicketMessage`, the acknowledgement `TicketMessage` and its `Outbox` row commit in one `transaction.atomic()`. The SMTP send runs only after commit, via `transaction.on_commit`. A rollback sends nothing.
- **What a Ticket stores.** Only the topic code, the message, the email, the Locale and the optional Case link the visitor typed, plus system fields:
  - number, which is the primary key and is shown as the Ticket number
  - `state` open/closed, default open, and a nullable `closed_at`
  - nullable `first_reply_at`
  - a unique `reply_token` of 32 lowercase hex characters from `secrets.token_hex(16)`
  - a unique `idempotency_key` (UUID)
  - `created_at` in UTC

  Nothing comes from the session, the Case, the user or the profile. A supplied Case link is stored as a string and never fetched.
- **Topics.** They come from one ordered, version-controlled definition in `support/topics.py`: stable snake_case codes with gettext labels. The codes are `question_about_result`, `api_access` and `something_else`. Validation and the topics endpoint both read this definition. An unknown code is rejected. `api_access` creates an ordinary Ticket.
- **The acknowledgement email.** It is rendered once, in the submission Locale, under `translation.override`. The outbox row stores the subject, plain-text body, recipient, `Reply-To: t-<reply_token>@<SUPPORT_REPLY_DOMAIN>` and a stable `Message-ID`, which is generated once with `make_msgid(domain=SUPPORT_REPLY_DOMAIN)` and reused on every retry. The From address is `DEFAULT_FROM_EMAIL`. The body gives the Ticket number and says the visitor can reply to the email. It does not echo the message.
- **First reply.** An acknowledgement never sets `first_reply_at`.
- **Claiming a row.** A short transaction claims it with `select_for_update(skip_locked=True)` and sets `status='sending'`, a `claimed_until` lease of 120 s and `attempts += 1`. The SMTP send runs outside any transaction with `EMAIL_TIMEOUT`. A row is marked `sent` (with `sent_at`) only if it still holds that claim. A failure records only the exception class name and schedules `next_attempt_at` by backoff: 1, 5, 15 and 60 minutes, then every 3 hours. Once 24 h have passed since `created_at`, the row is set to `failed`. A `sent` row is never claimed again. A `sending` row whose lease has expired can be claimed again; this is the documented at-least-once ambiguity.
- **Request order.**
  1. Reject a body over 64 KiB before JSON parsing (413).
  2. Validate the fields.
  3. Check the honeypot and the signed form token: reject if under `SUPPORT_CONTACT_MIN_SECONDS` (3) old, or over 24 h old, or forged.
  4. Look up the idempotency key. On replay, return the existing Ticket and consume no admission.
  5. Admit through `metrics.admission`: per IP, `SUPPORT_CONTACT_PER_IP_PER_HOUR` (5) per fixed one-hour window.
  6. Create the Ticket.
- **Admission store.** It stores `HMAC-SHA256(SECRET_KEY, ident)` hex, never the raw IP. `ident` comes from the existing `ClientThrottle.get_ident` (trusted `X-Forwarded-For` with `NUM_PROXIES`, IPv6 grouped by /64). A store error fails closed with 503 and `Retry-After`. Over the limit returns 429 with `Retry-After` and JSON `retry_after` (seconds) and `retry_at` (ISO UTC).
- **CSRF.** Both endpoints are anonymous session-boundary views that enforce CSRF on POST (`CsrfProtectedWrites` / `SessionAuthentication().enforce_csrf`). The GET endpoint uses `ensure_csrf_cookie` and `never_cache`.
- **Logs.** Logs and exceptions carry only fixed outcome codes, Ticket and outbox ids, and exception class names. They never contain bodies, email addresses, IPs, reply tokens, idempotency keys, form tokens or Case links.
- **Copy.** New user-facing text (topic labels, email subject and body, error details if any are shown) goes into the ar/en/fr `django.po` files and the compiled `.mo`. Each new ar and fr msgstr is listed in `deferred-work.md` for native review.

**Never:**
- `support` imports nothing from `engine`, `calc`, `presentation` or `api.case_commands`.
- No API-key, calculation or analytics tables.
- No threads, Celery, new service or new container.
- No admin queue (13.3), inbound webhook (13.4), retention or cleanup command (13.5), and no web Contact page or WhatsApp link (13.2).
- Never send the acknowledgement inside the transaction, never re-send a `sent` row, and never fake success for a rejected submission.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Happy path | valid fields, token ≥3 s old, new key, under limit, SMTP ok | 201 `{"ticket": {"number": N}, "email": "sent"}`; outbox `sent` | — |
| SMTP down | same, SMTP raises or times out | 201 `{"ticket": {"number": N}, "email": "pending"}`; outbox pending with `next_attempt_at` | exception class logged only |
| Replay | same `idempotency_key` again (even when over the limit) | 200 with the same number and the current email status; no new rows, no admission consumed | — |
| Unknown topic or locale | `topic: "x"` or `locale: "de"` | 400 `{"error": "invalid", "fields": {...}}`; no Ticket or outbox row | — |
| Bad fields | invalid email, empty message, message >5,000 chars, Case link not http(s) or >500 chars | 400 `{"error": "invalid", "fields": {...}}` with per-field codes | — |
| Honeypot or timing | honeypot `website` non-empty, or token <3 s old, >24 h old or forged | 400 `{"error": "rejected"}`; no rows; no admission consumed | — |
| Oversized body | body >64 KiB | 413 `{"error": "too_large"}` before parsing | — |
| Over limit | 6th admitted submission from one IP within the hour | 429, `Retry-After` header, `retry_after` and `retry_at` | — |
| Store down | `RateWindow` query raises `DatabaseError` | 503 `{"error": "unavailable"}` with `Retry-After` | fail closed |
| Missing CSRF | POST without the token | 403 | — |
| Concurrent retry | two `send_support_outbox` runs at once | each row is claimed by exactly one run | `skip_locked` |
| 24 h elapsed | row still unsent 24 h after creation | `status='failed'`; command prints `failed_total>0`; alert fires | — |

</intent-contract>

## Code Map

- `api/throttling.py:6-27` -- reuse `ClientThrottle().get_ident(request)` for the client ident (DRF's trusted XFF with `NUM_PROXIES=2` from `mawareeth/settings.py:355-358`; IPv6 grouped by /64).
- `api/permissions.py:5-16` (`CsrfProtectedWrites`), `api/views.py:47-77` (`ApiView`, `SessionView` with `ensure_csrf_cookie`) -- the pattern for anonymous CSRF-checked POSTs.
- `api/views.py:592-643` (`SavedCaseCreateView._replay`) and `api/models.py:18-31` (`SavedCaseCreateRequest` unique constraint) -- the existing idempotent-create precedent. On an `IntegrityError` for a concurrent duplicate key, return the winner.
- `api/urls.py` -- add the support routes before the catch-all `re_path(r'^.*$', NotFoundView)`: `support/contact/` (GET) and `support/tickets/` (POST), importing from `support.views`.
- `api/invites.py:18-34` -- the localized email precedent (`translation.override`, gettext, `DEFAULT_FROM_EMAIL`). Do not copy its in-transaction `send_mail`.
- `metrics/record.py` -- the `on_commit` precedent and the raw `INSERT … ON CONFLICT` upsert style (`_upsert`) to copy for an atomic RateWindow increment with `RETURNING count`. Its logging style records the exception class only.
- `metrics/models.py`, `metrics/migrations/`, `metrics/apps.py`, `metrics/tests.py` -- the app layout to copy. Tests use `TestCase`, plus `TransactionTestCase` where commit behaviour matters.
- `i18n/__init__.py:15-59` -- `published_codes()` validates the submitted Locale.
- `mawareeth/settings.py:377-400` (mail block: `_required_production_setting`, `EMAIL_TIMEOUT=10`, `DEFAULT_FROM_EMAIL`), `:196-219` (`INSTALLED_APPS`), `:470-504` (LOGGING) -- add the `support` app, `SUPPORT_REPLY_DOMAIN` (required in production and validated as a hostname; dev default `reply.localhost`) and the three numeric limits.
- `mawareeth/tests.py:30-49,206-224` -- `load_settings_module` and the Brevo setting tests to mirror for `SUPPORT_REPLY_DOMAIN`. The production baseline env needs the new key.
- `deploy/runtime.env.example`, `deploy/runtime.sh` (runtime keys and app snapshot near `:66` and `:435-440`), `deploy/compose.yaml:3-6` -- pass `SUPPORT_REPLY_DOMAIN` through to the app.
- `deploy/monitor.sh:89,392-430,707-724` -- the clear-sessions job: active-slot guard, `docker exec` with a timeout, unit content and timer install. `deploy/tests/test_monitor.sh:21-24` allows only the marked clear-sessions block to touch containers.
- `deploy/monitoring/mawareeth-alerts.yml`, `deploy/README.md` -- alert rules and runbook anchors.
- `locale/{ar,en,fr}/LC_MESSAGES/django.po|.mo` -- gettext catalogs. Both `.po` and `.mo` are committed. Use `git log -- locale/ar/LC_MESSAGES/django.mo` to find how earlier stories compiled the `.mo`, and compile the same way. `web/scripts/i18n.mjs` is Epic 8's validator.
- `_bmad-output/implementation-artifacts/deferred-work.md` -- add a Story 13.1 section listing new ar and fr msgstrs for native review, plus open configuration questions: window retention, and cleanup of delivered outbox rows (13.5).

## Tasks & Acceptance

**Execution:**
- `metrics/models.py`, `metrics/migrations/000N_ratewindow.py`, `metrics/admission.py` -- add a `RateWindow(scope, subject, window_start, count)` model, unique on `(scope, subject, window_start)`, in an additive migration. Add `admit(scope, ident, limit, window_seconds) -> Admission(allowed, retry_after_seconds)`, which runs one atomic upsert in its own `transaction.atomic()` and hashes the ident with an HMAC. Raise `AdmissionUnavailable` on `DatabaseError`. The `scope` value names the caller, e.g. `contact`, so the store can be shared.
- `support/__init__.py`, `apps.py`, `models.py`, `migrations/0001_initial.py`, `topics.py`, `outbox.py`, `views.py`, `forms.py` (or equivalent validation module), `management/__init__.py`, `management/commands/__init__.py`, `management/commands/send_support_outbox.py` -- build the app as the Boundaries describe:
  - `Ticket`, `TicketMessage` (kind `visitor`/`acknowledgement`, body, created_at) and `Outbox` (one-to-one with its `TicketMessage`; to, reply_to, subject, body, unique `message_id`, status `pending`/`sending`/`sent`/`failed`, attempts, `next_attempt_at`, `claimed_until`, `claim_token`, `sent_at`, `last_error`, `created_at`), with indexes for the claim query.
  - `outbox.deliver(outbox_id)` and `outbox.process(limit, deadline)`.
  - The command takes `--limit` (default 50) and `--max-seconds` (default 240). It processes due rows, sets rows older than 24 h to `failed`, and prints one line `support_outbox sent=<n> retried=<n> failed_total=<n>`. It exits 0 unless the database is unreachable.
- `mawareeth/settings.py`, `mawareeth/tests.py` -- add the `support` app, `SUPPORT_REPLY_DOMAIN`, `SUPPORT_CONTACT_PER_IP_PER_HOUR=5`, `SUPPORT_CONTACT_MIN_SECONDS=3` and `SUPPORT_MESSAGE_MAX_CHARS=5000`, with tests for the production-required value and an invalid hostname.
- `api/urls.py` -- register the two routes before the catch-all.
- `deploy/runtime.env.example`, `deploy/runtime.sh`, `deploy/compose.yaml` (only if keys are listed there), and the matching `deploy/tests/*` -- carry `SUPPORT_REPLY_DOMAIN` like the other required runtime keys.
- `deploy/monitor.sh`, `deploy/tests/test_monitor.sh` -- add a `support-outbox` subcommand inside the container-allowed block (rename or extend its markers, and keep the test's guard meaningful). It runs `python manage.py send_support_outbox` in the active-slot container with the same guard and timeouts, parses `failed_total`, and atomically writes `$textfile_dir/mawareeth-support.prom` with `mawareeth_support_outbox_failed <n>` and `mawareeth_support_outbox_last_success_timestamp_seconds <epoch>`. Install `mawareeth-support-outbox.service` and `.timer` to run every 5 minutes (`OnCalendar=*:0/5`, `Persistent=true`), and enable them in `install`. Add offline tests that mirror the clear-sessions tests.
- `deploy/monitoring/mawareeth-alerts.yml`, `deploy/README.md` -- add `MawareethSupportMailUndelivered` (`mawareeth_support_outbox_failed > 0`, `for: 5m`, warning) and `MawareethSupportOutboxStale` (last success older than 30 min, while the series exists), each with a runbook anchor and an alert-table row.
- `locale/*/LC_MESSAGES/django.po|.mo`, `deferred-work.md` -- add the new copy and the native-review entries.
- `support/tests.py` (plus `metrics` admission tests) -- cover every I/O Matrix row:
  - Commit and rollback behaviour, using `TransactionTestCase` or `captureOnCommitCallbacks`.
  - `locmem` mail: Message-ID stability across a failure and retry, Reply-To, Locale-specific subject, and that `first_reply_at` stays null.
  - Claiming that skips a locked row (open a competing `select_for_update` in a second connection or thread).
  - That an expired `sending` lease is reclaimable and a `sent` row is never resent.
  - The 24 h failure and the command's output line.
  - A `RateWindow` failure that returns 503.
  - That no raw IP is stored (assert on the `subject` column).
  - That captured logs carry no message, email, token or IP for a submission (`assertLogs`/`assertNoLogs` over the `mawareeth.support` logger plus a full submission run).
  - An import-boundary test: `support` imports no `engine`, `calc` or `presentation`.

**Acceptance Criteria:**
- Given `GET /api/v1/support/contact/?locale=fr`, when called anonymously, then it returns `{"topics": [{"code", "label"}…], "form_token", "limits": {"message_max": 5000}}` with French labels in definition order, sets the CSRF cookie and is `no-store`; an unpublished locale falls back by `resolve_locale`.
- Given a new topic is appended to `support/topics.py` with its gettext label, when the tests run, then submission and the topics endpoint accept it with no model, migration or view change (covered by a test that patches the definition).
- Given a committed submission, when the database is inspected, then no column of Ticket, TicketMessage or Outbox holds session, Case, user or IP data beyond what the visitor typed.
- Given the deploy offline suites, when run, then the new timer and service content, the active-slot guard, the textfile metric and both alert rules are asserted.

## Spec Change Log

## Review Triage Log

### 2026-12-02 — Review pass

The five review layers ran as one combined read-only Codex call (deep tier, because the diff was about 118 kB). Patches went back to the step-03 Sonnet implementation subagent, because they touched more than 3 files.

- verdicts: 47 findings: high 2, medium 13, low 31, false 1, maybe-false 0
- findings:
  - **Blind Hunter:**
    - `[medium]` `[patch]` A whitespace-only email passes validation, so a Ticket commits with no recipient. Fix: after trimming, an empty email is `required`, with a test.
    - `[medium]` `[patch]` A message with NUL or a lone surrogate passes validation, then PostgreSQL raises and the visitor gets a 500. Fix: free-text fields containing either are `invalid`, with tests for message and Case link.
    - `[medium]` `[patch]` The body cap ran inside `post()`, after DRF had already parsed the JSON during CSRF enforcement. Fix: `TicketCreateView.initial()` checks Content-Length and does a bounded read before authentication and permissions, and a passthrough parser stops DRF parsing the body.
    - `[low]` `[patch]` A database error on the replay lookup gave a 500 instead of the fail-closed 503. Fix: a `DatabaseError` there answers `503 unavailable` with `Retry-After`, with an HTTP test.
    - `[low]` `[reject]` Two concurrent requests with one key can both miss the replay check, and the second may get 429 at the quota boundary. Rare: it needs a duplicate in flight exactly at the 5th request. The fix needs serialization by key (new locking), which adds complexity.
    - `[low]` `[patch]` The 3-second check used whole seconds, so a token could pass after about 2.01 s. Fix: the signed value carries the issue time in milliseconds, with a patched-clock test (2.99 s rejected, 3.0 s accepted).
    - `[low]` `[patch]` A hostname up to 253 characters could overflow `reply_to` and `message_id`, rolling back every submission. Fix: settings refuse a `SUPPORT_REPLY_DOMAIN` over 200 characters, with a settings test.
    - `[low]` `[reject]` A row that crosses 24 h during a batch can get one more attempt. Negligible: one extra send attempt seconds after the cutoff, and the fix adds a per-claim cutoff guard.
    - `[medium]` `[patch]` The runbook's requeue procedure was re-failed at once by `expire()`, because `created_at` stayed more than 24 h old. Fix: the runbook also resets `created_at` and `attempts`, and says why.
    - `[medium]` `[patch]` `cmd_clear_sessions` called `check_support_timeout`, so a bad support setting blocked session cleanup. Fix: the call is removed there and kept for the support-outbox job and install.
    - `[low]` `[reject]` `MawareethSupportOutboxStale` is silent when the series never existed (timer never installed). `monitor.sh install` installs the timer with the rest, and failed runs are already caught by `MawareethSystemdUnitFailed`. Covering absence needs another `absent()` branch for an unlikely state.
    - `[low]` `[reject]` Fixed clock-hour windows allow up to 10 submissions in a rolling hour that spans a boundary. "5 per hour" is met per window, as the spec planned. A rolling window would mean new storage or queries for a marginal abuse gain.
  - **Edge Case Hunter:**
    - `[medium]` `[patch]` The size guard ran after the CSRF permission had read the body. Same root and fix as the Blind Hunter's body-cap finding.
    - `[medium]` `[patch]` Malformed JSON with a CSRF cookie got DRF's `{"detail"}` 400 instead of the endpoint's own error shape. Same root: the passthrough parser plus `post()` parsing now always gives `{"error":"invalid","fields":{}}`, with a test.
    - `[medium]` `[patch]` A trimmed-empty email. Same root and fix as the Blind Hunter's whitespace-email finding.
    - `[medium]` `[patch]` NUL or a lone surrogate gives a 500. Same root and fix as the Blind Hunter's finding.
    - `[low]` `[patch]` Second-precision issue time. Same root and fix as the Blind Hunter's 3-second finding.
    - `[low]` `[patch]` The replay lookup when the database is down. Same root and fix as the Blind Hunter's finding.
    - `[low]` `[reject]` A concurrent replay can exceed the quota. Same as the Blind Hunter's rejected finding.
    - `[low]` `[reject]` `retry_at` can drift by the length of the upsert. Negligible: milliseconds, and `retry_after` comes from the window itself. The fix adds plumbing.
    - `[low]` `[patch]` An overlong reply address or Message-ID. Same root and fix as the Blind Hunter's hostname-length finding.
    - `[low]` `[reject]` A row crossing 24 h mid-batch. Same as the Blind Hunter's rejected finding.
    - `[medium]` `[patch]` The runbook requeue was re-failed. Same root and fix as the Blind Hunter's finding.
    - `[medium]` `[patch]` The support timeout check gated session cleanup. Same root and fix as the Blind Hunter's finding.
    - `[high]` `[patch]` The Dockerfile's build-time `collectstatic` and `check --deploy` run with `DJANGO_ENV=production` but did not set `SUPPORT_REPLY_DOMAIN`, so the release image build would fail at settings import. Fix: `SUPPORT_REPLY_DOMAIN=reply.build.example.invalid` added to both. A settings import with the build environment was checked locally.
    - `[low]` `[reject]` `--max-seconds` can be exceeded by expiry or by one in-flight SMTP send. The overrun is bounded by the 10 s `EMAIL_TIMEOUT`, and the wrapper's inner and outer timeouts in `monitor.sh` bound the run anyway.
    - `[low]` `[reject]` Every `DatabaseError` is reported as "database unreachable". This is wording in an operator error message only; the exit status is right.
  - **Verification Gap Reviewer:**
    - `[medium]` `[patch]` The oversized-body test missed DRF's real parser. The new tests send 70 KiB and 3 MB bodies with CSRF through the real route, and assert JSON 413 and that `JSONParser.parse` is never called.
    - `[low]` `[patch]` No test covered the database failing on the replay lookup. One was added (Blind Hunter replay-lookup group).
    - `[low]` `[patch]` The 3-second boundary was not tested. A patched-clock boundary test was added (Blind Hunter 3-second group).
    - `[low]` `[reject]` The accuracy of the 429 reset time is not tested. Negligible drift, as in the Edge Case Hunter's `retry_at` finding.
    - `[low]` `[patch]` Nothing tested `--limit` or `--max-seconds`. Tests were added: the real command with `--limit 2` leaves the rest pending, and a passed monotonic deadline claims nothing.
    - `[medium]` `[patch]` On an existing host's first upgrade, the new required key changes the snapshot hash, so the next deploy needs `--rotate-config`. Fix: an explicit upgrade note in `deploy/README.md`. A shell test of the old-schema upgrade was not added; that path is the existing documented rotation.
    - `[high]` `[patch]` The production image build fails without the setting. Same root and fix as the Edge Case Hunter's Dockerfile finding.
  - **Intent Alignment Auditor:**
    - `[false]` `[reject]` The diff implements the "first story" reading (13.1) of `epic 13`. The other readings (the whole epic, real mailbox and host evidence) are assigned to Stories 13.2 to 13.6 in `epics.md:2421-2599`, so there is no defect in this story.
  - **Cross-Story Contract Reviewer:**
    - `[low]` `[reject]` Only two topic labels are asserted. Labels come from one data-driven tuple and are rendered by the same loop, so a missing label for one code is not plausible, and no consumer exists yet (13.2).
    - `[low]` `[patch]` Submitting with `case_link` and `website` omitted was untested. A test was added (201).
    - `[low]` `[patch]` Explicit `null` for both was untested. A test was added (201).
    - `[low]` `[patch]` The `email` field of the replay `sent` envelope was not asserted. The full envelope is now asserted.
    - `[low]` `[patch]` The replay `pending` envelope was untested. A test was added.
    - `[low]` `[patch]` The empty `fields` map was not asserted. The full envelope is now asserted (body-cap and parser group).
    - `[low]` `[patch]` The DRF parser-error 400 envelope. Fixed by the passthrough parser (body-cap and parser group).
    - `[low]` `[patch]` An HTML 400 for bodies over Django's upload cap. Fixed by the size check in `initial()` (body-cap and parser group).
    - `[low]` `[reject]` The 403 CSRF body is not asserted. This is DRF's standard `detail` envelope, shared by every existing session endpoint, and no consumer of this route exists yet.
    - `[low]` `[reject]` 415 on the wrong media type is untested. This is standard DRF behaviour, and no consumer exists.
    - `[low]` `[reject]` The 405 envelope is untested. This is standard DRF behaviour, and no consumer exists.
    - `[low]` `[reject]` The OPTIONS metadata is untested. This is standard DRF behaviour, and no consumer exists.

## Design Notes

**Form token.** `django.core.signing.TimestampSigner(salt='support.contact').sign(<random nonce>)` is issued by the GET endpoint. The POST checks it with `unsign(max_age=24h)` and rejects it if `now - timestamp < MIN_SECONDS`. No cookie or fingerprint is involved, which keeps it tracking-free. The token is not single-use; the idempotency key and per-IP admission handle repeats.

**Atomic admission.** One statement, in its own atomic block before the Ticket transaction, so a poisoned transaction cannot affect the create:

```sql
INSERT INTO metrics_ratewindow (scope, subject, window_start, count) VALUES (%s,%s,%s,1)
ON CONFLICT (scope, subject, window_start) DO UPDATE SET count = metrics_ratewindow.count + 1
RETURNING count
```

If the count is over the limit, the call is not allowed, and `retry_after = window_start + window - now`. Over-limit calls still increment the count. That is harmless and needs no rollback.

**Response email status.** After the atomic block, read the outbox row's status: `sent` maps to `"sent"`, and anything else maps to `"pending"`. Story 13.2 shows these truthfully.

**Concurrent replay.** If two requests with the same key race, the second `INSERT` hits the unique constraint. Catch the `IntegrityError` outside the inner atomic block, re-read and return the winner with 200. Its admission unit has already been consumed, which is acceptable.

## Verification

**Commands:**
- `uv run python manage.py makemigrations --check --dry-run` -- expected: no changes.
- `uv run python manage.py test support metrics mawareeth.tests api.tests --noinput --parallel 2 --exclude-tag slow` -- expected: pass. Run it without `--keepdb`, because this story adds migrations.
- `bash deploy/tests/test_monitor.sh` and every other `deploy/tests/test_*.sh` whose subject file changed (Git Bash; rule-tool sections may skip) -- expected: exit 0.
- `cd web && npm run i18n` -- expected: pass.
- `git grep -nE "^(from|import) (engine|calc|presentation)" -- support/` -- expected: no output.

## Auto Run Result

**Summary:**
- A new `support` app accepts a Contact question with no sign-in. One PostgreSQL transaction commits a numbered Ticket, the visitor's message, the acknowledgement message and its outbox row.
- After commit, a bounded send through Brevo SMTP emails the Ticket number in the submission Locale. The email has a stable Message-ID and `Reply-To: t-<token>@<SUPPORT_REPLY_DOMAIN>`.
- `send_support_outbox`, run every 5 minutes by `mawareeth-support-outbox.timer` in the active slot, retries with backoff for 24 hours and then marks the row failed. `MawareethSupportMailUndelivered` alerts on failed rows, and `MawareethSupportOutboxStale` alerts when the job stops running.
- Rows are claimed with `skip_locked` and a lease, and a `sent` row is never sent again.
- Admission uses a new shared, HMAC-keyed `metrics.RateWindow` store with an atomic upsert:
  - 5 per IP per hour;
  - 429 with `Retry-After`;
  - 503 when the store fails.
- Contact intake also has a honeypot, a signed 3-second form token, a 64 KiB body cap applied before parsing, a 5,000-character message cap, and idempotent replay.

**Files changed:**
- **Admission store:**
  - `metrics/models.py` and `metrics/migrations/0002_ratewindow.py`: the `RateWindow` model and its additive migration.
  - `metrics/admission.py`: the shared `admit()`, which fails closed.
  - `metrics/tests.py`: admission tests.
- **`support` app:**
  - `support/models.py` and `support/migrations/0001_initial.py`: Ticket, TicketMessage and Outbox.
  - `support/topics.py`: the one data-driven topic definition (`question_about_result`, `api_access`, `something_else`).
  - `support/forms.py`: field validation and the millisecond signed form token.
  - `support/views.py`: `GET support/contact/` and `POST support/tickets/`.
  - `support/outbox.py`: claim, send, guarded finish, backoff and expiry.
  - `support/management/commands/send_support_outbox.py`: the retry command and its summary line.
  - `support/tests.py`: 50 tests covering every I/O matrix row and the review fixes.
- **Routes and settings:**
  - `api/urls.py`: the two routes, before the catch-all.
  - `mawareeth/settings.py` and `mawareeth/tests.py`: the `support` app, `SUPPORT_REPLY_DOMAIN` (required in production, a hostname of at most 200 characters), the limits and the `mawareeth.support` logger, with their tests.
  - `Dockerfile`: a build-only `SUPPORT_REPLY_DOMAIN` for the production-mode build checks.
- **Deploy and monitoring:**
  - `deploy/runtime.sh`, `deploy/runtime.env.example`, `.github/workflows/deploy.yml`, `.github/workflows/django.yml`, and `deploy/tests/test_{backup,compose_runtime,release}.sh`: carry the new required runtime key.
  - `deploy/monitor.sh` and `deploy/tests/test_monitor.sh`: the `support-outbox` job, its unit and timer, the textfile metrics, and the renamed container-allowed block markers.
  - `deploy/monitoring/mawareeth-alerts.yml` and `deploy/README.md`: two alerts, their runbooks, and the upgrade note (add the key, then deploy with `--rotate-config`).
- **Copy:**
  - `locale/{ar,en,fr}/LC_MESSAGES/django.po|.mo`: three topic labels, plus the acknowledgement subject and body.
  - `_bmad-output/implementation-artifacts/deferred-work.md`: ar and fr native review, and open configuration questions (cleanup of `RateWindow` rows and of delivered outbox rows, which is Story 13.5).

**Review findings:**
- There were 47 findings from five layers, run as one combined Codex call. 12 root causes were patched, covering 32 finding rows:
  - 1 high: the Docker build env.
  - 6 medium: the body cap and parser envelope, a whitespace-only email, NUL or surrogate text, the runbook requeue, the clear-sessions coupling, and the upgrade note.
  - 5 low: the replay lookup 503, the millisecond form token, the domain length cap, the outbox limit tests, and the contract-envelope tests.
- Nothing was deferred.
- 15 were rejected, with reasons in the Review Triage Log:
  - concurrent replay at the quota boundary;
  - a row crossing 24 h mid-batch, in both layers that reported it;
  - the stale alert when the series is absent;
  - fixed versus rolling windows;
  - `retry_at` drift, in both layers that reported it;
  - `--max-seconds` overrun by one send;
  - the error-message wording;
  - the intent readings (false);
  - the topic-label assertion;
  - the 403, 415, 405 and OPTIONS framework envelopes.

**Follow-up review recommended: true.** This first pass patched a high entry (1 high, 6 medium, 5 low patched). The unverified risk is the rewritten request path. Body-size enforcement moved into `TicketCreateView.initial()`, with a passthrough parser replacing DRF's JSON parsing. A fresh review should confirm that CSRF enforcement still applies on that path, and that no other DRF behaviour (content negotiation, `request.data` use) regressed. The Docker image build itself was also not run locally.

**Verification:**
- `uv run python manage.py test support metrics mawareeth.tests api.tests --noinput --parallel 2 --exclude-tag slow` (no `--keepdb`; this story adds migrations): 572 tests OK before review, and 582 tests OK after the patches.
- `makemigrations --check --dry-run`: no changes.
- `git grep` import boundary on `support/`: no output.
- `bash deploy/tests/test_monitor.sh` passed before and after the patches. `test_compose_runtime.sh`, `test_backup.sh` and `test_release.sh` passed. promtool and amtool are absent, so the rule-tool sections were skipped and the alerts have static checks only.
- `cd web && npm run i18n`: passed. The `.po` files were not changed after this run.
- A production settings import with the Dockerfile's build environment succeeded.
- Every I/O matrix row is covered by a test that ran and passed.

**Residual risks:**
- Delivery is at least once. An SMTP acceptance followed by a crash re-sends with the same Message-ID. This is documented in `support/outbox.py`.
- Existing hosts must add `SUPPORT_REPLY_DOMAIN` to `runtime.env` and deploy with `--rotate-config`.
- The ar and fr copy needs native review.
- `RateWindow` and delivered outbox rows are not cleaned up yet (Story 13.5).
- The new alert rules' promtool unit tests have not run locally.
- The web Contact page is Story 13.2. The Brevo inbound-reply routing for `reply.<domain>` is Story 13.4.
