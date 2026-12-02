# Epic 13 Context: Ask for help and get an answer

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Any visitor, with or without an account or Case, can send a question through a Contact form, receive a Ticket number by email, and continue the exchange in a single email thread. A WhatsApp click-to-chat link also reaches support. The owner answers from Django admin. Support data is minimised, retained only 12 months after closing, and deletable on request. This keeps family members from being stranded when a result confuses them, without turning support into a tracking or helpdesk system.

## Stories

- Story 13.1: Accept a question and email its Ticket number reliably
- Story 13.2: Ask for help from Contact or WhatsApp and see the real outcome
- Story 13.3: Answer and manage Tickets in one admin queue
- Story 13.4: Attach visitor email replies to the correct Ticket
- Story 13.5: Delete support data on schedule and on request
- Story 13.6: Verify support delivery, alerts and recovery on the shared host

## Requirements & Constraints

- Contact needs no sign-in. Topic choices come from one data-driven, version-controlled definition (stable codes plus localized labels, including "Question about my result" and "API access"). Unknown topics are rejected. An API-access Ticket never issues a key.
- Only what the visitor deliberately types enters support, plus an optional Case link they supply. Never copy Case snapshots, names, family, estate or profile data, and never fetch a supplied Case URL.
- Admission limits: at most 5 submissions per IP per hour, rejection of forms submitted under 3 seconds after load, a 5,000-character message cap, and a honeypot. A replayed idempotency key returns the existing Ticket. Over-limit responses give a retry time and Retry-After. If the admission store fails, return 503 (fail closed). Rejections create no Ticket or outbox row.
- Outbound email retries back off over 24 hours, then raise an operator alert. Delivery is at-least-once: SMTP acceptance followed by a crash is a documented ambiguity, not exactly-once.
- First-reply time is set once, when the owner's first reply is successfully handed to SMTP. It is never set by drafts, queueing, acknowledgements or failed sends.
- Retention: closed Tickets are deleted 12 months after closing (UTC), including messages, reply tokens, dedupe metadata and outbox payloads. Open Tickets stay. Reopening clears the closing time. Delete on request within 30 days, honoured only if the request comes from the Ticket's own email or is confirmed via a link sent to it; unverified requests delete nothing and are recorded. Delivered-outbox and abuse-window cleanup periods are open configuration choices.
- Inbound policy (owner decision): a reply to a closed Ticket reopens it. Attachments are dropped, with a note to the visitor. No sender check, because the per-Ticket address is the key.
- WhatsApp: a wa.me link using the owner's support number (also a WhatsApp Business account) from deployment configuration. It prefills only a generic greeting in the current Locale. The number is never logged with visitor data. No WhatsApp API or automated replies.
- Logs, metrics and labels must never contain email addresses, message bodies, Ticket content, Case data, reply tokens, webhook secrets or secret-bearing paths. Operational metrics are not FR-44 product event counts.

## Technical Decisions

- A new `support` Django app owns Ticket, TicketMessage and Outbox, using additive committed migrations only. It never imports the engine. Each later story adds only the columns it needs: inbound MessageId dedupe in 13.4, deletion-request tracking and any deletion-replay record in 13.5.
- Ticket, initial message and acknowledgement outbox row commit in one PostgreSQL transaction. A bounded after-commit send goes through the existing Brevo SMTP configuration (10 s timeout). A management command on a systemd timer retries, using the active-slot deployment pattern. There are no threads and no new services or containers.
- Concurrent workers and slots must not claim the same pending row (row claiming). Sent rows are not resent. The Message-ID is stable and reused on retry. Admin replies reuse the same outbox and claim path.
- Each Ticket has a per-Ticket token and Reply-To address `t-<token>@reply.<domain>`. Threading uses the subject plus Message-ID, In-Reply-To and References. Visitor content renders as untrusted text.
- Inbound mail arrives through a Brevo inbound-parse webhook. The Ticket is chosen only from the per-Ticket recipient address, never from the subject or headers. The URL-path secret is compared in constant time and is rotatable through deployment configuration. The webhook uses no cookies or session. Payloads are bounded and validated before storage. The message and its dedupe key commit atomically before the webhook acknowledges. Missing MessageId, malformed payloads, unknown or deleted tokens and conflicting recipients must neither attach nor create a Ticket.
- Admission uses the shared PostgreSQL-backed admission service (RateWindow storage). Reuse it if it exists, otherwise add only what Contact needs. Client IP comes only from Caddy-rebuilt trusted headers. Contact keeps CSRF protection when using the session boundary.
- Cleanup, retention and deletion run as bounded management commands on systemd timers. They are idempotent. Deletion must prevent later retries from recreating or sending deleted content. Restore runbook: reapply post-backup deletions from an opaque deletion-ID record kept outside the backup, holding no Ticket content, before support resumes.
- Observability extends the existing readiness checks, structured redacted logs, Prometheus/Alertmanager rules (`deploy/monitor.sh`, `deploy/monitoring/mawareeth-alerts.yml`) and runbooks. Alerts cover failed timers, outbox backlog and webhook rejection spikes, and each needs an alert-path drill.

## UX & Interaction Patterns

- The Contact page lives at `/{locale}/contact/` in the static-export Next.js app. It has stacked labelled fields (topic, message, email, optional Case link) and one primary submit. It is reached from the footer, results refusal and Full results help. Links use prefetch=false. Case data is never prefilled.
- Fields use the DESIGN contact-form and case-name-field styles: label above, 1px muted boundary at 3:1 contrast, rounded.lg, controls at least 44px, visible unclipped focus, and plain foreground inline errors tied to their fields. The 100-character Case-name rule does not apply to messages.
- Must work in ar/en/fr, LTR and RTL, light and dark, by keyboard, touch and screen reader, and reflow at 320px and 400% zoom with text-spacing overrides. Copy uses Epic 8's translation ownership and validator, and no new Locales are published.
- Feedback must be truthful. Show a Ticket number and "email sent" only with server evidence. On a committed Ticket with pending or failed mail, show the number with honest pending feedback and keep WhatsApp visible. Do not invite a re-submit just to retry the email. On error or rate limit, preserve the entered text, explain inline, offer WhatsApp, and show "Too many requests; try again after {time}" from the server's retry time.
- The footer keeps its surface band, underlined links and muted note, and shows the WhatsApp link.

## Cross-Story Dependencies

- 13.1 introduces the models, outbox, sender, retry command and admission, and everything else builds on it. 13.2 builds on 13.1's topic definition and submit and outcome contract. 13.3 reuses 13.1's outbox and sender and adds reply metadata. 13.4 depends on the per-Ticket address and threading from 13.1 and 13.3. 13.5 covers all prior support data and handles late inbound messages by 13.4's unknown-recipient rule. 13.6 verifies 13.1 to 13.5 together, including both-slot evidence.
- Depends on Epic 8 (Locale registry, translation validator, UI and email translations) and on the existing staff authentication, Brevo SMTP configuration, Caddy, systemd timers, deployment slots and monitoring stack.
- Epic 12 owns publishing the privacy text. 13.5 hands it the facts: 12-month retention, deletion within 30 days, email and WhatsApp handling, and the request channel.
- The API-access topic connects Contact to the API-key work in a later epic, but support never holds a key.
