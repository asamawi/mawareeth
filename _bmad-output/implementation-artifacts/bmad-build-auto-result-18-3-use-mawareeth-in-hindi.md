---
status: superseded
---

# BMad Build Auto Result

Story: 18.3 Use Mawareeth in Hindi
(invocation: `EPIC 18`, resolved to the first backlog story of Epic 18; 18.1 and 18.2 are done)

Status: blocked
Blocking condition: owner confirmation of the Hindi fiqh terms is required before Hindi can be published

## Why this is blocked

Story 18.3 can only finish by publishing Hindi. Its last acceptance criterion publishes `hi` only "Given the validator, glyph check **and owner term confirmation** pass". The third criterion also says transliterations, where Hindi has no settled word, are "listed for owner confirmation". The epic context says: "Terms are AI-proposed and owner-confirmed before publication."

No Hindi terms have been proposed or confirmed yet, so an unattended run cannot reach `done` without making up a confirmation. This is the same gate that blocked 18.2 (see `bmad-build-auto-result-18-2-use-mawareeth-in-urdu-right-to-left.md`).

These decisions are already recorded and need no new answer:
- Latin digits (CLDR `hi` default, `numbering_system: "latn"`), the same on screen and in the PDF (epic context, owner decision).
- LTR, Babel locale `hi`, own-script name हिन्दी, default currency INR.
- Review stays `pending`, so the Beta label shows.
- The line height (1.6 or more) is measured for stacked marks, not fixed in advance. Cards must grow, not clip, at 200% text-only zoom.

## Decisions needed

**Q1. Confirm or correct the proposed Hindi terms below.** They are AI-drafted. On screen, proof, email and PDF, each relationship will read "{Hindi term} ({Arabic term})", with the Arabic taken from `i18n/terms/ar.json` and shown in `bdi lang="ar" dir="rtl"`. Every catalog entry stays `review: "pending"`, so the Beta label shows until a native speaker reviews it.

The **Proposed** column uses everyday Hindi. The **Alternative** column offers the Urdu-derived fiqh word, transliterated into Devanagari, which many Indian Muslim readers know (the same words 18.2 confirmed for Urdu). Pick one column per row, or write your own.

| Key | English | Arabic (existing) | Proposed Hindi | Alternative (transliteration) |
|---|---|---|---|---|
| relationship.son | Son | ابن | बेटा | पुत्र |
| relationship.daughter | Daughter | بنت | बेटी | पुत्री |
| relationship.son_of_son | Son's son | ابن الابن | पोता | — |
| relationship.daughter_of_son | Son's daughter | بنت الابن | पोती | — |
| relationship.son_of_son_of_son | Son's son's son | ابن ابن الابن | परपोता | — |
| relationship.daughter_of_son_of_son | Son's son's daughter | بنت ابن الابن | परपोती | — |
| relationship.son_of_daughter | Daughter's son | ابن البنت | नाती | नवासा |
| relationship.daughter_of_daughter | Daughter's daughter | بنت البنت | नातिन | नवासी |
| relationship.father | Father | أب | पिता | वालिद |
| relationship.mother | Mother | أم | माता | वालिदा |
| relationship.grandfather | Grandfather | جد | दादा | — |
| relationship.maternal_grandfather | Maternal grandfather | جد لأم | नाना | — |
| relationship.paternal_grandmother | Paternal grandmother | جدة لأب | दादी | — |
| relationship.maternal_grandmother | Maternal grandmother | جدة لأم | नानी | — |
| relationship.husband | Husband | زوج | पति | शौहर |
| relationship.wife | Wife | زوجة | पत्नी | बीवी |
| relationship.brother | Full brother | أخ شقيق | सगा भाई | हक़ीक़ी भाई |
| relationship.sister | Full sister | أخت شقيقة | सगी बहन | हक़ीक़ी बहन |
| relationship.paternal_brother | Half-brother (same father) | أخ لأب | पिता की ओर से भाई | अल्लाती भाई |
| relationship.paternal_sister | Half-sister (same father) | أخت لأب | पिता की ओर से बहन | अल्लाती बहन |
| relationship.maternal_brother | Half-brother (same mother) | أخ لأم | माता की ओर से भाई | अख़याफ़ी भाई |
| relationship.maternal_sister | Half-sister (same mother) | أخت لأم | माता की ओर से बहन | अख़याफ़ी बहन |
| relationship.son_of_brother | Full brother's son | ابن الأخ الشقيق | सगा भतीजा | हक़ीक़ी भतीजा |
| relationship.son_of_paternal_brother | Half-brother's son (same father) | ابن الأخ لأب | पिता की ओर से भाई का बेटा | अल्लाती भतीजा |
| relationship.uncle | Paternal uncle (father's full brother) | عم شقيق | सगा चाचा | हक़ीक़ी चचा |
| relationship.paternal_uncle | Paternal uncle (father's half-brother) | عم لأب | दादा की ओर से चाचा | अल्लाती चचा |
| relationship.son_of_uncle | Son of father's full brother | ابن العم الشقيق | सगे चाचा का बेटा | हक़ीक़ी चचाज़ाद भाई |
| relationship.son_of_paternal_uncle | Son of father's half-brother | ابن العم لأب | दादा की ओर से चाचा का बेटा | अल्लाती चचाज़ाद भाई |
| relationship.paternal_aunt | Paternal aunt | عمة | बुआ | फूफी |
| relationship.maternal_uncle | Maternal uncle | خال | मामा | मामूँ |
| relationship.maternal_aunt | Maternal aunt | خالة | मौसी | ख़ाला |
| bequest.label | Obligatory bequest | الوصية الواجبة | अनिवार्य वसीयत | वसीयत-ए-वाजिबा |
| radd (proof, table) | Radd / remainder returned | الرد | शेष-वापसी | रद |
| school.hanafi / maliki / shafii / hanbali / jafari | School names | الحنفي … | हनफ़ी / मालिकी / शाफ़ई / हंबली / जाफ़री | — |
| the word "School" | School of law | مذهب | मसलक | मज़हब |
| all-four-Schools line | Same result in all four Sunni schools | — | चारों सुन्नी मसलकों में एक ही परिणाम | — |

Notes on the choices:
- Half-siblings: everyday Hindi सौतेला also means step-relative (no blood tie), so it is avoided. The descriptive form carries no parentheses, so the label stays readable when the Arabic is added: "पिता की ओर से भाई (أخ لأب)".
- Radd: the Urdu word रद्द means "cancelled" in everyday Hindi. So the proposal is the plain description शेष-वापसी ("return of the remainder"), and the transliteration रद is offered only as an alternative.

**Q2. Confirm the Devanagari font stack.** Recommended: `"Noto Sans Devanagari", "Nirmala UI", "Kohinoor Devanagari", "Mangal", system-ui, sans-serif` on screen, and `pdf_font_stack: ["Noto Sans Devanagari", "Noto Sans"]` in the PDF. Reason: Noto Sans Devanagari is the face the CI glyph check can install and embed with full shaping (conjuncts and matras). The others are the system faces on Windows, macOS and older Windows. No web font is added (`@font-face` stays banned). This is the epics `[ASSUMPTION]`; change it if you prefer another face.

**Q3. Publish once confirmed?** Recommended: yes. Once Q1 and Q2 are answered, the next run drafts the rest of the Hindi text: web messages, public pages, `.po`, emails, PDF labels and the remaining term catalog. It then publishes `hi` with `review: "pending"` (the Beta label shows), following `i18n/ADD_A_LOCALE.md`. If a gate fails (validator, glyph check, axe, Interview-to-PDF journey), `hi` stays unpublished and the story stays blocked.

## Evidence gathered (for the next planning pass)

- Epic context is valid and cached: `_bmad-output/implementation-artifacts/epic-18-context.md`.
- The template to follow is Story 18.2's spec (`spec-18-2-use-mawareeth-in-urdu-right-to-left.md`): its Code Map, task list and Verification carry over. For Hindi the direction is `ltr`, so the RTL-only parts (direction-aware Arabic-script rule, RTL axe loops) need no new work. `hi` joins the LTR axe loops instead.
- The validator rejects Arabic script in any `ltr` catalog. `hi.json` holds Devanagari only, and the Arabic beside each relationship comes from `ar.json` at render time, so this rule needs no change.
- Already in place from 18.2: `term_with_locale` (a fallback relationship label is marked `lang="en"`), the bilingual relationship cell in the PDF, the shared `web/e2e/journey.ts` helpers and the presented-fixture drift-test pattern.
- Size: as for Urdu, about 1,000 term lines, 900 message lines, 370 public-page lines and 450 `.po` msgids. Expect an `oversized` spec, with drafting split by file.
- Hindi-specific checks to plan:
  - Devanagari line height measured at 1.6 or more for stacked marks.
  - Cards grow, not clip, at 200% text-only zoom.
  - Conjunct and matra shaping in the PDF; this is proven only in CI, because WeasyPrint and the Noto fonts are not installed locally.
- Open deferrals from 18.2 that also touch Hindi:
  - Interview add buttons and rows show no Arabic term.
  - The PDF proof summary shows no Arabic term.
  - The PDF watermark is the English word DRAFT.

## Owner decision (2026-12-20)

- Q1: the Hindi terms in the table above are confirmed as proposed (the **Proposed Hindi** column).
- Q3: publish `hi` with the Beta label (`review: "pending"`).
- Q2 was not answered separately. The run uses the recommended stack (Noto Sans Devanagari first, system fallbacks, no web font), which is the epics' default assumption.

The block is lifted. Story 18.3 continues in `spec-18-3-use-mawareeth-in-hindi.md`.
