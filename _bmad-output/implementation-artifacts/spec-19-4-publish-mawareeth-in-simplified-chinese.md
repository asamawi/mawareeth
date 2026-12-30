---
title: 'Publish Mawareeth in Simplified Chinese'
type: 'feature'
created: '2026-12-29'
status: 'done'
baseline_revision: '2aca8afb6f392b374099490d885cac76d45fe797'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-19-context.md'
  - '{project-root}/i18n/ADD_A_LOCALE.md'
  - '{project-root}/_bmad-output/implementation-artifacts/bmad-build-auto-result-19-4-publish-mawareeth-in-simplified-chinese.md'
warnings: ['oversized']
deferred:
  - summary: >-
      Native Simplified Chinese review of all AI-drafted text.
    evidence: |-
      i18n/terms/zh.json, web/src/i18n/locales/zh.*, locale/zh/, locale/zh_Hans/; review is pending in the registry and on every term.
  - summary: >-
      The privacy page of every Locale says a Saved case cannot be deleted and leaves out the language cookie.
    evidence: |-
      web/src/i18n/locales/en.public.ts lines 306 and 338, against cases-view.tsx (delete button) and web/src/i18n/remember.ts (django_language).
  - summary: >-
      Sign-up, account and password-reset answers follow an old language cookie before the page's language.
    evidence: |-
      api/auth_views.py AuthView does not use AskedLanguageMixin of api/views.py; the same in every Locale.
  - summary: >-
      The legacy set-language endpoint stores a language variant as sent.
    evidence: |-
      mawareeth/urls.py i18n/setlang/ uses Django's view; de-AT or zh-Hans is stored as is.
  - summary: >-
      The widest-table PDF test searches the whole text, so a wrapped header could be missed.
    evidence: |-
      reports/tests.py; a check by position (pdftotext -bbox) would settle it.
---

<intent-contract>

## Intent

**Problem:** A Simplified Chinese-reading family member cannot use Mawareeth in Simplified Chinese: there is no `zh` registry entry, term catalog, web text or server text.

**Approach:** Follow `i18n/ADD_A_LOCALE.md` to add and publish `zh` with the Beta label in one change, and prove it with server, PDF and browser tests.

## Boundaries & Constraints

**Always:**
- The owner confirmed the **Proposed** column of both term tables on 2026-12-29 (the result file in `context`). Use those terms word for word on screen, in proofs, emails, server messages and the PDF; in running text they may be inflected, never shortened or replaced.
- Registry entry after `it`: `code: "zh"`, `direction: "ltr"`, `babel_locale: "zh"`, `numbering_system: "latn"`, `own_name: "简体中文"`, `pdf_font_stack: ["Noto Sans CJK SC", "Noto Sans", "Noto Naskh Arabic"]`, `default_currency: "CNY"`, `published: true`, `review: "pending"`, `language_tag: "zh-Hans"`, `term_parentheses: ["（", "）"]`.
- Formal address (您). Every term has `review: "pending"`. Placeholders match `en`.
- Forbidden in any `zh` text: 必留份 as the name of the Obligatory bequest (a sentence that says it is NOT the 必留份 is allowed), 继兄弟, 继姐妹, and any Traditional-only character.
- The drafted text was prepared before the story (`terms.json`, `django.po`, and `<code>.messages.ts` and `<code>.public.ts`, already in the layout of `web/src/i18n/locales/`). Move it in as is; correct a string only where it breaks a rule here or its English meaning.
- "Mother or grandmother" in `proof.rule.grandfather_malikiyya` and `refusal.malikiyya_disputed` covers both grandmothers.
- Two optional registry fields, used by `zh` only, so nothing outside the registry names Chinese:
  - `language_tag` (default: the code). `zh` sets `zh-Hans`. It is what every reader-facing language mark uses: page `lang` (web pages, error pages, 404/500 pages, PDF), `hreflang`, the sitemap, the switcher's `lang`, and the `lang` of a translated term in a presented result. URLs, `Accept-Language`, cookies and catalog lookups keep the code `zh`.
  - `term_parentheses` (default: `["(", ")"]`). `zh` sets `["（", "）"]`. They surround the Arabic term beside a relationship name, on screen and in the PDF. Full-width parentheses sit outside the Arabic `bdi` so they are not mirrored. The markup of every other Locale stays as it is.
- The validator checks both fields when present.
- Django ships its own Chinese messages as `zh_Hans`, not `zh`. Its built-in messages that users see (password rules, field errors) must be served in Chinese under `zh`, not English.
- `Accept-Language: zh-CN`, `zh-Hans` and `zh` all resolve to `zh`.
- Web body font for Chinese: a Han-capable system stack that starts with "Noto Sans SC", "Noto Sans CJK SC", "PingFang SC", "Microsoft YaHei", with `font-synthesis: none`. No web font. Default CJK line breaking; no `word-break` override.
- The Docker image and `.github/workflows/django.yml` install `fonts-noto-cjk`, which provides the family "Noto Sans CJK SC".

**Never:**
- Do not change the text of any other Locale, mark anything `reviewed`, or write `i18n/copy-review.json`.
- Do not add a Country preset or a web font. Do not put Arabic script in the `zh` files.
- Do not weaken a test or a translation to make a check pass.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Switch Locale | The user picks 简体中文 in the nav | `/zh/...` with `<html lang="zh-Hans" dir="ltr">`; the item has `lang="zh-Hans"` and is at least 44px high | — |
| Relationship label | A Case with a son | "儿子（ابن）", the Arabic in `bdi lang="ar" dir="rtl"` | — |
| Schools agree | Wife, son, daughter; Compare basis | "四个逊尼派教法学派结果相同", the civil-law notice, the Beta pill and note, no "calculated under" line | — |
| Country law | A Country basis | The Country notice in Simplified Chinese, no civil-law notice | — |
| Draft PDF | The same family with an amount | `lang="zh-Hans"`; Beta note before the result table; term plus Arabic per row; `¥1,234,567.50`; dates like `2026年12月29日` | — |
| Currency | A new Case with no explicit currency; then one the user chose | CNY; the chosen currency is kept | — |
| Special characters | common and rarer Han characters the catalog uses, such as 遗 赠 嘱 裔 斐 仪, in the web page and the PDF | Unchanged; every one is in the font stack | Glyph check names the character |
| Missing key | A `zh` key missing or empty | `npm run i18n` names the file, `zh` and the key | exit 1 |
| Long labels | Full results at 200% root font size, and at 320px width | The section grows; no card, badge or button clips | — |
| Widest PDF table | Bequest beneficiary note plus the longest relationship label | Amounts, fractions and headers do not wrap | — |

</intent-contract>

## Code Map

The German change (`git show cee18858`) is the closest template, with its reviewed tests and the shared journey; the Turkish one (`git show 1976f419`) is older; the web text files have since been split per Locale (`web/src/i18n/locales/<code>.*`, see `i18n/ADD_A_LOCALE.md`).

- `i18n/locales.json`, `i18n/__init__.py`, `i18n/tests.py` -- the registry, its reader and its tests.
- `locale/tr/LC_MESSAGES/` -- shape of the server text. Compile the `.mo` with Babel or `manage.py compile_catalog`; GNU gettext is not installed.
- `web/src/i18n/locale-distinct.test.ts` -- owner-table and forbidden-word tests; `web/src/api/case.test.ts` (~:220) -- strings that may be the same in two Locales.
- `api/tests.py`, `api/test_estate_currency.py`, `api/contracts/preview-presented-fixtures.tr.json` -- presented fixture, drift test and default currency.
- `reports/tests.py` -- `TurkishReportTests`, plus the widest-table test from Epic 18 retro item 95.
- `web/e2e/turkish-journey.spec.ts`, `web/e2e/{family.ts,accessibility,results,cases,interview}.spec.ts` and `web/src/{seo/seo.test.ts,app/[locale]/landing.test.tsx,app/[locale]/account/account-form.test.tsx}` -- journeys and lists of published Locales.
- `public_api/openapi.json` -- generated by `uv run python manage.py public_api_openapi`.
- `web/src/app/[locale]/layout.tsx`, `global-error.tsx`, `[locale]/error.tsx`, `web/src/i18n/switcher.ts`, `web/src/seo/site.ts`, `presentation/present.py:199`, `reports/report.py:160`, `reports/templates/reports/draft.html:2`, `calc/templates/{404,500}.html`, `calc/templates/calc/moved.html` -- where a language mark is written today from the code.
- `web/src/app/[locale]/interview/relationship-text.tsx:12`, `reports/templates/reports/draft.html:35` -- the parentheses.
- `web/scripts/check-export.mjs` -- checks `<html lang>` of the export.
- `Dockerfile:104`, `.github/workflows/django.yml:113` -- font packages.
- `public_api/refusal_texts.py` -- needs the Locale's two refusal sentences, copied from the web text; without them the public API answers 503 for that Locale. (Learned in 19.1.)
- Published-Locale lists in tests: 19.1 switched the "unsupported language" example to `nl` and made the all-Locale loops in `presets/` and `presentation/tests/test_bequest_presentation.py` read `i18n.published_codes()`; check by search that nothing else lists the codes by hand.
- `mawareeth/tests.py` (`WebRootRedirectTests`) -- add this Locale's regional browser header and language cookie; `support/tests.py` -- the topics in this Locale.
- `web/src/api/case.test.ts` -- an exact, path-specific allowance for `heirNumbered` only.
- `i18n/glyphs.py` -- `裔` occurs in no Chinese catalog text, so the glyph check must sample it explicitly.
- Tests and checks that take the `lang` value or the hreflang key from the Locale code, and must use the registry's language tag instead (paths, cookies and request headers keep `zh`): `web/e2e/interview.spec.ts`, `web/e2e/landing.spec.ts`, `web/src/app/global-error.test.tsx`, `web/src/app/[locale]/auth-form.test.tsx`, `web/src/app/[locale]/landing.test.tsx`, `web/src/seo/seo.test.ts`, `web/scripts/check-export.mjs`.
- `web/e2e/locale-journey.ts` -- its options for the font family and the parentheses must carry the Han stack with `font-synthesis: none` and `（…）` outside the Arabic `bdi`. As left by 19.1 the helper accepts brackets inside or beside the `bdi` (the ASCII ones are inside it today); for `zh` it must require them outside.
- Also learned in 19.2: use a browser header with the region alone in the redirect test; the 24-hours check in `landing.test.tsx` and `LONG_DATES` in `country-facts.test.tsx` are typed per Locale and need an `zh` entry; report tests compare the term's `lang` and `dir` too; `Relation` in the `.po` is the arithmetic relation of two deaths, not kinship; `results.spec.ts` serves the Locale's own fixture to its axe loop when the file exists.
- `web/src/api/case.ts` (`pageLanguage`) and `web/src/interview/autosave.ts` take the request's Locale from `document.documentElement.lang`. With `<html lang="zh-Hans">` they would send `zh-Hans`; requests must keep `zh`. Convert the tag to the Locale code through the registry data in one shared helper, without loading any Locale's text, and test case reads, writes and autosave with the document language `zh-Hans`.
- `i18n/tests.py` (`AssembledTextTests`) -- add the Chinese default case name and password-reset sentence: the server joins them from several `.po` entries, so read the joined result (spaces round the username come from the template).
- The machine is slow under load: `check-export` compares the footer version through `git` with a 5-second limit. If it reports `v3.0.0-dev` for every page, run it again when nothing else runs; do not change the check.

## Tasks & Acceptance

**Execution:**
- `i18n/terms/zh.json`, `locale/zh/LC_MESSAGES/django.po` + `.mo`, the `zh` web text files, `i18n/locales.json`, `web/public/llms.txt` -- the Locale; then `npm run i18n:write` and the OpenAPI export.
- the files of the Code Map that write a language mark, parentheses or fonts -- read them from the registry; test both optional fields with and without a value.
- Django's own Chinese messages under `zh` -- make them load; test one password-rule message.
- `api/contracts/preview-presented-fixtures.zh.json`, `api/tests.py`, `api/test_estate_currency.py` -- fixture, drift test, presentation test, CNY default and a kept user choice.
- `reports/tests.py` -- `ChineseReportTests`, including the special characters, the Country-law case and the widest table.
- `i18n/tests.py`, `web/src/i18n/locale-distinct.test.ts`, `web/src/api/case.test.ts` and the published-Locale lists -- include `zh`; owner-table equality, forbidden words, both grandmothers.
- `web/e2e/chinese-journey.spec.ts` (new) -- calls the shared journey in `web/e2e/locale-journey.ts` for `zh`.
- `web/e2e/accessibility.spec.ts`, `results.spec.ts`, `cases.spec.ts`, `interview.spec.ts`, `family.ts` -- include `zh` in the published-Locale loops. Fix real violations; never exclude a rule.
- `_bmad-output/implementation-artifacts/deferred-work.md` -- a Story 19.4 section: native review of all AI-drafted Simplified Chinese.

**Acceptance Criteria:**
- Given `zh` published, when `npm run i18n` runs, then it prints `i18n ok` including `zh`.
- Given any public page, then hreflang, the sitemap, `llms.txt` and the switcher include `zh-Hans` / 简体中文, with a localized title, description and Open Graph text.
- Given Simplified Chinese, when axe runs on the Interview, tree, Share preview, Full results and account pages, then there is no serious or critical violation.
- Given the Simplified Chinese text, when the distinctness tests run, then every relationship term equals the owner table and no forbidden word appears.

## Spec Change Log

## Review Triage Log

### 2026-12-30 — Review pass

- layers: all five in one combined read-only codex call (tier deep, diff 231 kB; the generated terms, `.mo` and JSON fixture left out of the diff).
- findings:
  - `[medium]` `[patch]` Django's Chinese username error allows only English letters and leaves out "+" (intent) — corrected in `locale/zh_Hans`, which now ranks ahead of Django's own text.
  - `[low]` `[patch]` Django's wrong-password error uses the informal 你 (intent) — corrected the same way.
  - `[medium]` `[patch]` the test of compiled catalogs skipped plural entries (verification-gap) — compares them.
  - `[medium]` `[patch]` no test held the language tag in a public API school comparison, the moved page or the page error (verification-gap) — tests added.
  - `[low]` `[patch]` no test held the language cookie, the JSON-LD language or the name of a blocked relative's button (verification-gap) — tests added.
  - `[medium]` `[patch]` the Simplified-only check let 後 and 於 through and did not read `locale/zh_Hans` (blind, verification-gap) — both closed.
  - `[low]` `[patch]` the registry accepted a malformed language tag and two Locales with one tag (edge-case) — both refused.
  - `[medium]` `[defer]` the privacy page denies deletion and omits the language cookie (blind) — the same in every Locale; legal text is the owner's.
  - `[medium]` `[defer]` account answers follow an old language cookie (intent) — older than this story, in every Locale.
  - `[medium]` `[defer]` the legacy set-language endpoint stores a variant (cross-story) — older than this story; the site's own switcher does not use it.
  - `[medium]` `[defer]` the PDF header test is loose (verification-gap) — a rendered page was looked at and is right.
  - `[low]` `[reject]` a plural entry with a missing form (edge-case) — no catalog has one.
  - `[low]` `[reject]` the Django admin is marked `zh` (cross-story) — a staff screen of Django's own, and a valid tag.


## Verification

The implementer runs the first two groups, the build, the new journey spec and only the Django test classes that were edited; the full Playwright and Django commands run at verification. The first two groups may run side by side. Run Playwright and Django one after the other, two workers each: this machine is short of memory, and more is slower. Never start two Django runs at once.

**Commands:**
- `cd web && npm run i18n && npm run typecheck && npm run lint` -- expected: `i18n ok` including `zh`; 0 errors
- `cd web && npm test` -- expected: all pass
- `uv run python manage.py test i18n presentation reports api public_api mawareeth support presets --noinput --keepdb --exclude-tag slow` -- expected: OK (leave out `api.test_capacity` and `api.test_preview_performance` if they fail only on timing, and say so)
- `cd web && WHATSAPP_NUMBER=+15555550100 npm run build && node scripts/check-export.mjs`, then `npx playwright test chinese-journey turkish-journey accessibility results.spec cases.spec interview.spec --project=chromium --workers=2` -- expected: all pass
- `uv run python -m i18n.glyphs` -- expected: exit 0 in CI; locally it may report fonts that are not installed

## Auto Run Result

Status: done

**Summary.** Simplified Chinese (`zh`) is published with the Beta label: web, server text, emails, PDF labels, public API and SEO files. The owner-confirmed terms are used throughout. Pages are marked `zh-Hans`; URLs, cookies and requests use `zh`.

**Files changed.**
- `i18n/locales.json`, `i18n/terms/zh.json`, `locale/zh/`, `web/src/i18n/locales/zh.*` and the generated indexes, `web/public/llms.txt`, `public_api/openapi.json`, `public_api/refusal_texts.py`, `i18n/glyphs.py` -- the Locale.
- `i18n/__init__.py`, `web/src/i18n/locale.ts`, `web/src/i18n/validate.ts` and their users -- the optional registry fields `language_tag` and `term_parentheses`.
- `mawareeth/django_messages.py`, `mawareeth/apps.py`, `locale/zh_Hans/` -- Django's own messages under `zh`, with three corrected or added.
- `Dockerfile`, `.github/workflows/django.yml` -- `fonts-noto-cjk`.
- `api/contracts/preview-presented-fixtures.zh.json`, `web/e2e/chinese-journey.spec.ts` and tests across the apps.

**Verification.** `npm run i18n`, typecheck, lint, 1285 unit tests, build and `check-export` pass on the final code. Before the review fixes, 894 Chromium tests passed and 2211 Django tests were OK (28 skipped). After them: 86 journey and stale-deploy tests passed on the rebuilt export; 944 Django tests of the edited apps were OK (1 skipped). The implementer ran the PDF tests and `python -m i18n.glyphs` in a Linux container before the review fixes: 34 report tests passed, real Chinese rendering included, and the glyph check exited 0.

**Not proven locally.** The production Docker image was not built.

**Open.** The deferred entries above.
