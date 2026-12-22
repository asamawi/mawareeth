---
status: superseded
---

# BMad Build Auto Result

Story: 18.5 Use Mawareeth in Turkish
(invocation: owner request to draft the Turkish term table; 18.5 is the last backlog story of Epic 18; 18.1 to 18.4 are done)

Status: blocked
Blocking condition: owner confirmation of the Turkish fiqh terms is required before Turkish can be published

## Why this is blocked

The last acceptance criterion publishes `tr` only "Given the validator, glyph check **and owner term confirmation** pass". No Turkish terms had been proposed or confirmed before this run. This is the same gate as 18.2, 18.3 and 18.4. No product code was changed.

These points are already decided and need no new answer:
- LTR, Babel locale `tr`, Latin digits, own name Türkçe, default currency TRY.
- Review stays `pending`, so the Beta label shows.
- Turkey gets a Locale, not a Country preset.

## Decisions needed

**Q1. Confirm or correct the proposed Turkish terms.** They are AI-drafted from general knowledge and the classical Turkish ferâiz vocabulary, and have not been checked by a native speaker. Each relationship will read "{Turkish term} ({Arabic term})", for example "Oğul (ابن)". The Arabic comes from `i18n/terms/ar.json`. Pick the **Proposed** or the **Alternative** column per row, or write your own.

| Key | English | Arabic (existing) | Proposed Turkish | Alternative |
|---|---|---|---|---|
| relationship.son | Son | ابن | Oğul | — |
| relationship.daughter | Daughter | بنت | Kız | Kız evlat |
| relationship.son_of_son | Son's son | ابن الابن | Oğlun oğlu | — |
| relationship.daughter_of_son | Son's daughter | بنت الابن | Oğlun kızı | — |
| relationship.son_of_son_of_son | Son's son's son | ابن ابن الابن | Oğlun oğlunun oğlu | — |
| relationship.daughter_of_son_of_son | Son's son's daughter | بنت ابن الابن | Oğlun oğlunun kızı | — |
| relationship.son_of_daughter | Daughter's son | ابن البنت | Kızın oğlu | — |
| relationship.daughter_of_daughter | Daughter's daughter | بنت البنت | Kızın kızı | — |
| relationship.father | Father | أب | Baba | — |
| relationship.mother | Mother | أم | Anne | Ana |
| relationship.grandfather | Grandfather | جد | Baba tarafından dede | Babanın babası |
| relationship.maternal_grandfather | Maternal grandfather | جد لأم | Anne tarafından dede | Annenin babası |
| relationship.paternal_grandmother | Paternal grandmother | جدة لأب | Babaanne | — |
| relationship.maternal_grandmother | Maternal grandmother | جدة لأم | Anneanne | — |
| relationship.husband | Husband | زوج | Koca | Erkek eş |
| relationship.wife | Wife | زوجة | Karı | Kadın eş |
| relationship.brother | Full brother | أخ شقيق | Anne-baba bir erkek kardeş | Öz erkek kardeş |
| relationship.sister | Full sister | أخت شقيقة | Anne-baba bir kız kardeş | Öz kız kardeş |
| relationship.paternal_brother | Half-brother (same father) | أخ لأب | Baba bir erkek kardeş | — |
| relationship.paternal_sister | Half-sister (same father) | أخت لأب | Baba bir kız kardeş | — |
| relationship.maternal_brother | Half-brother (same mother) | أخ لأم | Anne bir erkek kardeş | Ana bir erkek kardeş |
| relationship.maternal_sister | Half-sister (same mother) | أخت لأم | Anne bir kız kardeş | Ana bir kız kardeş |
| relationship.son_of_brother | Full brother's son | ابن الأخ الشقيق | Anne-baba bir erkek kardeşin oğlu | — |
| relationship.son_of_paternal_brother | Half-brother's son (same father) | ابن الأخ لأب | Baba bir erkek kardeşin oğlu | — |
| relationship.uncle | Paternal uncle (father's full brother) | عم شقيق | Anne-baba bir amca | Öz amca |
| relationship.paternal_uncle | Paternal uncle (father's half-brother) | عم لأب | Baba bir amca | — |
| relationship.son_of_uncle | Son of father's full brother | ابن العم الشقيق | Anne-baba bir amcanın oğlu | — |
| relationship.son_of_paternal_uncle | Son of father's half-brother | ابن العم لأب | Baba bir amcanın oğlu | — |
| relationship.paternal_aunt | Paternal aunt (father's full sister) | عمة | Hala | — |
| relationship.maternal_uncle | Maternal uncle (mother's full brother) | خال | Dayı | — |
| relationship.maternal_aunt | Maternal aunt (mother's full sister) | خالة | Teyze | — |
| bequest.label | Obligatory bequest | الوصية الواجبة | Vacip vasiyet | Vasiyet-i vâcibe |
| radd (proof, table) | Radd / remainder returned | الرد | Redd | Kalanın iadesi |
| awl (proof, table) | Awl | العول | Avl | — |
| school.hanafi / maliki / shafii / hanbali / jafari | School names | الحنفي … | Hanefi / Maliki / Şafii / Hanbeli / Caferi | Hanefî / Mâlikî / Şâfiî / Hanbelî / Caferî |
| the word "School" | School of law | مذهب | Mezhep | — |
| comparison.same_in_all_schools | Same result in all four Sunni schools | — | Dört Sünni mezhepte de aynı sonuç | — |

General inheritance wording, also for confirmation:

| English | Proposed Turkish | Alternative | Note |
|---|---|---|---|
| Heir | Mirasçı | Vâris | Mirasçı is the Turkish Civil Code word; vâris is the classical one. |
| Deceased | Miras bırakan | Müteveffa | Miras bırakan is the Civil Code word and is readable to everyone. |
| Estate | Tereke | — | Used both in the Civil Code and in ferâiz texts. |
| Share | Pay | Hisse | |
| Debts | Borçlar | — | |

Points to look at closely:
- **Radd.** The everyday Turkish word *red* means "rejection" or "refusal". So the proposal uses the classical spelling **Redd**, which ferâiz texts use and which reads as a technical term. The alternative is the plain description *Kalanın iadesi* ("return of the remainder"). The same pitfall came up with Hindi.
- **Half-siblings.** *Üvey* means a step-relative with no blood tie, so it is never used. *Baba bir* and *anne bir* are the standard terms for half-siblings through one parent.
- **Wife.** *Karı* is the classical pair word (*karı-koca*), but in modern speech it can sound blunt. *Kadın eş* and *Erkek eş* are neutral but less natural as labels. This is the main choice to make.
- **Grandparents.** *Babaanne* and *anneanne* name each grandmother exactly. Turkish has no matching single word for each grandfather, so the proposal says "father's side" or "mother's side".
- **Obligatory bequest.** Turkish civil law has no obligatory bequest, so this is a fiqh term only. The explanatory texts will say who receives it.
- **Circumflex.** The proposal uses the modern spelling without the circumflex (*Hanefi*). Diyanet publications often write *Hanefî*. Either is fine; pick one, and it will be used everywhere.

**Q2. Publish once confirmed?** Recommended: yes. The next run drafts the rest of the Turkish text and publishes `tr` with `review: "pending"` (the Beta label shows). It follows `i18n/ADD_A_LOCALE.md` and the Story 18.4 template. If a gate fails, `tr` stays unpublished and the story stays blocked.

The run will use this default unless told otherwise: PDF font stack `["Noto Sans", "Noto Naskh Arabic"]`. Noto Sans covers ğ, ş, ı, İ, ö, ü and ç, and Naskh prints the Arabic term. No web font is added.

## Evidence gathered (for the next planning pass)

- Epic context is valid and cached: `_bmad-output/implementation-artifacts/epic-18-context.md`.
- The template is Story 18.4's spec (`spec-18-4-use-mawareeth-in-indonesian-and-malay.md`) and commit `cd7e30b1`, for one Locale instead of two.
- Babel output, checked locally: `tr` / TRY gives `₺1.234.567,50` and `22 Aralık 2026`.
- Casing: no code uppercases translated text. The only uppercase calls are on ASCII Country preset ids (`web/src/app/[locale]/interview/country-law.tsx:64-66`, `presentation/countries.py:14`), and no CSS `text-transform: uppercase` exists. Python's `"istanbul".upper()` gives `ISTANBUL`, not `İSTANBUL`. Any new code that cases Turkish text must use `toLocaleUpperCase("tr")` or avoid casing. The journey should assert that İ and ı survive on screen and in the PDF.
- Glyph check: the PDF test should include a string with ğ ş ı İ ö ü ç.
- Open deferrals that also apply: no Arabic term on Interview buttons and rows, the English DRAFT watermark, and fixed-height tree cards at 200% zoom. Turkish labels such as "Anne-baba bir erkek kardeşin oğlu" (33 characters) are long.

## Owner decision (2026-12-22)

- Q1: the Turkish terms are confirmed as proposed (the **Proposed** column of both tables, not the Alternative column). This includes Redd for radd, Karı and Koca, and School names without the circumflex.
- Q2: publish `tr` with the Beta label (`review: "pending"`).
- The default PDF font stack (`["Noto Sans", "Noto Naskh Arabic"]`) was not questioned and is used.

The block is lifted. Story 18.5 continues in `spec-18-5-use-mawareeth-in-turkish.md`.
