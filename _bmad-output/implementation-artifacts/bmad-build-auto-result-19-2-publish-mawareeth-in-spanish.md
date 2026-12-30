---
status: superseded
---

# BMad Build Auto Result

Story: 19.2 Use Mawareeth in Spanish

Status: blocked
Blocking condition: owner confirmation of the Spanish fiqh terms

The same gate as stories 18.2 to 18.5 (`epic-18-context.md`: terms are AI-proposed and owner-confirmed before publication). The terms are AI-drafted from general knowledge and have not been checked by a native speaker. The Arabic comes from `i18n/terms/ar.json`.

## Q1. Relationship and fiqh terms

| Key | English | Arabic (existing) | Proposed Spanish | Alternative |
|---|---|---|---|---|
| relationship.son | Son | ابن | Hijo | — |
| relationship.daughter | Daughter | بنت | Hija | — |
| relationship.son_of_son | Son's son | ابن الابن | Hijo del hijo | Nieto por línea del hijo |
| relationship.daughter_of_son | Son's daughter | بنت الابن | Hija del hijo | Nieta por línea del hijo |
| relationship.son_of_son_of_son | Son's son's son | ابن ابن الابن | Hijo del hijo del hijo | — |
| relationship.daughter_of_son_of_son | Son's son's daughter | بنت ابن الابن | Hija del hijo del hijo | — |
| relationship.son_of_daughter | Daughter's son | ابن البنت | Hijo de la hija | — |
| relationship.daughter_of_daughter | Daughter's daughter | بنت البنت | Hija de la hija | — |
| relationship.father | Father | أب | Padre | — |
| relationship.mother | Mother | أم | Madre | — |
| relationship.grandfather | Grandfather | جد | Abuelo paterno | — |
| relationship.maternal_grandfather | Maternal grandfather (mother's father) | جد لأم | Abuelo materno | — |
| relationship.paternal_grandmother | Paternal grandmother | جدة لأب | Abuela paterna | — |
| relationship.maternal_grandmother | Maternal grandmother | جدة لأم | Abuela materna | — |
| relationship.husband | Husband | زوج | Esposo | Marido |
| relationship.wife | Wife | زوجة | Esposa | Mujer |
| relationship.brother | Full brother | أخ شقيق | Hermano germano | Hermano carnal |
| relationship.sister | Full sister | أخت شقيقة | Hermana germana | Hermana carnal |
| relationship.paternal_brother | Half-brother (same father) | أخ لأب | Hermano consanguíneo | Medio hermano por parte de padre |
| relationship.paternal_sister | Half-sister (same father) | أخت لأب | Hermana consanguínea | Media hermana por parte de padre |
| relationship.maternal_brother | Half-brother (same mother) | أخ لأم | Hermano uterino | Medio hermano por parte de madre |
| relationship.maternal_sister | Half-sister (same mother) | أخت لأم | Hermana uterina | Media hermana por parte de madre |
| relationship.son_of_brother | Full brother's son | ابن الأخ الشقيق | Hijo del hermano germano | — |
| relationship.son_of_paternal_brother | Half-brother's son (same father) | ابن الأخ لأب | Hijo del hermano consanguíneo | — |
| relationship.uncle | Paternal uncle (father's full brother) | عم شقيق | Tío paterno germano | — |
| relationship.paternal_uncle | Paternal uncle (father's half-brother) | عم لأب | Tío paterno consanguíneo | — |
| relationship.son_of_uncle | Son of father's full brother | ابن العم الشقيق | Hijo del tío paterno germano | — |
| relationship.son_of_paternal_uncle | Son of father's half-brother | ابن العم لأب | Hijo del tío paterno consanguíneo | — |
| relationship.paternal_aunt | Paternal aunt (father's full sister) | عمة (أخت الأب الشقيقة) | Tía paterna | — |
| relationship.maternal_uncle | Maternal uncle (mother's full brother) | خال (أخو الأم الشقيق) | Tío materno | — |
| relationship.maternal_aunt | Maternal aunt (mother's full sister) | خالة (أخت الأم الشقيقة) | Tía materna | — |
| bequest.label | Obligatory bequest | الوصية الواجبة | Legado obligatorio | Testamento obligatorio |
| radd (proof, table) | Radd / remainder returned | الرد | Radd | Devolución del remanente |
| awl (proof, table) | Awl | العول | Awl | Reducción proporcional |
| school.hanafi / maliki / shafii / hanbali / jafari | School names | الحنفي … | Hanafí / Malikí / Shafií / Hanbalí / Yafarí | — |
| the word "School" | School of law | مذهب | Escuela | Escuela jurídica |
| comparison.same_in_all_schools | Same result in all four Sunni schools | — | Mismo resultado en las cuatro escuelas suníes | — |

General inheritance wording:

| English | Proposed Spanish | Alternative |
|---|---|---|
| Heir | Heredero | — |
| Deceased | Persona fallecida | Causante |
| Estate | Herencia | Caudal hereditario |
| Share | Parte | Cuota |
| Debts | Deudas | — |

Points to look at closely:
- **Siblings.** *Germano*, *consanguíneo* and *uterino* are the exact legal words and mirror the French wording already in use. The alternative is plainer but longer, and hard to combine into labels such as "son of the half-brother".
- **Obligatory bequest.** It must never become *legítima*, the forced share in Spanish civil law.
- **Half-siblings.** *Hermanastro* is a step-brother and is never used.

## Q2. Publish once confirmed?

Recommended: yes, with `review: "pending"` so the Beta label shows, default currency EUR and own name Español.

## Owner decision (2026-12-29)

- Q1: the terms are confirmed as proposed (the **Proposed** column of both tables, not the Alternative column).
- Q2: publish with the Beta label (`review: "pending"`).

The block is lifted. The story continues in its `spec-19-*` file.
