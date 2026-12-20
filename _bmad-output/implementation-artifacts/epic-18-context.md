# Epic 18 Context: Use Mawareeth in Urdu, Hindi, Turkish, Indonesian and Malay

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Let users run the whole product (Interview, results, proof, PDF, account pages, emails, public pages) in five new Locales: Urdu (right-to-left), Hindi, Turkish, Indonesian and Malay. Each ships through one repeatable registry-driven pipeline, carries a non-hideable Beta label until a native speaker reviews it, shows the agreed Arabic fiqh term beside every relationship name, and has findable localized public pages. Indonesia, Malaysia and Turkey get a Locale, not a Country preset.

## Stories

- Story 18.1: Publish a Locale through the registry with Beta label, switcher and discoverable pages
- Story 18.2: Use Mawareeth in Urdu, right-to-left
- Story 18.3: Use Mawareeth in Hindi
- Story 18.4: Use Mawareeth in Indonesian and Malay
- Story 18.5: Use Mawareeth in Turkish

## Requirements & Constraints

- Publishing is gated: a Locale cannot be published unless the validator, PDF glyph check, complete registry fields (code, direction, Babel locale, numbering system, own-script name, font stack, default currency) and the civil-law and Country notices all pass. The failure names the Locale and the key or field. A Locale failing a gate stays unpublished without blocking the others. Unpublished Locales are absent from the switcher, hreflang, sitemap and URL space.
- No story in this epic marks a Locale reviewed. All new Locales are published with an unreviewed state and every catalog entry's review field stays unreviewed.
- All UI strings, emails, PDF labels, server messages and term entries are AI-drafted. No key may be missing or empty in the web messages, the .po files or the term catalog. A string missing at runtime falls back to English marked lang="en", never blank, and CI blocks the release that caused it.
- Beta label: a pill (in the Locale's own wording, AI-drafted) plus the text "This translation has not yet been reviewed by a native speaker" in that Locale. It appears on Full results, footer, Share preview, summary sheet and draft PDF (as real text near the start of the PDF). It is never user-hideable.
- One agreed fiqh term per concept (relationship names, Obligatory bequest, radd, School names) used identically on screen, proof, email and PDF. Terms are AI-proposed and owner-confirmed before publication. Relationship names read "{translated term} ({Arabic term})".
- Numbers, currency and dates use the same conventions on screen and PDF, taken from the registry. Owner decisions already made: Urdu and Hindi use Latin digits (CLDR defaults); Urdu uses a Naskh face (no Nastaliq) with a body-ur line-height token of 1.7. Hindi line height is checked for stacked marks (1.6 or more), and cards must grow, not clip, at 200% text-only zoom. Turkish needs a Latin font covering ğ ş ı İ ö ü ç and locale-aware casing for dotted and dotless i. Fonts are embedded in the PDF with full shaping and font-synthesis off.
- Registry defaults: ur (name اردو, RTL, PKR), hi (हिन्दी, Devanagari font stack, INR), tr (Türkçe, TRY), id (Bahasa Indonesia, IDR) and ms (Bahasa Melayu, MYR) as separate entries with separate catalogs, not copies of each other.
- Accessibility: no WCAG 2.1 AA violations (axe plus keyboard) in each new Locale. For Urdu this covers Interview, tree, Full results and account pages in RTL. Each Locale needs an automated Interview-to-PDF browser journey before publishing.
- Public pages per published Locale need localized title, meta description and Open Graph text, hreflang for every published Locale plus x-default, a self canonical URL, and one sitemap entry per page per Locale with alternates.
- Urdu all-four-Schools agreement line "Same result in all four Sunni schools" shows with no "Calculated under..." line, and the civil-law estate notice appears.

## Technical Decisions

- The Locale registry (`i18n/locales.json`) is the single source. Django LANGUAGES, Next.js locales and direction, PDF configuration, hreflang and the sitemap all derive from it, with no second list. The RTL list lives only in the registry (ar and ur) and `directionOf` reads it.
- Term catalogs live at `i18n/terms/<locale>.json` in the existing catalog contract shape. A Node validator/generator checks the registry, catalogs, `messages.ts`, public-pages and .po files, and generates a typed Next.js module. A Python glyph check gates publication.
- Markup rules: Arabic terms in bdi lang="ar" dir="rtl"; names in bdi dir="auto"; fractions dir="ltr"; amounts isolated.
- The switcher lists each published Locale once in its own script, each item with its own lang and dir, 44px high, current one semibold with aria-current and not a link.
- Story 18.1 also proves the pipeline with test-only Latin LTR and RTL fixture Locales (not published). It writes one short maintainer checklist for adding a Locale (registry entry, term catalog, messages.ts, .po, email and PDF templates, review state), reused by Epic 19.
- Existing repo state to build on: the registry already holds ar, en and fr with default_currency and a `review` field whose value is `pending` (the spec says "unreviewed", so reconcile the naming rather than add a second state). The glyph check, the validator and Story 16.2's server-side registry-driven number and date formatting already exist.

## UX & Interaction Patterns

- Switching to Urdu flips the page to RTL with logical-property mirroring.
- Cards at 200% text-only zoom grow rather than clip. Urdu card text is at least 0.9rem.
- The Beta pill and note sit beside results, footer, Share preview and the PDF start, and cannot be dismissed.

## Cross-Story Dependencies

- Story 18.1 must land first. Stories 18.2 to 18.5 each depend on its pipeline, registry handling and checklist, and are otherwise independent. id and ms share one story but never block each other.
- Depends on Story 8.5 (registry, validator, CI gate, glyph check), Story 16.2 (registry-driven formatting), Epic 16 (civil-law and Country notices must exist in every registered Locale) and Story 9.11's RTL accessibility checks (reused for Urdu).
- Epic 19 reuses the Locale add checklist from Story 18.1.
