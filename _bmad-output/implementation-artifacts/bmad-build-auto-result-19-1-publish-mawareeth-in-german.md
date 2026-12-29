---
status: superseded
---

# BMad Build Auto Result

Story: 19.1 Use Mawareeth in German

Status: blocked
Blocking condition: owner confirmation of the German fiqh terms

The same gate as stories 18.2 to 18.5 (`epic-18-context.md`: terms are AI-proposed and owner-confirmed before publication). The terms are AI-drafted from general knowledge and have not been checked by a native speaker. The Arabic comes from `i18n/terms/ar.json`.

## Q1. Relationship and fiqh terms

| Key | English | Arabic (existing) | Proposed German | Alternative |
|---|---|---|---|---|
| relationship.son | Son | ابن | Sohn | — |
| relationship.daughter | Daughter | بنت | Tochter | — |
| relationship.son_of_son | Son's son | ابن الابن | Sohn des Sohnes | Enkel (über den Sohn) |
| relationship.daughter_of_son | Son's daughter | بنت الابن | Tochter des Sohnes | Enkelin (über den Sohn) |
| relationship.son_of_son_of_son | Son's son's son | ابن ابن الابن | Sohn des Sohnes des Sohnes | — |
| relationship.daughter_of_son_of_son | Son's son's daughter | بنت ابن الابن | Tochter des Sohnes des Sohnes | — |
| relationship.son_of_daughter | Daughter's son | ابن البنت | Sohn der Tochter | — |
| relationship.daughter_of_daughter | Daughter's daughter | بنت البنت | Tochter der Tochter | — |
| relationship.father | Father | أب | Vater | — |
| relationship.mother | Mother | أم | Mutter | — |
| relationship.grandfather | Grandfather | جد | Großvater väterlicherseits | — |
| relationship.maternal_grandfather | Maternal grandfather (mother's father) | جد لأم | Großvater mütterlicherseits | — |
| relationship.paternal_grandmother | Paternal grandmother | جدة لأب | Großmutter väterlicherseits | — |
| relationship.maternal_grandmother | Maternal grandmother | جدة لأم | Großmutter mütterlicherseits | — |
| relationship.husband | Husband | زوج | Ehemann | — |
| relationship.wife | Wife | زوجة | Ehefrau | — |
| relationship.brother | Full brother | أخ شقيق | Vollbruder | Leiblicher Bruder |
| relationship.sister | Full sister | أخت شقيقة | Vollschwester | Leibliche Schwester |
| relationship.paternal_brother | Half-brother (same father) | أخ لأب | Halbbruder väterlicherseits | — |
| relationship.paternal_sister | Half-sister (same father) | أخت لأب | Halbschwester väterlicherseits | — |
| relationship.maternal_brother | Half-brother (same mother) | أخ لأم | Halbbruder mütterlicherseits | — |
| relationship.maternal_sister | Half-sister (same mother) | أخت لأم | Halbschwester mütterlicherseits | — |
| relationship.son_of_brother | Full brother's son | ابن الأخ الشقيق | Sohn des Vollbruders | — |
| relationship.son_of_paternal_brother | Half-brother's son (same father) | ابن الأخ لأب | Sohn des Halbbruders väterlicherseits | — |
| relationship.uncle | Paternal uncle (father's full brother) | عم شقيق | Vollbruder des Vaters | Onkel väterlicherseits |
| relationship.paternal_uncle | Paternal uncle (father's half-brother) | عم لأب | Väterlicher Halbbruder des Vaters | — |
| relationship.son_of_uncle | Son of father's full brother | ابن العم الشقيق | Sohn des Vollbruders des Vaters | — |
| relationship.son_of_paternal_uncle | Son of father's half-brother | ابن العم لأب | Sohn des väterlichen Halbbruders des Vaters | — |
| relationship.paternal_aunt | Paternal aunt (father's full sister) | عمة (أخت الأب الشقيقة) | Vollschwester des Vaters | Tante väterlicherseits |
| relationship.maternal_uncle | Maternal uncle (mother's full brother) | خال (أخو الأم الشقيق) | Vollbruder der Mutter | Onkel mütterlicherseits |
| relationship.maternal_aunt | Maternal aunt (mother's full sister) | خالة (أخت الأم الشقيقة) | Vollschwester der Mutter | Tante mütterlicherseits |
| bequest.label | Obligatory bequest | الوصية الواجبة | Pflichtvermächtnis | Obligatorisches Vermächtnis |
| radd (proof, table) | Radd / remainder returned | الرد | Radd | Rückverteilung |
| awl (proof, table) | Awl | العول | Awl | Anteilskürzung |
| school.hanafi / maliki / shafii / hanbali / jafari | School names | الحنفي … | Hanafitisch / Malikitisch / Schafiitisch / Hanbalitisch / Dschafaritisch | — |
| the word "School" | School of law | مذهب | Rechtsschule | Madhhab |
| comparison.same_in_all_schools | Same result in all four Sunni schools | — | Gleiches Ergebnis in allen vier sunnitischen Rechtsschulen | — |

General inheritance wording:

| English | Proposed German | Alternative |
|---|---|---|
| Heir | Erbe (plural Erben) | Erbberechtigte Person |
| Deceased | Verstorbene Person | Erblasser |
| Estate | Nachlass | Erbmasse |
| Share | Anteil | Erbteil |
| Debts | Schulden | Nachlassverbindlichkeiten |

Points to look at closely:
- **Obligatory bequest.** *Pflichtvermächtnis* must never become *Pflichtteil*, which is the forced share in German civil law. The explanatory texts say it is a fiqh rule and not the *Pflichtteil*.
- **Uncles and aunts.** The labels say "full brother of the father" because *Onkel* cannot tell the full brother from the half-brother, and that changes the shares.
- **Half-siblings.** *Stiefbruder* and *Stiefschwester* are step-relatives with no blood tie and are never used.

## Q2. Publish once confirmed?

Recommended: yes, with `review: "pending"` so the Beta label shows, default currency EUR and own name Deutsch.

## Owner decision (2026-12-29)

- Q1: the terms are confirmed as proposed (the **Proposed** column of both tables, not the Alternative column).
- Q2: publish with the Beta label (`review: "pending"`).

The block is lifted. The story continues in its `spec-19-*` file.
