# Sprint Change Proposal — Retire the remaining legacy Django pages, add an Account page

- **Date:** 2026-12-04
- **Requested by:** Ahmad (owner)
- **Mode:** Incremental. All five edit proposals were approved one by one.
- **Scope:** Moderate (two new stories in the in-progress Epic 13, small PRD/architecture/UX additions).

## 1. Issue summary

**Problem.** The old server-rendered Django pages are still live in production: `/<lang>/calc/` (the calculation list), `new/`, `<id>/` (detail), the deceased and 23 per-heir create/update/delete forms, calculation update and delete, `error/`, and `/<lang>/profile/`. Story 12.1 retired only the `results/` and `new-results/` pages (410 "This page has moved"), and its spec ruled out touching the rest. The work to retire them is recorded in `deferred-work.md` ("Retire the remaining legacy Django HTML pages", owner decision 2026-11-13), but no epic or story schedules it. Its prerequisite is done: the legacy calculation import converted 2,053 cases, case 2402 was converted later, and the Story 8.12 purge deleted the 1,145 empty drafts.

**Discovery.** The owner saw `/en/calc/` being served and asked why old pages were still there.

**Evidence.**
- `mawareeth/urls.py`: `calc_patterns` and `user_auth_patterns` are still included in `i18n_patterns`.
- `mawareeth/settings.py:387` and `:437`: `LOGIN_REDIRECT_URL = 'calc:index'`. `api/auth_views.safe_next` falls back to it, and so does social sign-in (Facebook, LinkedIn) without a `next`. **Users who sign in that way land on the legacy calculation list.** `LOGOUT_REDIRECT_URL` was also `calc:index` until a later line overrode it with `'login'`.
- `calc/templates/404.html`: the site-wide Django 404 page links to "Go to my calculations" (`calc:index`).
- `mawareeth/settings.py:255`: `LegacyPageCSPMiddleware` and `calc/static/calc/vendor/` exist only to serve these pages.
- `user_auth/views.profile` edits only `username` and `email` (`ProfileUpdateForm` has no fields). The Next.js app has no equivalent page; its nav shows only "Change password".

## 2. Impact analysis

**Epics.**
- Epic 13 (in progress) can still be completed as planned. It gains Story 13.7 (Account page) and Story 13.8 (retire legacy pages), built next, before 13.3.
- No later epic becomes obsolete. Epics 18 and 19 (new Locales) get smaller: FR-27 requires "account pages" in every Locale, and the Account page uses the message catalog, so there are no legacy Django templates to translate.

**Stories.** Only new stories are added. Story 12.1 stays done; its 410 moved view is reused.

**Artifacts.**
- PRD: new FR-46, and wave 1 now includes it.
- Epics: Epic 13 intro, Stories 13.7 and 13.8, FR inventory, FR coverage map, Epic List.
- Architecture: project tree, capability map, and the Deferred list.
- UX `EXPERIENCE.md`: information architecture rows, global shell, gaps list, and the Contact row correction.
- `deferred-work.md` and `sprint-status.yaml`.

**Technical.**
- Django: URL removal, settings redirects, deletion of views, templates, forms and static files, removal of the CSP middleware, `.po` cleanup.
- New internal endpoint `api/v1/account/`.
- New Next.js page `/<locale>/account/` and a nav change.
- No data model changes: `Calculation` rows and models, migrations, `legacy_compute` and `manasikhat.py` stay.
- No deploy or infrastructure changes.

## 3. Recommended approach

**Direct adjustment (option 1):** add two stories to Epic 13.
- **Effort:** medium. Story 13.7 is a new endpoint, a page and translations; Story 13.8 is mostly deletion plus redirects and tests.
- **Risk:** low. Retired URLs give a plain 410, and the decision not to redirect into migrated cases stands.
- **Timeline:** Epic 13 grows by two stories, and the login redirect is fixed in the next release.
- Rollback (option 2) is not applicable, and an MVP review (option 3) is not needed.

**Owner decisions (2026-12-04):**
1. Every retired legacy calculation URL returns Story 12.1's localized 410 moved page linking to My cases. None redirects into a migrated Saved case, consistent with the 2026-11-13 decision.
2. Build a Next.js Account page now to replace `/profile/`, instead of dropping profile editing. `/profile/` redirects to it.
3. Place the work in Epic 13 as Stories 13.7 and 13.8, built next.

## 4. Detailed change proposals

### 4.1 Epics (`epics.md`)

**Epic 13 intro, sentence appended:**

> … Ticket data is minimised and deletable. Signed-in users manage their account details in the web app, and the last server-rendered legacy pages are retired.

**Epic List, Epic 13:** `**FRs covered:** FR-34, FR-35, FR-36, FR-37` → `**FRs covered:** FR-34, FR-35, FR-36, FR-37, FR-46`

**Requirements Inventory, added after FR-45:**

> FR-46: A signed-in user manages their username and email in the web app; the old calculation and profile pages are retired. _(§4.2 Saved cases; wave 1)_

**FR coverage map, added:** `FR-46: Epic 13 - Account page and retirement of the old Django pages`

**NEW Story 13.7: Manage account details in the web app**

As a signed-in user,
I want one Account page where I can see and change my username and email and reach password change,
So that I don't need the old Django profile page.

**Acceptance Criteria:**

**Given** a signed-in user opens `/<locale>/account/` (ar/en/fr)
**When** the page loads
**Then** it shows the current username and email, with a link to the existing password-change page (FR-46)
**And** a guest is sent to sign-in with `next` set to the Account page.

**Given** the user changes their username or email and submits
**When** the new values are valid and the current password is supplied (required for an email change)
**Then** a new `api/v1/account/` endpoint, CSRF-protected and throttled like `auth`, saves them, and the page confirms the change (FR-46)
**And** a username already taken, an invalid email or a wrong password returns a localized field error, never a 500. A user who signed in through Facebook or LinkedIn and has no usable password cannot change the email here; the page says so and points to Contact.

**Given** the signed-in nav
**When** it renders
**Then** "Change password" is replaced by "Account" (FR-46, AD-21)
**And** keyboard access, visible focus and RTL are kept, and every new string goes through the message catalog in all three Locales.

**NEW Story 13.8: Retire the remaining legacy Django pages**

As the owner,
I want every remaining server-rendered calculation page and the old profile page retired,
So that nobody lands on the old app and only the Next.js product is served.

**Acceptance Criteria:**

**Given** any URL from the legacy calculation routes (list, new, detail, deceased and per-heir create/update/delete, calc update and delete, error), in any Locale, by any user or a guest, GET or POST
**When** it is requested
**Then** it returns Story 12.1's localized 410 "This page has moved" page linking to My cases (FR-46)
**And** it never looks up a Calculation or reveals whether one exists, and never redirects into a migrated Saved case (owner decision 2026-11-13).

**Given** `/<locale>/profile/`
**When** it is requested
**Then** it redirects (302) to `/<locale>/account/` from Story 13.7.

**Given** a sign-in, sign-up or social sign-in with no safe `next`, or a sign-out
**When** Django resolves where to go
**Then** `LOGIN_REDIRECT_URL` points to My cases and `LOGOUT_REDIRECT_URL` to the site root, replacing `calc:index` (FR-46)
**And** the site-wide 404 page links to My cases, not "my calculations".

**Given** the retired views, forms, templates, the `calc/static` assets only they use, and their tests
**When** this story ships
**Then** they are deleted, and `LegacyPageCSPMiddleware` and `calc/static/calc/vendor/` are removed when nothing that remains uses them (`moved.html` is standalone; `/admin/` uses its own static files)
**And** `Calculation` data, its models and migrations, `legacy_compute`, `manasikhat.py`, `/admin/` and the `moved` view stay; gettext entries used only by deleted templates are removed from the `.po` files; a test proves every retired route name now returns 410.

### 4.2 PRD (`prds/prd-mawareeth-2026-11-16/prd.md`)

**§4.2 Saved cases, added after FR-9:**

> #### FR-46: Account details in the web app; old pages retired
> A signed-in user manages their account in the web app, and the old server-rendered calculation and profile pages are no longer served.
>
> **Consequences (testable):**
> - An Account page shows the username and email, lets the user change them (an email change asks for the current password), and links to password change. It is available in every published Locale.
> - Every old calculation page URL returns a "This page has moved" page linking to My cases. None redirects into a migrated Saved case. The old profile URL goes to the Account page.
> - Signing in without a destination lands on My cases. No sign-in, sign-out or error page links to an old page.

**§6.1 Waves, wave 1:**
- Contents gains "account page and retirement of the old pages".
- FRs: `… FR-31 to FR-37, FR-44, FR-45` → `… FR-31 to FR-37, FR-44, FR-45, FR-46`

### 4.3 Architecture (`architecture/architecture-mawareeth-2026-11-16/ARCHITECTURE-SPINE.md`)

No architecture decision changes.

**Project tree:**
`calc/  # legacy ORM models; compute() becomes an adapter onto engine` → `calc/  # legacy ORM models and the 410 "moved" view; compute() becomes an adapter onto engine; no other HTML pages (FR-46)`

**Capability → Architecture Map, row added after FR-45:**
`| FR-46 account page, legacy page retirement | `api` (account endpoint), `web`, `calc` (moved view), settings (login/logout redirects) | AD-21 |`

**Deferred:** the bullet "Retiring the legacy server-rendered results pages and the Google Analytics tag …" becomes:

> - ~~Retiring the legacy server-rendered results pages and the Google Analytics tag.~~ Decided and done in Story 12.1 (owner, 2026-11-16). The remaining legacy pages (calculation list, detail, forms, profile, error) are retired by Stories 13.7 and 13.8 (FR-46). After that, the only server-rendered HTML left is `/admin/` and the 410 moved page.

### 4.4 UX (`ux-designs/ux-mawareeth-2026-11-16/EXPERIENCE.md`)

**Information Architecture table, Contact us row corrected:**

`| Contact us | `/{locale}/contact/` (Story 13.2; on `development`, not yet in production) | Footer, results refusal, Full results help link | Ticket form and WhatsApp | UJ-5 |`

**Rows added after the Account row:**

```
| Account details | new, `/{locale}/account/` | Nav (signed in): "Account" replaces "Change password" | See and change username and email; link to Password change (FR-46) | UJ-3 |
| Retired legacy pages | `/{locale}/calc/…`, `/{locale}/<id>/…`, `/{locale}/profile/` | Old bookmarks, old emails | 410 "This page has moved" linking to My cases; profile goes to Account (FR-46) | — |
```

**Global shell:** "top nav (Home, Interview, My cases and account links when signed in, language list)" → "top nav (Home, Interview, and, when signed in, My cases and Account, language list)".

**Gaps and open items:** "Account pages, Shared case, Received/Invite are covered only indirectly by UJ-2 and UJ-6." → "Shared case and Received/Invite are covered only indirectly by UJ-2 and UJ-6. Account pages are now covered by FR-46."

### 4.5 Deferred work (`implementation-artifacts/deferred-work.md`)

The "Retire the remaining legacy Django HTML pages" entry:
- **summary:** Retire the remaining legacy Django HTML pages (calc list, new, detail, forms, delete confirmations, profile, error). Results were retired in 12.1; the rest return the 410 moved page, and profile goes to the new Account page.
- **evidence:** appended "Owner decision 2026-12-04: 410 moved page for every calc URL; build a Next.js Account page to replace profile."
- **resolved_by:** scheduled as Stories 13.7 and 13.8 (`sprint-change-proposal-2026-12-04.md`). Remove this entry when 13.8 is done.

### 4.6 Sprint status (`implementation-artifacts/sprint-status.yaml`)

Under `epic-13`, after 13-6:

```yaml
  13-7-manage-account-details-in-the-web-app: backlog
  13-8-retire-the-remaining-legacy-django-pages: backlog
```

`epic-13` stays `in-progress`.

## 5. Implementation handoff

- **Scope:** Moderate. Product Owner / Developer roles apply the artifact edits; the Developer builds the stories.
- **Sequence:** 13.7, then 13.8 (the profile redirect needs the Account page), then 13.3 to 13.6 as planned. 13.7 and 13.8 ship in the same release, ideally together with 13.1 and 13.2, which are already on `development`.
- **Build:** `bmad-create-story` for 13.7 and 13.8, then `bmad-build` per story.
- **Success criteria:**
  - Every legacy calculation URL returns 410 in ar/en/fr for owners, other users and guests.
  - `/profile/` reaches the Account page.
  - A password or social sign-in without `next` lands on `/<lang>/cases/`.
  - A user can change their username and email from the Account page.
  - No template, view or test references a retired route name.
  - The legacy CSP middleware and vendored assets are gone.
  - The full Django and web test suites and the affected e2e specs pass.

## Checklist record

- 1.1 to 1.3 done. The trigger is an owner observation in production, not a story; it relates to Story 12.1.
- 2.1 to 2.5 done. Epic 13 gains two stories, which are built next.
- 3.1 to 3.4 done. There is no `AGENTS.md` in this repo.
- 4.1 viable; 4.2 not viable; 4.3 not needed; 4.4 done.
- 5.1 to 5.5 done. 6.1 and 6.2 done.
- 6.3 done (approved by the owner 2026-12-04). 6.4 done: `sprint-status.yaml` has 13-7 and 13-8 as `backlog`. 6.5 done: handed off to `bmad-create-story` for 13.7, then 13.8.
- Applied 2026-12-04: `epics.md`, `prd.md`, `ARCHITECTURE-SPINE.md`, `EXPERIENCE.md`, `deferred-work.md`, `sprint-status.yaml`.
- Narrowing: the planning documents were searched for legacy, retirement, account, profile and FR passages, and those parts were read; they were not read in full.

## Addendum (2026-12-04, during Story 13.7 planning)

**Email is read-only on the Account page** (owner decision). The social sign-in pipeline uses `associate_by_email`, so the unverified email change approved above (sections 4.1, 4.2, 4.4 and the success criteria) would let an account holder capture a victim's later Facebook/LinkedIn sign-in. Story 13.7, FR-46 and EXPERIENCE.md were updated to match: the username is editable, the email is read-only with a Contact link, and a verified email change is deferred. The old `/profile/` page keeps the unverified change until Story 13.8 retires it.
