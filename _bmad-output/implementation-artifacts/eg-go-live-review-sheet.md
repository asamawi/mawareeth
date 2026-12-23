# Egypt go-live review sheet

Prepared 2026-12-23 for the owner's review of `presets/eg/1946-08-01.toml`. Every "Suggested" answer is AI research; only the ticks and dates record the owner's check. An item counts only once you have read the article, ticked your decision and dated it.

**Status, 2026-12-23:** the owner accepted every suggested option and gave 2026-12-23 as the date for all 36 decisions.

## Summary

- **One rule is wrong and changes shares.** The file says full brothers don't share with maternal siblings. Article 10 says they do (item 5).
- **Four citations need correcting.** The file marks four rules as gaps filled from the Hanafi School. Articles 10, 22 and 25 settle all four (items 4, 5, 9, 10).
- **The other rule values match the law:** the grandfather, the surplus, distant kin and the obligatory bequest. The engine still applies the bequest wrongly in some families, as the next point shows.
- **Three bequest problems sit in the engine, not in the file:** a grandchild left with nothing (13), a gift to the dead parent (14) and a second death in the family (16). In each, the app can show wrong shares without a warning.
- **The date in the file is right**, but the file still needs replacing. CI forbids editing it, so the replacement needs another date (item 1).
- **The constitutional challenge is over.** The court rejected it on 8 May 2021, so the notice users see is out of date (items 22 and 25).
- **Most need your judgement:** 1, 13, 14, 15, 16, 19, 21 and 25.

## Sources

I found no government site with the text of these laws. The Arabic was checked against **scans of the Official Gazette pages**, hosted by Manshurat, an independent archive. The pages are official; the host is not.

| Source | Used for |
|---|---|
| [Law 77/1943, Gazette scan](https://manshurat.org/node/12494): الوقائع المصرية no. 92, 12 August 1943 | Inheritance articles |
| [Law 71/1946, Gazette scan](https://manshurat.org/node/12495): الوقائع المصرية no. 65, 1 July 1946 | Bequest articles, effective date |
| [Law 1/2000, Gazette scan](https://www.manshurat.org/node/27318): الجريدة الرسمية no. 4 bis, 29 January 2000 | Hanafi default |
| Unofficial web copies: [77/1943](https://www.mohamah.net/law/?p=47665), [a second copy](https://lawyeregypt.net/?p=5301), [71/1946](https://www.mohamah.net/law/?p=46900), [1/2000](https://ar.wikisource.org/wiki/قانون_رقم_1_لسنة_2000_-_مصر) | Digital text and comparison |
| Constitutional Court, case 216/30: [copy 1](https://qadaya.net/?p=12696), [copy 2](https://ahmedazimelgamel.blogspot.com/2021/06/76-71-1946.html) | Item 22 and the digital text of art. 76. Both copies are unofficial; the court's site was unreachable |
| [Law 219/2017](https://manshurat.org/en/node/22420) | Item 23. Unofficial text only |
| Dar al-Ifta fatwas, linked in each item | Known answers. Guidance, not law |

**How the Arabic was made:** a script copied it from the web copies, then applied 11 wording corrections that I read from the Gazette scans. They are listed at the end. Spelling such as hamzas was also normalised in the wills articles and Law 1/2000. The two web copies of Law 77/1943 share the same mistakes, so they count as one source.

**Not found:** the original explanatory memorandums of both laws. I saw only the parts of the wills memorandum quoted by Dar al-Ifta and the Constitutional Court.

## How to fill this in

For each item, open the Gazette scan, read the article, then tick one option (`[x]`) and write the date. The suggested option is in bold. A tick records your decision. The date records your own check, so it must be the day you read the article.

The examples are real output from the engine. "Current" means the current file. Everything else gives the same result with the current and the corrected file.

---

## A. The version

### 1. Effective date, and the date of the new file

> **Issuing art. 2, Law 71/1946 (Law 77/1943 has the same sentence):** على وزير العدل تنفيذ هذا القانون، ويعمل به بعد شهر من تاريخ نشره بالجريدة الرسمية.

- **File says:** 1946-08-01.
- **Evidence:** Law 71/1946 was published on 1 July 1946, so it applies from 1 August 1946. Dar al-Ifta gives the same date ([fatwa 3228](https://www.dar-alifta.org/ar/fatwa/details/12421)). Law 77/1943 was published on 12 August 1943 and has applied since about 12 September 1943. **The date is right.**
- **The conflict:** the file needs corrections (items 4, 5, 9 and 10), CI forbids editing it, and a second file can't have the same date.
- **Effect:** the date appears as the version label on results, saved cases and PDFs. It changes no share.

| Option | For | Against |
|---|---|---|
| **2017-12-31**, the day after Law 219/2017 was published | The inheritance law as last amended. The Algeria and Lebanon files are also named after an amending act | The label may suggest that these rules began in 2017. I took the publication date, 30 December 2017, from press reports, not the Gazette |
| **2000-03-01**, the start of Law 1/2000 | From this day all three cited laws apply. Dates read in the Gazette | Counting "a month from the day after 29 January" could also give 29 February |
| **1946-08-01, with a one-time CI exception** | Keeps the true date. The file was never registered, so no saved case uses it | Weakens a safety rule |
| A shifted date such as 1946-08-02 | Simple | Untrue. Not recommended |

- **Suggested:** 2017-12-31, with a comment in the file saying the bequest has applied since 1 August 1946. The old file stays unregistered.

**Decision:**

- [x] **New file dated 2017-12-31 (suggested)**
- [ ] New file dated 2000-03-01
- [ ] Keep 1946-08-01 through a one-time CI exception
- [ ] Change: ____________________

**Date:** 2026-12-23

### 2. Official texts and article numbers

- **Evidence:** every article the file cites exists under that number and covers that subject, in all three laws. The bequest gifts also rest on art. 76, not only art. 77 (item 14).
- **Suggested:** approve, accepting Gazette scans from an unofficial host as the official text.

**Decision:**

- [x] **Approved: the Gazette scans count as the official text (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-23

---

## B. The rules that decide shares

### 3. The grandfather with siblings (`grandfather_with_siblings = "by_siblings_present"`)

> **Art. 22, Law 77/1943:** إذا اجتمع الجد مع الإخوة والأخوات لأبوين أو لأب كانت له حالتان:
>
> الأولى: أن يقاسمهم كأخ إن كانوا ذكورا فقط أو ذكورا وإناثا أو إناثا عصبن مع الفرع الوارث من الإناث.
>
> الثانية: أن يأخذ الباقي بعد أصحاب الفروض بطريق التعصيب إذا كان مع أخوات لم يعصبن بالذكور أو مع الفرع الوارث من الإناث.
>
> على أنه إذا كانت المقاسمة أو الإرث بالتعصيب على الوجه المتقدم تحرم الجد من الإرث أو تنقصه عن السدس أعتبر صاحب فرض بالسدس ولا يعتبر في المقاسمة من كان محجوبا من الإخوة أو الأخوات لأب.

- **File says:** two cases, as you decided on 2026-12-12. He shares as a brother when the siblings inherit as residuaries. Otherwise he takes what the sisters' fixed shares leave. He never gets less than a sixth.
- **Evidence:** the words match this reading. The article never offers him "the better of" two results.

| Family | Result |
|---|---|
| Grandfather, brother | 1/2, 1/2 |
| Grandfather, brother, sister | 2/5, 2/5, 1/5 |
| Grandfather, two sisters | 1/3, 1/3, 1/3 |
| Grandfather, six brothers (the sixth applies) | 1/6, 5/36, 5/36, 5/36, 5/36, 5/36, 5/36 |
| Daughter, grandfather, sister | 1/2, 1/3, 1/6 |
| Grandfather, brother, paternal brother (blocked, not counted) | 1/2, 1/2, 0 |
| Grandfather, sister, paternal brother | 1/4, 1/2, 1/4 |

- **Could not verify:** the last row. The sister takes her half, then the grandfather and the paternal brother split the rest. The words "ذكورا وإناثا" could also be read as all three sharing together. I found no memorandum, ruling or fatwa on it.
- **Suggested:** approve.

**Decision:**

- [x] **Approved (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-23

### 4. No akdariyya (`akdariyya = false`): citation needs correcting

- **File says:** gap in the law, filled from the Hanafi School.
- **Problem:** art. 22, quoted above, settles it. The sister keeps her fixed share, the grandfather gets a sixth, and the shares are reduced in proportion. Nothing is pooled and divided again.
- **Example:** husband, mother, grandfather, sister: 1/3, 2/9, 1/9, 1/3.
- **Suggested:** keep the value and cite art. 22.

**Decision:**

- [x] **Keep the value and cite art. 22 (suggested)**
- [ ] Keep the value and the Hanafi gap citation
- [ ] Change: ____________________

**Date:** 2026-12-23

### 5. Full brothers share with maternal siblings (`mushtaraka = false`): the value is wrong

> **Art. 10, Law 77/1943:** لأولاد الأم فرض السدس للواحد والثلث للاثنين فأكثر ذكورهم وإناثهم في القسمة سواء.
>
> وفي الحالة الثانية إذا استغرقت الفروض التركة يشارك أولاد الأم الأخ الشقيق أو الإخوة الأشقاء بالانفراد أو مع أخت شقيقة أو أكثر ويقسم الثلث بينهم جميعا على الوجه المتقدم.

- **File says:** `false`, as a gap filled from the Hanafi School.
- **Problem:** the second paragraph orders the opposite. When the fixed shares use up the estate, full brothers, alone or with full sisters, share the third equally with the maternal siblings.
- **Evidence:** Dar al-Ifta applies this article to the first family below ([fatwa 3980](https://www.dar-alifta.org/ar/fatwa/details/13513)). The corrected engine result matches it.

| Family | Current | Corrected |
|---|---|---|
| Husband, mother, maternal brother, maternal sister, brother, sister | 1/2, 1/6, 1/6, 1/6, 0, 0 | 1/2, 1/6, 1/12, 1/12, 1/12, 1/12 |
| Husband, mother, two maternal brothers, brother | 1/2, 1/6, 1/6, 1/6, 0 | 1/2, 1/6, 1/9, 1/9, 1/9 |
| Husband, maternal grandmother, two maternal brothers, brother | 1/2, 1/6, 1/6, 1/6, 0 | 1/2, 1/6, 1/9, 1/9, 1/9 |

- **Unchanged:** a paternal brother in the brother's place still gets nothing, and a full sister without a brother keeps her fixed share.
- **Suggested:** change the value to `true` and cite art. 10.

**Decision:**

- [x] **Change to `true` and cite art. 10 (suggested)**
- [ ] Keep `false`
- [ ] Change: ____________________

**Date:** 2026-12-23

### 6. The surplus returns to blood heirs, not the spouse (`radd_position = "radd"`)

> **Art. 30, Law 77/1943:** إذا لم تستغرق الفروض التركة ولم توجد عصبة من النسب رد الباقي على غير الزوجين من أصحاب الفروض بنسبة فروضهم.
>
> ويرد باقي التركة إلى أحد الزوجين إذا لم يوجد عصبة من النسب أو أحد أصحاب الفروض النسبية أو أحد ذوي الأرحام.

- **Example:** wife and daughter: 1/8, 7/8. Mother and daughter: 1/4, 3/4.
- **Suggested:** approve. This is the first paragraph.

**Decision:**

- [x] **Approved (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-23

### 7. A spouse takes the surplus only when nobody else is left (`spouse_radd = "last"`)

- **Article:** 30, second paragraph, quoted above.
- **Examples:** wife alone: the whole estate. Wife and a daughter's son: 1/4, 3/4.
- **Suggested:** approve.

**Decision:**

- [x] **Approved (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-23

### 8. Distant kin inherit by ranked classes (`distant_kin = "ranked_classes"`)

> **Art. 31, Law 77/1943:** إذا لم يوجد أحد من العصبة بالنسب ولا أحد من ذوي الفروض النسبية كانت التركة أو الباقي منها لذوي الأرحام وذوو الأرحام أربعة أصناف مقدم بعضها على بعض في الإرث على الترتيب الآتي:
>
> الصنف الأول: أولاد البنات وإن نزلوا وأولاد بنات الابن وإن نزل.
>
> الصنف الثاني: الجد غير الصحيح وإن علا، والجدة غير الصحيحة وإن علت.
>
> الصنف الثالث: أبناء الإخوة لأم وأولادهم وإن نزلوا وأولاد الأخوات لأبوين أو لأحدهما وإن نزلوا وبنات الإخوة لأبوين أو لأحدهما وأولادهن وإن نزلوا، وبنات أبناء الإخوة لأبوين أو لأب وإن نزلوا وأولادهن وإن نزلوا.
>
> الصنف الرابع: يشمل ست طوائف مقدم بعضها على بعض في الإرث على الترتيب الآتي:
>
> الأولى: أعمام الميت لأم وعماته وأخواله وخالاته لأبوين أو لأحدهما.
>
> *(Groups two to six of the fourth class follow in the Gazette. The app offers none of those relatives.)*

> **Art. 35, Law 77/1943:** في الطائفة الأولى من طوائف الصنف الرابع المبينة بالمادة 31:
>
> إذا انفرد فريق الأب وهم أعمام الميت لأم وعماته أو فريق الأم وهم أخواله وخالاته قدم أقواهم قرابة فمن كان لأبوين فهو أولى ممن كان لأب ومن كان لأب فهو أولى ممن كان لأم وإن تساووا في القرابة اشتركوا في الإرث وعند اجتماع الفريقين يكون الثلثان لقرابة الأب والثلث لقرابة الأم ويقسم نصيب كل فريق على النحو المتقدم.
>
> وتطبق أحكام الفقرتين السابقتين على الطائفتين الثالثة والخامسة.

> **Art. 38, Law 77/1943:** في إرث ذوي الأرحام يكون للذكر مثل حظ الأنثيين.

| Relative the app offers | Class in art. 31 |
|---|---|
| Daughter's son, daughter's daughter | First |
| Mother's father | Second |
| Paternal aunt, maternal uncle, maternal aunt (full siblings of the parent) | Fourth, first group |

| Family | Result | Why |
|---|---|---|
| Daughter's son and daughter's daughter | 2/3, 1/3 | Art. 38 |
| Mother's father and daughter's son | 0, 1 | The first class comes first |
| Mother's father and paternal aunt | 1, 0 | The second comes before the fourth |
| Paternal aunt, maternal uncle, maternal aunt | 2/3, 2/9, 1/9 | Two thirds and one third by side, then art. 38 |
| Husband, paternal aunt, maternal uncle | 1/2, 1/3, 1/6 | The husband first |

- **Not offered:** the third class (such as a sister's children or a brother's daughter) and half-blood aunts and uncles. See "Relatives that can't be entered" near the end.
- **Suggested:** approve the value and the class of all six relatives.

**Decision:**

- [x] **Approved (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-23

### 9. The father excludes his mother (`father_blocks_his_mother = true`): citation needs correcting

> **Art. 25, Law 77/1943:** تحجب الأم الجدة الصحيحة مطلقا وتحجب الجدة القريبة الجدة البعيدة ويحجب الأب الجدة لأب كما يحجب الجد الصحيح الجدة إذا كانت أصلا له.

- **File says:** gap in the law, filled from the Hanafi School.
- **Problem:** the article states it directly: the father excludes the paternal grandmother. The value is right and the source is wrong.
- **Examples:** father and his mother: 1, 0. Grandfather and that grandmother, his wife: 5/6, 1/6.
- **Suggested:** keep the value and cite art. 25.

**Decision:**

- [x] **Keep the value and cite art. 25 (suggested)**
- [ ] Keep the value and the Hanafi gap citation
- [ ] Change: ____________________

**Date:** 2026-12-23

### 10. The disputed Maliki case does not apply (`malikiyya_disputed = false`): citation needs correcting

> **Art. 26, Law 77/1943:** يحجب أولاد الأم كل من الأب والجد الصحيح وإن علا والولد وولد الابن وإن نزل.

- **File says:** gap in the law, filled from the Hanafi School.
- **Problem:** the case is a husband, mother, grandfather, maternal siblings and a paternal brother. Art. 22, quoted in item 3, covers the grandfather and the brother, and art. 26 lets the grandfather exclude the maternal siblings. Nothing is left open.
- **Example:** with two maternal brothers: 1/2, 1/6, 1/6, 0, 0, 1/6.
- **Suggested:** keep the value and cite art. 22.

**Decision:**

- [x] **Keep the value and cite art. 22 (suggested)**
- [ ] Keep the value and the Hanafi gap citation
- [ ] Change: ____________________

**Date:** 2026-12-23

---

## C. The obligatory bequest

### 11. Who receives it, and how many generations (`bequest_lines`, `bequest_son_line_depth`, `bequest_daughter_line_depth`, `bequest_ancestor_blocking`)

> **Art. 76, Law 71/1946:** إذا لم يوص الميت لفرع ولده الذى مات في حياته أو مات معه ولو حكما بمثل ما كان يستحقه هذا الولد ميراثا في تركته أو كان حيا عند موته وجبت للفرع في التركة وصية بقدر هذا النصيب في حدود الثلث بشرط أن يكون غير وارث وألا يكون الميت قد أعطاه بغير عوض من طريق تصرف آخر قدر ما يجب له، وإن كان ما أعطاه أقل منه وجبت له وصية بقدر ما يكمله.
>
> وتكون هذه الوصية لأهل الطبقة الأولى من أولاد البنات ولأولاد الأبناء من أولاد الظهور وإن نزلوا على ما يحجب كل أصل فرعه دون فرع غيره وأن يقسم نصيب كل أصل على فرعه وإن نزل قسمة الميراث كما لو كان أصله أو أصوله الذين يدلى بهم إلى الميت ماتوا بعده وكان موتهم مرتبا كترتيب الطبقات

- **File says:** children of sons at any depth, and children of daughters for the first generation only. Each ancestor excludes only their own descendants.
- **Evidence:** all four match the second paragraph: "الطبقة الأولى" for daughters' children, "وإن نزلوا" for sons' children, and "يحجب كل أصل فرعه دون فرع غيره".
- **Example:** [fatwa 4718](https://www.dar-alifta.org/ar/fatwa/details/14965). Three sons, a daughter, a dead son's son, and two daughters of that dead son's other dead son. Each son gets 2/9, the daughter 1/9, the grandson 1/9, and the two great-granddaughters 1/18 each. The engine matches the fatwa.
- **App limit:** the family form offers three generations through sons, although the rule itself has no limit.
- **Suggested:** approve all four.

**Decision:**

- [x] **Approved: all four (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-23

### 12. How much, and how it is divided (`bequest_method`, `bequest_cap`, `bequest_split`)

- **Article:** 76, quoted above.
- **File says:** give the dead child the share they would have inherited, up to a third of the estate. Take that out first, then divide the rest among the heirs. Men get twice the women's share within a branch.
- **Known answer:** [fatwa 8330](https://www.dar-alifta.org/ar/fatwa/details/20658), 7 April 2024. A wife, three sons, two daughters, and a dead daughter's five sons and three daughters. Out of 59,904 shares:

| Person | Fatwa | Engine |
|---|---|---|
| Wife | 6,760 | 6,760 |
| Each son | 11,830 | 11,830 |
| Each daughter | 5,915 | 5,915 |
| Each grandson | 896 | 896 |
| Each granddaughter | 448 | 448 |
| Whole bequest | 5,824 | 5,824 |

- **When it passes a third:** [fatwa 3798](https://www.dar-alifta.org/ar/fatwa/details/13372) has four daughters and three dead children with children of their own. The bequests are reduced to a third in proportion, leaving each daughter 13/90. The engine matches the fatwa.
- **Also matching:** [fatwa 4221](https://www.dar-alifta.org/ar/fatwa/details/14174), [fatwa 2152](https://www.dar-alifta.org/ar/fatwa/details/12382) (second estate, entered on its own) and [fatwa 2047](https://www.dar-alifta.org/ar/fatwa/details/11516) (both estates, entered separately).
- **Suggested:** approve the three rules and the known answer.

**The three rules:**

- [x] **Approved (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-23

**Fatwa 8330:**

- [x] **Confirmed: fatwa 8330 is a correct known answer (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-23

### 13. A grandchild who is an heir but is left with nothing (`bequest_excluded_if_heir = true`): your judgement needed

- **Article:** 76: the bequest is due "بشرط أن يكون غير وارث".
- **File says:** heirs get no obligatory bequest. That matches the article.
- **Problem:** the engine also counts a grandson as an heir when the fixed shares leave him nothing. Dar al-Ifta says the opposite: "not an heir" means he actually receives nothing ([fatwa 3228](https://www.dar-alifta.org/ar/fatwa/details/12421), 2 March 1981).
- **Example:** husband, father, mother, two daughters, and a dead son's child:

| Result | Husband | Father | Mother | Each daughter | Grandchild |
|---|---|---|---|---|---|
| Engine, a son's son | 1/5 | 2/15 | 2/15 | 4/15 | **0** |
| Fatwa 3228, a son's son | 19/120 | 19/180 | 19/180 | 19/90 | **5/24** |
| Engine, a son's daughter | 19/120 | 19/180 | 19/180 | 19/90 | 5/24 |

- The fatwa gives the grandson 5/24 and divides 19/24 among the heirs. I worked out each heir's part from that. The engine already does this for a son's daughter, so today a granddaughter gets 5/24 and a grandson in the same place gets nothing.
- **How common:** a spouse, both parents and two daughters is enough. With a wife instead of the husband, the engine also gives the grandson 0.
- **Suggested:** follow the fatwa and fix the engine before launch. Other countries with this bequest use the same code, so check each law before applying it there. The file's value stays.
- **Done, 2026-12-23:** the engine has a new rule value, `if_share`, and only the Egypt file uses it. The other countries keep the old behaviour until their laws are checked.

**Decision:**

- [x] **Follow fatwa 3228: fix the engine before launch (suggested)**
- [ ] Keep the current reading: he counts as an heir and gets nothing
- [ ] Show no shares for these families until it is fixed
- [ ] Change: ____________________

**Date:** 2026-12-23

### 14. Gifts made during life (`bequest_offsets = "credit_and_top_up"`): your judgement needed

- **Article:** 76, first paragraph, quoted above, covers gifts. Art. 77, quoted in item 15, covers what the will gave.
- **File says:** what the grandchild already received is deducted, and any shortfall is topped up. That matches both articles. The file cites only art. 77.
- **Problem:** the app also asks about gifts to the **dead parent** and deducts them from the grandchildren. The article speaks only of what the deceased gave the branch ("أعطاه", the "فرع"). I found no ruling or fatwa that deducts a gift to the parent.
- **Example:** estate 36,000. Wife, son, daughter, and a dead son's son and daughter:

| Case | Wife | Son | Daughter | Grandson | Granddaughter |
|---|---|---|---|---|---|
| No gifts | 1/12 | 7/18 | 7/36 | 2/9 | 1/9 |
| 3,600 given to the grandson | 23/240 | 161/360 | 161/720 | 11/90 | 1/9 |
| 6,000 given to the dead son | 5/48 | 35/72 | 35/144 | 1/9 | 1/18 |

- **Suggested:** keep the rule, stop asking about and deducting gifts to the dead parent, and do it before launch. Cite art. 76 for gifts next to art. 77.
- **Done, 2026-12-23:** new rule value `credit_own_and_top_up`, used only by the Egypt file.

**Decision:**

- [x] **Keep the rule, but don't deduct gifts to the dead parent (suggested)**
- [ ] Keep deducting them
- [ ] Change: ____________________

**Date:** 2026-12-23

### 15. Bequests in a will (`bequest_competing = "obligatory_first"`): your judgement needed

> **Art. 77, Law 71/1946:** إذا أوصى الميت لمن وجبت له الوصية بأكثر من نصيبه كانت الزيادة وصية اختيارية وإن أوصى له بأقل من نصيبه وجب له ما يكمله.
>
> وإن أوصى لبعض من وجبت لهم الوصية دون البعض الآخر وجب لمن لم يوص له قدر نصيبه.
>
> ويؤخذ نصيب من لم يوص له ويوفى نصيب من أوصى له بأقل مما وجب من باقى الثلث فإن ضاق عن ذلك فمنه ومما هو مشغول بالوصية الاختيارية.

> **Art. 78, Law 71/1946:** الوصية الواجبة مقدمة على غيرها من الوصايا.
>
> فإذا لم يوص الميت لمن وجبت لهم الوصية وأوصى لغيرهم استحق كل من وجبت له الوصية قدر نصيبه من باقى ثلث التركة إن وفى وإلا فمنه ومما أوصى به لغيرهم.

> **Art. 79, Law 71/1946:** في جميع الأحوال المبينة في المادتين السابقتين يقسم ما يبقى من الوصية الاختيارية بين مستحقيها بالمحاصة مع مراعاة أحكام الوصية الاختيارية.

- **File says:** the obligatory bequest comes first, and voluntary ones share what is left of the third. That matches arts. 78 and 79.
- **Example:** estate 90,000. Four sons and a dead daughter's son, who is due 1/9 (10,000):

| The will gives the grandson | He receives | Each son | Why |
|---|---|---|---|
| Nothing | 1/9 | 2/9 | His due |
| 5,000 | 1/9 | 2/9 | Topped up, art. 77 |
| 15,000 | 1/6 | 5/24 | The extra 5,000 is voluntary |
| 40,000 | 1/3 | 1/6 | Limited to a third |

- **Gap in the app:** a bequest to anyone else, such as a charity, can't be entered. In [fatwa 4565](https://www.dar-alifta.org/ar/fatwa/details/14727), a quarter is left to charity. Out of 156, the fatwa gives the grandchildren 24, the charity 28 and the heirs 104. The app gives the grandchildren 24 and the heirs 132, with no warning.
- **Suggested:** approve the rule. Before launch, tell users that bequests to other people or charities aren't included. Add them to the calculation later.
- **Done, 2026-12-23:** the Egypt notice now ends "A will that leaves something to other people or charities is not included in these shares." «ولا تشمل هذه الأنصبة ما أوصى به المتوفى لأشخاص آخرين أو لجهات خيرية.»

**The rule:**

- [x] **Approved (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-23

**Bequests to others:**

- [x] **Add a visible message before launch, calculate them later (suggested)**
- [ ] Calculate them before launch. This delays launch.
- [ ] Launch without a message
- [ ] Change: ____________________

**Date:** 2026-12-23

### 16. A second death in the family: your judgement needed

- **What happens:** the app can work out the estate of an heir who died later. The bequest runs **only in the first estate**, which was a design choice in story 15.1.
- **Problem:** art. 76 applies to every estate. Dar al-Ifta works out the bequest again in the second one ([fatwa 2047](https://www.dar-alifta.org/ar/fatwa/details/11516), [fatwa 2152](https://www.dar-alifta.org/ar/fatwa/details/12382)).
- **Example:** a man leaves a wife, a son, a daughter and a dead son's son. The wife then dies, and all of them descend from her. In her estate the engine gives her son 2/3, her daughter 1/3 and the grandson **0**. By art. 76 the grandson is due a third of it.
- **Tested:** in the engine, not on screen.
- **Suggested:** before launch, show no shares for a second estate that may owe a bequest. Calculate it later.
- **Done, 2026-12-23:** the app shows no shares in this case, for every country with this bequest.

**Decision:**

- [x] **Show no shares in this case before launch, calculate it later (suggested)**
- [ ] Calculate it before launch. This delays launch.
- [ ] Launch with a visible message only
- [ ] Change: ____________________

**Date:** 2026-12-23

---

## D. Situations where the app gives no shares

The app asks about these situations or detects them, then shows no numbers. You are confirming that refusing is acceptable for launch.

### 17. Unborn child, killing and deaths in unknown order

> **Art. 42, Law 77/1943:** يوقف للحمل من تركة المتوفى أوفر النصيبين على تقدير أنه ذكر أو أنثى.

> **Art. 5, Law 77/1943:** من موانع الإرث قتل المورث عمدا سواء أكان القاتل فاعلا أصليا أم شريكا أم كان شاهد زور أدت شهادته إلى الحكم بالإعدام وتنفيذه إذا كان القتل بلا حق ولا عذر وكان القاتل عاقلا بالغا من العمر خمس عشرة سنة.
>
> ويعد من الأعذار تجاوز حق الدفاع الشرعي.

> **Art. 17, Law 71/1946:** يمنع من استحقاق الوصية الاختيارية أو الوصية الواجبة قتل الموصى أو المورث عمدا سواء أكان القاتل فاعلا أصليا أم شريكا أم كان شاهد زور أدت شهادته إلى الحكم بالإعدام على الموصى وتنفيذه وذلك إذا كان القتل بلا حق ولا عذر وكان القاتل عاقلا بالغا من العمر خمس عشرة سنة. ويعد من الأعذار تجاوز حق الدفاع الشرعى.

> **Art. 3, Law 77/1943:** إذا مات اثنان ولم يعلم أيهما مات أولا فلا استحقاق لأحدهما في تركة الآخر سواء أكان موتهما في حادث واحد أم لا.

- **Unborn child:** the law reserves the larger of a boy's or a girl's share. Arts. 43 and 44 set the time limits and the later correction. The app doesn't calculate this.
- **Killing:** only an intentional, unjustified killing bars an heir, and excessive self-defence is excused. The app refuses every killing, including an accident.
- **Unknown order of death:** neither inherits from the other. The app refuses.
- **A child who died together with the deceased:** art. 76 says "أو مات معه ولو حكما", so that child's children still get the bequest. The app handles this through the status "Died before or at the same time as the deceased". If the user also answers that nobody knows who died first, the app refuses. That is cautious, not wrong.
- **Suggested:** approve all four.

**Unborn child:**

- [x] **Approve refusing (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-23

**Killing:**

- [x] **Approve refusing (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-23

**Unknown order of death:**

- [x] **Approve refusing (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-23

**Deaths together:**

- [x] **Approved: a child who died together with the deceased counts as dead before them (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-23

### 18. Difference of religion

> **Art. 6, Law 77/1943:** لا توارث بين مسلم وغير مسلم ويتوارث غير المسلمين بعضهم من بعض واختلاف الدارين لا يمنع من الإرث بين المسلمين ولا يمنع بين غير المسلمين إلا إذا كانت شريعة الدار الأجنبية تمنع من توريث الأجنبي عنها.

- **The app asks:** "Do the deceased and any heir follow different religions?" and refuses if yes.
- **Suggested:** approve. Families where everyone is non-Muslim are covered near the end.

**Decision:**

- [x] **Approve refusing (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-23

### 19. Apostasy: your judgement needed

- **Evidence:** no article in either law mentions it. The Court of Cassation says apostasy bars inheritance even though Law 77/1943 is silent ([case 79/56, 15 January 1991](https://www.mohamah.net/law/?p=154335), [a second ruling](https://lawyeregypt.net/?p=24063)). Both are unofficial copies.
- **Option A (suggested):** treat it as covered by item 18. The honest answer there is "yes", and the app refuses. The basis is Law 1/2000 art. 3.
- **Option B:** add a separate question first. This delays launch.

**Decision:**

- [x] **Option A (suggested):** covered by item 18, no separate question
- [ ] Option B: add a separate question before launch
- [ ] Change: ____________________

**Date:** 2026-12-23

### 20. Nobody left to inherit

> **Art. 4, Law 77/1943:** يؤدي من التركة بحسب الترتيب الآتي:
>
> أولا: ما يكفي لتجهيز الميت ومن تلزمه نفقته من الموت إلى الدفن.
>
> ثانيا: ديون الميت.
>
> ثالثا: ما أوصى به في الحد الذي تنفذ فيه الوصية ويوزع ما بقي بعد ذلك على الورثة، فإذا لم توجد ورثة قضى من التركة بالترتيب الآتي:
>
> أولا: استحقاق من أقر له الميت بنسب على غيره.
>
> ثانيا: ما أوصى به فيما زاد على الحد الذي تنفذ فيه الوصية
>
> فإذا لم يوجد أحد من هؤلاء آلت التركة أو ما بقي منها إلى الخزانة العامة.

- **The law:** first a person the deceased acknowledged as a relative (art. 41), then the part of the will above the limit, then the public treasury. The app shows no shares and names no recipient.
- **When it applies:** rarely, because a lone spouse takes everything (item 7).
- **Suggested:** approve.

**Decision:**

- [x] **Approve refusing (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-23

---

## E. Remaining points

### 21. Hanafi as the default School (`default_school`, `gap_provision`): your judgement needed

> **Art. 3, Law 1/2000 (issuing articles):** تصدر الأحكام طبقا لقوانين الأحوال الشخصية والوقف المعمول بها ويعمل فيما لم يرد بشأنه نص في تلك القوانين بأرجح الأقوال من مذهب الإمام أبي حنيفة.
>
> ومع ذلك تصدر الأحكام في المنازعات المتعلقة بالأحوال الشخصية بين المصريين غير المسلمين المتحدي الطائفة والملة الذين كانت لهم جهات قضائية ملية منظمة حتى 31 ديسمبر سنة 1955 طبقا لشريعتهم فيما لا يخالف النظام العام

- **Evidence:** the law names the School. The file cites the right article.
- **Effect:** if you approve items 4, 5, 9 and 10, no rule in the file depends on it any more. It would still appear as the default School beside heirs whose share no listed rule decided.
- **Suggested:** keep Hanafi and keep citing art. 3 as context.

**Decision:**

- [x] **Keep Hanafi and cite art. 3 (suggested)**
- [ ] Another School: ____________________
- [ ] Change: ____________________

**Date:** 2026-12-23

### 22. The constitutional challenge to art. 76

- **Outcome:** the Supreme Constitutional Court rejected it on 8 May 2021 (case 216 of year 30). The part about arts. 77 to 79 was not admitted. An earlier challenge failed on 4 April 1987 (case 46 of year 7).
- **Effect:** art. 76 stands as written, and no share changes.
- **Could not verify:** the ruling on the court's own site or in the Gazette. Two unofficial copies agree.
- **Suggested:** close the blocker.

**Decision:**

- [x] **Approved: rejected, art. 76 stands (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-23

### 23. Law 219/2017

- **What it does:** it adds one article, no. 49, with penalties for withholding an heir's share or documents. It changes no share.
- **Could not verify:** the Gazette page. Two unofficial copies agree.
- **Suggested:** approve.

**Decision:**

- [x] **Approved: no share changes (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-23

### 24. A new family law is before parliament

- **Evidence:** the Cabinet sent a draft family law to parliament in May 2026. [Press reports](https://www.vetogate.com/5669084) described it as still in committee in early December 2026. They say it leaves the inheritance rules alone.
- **Could not verify:** the text of the draft, or whether it replaces Law 1/2000, which item 21 relies on.
- **Suggested:** launch without waiting. Move the recheck to 2027-06 and trigger it by this law, because the old trigger, the court challenge, is finished.

**Decision:**

- [x] **Recheck in 2027-06, or when the family law passes (suggested)**
- [ ] Keep the recheck in 2027-01
- [ ] Wait for the new law before launching
- [ ] Change: ____________________

**Date:** 2026-12-23

### 25. The notice users see: your judgement needed

- **Now:** "A constitutional challenge to the bequest article has been reported." In Arabic: «أُفيد بوجود طعن دستوري في المادة الخاصة بالوصية.»
- **Problem:** the challenge was rejected in 2021, so the notice worries people for no reason.
- **Suggested English:** "Inheritance Law 77 of 1943 and Wills Law 71 of 1946; where they are silent, the Hanafi School applies (Law 1 of 2000)."
- **Suggested Arabic:** «قانون المواريث رقم 77 لسنة 1943 وقانون الوصية رقم 71 لسنة 1946؛ وفيما لم يرد فيه نص، يعمل بأرجح الأقوال من مذهب الإمام أبي حنيفة (القانون رقم 1 لسنة 2000).»
- **Added after your decision, 2026-12-23**, for non-Muslim families: "These are the general rules; some non-Muslim families may follow their own religious law." «هذه هي الأحكام العامة، وقد تخضع بعض الأسر غير المسلمة لشريعتها الخاصة.»
- The other six languages were updated to match.

**Decision:**

- [x] **Use the suggested English and Arabic wording (suggested)**
- [ ] Keep the current wording
- [ ] Other wording: ____________________
- [ ] Change: ____________________

**Date:** 2026-12-23

---

## Cases the app does not ask about

These aren't rule values in the file. In each, the app may show shares without a warning, or the family can't be entered. Please confirm you accept them for a Beta launch.

### Divorced wife

> **Art. 11, Law 77/1943 (from the second paragraph):** وللزوجة – ولو كانت مطلقة رجعيا – إذا مات الزوج وهي في العدة أو الزوجات:
>
> فرض الربع: عند عدم الولد وولد الابن وإن نزل.
>
> والثمن: مع الولد أو ولد الابن وإن نزل.
>
> وتعتبر المطلقة بائنا في مرض الموت في حكم الزوجة إذا لم ترض بالطلاق ومات المطلق في ذلك المرض وهي في عدته.

- A wife still in her waiting period after a revocable divorce inherits. So can one divorced against her will during the husband's final illness. The app relies on the user to enter her as a wife.

**Decision:**

- [x] **Accept for Beta, add a question later (suggested)**
- [ ] Add a question before launch. This delays launch.
- [ ] Change: ____________________

**Date:** 2026-12-23

### Missing heir

> **Art. 45, Law 77/1943:** يوقف للمفقود من تركة مورثه نصيبه فيها فإن ظهر حيا أخذه، وإن حكم بموته رد نصيبه إلى من يستحقه من الورثة وقت موت مورثه فإن ظهر حيا بعد الحكم بموته أخذ ما بقي من نصيبه بأيدي الورثة.

- The app doesn't ask, so a missing heir may be entered as an ordinary one.

**Decision:**

- [x] **Accept for Beta, add a question later (suggested)**
- [ ] Add a question before launch. This delays launch.
- [ ] Change: ____________________

**Date:** 2026-12-23

### Intersex heir, and a child of unproven paternity

> **Art. 46, Law 77/1943:** للخنثى المشكل – وهو الذي لا يعرف أذكر هو أم أنثى أقل النصيبين وما بقي من التركة يعطى لباقي الورثة.

> **Art. 47, Law 77/1943:** مع مراعاة المدة المبينة بالفقرة الأخيرة من المادة 43 يرث ولد الزنا وولد اللعان من الأم وقرابتها وترثهما الأم وقرابتها

- The app asks only for male or female. It doesn't ask about paternity, so such a child could be shown inheriting from the father.

**Decision:**

- [x] **Accept for Beta (suggested)**
- [ ] Add a question before launch. This delays launch.
- [ ] Change: ____________________

**Date:** 2026-12-23

### Families where everyone is non-Muslim

- Law 1/2000 art. 3, second paragraph (item 21), applies the family's own religious law in some personal-status disputes. Whether that reaches inheritance is contested, and I couldn't settle it.
- The app doesn't ask the deceased's religion, so it would show these families the general law.

**Decision:**

- [x] **Accept for Beta, and say in the notice that the rules shown are the general law (suggested)**
- [ ] Accept without a message
- [ ] Show no shares for these families. This needs a new question.
- [ ] Change: ____________________

**Date:** 2026-12-23

### Relatives that can't be entered

- The third class of distant kin, half-blood aunts and uncles, cousins through women, and a person the deceased acknowledged as a relative (art. 41).
- A user who leaves out such a relative may see a wrong result, for example a wife taking the whole estate when a sister's son is alive.

**Decision:**

- [x] **Accept for Beta (suggested)**
- [ ] Add the third class before launch. This delays launch.
- [ ] Change: ____________________

**Date:** 2026-12-23

### An agreement between heirs

- Art. 48 lets an heir leave the estate in return for a payment (التخارج). The app shows the shares before any such agreement.

**Decision:**

- [x] **Accept for Beta (suggested)**
- [ ] Add a message before launch
- [ ] Change: ____________________

**Date:** 2026-12-23

---

## After your decisions

**Status, 2026-12-23:** steps 1 to 4 are done. Steps 5 and 6 are open.

1. Create the corrected version file: `mushtaraka = true`, the four new citations, arts. 3, 4, 5, 6 and 42 cited for section D, and art. 3 of Law 1/2000 kept as context.
2. Record your decisions and dates in its checklist, and close each blocker with its source.
3. Change the engine for items 13, 14 and 16, as you decide, and test the other bequest countries.
4. Update the notice in all eight languages, add the message from item 15, and update the Egypt tests, which expect the old date and the old mushtaraka value.
5. Finish the open work for the first bequest country:
   - Epic 15 retro item 78: stop recalculating the School results for the bequest prompt, guard the gifts panel against refused families, and add a capacity test for the prompt.
   - Epic 14 retro item 58: run the Country capacity check on both production slots. The check exists in the code; the item is still open.
   - The other "before go-live" actions in the [Epic 15 retro](epic-15-retro-2026-12-13.md): separate obligatory from voluntary bequests in the result, explain reduced bequests in the proof, name the people in the gifts panel, and show Egyptian pounds by default.
6. Register the version and open the pull request.

### Registry test

I ran the real registry gate in a temporary folder with placeholder checks:

| File | Blockers | Result |
|---|---|---|
| Current file, 1946-08-01 | Closed | Accepted, **although item 5 is legally wrong**: the gate can't read the law |
| Current file | Open | Refused, 13 problems |
| `mushtaraka = true`, still cited as a Hanafi gap | Closed | Refused: the value differs from the Hanafi School |
| Corrected file, 2017-12-31 | Closed | Accepted, Egypt listed as Beta |
| Corrected file, 2000-03-01 | Closed | Accepted, Egypt listed as Beta |

This test ran before the engine changes in step 3 and says nothing about them. Nothing in the repository was registered.

Egypt would launch as **Beta**. Your checks don't remove that label; only a qualified reviewer's sign-off does.

## Where each blocker is covered

| Blocker | Item |
|---|---|
| `effective-date-official-source` | 1 |
| `art-76-text-and-memorandum` | 11 |
| `art-76-constitutional-challenge` | 22 |
| `law-219-2017-effects` | 23 |
| `simultaneous-death-scope` | 17 |
| `zero-residue-heir-status` | 13 |
| `arts-77-79-competing-bequests` | 15 |
| `art-22-case-reading` | 3 |
| `arts-31-38-class-membership` | 8 |
| `mushtaraka-akdariyya-hanafi-gaps` | 4, 5 |
| `hanafi-gap-default` | 21 |
| `required-topics` | 17 to 20, and "Missing heir" |
| `fatwa-8330-known-answer` | 12 |
| `gift-to-the-dead-parent` (new) | 14 |
| `bequests-to-others-message` (new) | 15 |
| `later-estate-bequest` (new) | 16 |

## Corrections made to the web copies

Each was read from the Gazette scan. Please check these words when you read the articles.

| Article | Web copy | Gazette |
|---|---|---|
| 6, Law 77/1943 | الأجنبي منها | الأجنبي عنها |
| 10, Law 77/1943 | الشقيق والإخوة الأشقاء | الشقيق أو الإخوة الأشقاء |
| 10, Law 77/1943 | بينهم على الوجه | بينهم جميعا على الوجه |
| 11, Law 77/1943 | مطلقا رجعيا | مطلقة رجعيا |
| 30, Law 77/1943 | غير الزوجين أصحاب | غير الزوجين من أصحاب |
| 31, Law 77/1943 | منها منها | منها |
| 31, Law 77/1943 | أصناف بعضها | أصناف مقدم بعضها |
| 47, Law 77/1943 | المادة المبينة | المدة المبينة |
| 76, Law 71/1946 | البنات وأولاد الأبناء | البنات ولأولاد الأبناء |
| 77, Law 71/1946 | يوصى له قدر | يوص له قدر |
| 3, Law 1/2000 | في شأنه | بشأنه |

Dar al-Ifta quotes art. 76 with "لو كان حيا" and "على أن يحجب". The Gazette prints "أو كان حيا" and "على ما يحجب", as quoted above. The meaning is the same.
