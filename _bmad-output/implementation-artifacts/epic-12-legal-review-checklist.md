# Epic 12 legal review checklist

Status of the public legal copy and of the legacy retirement decisions. Written for Story 12.1 (baseline commit 57994eea).

**No outside legal or scholarly sign-off is claimed.** Every row below is an AI-written draft until the owner records a review. Arabic and French are AI drafts that also await native-speaker review. A passing test or a build is not a review.

## Legal copy

Locales for every row: ar, en, fr. Reviewed version: none yet (drafted in Story 12.1, 2026-11-29). Source: `web/src/i18n/public-pages.ts`.

| Item | Locales | Reviewed version (commit or date) | Outcome | Date |
|------|---------|-----------------------------------|---------|------|
| Terms: title and meta description | ar, en, fr | none | draft — awaiting owner review | |
| Terms: intro (draft notice, acceptance) | ar, en, fr | none | draft — awaiting owner review | |
| Terms: What Mawareeth is (calculation aid, not a fatwa, not legal advice, confirm with a scholar or court) | ar, en, fr | none | draft — awaiting owner review | |
| Terms: Use is free | ar, en, fr | none | draft — awaiting owner review | |
| Terms: Licence (AGPL-3.0, GitHub link) | ar, en, fr | none | draft — awaiting owner review | |
| Terms: No warranty | ar, en, fr | none | draft — awaiting owner review | |
| Terms: Accounts | ar, en, fr | none | draft — awaiting owner review | |
| Terms: Acceptable use | ar, en, fr | none | draft — awaiting owner review | |
| Terms: Translations and Beta status | ar, en, fr | none | draft — awaiting owner review | |
| Terms: Changes to these terms | ar, en, fr | none | draft — awaiting owner review | |
| Privacy: title and meta description | ar, en, fr | none | draft — awaiting owner review | |
| Privacy: intro (draft notice) | ar, en, fr | none | draft — awaiting owner review | |
| Privacy: Cases without an account (24 hours after the last change) | ar, en, fr | none | draft — awaiting owner review | |
| Privacy: Accounts and sign-in (email and password, Facebook, LinkedIn) | ar, en, fr | none | draft — awaiting owner review | |
| Privacy: Saved Cases and family information (includes the Deceased; My cases does not offer deleting) | ar, en, fr | none | draft — awaiting owner review | |
| Privacy: Sharing (links 30 days and revocable, Brevo invitations 30 days, WhatsApp opens a prefilled message) | ar, en, fr | none | draft — awaiting owner review | |
| Privacy: Cookies (functional session and CSRF only) | ar, en, fr | none | draft — awaiting owner review | |
| Privacy: Measurement and hosting (Cloudflare, Cloudflare Web Analytics, no Google Analytics, no advertising partners) | ar, en, fr | none | draft — awaiting owner review | |
| Privacy: Rights of the families whose information is entered (including the Deceased; no dedicated request channel yet, the Contact page until then) | ar, en, fr | none | draft — awaiting owner review | |
| Privacy: Support Tickets (Brevo, deleted 12 months after closing, on request within 30 days) | all 8 | none | draft — awaiting owner review | |
| Privacy: The API and AI assistants (names not stored; prefilled links 7 days AD-22; hourly limit; API keys, usage 24 months, erasure within 30 days) | all 8 | none | draft — awaiting owner review | |
| Privacy: Backups (deleted information up to about 6 months) | all 8 | none | draft — awaiting owner review | |
| Privacy: Changes to this policy | ar, en, fr | none | draft — awaiting owner review | |
| Moved page text ("This page has moved", sentence, "My cases") | ar, en, fr | none | draft — awaiting owner review | |

## Decisions

| Decision | Source | Outcome |
|----------|--------|---------|
| Retire the legacy Django results pages (`/<lang>/<id>/results/` and `/new-results/`) | Owner, 2026-11-16 | Accepted. Implemented in Story 12.1: both routes answer 410 with a plain localized "This page has moved" page linking to My cases. No redirect; Calculation data, `legacy_compute` and the other legacy pages are kept. |
| Google Analytics (UA-30659565-1) | Owner, 2026-11-16 | Retired and replaced by Cloudflare Web Analytics. The gtag block is removed from `calc/templates/calc/base.html`. The Cloudflare beacon is injected at the edge, not by a template. |

## Open owner questions

1. Retention of accounts and Saved Cases: how long are they kept, and when are they deleted? The copy states no period.
2. Rights-request channel and contact: how can a family ask for access or deletion, and at what address? The copy says that no dedicated way exists yet and names the Contact page until then, and My cases has no delete action today.
3. Governing law and operator identity: which law applies and who is the operator? The Terms say nothing on either.
4. Cloudflare Web Analytics: verify that the beacon is enabled and collects only what the Privacy page says.
5. Social-login providers: the login UI offers Facebook and LinkedIn; `AUTHENTICATION_BACKENDS` also lists Instagram, which no UI offers. Confirm the intended set.
6. Female-deceased Arabic wording is not in scope for this story and stays an owner question.
