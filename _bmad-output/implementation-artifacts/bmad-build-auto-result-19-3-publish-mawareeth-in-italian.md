---
status: superseded
---

# BMad Build Auto Result

Story: 19.3 Use Mawareeth in Italian

Status: blocked
Blocking condition: owner confirmation of the Italian fiqh terms

The same gate as stories 18.2 to 18.5 (`epic-18-context.md`: terms are AI-proposed and owner-confirmed before publication). The terms are AI-drafted from general knowledge and have not been checked by a native speaker. The Arabic comes from `i18n/terms/ar.json`.

## Q1. Relationship and fiqh terms

| Key | English | Arabic (existing) | Proposed Italian | Alternative |
|---|---|---|---|---|
| relationship.son | Son | ابن | Figlio | — |
| relationship.daughter | Daughter | بنت | Figlia | — |
| relationship.son_of_son | Son's son | ابن الابن | Figlio del figlio | Nipote (figlio del figlio) |
| relationship.daughter_of_son | Son's daughter | بنت الابن | Figlia del figlio | Nipote (figlia del figlio) |
| relationship.son_of_son_of_son | Son's son's son | ابن ابن الابن | Figlio del figlio del figlio | — |
| relationship.daughter_of_son_of_son | Son's son's daughter | بنت ابن الابن | Figlia del figlio del figlio | — |
| relationship.son_of_daughter | Daughter's son | ابن البنت | Figlio della figlia | — |
| relationship.daughter_of_daughter | Daughter's daughter | بنت البنت | Figlia della figlia | — |
| relationship.father | Father | أب | Padre | — |
| relationship.mother | Mother | أم | Madre | — |
| relationship.grandfather | Grandfather | جد | Nonno paterno | — |
| relationship.maternal_grandfather | Maternal grandfather (mother's father) | جد لأم | Nonno materno | — |
| relationship.paternal_grandmother | Paternal grandmother | جدة لأب | Nonna paterna | — |
| relationship.maternal_grandmother | Maternal grandmother | جدة لأم | Nonna materna | — |
| relationship.husband | Husband | زوج | Marito | — |
| relationship.wife | Wife | زوجة | Moglie | — |
| relationship.brother | Full brother | أخ شقيق | Fratello germano | Fratello pieno |
| relationship.sister | Full sister | أخت شقيقة | Sorella germana | Sorella piena |
| relationship.paternal_brother | Half-brother (same father) | أخ لأب | Fratello consanguineo | Fratellastro per parte di padre |
| relationship.paternal_sister | Half-sister (same father) | أخت لأب | Sorella consanguinea | Sorellastra per parte di padre |
| relationship.maternal_brother | Half-brother (same mother) | أخ لأم | Fratello uterino | Fratellastro per parte di madre |
| relationship.maternal_sister | Half-sister (same mother) | أخت لأم | Sorella uterina | Sorellastra per parte di madre |
| relationship.son_of_brother | Full brother's son | ابن الأخ الشقيق | Figlio del fratello germano | — |
| relationship.son_of_paternal_brother | Half-brother's son (same father) | ابن الأخ لأب | Figlio del fratello consanguineo | — |
| relationship.uncle | Paternal uncle (father's full brother) | عم شقيق | Zio paterno germano | — |
| relationship.paternal_uncle | Paternal uncle (father's half-brother) | عم لأب | Zio paterno consanguineo | — |
| relationship.son_of_uncle | Son of father's full brother | ابن العم الشقيق | Figlio dello zio paterno germano | — |
| relationship.son_of_paternal_uncle | Son of father's half-brother | ابن العم لأب | Figlio dello zio paterno consanguineo | — |
| relationship.paternal_aunt | Paternal aunt (father's full sister) | عمة (أخت الأب الشقيقة) | Zia paterna | — |
| relationship.maternal_uncle | Maternal uncle (mother's full brother) | خال (أخو الأم الشقيق) | Zio materno | — |
| relationship.maternal_aunt | Maternal aunt (mother's full sister) | خالة (أخت الأم الشقيقة) | Zia materna | — |
| bequest.label | Obligatory bequest | الوصية الواجبة | Legato obbligatorio | Lascito obbligatorio |
| radd (proof, table) | Radd / remainder returned | الرد | Radd | Restituzione del residuo |
| awl (proof, table) | Awl | العول | Awl | Riduzione proporzionale |
| school.hanafi / maliki / shafii / hanbali / jafari | School names | الحنفي … | Hanafita / Malikita / Sciafiita / Hanbalita / Giafarita | — |
| the word "School" | School of law | مذهب | Scuola | Scuola giuridica |
| comparison.same_in_all_schools | Same result in all four Sunni schools | — | Stesso risultato in tutte e quattro le scuole sunnite | — |

General inheritance wording:

| English | Proposed Italian | Alternative |
|---|---|---|
| Heir | Erede | — |
| Deceased | Persona defunta | De cuius |
| Estate | Eredità | Asse ereditario |
| Share | Quota | Parte |
| Debts | Debiti | — |

Points to look at closely:
- **Grandchildren.** *Nipote* means both grandchild and nephew or niece, so it is never used alone.
- **Siblings.** *Germano*, *consanguineo* and *uterino* are the exact legal words. *Fratellastro* can also mean step-brother, so the proposal avoids it.
- **Obligatory bequest.** It must never become *legittima*, the forced share in Italian civil law.

## Q2. Publish once confirmed?

Recommended: yes, with `review: "pending"` so the Beta label shows, default currency EUR and own name Italiano.

## Owner decision (2026-12-29)

- Q1: the terms are confirmed as proposed (the **Proposed** column of both tables, not the Alternative column).
- Q2: publish with the Beta label (`review: "pending"`).

The block is lifted. The story continues in its `spec-19-*` file.
