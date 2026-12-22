---
status: superseded
---

# BMad Build Auto Result

Story: 18.4 Use Mawareeth in Indonesian and Malay
(invocation: `epic 18`, resolved to the first backlog story of Epic 18; 18.1, 18.2 and 18.3 are done)

Status: blocked
Blocking condition: owner confirmation of the Indonesian and Malay fiqh terms is required before either Locale can be published

## Why this is blocked

The last acceptance criterion publishes `id` and `ms` only "Given the validator, glyph check **and owner term confirmation** pass for each Locale". The second criterion says differences between the two are "listed for owner confirmation". No Indonesian or Malay terms had been proposed or confirmed before this run. This is the same gate that blocked 18.2 and 18.3. No product code was changed.

These points are already decided and need no new answer:
- Two separate registry entries, `id` and `ms`, both LTR, each with its own catalog and message files. Neither blocks the other.
- Own names Bahasa Indonesia and Bahasa Melayu; default currencies IDR and MYR.
- Review stays `pending`, so the Beta label shows.
- Indonesia and Malaysia get a Locale, not a Country preset.

## Decisions needed

The two Locales can be answered separately. If only one is confirmed, that one can be published and the other stays unpublished.

**Q1. Confirm or correct the proposed terms.** They are AI-drafted from general knowledge and have not been checked by a native speaker. Each relationship will read "{term} ({Arabic term})", for example "Anak laki-laki (ابن)". The Arabic comes from `i18n/terms/ar.json`.

| Key | English | Arabic (existing) | Proposed Indonesian (`id`) | Proposed Malay (`ms`) |
|---|---|---|---|---|
| relationship.son | Son | ابن | Anak laki-laki | Anak lelaki |
| relationship.daughter | Daughter | بنت | Anak perempuan | Anak perempuan |
| relationship.son_of_son | Son's son | ابن الابن | Cucu laki-laki dari anak laki-laki | Cucu lelaki daripada anak lelaki |
| relationship.daughter_of_son | Son's daughter | بنت الابن | Cucu perempuan dari anak laki-laki | Cucu perempuan daripada anak lelaki |
| relationship.son_of_son_of_son | Son's son's son | ابن ابن الابن | Cicit laki-laki dari garis laki-laki | Cicit lelaki daripada jalur lelaki |
| relationship.daughter_of_son_of_son | Son's son's daughter | بنت ابن الابن | Cicit perempuan dari garis laki-laki | Cicit perempuan daripada jalur lelaki |
| relationship.son_of_daughter | Daughter's son | ابن البنت | Cucu laki-laki dari anak perempuan | Cucu lelaki daripada anak perempuan |
| relationship.daughter_of_daughter | Daughter's daughter | بنت البنت | Cucu perempuan dari anak perempuan | Cucu perempuan daripada anak perempuan |
| relationship.father | Father | أب | Ayah | Bapa |
| relationship.mother | Mother | أم | Ibu | Ibu |
| relationship.grandfather | Grandfather | جد | Kakek dari pihak ayah | Datuk sebelah bapa |
| relationship.maternal_grandfather | Maternal grandfather | جد لأم | Kakek dari pihak ibu | Datuk sebelah ibu |
| relationship.paternal_grandmother | Paternal grandmother | جدة لأب | Nenek dari pihak ayah | Nenek sebelah bapa |
| relationship.maternal_grandmother | Maternal grandmother | جدة لأم | Nenek dari pihak ibu | Nenek sebelah ibu |
| relationship.husband | Husband | زوج | Suami | Suami |
| relationship.wife | Wife | زوجة | Istri | Isteri |
| relationship.brother | Full brother | أخ شقيق | Saudara laki-laki sekandung | Saudara lelaki seibu sebapa |
| relationship.sister | Full sister | أخت شقيقة | Saudara perempuan sekandung | Saudara perempuan seibu sebapa |
| relationship.paternal_brother | Half-brother (same father) | أخ لأب | Saudara laki-laki seayah | Saudara lelaki sebapa |
| relationship.paternal_sister | Half-sister (same father) | أخت لأب | Saudara perempuan seayah | Saudara perempuan sebapa |
| relationship.maternal_brother | Half-brother (same mother) | أخ لأم | Saudara laki-laki seibu | Saudara lelaki seibu |
| relationship.maternal_sister | Half-sister (same mother) | أخت لأم | Saudara perempuan seibu | Saudara perempuan seibu |
| relationship.son_of_brother | Full brother's son | ابن الأخ الشقيق | Anak laki-laki dari saudara laki-laki sekandung | Anak lelaki kepada saudara lelaki seibu sebapa |
| relationship.son_of_paternal_brother | Half-brother's son (same father) | ابن الأخ لأب | Anak laki-laki dari saudara laki-laki seayah | Anak lelaki kepada saudara lelaki sebapa |
| relationship.uncle | Paternal uncle (father's full brother) | عم شقيق | Paman sekandung dari pihak ayah | Bapa saudara seibu sebapa |
| relationship.paternal_uncle | Paternal uncle (father's half-brother) | عم لأب | Paman seayah dari pihak ayah | Bapa saudara sebapa |
| relationship.son_of_uncle | Son of father's full brother | ابن العم الشقيق | Anak laki-laki dari paman sekandung | Anak lelaki kepada bapa saudara seibu sebapa |
| relationship.son_of_paternal_uncle | Son of father's half-brother | ابن العم لأب | Anak laki-laki dari paman seayah | Anak lelaki kepada bapa saudara sebapa |
| relationship.paternal_aunt | Paternal aunt (father's full sister) | عمة | Bibi dari pihak ayah | Ibu saudara sebelah bapa |
| relationship.maternal_uncle | Maternal uncle (mother's full brother) | خال | Paman dari pihak ibu | Bapa saudara sebelah ibu |
| relationship.maternal_aunt | Maternal aunt (mother's full sister) | خالة | Bibi dari pihak ibu | Ibu saudara sebelah ibu |
| bequest.label | Obligatory bequest | الوصية الواجبة | Wasiat wajibah | Wasiat wajibah |
| radd (proof, table) | Radd / remainder returned | الرد | Radd | Radd |
| school.hanafi | Hanafi | الحنفي | Hanafi | Hanafi |
| school.maliki | Maliki | المالكي | Maliki | Maliki |
| school.shafii | Shafi'i | الشافعي | Syafi'i | Syafii |
| school.hanbali | Hanbali | الحنبلي | Hanbali | Hanbali |
| school.jafari | Jafari | الجعفري | Ja'fari | Jaafari |
| the word "School" | School of law | مذهب | Mazhab | Mazhab |
| comparison.same_in_all_schools | Same result in all four Sunni schools | — | Hasil yang sama dalam keempat mazhab Sunni | Keputusan yang sama dalam keempat-empat mazhab Sunni |

Deliberate differences in general inheritance wording, also for confirmation:

| English | Indonesian | Malay | Note |
|---|---|---|---|
| Heir | Ahli waris | Waris | |
| Deceased | Pewaris | Si mati | *Pewaris* is a false friend: it is the deceased in Indonesian legal use but can mean an heir in Malay. It must never appear in `ms`. |
| Estate | Harta warisan | Harta pusaka | |
| Share | Bagian | Bahagian | |
| Debts | Utang | Hutang | |

Points to look at closely:
- **Wasiat wajibah in Indonesian.** The project research (`research.md:72`) records that Indonesian law (KHI art. 209) uses this name for a bequest to adopted children and adoptive parents. Mawareeth uses it for descendants of a child who died before the deceased. The term is still recommended, because it is the direct form of الوصية الواجبة. The explanatory texts must then say clearly who receives it. The alternative is a descriptive label, "Wasiat wajibah untuk cucu".
- **Seibu / seibu sebapa in Malay.** "Seibu" (same mother) and "seibu sebapa" (full) differ by one word. The Arabic term beside them helps to tell them apart.
- **Grandfather.** Both proposals add "father's side", which English leaves implicit, because *kakek* and *datuk* alone cover both sides.

**Q2. Publish once confirmed?** Recommended: yes. The next run drafts the remaining text for both Locales and publishes each one that passes its gates, with `review: "pending"` (the Beta label shows).

The run will use this default unless told otherwise: PDF font stack `["Noto Sans", "Noto Naskh Arabic"]` for both. Noto Sans covers the Latin text, and Naskh prints the Arabic term. No web font is added.

## Evidence gathered (for the next planning pass)

- Epic context is valid and cached: `_bmad-output/implementation-artifacts/epic-18-context.md`.
- The template is Story 18.3's spec and commit `2e05044b`: its Code Map, task list and Verification carry over. No new typography token or line-height rule is expected for Latin text.
- Babel output, checked locally:
  - `id` / IDR: `Rp1.234.567,50`, `21 Desember 2026`
  - `ms` / MYR: `RM1,234,567.50`, `21 Disember 2026`

  The separators are opposite, so tests must assert each Locale's own format. Babel gives IDR two decimal places.
- `ms` must not be a copy of `id`. Add a check that the two catalogs differ on the terms listed above, and that `ms` never contains *pewaris*.
- Size: about twice Story 18.3, because there are two complete Locales. Expect an `oversized` spec, with drafting split by Locale and file.
- Open deferrals from 18.2 and 18.3 also apply here: no Arabic term on Interview buttons and rows, the English DRAFT watermark, and fixed-height tree cards at 200% zoom. Tree cards matter more here, because these relationship labels are long (up to 47 characters).

## Owner decision (2026-12-21)

- Q1: the Indonesian and Malay terms in the tables above are confirmed as proposed, including the deliberate id/ms wording differences.
- Q2: publish both `id` and `ms` with the Beta label (`review: "pending"`).
- The default PDF font stack (`["Noto Sans", "Noto Naskh Arabic"]`) was not questioned and is used.

The block is lifted. Story 18.4 continues in `spec-18-4-use-mawareeth-in-indonesian-and-malay.md`.
