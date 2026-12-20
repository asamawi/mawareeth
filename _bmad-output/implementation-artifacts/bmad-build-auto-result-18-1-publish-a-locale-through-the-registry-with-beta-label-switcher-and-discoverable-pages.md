---
status: blocked
---

# BMad Build Auto Result

Story: 18.1 Publish a Locale through the registry with Beta label, switcher and discoverable pages
(invocation: `epic 18`, resolved to the first backlog story of Epic 18)

Status: blocked
Blocking condition: intent gap: which Locales show the Locale Beta label

## Unanswered questions

1. **Does the Locale Beta label appear for Arabic, English and French?**
   - Story 18.1 AC2 says a published Locale whose registry review state is unreviewed shows badge-beta and the note "This translation has not yet been reviewed by a native speaker" on Full results, the footer, the Share preview, the summary sheet and the draft PDF. The label goes away only when the registry state becomes reviewed.
   - `i18n/locales.json` has exactly two Locale review states, `reviewed` and `pending`. ar, en and fr are all `pending`. `presentation/notices.py:19` already maps `pending` to `locale_beta` (the notice is turned off today: it is not in `ENABLED_NOTICES`).
   - The PRD frames the label as one for new Locales: FR-29 is headed "Beta label on new Locales", and prd.md:391 says "Each new Locale carries a Beta label until a native speaker reviews it".
   - `deferred-work.md:338` (Story 8.5) leaves the ar/en/fr Locale review state `pending` "until Epic 12/18 decides how a Locale becomes reviewed". No later decision was found.
   - The readings lead to different visible results:
     - (a) Show the Beta label on ar, en and fr as well. This changes every Arabic, English and French results page, footer and PDF.
     - (b) Mark ar, en and fr `reviewed` in the registry. This records a review the deferred-work list says has not happened.
     - (c) Add a third Locale state, for example `unreviewed` for new Locales next to `pending`. The epic context advises against a second state.
   - Recommendation: (b) is the smallest change and matches FR-29's "new Locales", but it needs the owner's explicit decision because it states a review fact.

2. **(Secondary, a default is proposed)** Should the test-only Latin-LTR and RTL fixture Locales (AC5) sit in the real `i18n/locales.json` as unpublished entries with their own term catalogs? Or should they live in a separate registry that only the tests use? AC5 says "in the registry". Without an owner preference, the plan would use a separate test-only registry, so the production registry and `i18n/terms/` never hold fake Locales.

## Evidence gathered (for the next planning pass)

- Already in place: the registry, the field validator and named errors (`web/src/i18n/validate.ts:96` `validateRegistry`), the generator (`web/scripts/i18n.mjs` → `web/src/i18n/catalog.generated.ts`), Django `LANGUAGES` (`i18n/__init__.py` `django_languages`), the sitemap and alternates (`web/src/app/sitemap.ts`, `web/src/seo/site.ts`), the glyph check (`i18n/glyphs.py`), and a `locale_beta` notice code wired through `engine/contracts/presented.py:369`, `web/src/contracts/presented.ts:335`, `web/src/interview/notices.ts` and `web/src/app/[locale]/interview/share-preview.tsx:427`. There is no `notice.locale_beta` catalog text yet.
- Epic context compiled: `_bmad-output/implementation-artifacts/epic-18-context.md`.
- The story touches the registry, validator, Django, Next.js nav/SEO, the presentation notices and the PDF. Expect the spec to be `oversized`.
