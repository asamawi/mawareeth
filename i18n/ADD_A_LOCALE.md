# Add a Locale

The registry (`i18n/locales.json`) is the only list of Locales. Django `LANGUAGES`, the Next.js locales and direction, PDF fonts, the switcher, hreflang, the sitemap and Open Graph locales all derive from its `published` entries. Do these in order.

1. **Registry entry.** Add every field to `i18n/locales.json`: `code`, `direction`, `babel_locale`, `numbering_system`, `own_name` (in its own script), `pdf_font_stack`, `default_currency`. Set `published: false` and `review: "pending"`.
2. **Term catalog.** Add `i18n/terms/<code>.json`: every key `requiredKeys` names (including `notice.locale_beta`, `notice.civil_law`, `basis.beta` and every `preset.<id>.notice`), each `review: "pending"`. While unpublished, the generator, the glyph check and the typecheck ignore the Locale.
3. **Server text.** Add `locale/<code>/LC_MESSAGES/django.po`, then run `uv run python manage.py compilemessages`. Check the email and PDF templates.
4. **Publish in one change.** Together: set `published: true`; add the `<code>` trees to `web/src/i18n/messages.ts` and `web/src/i18n/public-pages.ts` (no key missing or empty); add the Locale and its page links to `web/public/llms.txt` (`seo.test.ts` checks every published URL appears there); run `cd web && npm run i18n:write`. The generated types need the Locale published first, so these go in the same change.
5. **Check.** In `web/`, run `npm run i18n` (every failure names the file, the Locale and the key or field). From the repo root, run `uv run python -m i18n.glyphs` (it checks published Locales only, so it means something only now), then the web tests (in `web/`) and the Django tests (root). Fix and rerun until all pass. If a gate fails and you cannot fix it, set `published` back to `false`, remove the Locale's web trees and `llms.txt` links (or keep them out of the change), and rerun `npm run i18n:write`.
6. **Beta label.** While `review` is `pending`, the Locale Beta pill and note show on Full results, the footer, the Share preview, the summary sheet and the start of the PDF, and cannot be hidden. Only a native review sets `review: "reviewed"`; never do it as part of adding a Locale.

The test-only fixture registry (`web/src/i18n/fixtures/`) proves the pipeline with a Latin and an RTL Locale. Never copy fixture Locales into `i18n/locales.json`.
