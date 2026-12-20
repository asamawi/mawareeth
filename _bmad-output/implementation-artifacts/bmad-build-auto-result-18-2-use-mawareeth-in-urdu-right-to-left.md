---
status: superseded
---

# BMad Build Auto Result

Story: 18.2 Use Mawareeth in Urdu, right-to-left
(invocation: `EPIC 18`, resolved to the first backlog story of Epic 18; 18.1 is done)

Status: blocked
Blocking condition: owner confirmation of the Urdu fiqh terms is required before Urdu can be published

## Why this is blocked

Story 18.2 can only finish by publishing Urdu. AC6 says the registry marks `ur` published "Given the Urdu Locale passing the validator, glyph check **and owner term confirmation**". The UJ-4 browser journey (switch, family, Beta label, results, PDF) also needs a published Locale. AC3 says the terms are "AI-proposed and the owner confirms them before publication". The epic context says the same: "Terms are AI-proposed and owner-confirmed before publication."

No Urdu terms have been proposed or confirmed yet, so an unattended run cannot reach `done` without making up a confirmation. All the other decisions the story needs are already recorded:
- Naskh only, no Nastaliq.
- Latin digits (CLDR `ur` default).
- A `body-ur` line-height token of 1.7 (owner decision, 2026-11-16).
- PKR as the default currency.
- Review stays `pending` (the Beta label shows).

## Decision needed

**Q1. Confirm or correct the proposed Urdu terms below.** They are AI-drafted. On screen, proof, email and PDF each relationship will read "{Urdu term} ({Arabic term})", with the Arabic from `i18n/terms/ar.json`. Every catalog entry stays `review: "pending"`, so the Beta label shows until a native review.

| Key | English | Arabic (existing) | Proposed Urdu |
|---|---|---|---|
| relationship.son | Son | ابن | بیٹا |
| relationship.daughter | Daughter | بنت | بیٹی |
| relationship.son_of_son | Son's son | ابن الابن | پوتا |
| relationship.daughter_of_son | Son's daughter | بنت الابن | پوتی |
| relationship.son_of_son_of_son | Son's son's son | ابن ابن الابن | پڑپوتا |
| relationship.daughter_of_son_of_son | Son's son's daughter | بنت ابن الابن | پڑپوتی |
| relationship.son_of_daughter | Daughter's son | ابن البنت | نواسا |
| relationship.daughter_of_daughter | Daughter's daughter | بنت البنت | نواسی |
| relationship.father | Father | أب | والد |
| relationship.mother | Mother | أم | والدہ |
| relationship.grandfather | Grandfather | جد | دادا |
| relationship.maternal_grandfather | Maternal grandfather | جد لأم | نانا |
| relationship.paternal_grandmother | Paternal grandmother | جدة لأب | دادی |
| relationship.maternal_grandmother | Maternal grandmother | جدة لأم | نانی |
| relationship.husband | Husband | زوج | شوہر |
| relationship.wife | Wife | زوجة | بیوی |
| relationship.brother | Full brother | أخ شقيق | حقیقی بھائی |
| relationship.sister | Full sister | أخت شقيقة | حقیقی بہن |
| relationship.paternal_brother | Half-brother (same father) | أخ لأب | علاتی بھائی |
| relationship.paternal_sister | Half-sister (same father) | أخت لأب | علاتی بہن |
| relationship.maternal_brother | Half-brother (same mother) | أخ لأم | اخیافی بھائی |
| relationship.maternal_sister | Half-sister (same mother) | أخت لأم | اخیافی بہن |
| relationship.son_of_brother | Full brother's son | ابن الأخ الشقيق | حقیقی بھتیجا |
| relationship.son_of_paternal_brother | Half-brother's son (same father) | ابن الأخ لأب | علاتی بھتیجا |
| relationship.uncle | Paternal uncle (father's full brother) | عم شقيق | حقیقی چچا |
| relationship.paternal_uncle | Paternal uncle (father's half-brother) | عم لأب | علاتی چچا |
| relationship.son_of_uncle | Son of father's full brother | ابن العم الشقيق | حقیقی چچا زاد بھائی |
| relationship.son_of_paternal_uncle | Son of father's half-brother | ابن العم لأب | علاتی چچا زاد بھائی |
| relationship.paternal_aunt | Paternal aunt | عمة | پھوپھی |
| relationship.maternal_uncle | Maternal uncle | خال | ماموں |
| relationship.maternal_aunt | Maternal aunt | خالة | خالہ |
| bequest.label | Obligatory bequest | الوصية الواجبة | وصیتِ واجبہ |
| radd (proof/table) | Radd / remainder returned | الرد | رد |
| school.hanafi / maliki / shafii / hanbali / jafari | School names | الحنفي … | حنفی / مالکی / شافعی / حنبلی / جعفری |
| all-four-Schools line | Same result in all four Sunni schools | — | چاروں سنی مسالک میں ایک ہی نتیجہ |

**Q2. Publish once confirmed?** Recommended: yes. Once Q1 is answered, the next run drafts the rest of the Urdu text (web messages, public pages, `.po`, emails, PDF labels and the remaining term catalog). It then publishes `ur` with `review: "pending"` (the Beta label shows), following `i18n/ADD_A_LOCALE.md`. If a gate fails (validator, glyph check, axe, UJ-4 journey), `ur` stays unpublished and the story stays blocked.

## Evidence gathered (for the next planning pass)

- Epic context is valid and cached: `_bmad-output/implementation-artifacts/epic-18-context.md`.
- Pipeline from 18.1: registry `i18n/locales.json` (fields `published`, `review`), checklist `i18n/ADD_A_LOCALE.md`, validator `web/src/i18n/validate.ts`, generator `web/scripts/i18n.mjs`, glyph check `i18n/glyphs.py`, Beta notice `presentation/notices.py`.
- Work the next run must do (from deferred-work.md:1110): `validateCatalogs` rejects Arabic script in any catalog other than `ar`. It must become script- or direction-aware so `ur` passes. The RTL fixture `qab` carries Latin text because of this rule.
- Size: `web/src/i18n/messages.ts` has 1,807 lines, `public-pages.ts` 1,136, each term catalog 1,057 and each `django.po` about 2,200. Expect the spec to be `oversized`; the drafting should be split across subagents by file.
- Deferred from 18.1 and still open: server-side English fallback is not marked `lang="en"` (`presentation/present.py:188`). AC6 needs English fallback marked `lang="en"`. Decide whether 18.2 closes this or relies on the validator rejecting any missing key for a published Locale.

## Owner decision (2026-12-20)

- Q1: the Urdu terms in the table above are confirmed as proposed.
- Q2: publish `ur` with the Beta label (`review: "pending"`).

The block is lifted. Story 18.2 continues in `spec-18-2-use-mawareeth-in-urdu-right-to-left.md`.
