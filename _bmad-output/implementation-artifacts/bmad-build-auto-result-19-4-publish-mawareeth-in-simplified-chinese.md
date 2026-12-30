---
status: superseded
---

# BMad Build Auto Result

Story: 19.4 Use Mawareeth in Simplified Chinese

Status: blocked
Blocking condition: owner confirmation of the Simplified Chinese fiqh terms

The same gate as stories 18.2 to 18.5 (`epic-18-context.md`: terms are AI-proposed and owner-confirmed before publication). The terms are AI-drafted from general knowledge and have not been checked by a native speaker. The Arabic comes from `i18n/terms/ar.json`.

## Q1. Relationship and fiqh terms

| Key | English | Arabic (existing) | Proposed Simplified Chinese | Alternative |
|---|---|---|---|---|
| relationship.son | Son | ابن | 儿子 | — |
| relationship.daughter | Daughter | بنت | 女儿 | — |
| relationship.son_of_son | Son's son | ابن الابن | 孙子 | 儿子之子 |
| relationship.daughter_of_son | Son's daughter | بنت الابن | 孙女 | 儿子之女 |
| relationship.son_of_son_of_son | Son's son's son | ابن ابن الابن | 曾孙 | 孙子之子 |
| relationship.daughter_of_son_of_son | Son's son's daughter | بنت ابن الابن | 曾孙女 | 孙子之女 |
| relationship.son_of_daughter | Daughter's son | ابن البنت | 外孙 | 女儿之子 |
| relationship.daughter_of_daughter | Daughter's daughter | بنت البنت | 外孙女 | 女儿之女 |
| relationship.father | Father | أب | 父亲 | — |
| relationship.mother | Mother | أم | 母亲 | — |
| relationship.grandfather | Grandfather | جد | 祖父 | 爷爷 |
| relationship.maternal_grandfather | Maternal grandfather (mother's father) | جد لأم | 外祖父 | 外公 |
| relationship.paternal_grandmother | Paternal grandmother | جدة لأب | 祖母 | 奶奶 |
| relationship.maternal_grandmother | Maternal grandmother | جدة لأم | 外祖母 | 外婆 |
| relationship.husband | Husband | زوج | 丈夫 | — |
| relationship.wife | Wife | زوجة | 妻子 | — |
| relationship.brother | Full brother | أخ شقيق | 同父同母兄弟 | 全血缘兄弟 |
| relationship.sister | Full sister | أخت شقيقة | 同父同母姐妹 | 全血缘姐妹 |
| relationship.paternal_brother | Half-brother (same father) | أخ لأب | 同父异母兄弟 | — |
| relationship.paternal_sister | Half-sister (same father) | أخت لأب | 同父异母姐妹 | — |
| relationship.maternal_brother | Half-brother (same mother) | أخ لأم | 同母异父兄弟 | — |
| relationship.maternal_sister | Half-sister (same mother) | أخت لأم | 同母异父姐妹 | — |
| relationship.son_of_brother | Full brother's son | ابن الأخ الشقيق | 同父同母兄弟之子 | — |
| relationship.son_of_paternal_brother | Half-brother's son (same father) | ابن الأخ لأب | 同父异母兄弟之子 | — |
| relationship.uncle | Paternal uncle (father's full brother) | عم شقيق | 父亲的同父同母兄弟 | 叔伯（全血缘） |
| relationship.paternal_uncle | Paternal uncle (father's half-brother) | عم لأب | 父亲的同父异母兄弟 | 叔伯（同父异母） |
| relationship.son_of_uncle | Son of father's full brother | ابن العم الشقيق | 父亲的同父同母兄弟之子 | 堂兄弟（全血缘叔伯之子） |
| relationship.son_of_paternal_uncle | Son of father's half-brother | ابن العم لأب | 父亲的同父异母兄弟之子 | 堂兄弟（同父异母叔伯之子） |
| relationship.paternal_aunt | Paternal aunt (father's full sister) | عمة (أخت الأب الشقيقة) | 姑母 | 姑姑 |
| relationship.maternal_uncle | Maternal uncle (mother's full brother) | خال (أخو الأم الشقيق) | 舅父 | 舅舅 |
| relationship.maternal_aunt | Maternal aunt (mother's full sister) | خالة (أخت الأم الشقيقة) | 姨母 | 姨妈 |
| bequest.label | Obligatory bequest | الوصية الواجبة | 强制遗赠 | 义务遗嘱 |
| radd (proof, table) | Radd / remainder returned | الرد | 余额返还 | 拉德（الرد 的音译） |
| awl (proof, table) | Awl | العول | 份额递减 | 奥勒（العول 的音译） |
| school.hanafi / maliki / shafii / hanbali / jafari | School names | الحنفي … | 哈乃斐 / 马立克 / 沙斐仪 / 罕百里 / 贾法里 | — |
| the word "School" | School of law | مذهب | 教法学派 | 学派 |
| comparison.same_in_all_schools | Same result in all four Sunni schools | — | 四个逊尼派教法学派结果相同 | — |

General inheritance wording:

| English | Proposed Simplified Chinese | Alternative |
|---|---|---|
| Heir | 继承人 | — |
| Deceased | 被继承人 | 亡人 |
| Estate | 遗产 | — |
| Share | 份额 | — |
| Debts | 债务 | — |

Points to look at closely:
- **Grandchildren.** 孙子 and 外孙 already tell a son's child from a daughter's child, so the short everyday words are exact.
- **Radd and awl.** Chinese has no single settled word for either. The proposal describes what happens (the remainder is returned; the shares are reduced in proportion).
- **Obligatory bequest.** It must never become 必留份, the reserved share in Chinese civil law.
- **Deceased.** 被继承人 is the Civil Code word. 亡人 is common among Chinese Muslims.

## Q2. Publish once confirmed?

Recommended: yes, with `review: "pending"` so the Beta label shows, default currency CNY and own name 简体中文.

## Owner decision (2026-12-29)

- Q1: the terms are confirmed as proposed (the **Proposed** column of both tables, not the Alternative column).
- Q2: publish with the Beta label (`review: "pending"`).

The block is lifted. The story continues in its `spec-19-*` file.
