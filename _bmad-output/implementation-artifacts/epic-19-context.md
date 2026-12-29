# Epic 19 Context: German, Spanish, Italian and Chinese

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Let users run the whole product (Interview, results, proof, PDF, account pages, emails, public pages) in German, Spanish, Italian and Simplified Chinese. All four ship through the registry-driven Locale pipeline built in Epic 18, with the owner-confirmed fiqh terms, the Arabic term beside every relationship name, a non-hideable Beta label and findable localized public pages.

## Stories

- Story 19.1: Publish Mawareeth in German
- Story 19.2: Publish Mawareeth in Spanish
- Story 19.3: Publish Mawareeth in Italian
- Story 19.4: Publish Mawareeth in Simplified Chinese

## Requirements & Constraints

- **Fiqh terms are settled.** The owner confirmed the terms of all four languages on 2026-12-29: the "Proposed" column (not "Alternative") of both tables in `bmad-build-auto-result-19-1..4-*.md` in this folder. Use them identically on screen, proof, email and PDF. Do not ask again. Publish each with review state `pending` (the epics' word "unreviewed" means the same). No story marks a Locale or term reviewed.
- Owner decisions: German, Spanish and Italian use formal address (Sie, usted, Lei). Spanish is one neutral `es` Locale. Chinese is Simplified only, and the Arabic term beside a Chinese relationship name sits in full-width parentheses （…）.
- Registry values: all four are LTR with `latn` digits. de "Deutsch" EUR, es "Español" EUR, it "Italiano" EUR with Latin PDF font stacks; zh "简体中文" CNY with Babel locale `zh`, a Han-capable font stack, and `zh-Hans` as page `lang` and hreflang.
- The default currency applies only to a Case whose currency is not explicit. A user-chosen currency is kept.
- Numbers, amounts, percentages and Gregorian dates follow Babel conventions through the shared server presentation, identical on screen and PDF. Spanish's lack of grouping in four-digit numbers is accepted.
- Every UI, email, PDF label, public page and server message key and term entry has a non-empty AI-drafted value with matching named placeholders. CI fails on a gap, naming Locale and key. A string missing at runtime falls back to English marked lang="en".
- Civil-law notice shows under a School Basis, not under a Country law. Notices for every registered preset are translated; supplying copy activates no preset.
- Publication needs the validator and the PDF glyph check to pass. A failing Locale stays unpublished without blocking the others. Glyph fixtures: de umlauts and ß; es accents, ñ, inverted punctuation; it accented vowels; zh common and less-common Han characters used by the catalog; all with Arabic terms, fractions and amounts.
- Beta pill and note (meaning: "This translation has not yet been reviewed by a native speaker") show on Full results, footer, Share preview, summary sheet and near the start of the PDF, never hideable.
- Public pages per Locale: localized title, meta description and Open Graph text, hreflang for every published Locale plus x-default, self canonical, sitemap entries with alternates. The switcher lists each in its own script, with its own lang, 44px target.
- Never-use words: German obligatory bequest is not *Pflichtteil* (explanations say it is a fiqh rule, not the Pflichtteil) and half-siblings are not *Stief-*; Spanish not *legítima* or *hermanastro*; Italian not *legittima* or *fratellastro*, and *nipote* never alone; Chinese not 必留份.
- Accessibility follows the Epic 18 bar: WCAG 2.1 AA (axe plus keyboard) and an automated Interview-to-PDF browser journey per Locale.

## Technical Decisions

- `i18n/ADD_A_LOCALE.md` is the procedure; follow it in order and reuse the pipeline rather than rebuild it. In Epic 18 adding a Locale was close to pure data (no new gate code or per-language code).
- The registry `i18n/locales.json` is the only place a Locale is configured.
- Chinese is the one non-routine case. Check how the code `zh` maps to the `zh-Hans` tag (no registry field for a separate tag was seen), so consumers stay registry-driven. The Docker image and Django CI install only `fonts-noto-core`, so a CJK font package is needed in both. The web app loads no web font (system font stacks), with `font-synthesis` off. Keep default CJK line breaking; Arabic terms, names and amounts must not overflow cards, badges or buttons at narrow widths.
- Markup: Arabic terms in bdi lang="ar" dir="rtl", names in bdi dir="auto", fractions dir="ltr", amounts isolated.
- The web text is split per Locale (Epic 18 retro item 102, done 2026-12-29): each Locale has its own files under `web/src/i18n/locales/`, and the export check fails when a page carries another Locale's text.
- Long relationship labels once squeezed the PDF shares table. Check the widest table (bequest beneficiary plus a long relationship such as son_of_paternal_uncle) in real PDF output.

## UX & Interaction Patterns

- German, Spanish and Italian labels run long (for example "Sohn des väterlichen Halbbruders des Vaters"). Cards, badges and buttons must grow, not clip, including at 200% text-only zoom.

## Cross-Story Dependencies

- All four depend on Epic 18's pipeline (registry, validator, glyph check, Beta label, switcher, SEO) and are otherwise independent. They edit the same shared files (registry, the generated indexes, the generated catalog, `llms.txt`, `public_api/openapi.json`), so run them one after another.
- Each translation review first checks meaning errors already patched in earlier Locales: "mother or grandmother" must cover both grandmothers; *radd* must not become a look-alike everyday word; step-siblings are never used for half-siblings.
