---
title: 'Serve the Django legacy pages with a Content-Security-Policy and local assets'
type: 'chore'
created: '2026-12-02'
status: 'done'
baseline_commit: '77e5f19e736caa9e5ec43d1d3789e7698d8423a3'
route: 'dispatch'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The surviving Django legacy pages (calc index, detail, add/edit forms, delete confirmations, error, 404, profile) are served with no Content-Security-Policy, and `calc/templates/calc/base.html` loads Bootstrap, jQuery, Popper and Font Awesome from four third-party CDNs. Only the Next.js export gets a CSP (`mawareeth/web_headers.py`). Deferred from Story 12.1.

**Approach:** Vendor the exact pinned asset versions into `calc/static/calc/vendor/`, and verify each against the SRI hash already in `base.html` before committing it. Move the one inline script into a static file. Add a middleware that gives every Django-rendered HTML response a strict, same-origin CSP.

## Boundaries & Constraints

**Always:** Keep the exact library versions: Bootstrap 4.3.1 LTR, the rtlcss Bootstrap 4.2.1 RTL build, jQuery 3.3.1 slim, Popper 1.14.7 UMD and Font Awesome 4.7.0, with the same LTR/RTL switch. Every vendored CSS and JS file must hash to the `integrity` value in today's `base.html` before any edit to it. Font Awesome fonts come from the `font-awesome@4.7.0` npm tarball, whose integrity npm checks. The legacy CSP allows the Cloudflare analytics beacon exactly as the export CSP does (the owner decided this on 2026-11-14). `style-src` keeps `'unsafe-inline'` (the logout button's `style=` attribute and the inline `<style>` in `500.html`). `collectstatic` with `CompressedManifestStaticFilesStorage` must succeed: every `url()` and `sourceMappingURL` in a vendored file must resolve, or that comment must be stripped and the stripping recorded.

**Never:** Upgrade or swap any library. Add `'unsafe-inline'` or `'unsafe-eval'` to `script-src`. Change the export CSP or `add_web_headers` behaviour. Put a CSP on `/<lang>/admin/` (Django admin and the 12.5 Daily counts page are out of scope). Overwrite a CSP header that a response already carries. Restyle or reword any legacy page.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Legacy page | GET `/en/calc/`, `/ar/<pk>/` (RTL), a form or delete page, `/en/profile/` | 200 `text/html` with the legacy CSP; every stylesheet and script `src` is under `/static/` | N/A |
| Error pages | 404 (`404.html` extends base) and 500 (standalone `500.html`) | Both carry the legacy CSP | N/A |
| Moved page | GET `/en/<pk>/results/` | Carries the legacy CSP; page unchanged | N/A |
| Admin | GET `/en/admin/...` | No CSP added by the new middleware | N/A |
| Non-HTML | JSON API, redirects, health probes, export files from WhiteNoise | No CSP added by the new middleware (WhiteNoise export keeps its own) | N/A |
| Preset CSP | A view response that already has `Content-Security-Policy` | Left unchanged | N/A |
| Detail modal | Open the add-relative modal on a detail page | Same show/hide of estate, sex and mother groups as before, now from the static script | N/A |

</frozen-after-approval>

## Code Map

- `calc/templates/calc/base.html` -- the only CDN references (lines 14-21 CSS, 100-110 JS). Replace each with `{% static 'calc/vendor/...' %}`; drop `integrity`/`crossorigin` on local files.
- `calc/templates/calc/detail.html:326-349` -- the one inline `<script>` (jQuery `show.bs.modal` handler). Move it verbatim to `calc/static/calc/js/detail.js`, loaded in `{% block scripts %}`.
- `mawareeth/web_headers.py` -- `CSP_TEMPLATE`, `CLOUDFLARE_ANALYTICS_SCRIPT/REPORT`. Reuse these constants for a `LEGACY_CSP` string here; leave `add_web_headers` alone.
- `mawareeth/middleware.py` -- add `LegacyPageCSPMiddleware`.
- `mawareeth/settings.py:233` -- `MIDDLEWARE`; add the new middleware after `XFrameOptionsMiddleware`. `STORAGES` at ~331 uses the manifest storage when not DEBUG.
- `mawareeth/tests.py:540-630` -- existing export CSP tests; model the new tests on them.
- `calc/tests.py` -- legacy view tests; reuse its fixtures to render the pages.
- `calc/templates/500.html`, `calc/templates/calc/moved.html` -- standalone, no scripts; they need no change.
- `settings.DJANGO_ICONS` renders `fa fa-<name>`, so Font Awesome 4.7 CSS plus its fonts must be present.

## Tasks & Acceptance

**Execution:**
- [x] `calc/static/calc/vendor/` -- download the six CSS/JS files from the URLs in `base.html`, verify each sha384 against its `integrity` attribute (fail if any mismatch), and add `font-awesome/fonts/*` from `npm pack font-awesome@4.7.0`. Lay files out so Font Awesome's `../fonts/` URLs resolve. Strip any `sourceMappingURL` comment whose map is not vendored; add a `README.md` listing source URL, version, verified hash and any stripping per file.
- [x] `calc/static/calc/js/detail.js` + `calc/templates/calc/detail.html` -- move the inline handler out.
- [x] `calc/templates/calc/base.html` -- point every asset at the local copies, keeping the RTL/LTR branches.
- [x] `mawareeth/web_headers.py` -- add `LEGACY_CSP`: `default-src 'self'; script-src 'self' <cf script>; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; connect-src 'self' <cf report>; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'`.
- [x] `mawareeth/middleware.py` + `mawareeth/settings.py` -- the middleware sets `LEGACY_CSP` on responses whose `Content-Type` starts with `text/html`, that carry no CSP, and whose path is not under an admin prefix (resolve it as `/<lang>/admin/` for each language in `settings.LANGUAGES`, or via `reverse('admin:index')` under each language).
- [x] `mawareeth/tests.py` (and/or `calc/tests.py`) -- one test per I/O matrix row, plus a test that no legacy template (all `.html` under `calc/templates` and `user_auth/templates`) contains `http://` or `https://` in a `src=` or stylesheet `href=`, or an inline executable `<script>`.
- [x] `_bmad-output/implementation-artifacts/deferred-work.md` -- under the Story 12.1 CSP/CDN entry, add a resolution line naming this spec.

**Acceptance Criteria:**
- Given the vendored files, when their sha384 is recomputed from the downloaded originals, then each matches the old `integrity` value (recorded in the README).
- Given `DEBUG=False` settings, when `python manage.py collectstatic --noinput` runs into a temp `STATIC_ROOT`, then it succeeds.
- Given a legacy page rendered in a browser under the new CSP, when the navbar toggler and the detail-page modal are used, then they work and the console shows no CSP violations (manual or Playwright spot check).

## Implementation Notes

- Implemented by a Sonnet subagent. All seven CDN CSS/JS files matched their old SRI hashes. A trailing `sourceMappingURL` comment was stripped from five of them (both Bootstrap pairs and Popper); `calc/static/calc/vendor/README.md` records this. The moved page answers 410, so its test asserts 410 plus the CSP.
- The parent added `test_detail_modal_script_is_static_and_loads_after_its_libraries` so the Detail modal matrix row has an automated test.
- Browser spot check (2026-12-02): Playwright against `runserver` on a throwaway database, at `/en/1/` and `/ar/1/`. Result: CSP present, no CSP console violations, no external or failed requests, the Font Awesome font loads, the navbar toggler opens, and the Deceased and Son modals open with the right form action and field visibility.
- `DEBUG=False` collectstatic into a temp `STATIC_ROOT`: exit 0.

## Review Triage Log

Pass 1 (combined Codex call: blind-hunter, edge-case-hunter, verification-gap, cross-story-contract).

| # | Layer | Finding | Verdict | Evidence / route |
|---|-------|---------|---------|------------------|
| 1 | blind, edge, vgap | New RTL and script-order tests assume unhashed asset names | high | CI sets `DJANGO_ENV=production` (`.github/workflows/django.yml:64`), which selects manifest storage (`settings.py:331`); the URLs are hashed, so `assertIn` fails and `next()` raises StopIteration. Patch: compare against `static()` URLs. |
| 2 | blind, edge, vgap | View-returned redirects (text/html) get the CSP | low | `HttpResponseRedirect` defaults to text/html; the matrix says redirects get none. Patch: skip 3xx, and assert on the `/en/new/` redirect test. |
| 3 | vgap | The CSRF 403 HTML error has no CSP assertion | low | `calc/tests.py:1228` asserts only the status. Patch: add the header assertion. |
| 4 | blind, edge | The template guard regex misses single quotes, spaces around `=` and `application/javascript` | low | True of the regex; direct correction. Patch. |
| 5 | blind, edge, vgap | The HTML 400 from host validation bypasses the middleware (CommonMiddleware runs first) | low | Real; the body is Django's static "Bad Request (400)" text with no scripts. Moving the middleware above CommonMiddleware/WhiteNoise changes untested interplay with the export. Rejected (low, unlikely, fix not a direct correction). |
| 6 | edge | `detail.js` keeps the old action if the modal opens programmatically | false | The handler moved verbatim; nothing opens `#add` without a trigger (`detail.html` triggers all carry `data-url`). |
| 7 | blind, vgap | The modal behaviour is checked by source text only, not in a browser | low | The spec AC allows a manual or Playwright spot check; that ran on 2026-12-02 (see Implementation Notes): Deceased and Son modals with the right action and fields, no CSP violations. Rejected: an automated legacy-page browser harness is new surface. |
| 8 | blind | Asset URLs could 404 while the tests pass | low | `DEBUG=False` collectstatic exited 0; the browser check had no failed requests and the FontAwesome font loaded. Rejected. |
| 9 | contract | No contract shape changed | false | No JSON or contract change in the diff. |

Patches 1–4 applied. Codex failed to start (Windows sandbox setup error) and Gemini has no auth configured, so the fallback went to Hermes. Hermes wrote the middleware guard as `200 <= status < 300`, which would have dropped the CSP from 403/404/500 pages; the parent corrected it to skip only 3xx. After the patches, `LegacyPageCSPTests` and `CalculationAccessControlTests` pass (46 tests), both with DEBUG settings and with `DJANGO_DEBUG=False` plus manifest storage after collectstatic.

## Verification

**Commands:**
- `.venv/Scripts/python manage.py test mawareeth calc user_auth` -- expected: all pass
- `.venv/Scripts/python manage.py test` -- expected: no new failures
- `DEBUG=False` collectstatic into a temp dir -- expected: exit 0

**Manual checks (if no CLI):**
- `git grep -nE "cdn\.|stackpath|code\.jquery|cdnjs" -- calc user_auth` returns nothing.
