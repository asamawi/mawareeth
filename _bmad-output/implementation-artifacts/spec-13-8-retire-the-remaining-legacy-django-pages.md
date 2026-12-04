---
title: 'Story 13.8: Retire the remaining legacy Django pages'
type: 'chore'
created: '2026-12-04'
status: 'done'
baseline_revision: 'ea2a0d9a519a63ec139ae9c0038f4c09e103ca75'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-13-context.md'
warnings: [oversized]
deferred:
  - summary: >-
      The default My cases fallback after sign-in follows Django's active locale, so a stored language cookie beats the page's Accept-Language and a French sign-in page can land on Arabic My cases.
    evidence: |-
      safe_next falls back to /<locale()>/cases/; LocaleMiddleware checks the language cookie before Accept-Language. A GET to auth/login/ with Accept-Language fr and an ar cookie returned /ar/cases/. The baseline fallback (resolve_url('calc:index')) reversed with the same active locale, and Story 13.7 deferred the same cookie behaviour for every /api/v1/ auth form.
    location: >-
      api/auth_views.py:30-34
    severity: medium
---

<intent-contract>

## Intent

**Problem:** The old server-rendered calculation pages (list, new, detail, person forms, delete confirmations, error) and `/<lang>/profile/` are still served, and sign-in/sign-out with no `next` still resolve to `calc:index` (FR-46). Only the Next.js product, `/admin/` and the 410 moved page should remain.

**Approach:** Point every legacy `calc` route name at the existing `moved` view (410, links to My cases), redirect `/<lang>/profile/` to `/<lang>/account/`, send default sign-in to My cases and sign-out to the site root, make the 404 page standalone with a My cases link, then delete the dead views, forms, templates, static assets, middleware, settings and tests.

## Boundaries & Constraints

**Always:**
- Every name in the `calc` URL namespace keeps its path and resolves to `calc.views.moved`, which answers any method, any user or guest, with 410 and `calc/moved.html`, never touching the `Calculation` table (no query against `calc_*` tables).
- `moved` stays `@csrf_exempt` and `@login_not_required` and accepts any URL kwargs (`pk`, `calc_id`, none).
- `/<lang>/profile/` (GET/HEAD) → 302 to `/<lang>/account/`, for guests too (the Account page does its own sign-in redirect); query string kept. Reuse `web_views.auth_redirect` with `{'page': 'account'}`.
- `LOGIN_REDIRECT_URL = '/accounts/cases/'` (a literal path: `social_core.utils.setting_url` accepts only values starting with `/`) served by a new unprefixed route `accounts/cases/` → `web_views.auth_redirect`, `{'page': 'cases'}`, name `my_cases`. `LOGOUT_REDIRECT_URL = '/'` (the `web-site-root` view). Each setting is defined once.
- `api/auth_views.py:safe_next` falls back to `/<locale()>/cases/` (the API request's Locale, i.e. the page's) instead of `resolve_url(settings.LOGIN_REDIRECT_URL)`.
- 404 page is standalone (no `calc/base.html`), styled like `500.html`, `lang`/`dir` set, links to `/<LANGUAGE_CODE>/` always and to `/<LANGUAGE_CODE>/cases/` with the existing `My cases` msgid when signed in. No new msgids anywhere.
- `.po` cleanup is identical across ar, en, fr: remove a msgid only when every place it occurs in tracked source is a deleted file; keep any msgid still used by remaining `.py`/`.html`/`.txt` code and any msgid equal to a `calc/models.py` class name. Recompile `.mo` with `uv run python manage.py compile_catalog`.
- Test edits: delete tests that only exercise retired views; rewrite (not delete) tests whose subject survives — model/compute behaviour, 404/500 pages, language switching, login exemptions — so they no longer go through retired views.

**Never:**
- No change to `Calculation`/heir models, migrations, `legacy_compute`, `calc/manasikhat.py`, `calc/proof.py`, `calc/schools.py`, `calc/adapters.py`, `/admin/`, `calc/templates/calc/moved.html`, `calc/templates/500.html` content, or the `user_auth` models/`UserCreationForm`/signals.
- Never redirect a retired calc URL into a Saved case, and never reveal whether a Calculation exists.
- No change to user-facing translation text; no edits to `pyproject.toml`/`uv.lock`.
- No change to the Next.js app beyond the `auth-form.test.tsx` mock value.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Retired route | any `calc:<name>`, ar/en/fr, GET/POST/HEAD, guest or signed-in, owned/other/missing id | 410, moved page, `href="/<lang>/cases/"`, identical body for existing vs missing id | POST without CSRF token still 410 |
| Profile | GET `/fr/profile/?x=1`, guest or signed-in | 302 `/fr/account/?x=1` | POST → 403/405, nothing changes |
| API login, no `next` | POST `auth/login/` with `Accept-Language: fr` | `{"redirect": "/fr/cases/"}` | unsafe `next` → same fallback |
| Django login fallback | GET `/accounts/cases/` with language cookie `ar` | 302 `/ar/cases/` | unknown language → fallback locale |
| Social sign-in complete, no `next` | `LOGIN_REDIRECT_URL` | redirects to `/accounts/cases/` (no `ValueError`) | — |
| Sign-out | POST `/accounts/logout/` | 302 `/` | — |
| 404 | `/en/no-such-page/` guest / signed-in | 404, home link; My cases link only when signed in; no "my calculations" | — |

</intent-contract>

## Code Map

- `mawareeth/urls.py:47-83` -- `calc_patterns`: keep every path and name, point all at `calc_views.moved`. `:85-87` `user_auth_patterns`: `profile/` → `web_views.auth_redirect, {'page': 'account'}`, name `profile`; drop `user_auth_views` import. `:31-40` add `accounts/cases/` route beside the other `accounts/` redirects.
- `calc/views.py` -- keep only `moved` (`:780-787`), signature `moved(request, *args, **kwargs)`; delete everything else (locks, mixins, create/update/delete views, `new`, `father`, `error`, `IndexView`, `DetailView`) and the unused imports.
- `calc/urls.py`, `user_auth/urls.py` -- dead (never included); delete.
- `calc/forms.py` (only `calc/views.py` imports it), `calc/templatetags/` (`get_class` filter, used only by deleted templates), `user_auth/views.py`, `user_auth/templates/user_auth/profile.html`, `user_auth/forms.py:23-34` (`UserUpdateForm`, `ProfileUpdateForm`) -- delete.
- `calc/templates/calc/` -- delete all except `moved.html`. `calc/templates/404.html` -- rewrite standalone (see `500.html`). `calc/static/` -- delete entirely (only `calc/base.html`/`detail.html` used it; the web favicon is the export's `/favicon.ico`).
- `mawareeth/middleware.py:199-233` `LegacyPageCSPMiddleware`, `mawareeth/web_headers.py:38-44` `LEGACY_CSP`, `mawareeth/settings.py:255` -- delete (remaining Django HTML loads no assets; WhiteNoise export pages keep their own CSP via `content_security_policy`). Drop the now-unused `reverse`/`NoReverseMatch` imports only if nothing else in the file uses them.
- `mawareeth/settings.py:209-211,226-232,435-436` -- remove `crispy_forms`, `crispy_bootstrap4`, `django_icons` apps and `CRISPY_*`/`DJANGO_ICONS` settings once no remaining template loads them (verify with grep). `:387-388` delete duplicate redirects; `:458-460` set `LOGIN_REDIRECT_URL = '/accounts/cases/'`, `LOGOUT_REDIRECT_URL = '/'`.
- `api/auth_views.py:30-34` -- `safe_next` fallback. `api/tests.py:4633,4700` -- expect `/<locale>/cases/`.
- `calc/tests.py` -- view-driven tests: `CalculationAccessControlTests` (`:942-1310`), `ErrorPageTests` (`:1311-1384`; `get_500` patches `calc.views.get_owned_calculation` — provoke the 500 another way, e.g. patch `calc.views.render` and request a retired route), `TemplateTagTests.test_legacy_pages_link_*` (`:1437`), `ChildMotherTests` (`:1458-1580`; posts to `calc:<kind>` — rewrite against model methods like `calc.add_*`/heir creation, or delete cases that only test view form handling), `ComputeConcurrencyTests.test_heir_delete_waits_for_compute` / `test_delete_waits_for_compute` (`:3050-3168`), `LegacyWriteLockTests` (`:3223`), `CalculationWriteViewTests` (`:3281`), `SignupContinuationTests.test_legacy_login_required_lands_on_export` (`:3657`). The existing `test_retired_results_*` tests (`:960-1006`) are the pattern for the new all-routes test.
- `mawareeth/tests.py:675` -- `headers_for("/static/calc/css/content.css")`: use a surviving static path (e.g. `/static/admin/css/base.css`). `:1198-1340` `LegacyPageCSPTests` -- delete with the middleware; keep any still-valid moved/404/500 assertions by moving them to calc tests.
- `user_auth/tests.py` -- social login tests stay; add the social-complete-without-next assertion if feasible with existing mocks.
- `web/src/app/[locale]/auth-form.test.tsx:34,108` -- mock redirect `/en/calc/` → `/en/cases/`.
- `locale/{ar,en,fr}/LC_MESSAGES/django.po` + `.mo` -- msgid cleanup (e.g. `Go to my calculations`, form/detail strings); `calc/management/commands/compile_catalog.py` recompiles.
- `_bmad-output/implementation-artifacts/deferred-work.md:283-286` -- remove the "Retire the remaining legacy Django HTML pages" entry; add one for removing the `django-crispy-forms`, `crispy-bootstrap4`, `django-icons` dependencies from `pyproject.toml`.

## Tasks & Acceptance

**Execution:**
- [ ] `mawareeth/urls.py`, `calc/views.py` -- route every `calc` name to `moved`; profile redirect; `my_cases` route; delete dead view code.
- [ ] `mawareeth/settings.py`, `api/auth_views.py` -- redirect settings, `safe_next` fallback, remove middleware/apps/settings listed above.
- [ ] `mawareeth/middleware.py`, `mawareeth/web_headers.py` -- delete `LegacyPageCSPMiddleware`, `LEGACY_CSP`.
- [ ] Delete `calc/urls.py`, `calc/forms.py`, `calc/templatetags/`, `calc/static/`, retired `calc/templates/calc/*.html`, `user_auth/urls.py`, `user_auth/views.py`, `user_auth/templates/`, `UserUpdateForm`/`ProfileUpdateForm`.
- [ ] `calc/templates/404.html` -- standalone page with home and (signed-in) My cases links.
- [ ] `calc/tests.py` -- new `RetiredLegacyRouteTests`: iterate `get_resolver().reverse_dict`/the `calc` namespace's URL patterns so every name is covered (fails if a name is added without 410); ar/en/fr × GET/POST(no CSRF, `enforce_csrf_checks=True`)/HEAD × guest/owner/other user × existing/missing id; assert 410, `calc/moved.html`, `/<lang>/cases/` link, no captured SQL mentioning `calc_calculation`, existing-vs-missing bodies equal, and the case unchanged. Profile redirect tests (guest and signed-in, ar/en/fr, query kept). 404 tests (guest/signed-in links, translated, no "my calculations"). 500 still standalone and translated. `/accounts/cases/` redirect by cookie language. Logout → `/`. Rewrite/delete legacy-view tests per the Code Map.
- [ ] `api/tests.py`, `mawareeth/tests.py`, `user_auth/tests.py`, `web/src/app/[locale]/auth-form.test.tsx` -- update per Code Map; assert `settings.LOGIN_REDIRECT_URL` starts with `/`.
- [ ] `locale/*/LC_MESSAGES/django.po`, `.mo` -- msgid cleanup and recompile.
- [ ] `_bmad-output/implementation-artifacts/deferred-work.md` -- entry changes above.

**Acceptance Criteria:**
- Given the repository after this story, when grepping tracked non-doc source for `calc:index`, `user_auth:profile`, `calc/base.html`, `LegacyPageCSPMiddleware`, `calc/vendor`, then nothing matches outside tests that assert their absence.
- Given `uv run python manage.py check` and `collectstatic --dry-run --noinput`, when run, then both succeed with no reference to `calc/static`.
- Given the `.po` files, when compared across ar/en/fr, then they hold the same msgid set and the compiled catalog tests pass.

## Spec Change Log

## Review Triage Log

### 2026-12-04 — Review pass
- verdicts: 30 findings — high 0, medium 4, low 21, false 5, maybe-false 0
- layers: one combined read-only codex call (Codex tier: deep, diff 1.3 MB), no fallback needed.
- findings:
  - `[medium]` `[defer]` blind-hunter: My cases fallback follows the active Django locale, so a language cookie beats the page's Accept-Language — pre-existing: the old fallback `resolve_url('calc:index')` reversed with the same active locale; already deferred in Story 13.7; recorded in frontmatter `deferred`.
  - `[low]` `[reject]` blind-hunter: `next=/en/calc/` is still accepted, so sign-in can land on the 410 page — the 410 page is the intended answer for an old URL and links to My cases; guarding needs a new resolve-and-filter branch for a rare stale link.
  - `[low]` `[patch]` blind-hunter: no first-time signup test with empty `next` — added a 201 test asserting `/<lang>/cases/`.
  - `[low]` `[reject]` blind-hunter: web `auth-form.test.tsx` mock returns a fixed destination — a component test of navigation; the server destination is covered by `AuthApiTests`.
  - `[low]` `[patch]` blind-hunter: route inventory derived from the list it tests — pinned the 35 retired names in `RetiredLegacyRouteTests`.
  - `[low]` `[patch]` blind-hunter: HEAD skips the SQL assertion; SQL filter only `calc_calculation` — SQL assertion now runs before the HEAD exit; the view runs no query at all, so other calc tables are moot.
  - `[low]` `[patch]` blind-hunter: POST bodies not compared for existing vs missing ids — POST bodies now compared too.
  - `[low]` `[reject]` blind-hunter: snapshot omits estate, parent links, case assignment — `moved` has no write path; the snapshot is a backstop, not the guarantee.
  - `[low]` `[reject]` blind-hunter: OPTIONS/DELETE not exercised — the story AC names GET and POST; `moved` takes any method.
  - `[low]` `[reject]` blind-hunter: no successful social-completion test — needs a full provider-callback harness; no `SOCIAL_AUTH_NEW_USER_REDIRECT_URL`/`NEW_ASSOCIATION_REDIRECT_URL` is set (checked settings), and `setting_url` resolution is tested.
  - `[low]` `[patch]` blind-hunter: `.po` `#:` references still name deleted templates (e.g. `My cases` → `calc/detail.html`) — references to deleted files removed, `calc/templates/404.html` added; `.mo` unchanged.
  - `[medium]` `[defer]` edge-case-hunter: page header vs language cookie — duplicate of the cookie finding; same deferral.
  - `[low]` `[reject]` edge-case-hunter: retired `next` lands on 410 — duplicate; same reason.
  - `[false]` `[reject]` edge-case-hunter: slashless POST gets an APPEND_SLASH 301 — route paths are unchanged from before this story, so slash handling is identical to the baseline; not caused here.
  - `[false]` `[reject]` edge-case-hunter: unsupported cookie lets the browser language pick the hop — LocaleMiddleware ignores an invalid cookie and uses Accept-Language, which is the visitor's language and a correct choice; no bad outcome.
  - `[low]` `[patch]` edge-case-hunter (deletion): cross-prefix language-switch test removed — restored with `/ar/calc/` → `/fr/calc/`.
  - `[low]` `[patch]` edge-case-hunter (deletion): stale `.po` references — duplicate; same fix.
  - `[low]` `[patch]` edge-case-hunter (claim): HEAD SQL and POST parity unchecked — duplicate; same fix.
  - `[medium]` `[defer]` verification-gap: real destination GET with fr header + ar cookie returns `/ar/cases/` — duplicate of the cookie finding.
  - `[low]` `[patch]` verification-gap: first-time signup fallback untested — duplicate; same fix.
  - `[low]` `[reject]` verification-gap: successful social completion has no destination assertion — duplicate; same reason.
  - `[low]` `[patch]` verification-gap: removing a retired URL shrinks its own matrix — duplicate; inventory pinned.
  - `[low]` `[patch]` verification-gap: HEAD queries and POST bodies — duplicate; same fix.
  - `[low]` `[patch]` verification-gap: language switch no longer checks a prefix change — duplicate; restored.
  - `[low]` `[reject]` verification-gap: profile test stops before the exported Account page — Story 13.7's build check asserts `out/{ar,en,fr}/account/index.html`; an export-boundary test is more than a direct correction.
  - `[medium]` `[defer]` verification-gap (other): cookie beats header — duplicate; deferred.
  - `[low]` `[reject]` verification-gap (other): retired `next` reaches 410 — duplicate; same reason.
  - `[false]` `[reject]` verification-gap (other): CSRF 403 page lost its CSP — the story AC removes the middleware; Django's CSRF failure page is static text with no scripts or external assets, so no exploitable gap.
  - `[false]` `[reject]` intent-alignment: run intent "epic 13" has broader readings — the run takes the next backlog story of the epic (13.1–13.7 are done); the auditor confirms the diff implements Story 13.8.
  - `[false]` `[reject]` cross-story-contract: no contract shape changed — nothing to act on.

## Design Notes

- The retired names are kept (not removed) so old links resolve to 410 and `Calculation.get_absolute_url` (`calc/models.py:1005,1013,1037`, admin "view on site") still reverses; it now lands on the moved page.
- `LegacyPageCSPMiddleware` goes per the story AC: the surviving Django HTML (moved, 404, 500) is static text with no scripts or external assets; admin was always excluded.
- `safe_next` uses the request Locale directly so a French page lands on `/fr/cases/` without a cookie-dependent hop; Django and social-auth fallbacks use `/accounts/cases/`, which picks the language from the cookie like the other `accounts/` redirects.

## Verification

**Commands:**
- `uv run python manage.py check` -- expected: no issues.
- `uv run python manage.py compile_catalog` -- expected: three catalogs compiled; `git status` shows only intended `.mo` changes.
- `uv run python manage.py test calc mawareeth user_auth api.tests.AuthApiTests api.tests.PasswordChangeApiTests api.tests.AccountApiTests --noinput --parallel 2 --exclude-tag slow` -- expected: all pass (no `--keepdb` needed unless no migration changes; none expected, so `--keepdb` is allowed).
- `cd web && npm test` -- expected: all pass.

## Auto Run Result

Status: done

**Summary:** Every legacy `calc` route name now answers Story 12.1's localized 410 moved page (any method, any user, no Calculation lookup). `/<lang>/profile/` redirects to `/<lang>/account/`. Default sign-in goes to My cases (`/accounts/cases/` for Django/social, `/<locale>/cases/` from the auth API) and sign-out to `/`. The 404 page is standalone with a signed-in My cases link. The retired views, forms, templates, template tags, `calc/static`, `LegacyPageCSPMiddleware`/`LEGACY_CSP`, the crispy/django-icons apps and settings, and their tests are gone; 44 msgids used only by deleted files were removed from ar/en/fr.

**Files changed:**
- `mawareeth/urls.py` -- all `calc` names → `moved`; profile → Account redirect; `accounts/cases/` (`my_cases`).
- `calc/views.py` -- only `moved(request, *args, **kwargs)` remains.
- `mawareeth/settings.py` -- single `LOGIN_REDIRECT_URL='/accounts/cases/'`, `LOGOUT_REDIRECT_URL='/'`; removed CSP middleware, crispy/django-icons apps and settings.
- `api/auth_views.py` -- `safe_next` falls back to `/<locale>/cases/`.
- `mawareeth/middleware.py`, `mawareeth/web_headers.py` -- `LegacyPageCSPMiddleware`, `LEGACY_CSP` deleted.
- `calc/templates/404.html` -- standalone page.
- Deleted: `calc/urls.py`, `calc/forms.py`, `calc/templatetags/`, `calc/static/`, retired `calc/templates/calc/*.html`, `user_auth/urls.py`, `user_auth/views.py`, `user_auth/templates/`; `user_auth/forms.py` lost `UserUpdateForm`/`ProfileUpdateForm`.
- `calc/tests.py` -- `RetiredLegacyRouteTests` (pinned 35-route inventory, ar/en/fr × GET/POST/HEAD × guest/owner/other × existing/missing id), `LegacyAccountRoutesTests`, rewritten 404/500 and `ChildMotherTests`; legacy-view tests deleted.
- `mawareeth/tests.py`, `api/tests.py`, `user_auth/tests.py`, `web/src/app/[locale]/auth-form.test.tsx` -- updated for the new redirects and the removed middleware.
- `locale/{ar,en,fr}/LC_MESSAGES/django.po|.mo` -- msgid cleanup and source-reference cleanup.
- `_bmad-output/implementation-artifacts/deferred-work.md` -- retirement entry removed; dependency-removal entry added.

**Review:** 30 findings (high 0, medium 4, low 21, false 5). Patched 5 low entries (route inventory pin; HEAD SQL and POST body parity; restored cross-prefix language-switch test; first-signup-without-next test; stale `.po` references). Deferred 1 medium (cookie beats page locale for the My cases fallback; pre-existing). Rejected: retired `next` landing on 410 (intended answer), web mock test, snapshot breadth, OPTIONS/DELETE, social-completion harness, export-boundary profile test, CSRF page CSP (AC removes the middleware; static page), slashless APPEND_SLASH (unchanged routes), invalid-cookie hop (correct behaviour), intent breadth and no-contract-change (descriptive). Reasons per row in the Review Triage Log.

**Follow-up review recommendation:** false — patched entries: high 0, medium 0, low 5.

**Verification:** `manage.py check` clean; `collectstatic --dry-run` clean; `compile_catalog` leaves `.mo` md5 unchanged; ar/en/fr removed the same 44 msgids (ar keeps 10 pre-existing extra msgids). `manage.py test calc mawareeth user_auth api.tests.AuthApiTests api.tests.PasswordChangeApiTests api.tests.AccountApiTests --keepdb --parallel 2 --exclude-tag slow`: 303 tests OK (1 skipped). `npm test` (web): 980/980 pass.

**Residual risks:** the language-cookie vs page-locale fallback (deferred); `django-crispy-forms`, `crispy-bootstrap4`, `django-icons` still in `pyproject.toml` (deferred-work entry); a stale saved `next` to an old calc URL lands on the 410 page after sign-in.
