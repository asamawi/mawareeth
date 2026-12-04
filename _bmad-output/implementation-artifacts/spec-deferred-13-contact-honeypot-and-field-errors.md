---
title: 'Epic 13 deferred items: make the Contact honeypot work and show field-specific Contact errors'
type: 'bugfix'
created: '2026-12-04'
status: 'done'
baseline_commit: '86a0dbba249d20ded0e8235bedb3c42ef8925fed'
baseline_revision: '86a0dbba249d20ded0e8235bedb3c42ef8925fed'
review_loop_iteration: 0
followup_review_recommended: false
context: []
warnings: ['oversized']
deferred: []
---

<intent-contract>

## Intent

**Problem:** Two Story 13.2 leftovers in `deferred-work.md` break the Contact form. (1) The honeypot does nothing: the hidden `website` input is uncontrolled and the submit body always sends `website: ""`, so a bot that fills it is never rejected. (2) Every field error, the live over-limit message and a 413 `too_large` reply all show the generic "An unexpected error occurred", and a 400 whose only field errors are on fields the form does not show (`locale`, `idempotency_key`) shows no message at all. Separately, two of the three Story 13.1 open configuration questions (rate-window rows and sent outbox payloads) were answered by Story 13.5's `purge`, but the backlog entry still lists them as open.

**Approach:** Make the honeypot a controlled input whose value is sent as `website`. Map each server error code (`required`, `invalid`, `too_long`) to a field-specific message, add a `too_large` result kind for 413, and fall back to the existing `errorRejected` text when no shown field carries an error. Add the new English copy with AI-drafted Arabic and French, recorded for native review. Update `deferred-work.md`.

## Boundaries & Constraints

**Always:** New strings go in all three locales of `web/src/i18n/messages.ts` (`contact` namespace, type included) exactly as listed under Design Notes. Typed text is kept and the WhatsApp link still shows on every error, as today (UJ-5). The honeypot input stays hidden from people and assistive technology (`aria-hidden`, `tabIndex={-1}`, `sr-only`, `autoComplete="off"`). Record the new ar/fr strings for native review in `deferred-work.md` under Story 13.2.

**Never:** Change the backend (`support/views.py`, `support/forms.py`) or its error codes. Change any existing message text. Mark any copy as reviewed. Read the honeypot with `new FormData(form)` (breaks the happy-dom tests). Touch the verified email change (Story 13.7 entry), the privacy-text hand-off, the restore residual risk or the `Retry-After` question; they stay open.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Bot fills honeypot | `website` input set to "spam", submit | POST body has `website: "spam"` | Server's `rejected` → `errorRejected` + WhatsApp |
| Human submits | honeypot untouched | POST body has `website: ""` | N/A |
| Required field | 400 `fields: {message: "required"}` | Message field shows `fieldRequired`, `aria-invalid="true"` | WhatsApp shown |
| Bad email | 400 `fields: {email: "invalid"}` | Email field shows `emailInvalid` | WhatsApp shown |
| Bad topic | 400 `fields: {topic: "invalid"}` | Topic shows `topicInvalid` | WhatsApp shown |
| Message too long (server) | 400 `fields: {message: "too_long"}` | Message shows `messageTooLong` with `{limit}` = meta `message_max` | WhatsApp shown |
| Message invalid chars | 400 `fields: {message: "invalid"}` | Message shows `fieldInvalid` | WhatsApp shown |
| Case link | 400 `case_link: "invalid"` / `"too_long"` | `caseLinkInvalid` / `caseLinkTooLong` | WhatsApp shown |
| Unknown code | 400 `fields: {email: "Enter a valid email address."}` (any other string) | Field shows `fieldInvalid` | WhatsApp shown |
| Only hidden fields | 400 `fields: {locale: "invalid"}` or `{idempotency_key: "invalid"}` | Global `errorRejected` alert | WhatsApp shown |
| Over limit while typing | message longer than `message_max` | Live `messageTooLong`, submit blocked (as today) | N/A |
| Body too large | 413 `{error: "too_large"}` | Message shows `messageTooLong`, `aria-invalid="true"`; no `errorUnknown` | WhatsApp shown |
| 503 / network | unchanged | `errorUnknown` / `errorNetwork` as today | WhatsApp shown |

</intent-contract>

## Code Map

- `web/src/app/[locale]/contact/contact-form.tsx` -- honeypot `<input name="website">` (~236) is uncontrolled with `defaultValue=""`; `handleSubmit` (~89) sends `website: ""`. Four `FieldError` calls (~263, ~283, ~301, ~322) pass `messages.errorUnknown`. The `invalid` branch (~129) sets `fieldErrors` even when no shown field is in it. Add a small pure helper mapping `(field, code)` → message (export it for tests if useful). `fmt` (~17) fills `{limit}`; `messageMax` state holds the meta limit.
- `web/src/api/support.ts` -- `TicketErrorPayload` and `submitTicket` (~117): add `{ kind: "too_large" }` for status 413; every other non-handled status stays `network`.
- `web/src/i18n/messages.ts` -- `contact` type (~364) and the ar (~750), en (~1132), fr (~1516) blocks. `npm run i18n` checks locale parity.
- `support/forms.py` `validate` (read-only) -- codes are `required`, `invalid`, `too_long`; fields `topic`, `message`, `email`, `locale`, `case_link`, `idempotency_key`. `support/views.py:112` returns 413 `too_large`; `:137` rejects a non-empty honeypot.
- `web/src/app/[locale]/contact/contact-form.test.tsx` -- node:test + happy-dom; `reactSet` (~75) updates controlled inputs; the field-error test (~150) asserts `errorUnknown` and must change to the specific message. Add tests for the matrix rows.
- `web/e2e/support-contact.spec.ts` -- ~63 expects `website: ""` (keep); ~67-77 stubs `fields: {email: "Enter a valid email address."}` and expects `errorUnknown`: change the stub to `{email: "invalid"}` and expect `text.emailInvalid`. Add a 413 case expecting `messageTooLong` (filled with the default limit 5000 from the stubbed meta; check the spec's meta stub).
- `support/deletion.py` `purge` (~73, read-only) -- already deletes `contact` rate windows older than `SUPPORT_CONTACT_WINDOW_HOURS` and clears sent outbox bodies after `SUPPORT_SENT_PAYLOAD_DAYS`; evidence for the backlog update.
- `_bmad-output/implementation-artifacts/deferred-work.md` -- Story 13.1 second entry (~743) and Story 13.2 honeypot (~798) and field-error (~802) entries.

## Tasks & Acceptance

**Execution:**
- [x] `web/src/api/support.ts` -- add the `too_large` kind for 413.
- [x] `web/src/i18n/messages.ts` -- add the seven keys (type + ar/en/fr) from Design Notes.
- [x] `web/src/app/[locale]/contact/contact-form.tsx` -- controlled honeypot sent as `website`; field-specific messages; 413 shows `messageTooLong` on the message field with WhatsApp; hidden-field-only 400 shows `errorRejected`; live over-limit uses `messageTooLong`.
- [x] `web/src/app/[locale]/contact/contact-form.test.tsx` -- update the field-error test and add one test per new matrix row (honeypot body, each code mapping, unknown code, hidden-only fields, 413, live over-limit text).
- [x] `web/e2e/support-contact.spec.ts` -- update the 400 case to a real code and add a 413 case.
- [x] `_bmad-output/implementation-artifacts/deferred-work.md` -- delete the two resolved Story 13.2 entries (honeypot, field errors); rewrite the Story 13.1 config entry to keep only the open `Retry-After` question, noting items 1 and 2 were resolved by `support/deletion.py` `purge` (Story 13.5); add a Story 13.2 entry listing the seven new keys in ar/en/fr for native review, with `source_spec` this spec.

**Acceptance Criteria:**
- Given the Contact page in ar, en or fr, when a field error, over-limit or 413 is shown, then the text is the locale's field-specific string and never `errorUnknown`.
- Given the repo after the change, when `git grep -n "errorUnknown" -- "web/src/app/[locale]/contact/contact-form.tsx"` runs, then the only hit is the 503/unknown fallback.

## Design Notes

New `contact` keys (`{limit}` is filled with `messageMax`):

| Key | en | ar | fr |
| --- | --- | --- | --- |
| `fieldRequired` | This field is required. | هذا الحقل مطلوب. | Ce champ est obligatoire. |
| `fieldInvalid` | This value cannot be accepted. Check it and try again. | لا يمكن قبول هذه القيمة. تحقّق منها وحاول مرة أخرى. | Cette valeur ne peut pas être acceptée. Vérifiez-la et réessayez. |
| `topicInvalid` | Choose a topic from the list. | اختر موضوعًا من القائمة. | Choisissez un sujet dans la liste. |
| `messageTooLong` | Your message is too long. Shorten it to {limit} characters or fewer. | رسالتك طويلة جدًا. اختصرها إلى {limit} حرف أو أقل. | Votre message est trop long. Réduisez-le à {limit} caractères maximum. |
| `emailInvalid` | Enter a valid email address, for example name@example.com. | أدخل بريدًا إلكترونيًا صالحًا، مثل name@example.com. | Saisissez une adresse e-mail valide, par exemple nom@example.com. |
| `caseLinkInvalid` | Enter a full link that starts with https://. | أدخل رابطًا كاملًا يبدأ بـ https://. | Saisissez un lien complet commençant par https://. |
| `caseLinkTooLong` | This link is too long. | هذا الرابط طويل جدًا. | Ce lien est trop long. |

Mapping: `required` → `fieldRequired` (any field); `invalid` → `topicInvalid` / `emailInvalid` / `caseLinkInvalid` for those fields, `fieldInvalid` for `message`; `too_long` → `messageTooLong` / `caseLinkTooLong`; any other value → `fieldInvalid`. Shown fields are `topic`, `message`, `email`, `case_link`.

## Verification

**Commands:**
- `cd web && npm run i18n` -- expected: exit 0.
- `cd web && npm run typecheck && npm run lint` -- expected: exit 0.
- `cd web && npm test` -- expected: all pass.
- `cd web && npx playwright test e2e/support-contact.spec.ts --project=chromium` -- expected: all pass.

## Spec Change Log

## Review Triage Log

### 2026-12-04 — Review pass
- verdicts: 17 findings — high 0, medium 5, low 12, false 0, maybe-false 0 (one combined Codex call ran all five layers; cross-story-contract reported "No contract shape changed", 0 findings)
- findings:
  - `[low]` `[reject]` blind-hunter: every 413 is shown as a message-length error — the 413 limit is 64 kB of body (`support/views.py:30`); the form caps the message at 5000 chars (≤30 kB even as escaped surrogates), case link 500, email 254, so the real form cannot reach it. A separate string and branch is not worth it.
  - `[medium]` `[patch]` blind-hunter: a script that sets the honeypot's `.value` without an event submits an empty `website` — honeypot is now uncontrolled with a ref read at submit (`contact-form.tsx`), plus a unit test that sets `.value` with no event.
  - `[low]` `[reject]` blind-hunter: hidden-field errors are dropped when a shown field also errs — `locale` and `idempotency_key` are produced by the client itself and are always valid from the form; the extra branch is not worth it.
  - `[low]` `[patch]` blind-hunter: matrix tests find the text anywhere and accept any invalid control — tests now resolve the named control's `aria-describedby` and assert the text there.
  - `[medium]` `[patch]` blind-hunter: the 13.1 backlog rewrite understates outbox cleanup (failed rows) — evidence now says sent and failed rows go with their Ticket by cascade (Ticket → TicketMessage → Outbox, `support/models.py:48,63`), sent bodies are cleared by `purge`, failed bodies stay until the Ticket is deleted.
  - `[medium]` `[patch]` edge-case-hunter: honeypot `.value` without event (same root cause as the blind-hunter honeypot row) — fixed by the ref patch.
  - `[low]` `[reject]` edge-case-hunter: hidden + shown field errors (same as blind-hunter row) — same reason.
  - `[low]` `[reject]` edge-case-hunter: 413 attributed to the message (same as blind-hunter row) — same reason.
  - `[low]` `[reject]` edge-case-hunter: `caseLinkInvalid` says https:// though http is accepted — the case links the site produces are https, so the hint points to the right form; changing the copy in three locales needs a new native review for negligible gain.
  - `[medium]` `[patch]` edge-case-hunter: deferred-work drops the failed outbox question (same as blind-hunter row) — fixed by the wording patch.
  - `[medium]` `[patch]` edge-case-hunter (claim): the honeypot value reaches the server only through onChange (same root cause) — fixed by the ref patch.
  - `[low]` `[patch]` verification-gap: no test checks the length text with a non-default limit — the limit-100 test now asserts `messageTooLong` with 100.
  - `[low]` `[patch]` verification-gap: field-error tests do not check the control's accessible description — covered by the `aria-describedby` assertions.
  - `[low]` `[patch]` verification-gap: no browser test sends a filled honeypot — Playwright case added in all three locales with `{ force: true }`, asserting `website: "spam"` and `errorRejected`.
  - `[low]` `[reject]` verification-gap other: 413 from an oversized case link marks the message (same as blind-hunter 413 row) — same reason.
  - `[low]` `[reject]` verification-gap other: https:// hint vs http accepted (same as edge-case row) — same reason.
  - `[low]` `[reject]` intent-alignment: readings 2 and 3 of "epic 13 deferred items" also cover native ar/fr review, the legal privacy text, owner decisions (`Retry-After`, restore risk) and the verified email change — the first three need a human and stay in the backlog; the verified email change is a separately shippable, security-sensitive feature and stays as its own deferred entry. Not a defect in this diff.

## Auto Run Result

- **Summary:** The Contact honeypot now works: a hidden uncontrolled input, read through a ref at submit, so a bot that fills it is rejected by the server. Field errors, the live over-limit message and a 413 now show field-specific text instead of "An unexpected error occurred"; a 400 that names only fields the form does not show gives the "could not be processed" alert. The Story 13.1 retention entry is reduced to the open `Retry-After` question.
- **Files changed:**
  - `web/src/app/[locale]/contact/contact-form.tsx` — ref honeypot; `fieldErrorMessage` mapping; 413 and hidden-field handling.
  - `web/src/api/support.ts` — `too_large` result for 413.
  - `web/src/i18n/messages.ts` — seven new `contact` keys in ar/en/fr (ar/fr AI-drafted, pending native review).
  - `web/src/app/[locale]/contact/contact-form.test.tsx` — honeypot, per-code, hidden-field, 413, live over-limit and non-default-limit tests.
  - `web/e2e/support-contact.spec.ts` — real error code, 413 case, filled-honeypot case.
  - `_bmad-output/implementation-artifacts/deferred-work.md` — removed the two resolved 13.2 entries, narrowed the 13.1 entry, added the native-review entry for the new strings.
- **Review:** 17 findings. 9 rows patched (5 medium, 4 low), grouped into 6 fixes; by root cause 2 medium entries (honeypot, backlog wording) and 4 low entries; 8 rejected with the reasons above; 0 deferred.
- **Follow-up review recommended:** false. Patched entries: 0 high, 2 medium, 4 low. Two medium entries meet the bar, but no specific unverified risk can be named: the honeypot ref is covered by a no-event unit test and a real-browser e2e case in three locales, and the other medium entry is a backlog wording correction with no runtime effect.
- **Verification (parent, after patches):** `npm run i18n` exit 0; `npm run typecheck` exit 0; `npm run lint` 0 errors (20 existing warnings); `npm test` 994/994; `npm run build` then `npx playwright test e2e/support-contact.spec.ts --project=chromium` 33/33.
- **Routing:** implementation and review fixes by a Sonnet subagent; review by one combined Codex call (standard tier); no fallback used.
- **Residual risks:** ar/fr strings await native review. Verified email change (Story 13.7), privacy-text hand-off, `Retry-After` and the restore residual risk remain open in `deferred-work.md`.
