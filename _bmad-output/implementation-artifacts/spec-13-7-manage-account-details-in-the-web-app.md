---
title: 'Story 13.7: Manage account details in the web app'
type: 'feature'
created: '2026-12-04'
status: 'done'
route: 'dispatch'
baseline_revision: 'dc6d8cbd7910d814e3e55c2d0e8386c6fc25a786'
review_loop_iteration: 0
followup_review_recommended: true
deferred:
  - summary: >-
      A stored language cookie overrides the page locale's Accept-Language on the unprefixed /api/v1/ routes, so a French Account page can show English field errors.
    evidence: |-
      LocaleMiddleware (mawareeth/settings.py:248) checks the language cookie before Accept-Language (django/utils/translation/trans_real.py:580-599). web/src/api/auth.ts sends the page locale only as Accept-Language. Every existing auth form (submitAuth, passwordChangeStatus) shares this behaviour, so it predates Story 13.7.
    location: >-
      web/src/api/auth.ts
    severity: medium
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
- [x] `api/auth_views.py` -- add `AccountView(AuthView)`: `IsAuthenticated`; GET returns `{username, email, has_password}`; POST validates and saves the allowed fields, returns the same shape or 400 field errors.
- [x] `api/urls.py` -- route `account/`.
- [x] `api/tests.py` -- `AccountApiTests`: every I/O matrix row in ar/en/fr where messages differ, the response field allow-list, and that another session stays signed in after a rename.
- [x] `web/src/api/auth.ts` -- `accountStatus`, `saveAccount`.
- [x] `web/src/app/[locale]/account/page.tsx`, `account-form.tsx` -- page, loading/ready/saving/saved/error states, link to `/<locale>/password-change/` (shown only when `has_password`).
- [x] `web/src/app/[locale]/account/account-form.test.tsx` -- guest redirect, render, rename success, field error kept with the typed text, throttled, network error.
- [x] `web/src/app/[locale]/site-nav.tsx`, `web/src/i18n/messages.ts`, `web/src/app/robots.ts` -- nav link, strings, robots.
- [x] `_bmad-output/implementation-artifacts/deferred-work.md` -- native-review entry for the new ar/fr strings, and an entry for a verified email change (confirmation link to the new address; reject an address already on another account) because of `associate_by_email`.

**Acceptance Criteria:**
- Given a signed-in user in ar, en or fr, when they open `/<locale>/account/`, then they see their username in an editable field, their email as read-only text with a Contact link, and, if they have a password, a link to change it.
- Given the signed-in nav, when it renders, then it shows "Account" linking to `/<locale>/account/` and no "Change password" link.
- Given `npm run build`, when the export completes, then `out/{ar,en,fr}/account/index.html` exist.

## Implementation Notes

## Spec Change Log

## Review Triage Log

### 2026-12-04 — Review pass
- verdicts: 44 findings — high 4, medium 8, low 27, false 5, maybe-false 0
- layers: one combined read-only codex call (Codex tier: standard), no fallback needed.
- findings:
  - `[medium]` `[patch]` blind-hunter: rename saves the whole user row and can overwrite a concurrent password/email change — `AccountView.post` now saves with `update_fields=['username']` and refreshes email/password before responding.
  - `[low]` `[patch]` blind-hunter: uncontrolled input keeps typed text when the server returns a trimmed username — input value is set from `result.username` on success; test types ` new-name `, server returns `new-name`.
  - `[low]` `[patch]` blind-hunter: username editable while a save is pending — input is `readOnly` while saving.
  - `[low]` `[reject]` blind-hunter: initial GET has no deadline — same as `passwordChangeStatus`; fix adds a timer and retry state, and a hung connection is rare.
  - `[low]` `[reject]` blind-hunter: a previous field error stays while the user edits — `auth-form.tsx` behaves the same; fix adds a change-handler branch for a cosmetic gain.
  - `[low]` `[patch]` blind-hunter: read stub answers any GET, so a wrong URL passes — test now asserts exactly one GET to `/api/v1/account/` with `Accept-Language` = locale.
  - `[medium]` `[patch]` blind-hunter: invalid-name test asserts only the field key — empty, 151-char and `bad name!` now assert the full localized error object in ar/en/fr (spec task required ar/en/fr).
  - `[high]` `[patch]` edge-case-hunter: rename rewrites a stored email because `AbstractUser.clean()` normalizes it and `form.save()` saves every column (verified at django/contrib/auth/models.py:497-499) — fixed by `update_fields=['username']`; new test keeps `Auth@EXAMPLE.COM` exact in DB and response.
  - `[medium]` `[patch]` edge-case-hunter: concurrent password change can be reverted by the rename save — same root and fix as the full-row save.
  - `[low]` `[reject]` edge-case-hunter: user row deleted between auth and save is reinserted — with `update_fields` Django raises instead of inserting; the race needs a concurrent account deletion that the app does not offer.
  - `[low]` `[patch]` edge-case-hunter: username not NFKC-normalized like signup — `AccountForm.Meta.field_classes = {'username': UsernameField}`.
  - `[false]` `[reject]` edge-case-hunter: non-username IntegrityError reported as "taken" — with `update_fields=['username']` the only constraint the UPDATE can violate is username uniqueness.
  - `[low]` `[reject]` edge-case-hunter: initial GET hangs forever — duplicate of the no-deadline finding; same reason.
  - `[low]` `[patch]` edge-case-hunter: saved notice beside a non-canonical username — duplicate of the trimmed-name finding; same fix.
  - `[low]` `[patch]` edge-case-hunter: edits during a pending save — duplicate; `readOnly` while saving.
  - `[low]` `[reject]` edge-case-hunter: save resolving after unmount redirects the user — the Account nav link is a full-page `<a>` on a static export, so no client-side navigation unmounts the form mid-save.
  - `[low]` `[reject]` edge-case-hunter: stale error on edit — duplicate; same reason as above.
  - `[high]` `[patch]` edge-case-hunter (claim): "email never changes" does not hold — duplicate of the email-normalization finding; same fix and test.
  - `[medium]` `[patch]` edge-case-hunter (claim): "ar/en/fr where messages differ" not covered for invalid names — duplicate; localized assertions added.
  - `[low]` `[patch]` verification-gap: Account GET URL/locale unverified — duplicate; GET URL and header asserted.
  - `[low]` `[reject]` verification-gap: no browser test follows the nav link to the exported page — the build check asserts `out/{ar,en,fr}/account/index.html` and the nav test asserts the href; a new Playwright case is more than a direct correction.
  - `[low]` `[patch]` verification-gap: real auth quota not exercised on Account — new test spends the quota with POSTs, gets a real 429, and GET stays 200.
  - `[medium]` `[patch]` verification-gap: localized required/length/character errors unpinned — duplicate; localized assertions added.
  - `[low]` `[patch]` verification-gap: robots test omits `account` — added to the private-page list in `web/src/seo/seo.test.ts`.
  - `[low]` `[patch]` verification-gap: success test cannot show the stored value — duplicate of the trimmed-name finding.
  - `[high]` `[patch]` verification-gap (other): email normalization plus full-row save — duplicate of the email finding.
  - `[medium]` `[defer]` verification-gap (other): language cookie beats `Accept-Language` on `/api/v1/` — pre-existing across every auth endpoint; recorded in frontmatter `deferred`.
  - `[low]` `[reject]` intent-alignment: endpoint, page and link are tested separately, not as one journey — descriptive; unit tests plus the build artifact check cover each surface the ACs name.
  - `[high]` `[patch]` intent-alignment: read-only email not held at the database write — duplicate of the email finding.
  - `[medium]` `[defer]` intent-alignment: "request's Locale" reading diverges when a language cookie exists — duplicate of the cookie finding.
  - `[low]` `[patch]` intent-alignment: API test forces a GET 429 the real throttle cannot produce — the real-quota test now shows GET stays 200.
  - `[low]` `[patch]` cross-story-contract: stale username after a 200 POST — duplicate of the trimmed-name finding.
  - `[false]` `[reject]` cross-story-contract: `accountStatus` drops the 403 `detail` — the only consumer branches on status; nothing reads `detail`.
  - `[low]` `[patch]` cross-story-contract: social-only POST envelope not asserted in full — `test_social_only_user` now asserts the whole envelope.
  - `[medium]` `[patch]` cross-story-contract: invalid-name 400 envelope unasserted — duplicate; full error objects asserted.
  - `[low]` `[reject]` cross-story-contract: non-object 400 never passes through the client decoder — the client always sends an object, and the generic error branch handles it.
  - `[false]` `[reject]` cross-story-contract: anonymous POST 403 envelope unexercised — the form branches on status 403 only, so the body cannot change behaviour.
  - `[false]` `[reject]` cross-story-contract: missing-CSRF 403 envelope unexercised — same; status-only branch.
  - `[false]` `[reject]` cross-story-contract: 429 wait/`Retry-After` envelope unexercised — the form ignores the 429 body and shows `auth.throttled`.
  - `[low]` `[reject]` cross-story-contract: malformed-JSON 400 untested — the client never sends it; generic error branch.
  - `[low]` `[reject]` cross-story-contract: 415 unsupported media untested — no consumer sends non-JSON.
  - `[low]` `[reject]` cross-story-contract: 405 envelope untested — no consumer sends other methods.
  - `[low]` `[reject]` cross-story-contract: `?format=xml` 404 untested — no consumer adds a format override.
  - `[low]` `[reject]` cross-story-contract: 406 envelope untested — no consumer asks for another type.
  - `[low]` `[reject]` cross-story-contract: OPTIONS metadata untested — no consumer requests it.

## Auto Run Result

Status: done

**Summary:** Signed-in users get a Next.js Account page at `/<locale>/account/` (ar/en/fr). It shows the username in an editable field and the email as read-only text, with a Contact link. A link to change the password appears only for accounts that have one. The page is backed by `GET/POST /api/v1/account/`, which saves only the username and never touches the email. The signed-in nav's "Change password" link is now "Account".

**Files changed:**
- `api/auth_views.py` — `AccountForm` (username only, `UsernameField`) and `AccountView` (auth pattern; saves with `update_fields=['username']`).
- `api/urls.py` — `account/` route.
- `api/tests.py` — `AccountApiTests` (10 tests): every matrix row, a non-normalized email kept, localized errors, the real quota, the IntegrityError race.
- `web/src/api/auth.ts` — `accountStatus`, `saveAccount`.
- `web/src/app/[locale]/account/page.tsx`, `account-form.tsx` — page and form states.
- `web/src/app/[locale]/account/account-form.test.tsx` — page tests.
- `web/src/app/[locale]/site-nav.tsx` — Account link replaces Change password.
- `web/src/app/[locale]/auth-form.test.tsx` — nav test expects Account.
- `web/src/i18n/messages.ts` — `nav.account` and the `account` namespace in ar/en/fr.
- `web/src/app/robots.ts`, `web/src/seo/seo.test.ts` — `account` added to the private pages and asserted.
- `_bmad-output/implementation-artifacts/deferred-work.md` — native review of the ar/fr strings; verified email change.

**Review findings:** 44 findings. Patches were applied for 1 high root cause, 2 medium (full-row save race, localized invalid-name tests) and 7 low: trimmed username display, read-only while saving, GET URL assertion, UsernameField, real quota test, robots test, social-only envelope. Some were reported by several layers. One medium item was deferred (language cookie precedence, pre-existing). The other findings were rejected; each reason is in the triage log above.

**Follow-up review recommended: true.** Patched this pass: high 1, medium 2, low 7. The risk not independently re-reviewed is the rewritten save path in `AccountView.post` (`form.save(commit=False)`, `save(update_fields=['username'])`, `refresh_from_db`) and the switch to `UsernameField`. Only the implementer's own tests verified them.

**Implementation fixes by the parent:** the implementer's new test file contained a literal NUL byte, which git treated as binary; it was replaced with the `"\u0000"` escape. Line endings were normalized to LF per `.gitattributes`. A collapsed line continuation in the throttle test was split.

**Verification (after patches):**
- `uv run python manage.py test api.tests --noinput --keepdb --parallel 2 --exclude-tag slow`: 361 tests OK.
- `npm test`: 972 pass, 0 fail.
- `npm run i18n`: exit 0.
- `npm run lint`: 0 errors, 20 pre-existing warnings.
- `npm run typecheck`: exit 0.
- `npm run build`: exit 0; `out/{ar,en,fr}/account/index.html` exist.

**Residual risks:**
- The new ar/fr strings need native review (listed in deferred-work.md).
- The UI was verified by unit tests and the static export only, not in a browser.
- The language-cookie locale precedence is deferred.

## Verification

**Commands:**
- `uv run python manage.py test api.tests --noinput --keepdb --parallel 2 --exclude-tag slow` -- expected: pass, including `AccountApiTests`.
- `cd web && npm test` -- expected: pass, including `account-form.test.tsx`.
- `cd web && npm run i18n` -- expected: exit 0.
- `cd web && npm run lint && npm run typecheck` -- expected: clean.
- `cd web && npm run build` -- expected: export succeeds with the three `account/index.html` files.
