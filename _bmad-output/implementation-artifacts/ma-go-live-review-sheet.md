# Morocco go-live review sheet

Prepared 2026-12-23 for the owner's review of `presets/ma/2004-02-05.toml`. Every "Suggested" answer is AI research; only the ticks and dates record the owner's check. An item counts only once you have read the article, ticked your decision and dated it.

**Status, 2026-12-23:** all decisions made. On the owner's instruction, the suggested option was ticked for every item and dated 2026-12-23. The corrected file `presets/ma/2021-07-29.toml` and its checklist now exist, unregistered. Items 15 and 16 are built: the file uses `refused_if_no_share` and `credit_own_and_top_up_with_approval`, and their blockers are closed. Item 13 is built too: the app asks about the dead child's husband or wife, parents and, where it matters, half-siblings, and refused families get their own message. Item 17 is built: a will above the grandchild's part gets its own message. Item 26 is built: the notice uses the approved English and Arabic wording, with matching AI drafts in the other six languages. Their blockers are closed. The examples and the registry test below describe the old file, before these changes.

## Summary

- **The rule values that decide ordinary shares all match the Arabic.** So do both commentary examples, 13/144 and 49/960.
- **One rule is marked as a Maliki gap, but the law settles it.** Art. 358, no. 15, says the father excludes his own mother (item 10). No share changes.
- **One bequest value goes against the Court of Cassation.** The file reduces competing bequests in proportion. Two articles quote rulings that put the obligatory bequest first (item 18). No result changes today, because the app can't enter the bequests it concerns.
- **The Arabic says more than the French suggested.** The two-phase method, the spouse's share of the surplus and the one-generation limit for daughters rest on the articles, not only on the commentary (items 8, 11, 12).
- **The app can show wrong bequests without a warning.** It never asks whether the dead child left a husband or wife, and it assumes the deceased's spouse is that child's parent (item 13). Fix this before launch.
- **It also deducts gifts made to the dead parent.** Art. 371 mentions only gifts to the grandchildren (item 16).
- **The date in the file is right**, but the file still needs replacing, and CI forbids editing it. The replacement needs another date (item 1).
- **No reform has been adopted.** On 15 December 2026 the minister was reported as saying the draft is ready (item 25).
- **Most need your judgement:** 1, 5, 13, 15, 16, 18, 22, 24 and 26.

## Sources

| Source | Used for |
|---|---|
| [Official Bulletin no. 5184, 5 February 2004](http://www.sgg.gov.ma/BO/bo_ar/2004/BO_5184_Ar.pdf), Government Secretariat (SGG), pages 417 to 452 | **The official Arabic text**, as a scan |
| [Ministry of Justice, consolidated version of 29 July 2021](https://adala.justice.gov.ma/api/uploads/2024/07/22/%D9%85%D8%AF%D9%88%D9%86%D8%A9%20%D8%A7%D9%84%D8%A3%D8%B3%D8%B1%D8%A9-1721646687560.pdf) | The digital text of every Arabic quotation, and the list of amendments |
| [Constitutional Court copy](https://cour-constitutionnelle.ma/Documents/Lois/%D9%85%D8%AF%D9%88%D9%86%D8%A9%20%D8%A7%D9%84%D8%A3%D8%B3%D8%B1%D8%A9.pdf) | Second official copy, compared by script |
| [Official French translation, Bulletin no. 5358, 6 October 2005](http://www.sgg.gov.ma/BO/bo_fr/2005/BO_5358_Fr.pdf) and [the Ministry's French text](https://adala.justice.gov.ma/api/uploads/2024/12/12/DAHIR%20N%C2%B0%201-04-22%20PORTANT%20PROMULGATION%20DE%20LA%20LOI.PDF-1734012188728.pdf) | Checking the French |
| [French text with commentary](https://www.idpbarcelona.net/docs/recerca/marroc/pdf/nor_loi_70_03.pdf) | The source used for the file. **The commentary is guidance, not law** |
| [Ministry of Justice, what the Code changed](https://adala.justice.gov.ma/api/uploads/adala/%D9%85%D8%AF%D9%88%D9%86%D8%A9-%D8%A7%D9%84%D8%A7%D8%B3%D8%B1%D8%A9-%D8%A7%D9%84%D9%85%D8%B3%D8%AA%D8%AC%D8%AF%D8%A7%D8%AA.pdf), page 5 | The date the Code took effect |
| [Hassan Monsef on the obligatory bequest](https://www.bibliotdroit.com/2016/10/blog-post_2.html), credited there as a chamber president at the Court of Cassation, and [a second article](https://anibrass.blogspot.com/2017/09/blog-post_90.html) | Court rulings and scholars' views. **Unofficial.** The second article cites the first, so they are not fully independent |

**Every article quoted here is available in an official copy.** None rests on an unofficial one. I read the quoted articles on the Bulletin scan. A script found the same wording for arts. 277 to 303, 321 to 372 and 393 to 400 in the Ministry and Constitutional Court copies, apart from spacing and page furniture. It also checked every other article quoted here.

**Amendments:** the Ministry lists three: Law 08.09 (art. 16), Law 102.15 (art. 16) and Law 65.21 (art. 15). None touches inheritance or bequests. I found no later amendment, but I didn't check every Bulletin since 2021.

**Not found:** the full text of the court rulings. I read only the passages the two articles quote.

## How to fill this in

For each item, open the official text, read the article, then tick one option (`[x]`) and write the date. The suggested option is in bold. A tick records your decision. The date records your own check, so it must be the day you read the article.

The examples are real output from the engine with the current file, unless a line says otherwise. I used the code in the working folder on 2026-12-23, which includes the uncommitted Egypt changes. Shares follow the order in which the family is listed.

---

## A. The version

### 1. Effective date, and the date of the new file

> **Art. 398:** تبقى الإجراءات المسطرية المنجزة في قضايا الأحوال الشخصية قبل تاريخ دخول هذه المدونة حيز التنفيذ سارية المفعول.

> **Art. 399:** تظل المقررات الصادرة قبل تاريخ دخول هذه المدونة حيز التنفيذ خاضعة من حيث الطعون وآجالها للمقتضيات المضمنة في الظهائر المشار إليها في المادة 397 أعلاه.

- **File says:** 2004-02-05.
- **Evidence:** the Code was published on 5 February 2004. It has no commencement article: arts. 398 and 399 mention the date it takes effect without giving one. The Ministry of Justice says it applied from 5 February 2004. **The date is right.**
- **The conflict:** the file needs corrections (items 10 and 18, and possibly 15 and 16). CI forbids editing it, and a second file can't have the same date.
- **Effect:** the date appears as the version label on results, saved cases and PDFs. It changes no share.

| Option | For | Against |
|---|---|---|
| **2021-07-29**, when Law 65.21 was published | The date on the Ministry's current version. Egypt's file is also named after its latest amendment | That law changed only art. 15. The label may suggest that the inheritance rules began in 2021 |
| **2016-01-25**, when Law 102.15 was published | Also a real amendment date | Not the latest, so harder to explain |
| **2004-02-05, with a one-time CI exception** | Keeps the true date. The file was never registered, so no saved case should use it | Weakens a safety rule |
| A shifted date such as 2004-02-06 | Simple | Untrue. Not recommended |

- **Suggested:** 2021-07-29, with a comment in the file saying the rules have applied since 5 February 2004. The old file stays unregistered.

**Decision:**

- [x] **New file dated 2021-07-29 (suggested)**
- [ ] New file dated 2016-01-25
- [ ] Keep 2004-02-05 through a one-time CI exception
- [ ] Change: ____________________

**Date:** 2026-12-23

### 2. Official text and article numbers

- **Evidence:** every article the file cites exists under that number and covers that subject. Two citations need correcting: items 10 and 18.
- **French against Arabic:** I compared arts. 349, 358, 362, 363 and 369 to 372. The French agrees with the Arabic there, but is looser in art. 370, where the Arabic says the grandchildren get *their portion of* what the parent would inherit (item 12).
- **Suggested:** approve.

**Decision:**

- [x] **Approved (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-23

---

## B. The rules that decide shares

### 3. The grandfather shares with siblings (`grandfather_with_siblings = "shares_with_malikiyya"`)

> **Art. 354:** 1- إذا اجتمع الجد العصبي مع الإخوة الأشقاء خاصة أو مع الإخوة للأب كذلك ذكورا أو إناثا أو مختلطين فله الأفضل من ثلث جميع المال أو المقاسمة.
>
> 2- إذا اجتمع مع مجموع الصنفين الإخوة الأشقاء والإخوة للأب فله الأفضل من ثلث جميع المال أو المقاسمة مع المعادة.
>
> 3- إذا اجتمع مع الإخوة وذوي الفروض فله الأفضل من ثلاثة: سدس جميع المال أو ثلث ما بقي بعد ذوي الفروض أو مقاسمة الإخوة كذكر منهم مع المعادة.

> **Art. 360:** مسألة المعادة
>
> إذا كان مع الإخوة الأشقاء إخوة للأب عاد الإخوة الأشقاء الجد بالإخوة للأب فمنعوه بهم كثرة الميراث ثم يأخذ الأشقاء إن كانوا أكثر من أخت حسب الإخوة للأب وإن كانت شقيقة واحدة استكملت فرضها وكان الباقي بين الإخوة للأب للذكر مثل حظ الأنثيين.

- **The text says:** he takes the best of two results, or the best of three when there are fixed-share heirs. Full siblings count the paternal siblings against him. All of this is in the articles.

| Family | Result |
|---|---|
| Grandfather, brother | 1/2, 1/2 |
| Grandfather, three brothers (a third is better) | 1/3, 2/9, 2/9, 2/9 |
| Grandfather, sister | 2/3, 1/3 |
| Grandfather, brother, paternal brother (counted, then left out) | 1/3, 2/3, 0 |
| Grandfather, sister, paternal brother | 2/5, 1/2, 1/10 |
| Wife, grandfather, three brothers (a third of the rest) | 1/4, 1/4, 1/6, 1/6, 1/6 |
| Mother, two daughters, grandfather, brother (the sixth) | 1/6, 1/3, 1/3, 1/6, 0 |

- **Suggested:** approve.

**Decision:**

- [x] **Approved (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-23

### 4. Akdariyya applies (`akdariyya = true`)

> **Art. 361:** مسألة الأكدرية والغراء
>
> لا يفرض للأخت مع الجد في مسألة إلا في الأكدرية وهي زوج وأخت شقيقة أو لأب وجد وأم فيضم الجد ما حسب له إلى ما حسب لها ويقسمان للذكر مثل حظ الأنثيين أصلها من ستة وتعول إلى تسعة وتصح من سبعة وعشرين للزوج تسعة وللأم ستة وللأخت أربعة وللجد ثمانية.

- **Example:** husband, mother, grandfather, sister: 1/3, 2/9, 8/27, 4/27. That is the article's 9, 6, 8 and 4 out of 27. A paternal sister gives the same.
- **Suggested:** approve.

**Decision:**

- [x] **Approved (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-23

### 5. The two Malikiyya cases (`malikiyya_disputed = false`): your judgement needed

> **Art. 362:** مسألة المالكية
>
> إذا اجتمع مع الجد زوج وأم أو جدة وأخ للأب فأكثر وأخوان لأم فأكثر فرض للزوج النصف وللأم السدس وللجد ما بقي ولا يأخذ الإخوة للأم شيئا لأن الجد يحجبهم ولا يأخذ الأخ للأب شيئا.

> **Art. 363:** مسألة شبه المالكية
>
> إذا كان مع الجد زوج وأم أو جدة وأخ شقيق وأخوان لأم فأكثر فالجد يأخذ ما بقي بعد ذوي السهام دون الإخوة لأن الجد يحجبهم.

- **The text says:** in both cases the grandfather takes the rest and excludes every sibling. Art. 362 covers paternal brothers and art. 363 a full brother. The file cites only 362, which is enough for this rule.

| Family | Result |
|---|---|
| Husband, mother, grandfather, paternal brother, two maternal brothers (362) | 1/2, 1/6, 1/3, 0, 0, 0 |
| Husband, mother, grandfather, brother, two maternal brothers (363) | 1/2, 1/6, 1/3, 0, 0, 0 |
| The same with only one maternal brother (art. 354 applies) | 1/2, 1/6, 1/6, 1/6, 0 |
| The same with a sister instead of the brother (art. 354 applies) | 1/2, 1/6, 2/9, 1/9, 0, 0 |

- **Where the engine goes beyond the words:** art. 363 says "وأخ شقيق", one full brother, without "فأكثر". The engine also applies it to several full brothers, or a brother with his sister. The article's reason, "لأن الجد يحجبهم", fits them too, but it doesn't mention them.
- **Suggested:** approve, including this wider reading.

**Decision:**

- [x] **Approved, including several full siblings (suggested)**
- [ ] Limit art. 363 to one full brother. This needs an engine change.
- [ ] Change: ____________________

**Date:** 2026-12-23

### 6. Full siblings share with maternal siblings (`mushtaraka = true`)

> **Art. 365:** مسألة المشتركة
>
> يأخذ الذكر من الإخوة كالأنثى في المشتركة وهي زوج وأم أو جدة وأخوان لأم فأكثر وأخ شقيق فأكثر فيشتركان في الثلث الإخوة للأم والإخوة الأشقاء الذكور والإناث في ذلك سواء على عدد رؤوسهم لأن جميعهم من أم واحدة.

- **Examples:** husband, mother, two maternal brothers, brother: 1/2, 1/6, 1/9, 1/9, 1/9. With a paternal brother instead: 1/2, 1/6, 1/6, 1/6, 0.
- **Suggested:** approve.

**Decision:**

- [x] **Approved (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-23

### 7. The surplus returns to the heirs before the treasury (`radd_position = "radd"`)

> **Art. 349, no. 6:** بيت المال إذا لم يكن هناك وارث، حيث تتولى السلطة المكلفة بأملاك الدولة حيازة الميراث. فإذا وجد وارث واحد بالفرض رد عليه الباقي، وإذا تعدد الورثة بالفرض، ولم تستغرق الفروض التركة رد عليهم الباقي حسب نسبهم في الإرث.

- **The text says:** a single fixed-share heir takes the rest. Several share it in proportion.
- **Example:** mother and daughter: 1/4, 3/4.
- **Suggested:** approve.

**Decision:**

- [x] **Approved (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-23

### 8. A spouse shares in the surplus (`spouse_radd = "included"`)

> **Art. 337:** الوارث بالفرض فقط، ستة: الأم والجدة والزوج والزوجة والأخ للأم والأخت للأم.

- **What the articles say:** art. 349, no. 6, returns the surplus to "الورثة بالفرض", the fixed-share heirs, and excludes nobody. Art. 337 lists the husband and the wife among them. Read together, they include the spouse.
- **What only the commentary says:** art. 349 never names spouses. The commentary confirms the reading with a wife, a grandmother and a daughter: 3, 4 and 12 out of 19.
- **Examples:** that family: 3/19, 4/19, 12/19. Wife and daughter: 1/5, 4/5. Wife alone: 1.
- **Could not verify:** a court ruling on it.
- **Suggested:** approve, and close the blocker on arts. 349 and 337.

**Decision:**

- [x] **Approved (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-23

### 9. Distant kin do not inherit (`distant_kin = "excluded"`)

> **Art. 334:** الورثة أربعة أصناف: وارث بالفرض فقط ووارث بالتعصيب فقط ووارث بهما جمعا ووارث بهما انفرادا.

> **Art. 338:** الوارث بالتعصيب فقط، ثمانية: الابن، وابنه وإن سفل، والأخ الشقيق والأخ للأب وابنهما وإن سفل، والعم الشقيق والعم للأب وابنهما وإن سفل.

> **Art. 339:** الوارث بالفرض والتعصيب جمعا اثنان: الأب والجد.

> **Art. 340:** الوارث بالفرض أو التعصيب ولا يجمع بينهما أربعة: البنت، وبنت الابن، والأخت الشقيقة، والأخت للأب.

- **What the articles say:** arts. 337 to 340 are closed lists: six, eight, two and four heirs. No distant relative is on them. Art. 349, no. 6, then goes straight to the state when there is no heir.
- **What only the commentary says:** it states outright that the mother's father has no right to inherit.
- **Examples:** wife and a daughter's son: 1, 0. Only a maternal uncle: no shares shown.
- **Note:** a daughter's child may still receive the obligatory bequest. That is a bequest, not inheritance.
- **Suggested:** approve.

**Decision:**

- [x] **Approved (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-23

### 10. The father excludes his mother (`father_blocks_his_mother = true`): citation needs correcting

> **Art. 358, no. 15:** الجدة للأب يحجبها الأب والأم.

- **File says:** gap in the law, filled from the Maliki School.
- **Problem:** the article states it directly. The value is right and the source is wrong, so users would see the wrong one. This is the same mistake as in the Saudi file.
- **Examples:** father and his mother: 1, 0. Father and the mother's mother: 5/6, 1/6.
- **Suggested:** keep the value and cite art. 358.

**Decision:**

- [x] **Keep the value and cite art. 358 (suggested)**
- [ ] Keep the value and the Maliki gap citation
- [ ] Change: ____________________

**Date:** 2026-12-23

### Other cases the Code works out

No decision needed. The file has no setting for these, and the engine matches each article.

| Article | Family | Result |
|---|---|---|
| 364 | Mother, grandfather, sister | 1/3, 4/9, 2/9 |
| 366 | Wife, mother, father | 1/4, 1/4, 1/2 |
| 366 | Husband, mother, father | 1/2, 1/6, 1/3 |
| 367 | Husband, mother, sister | 3/8, 1/4, 3/8 |
| 368 | Wife, two daughters, mother, father | 1/9, 8/27, 8/27, 4/27, 4/27 |

---

## C. The obligatory bequest

### 11. Who receives it, and how many generations (`bequest_lines`, `bequest_son_line_depth`, `bequest_daughter_line_depth`, `bequest_ancestor_blocking`)

> **Art. 369:** من توفي وله أولاد ابن أو أولاد بنت ومات الإبن أو البنت قبله أو معه وجب لأحفاده هؤلاء في ثلث تركته وصية بالمقدار والشروط الآتية.

> **Art. 372:** تكون هذه الوصية لأولاد الإبن وأولاد البنت ولأولاد ابن الإبن وإن نزل، واحدا كانوا أو أكثر، للذكر مثل حظ الأنثيين، يحجب فيها كل أصل فرعه دون فرع غيره ويأخذ كل فرع نصيب أصله فقط.

- **File says:** children of sons at any depth, children of daughters for one generation. Each ancestor excludes only their own descendants.
- **What the articles say:** art. 372 adds "وإن نزل" only after the son's son. For daughters it names only "أولاد البنت". The one-generation limit follows from that list.
- **What only the commentary says:** it spells the limit out: the daughter's children, "à l'exclusion de leurs descendants". Both Arabic articles agree.
- **Example:** a living son, and a dead son's dead son who left a son: 2/3, 1/3.
- **App limits:** the form offers three generations through sons. A grandchild of a dead daughter can't be entered as such; the engine refuses the attempt.
- **Suggested:** approve all four.

**Decision:**

- [x] **Approved: all four (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-23

### 12. How much, and how it is divided (`bequest_method = "two_phase"`, `bequest_cap`, `bequest_split`)

> **Art. 370:** الوصية الواجبة لهؤلاء الأحفاد تكون بمقدار حصتهم مما يرثه أبوهم أو أمهم عن أصله المتوفى على فرض موت موروثهم إثر وفاة أصله المذكور على أن لا يتجاوز ذلك ثلث التركة.

- **File says:** work out what the dead child would have inherited, then what the grandchildren would inherit from *that child*. Limit it to a third. Men get twice the women's share.
- **What the article says:** the bequest is "بمقدار حصتهم مما يرثه أبوهم أو أمهم", their portion of what the parent would inherit, supposing the parent died right after ("إثر وفاة أصله"). Those words support two phases. The French drops "their portion of".
- **What the article leaves open:** the calculation itself. Moroccan writers disagreed: some gave the grandchildren the parent's whole share. The commentary uses two phases. The articles quote a Supreme Council ruling (no. 805, 28 May 1985) that does the same: an only daughter got half of her father's share. It applied the old code, whose wording was almost the same.
- **What it changes:** in the first example of item 14, the grandchildren share 13/144 instead of 1/6. In the second, 49/960 instead of 7/80.
- **The third:** art. 370 sets it, and art. 372 the double share. The file cites art. 369 for the third, which also mentions it.
- **Above a third:** a living son, a dead son's son and a dead daughter's daughter: 2/3, 4/15, 1/15. The two bequests together are cut to a third in proportion.
- **Could not verify:** a dead son's dead son. The engine deducts the first dead parent's other heirs, but not the second's. I found no Moroccan example.
- **Suggested:** approve all three.

**Decision:**

- [x] **Approved: all three (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-23

### 13. The dead child's own family: your judgement needed

Phase one divides the dead child's own estate, so the app must know that child's husband or wife and parents.

- **What the engine does:** it treats the deceased's wife or husband as the dead child's mother or father, and the other children as full siblings. The commentary's examples do the same, but both concern a single marriage.
- **Problem 1: the dead child's spouse is never asked for.** The interview has no field for it (Epic 15 retro item 75, open). The bequest then comes out too large, with no warning:

| The second commentary example | Whole bequest | The deceased's wife |
|---|---|---|
| The dead daughter's husband entered | 49/960 | 911/7680 |
| Not entered, as in today's app | 7/96 | 89/768 |

- **Problem 2: a second marriage.** If the deceased's wife is not the dead child's mother, she should take nothing from that child's estate. The engine still gives her a sixth of it. If the real mother had already died, the bequest above would be 7/80 × 3/4 = 21/320, not 49/960. I worked this out from the engine's result for the daughter's own estate. A living divorced parent can't be entered either.
- **Problem 3: some ordinary families get no answer, with the wrong reason.** The app says "These relatives cannot all be present together", which is untrue for:
  - two or more wives;
  - a living father or mother of the deceased, but no husband or wife, for example a mother, a son and a dead son's son;
  - a wife, a daughter, a brother, and a dead daughter's daughter.
- **Suggested:** before launch, ask for the dead child's spouse, ask whether the deceased's spouse is that child's parent, and show no shares when they are not. Give the refused families a correct message.

**The dead child's husband or wife:**

- [x] **Ask before launch (suggested)**
- [ ] Show no shares for families with an obligatory bequest until the app asks
- [ ] Launch with a visible message only
- [ ] Change: ____________________

**Date:** 2026-12-23

**The dead child's parents:**

- [x] **Approve the commentary's reading for a single marriage; ask, and show no shares otherwise (suggested)**
- [ ] Launch with a visible message only
- [ ] Change: ____________________

**Date:** 2026-12-23

**The refused families:**

- [x] **Accept refusing for Beta, with a correct message (suggested)**
- [ ] Calculate them before launch. This delays launch.
- [ ] Change: ____________________

**Date:** 2026-12-23

### 14. The two commentary examples

These come from the commentary on art. 370, not from the law. The dead child's spouse was supplied to the engine directly, because the app can't collect it yet.

**A woman dies.** She leaves her husband, mother, a son and three daughters. A dead son left a wife, two sons and two daughters. The bequest is 13/144. Units out of 8,640:

| Person | Commentary | Engine |
|---|---|---|
| Husband | 1,965 | 1,965 |
| Mother | 1,310 | 1,310 |
| Son | 1,834 | 1,834 |
| Each daughter | 917 | 917 |
| Each grandson | 260 | 260 |
| Each granddaughter | 130 | 130 |

**A man dies.** He leaves his wife, four sons and a daughter. A dead daughter left a husband, two sons and a daughter. The bequest is 49/960. Units out of 345,600:

| Person | Commentary | Engine |
|---|---|---|
| Wife | 40,995 | 40,995 |
| Each son | 63,770 | 63,770 |
| Daughter | 31,885 | 31,885 |
| Each grandson | 7,056 | 7,056 |
| Granddaughter | 3,528 | 3,528 |

- **Suggested:** confirm both.

**13/144:**

- [x] **Confirmed (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-23

**49/960:**

- [x] **Confirmed (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-23

### 15. A grandson who is an heir but is left with nothing (`bequest_excluded_if_heir = true`): your judgement needed

> **Art. 371:** لا يستحق هؤلاء الأحفاد وصية، إذا كانوا وارثين لأصل موروثهم جدا كان أو جدة، أو كان قد أوصى لهم أو أعطاهم في حياته بلا عوض مقدار ما يستحقون بهذه الوصية الواجبة، فإن أوصى لهم بأقل من ذلك، وجبت تكملته، وإن أوصى بأكثر، كان الزائد متوقفا على إجازة الورثة، وإن أوصى لبعضهم فقط، وجبت الوصية للآخر بقدر نصيبه على نهج ما ذكر.

- **File says:** heirs get no obligatory bequest. That matches "إذا كانوا وارثين".
- **Problem:** the fixed shares can leave a son's son nothing. The engine still counts him as an heir, so he gets neither. A son's daughter in the same place is excluded as an heir, so she gets the bequest.
- **Example:** husband, father, mother, two daughters, and a dead son's child:

| Result | Husband | Father | Mother | Each daughter | Grandchild |
|---|---|---|---|---|---|
| Current, a son's son | 1/5 | 2/15 | 2/15 | 4/15 | **0** |
| With Egypt's value (`if_share`), a son's son | 31/180 | 31/270 | 31/270 | 31/135 | **5/36** |
| Current, a son's daughter | 43/240 | 43/360 | 43/360 | 43/180 | 5/48 |

- **For the current value:** both Moroccan articles say an heir gets no bequest however small the inheritance. One lists a son's son as an heir whenever no nearer son excludes him.
- **For Egypt's value:** neither article discusses an inheritance of zero. Egypt's Dar al-Ifta says such a grandson isn't really an heir ([fatwa 3228](https://www.dar-alifta.org/ar/fatwa/details/12421)), but that is Egyptian law.
- **Could not verify:** any Moroccan ruling on this case.
- **Suggested:** show no shares for these families until a Moroccan lawyer or ruling settles it. This needs a small engine change.

**Decision:**

- [x] **Show no shares for these families for now (suggested)**
- [ ] Keep `true`: he counts as an heir and gets nothing
- [ ] Use `if_share`, as for Egypt
- [ ] Change: ____________________

**Date:** 2026-12-23

### 16. Gifts made during life (`bequest_offsets = "credit_and_top_up_with_approval"`): your judgement needed

- **Article:** 371, quoted above.
- **File says:** what a grandchild already received is deducted, and any shortfall is topped up.
- **What the article says:** a gift equal to the bequest replaces it. It orders a top-up only when a *will* gave less ("فإن أوصى لهم بأقل"). Topping up after a smaller *gift* comes from the two articles.
- **Problem:** the app also asks about gifts to the **dead parent** and deducts them. The article speaks of what the deceased gave the grandchildren: "أعطاهم", "لهم".
- **Example:** the second commentary example, with an estate of 345,600:

| Case | Wife | Each son | Each grandson | Granddaughter |
|---|---|---|---|---|
| No gifts | 911/7680 | 6377/34560 | 49/2400 | 49/4800 |
| 1,000 given to one grandson | 257/2160 | 1799/9720 | 757/43200 for him, 49/2400 for the other | 49/4800 |
| 7,056 given to the dead daughter | 1551/12800 | 3619/19200 | 49/4000 | 49/8000 |

- **Why Egypt's value doesn't fit:** `credit_own_and_top_up` ignores gifts to the parent, but it also drops the heirs' approval that art. 371 requires (item 17). Morocco needs a new value that does both.
- **Suggested:** stop asking about and deducting gifts to the dead parent, before launch.

**Decision:**

- [x] **Keep the rule, but don't deduct gifts to the dead parent (suggested)**
- [ ] Keep deducting them
- [ ] Change: ____________________

**Date:** 2026-12-23

### 17. A will that gives a grandchild more than their part

- **Article:** 371: "وإن أوصى بأكثر، كان الزائد متوقفا على إجازة الورثة".
- **File says:** the extra needs the heirs' approval. The app doesn't ask for it, so it shows no shares.
- **Tested:** in the second commentary example a will of 7,056, exactly the grandson's part, is calculated. A will of 7,057 is refused. The order of gifts and wills matters only here, because the engine adds both together before topping up.
- **Problem:** the app gives the reason "These relatives cannot all be present together", which is wrong.
- **Suggested:** approve refusing, with a correct message before launch.

**Decision:**

- [x] **Approve refusing, with a correct message (suggested)**
- [ ] Ask about approval before launch. This delays launch.
- [ ] Change: ____________________

**Date:** 2026-12-23

### 18. When bequests together pass a third (`bequest_competing = "proportional"`): your judgement needed

> **Art. 302:** إذا ضاق الثلث عن الوصايا المتساوية رتبة تحاص أهل الوصايا في الثلث.
>
> من كانت وصيته في شيء معين أخذ حصته من ذلك الشيء بعينه. ومن كانت وصيته في غير معين أخذ حصته من سائر الثلث.
>
> يتحاص صاحب المعين بالجزء المأخوذ من نسبة قيمة المعين من مجموع التركة.

- **File says:** all bequests are reduced in proportion, citing art. 369.
- **What the articles say:** art. 369 doesn't mention competing bequests. Art. 302 covers bequests "المتساوية رتبة", of equal rank. Neither says whether the obligatory bequest has the same rank as a voluntary one.
- **What only the commentary says:** it applies art. 302 to both, so they are reduced together.
- **What the court says:** the opposite. The two articles quote rulings that take the obligatory bequest out first and let the voluntary ones share what is left of the third:
  - no. 1175, 27 December 2001, under the old code;
  - no. 155, March 2007 (one article says the 14th, the other the 17th), **under the current Code**;
  - no. 128, 21 February 2012.
- **Effect today: none.** Bequests to other people can't be entered, and a grandchild's extra is refused (item 17). I compared the values on a bequest at the limit and one above it, and the results were the same.
- **Suggested:** change the value to `obligatory_first` and cite art. 302, with a comment naming the rulings. Have a Moroccan lawyer confirm them before the app calculates bequests to others.

**Decision:**

- [x] **Change to `obligatory_first` and cite art. 302 (suggested)**
- [ ] Keep `proportional`, as in the commentary, and cite art. 302
- [ ] Change: ____________________

**Date:** 2026-12-23

### 19. A second death in the family

- **What happens:** the app calculates the bequest only in the first estate. If a later estate may owe one, it shows no shares. This protection was added for Egypt on 2026-12-23 and covers every country with this bequest, but it isn't merged yet.
- **Suggested:** approve for Beta.

**Decision:**

- [x] **Approve refusing (suggested)**
- [ ] Calculate it before launch. This delays launch.
- [ ] Change: ____________________

**Date:** 2026-12-23

---

## D. Situations where the app gives no shares

The app asks about these situations or detects them, then shows no numbers. You are confirming that refusing is acceptable for launch.

### 20. Unborn child, killing and deaths in unknown order

> **Art. 331:** لا يستحق الإرث، إلا إذا ثبتت حياة المولود بصراخ أو رضاع ونحوهما.

> **Art. 333:** من قتل موروثه عمدا، وإن أتى بشبهة لم يرث من ماله، ولا ديته، ولا يحجب وارثا.
>
> من قتل موروثه خطأ ورث من المال دون الدية وحجب.

> **Art. 283, no. 2:** عدم قتله للموصي عمدا إلا إذا أوصى له من جديد.

> **Art. 328:** إذا مات عدة أفراد، وكان بعضهم يرث بعضا، ولم يتم التوصل إلى معرفة السابق منهم، فلا استحقاق لأحدهم في تركة الآخر، سواء كانت الوفاة في حادث واحد أم لا.

- **Unborn child:** a newborn inherits only once shown to be alive. I found no article on reserving a share during pregnancy, so art. 400 sends that to the Maliki School. The app doesn't calculate it.
- **Killing:** an intentional killer inherits nothing and excludes nobody. Someone who kills by mistake inherits from the estate but not the blood money. The app refuses every killing. Its question mentions only "an heir", so it could miss a grandchild who receives a bequest. Art. 283 bars intentional killers from wills; no article applies that to the obligatory bequest.
- **Unknown order of death:** neither inherits from the other, whether or not it was one accident.
- **A child who died together with the deceased:** art. 369 says "قبله أو معه", so that child's children still get the bequest. The app handles this through the status "Died before or at the same time as the deceased". If the user also answers that nobody knows who died first, the app refuses. One article says the bequest is still due then, so refusing is cautious, not wrong.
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

### 21. Difference of religion

> **Art. 332:** لا توارث بين مسلم وغير المسلم، ولا بين من نفى الشرع نسبه.

- **The app asks:** "Do the deceased and any heir follow different religions?" and refuses if yes.
- **Suggested:** approve. The second half of the article, on paternity, is covered near the end.

**Decision:**

- [x] **Approve refusing (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-23

### 22. Apostasy: your judgement needed

- **Evidence:** a search of the whole Code found no article on apostasy.
- **Option A (suggested):** treat it as covered by item 21. An heir who left Islam has a different religion from a Muslim deceased, so the honest answer is "yes" and the app refuses. The basis is art. 332, with art. 400 for what the Code leaves unsaid.
- **Option B:** add a separate question first. This delays launch.

**Decision:**

- [x] **Option A (suggested):** covered by item 21, no separate question
- [ ] Option B: add a separate question before launch
- [ ] Change: ____________________

**Date:** 2026-12-23

### 23. Nobody left to inherit

- **Article:** 349, no. 6, quoted in item 7. The state takes the estate when there is no heir.
- **When it applies:** when only distant kin are left. A lone spouse takes everything (item 8).
- **The app:** shows no shares and names no recipient.
- **Suggested:** approve.

**Decision:**

- [x] **Approve refusing (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-23

---

## E. Remaining points

### 24. Maliki as the default School (`default_school`, `gap_provision`): your judgement needed

> **Art. 400:** كل ما لم يرد به نص في هذه المدونة، يرجع فيه إلى المذهب المالكي والاجتهاد الذي يراعى فيه تحقيق قيم الإسلام في العدل والمساواة والمعاشرة بالمعروف.

- **Evidence:** the article names the Maliki School. It also names ijtihad that serves justice, equality and good conduct.
- **Effect:** if you approve item 10, no rule in the file depends on the School any more. It would still appear as the default School beside heirs whose share no listed rule decided.
- **Suggested:** keep Maliki and keep citing art. 400 as context.

**Decision:**

- [x] **Keep Maliki and cite art. 400 (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-23

### 25. The reform of the Code

- **Status on 23 December 2026:** I found no bill adopted by the Government Council, sent to parliament or published. Law 70-03 still applies.
- **What was reported:**
  - 15 October: no bill had been tabled, and the file had passed to the new parliament ([LesMRE](https://www.lesmre.com/fr/actualites/reforme-moudawana-2026-mariage-divorce-garde-succession-mre)).
  - 2 November: the minister expected to send it to parliament within two months ([Alislah](https://alislah.ma/%D9%88%D9%87%D8%A8%D9%8A-%D8%A5%D8%AD%D8%A7%D9%84%D8%A9-%D9%85%D8%B4%D8%B1%D9%88%D8%B9-%D9%85%D8%AF%D9%88%D9%86%D8%A9-%D8%A7%D9%84%D8%A3%D8%B3%D8%B1%D8%A9-%D8%B9%D9%84%D9%89-%D8%A7%D9%84%D8%A8%D8%B1/)).
  - 25 November: he ruled out changing the inheritance rules ([TelQuel](https://telquel.ma/instant-t/2026/11/25/moudawana-abdellatif-ouahbi-ecarte-toute-modification-des-regles-dheritage_2019752)).
  - 15 December: he said the text is ready, with some points left to the King ([TelQuel](https://telquel.ma/instant-t/2026/12/16/moudawana-abdellatif-ouahbi-annonce-que-le-texte-est-pret-certaines-questions-soumises-a-larbitrage-royal_2023300)).
- **Proposals, not law:** easier lifetime gifts to daughters, wills or gifts between spouses of different religions, and keeping the family home out of the estate. The last two could affect this app if adopted.
- **Could not verify:** the draft itself, the parliament and SGG lists of bills, or the two TelQuel pages. They blocked me, so I read them only as search summaries.
- **Suggested:** launch without waiting. Check again on launch day and keep the recheck in 2027-01.

**Decision:**

- [x] **Launch without waiting; check on launch day and again in 2027-01 (suggested)**
- [ ] Wait for the new law before launching
- [ ] Change: ____________________

**Date:** 2026-12-23

### 26. The notice users see: your judgement needed

- **Now:** "Family Code of 2004; a reform is pending." In Arabic: «مدونة الأسرة لعام 2004؛ وهناك إصلاح قيد النظر.»
- **Problem:** it doesn't say what fills the gaps, that the reform isn't law, or what the shares leave out.
- **Suggested English:** "Family Code of 2004 (Law 70-03); where it is silent, the Maliki School and ijtihad apply. A reform is being prepared but is not yet law. Moroccan Jews follow their own personal status rules. A will that leaves something to other people or charities is not included in these shares."
- **Suggested Arabic:** «مدونة الأسرة لعام 2004 (القانون رقم 70.03)؛ وفيما لم يرد به نص، يرجع إلى المذهب المالكي والاجتهاد. وهناك إصلاح قيد الإعداد لم يصبح قانونا بعد. وتسري على اليهود المغاربة قواعد الأحوال الشخصية العبرية المغربية. ولا تشمل هذه الأنصبة ما أوصى به المتوفى لأشخاص آخرين أو لجهات خيرية.»
- The other six languages would be updated to match.

**Decision:**

- [x] **Use the suggested English and Arabic wording (suggested)**
- [ ] Keep the current wording
- [ ] Other wording: ____________________

**Date:** 2026-12-23

---

## Cases the app does not ask about

These aren't rule values in the file. In each, the app may show shares without a warning, or the family can't be entered. Please confirm you accept them for a Beta launch.

### Missing person

> **Art. 326:** المفقود مستصحب الحياة بالنسبة لماله، فلا يورث ولا يقسم بين ورثته، إلا بعد الحكم بتمويته، ومحتمل الحياة في حق نفسه وكذلك في حق غيره، فيوقف الحظ المشكوك فيه إلى أن يبت في أمره.

> **Art. 327:** يحكم بموت المفقود في حالة استثنائية يغلب عليه فيها الهلاك بعد مضي سنة من تاريخ اليأس من الوقوف على خبر حياته أو مماته.
>
> أما في جميع الأحوال الأخرى، فيفوض أمد المدة التي يحكم بموت المفقود بعدها إلى المحكمة، وذلك كله بعد التحري والبحث عنه بما أمكن من الوسائل بواسطة الجهات المختصة بالبحث عن المفقودين.

- The doubtful share is held back until the court decides. That is art. 326; the checklist mentions only art. 327, which covers the ruling of death. The app doesn't ask, so a missing heir may be entered as an ordinary one.

**Decision:**

- [x] **Accept for Beta, add a question later (suggested)**
- [ ] Add a question before launch. This delays launch.
- [ ] Change: ____________________

**Date:** 2026-12-23

### Divorced wife

> **Art. 122:** كل طلاق قضت به المحكمة فهو بائن، إلا في حالتي التطليق للإيلاء وعدم الإنفاق.

> **Art. 123:** كل طلاق أوقعه الزوج فهو رجعي، إلا المكمل للثلاث والطلاق قبل البناء والطلاق بالاتفاق والخلع والمملك.

> **Art. 125:** تبين المرأة بانقضاء عدة الطلاق الرجعي.

- After a revocable divorce the marriage ends only when the waiting period does, so a wife still in it should inherit. No article I found says this outright, or covers a divorce during the final illness; art. 400 applies. The app relies on the user to enter her as a wife.

**Decision:**

- [x] **Accept for Beta, add a question later (suggested)**
- [ ] Add a question before launch. This delays launch.
- [ ] Change: ____________________

**Date:** 2026-12-23

### Child whose paternity is not established

- Art. 332, quoted in item 21, bars inheritance where the law denies paternity. The app doesn't ask, so such a child could be shown inheriting from the father. An adopted child doesn't inherit either (art. 149).

**Decision:**

- [x] **Accept for Beta (suggested)**
- [ ] Add a question before launch. This delays launch.
- [ ] Change: ____________________

**Date:** 2026-12-23

### Moroccan Jews and other non-Muslim families

> **Art. 2:** تسري أحكام هذه المدونة على:
>
> 1- جميع المغاربة ولو كانوا حاملين لجنسية أخرى؛
>
> 2- اللاجئين بمن فيهم عديمو الجنسية، طبقا لاتفاقية جنيف المؤرخة بـ 28 يوليوز لسنة 1951 المتعلقة بوضعية اللاجئين؛
>
> 3- العلاقات التي يكون فيها أحد الطرفين مغربيا؛
>
> 4- العلاقات التي تكون بين مغربيين أحدهما مسلم.
>
> أما اليهود المغاربة فتسري عليهم قواعد الأحوال الشخصية العبرية المغربية.

- Moroccan Jews follow their own rules. The app doesn't ask the deceased's religion, so it would show them the general law.

**Decision:**

- [x] **Accept for Beta, and say so in the notice (suggested)**
- [ ] Accept without a message
- [ ] Show no shares for these families. This needs a new question.
- [ ] Change: ____________________

**Date:** 2026-12-23

### Wills to other people, and tanzil

> **Art. 315:** التنزيل إلحاق شخص غير وارث بوارث وإنزاله منزلته.

- The app can't include a will to anyone but these grandchildren, or a tanzil, which places a non-heir among the heirs. Art. 316 treats tanzil like a will. The heirs' shares would then look too large.

**Decision:**

- [x] **Accept for Beta with the message in item 26, calculate them later (suggested)**
- [ ] Calculate them before launch. This delays launch.
- [ ] Launch without a message
- [ ] Change: ____________________

**Date:** 2026-12-23

### Relatives that can't be entered

- Distant kin don't matter here, because they don't inherit. Remote male-line relatives do: a great-grandfather, a brother's son's son, the father's uncles and their sons. More distant grandmothers are missing too.
- If a user leaves one out, a wife alone is shown the whole estate. With an uncle's son in the family she gets only 1/4.

**Decision:**

- [x] **Accept for Beta (suggested)**
- [ ] Add a message before launch
- [ ] Change: ____________________

**Date:** 2026-12-23

---

## After your decisions

1. Create the corrected version file with the citations for items 10 and 18. Cite arts. 331, 333, 332, 328 and 349 for the refusals in section D, and correct the comment that calls the two-phase method "not statute text".
2. Record your decisions and dates in its checklist, and close each blocker with its source.
3. Change the engine as you decide: gifts to the dead parent (16), the grandson left with nothing (15), and correct messages for refused families (13, 17).
4. Change the interview: the dead child's spouse and parents (13). This is Epic 15 retro item 75, extended.
5. Update the notice in all eight languages, the Morocco section of `presets/README.md`, and the Morocco tests, which expect the old date and citations.
6. Finish the shared work for the bequest countries:
   - Epic 15 retro item 78 (open): stop recalculating the School results for the bequest prompt, guard the gifts panel against refused families, and add a capacity test for the prompt.
   - Epic 14 retro item 58 (open): run the Country capacity check on both production slots. The command accepts any Country version, but the action names only Saudi Arabia and Lebanon, so add Morocco.
   - Epic 15 retro items 70, 71 and 73 (open) and 74 (in progress): separate obligatory from voluntary bequests, explain reduced bequests, name the people in the gifts panel, and use the preset's currency.
7. Check the reform once more, then register the version and open the pull request.

### Registry test

I ran the real registry gate in a temporary folder with placeholder checks:

| File | Blockers | Result |
|---|---|---|
| Current file, 2004-02-05 | Closed | Accepted, **although item 10 cites the wrong source**: the gate can't read the law |
| Current file | Open | Refused, 12 problems |
| Current file, no checks, as it stands today | Open | Refused, 37 problems |
| Corrected file, 2021-07-29 | Closed | Accepted, Morocco listed as Beta |
| Corrected file, 2016-01-25 | Closed | Accepted, Morocco listed as Beta |
| Corrected file, 2021-07-29 | Open | Refused, 12 problems |
| Corrected file with a new gifts value (item 16) | Closed | Refused: the engine doesn't have that value yet |

"Corrected" means the citations from step 1 and `obligatory_first`. The changes in steps 3 and 4 don't exist yet, so this test says nothing about them. Nothing in the repository was registered, and no preset or checklist was edited.

**Existing tests:** the 34 Morocco tests that need no database pass. The two groups that need one, for the app path and the 50-heir limit, could not run because PostgreSQL wasn't running here.

Morocco would launch as **Beta**. Your checks don't remove that label; only a qualified reviewer's sign-off does.

## Where each blocker is covered

| Blocker | Item |
|---|---|
| `effective-date` | 1 |
| `official-arabic-text` | 2 |
| `art-372-lineage` | 11 |
| `phase-1-heir-mapping` | 12, 13 |
| `art-349-spouse-radd` | 8, 9 |
| `art-371-accounting-and-approval` | 15, 16, 17 |
| `arts-369-302-proportional-sharing` | 18, and "Wills to other people" |
| `simultaneous-deaths` | 20 |
| `arts-362-363-reading` | 5 |
| `required-topics` | 20 to 23, and "Missing person" |
| `moudawana-reform-recheck` | 25 |
| `commentary-examples-known-answer` | 14 |
