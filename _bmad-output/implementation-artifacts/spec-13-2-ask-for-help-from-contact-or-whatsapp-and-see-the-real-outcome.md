---
title: 'Story 13.2: Ask for help from Contact or WhatsApp and see the real outcome'
type: 'feature'
created: '2026-12-03'
status: 'done'
baseline_revision: '31bb10b97d18d5577a30ae1601197b432c2617b9'
review_loop_iteration: 0
followup_review_recommended: true
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-13-context.md'
warnings: []
deferred:
  - 'Honeypot input is never read; submit always sends website:"" (deferred-work.md, Story 13.2)'
  - 'Field and over-limit errors use generic errorUnknown copy; 413 too_large shown as generic error (deferred-work.md, Story 13.2)'
  - 'Native review of new ar/fr UI strings (deferred-work.md, Story 13.2)'
---

<intent-contract>

## Intent

**Problem:** Visitors who get a refused or confusing result have no way to contact support. The Contact-form backend (Ticket, outbox, rate-limiting, acknowledgement email) is ready from Story 13.1, but nothing in the UI surfaces it, and the footer has no WhatsApp link.

**Approach:** Add a Contact page at `/{locale}/contact/` with a topic select, message, email and optional Case-link field that POST to the 13.1 endpoint and shows the Ticket number with truthful email status. Add a Contact link and an optional WhatsApp click-to-chat link to the footer. Add contact access links from the results-page refusal state and the interview-preview refused state.

## Boundaries & Constraints

**Always:**
- **Truthful feedback only.** Show "email sent" only when the server returns `"email":"sent"`. Show "pending" with the Ticket number when `"email":"pending"`. Never invite a re-submit for email retry; show WhatsApp instead.
- **Text preservation on error.** On any non-201 response, keep all entered text and show inline errors.
- **429 rate-limit.** Show `retry_after` / `retry_at` from the server response as "Too many requests; try again after {time}". Offer WhatsApp fallback.
- **Contact link in footer nav.** Same `linkClass` as about/terms/privacy. Points to `/{locale}/contact/`, `prefetch={false}`.
- **WhatsApp link.** Render only if `WHATSAPP_NUMBER` build-time env is non-empty. Format: `https://wa.me/{number}?text={greeting}` using a locale-specific generic greeting from messages. The number never enters logs, analytics or server bodies.
- **Entry points (contact page).** Footer nav, results-page `unavailable` state, interview share-preview `refused` state — each adds a contact link (`prefetch={false}`).
- **Field styling.** `inputClass` / `buttonClass` from `form-bits.tsx`. Labels above fields. `FieldError` for per-field errors. Controls at least `min-h-11`.
- **Copy.** New UI strings are added under a `contact` key in `messages.ts`. New ar/fr msgstrs are listed in `deferred-work.md` for native review.
- **Static export.** `WHATSAPP_NUMBER` is a build-time env var in `next.config.ts`. Server components (layout, contact page) read `process.env.WHATSAPP_NUMBER` and pass it as a prop to client components. No `NEXT_PUBLIC_WHATSAPP_NUMBER`.
- **Topics and form_token.** The form fetches `GET /api/v1/support/contact/?locale={locale}` on mount to get the topic list, form_token and message_max limit. The POST body includes `form_token`, `topic`, `message`, `email`, optional `case_link`, honeypot `website` (empty), and `locale`.

**Never:**
- No new `.po` / `.mo` changes (the acknowledgement email copy is in 13.1).
- Do not prefill the Case link from session, cookies or URL params.
- No admin queue, inbound webhook or retention logic (13.3–13.5).
- No prefetch on any contact-page link.
- Do not show the contact form success state until a 201 is received.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Happy path — email sent | Valid form, SMTP succeeded | 201 `{ticket:{number:N},email:"sent"}` → show success: "Ticket #N, confirmation sent." | — |
| Happy path — email pending | Valid form, SMTP pending or failed | 201 `{email:"pending"}` → show "Ticket #N, confirmation pending." + offer WhatsApp | — |
| Field validation (400 invalid) | Empty message / invalid email / unknown topic | 400 `{error:"invalid",fields:{…}}` → per-field FieldError; text preserved | — |
| Honeypot / timing (400 rejected) | Honeypot non-empty or token too fresh/stale/forged | 400 `{error:"rejected"}` → generic rejection message; text preserved | — |
| Rate-limited (429) | 6th submission in the IP's window | 429 `{retry_after:N,retry_at:"…"}` → "Too many requests; try again after {time}"; WhatsApp shown | — |
| Network / server error | Fetch throws or 5xx | Inline network error message; text preserved; WhatsApp shown if number configured | — |
| Topics load fail | GET /support/contact/ fails or returns non-200 | Form shows error state; submit button disabled; WhatsApp shown | — |
| `WHATSAPP_NUMBER` not set | Build env empty | WhatsApp link absent from footer, contact page and fallback sections | — |
| Oversized body | Message >5000 chars | Client-side char counter + inline error before submit; server 400 as backstop | — |

</intent-contract>

## Code Map

- `web/src/api/support.ts` -- **NEW**: `fetchContactMeta(signal, locale)` → `{topics, form_token, limits}|null`; `submitTicket(signal, locale, body)` → `{ticket:{number},email}|ErrorPayload|null`. Use `write<T>()` from `case.ts:598-637` as the write pattern. GET call uses plain `fetch` with `Accept-Language` header.
- `web/src/api/case.ts:598-637` -- `write<T>()` and its `WriteOptions` type — the standard pattern for CSRF-bearing POSTs with signal/timeout.
- `web/src/app/[locale]/contact/page.tsx` -- **NEW**: server component; reads `messages[locale].contact` and `process.env.WHATSAPP_NUMBER`; renders `<ContactForm messages={contact} locale={locale} waNumber={waNumber} />`.
- `web/src/app/[locale]/contact/contact-form.tsx` -- **NEW**: `"use client"` component. State: `loading|ready|submitting|done|load_error`. On mount calls `fetchContactMeta`. Shows topic select, message textarea (with char counter), email, optional case_link, honeypot `website` (hidden, `tabIndex={-1}`). On submit calls `submitTicket`; dispatches to success, field-error or general-error states. Receives `waNumber?: string` prop; shows WhatsApp link when non-empty and status is pending/error/rate-limited.
- `web/src/i18n/messages.ts:357` -- `Messages` type: add `contact: { heading, topicLabel, messageLab, messageHint, emailLabel, caseLinkLabel, caseLinkHint, submit, submitting, successSent, successPending, whatsappLabel, whatsappGreeting, retryAt, errorNetwork, errorRejected, errorUnknown, loadError, characterCount }`. Add ar/en/fr values.
- `web/src/i18n/messages.ts:357` -- `footer` type: add `contact: string; whatsapp: string; whatsappGreeting: string`. Add ar/en/fr values.
- `web/src/i18n/paths.ts:35` -- add `contactWhatsappHref(number: string, greeting: string): string` → `https://wa.me/${number}?text=${encodeURIComponent(greeting)}`. Near existing `whatsappHref`.
- `web/src/app/[locale]/site-footer.tsx:8` -- add `waNumber?: string` prop. Add Contact link to the `<ul>` before the existing links. Conditionally add WhatsApp `<a>` (same `linkClass`) when `waNumber` non-empty. Use `contactWhatsappHref(waNumber, footer.whatsappGreeting)`.
- `web/src/app/[locale]/layout.tsx:59` -- pass `waNumber={process.env.WHATSAPP_NUMBER ?? ""}` to `<SiteFooter>`.
- `web/next.config.ts:7` -- add `WHATSAPP_NUMBER: process.env.WHATSAPP_NUMBER ?? ""` to the `env` block.
- `web/src/app/[locale]/results/results-view.tsx:88-111` -- in `render()`, when `state.kind === "unavailable"`, pass a contact `<Link>` as the `extra` prop alongside the existing `back` link. The link uses `messages.contact.heading` or a dedicated `results.contactHelp` text key; keep it short. Add `contactHelp: string` to `Messages["results"]` in `messages.ts`.
- `web/src/app/[locale]/interview/share-preview.tsx:310-315` -- in the refused body block, after the refusal lines, add a Contact `<Link>` using `messages.unsavedLink`-style text. Add a `contactHelp: string` to `Messages["interview"]` in `messages.ts`.
- `_bmad-output/implementation-artifacts/deferred-work.md` -- add Story 13.2 section listing all new ar/fr msgstrs for native review.

## Tasks & Acceptance

**Execution:**
- `web/next.config.ts` -- add `WHATSAPP_NUMBER: process.env.WHATSAPP_NUMBER ?? ""` to the `env` object so server components can read it via `process.env.WHATSAPP_NUMBER`.
- `web/src/i18n/paths.ts` -- add `contactWhatsappHref(number, greeting)`: `https://wa.me/${number}?text=${encodeURIComponent(greeting)}`.
- `web/src/i18n/messages.ts` -- extend `Messages` type: add `contact` namespace (fields above) and add `footer.contact`, `footer.whatsapp`, `footer.whatsappGreeting`; add `results.contactHelp`; add `interview.contactHelp`. Provide ar/en/fr values for every new key.
- `web/src/api/support.ts` -- implement `fetchContactMeta` (GET with `Accept-Language`, returns typed payload or null on failure) and `submitTicket` (POST via `write<T>()`, handles 201/400/429, returns typed union or null).
- `web/src/app/[locale]/site-footer.tsx` -- add `waNumber?: string` prop; add Contact link to the `<ul>` using `footer.contact`; add WhatsApp `<a>` (same `linkClass`) when `waNumber` non-empty.
- `web/src/app/[locale]/layout.tsx` -- pass `waNumber={process.env.WHATSAPP_NUMBER ?? ""}` to `<SiteFooter>`.
- `web/src/app/[locale]/contact/page.tsx` -- server component that reads `locale`, `messages[locale].contact`, `process.env.WHATSAPP_NUMBER`, and renders `<ContactForm>`. No `generateMetadata` needed (default robots noindex).
- `web/src/app/[locale]/contact/contact-form.tsx` -- `"use client"` form component with the full flow (loading → form → submitting → done/error). Show char counter. On 429 show retry time and WhatsApp. On load failure show error + WhatsApp. Submit button is `aria-disabled` while loading or submitting.
- `web/src/app/[locale]/results/results-view.tsx` -- in `render()`, detect `state.kind === "unavailable"` and append a contact `<Link>` to the extra content.
- `web/src/app/[locale]/interview/share-preview.tsx` -- in the refused-body block, append a contact `<Link>` after the refusal paragraphs.
- `web/src/app/[locale]/contact/contact-form.test.tsx` -- **NEW**: cover happy-path sent, happy-path pending, 400 field errors (per-field FieldError visible), 400 rejected, 429 (retry time shown + WhatsApp visible), network error (WhatsApp visible), load failure (WhatsApp visible), no waNumber (WhatsApp absent), char counter at limit.
- `_bmad-output/implementation-artifacts/deferred-work.md` -- append Story 13.2 section listing every new ar and fr msgstr key for native review.

**Acceptance Criteria:**
- Given `GET /{locale}/contact/` for each of ar/en/fr, when rendered, then the page contains a form with a topic select, message textarea, email input and an optional case-link input.
- Given a successful submission returning `email:"sent"`, when the response is received, then the form is replaced by a success notice showing the Ticket number with no re-submit prompt.
- Given a successful submission returning `email:"pending"`, when the response is received, then the success notice shows the Ticket number with pending wording and the WhatsApp link (when configured).
- Given a 429 response with `retry_after` and `retry_at`, when displayed, then the retry time is shown and the WhatsApp link is visible.
- Given `WHATSAPP_NUMBER` is unset (empty string), when the footer and contact page are rendered, then no WhatsApp link appears anywhere on those pages.
- Given `WHATSAPP_NUMBER` is set, when the footer is rendered, then a WhatsApp link with the `contactWhatsappHref` format is present alongside the Contact nav link.
- Given the results page shows an unavailable refusal state, when rendered, then a contact link pointing to `/{locale}/contact/` is visible.
- Given the interview share-preview is in the refused state, when rendered, then a contact link pointing to `/{locale}/contact/` is visible.
- Given `cd web && npm run i18n` is run after the message changes, when complete, then it exits 0 (all new keys have values in all three locales).

## Design Notes

**Form token timing.** The token is received at `fetchContactMeta` time. The server checks that at least `SUPPORT_CONTACT_MIN_SECONDS` (3) elapsed since the token's embedded timestamp. The form has no special timer; normal fill time exceeds 3 s. If the user submits with an old tab (>24 h), the server returns 400 rejected — treat the same as any 400 rejected response.

**Character counter.** Show `{n}/{limit}` near the textarea. Disable submit (aria-disabled) when over the limit. The server enforces 5000 chars; the client shows the counter at ≥4500 so the limit is not surprising.

**Rate-limit time display.** The server provides `retry_at` as an ISO UTC string. Format it with `new Date(retry_at).toLocaleTimeString(locale)` so the user sees a local time. Keep it simple; no countdown needed.

## Verification

**Commands:**
- `uv run python manage.py test support metrics mawareeth.tests api.tests --noinput --keepdb --parallel 2 --exclude-tag slow` -- expected: pass (no migration change; existing 13.1 tests continue to pass).
- `cd web && npm test` -- expected: pass, including new contact-form tests.
- `cd web && npm run i18n` -- expected: exit 0.
- `cd web && npm run build` -- expected: static export succeeds; `out/ar/contact/index.html`, `out/en/contact/index.html` and `out/fr/contact/index.html` exist.

## Review Triage Log

Review pass 1 (iteration 0). Layers: blind-hunter, edge-case-hunter, verification-gap, intent-alignment, cross-story-contract (codex, standard tier). The first diff given to the layers was built wrongly (`git diff baseline HEAD`, empty for tracked files); it was rebuilt from the working tree (14 paths) and the affected layers re-run.

| # | Finding | Source | Severity | Verdict | Route | Action |
| --- | --- | --- | --- | --- | --- | --- |
| A | `fetchContactMeta` accepts a reply without `limits.message_max`; counter would show `undefined` | edge-case | medium | confirmed | patch | Validate `limits.message_max` is a number, else load error |
| B | Idempotent replay returns HTTP 200 (`support/views.py:135`); client only handled 201 and showed an error for a stored Ticket | cross-story | medium | confirmed | patch | Accept 200 and 201 as success |
| C | Success body not checked; a malformed 2xx could show "Ticket #undefined" | blind | medium | confirmed | patch | Require numeric `ticket.number` and `email` in sent/pending, else network error |
| D | 400 `invalid` with empty `fields` (malformed JSON, `views.py:121`) left the form silently idle | edge-case | medium | confirmed | patch | Show `errorRejected` when `fields` is empty |
| E | Topic field error showed the "Message" label text | blind | medium | confirmed | patch | Use the same field error text as the other fields |
| G | Unparseable `retry_at` showed "Invalid Date" | edge-case | low | confirmed | patch | Fall back to `retry_after` |
| K | Double submit possible before the `submitting` render lands | edge-case | medium | confirmed | patch | `submittingRef` guard with `try/finally` |
| F, H, I, J | Tests did not assert field error text, retry time, exact success wording, the POST body token, or the server-sourced limit | verification-gap | medium | confirmed | patch | Strengthened 4 tests, added 2 |
| L | Honeypot input never read; body always sends `website: ""` | blind | medium | confirmed | defer | `new FormData(form)` breaks happy-dom tests; recorded in deferred-work.md |
| M | Field and over-limit errors use generic `errorUnknown` copy; 413 `too_large` shown as generic error | intent / edge-case | low | confirmed | defer | Needs new tri-locale copy and native review; recorded in deferred-work.md |
| N | New ar/fr strings are AI-drafted | intent | low | confirmed | defer | Already listed in deferred-work.md |

## Auto Run Result

- Status: done. All acceptance criteria met; 8 code/test patches applied from review, 3 items deferred.
- Verification (after patches):
  - `cd web && npm test` — 962 pass, 0 fail.
  - `cd web && npm run i18n` — `i18n ok: ar, en, fr`.
  - `cd web && npm run build` — static export succeeds; `out/{ar,en,fr}/contact/index.html` exist. (A type error in the new POST-body test was fixed by holding the captured body in an object.)
  - `uv run python manage.py test support metrics mawareeth.tests api.tests --noinput --keepdb --parallel 2 --exclude-tag slow` — 582 tests OK.
- `followup_review_recommended: true` — two or more medium findings were patched on the first pass.
