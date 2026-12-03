# Epic 13 Context: Ask for help and get an answer

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Any visitor, signed in or not, sends a question through a Contact form, gets a Ticket number by email, and continues the exchange in one email thread with the owner; a WhatsApp link offers a second route to support. Support data is minimised and deletable. The epic also gives signed-in users an Account page in the web app and retires the last server-rendered legacy Django pages, so only the Next.js product (plus `/admin/` and the 410 moved page) is served.

## Stories

- Story 13.1: Accept a question and email its Ticket number reliably
- Story 13.2: Ask for help from Contact or WhatsApp and see the real outcome
- Story 13.3: Answer and manage Tickets in one admin queue
- Story 13.4: Attach visitor email replies to the correct Ticket
- Story 13.5: Delete support data on schedule and on request
- Story 13.6: Verify support delivery, alerts and recovery on the shared host
- Story 13.7: Manage account details in the web app
- Story 13.8: Retire the remaining legacy Django pages

## Requirements & Constraints

- Contact needs no account and no Case. A Ticket stores only what the visitor typed (topic, message, email, Locale, optional Case link they chose to give). Never copy Case data, names, family or account profile in automatically, and never auto-fetch a supplied Case URL.
- The success page and email show the Ticket number, in the submission Locale. Never claim a Ticket or sent email without server evidence; if mail is pending or failed, say so truthfully and keep the text and the WhatsApp link.
- Admission limits: 5 submissions per IP per hour, reject a form submitted under 3 seconds after load, 5,000 character message cap, honeypot, idempotency key (a replay returns the existing Ticket). Over-limit returns the retry time; admission store failure fails closed (503).
- The first-reply time is set once, when the owner's first reply is successfully sent, never by an acknowledgement, draft or failed send.
- Retention: closed Tickets deleted 12 months after closing; deletion on request within 30 days, honoured only if it comes from the Ticket's own email or is confirmed by a link sent to it. Reopening a Ticket clears the closing time. Backup restore must reapply deletions.
- A WhatsApp click-to-chat link uses the owner's number from deployment configuration and a localized generic greeting; no WhatsApp API or automated replies.
- Logs and metrics must not contain message bodies, names, emails, reply tokens or secret paths.
- FR-46: the Account page shows username and email, edits the username only, shows the email read-only with a Contact link (social sign-in uses `associate_by_email`, so an unverified email change would allow account takeover; owner decision 2026-12-04), and links to password change when the account has a password. Every retired legacy calculation URL returns the localized 410 moved page linking to My cases and never redirects into a migrated Saved case or reveals whether a Calculation exists. `/profile/` redirects to Account. Sign-in or sign-out with no safe `next` lands on My cases or the site root, and no page may link to an old page.
- All new strings go through the message catalog in ar, en and fr.

## Technical Decisions

- Tickets, TicketMessage and Outbox are PostgreSQL rows in the `support` app, worked in Django admin. Support never imports `engine`, and no API-key, calculation or analytics tables are created here.
- Outbound mail: write an outbox row in the same transaction as the Ticket change, attempt a bounded send through the existing Brevo SMTP after commit, retry through a management command on a systemd timer (active-slot deployment pattern; no thread, no new process or container). Claims must be safe across workers and slots. Message-ID is stable and reused on retry. SMTP acceptance followed by a crash is a documented ambiguity.
- Each Ticket has Reply-To `t-<token>@reply.<domain>`. Inbound replies arrive through a Brevo inbound webhook with the secret in the URL path (constant-time compare, rotatable). The Ticket is chosen only from the Recipients token, never from subject or threading headers. Dedupe by MessageId, committed atomically with the message. No cookies or session on the webhook. Attachments are dropped with a note to the visitor, and any sender is accepted.
- Contact topics come from one data-driven definition (stable codes, localized labels, includes "Question about my result" and "API access"); API access creates an ordinary Ticket and never issues a key.
- Admission uses the shared PostgreSQL-backed per-IP RateWindow store (reuse if present). Client IP comes only from Caddy-rebuilt trusted headers. Contact keeps CSRF protection.
- Cleanup (closed Tickets, delivered outbox rows, expired windows) runs as management commands on systemd timers. Alerts extend the existing Prometheus/Alertmanager setup (`deploy/monitor.sh`, `deploy/monitoring/mawareeth-alerts.yml`).
- Migrations are additive and committed; each story introduces only the fields it needs.
- Account: new CSRF-protected internal `api/v1/account/` endpoint, throttled like `auth`; new Next.js page at `/<locale>/account/`; nav "Account" replaces "Change password".
- Retirement: remove legacy calculation and profile views, forms, templates, tests and the `calc/static` assets only they use. Remove `LegacyPageCSPMiddleware` and `calc/static/calc/vendor/` when nothing remaining needs them. `LOGIN_REDIRECT_URL` becomes My cases and `LOGOUT_REDIRECT_URL` the site root. Keep `Calculation` models and migrations, `legacy_compute`, `manasikhat.py`, `/admin/` and the `moved` view. Remove gettext entries used only by deleted templates, and add a test that every retired route name returns 410.

## UX & Interaction Patterns

- Contact lives at `/{locale}/contact/`, reached from the footer, results refusal and Full results help. It has stacked labelled fields (topic, message, email, optional Case link) and one primary submit. Navigation links use `prefetch=false`.
- Form styling follows the contact-form and case-name-field patterns: label above, 1px muted border meeting 3:1, rounded.lg, controls at least 44px, visible unclipped focus, plain-text inline errors tied to their fields. It reflows at 320px and 400% zoom, in LTR and RTL, light and dark.
- Invalid input, rate limit, network failure or send failure preserves entered text and offers WhatsApp. Rate-limit text is "Too many requests; try again after {time}".
- Footer keeps the surface band, underlined links and muted note, with a WhatsApp link.
- The Account page sits in the signed-in nav beside My cases. A guest is sent to sign-in with `next` set to Account. Modal depth is one.

## Cross-Story Dependencies

- 13.1 introduces the Ticket, TicketMessage and Outbox models, outbound sender and admission; 13.2 through 13.6 build on them.
- 13.3 adds the reply-to and threading metadata that 13.4 relies on, and the sender path 13.3 reuses is 13.1's outbox.
- 13.4 adds inbound dedupe fields; 13.5 adds deletion tracking and a replay record only if needed; 13.6 verifies everything together.
- 13.7 comes before 13.8, because the `/profile/` redirect targets the Account page. Both are built next, before 13.3.
- 13.8 reuses Epic 12's Story 12.1 localized 410 moved page.
- Epic 8 supplies the Locale registry, translation validator and UI/email translation ownership. Epic 12 owns publishing the privacy text, and 13.5 hands it the retention facts.
- Epics 18 and 19 (new Locales) must localise Contact and Account strings through the catalog.
