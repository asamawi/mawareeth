# Jordan go-live review sheet

Prepared 2026-12-24 for the owner's review of `presets/jo/2019-06-02.toml`. Every "Suggested" answer is AI research; only the ticks and dates record the owner's decisions.

**Status, 2026-12-24:** on the owner's instruction, the suggested option was ticked for items 1 to 18 and dated 2026-12-24. Two items were then settled separately:

- **Item 3, decided:** the owner accepted the Iftaa Department's copy of Law 15 of 2019 as the official text for Beta. The owner confirmed reading the articles listed in item 3, and arts. 282 and 284, there on 2026-12-24. That is the date for the go-live checks.
- **Item 10, decided:** the owner chose to follow the Iftaa Department. Its current text points to method B, so B is ticked in place of "ask a court or lawyer first". The owner confirmed B on 2026-12-24, knowing it makes the app refuse some families. That is a reading of the wording: the Iftaa pages I read have no worked example.

"Cases the app does not ask about": the owner accepted all three for Beta on 2026-12-24, with a notice line saying the result is for Muslim families. When this sheet was committed, nothing had been built or registered.

## Summary

**Don't register the current file: it gives wrong shares.** It is labelled Law 15 of 2019, but it was built from a website that shows the 2010 text. Parliament changed 57 articles in 2019, and several of the changes affect inheritance.

| Problem | Example | The file gives | The 2019 law gives | Item |
|---|---|---|---|---|
| The spouse now shares in the surplus | Wife and daughter | 1/8, 7/8 | **1/5, 4/5** | 6 |
| Distant kin now share equally, male and female | Daughter's son and daughter's daughter | 2/3, 1/3 | **1/2, 1/2** | 7 |
| A grandson left with nothing still gets the bequest (not a 2019 change) | Husband, mother, two daughters, a dead son's son | Grandson 0 | **Grandson 7/36** | 11 |

- **Deaths before 2 July 2019 fall under earlier laws.** The app never asks when the person died (item 2).
- **The bequest method probably needs to change.** The file gives the grandchildren their father's whole share. The text the Iftaa Department publishes reads as giving them only their part of it (item 10). That method also makes the app refuse some families.
- **The apostate puzzle is solved.** Art. 281(c) says a Muslim inherits from an apostate, not that an apostate inherits (item 15).
- **Three rules marked as Hanafi gaps are settled by the law:** items 4, 8 and 9. No share changes.
- **Two fixes need new engine values** (items 6 and 7). Items 10 and 11 only need existing ones.
- **Most need your judgement:** 1, 2, 3, 10, 12, 15 and 18.

## Sources

| Source | Used for |
|---|---|
| [Iftaa Department, Law 15 of 2019](https://www.aliftaa.jo/content/205/%D9%82%D8%A7%D9%86%D9%88%D9%86-%D8%A7%D9%84%D8%A3%D8%AD%D9%88%D8%A7%D9%84-%D8%A7%D9%84%D9%80%D8%B4%D8%AE%D8%B5%D9%80%D9%8A%D8%A9-%D8%A7%D9%84%D8%A3%D8%B1%D8%AF%D9%86%D9%8A-%D8%B1%D9%82%D9%85--15--%D9%84%D8%B9%D8%A7%D9%85-2019), supplied by the owner on 2026-12-24 | **The 2019 text on a government site.** Read the articles here. It is a web copy, not the gazette |
| [Law 15 of 2019, edition by Muawiya al-Nabulsi, assistant judge at the Salt Sharia Court, 2019](https://archive.org/download/ofsv5/ofsv5.pdf) | **The 2019 text.** It also reprints a memo and a 2010-to-2019 comparison table that it credits to the technical office of the Supreme Sharia Court. **Not an official copy** |
| [jordanianlaw.com](https://jordanianlaw.com/?p=3636) | The source behind our file. **Its page is titled 2019 but shows the 2010 text** |
| [Chief Justice Department PDF](https://www.sjd.gov.jo/ebv4.0/root_storage/ar/eb_list_page/a7walsha5seye.pdf), read from an archived copy | An official copy of the older Law 36 of 2010. It confirms which wording is old |
| [Palestine Ahliya University article, 2025](https://journal.paluniv.edu.ps/index.php/journal/article/view/210) | Independently quotes the 2019 wording of art. 312 |
| Iftaa Department: [fatwa 845](https://www.aliftaa.jo/fatwa/845), [article 5878](https://aliftaa.jo/ArticlePrint.aspx?ArticleId=5878) and [2019 mufti exam answers](https://www.aliftaa.jo/ShowContent.aspx?Id=215) | How the bequest is calculated (item 10) |
| [2017 study by Jordanian academics](https://journals.ekb.eg/article_37315_d90eccfe5e048d9b19d2bf42518d0a72.pdf) | The 1976 wording of the bequest article, and worked examples based on it |

**Not found:** Official Gazette no. 5578 itself. The Chief Justice Department and Legislation Bureau sites didn't respond.

**The Iftaa copy agrees with the 2019 edition.** I compared arts. 279 to 327. The only differences are spelling, layout and a few small wording slips that change no rule. Arts. 279(d), 310, 312 and 327 have the 2019 wording in both.

**About the Arabic:** the quotations use the cleaner digital copy where the wording is unchanged. A script compared them with the 2019 edition, and only spelling and layout differed. Arts. 310, 312, 327 and the reworded parts of arts. 279 and 281 come from the 2019 edition.

**Amendments since 2019:** one search found none affecting inheritance. That doesn't prove there are none.

## How to fill this in

For each item, open the text, read the article, then tick one option (`[x]`) and write the date. The date must be the day you read it. The suggested option is in bold.

The examples are real output from the engine with the current file, unless a line says otherwise. Shares follow the order in which the family is listed.

---

## A. The version

### 1. Effective date, and the date of the new file: your judgement needed

- **File says:** 2019-06-02, the day the law was published.
- **Evidence:** the law sets no start date, so the Constitution's general rule applies (art. 93): 30 days after publication. The court memo works this out as **2 July 2019**.
- **Effect:** the date appears as the version label on results, saved cases and PDFs. CI forbids editing a merged version file, so the corrections need a new file with a different date anyway. This date solves both.
- **Suggested:** a new file dated 2019-07-02. The old file stays unregistered.

**Decision:**

- [x] **New file dated 2019-07-02 (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-24

### 2. Deaths before 2 July 2019: your judgement needed

> **Art. 327:** على الرغم مما ورد في المادة (326) من هذا القانون، لا تسري أحكام هذا القانون على حوادث الوفاة السابقة على تاريخ نفاذه وإن لم يقترن بها حكم أو قرار وتسري عليها التشريعات النافذة وقت الوفاة.

- **The law:** it doesn't apply to deaths before it took effect, even if the case is still open. Those follow the law in force on the day of death.
- **The app:** it never asks for the date of death. For an earlier death it would show the wrong law's shares with no warning. Families often divide an estate years later, so this will happen.
- **Suggested:** ask whether the person died on or after 2 July 2019, and show no shares if not. A notice alone is weaker, because the numbers would still be wrong.

**Decision:**

- [x] **Add the question and refuse earlier deaths (suggested)**
- [ ] Launch with a clear notice, add the question later
- [ ] Change: ____________________

**Date:** 2026-12-24

### 3. Text and article numbers: your judgement needed

- **Evidence:** the article numbers in the file match the 2019 edition. The numbering didn't change from 2010, but the wording did.
- **New evidence, 2026-12-24:** the [Iftaa Department's copy](https://www.aliftaa.jo/content/205/%D9%82%D8%A7%D9%86%D9%88%D9%86-%D8%A7%D9%84%D8%A3%D8%AD%D9%88%D8%A7%D9%84-%D8%A7%D9%84%D9%80%D8%B4%D8%AE%D8%B5%D9%80%D9%8A%D8%A9-%D8%A7%D9%84%D8%A3%D8%B1%D8%AF%D9%86%D9%8A-%D8%B1%D9%82%D9%85--15--%D9%84%D8%B9%D8%A7%D9%85-2019) has the same numbers and the same rules. It is a government source, so it is much stronger than the edition alone.
- **Still missing:** the gazette itself. The go-live rules ask for a check against official evidence without saying which kind.
- **Suggested when you decided:** get Gazette no. 5578 of 2 June 2019 (the law starts on page 3181), or the current PDF from the Chief Justice Department.
- **Suggested now:** accept the Iftaa copy as the official text for Beta, and confirm against the gazette when you can get it. Read at least arts. 279, 281, 290, 291, 296, 301 to 312, 325 and 327.

**Decision:**

- [ ] Wait for the official text before registering (the first decision, replaced the same day)
- [x] **Accept the Iftaa Department's copy as the official text for Beta (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-24

---

## B. The rules that decide shares

### 4. The grandfather with siblings (`grandfather_with_siblings = "by_siblings_present"`, `akdariyya = false`)

> **Art. 290:** أ- الجد كالأب في حالاته الثلاث إلا أنه يحجب بوجود الأب، فأما إن اجتمع مع الأخوة والأخوات لأبوين أو لأب كان له حالتان:
>
> 1-أن يقاسمهم كأخ إن كانوا ذكورا فقط، أو ذكورا وإناثا، أو إناثا عصبن مع الفرع الوارث من الإناث.
>
> 2-أن يأخذ الباقي بعد أصحاب الفروض بطريق التعصيب إذا كان مع أخوات لم يعصبن بالذكور، أو مع الفرع الوارث من الإناث.
>
> ب- على أنه إذا كانت المقاسمة أو الإرث بالتعصيب على الوجه المتقدم تحرم الجد من الإرث أو تنقصه عن السدس اعتبر صاحب فرض بالسدس.
>
> ج- لا يعتبر في المقاسمة من كان محجوبا من الأخوة أوالأخوات لأب.

| Family | Result | Why |
|---|---|---|
| Grandfather, brother | 1/2, 1/2 | He shares as a brother |
| Grandfather, brother, sister | 2/5, 2/5, 1/5 | The same |
| Grandfather, sister | 1/2, 1/2 | She takes her fixed share, he takes the rest |
| Grandfather, daughter, sister | 1/3, 1/2, 1/6 | The daughter makes the sister a residuary heir, so he shares with her |
| Grandfather, six brothers | 1/6, then 5/36 each | Never less than 1/6 |
| Husband, mother, grandfather, sister | 1/3, 2/9, 1/9, 1/3 | He gets the 1/6 minimum, then all shares are reduced |

- **Case reading:** the article sets out two cases by which siblings are present. It never says "whichever is better for him". This supports your decision of 2026-12-20.
- **Akdariyya:** the last family is the akdariyya family. Art. 290 already gives the answer, with no pooling of shares, so cite it instead of calling this a Hanafi gap.
- **Please check one case:** grandfather, full sister and paternal brother gives 1/4, 1/2, 1/4. The article doesn't address that mix directly.
- **Suggested:** approve both values, and cite art. 290 for akdariyya.

**Decision:**

- [x] **Approve both, cite art. 290 for akdariyya (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-24

### 5. Full siblings share with maternal siblings (`mushtaraka = true`)

> **Art. 296:** للأخوة لأم والأخوات لأم اربعة أحوال:-
>
> أ-السدس إذا كان واحدا ذكرا كان أو أنثى.
>
> ب-الثلث للاثنين فأكثر ذكورهم وإناثهم في القسمة سواء.
>
> ج-يحجبون مع الفرع الوارث مطلقا والأصل الوارث المذكر.
>
> د- يشارك الأخ الشقيق أو الأخوة الأشقاء (بالانفراد أو مع أخت شقيقة أو أكثر) الأخوة والأخوات لأم إذا كانوا اثنين فأكثر في الثلث وذلك إذا استغرقت الفروض التركة، ذكورهم وإناثهم في القسمة سواء.

- **Example:** husband, mother, two maternal brothers, full brother, full sister: 1/2, 1/6, then 1/12 each.
- **Also checked:** a paternal brother gets nothing in this family, and a full sister without a full brother keeps her own fixed share. Paragraph (d) names only full brothers, with or without full sisters.
- **Suggested:** approve.

**Decision:**

- [x] **Approve (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-24

### 6. The surplus, and the spouse (`spouse_radd = "before_distant_kin"`, `radd_position = "radd"`): wrong shares

> **Art. 312, 2019:** إذا لم تستغرق الفروض التركة ولم يوجد عصبة من النسب رد الباقي على أصحاب الفروض بنسبة فروضهم بمن فيهم الحي من الزوجين.

> **Art. 312, 2010 (replaced):** إذا لم تستغرق الفروض التركة ولم يوجد عصبة من النسب رد الباقي على أصحاب الفروض بنسبة فروضهم باستثناء الزوجين فإنه لا يرد على أحدهما إلا إذا لم يوجد أحد أصحاب الفروض النسبية.

- **The change:** in 2010 the surplus excluded the spouse unless no blood heir with a fixed share remained. Since 2019 it goes to **all** fixed-share heirs in proportion, **including the surviving spouse**.

| Family | The file gives | The 2019 law gives |
|---|---|---|
| Wife, daughter | 1/8, 7/8 | **1/5, 4/5** |
| Husband, daughter | 1/4, 3/4 | **1/3, 2/3** |
| Wife, mother | 1/4, 3/4 | **3/7, 4/7** |
| Husband, mother | 1/2, 1/2 | **3/5, 2/5** |
| Wife, mother, daughter | 1/8, 7/32, 21/32 | **3/19, 4/19, 12/19** |
| Wife alone | 1 | 1 |
| Wife, daughter's son | 1, 0 | 1, 0 |

- **The last row:** art. 301 lets distant kin inherit only when there is no fixed-share heir, and a spouse is one. So the spouse still takes everything. The 2025 article reads it the same way.
- **The engine:** no existing value does both. `included` shares the surplus correctly but gives the daughter's son 3/4 in the last row. A new value is needed. The 2019 column comes from the engine with `included`, except the last row, which is the current file's result.
- **Suggested:** add the new value and use it.

**Decision:**

- [x] **Include the spouse, ahead of distant kin (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-24

### 7. Distant kin (`distant_kin = "ranked_classes"`): wrong shares

> **Art. 310, 2019:** ذوو الأرحام ذكورهم وإناثهم في القسمة سواء.

> **Art. 310, 2010 (replaced):** يكون للذكر مثل حظ الأنثيين في توريث ذوي الأرحام.

> **Art. 301, opening:** ذوو الأرحام لا يرثون إلا عند عدم أصحاب الفروض والعصبات وهم أربعة أصناف مقدم بعضها على بعض في الإرث حسب الترتيب التالي:-

> **Art. 302:** أ- الصنف الأول من ذوي الأرحام أولاهم بالميراث أقربهم درجة إلى المتوفى.
>
> ب- إذا تساووا في الدرجة فولد صاحب الفرض أولى من ولد ذي الرحم.
>
> ج- إذا كانوا جميعا أولاد صاحب فرض أو لم يكن فيهم ولد صاحب فرض اشتركوا في الإرث.

> **Art. 305:** إذا انفرد في الفئة الأولى من فئات الصنف الرابع من ذوي الأرحام المبينة في هذا القانون قرابة الأب وهم أعمام المتوفى لأم وعماته مطلقا أو قرابة الأم وهم أخوال المتوفى وخالاته مطلقا قدم أقواهم قرابة فمن كان لأبوين فهو أولى ممن كان لأحدهما ومن كان لأب فهو أولى ممن كان لأم وإن تساووا في قوة القرابة اشتركوا في الإرث وعند اجتماع الفريقين يكون الثلثان لقرابة الأب والثلث لقرابة الأم ويقسم نصيب كل فريق على النحو المتقدم.

- **The change:** males used to take double. Since 2019, males and females share **equally**.

| Family | The file gives | The 2019 law gives |
|---|---|---|
| Daughter's son, daughter's daughter | 2/3, 1/3 | **1/2, 1/2** |
| Maternal uncle, maternal aunt | 2/3, 1/3 | **1/2, 1/2** |
| Paternal aunt, maternal uncle, maternal aunt | 2/3, 2/9, 1/9 | **2/3, 1/6, 1/6** |
| Paternal aunt, maternal uncle | 2/3, 1/3 | 2/3, 1/3 |
| Mother's father, daughter's son | 0, 1 | 0, 1 |

- **Still right:** the order of the four classes, and the split of 2/3 to the father's side and 1/3 to the mother's.
- **Relatives:** all six distant relatives the app offers are in the correct class. Class 3, siblings' descendants such as a sister's children, can't be entered.
- **The engine:** it has no value for ranked classes with equal shares, so one must be added. I worked out the 2019 column by hand.
- **Suggested:** add the new value and cite arts. 301 to 310.

**Decision:**

- [x] **Ranked classes with equal shares (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-24

### 8. The father excludes his mother (`father_blocks_his_mother = true`): citation needs correcting

> **Art. 291:** للجدات حالتان:-
>
> أ-السدس سواء كانت الجدة لأم أو لأب واحدة كانت أو أكثر.
>
> ب-يحجبن بالأم جميعا وتحجب الجدة الأبوية بالأب وبالجد العاصب إذا كانت أصلا له وتحجب الجدة البعيدة بالجدة القريبة.

- **File says:** Hanafi gap. Art. 291 paragraph (b) states it directly.
- **Example:** father and father's mother: 1, 0.
- **Suggested:** approve the value and cite art. 291.

**Decision:**

- [x] **Approve, cite art. 291 (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-24

### 9. The disputed Maliki case does not apply (`malikiyya_disputed = false`): citation needs correcting

- **File says:** Hanafi gap. The case is about brothers beside a grandfather, which art. 290 settles.
- **Suggested:** approve the value and cite art. 290.

**Decision:**

- [x] **Approve, cite art. 290 (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-24

---

## C. The obligatory bequest

> **Art. 279:** إذا توفي شخص وله أولاد ابن وقد مات ذلك الابن قبله أو معه وجب لأحفاده هؤلاء في ثلث تركته وصية بالمقدار والشروط التالية:-
>
> أ- تكون الوصية الواجبة بمقدار حصتهم مما يرثه أبوهم عن أصله المتوفى على فرض موت أبيهم إثر وفاة أصله المذكور على أن لا يتجاوز ذلك ثلث التركة.
>
> ب- لا يستحق الأحفاد وصية إن كانوا وارثين لأصل أبيهم جدا كان أو جدة إلا إذا استغرق أصحاب الفروض التركة.
>
> ج- لا يستحق الأحفاد وصية إن كان جدهم قد أوصى لهم أو أعطاهم في حياته بلا عوض مقدار ما يستحقونه بهذه الوصية الواجبة فإذا أوصى لهم أو أعطاهم أقل من ذلك وجبت تكملته وإن أوصى لهم بأكثر كان الزائد وصية اختيارية وإن أوصى لبعضهم فقد وجب للآخر بقدر نصيبه.
>
> د- تكون الوصية لأولاد الابن ولأولاد ابن الابن وإن نزل واحدا أو أكثر للذكر مثل حظ الأنثيين يحجب كل أصل فرعه دون فرع غيره ويأخذ كل فرع ما يستحقه من نصيب أصله فقط.
>
> ه- الوصية الواجبة مقدمة على الوصايا الاختيارية في الاستيفاء من ثلث التركة.

### 10. How the amount is calculated (`bequest_method = "two_pass"`): follow the Iftaa Department

Paragraph (a) gives the grandchildren "their share of what their father would inherit, supposing he died just after". There are two ways to calculate that:

- **Method A, in the file (`two_pass`):** the grandchildren get everything their father would have inherited.
- **Method B (`two_phase`, used for Morocco):** the father's inheritance is first divided among **his** heirs, such as his mother and wife. The grandchildren get only their own part.

| Family (the dead son left one child) | A gives the child | B gives the child |
|---|---|---|
| Wife, two sons, dead son's son | 7/24 | 35/144 |
| Husband, three sons, dead son's son | 3/16 | 5/32 |
| Three sons, dead son's **daughter** | 1/4 | 1/8 |
| Three sons, dead son's son | 1/4 | 1/4 |

For B, I assumed the deceased's spouse is the dead son's parent, the dead son left no wife, and his siblings are full siblings. In the last two families I also assumed his mother is dead.

**What the Iftaa Department says**

| Page | Wording | Points to |
|---|---|---|
| [Fatwa 845](https://www.aliftaa.jo/fatwa/845), 15 July 2010, main answer | "their father's share of the inheritance if he were alive" | A |
| The same page, note giving art. 279 "after the latest amendment", 2019 | "**their share of** what their father would inherit, supposing he died **just after**" | **B** |
| [Article 5878](https://aliftaa.jo/ArticlePrint.aspx?ArticleId=5878), by Mufti Ali al-Qadiri, added 11 February 2025 | The same 2019 wording. It says no fatwa may contradict the law | **B** |
| [Model answers to the 2019 mufti exam](https://www.aliftaa.jo/ShowContent.aspx?Id=215) | "their father's share of the inheritance if he were alive" | A |

- **The A wording is from a replaced law.** It is art. 182 of the 1976 law, as the 2017 study quotes it. The 2010 law already had the current paragraph (a), and the 2019 law kept it. The 2017 study's examples also rest on the 1976 wording.
- **The 2019 change also supports B.** Paragraph (d) went from "its parent's share" to "**what it is entitled to out of** its parent's share".
- **Result:** following the Iftaa Department's current text means method B.
- **What is still uncertain:** B is my reading of that text. None of these pages works through an example, and the 2019 exam answers still use the old wording. I found no court ruling either.
- **Recommended check, not a blocker:** ask a Jordanian Sharia court, a lawyer or the Iftaa Department what the third family above receives. 1/8 confirms B; 1/4 means A.

**What B changes in the app:**

- It asks about the dead son's own family, as it already does for Morocco.
- It refuses families it can't work out:
  - A parent of the deceased is alive but no husband or wife is, such as a mother, a son and a dead son's son.
  - The deceased left two or more wives.
  - The deceased's husband or wife isn't the dead son's parent.
  - The deceased left no husband or wife, but the dead son's other parent is alive.
  - The deceased left no husband or wife, and the dead son left only daughters and had half-siblings.

**Decision:**

- [ ] Ask a Jordanian court or lawyer first
- [ ] Method A
- [x] **Method B, following the Iftaa Department's current text (suggested)**

**Date:** 2026-12-24

**Optional confirmation received from:** ____________________

**Confirmation date:** __________

### 11. A grandson who inherits but is left with nothing (`bequest_excluded_if_heir = true`): wrong shares

- **The law:** paragraph (b) denies the bequest to grandchildren who are heirs, "**unless the fixed shares use up the estate**".
- **The file:** it leaves out that exception.

| Family | The file gives | With the exception |
|---|---|---|
| Husband, mother, two daughters, dead son's son | 3/13, 2/13, 4/13, 4/13, **0** | 29/156, 29/234, 29/117, 29/117, **7/36** |

- **The engine:** the value `if_share`, built for Egypt, does this. The right-hand column is its real output using method B from item 10, assuming the husband is the dead son's father and the dead son left no wife.
- **A family the app would refuse:** with the father, mother and two daughters, the grandson is also left with nothing, but method B can't work out that family (item 10).
- **Suggested:** use `if_share`.

**Decision:**

- [x] **Use `if_share` (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-24

### 12. Gifts made during life (`bequest_offsets = "credit_and_top_up"`): your judgement needed

- **The law:** paragraph (c) deducts what the grandfather left or gave "**to them**", meaning the grandchildren. If that is less than their due, it is topped up.
- **The file:** it also deducts gifts made to the dead son. The article doesn't mention those.
- **Example:** three sons and a dead son's son, with a gift of a tenth of the estate to the dead son. The file cuts the grandson from 1/4 to 3/20.
- **Suggested:** use `credit_own_and_top_up`, as Egypt does. Only gifts to the grandchildren count.

**Decision:**

- [x] **Count only gifts to the grandchildren (suggested)**
- [ ] Keep deducting gifts to the dead son
- [ ] Change: ____________________

**Date:** 2026-12-24

### 13. The other bequest rules

| Rule | Value | Article 279 |
|---|---|---|
| Who | Children of a dead **son** only | Opening and (d). A dead daughter's children get nothing |
| Generations | No limit through sons | (d), "however far down". The app stops at a son's son's son |
| Nearer excludes farther | Only their own descendants | (d) |
| Limit | One third of the estate | (a) |
| Division | Male takes double | (d) |
| Order | Before voluntary bequests | (e) |
| Son who died together with the deceased | Included | Opening, "before him or with him" |

- **Example:** wife, son, and a dead son's son and daughter: 1/12, 7/12, 2/9, 1/9. The third applies, so both methods give the same answer.
- **Suggested:** approve all.

**Decision:**

- [x] **Approve all (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-24

---

## D. Situations where the app gives no shares

For items 14 and 16, and for a difference of religion, the app asks or detects the situation and shows no numbers. You are confirming that refusing is acceptable for launch.

### 14. Unborn child, killing and deaths in unknown order

> **Art. 281:** أ- يحرم من الإرث من قتل مورثه عمدا عدوانا سواء أكان فاعلا أصليا أم شريكا أم متسببا شريطة أن يكون القاتل عند ارتكابه الفعل عاقلا بالغا.
>
> ب-لا توارث مع اختلاف الدين فلا يرث غير المسلم المسلم.
>
> ج-يرث المسلمُ المرتدَّ.

> **Art. 282:** إذا مات اثنان أو أكثر وكان بينهم توارث ولم يعرف أيهم مات أولا فلا استحقاق لأحدهم في تركة الآخر.

- **Unborn child:** I found no article in the inheritance part on reserving a share. Art. 325 would send this to the Hanafi opinion.
- **Killing:** paragraph (a) bars only an intentional, unlawful killer who was sane and adult. The app refuses every killing, which is cautious.
- **Unknown order:** neither inherits from the other.
- **Suggested:** approve refusing all three.

**Decision:**

- [x] **Approve refusing all three (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-24

### 15. Religion and apostasy: your judgement needed

- **Religion:** art. 281 paragraph (b), quoted above. The app asks whether the deceased and any heir follow different religions, and refuses if yes.
- **Apostasy:** the 2019 edition prints vowel marks in paragraph (c): "يرث المسلمُ المرتدَّ". The Iftaa copy has no vowel marks here. The marks make the Muslim the heir and the apostate the deceased, so it means **a Muslim inherits from an apostate**. The 2010 text had no vowel marks, which is why our research misread it.
- **In the app:** the religion question also covers this case. It refuses, although the law would let the Muslim heirs inherit. That is cautious, not wrong.
- **Suggested:** approve, and close the apostate blocker with this reading.

**Decision:**

- [x] **Approve, the religion question covers it (suggested)**
- [ ] Add a separate apostasy question first
- [ ] Change: ____________________

**Date:** 2026-12-24

### 16. Nobody left to inherit

> **Art. 284:** إذا لم يوجد وارث للميت ترد تركته المنقولة وغير المنقولة إلى وزارة الأوقاف والشؤون والمقدسات الإسلامية.

- **The law:** the estate goes to the Ministry of Awqaf. The app shows no shares and names no recipient.
- **When it applies:** rarely, because a lone spouse takes everything (item 6).
- **Suggested:** approve.

**Decision:**

- [x] **Approve (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-24

---

## E. Remaining points

### 17. Hanafi as the default School

> **Art. 325:** ما لا ذكر له في هذا القانون يرجع فيه إلى الراجح من مذهب أبي حنيفة فاذا لم يوجد حكمت المحكمة بأحكام الفقه الاسلامي الاكثر موافقة لنصوص هذا القانون.

- **Evidence:** the article names the preferred Hanafi opinion, then the Islamic jurisprudence closest to this law.
- **Effect:** if you approve items 4, 8 and 9, no rule in the file depends on it.
- **Suggested:** approve.

**Decision:**

- [x] **Approve (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-24

### 18. The notice users see: your judgement needed

- **Now:** "Personal Status Law 15 of 2019; where it is silent, the court applies the preferred Hanafi opinion."
- **Missing:** the start date. It matters more than the Hanafi rule, because it decides whether the result applies at all.
- **Suggested English:** "Personal Status Law 15 of 2019, for deaths on or after 2 July 2019; where it is silent, the court applies the preferred Hanafi opinion."
- **Suggested Arabic:** «قانون الأحوال الشخصية رقم 15 لسنة 2019، للوفيات الواقعة اعتبارًا من 2019/7/2؛ وفيما لا نص فيه تطبق المحكمة الراجح من مذهب أبي حنيفة.»
- The other languages would be updated to match.
- **Added on 2026-12-24:** the notice also says the result is for Muslim families (see "Cases the app does not ask about"). The exact wording is still to be written.

**Decision:**

- [x] **Use the suggested wording (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-24

---

## Cases the app does not ask about

These aren't on the current checklist, except the missing person. Please confirm you accept them for a Beta launch.

- **Missing heir:** arts. 246 to 253 cover missing persons, including when a court declares them dead. The app doesn't ask.
- **A relative who inherits twice:** under art. 300, a husband who is also his wife's paternal cousin inherits in both ways. The app can't record both.
- **Non-Muslim families:** Jordan has separate rules for Christian communities. I didn't research them. The app only asks whether religions differ, so a family that is entirely Christian would still get these shares.

**Decision:**

- [x] **Accept all three for Beta, and add a line to the notice (item 18) saying the result is for Muslim families**
- [ ] Change: ____________________

**Date:** 2026-12-24

---

## After your decisions

1. Add the two new engine values, for the surplus (item 6) and equal ranked classes (item 7), with tests and explanations in every language.
2. Add the date-of-death question (item 2).
3. Create the new version file with the corrected values and citations, including method B (item 10).
4. Rewrite the Jordan tests. They currently expect the 2010 shares.
5. Update the notice and the Jordan section of `presets/README.md`, which describe the old reading.
6. Record your decisions in the new checklist and close each blocker with its source.
7. Finish the shared work still marked open: Epic 14 retro item 58 (capacity test on both slots) and Epic 15 retro item 78 (before a bequest preset goes live). Their status may be out of date, since Morocco is already registered.
8. Register the version and open the pull request.

### Registry test

I ran the real go-live gate in a temporary folder with placeholder checks:

| File | Blockers | Result |
|---|---|---|
| Current file | Closed | **Accepted, although its shares are wrong.** The gate can't read the law |
| Current file | Open | Refused, 15 problems |
| Current file, no checks, as it stands today | Open | Refused, 40 problems |
| New file dated 2019-07-02, with items 4, 8, 9, 11 and 12 fixed | Closed | Accepted, listed as Beta |
| The same, with method B from item 10 | Closed | Accepted, listed as Beta |
| The same, with a new value for item 6 or 7 | Closed | Refused: the engine doesn't have those values yet |

The 27 Jordan tests for the file, the rules and the bequest pass, because they were written from the same 2010 text. I didn't run the citation, registry-gate, app-path, currency or 50-heir tests.

Jordan would launch as **Beta**. Your checks don't remove that label; only a qualified reviewer's sign-off does.

## Where each blocker is covered

| Blocker | Item |
|---|---|
| `effective-date-gazette-5578` | 1, 2 |
| `article-numbering-official-gazette` | 3 |
| `art-281c-apostate-inherits` | 15 |
| `art-279b-fixed-share-exhaust` | 11 |
| `art-312-lone-spouse-radd-ordering` | 6 |
| `art-279d-daughters-line-exclusion` | 13 |
| `art-290-case-reading` | 4 |
| `arts-301-310-class-membership` | 7 |
| `art-296d-mushtaraka` | 5 |
| `akdariyya-hanafi-gap` | 4 |
| `art-325-hanafi-gap-default` | 17 |
| `required-topics` | 14 to 16, and "Missing heir" |
| `derived-fixtures` | 6, 7, 10, 11 |
| `son-line-depth-vocabulary` | 13 |
| `notice-wording-owner-review` | 18 |
