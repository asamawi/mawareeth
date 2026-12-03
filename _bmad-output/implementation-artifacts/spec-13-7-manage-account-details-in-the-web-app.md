---
title: 'Story 13.7: Manage account details in the web app'
type: 'feature'
created: '2026-12-04'
status: 'ready-for-dev'
route: 'dispatch'
baseline_revision: '739a465a5882d50478b97f54d923c5d23d1080a0'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-13-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The only place a signed-in user can see or change their username and email is the legacy Django `/<lang>/profile/` page, which Story 13.8 retires (FR-46). The Next.js app has no account page; its nav offers only "Change password".

**Approach:** Add a Next.js Account page at `/<locale>/account/` backed by a new `api/v1/account/` endpoint. It shows the username and email, saves a username change, and links to the existing password-change page. The signed-in nav's "Change password" link becomes "Account".

**Decision (owner, 2026-12-04): the email is read-only.** The social sign-in pipeline uses `associate_by_email` (`mawareeth/settings.py:465`). An unverified email change would let an account holder set a victim's address and capture the victim's later Facebook/LinkedIn sign-in and saved cases. The page shows the email with a short note that it can be changed through Contact (link to `/<locale>/contact/`). A verified email change is deferred.

## Boundaries & Constraints

**Always:**
- The endpoint follows the existing auth API pattern: `CsrfProtectedWrites` + `IsAuthenticated`, `AuthThrottle`, `never_cache`, non-object payloads rejected (`AuthView` in `api/auth_views.py`).
- Username validation is Django's own (`User.username` validators, max length, uniqueness). A concurrent duplicate (IntegrityError) returns the same localized field error as signup, never a 500.
- Field errors come back as `{"errors": {field: [messages]}}` in the request's Locale (ar/en/fr), the shape `auth-form.tsx` already renders.
- A guest opening the page, or getting 403 from the endpoint, is sent to `/<locale>/login/?next=/<locale>/account/`.
- Every new string is in `messages.ts` for ar, en and fr; `npm run i18n` passes. New ar/fr strings are listed in `deferred-work.md` for native review.
- Nav: `Account` uses the same `linkClass`, keyboard access, visible focus and RTL as the other nav links.
- `account` is added to `privatePages` in `web/src/app/robots.ts`.

**Never:**
- No change to the legacy profile view, `calc` routes or login/logout redirects (Story 13.8).
- No new model, migration or field on `User`/`Profile`.
- No avatar or other profile fields.
- The endpoint never changes the email: an `email` key in the POST body is ignored and the stored email stays the same.
- The response never includes the password hash, social-auth uids or any field other than `username`, `email`, `has_password`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Read | GET, signed in | 200 `{username, email, has_password}` | — |
| Guest | GET or POST, not signed in | 403; page redirects to login with `next` | — |
| Missing CSRF | POST without token | 403 | — |
| Rename | POST `{username:"new"}`, free name | 200 `{username, email, has_password}`; page shows saved notice | — |
| Name taken | POST `{username}` used by another user | 400 `{errors:{username:[…]}}` localized | IntegrityError race → same 400 |
| Invalid name | empty, >150 chars, disallowed chars | 400 `{errors:{username:[…]}}` | — |
| Email in body | POST `{username, email:"x@evil.test"}` | 200; username saved, email unchanged | — |
| Social-only user | `has_password` false | Page works; no password-change link | — |
| Non-object body | `[]`, string | 400 `invalid_payload` | — |
| Throttled | over `auth` rate | 429; page shows `auth.throttled` | — |

</frozen-after-approval>

## Code Map

- `api/auth_views.py:42-49` -- `AuthView` (CSRF, `AuthThrottle`, `never_cache`, payload check). Subclass it for `AccountView`. `:64-78` `SignupView` shows the IntegrityError → `unique_error_message` pattern to reuse. `:131-145` `PasswordChangeView` is the closest shape (GET status + POST, `IsAuthenticated`).
- `api/urls.py:22` -- add `path('account/', auth_views.AccountView.as_view(), name='account')` next to the auth routes (before the catch-all at `:53`).
- `user_auth/forms.py:23-28` -- `UserUpdateForm` (username, email). Do not reuse it (it edits email); use a ModelForm with `fields = ['username']` only.
- `api/tests.py:4612-4625` -- `AuthApiTests` setUp/`post` helpers (CSRF client, `SESSION_URL`); `:4780` `PasswordChangeApiTests` shows how to reuse them. Add `AccountApiTests` beside it.
- `web/src/api/auth.ts` -- add `accountStatus(locale, signal)` (GET) and `saveAccount(locale, data)` (POST via `write`), following `passwordChangeStatus` / `submitAuth`.
- `web/src/app/[locale]/password-change/page.tsx` -- server-page shape to copy for `account/page.tsx`.
- `web/src/app/[locale]/auth-form.tsx` -- field rendering, error display, 403 → `loginHref` redirect, pending state. Build a separate `account-form.tsx` client component in the same style rather than adding another branch to `AuthForm`.
- `web/src/app/[locale]/auth-form.test.tsx` -- test harness (fetch stub, `mount`, redirect capture) to copy for `account-form.test.tsx`.
- `web/src/app/[locale]/site-nav.tsx:74` -- replace the `password-change` link with `/${locale}/account/` and `nav.account`.
- `web/src/i18n/messages.ts:42-52` -- `Messages` type; add `nav.account` and an `account` namespace (heading, save, saved notice, password link text, email note with its Contact link text); reuse `auth.username` / `auth.email` labels. ar `:389`, en `:767`, fr `:1146` blocks.
- `web/src/app/robots.ts:10-13` -- add `"account"` to `privatePages`.

## Tasks & Acceptance

**Execution:**
- [ ] `api/auth_views.py` -- add `AccountView(AuthView)`: `IsAuthenticated`; GET returns `{username, email, has_password}`; POST validates and saves the allowed fields, returns the same shape or 400 field errors.
- [ ] `api/urls.py` -- route `account/`.
- [ ] `api/tests.py` -- `AccountApiTests`: every I/O matrix row in ar/en/fr where messages differ, the response field allow-list, and that another session stays signed in after a rename.
- [ ] `web/src/api/auth.ts` -- `accountStatus`, `saveAccount`.
- [ ] `web/src/app/[locale]/account/page.tsx`, `account-form.tsx` -- page, loading/ready/saving/saved/error states, link to `/<locale>/password-change/` (shown only when `has_password`).
- [ ] `web/src/app/[locale]/account/account-form.test.tsx` -- guest redirect, render, rename success, field error kept with the typed text, throttled, network error.
- [ ] `web/src/app/[locale]/site-nav.tsx`, `web/src/i18n/messages.ts`, `web/src/app/robots.ts` -- nav link, strings, robots.
- [ ] `_bmad-output/implementation-artifacts/deferred-work.md` -- native-review entry for the new ar/fr strings, and an entry for a verified email change (confirmation link to the new address; reject an address already on another account) because of `associate_by_email`.

**Acceptance Criteria:**
- Given a signed-in user in ar, en or fr, when they open `/<locale>/account/`, then they see their username in an editable field, their email as read-only text with a Contact link, and, if they have a password, a link to change it.
- Given the signed-in nav, when it renders, then it shows "Account" linking to `/<locale>/account/` and no "Change password" link.
- Given `npm run build`, when the export completes, then `out/{ar,en,fr}/account/index.html` exist.

## Implementation Notes

## Spec Change Log

## Review Triage Log

## Verification

**Commands:**
- `uv run python manage.py test api.tests --noinput --keepdb --parallel 2 --exclude-tag slow` -- expected: pass, including `AccountApiTests`.
- `cd web && npm test` -- expected: pass, including `account-form.test.tsx`.
- `cd web && npm run i18n` -- expected: exit 0.
- `cd web && npm run lint && npm run typecheck` -- expected: clean.
- `cd web && npm run build` -- expected: export succeeds with the three `account/index.html` files.
