# Epic 16 Context: Money, numbers and notices that fit the country

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Users choose the estate currency (defaulting from the Country law, else the Locale), see numbers and dates in their Locale's conventions identically on screen and in the draft PDF, read the selected Country law's short notice in every Locale, and get a civil-law notice under any School Basis (including compare-all-four) in every Locale. It is a presentation/localisation layer over the Epic 8 foundation and Epic 11 results; it adds no legal logic.

## Stories

- Story 16.1: Choose and retain the estate currency
- Story 16.2: Read matching Locale numbers and dates on screen and PDF
- Story 16.3: Show the selected Country law's notice in every Locale
- Story 16.4: Explain civil-law limits under every School in every Locale

## Requirements & Constraints

- Currency is user-selectable without choosing a Country law. Default: Country preset's default currency, else the Locale's default currency from the registry. Offered set: SAR, AED, EGP, JOD, MAD, DZD, LBP, USD, EUR, GBP, PKR, INR, TRY, IDR, MYR, CNY. One shared currency definition for browser and server.
- Changing currency never converts (no exchange rates). The entered amount is kept only if valid for the new currency's minor units; otherwise the change is rejected for correction, never silently rounded.
- Numbers and dates must match between screen and PDF, including RTL: same digits (Arabic-Indic where the Locale uses them), grouping, separators, Gregorian dates in the Locale's format. Tests must inspect actual digit code points, not just the Babel argument.
- Exact fractions are never rounded; absent estate yields no invented amounts; signed rounding stays distinct from legal unallocated/treasury shares; refusals get no numeric shares. Check 0-, 2- and 3-minor-digit currencies.
- Country notice: shown only for the resolved Country Basis, in every Locale regardless of visitor location. Source texts exist for Morocco, Egypt, UAE and Lebanon. Saudi Arabia, Jordan and Algeria notices are AI-drafted in every Locale and owner-reviewed before the preset goes live, with review status recorded in the catalog. Never imply certified or court-approved status; no invented legal advice.
- Civil-law notice: shown under every School Basis, including compare-all-four and all-four agreement, in every Locale. It must convey estate composition, possible claimants and confirmation by a local lawyer. It is absent under a Country Basis. No country is inferred from language or currency.
- The calculation-aid / not-a-fatwa-or-legal-advice disclaimer is always present and non-dismissible.
- Missing or empty translation keys fail CI (existing validator). English runtime fallback is marked lang="en" and never blank.
- Acceptance runs against whatever presets are live (or contract fixtures if none). No dependency on Epics 14 or 15 finishing, and FR-22 eligibility is not bypassed. Supplying copy never activates a preset. Urdu fixtures must not publish Urdu before Epic 18.

## Technical Decisions

- A single server function produces the versioned presented result from outcome, basis, locale and currency. All consumers (preview, summary sheet, Full results, PDF) render it without adding meaning. The browser and PDF do not format amounts, fractions or dates themselves (no browser Intl).
- Formatting happens once on the server with Babel, passing the registry's Babel locale and explicit numbering_system.
- Currency is a persisted Case input `{code, explicit}`, re-defaulted only while explicit is false. It goes through the existing revision-aware Case command service (expected revision, atomic, conflict returns current Case) and the existing Case/SavedCase inputs. Legacy and converted guest Cases keep `{code:"SAR", explicit:true}`; no new backfill.
- Estate is integer minor units validated against the currency precision (Babel get_currency_precision). Allocations are rounded half-up with a signed rounding line (Epic 11.7).
- Notices are selected by presentation from the catalog (`preset.<id>.notice`, a civil-law notice key) per Locale. Notice text is not in preset TOML, and no renderer keeps a country-to-notice switch. Beta explanations and citations keep their existing ownership.
- Locale registry (`i18n/locales.json`) supplies direction, Babel locale, numbering_system, default_currency, PDF font stack and publication/review state. Catalog values are `{text, review}`. The single validator plus the PDF glyph check gate publication.
- Typed errors, offline blocking, stale-revision discard and conflict handling are reused. Failed commands must not partly change estate or currency, and older-revision previews must not replace the accepted result.

## UX & Interaction Patterns

- Currency chooser: labelled, keyboard-accessible, beside the existing estate field, existing form styling, visible focus, targets of at least 44px, reflows in LTR/RTL. Field errors are associated with the chooser and amount.
- Notice component: plain non-dismissible text, 1px border at 60% foreground, rounded.md, 12px padding, semibold disclaimer retained. No new status colours or icons. Readable at narrow widths and in both colour modes, on screen and in PDF.
- Bidi: fractions are dir="ltr" isolated (numerator and denominator never reversed). Names use `<bdi dir="auto">`, amounts are isolated, and Arabic terms use `<bdi lang="ar" dir="rtl">`. Page lang/dir come from the registry.

## Cross-Story Dependencies

- Needs Epic 8 (currency input, Locale registry, command service, presentation, notice slots) and Epic 11 (results, summary sheet, PDF, rounding line). Country notices only go live with Epic 14 presets.
- Story 16.2's checks use foundation fixtures and do not depend on 16.1's chooser. 16.3 and 16.4 both use the same notice slots and must not conflict (Country notice replaces the civil-law notice when Basis changes between Country and School).
- Epic 18 owns publishing new Locales (Urdu) and native review.
