# Lebanon (Sunni) go-live review sheet

Prepared 2026-12-26 for the owner's review of `presets/lb/2011-08-29.toml`. Every "Suggested" answer is AI research. Only the ticks and dates record the owner's decisions.

**Status, 2026-12-26:** on the owner's instruction, the suggested option was ticked for items 1, 2 and 4 to 28 and for "Cases the app does not ask about", and dated 2026-12-26. Item 3 was closed later the same day: the owner said they read the official gazette and that its words match. The version file is `presets/lb/2025-05-01.toml`. Nothing is registered.

## Summary

**Don't register the current file.** Its shares are mostly right, but its legal basis is out of date. On 1 May 2025 Lebanon published a full family code for the Sunni courts, with its own inheritance book (arts. 391 to 448). The file doesn't know about it.

| Problem | Example | The file gives | The law in force | Item |
|---|---|---|---|---|
| Every rule is marked "the law is silent" and rests on art. 242 of the 1962 law | Every family | A source that no longer sets the rule | The 2025 code sets seven of the eight rules itself | 1, 4 |
| Distant kin are refused | Paternal aunt, maternal uncle | No shares | **2/3, 1/3** | 11 |
| Miri land follows another law, and the app never asks | Wife, son, daughter | 1/8, 7/12, 7/24 | **1/4, 3/8, 3/8** on miri land (worked out by hand) | 16 |
| Foreigners and property abroad are never mentioned | A Syrian who dies in Beirut | Shares | Their national law | 17 |
| Druze users are sent to the wrong law | "Another religion" | "falls under the 1959 law for non-Muslims" | The Druze have their own law | 14 |

- **I opened the official text.** The government site has a scan of the gazette. I read the wills, inheritance and final articles in full.
- **The Hanafi values hold up.** The code gives the grandfather, the father's mother, the return of the surplus and the spouse exactly as the file does. The engine matched all 19 examples that I tested from arts. 441 and 442.
- **No obligatory bequest.** The code has a complete book on wills and none of its articles creates one (item 12).
- **A spouse alone does not take everything.** Art. 392 says so directly (item 10).
- **Most need your judgement:** 1, 2, 10, 13, 15, 16, 17 and 28.
- **New app work:** items 13, 14, 16, 17, 20, 25 and 26, all of it wording or one question the app already has. No new engine rule is needed if you follow the suggestions.

## Sources

| Source | Status | Used for |
|---|---|---|
| [Official Gazette no. 19, 1 May 2025, pp. 1105 to 1142](https://pcm.gov.lb/wp-content/uploads/2026/11/gz2025-j19-kmc13.pdf): Supreme Sunni Islamic Council Decision 13/2025, "the 2025 code" | **Official. Opened** (scan) | Almost every item |
| [Law 177/2011](https://legiliban.ul.edu.lb/LawView.aspx?opt=view&LawID=229134), Gazette no. 41, 3 September 2011 | State university database. Opened | Items 1, 4 |
| [Sharia courts law, 16 July 1962](https://legiliban.ul.edu.lb/LawView.aspx?opt=view&LawID=244292), with arts. 382 to 492 | State university database. Opened | Items 10, 13, 16, 17, 23 |
| [Council Decision 46/2011](https://legiliban.ul.edu.lb/LawView.aspx?opt=view&LawID=230626), Gazette no. 2, 12 January 2012 | State university database. Opened, all 46 articles | Item 12 |
| [Inheritance law for non-Muslims, 23 June 1959](https://legiliban.ul.edu.lb/LawView.aspx?opt=view&LawID=244354) | State university database. Opened | Items 14, 16 |
| [Ottoman law on the transfer of miri land, 1331 AH (1913)](https://legiliban.ul.edu.lb/LawView.aspx?opt=view&LawID=258038) | State university database. Opened | Item 16 |
| [Property Code, Decision 3339/1930](https://legiliban.ul.edu.lb/LawView.aspx?opt=view&LawID=177709) | State university database. Opened | Items 16, 17 |
| [Decision 60 L.R./1936](https://legiliban.ul.edu.lb/LawView.aspx?opt=view&LawID=183853) on religious communities | State university database. Opened | Items 15, 17 |
| [Druze personal status amendment, 17 October 2017](https://legiliban.ul.edu.lb/LawView.aspx?opt=view&LawID=274009) | State university database. Opened | Item 14 |
| [Alawite community law 449/1995](https://legiliban.ul.edu.lb/LawView.aspx?opt=view&LawID=185017) | State university database. Opened | Item 14 |
| [Druze community site, mouwahidoundruze.gov.lb](https://mouwahidoundruze.gov.lb/maaref/2/14) | Community authority. Opened | Item 14 |
| [Compilation "الارث عند المحمديين فقط"](https://legiliban.ul.edu.lb/LawView.aspx?opt=view&LawID=258041) | **Unofficial.** It has no real number or date | Item 2 |
| Kallas law firm, [on the 2025 code](https://klfi.net/blog-sunni-family-code-2025/) (8 July 2026) and on heirs' certificates | **Unofficial** | Items 16, 28 |
| itihad.org, fatwa 5148, and a post on the mohamoon-montada forum | **Unofficial** | Item 12 |
| 1917 Ottoman Family Rights Law | **Not opened.** I found only descriptions of it | Item 4 |
| mahkama.net, eastlaws.com, chehablawyers.com, SSRN | **Not opened:** they refused my requests | Nothing |

**About the Arabic.** The gazette file is an image without text. I typed its quotations by eye from a low-resolution scan and compared the key articles a second time. A small mistake is possible, which is why item 3 asks you to check the words that matter.

**What I read in the 2025 code.** I read the introduction and arts. 353 to 453 in full, and most of the articles on divorce, waiting periods and lineage. I did not read the rest of the marriage, maintenance and custody articles.

**Later changes.** I searched for Council decisions after May 2025 and found only administrative ones. **That is not proof that the code is unchanged.**

**Looked for and not found:** a court judgment on shares under the code, a judgment about a spouse as the only heir, and a judgment about the estate of someone who changed sect. The code's own worked examples are the best published ones I found.

**What changed**

| Point | Before May 2025 | Now |
|---|---|---|
| Source of the shares | Hanafi School, through art. 242 | The 2025 code, arts. 391 to 448 |
| Where the law is silent | Ottoman law of 1917, then Hanafi | Hanafi, through art. 452 |
| Shares in the families the app covers | Hanafi | The same, as far as I can see |

## How to fill this in

For each item, read the article, tick one option (`[x]`) and write the date you read it. The suggested option is in bold.

Shares come from the real engine unless a table says "by hand". "File" means the current file. "Suggested" means the same engine with `distant_kin = "ranked_classes"`. Shares follow the order in which the family is listed. "Gap" means the file says the law is silent and falls back on the Hanafi School.

---

## A. The version and its legal basis

### 1. The version date: your judgement needed

> **2025 code, art. 453:** يعمل بهذا النظام عقب نشره في الجريدة الرسمية، ويلغى حكماً كل نص آخر يخالف أحكامه أو يتعارض معه.
>
> **Law 177/2011, art. 3:** يعمل بهذا القانون فور نشره في الجريدة الرسمية.

- **File says:** 2011-08-29. That is the day Law 177 was signed. It took effect when it was published, on **3 September 2011**.
- **Why a new file is needed:** the 2025 code now sets the rules, and a merged version file can't be edited.

| Option | What the date is |
|---|---|
| **2025-05-01** | The code is published and takes effect |
| 2025-04-19 | The Council adopts the code |
| 2011-09-03 | Law 177 takes effect. This would keep the old basis |

- **Registry test:** a 2025-05-01 file beside the current one passed the gate, and only the new file was offered.
- **Suggested:** 2025-05-01. Never register the 2011-08-29 file.

**Decision:**

- [x] **New file dated 2025-05-01 (suggested)**
- [ ] 2025-04-19
- [ ] Change: ____________________

**Date:** 2026-12-26

### 2. Earlier deaths (`applies_from`): your judgement needed

> **2025 code, art. 450:** تسري أحكام هذا النظام على الدعاوى التي لا زالت قيد النظر في المحاكم الشرعية السنية في لبنان بدايةً واستئنافاً، ولا تسري أحكام هذا النظام على الدعاوى التي صدر بموجبها أحكام مبرمة.

- **The law:** the code reaches cases still before the courts, but not cases with a final judgment. It has no rule based on the date of death.
- **Do the shares differ for an older death?** I found no difference in the families the app covers. Before the code, the judge applied Hanafi. The unofficial compilation gives the same rules: the grandfather excludes siblings, nothing returns to the spouse, and distant kin inherit.
- **Example:** grandfather and full brother gives 1, 0 before and after.

| Option | Result | Work |
|---|---|---|
| **Don't ask** | Older deaths get the same shares | None |
| Ask about deaths before 2025-05-01 | They get no shares | None. The setting exists and passed the gate |

- **Suggested:** don't ask. Refusing would withhold shares that I believe are the same.

**Decision:**

- [x] **Don't ask (suggested)**
- [ ] Ask, and refuse deaths before 2025-05-01
- [ ] Change: ____________________

**Date:** 2026-12-26

### 3. Reading the official text: only you can do this

- **What to open:** the gazette link in the Sources table, pages 1132 to 1142.
- **Check these words first,** because a small difference would change shares:

| Article | Words to check | Why |
|---|---|---|
| 411 | «وبالأب والجد» | The grandfather excludes siblings |
| 403 | «إنَّ أم الأب لا ترث مع الأب وترث مع الجد» | The father's mother |
| 392 | «غير الزوج والزوجة، فإنهما لا يرثان كل التركة» | A spouse alone |
| 442 | «إلا على الزوجين» | No return to a spouse |
| 447 | «الثلثان لقرابة الأب، والثلث لقرابة الأم» | Aunts and uncles |
| 452 | «أرجح الأقوال في مذهب الإمام أبي حنيفة النعمان» | Where the code is silent |

**Decision:**

- [x] I read these articles in the official text and they match the quotations below
- [ ] They differ here: ____________________

**Date:** 2026-12-26 (confirmed by the owner the same day: the words match; arts. 391 to 453 of the gazette and arts. 18 and 242 of the 1962 law)

### 4. The order of sources and the gap sentence

> **Art. 242 as amended in 2011:** أولا: يصدر القاضي السني حكمه طبقا للأحكام المنصوص عليها في القرارات الصادرة عن المجلس الشرعي الاسلامي الأعلى في الأحوال الشخصية للمسلمين السنة […] في حال عدم وجود أي نص يرجع القاضي السني الى قانون حقوق العائلة العثماني الصادر في 25/10/1917 والا فيحكم طبقا لأرجح الاقوال من مذهب الامام أبي حنيفة.
>
> **2025 code, art. 452:** عند عدم وجود نص في هذا النظام فيُطبِّق القاضي الشرعي السني أرجح الأقوال في مذهب الإمام أبي حنيفة النعمان رضي الله تعالى عنه.

- **The order is confirmed:** Council decisions first, then the 1917 law, then the preferred Hanafi opinion.
- **Does the 1917 law cover inheritance?** Descriptions of it mention only marriage and divorce. I couldn't open its text, so this is unconfirmed. It hardly matters now, because the code covers inheritance and art. 452 goes straight to Hanafi.
- **File does:** marks all eight rules as gaps and cites art. 242.
- **Example:** for grandfather and full brother (1, 0), the app says the law is silent. In fact art. 411 decides it.
- **App work:** none. The current gap sentence is accurate for art. 452. The new file cites the articles in items 5 to 11.
- **Suggested:** cite the code for each rule it settles, and art. 452 for the one it doesn't (item 7).

**Decision:**

- [x] **Cite the code, with art. 452 for gaps (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-26

---

## B. The rules that decide shares

### 5. Grandfather with siblings (`grandfather_with_siblings = blocks`, marked as a gap)

> **Art. 411:** الأخوة والأخوات لأبوين، والأخوة والأخوات لأب، كلهم يسقطون بالابن وابن الابن وإن سفل، وبالأب والجد […]
>
> **Art. 403(3):** إنَّ الإخوة الأشقاء أو لأب يسقطون مع الأب إجماعاً ولا يسقطون مع الجد إلا عند أبي حنيفة.

- **The law:** the grandfather excludes them. Arts. 415 and 424 say the same. Art. 403 only reports that this is Abu Hanifa's view. The list for the paternal brother in art. 425 leaves the grandfather out, but art. 411 covers that case.

| Family | File and suggested | If they shared |
|---|---|---|
| Grandfather, full brother | 1, 0 | 1/2, 1/2 |
| Grandfather, full sister | 1, 0 | 2/3, 1/3 |
| Mother, grandfather, two full brothers | 1/6, 5/6, 0, 0 | 1/6, 5/18, 5/18, 5/18 |

- **Suggested:** keep `blocks`. Cite arts. 411, 415 and 424.

**Decision:**

- [x] **Keep, and cite the code (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-26

### 6. Akdariyya and Malikiyya (both `false`, marked as gaps)

- **The law:** the articles in item 5 settle both cases, because the siblings are excluded before either question arises.

| Family | File and suggested | If they shared |
|---|---|---|
| Akdariyya: husband, mother, grandfather, full sister | 1/2, 1/3, 1/6, 0 | 1/3, 2/9, 8/27, 4/27 |
| Malikiyya: husband, mother, grandfather, two maternal brothers, paternal brother | 1/2, 1/6, 1/3, 0, 0, 0 | 1/2, 1/6, 1/6, 0, 0, 1/6 |

- **Suggested:** keep both. Cite art. 411.

**Decision:**

- [x] **Keep both, and cite art. 411 (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-26

### 7. Mushtaraka (`false`, marked as a gap)

> **Art. 414:** العاصب شرعاً كل من حاز جميع التركة إذا انفرد أو حاز ما أبقته الفرائض […]

- **The law:** the code doesn't mention the case. A full brother takes what the fixed shares leave, and here they leave nothing. That is also the Hanafi rule.

| Family | File and suggested | If they shared |
|---|---|---|
| Husband, mother, maternal brother, maternal sister, full brother | 1/2, 1/6, 1/6, 1/6, 0 | 1/2, 1/6, 1/9, 1/9, 1/9 |

- **Suggested:** keep `false` as a Hanafi gap through art. 452. Citing art. 414 instead would also pass the gate, but the article doesn't name this case.

**Decision:**

- [x] **Keep as a gap, through art. 452 (suggested)**
- [ ] Keep, but cite art. 414
- [ ] Change: ____________________

**Date:** 2026-12-26

### 8. The father and his own mother (`father_blocks_his_mother = true`, marked as a gap)

> **Art. 403(1):** إنَّ أم الأب لا ترث مع الأب وترث مع الجد.
>
> **Art. 413:** […] وتسقط الجدّات الأبويَّات دون الأميَّات بالأبّ، وكذلك تسقط الأبويَّات بالجدّ إلا أمّ الأب وإن علت، فإنَّها ترث مع الجدّ […]

| Family | File and suggested | If he didn't exclude her |
|---|---|---|
| Father, paternal grandmother | 1, 0 | 5/6, 1/6 |
| Grandfather, paternal grandmother | 5/6, 1/6 | 5/6, 1/6 |

- **Suggested:** keep `true`. Cite arts. 403 and 413.

**Decision:**

- [x] **Keep, and cite the code (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-26

### 9. Returning the surplus to the relatives (`radd_position = radd`, marked as a gap)

> **Art. 442:** الرد ضد العول، وهو رد ما فضل عن فرض ذوي الفروض ولا مستحق له من العصبة، فيرد ما فضل على ذوي الفروض بقدر سهامهم، إلا على الزوجين […]

The code publishes its own examples. The engine matches every one below, with the current file and with the suggested one.

| Published in art. 442 | The code and the engine |
|---|---|
| Two daughters | 1/2, 1/2 |
| Grandmother, maternal sister | 1/2, 1/2 |
| Mother, two maternal siblings | 1/3, 1/3, 1/3 |
| Daughter, son's daughter | 3/4, 1/4 |
| Daughter, mother | 3/4, 1/4 |
| Two daughters, mother | 2/5, 2/5, 1/5 |
| Daughter, son's daughter, mother | 3/5, 1/5, 1/5 |
| Full sister, mother | 3/5, 2/5 |
| Full sister, two maternal sisters | 3/5, 1/5, 1/5 |
| Husband, three daughters | 1/4 each |
| Wife, grandmother, two maternal sisters | 1/4 each |

The engine also matches the examples of reduced shares in art. 441:

| Published in art. 441 | Base | The engine |
|---|---|---|
| Husband, two full sisters | 7 | 3/7, 2/7, 2/7 |
| The same, with the mother | 8 | 3/8, 1/4, 1/4, 1/8 |
| The same, with a maternal brother | 9 | 1/3, 2/9, 2/9, 1/9, 1/9 |
| The same, with a second maternal brother | 10 | 3/10, 1/5, 1/5, 1/10, 1/10, 1/10 |
| Wife, two full sisters, mother | 13 | 3/13, 4/13, 4/13, 2/13 |
| The same, with a maternal brother | 15 | 1/5, 4/15, 4/15, 2/15, 2/15 |
| The same, with a second maternal brother | 17 | 3/17, 4/17, 4/17, 2/17, 2/17, 2/17 |
| Wife, two daughters, mother, father | 27 | 1/9, 8/27, 8/27, 4/27, 4/27 |

- **Suggested:** keep `radd`. Cite arts. 393 and 442, and use these examples as tests.

**Decision:**

- [x] **Keep, and cite the code (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-26

### 10. A spouse as the only heir (`spouse_radd = excluded`, marked as a gap): your judgement needed

> **Art. 392(4):** قسمة الباقي إذا تعددت الورثة الذين ثبت إرثهم بالكتاب أو السنة أو الإجماع، وإلا فالكل لواحد منهم إذا انفرد غير الزوج والزوجة، فإنهما لا يرثان كل التركة […]
>
> **Art. 393(7):** الموصى له بجميع المال، وهو من أوصى له شخصٌ لا وارث له غير أحد الزوجين، أو لا وارث له أصلاً، فله باقي التركة بعد نصيب الزوج أو الزوجة أو كلها.
>
> **Art. 393(8):** بيت المال يوضع فيه المال الذي لا مستحق له ممن ذكر بطريق الحفظ ويصرف في مصارفه.

- **The law:** the spouse keeps only the fixed share. The rest goes to distant kin, then to a relative the deceased acknowledged, then to a person who was willed everything, then to the public treasury.
- **What the courts do with the rest:** I found no judgment. For an estate with no known heir, art. 374 of the 1962 law hands it to the Islamic endowments after five years:

> **1962 law, art. 374:** بعد مضي خمس سنوات على الوفاة دون ظهور وارث يتخذ القاضي قرارا في غرفة المذاكرة بتسليم اموال التركة للاوقاف الاسلامية.

- **A will changes this.** Under art. 360, spouses may will property to each other when there is no other heir.

| Family | `excluded` (file) | `last` | `included` | `before_distant_kin` |
|---|---|---|---|---|
| Wife | No shares | 1 | 1 | 1 |
| Wife, daughter | 1/8, 7/8 | 1/8, 7/8 | 1/5, 4/5 | 1/8, 7/8 |
| Wife, maternal uncle | 1/4, 3/4 | 1/4, 3/4 | 1/4, 3/4 | 1, 0 |

The fifth value, `included_before_distant_kin`, gives 1; then 1/5, 4/5; then 1, 0.

| Option | Work |
|---|---|
| **Keep `excluded`. A spouse alone gets the "no heirs" message and no shares** | None |
| Show 1/4 or 1/2 and say where the rest goes | New engine outcome and text |
| `last`: the spouse takes everything | None, but it contradicts art. 392 |

- **Suggested:** keep `excluded` for launch, citing arts. 392 and 442. Showing the spouse's own share is a good later improvement.

**Decision:**

- [x] **Keep, and refuse a spouse alone (suggested)**
- [ ] Show the spouse's share and name the rest (new work)
- [ ] Change: ____________________

**Date:** 2026-12-26

### 11. Distant kin (`distant_kin = refused`, marked as a gap)

> **Art. 443:** ذوو الأرحام على أربعة أصناف بعضها أولى بالميراث من بعض على الترتيب في المواد الآتية.
>
> **Art. 444:** […] وإن كانوا ذكوراً وإناثاً فللذَّكر مثل حظ الأنثيين […]
>
> **Art. 447:** […] وإن كان حيز قرابتهم مختلفاً فلا اعتبار لقوة القرابة ويكون الثلثان لقرابة الأب، والثلث لقرابة الأم […]

- **The law:** it isn't silent. There are four classes: the daughters' descendants, then excluded grandparents, then the children of sisters and similar relatives, then aunts and uncles. The nearest class takes everything. Males get double. **The file is wrong to refuse.**
- **Existing value:** `ranked_classes`, already used by Egypt. It matches the class order, the male and female shares, and the 2/3 and 1/3 split.

| Family | File | `ranked_classes` | `ranked_classes_equal` | `tanzil_equal` |
|---|---|---|---|---|
| Daughter's son, daughter's daughter | No shares | **2/3, 1/3** | 1/2, 1/2 | 1/2, 1/2 |
| Daughter's son, paternal aunt | No shares | **1, 0** | 1, 0 | 1/2, 1/2 |
| Daughter's son, maternal grandfather | No shares | **1, 0** | 1, 0 | 3/4, 1/4 |
| Maternal grandfather, paternal aunt | No shares | **1, 0** | 1, 0 | 1/3, 2/3 |
| Paternal aunt, maternal uncle | No shares | **2/3, 1/3** | 2/3, 1/3 | 2/3, 1/3 |
| Maternal uncle, maternal aunt | No shares | **2/3, 1/3** | 1/2, 1/2 | 1/2, 1/2 |
| Wife, paternal aunt, maternal uncle | No shares | **1/4, 1/2, 1/4** | 1/4, 1/2, 1/4 | 1/4, 1/2, 1/4 |

`first_class_equal` divides only the daughters' children, in equal parts, and refuses the others. It doesn't fit either.

- **Full or half aunts and uncles:** art. 447 puts full ones first. The app's labels already say "father's full sister" and "mother's full brother", so that fits.
- **One limit:** the app can't enter the third class, such as a sister's child or a brother's daughter. They come before aunts and uncles. If a user leaves out a niece and enters only an aunt, the aunt wrongly gets everything. The notice should say so (item 25).
- **Suggested:** `ranked_classes`, citing arts. 443 to 448.

**Decision:**

- [x] **Use `ranked_classes` (suggested)**
- [ ] Keep refusing
- [ ] Change: ____________________

**Date:** 2026-12-26

---

## C. The obligatory bequest

### 12. Grandchildren whose parent died first (no bequest rules in the file)

- **The law:** the code's book on wills (arts. 353 to 376) treats a will as a voluntary gift. None of its articles gives grandchildren an automatic share. Where the code is silent, Hanafi applies, and Hanafi has no such bequest.
- **Decision 46/2011:** all 46 articles cover dower, maintenance, custody and minors' marriage. None covers inheritance or a bequest. By their titles, its later amendments cover the same subjects.
- **Practice (unofficial):** fatwa 5148 on itihad.org says «وأما في لبنان فلا يُعمل بالوصية الواجبة». A forum post says the Supreme Sharia Court rejected it. I couldn't open that judgment.
- **How sure is this?** The code never says "there is no obligatory bequest". This rests on a complete set of articles with no such rule, plus the practice sources. That is strong, but it isn't an express statement.

| Family | File and suggested |
|---|---|
| Son, dead son's son | 1, 0 |

- **Suggested:** give none. The gate needs no citation for this. Record arts. 353 to 376 and 452 in the checklist.

**Decision:**

- [x] **No obligatory bequest (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-26

---

## D. Who and what these shares cover

### 13. The Sunni question: your judgement needed

> **1962 law, art. 60:** في مسائل الارث والوصية والوقف اذا كان الورثة او الموصى لهم او مستحقو الوقف من مذهبين مختلفين فان محكمة مذهب المتوفى او الواقف تكون هي ذات الاختصاص .

- **The law:** the deceased's own community decides, not the heirs'. The file asks about the right person.
- **File does:** asks "Was the deceased Sunni?". Shia, another religion and not known all get no shares. I tested the three answers and each gave its own refusal.
- **What is unclear:** the question doesn't say *when*. A person can change community (item 15).
- **Example:** a Sunni man with a Shia wife, a son and a daughter stays under these rules: 1/8, 7/12, 7/24.
- **App work:** wording only, in eight languages. Lebanon is the only country using this question.

| Language | Suggested question |
|---|---|
| English | Was the deceased registered as Sunni when they died? |
| Arabic | هل كان المتوفى مقيّدًا على المذهب السني عند وفاته؟ |
| French | Le défunt était-il inscrit comme sunnite au moment de son décès ? |

**Decision:**

- [x] **Keep the question with the new wording (suggested)**
- [ ] Keep the current wording
- [ ] Change: ____________________

**Date:** 2026-12-26

### 14. Shia, Alawite, Druze and other communities

> **1959 law, art. 128:** لا يطبق هذا القانون على تركات ابناء الطوائف المحمدية
>
> **Druze law, art. 169 as amended in 2017:** يرجع في مسائل الارث الى احكام الفرائض الشرعية باستثناء الاحكام المتعلقة منها بالآتي: […] فتعتبر في هذه الحالة البنت او اكثر عصبة بنفسها وتقطع الميراث وترث كامل تركة مورثها بعد ان يأخذ اصحاب الفروض فروضهم. […] فإن الفرع المتوفى قبل وفاة مورثه تقوم فروعه مقامه وتأخذ نصيبه كما لو كان حياً.

| Community | What applies | What the app tells them today |
|---|---|---|
| Shia | Ja'fari rules and courts (art. 242) | Correct |
| Alawite | Ja'fari rules (Law 449/1995) | The same text would be right, but the answer doesn't name them |
| Druze | Their own law: Hanafi with important exceptions, and free wills | **Wrong.** It names the 1959 law, which excludes Muslim communities |
| Christians, Jews | The 1959 law | Correct |

- **Example:** wife, daughter, full brother. The Sunni rules give 1/8, 1/2, 3/8. Under the Druze article the daughter excludes the brother: 1/8, 7/8, 0 (worked out by hand).
- **App work:** change two answer labels and two refusal texts. No engine work.

| Text | Now | Suggested |
|---|---|---|
| Answer | Shia | Shia or Alawite |
| Answer | Another religion | Another community (Druze, Christian or other) |
| Refusal for another community | "falls under the 1959 law for non-Muslims" | The Druze have their own inheritance rules, and the 1959 law covers non-Muslims. Mawareeth covers neither, so no shares are shown. |

**Decision:**

- [x] **Correct these texts (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-26

### 15. Someone who changed sect or religion: your judgement needed

> **Decision 60 L.R./1936, art. 11:** كل من ادرك سن الرشد وكان متمتعا بقواه العقلية يمكنه ان يترك او يعتنق طائفة ذات نظام شخصي معترف بها ويكون لهذا الترك او الاعتناف مفعوله المدني ويمكنه ان يحصل على تصحيح القيود المختصة به في سجل النفوس […]

- **The law:** a change has civil effect, and the civil register can be corrected. For inheritance this points to the community at death. **I couldn't confirm that this decision applies to Muslims,** and I found no judgment about a convert's estate.
- **File does:** nothing. The notice only says that changing sect changes the law.
- **Leaving Islam** is separate. See item 22.
- **Example:** wife and daughter of a man who became Sunni gives 1/8, 7/8. If the register still shows another community, a court could reach a different result.

| Option | Work |
|---|---|
| **Use the register wording in item 13, and tell anyone unsure to answer "Not known", which shows no shares** | A short hint |
| Add a question: "Did the deceased ever change sect or religion?" and refuse on yes | New question and text |
| Notice only | None |

**Decision:**

- [x] **Register wording and a hint (suggested)**
- [ ] Add a separate question
- [ ] Notice only
- [ ] Change: ____________________

**Date:** 2026-12-26

### 16. Miri land: your judgement needed

> **Property Code, art. 6:** العقارات الاميرية = هي العقارات التي تكون "رقبتها" للدولة ويجوز ان يجري عليها حق "تصرف ".
>
> **Miri land law, 1331 AH, art. 2:** […] ان الذكور والاناث من الاولاد والاحفاد متساوون في حق الانتقال.
>
> **Art. 7:** ان زوج او زوجة من يتوفى عند الاجتماع مع اصحاب حق الانتقال الذين في الدرجة الاولى ينال حصة الربع وعند الاجتماع مع اصحاب حق الانتقال الذين في الدرجة الثانية او مع الجد والجدة ينال حصة النصف […]

- **The law:** miri land is land the State owns and people hold rights to use. It passes under its own law. Sons and daughters are equal, a spouse gets a quarter beside children, and a dead child's children take that child's place.
- **Is it still in force for Muslims?** Yes, according to the database's editorial note: «ان هذا القانون ساري المفعول بحق تركات المسلمين فقط». Art. 129 of the 1959 law repealed it for non-Muslims. The Kallas law firm says a **civil** court issues the heirs' certificate for miri land for all Lebanese. I found nothing in the 2025 code about miri land.
- **File does:** applies the Sunni shares to everything, silently.

| Family | App (Sunni shares) | Miri law, **by hand** |
|---|---|---|
| Wife, son, daughter | 1/8, 7/12, 7/24 | 1/4, 3/8, 3/8 |
| Wife, full brother, no living parents | 1/4, 3/4 | 1/2, 1/2 |
| Son, dead son's son | 1, 0 | 1/2, 1/2 |

The last column isn't from the engine, which doesn't have this law.

| Option | Work |
|---|---|
| **Ask. If yes, show no shares, and tell the user to leave the miri land out and run the rest again** | Reuse the `other_law` setting, with Lebanese wording (item 17) |
| Warn in the notice only | Text |
| Calculate miri shares | A large new engine rule |

- **Suggested:** ask and refuse. A notice alone is easy to miss, and the shares are very different.

**Decision:**

- [x] **Ask and refuse (suggested)**
- [ ] Notice only
- [ ] Change: ____________________

**Date:** 2026-12-26

### 17. Property abroad and foreign nationals: your judgement needed

> **Decision 60 L.R./1936, art. 10:** اما الاجانب وان كانوا ينتمون الى طائفة معترف بها ذات نطام للاحوال الشخصية فانهم يخضعون في شؤون الاحوال الشخصية لاحكام قانونهم الوطني.
>
> **Property Code, art. 231:** […] تخضع تركة الاجنبي العقارية بوصية او غير وصية لاحكام قوانين بلاده,

- **Foreign nationals:** these texts send them to their national law. Art. 18 of the 1962 law also closes the Sharia courts to some foreigners.
- **Property abroad:** the country where it lies may apply its own law. I found no Lebanese article on this in the texts I read.
- **File does:** nothing.
- **Example:** a Syrian man leaves a son and a dead son's son. The app gives 1, 0. The itihad fatwa says Syria applies the obligatory bequest, so the grandson would get a part there.
- **Existing setting:** `other_law`. It asks one yes/no question and refuses on yes. I tested it for Lebanon and it works, but its refusal text names the UAE law, so Lebanon needs its own wording:

| Language | Suggested question for items 16 and 17 together |
|---|---|
| English | Does this estate include miri (amiri) land or property outside Lebanon, or was the deceased not Lebanese? |
| Arabic | هل تشمل هذه التركة أراضي أميرية أو أموالًا خارج لبنان، أو كان المتوفى غير لبناني؟ |
| French | Cette succession comprend-elle des terres miri (amiri) ou des biens hors du Liban, ou le défunt n'était-il pas libanais ? |

**Suggested refusal:** "A different law can decide this estate or part of it, so no shares are shown. If only some of the property is miri land or outside Lebanon, leave it out and check the rest again."

**Decision:**

- [x] **One question for miri land, property abroad and foreigners (suggested)**
- [ ] Separate questions (new work)
- [ ] Notice only
- [ ] Change: ____________________

**Date:** 2026-12-26

---

## E. Situations where the app gives no shares

The file already refuses items 18 to 21. I tested each "yes" answer. **Suggested for all:** keep the refusal and cite the article.

### 18. Unborn child

> **Art. 435:** يوقف للحمل من التركة نصيب ابن واحد أو بنت واحدة أيُّها كان أكثر، هذا لو كان الحمل يشارك الورثة أو يحجبهم حجب نقصان، فلو كان يحجبهم حجب حرمان وقف الكل […]

- **The law:** hold back the larger of one son's or one daughter's share, and correct it after the birth.
- **Example:** wife and son get 1/8, 7/8. If a second son is born, they get 1/8, 7/16, 7/16.
- **File does:** asks, and refuses on yes.

| Option | Work |
|---|---|
| **Keep refusing, cite art. 435** | None |
| Calculate the held share | New engine rule |

**Decision:**

- [x] **Keep refusing (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-26

### 19. Simultaneous deaths

> **Art. 439:** لا توارث بين الغرقى والهدمى والحرقى إذا كانوا ممَّن يرث بعضهم بعضاً، لأنَّه لا يُعلم أيهما مات أولاً، ويقسم مال كل منهم على ورثته الأحياء.

- **The law:** they don't inherit from each other. Each estate goes to its living heirs.
- **Example:** a man and one of his two sons die together. The other son takes everything: 1. If the dead son were counted, each would get 1/2.
- **File does:** asks, and refuses on yes.
- **Other option:** treat them as not inheriting. This needs new app work.

**Decision:**

- [x] **Keep refusing, cite art. 439 (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-26

### 20. An heir who killed the deceased

> **Art. 394(1):** القتل الذي يتعلق به حكم القصاص أو الكفارة، وهو إمّا عمد […] أو شبه عمد […] أو خطأ كأن رمى صيداً فأصاب إنساناً […] إمّا إذا قتل مورثه قصاصاً أو حدّاً أو دفعاً عن نفسه فلا حرمان من الإرث، وكذا لو كان القتل تسبباً بلا مباشرة، أو كان القاتل صبياً أو مجنوناً […]

- **The law:** a direct killing bars the heir, **even by accident**. Self-defence, indirect causes, and a killer who is a child or insane don't.
- **Example:** two sons get 1/2, 1/2. If one is barred, the other takes 1.
- **File does:** asks "Did an heir kill the deceased?" and refuses on yes. That is cautious and safe. The risk is a user who answers "no" because it was an accident.
- **App work:** one hint for Lebanon: "Answer yes even if it was an accident."

**Decision:**

- [x] **Keep refusing, cite art. 394, add the hint (suggested)**
- [ ] Keep refusing, without the hint
- [ ] Change: ____________________

**Date:** 2026-12-26

### 21. Difference of religion

> **Art. 394(2):** اختلاف الدين فلا يرث الكافر من المسلم ولا المسلم من الكافر […]
>
> **Art. 434:** المحروم من الإرث بمانع من موانعه المبينة في الباب الثاني لا يحجب أحداً من الورثة […]

- **The law:** a non-Muslim heir doesn't inherit from a Sunni, and doesn't reduce anyone else's share. A will to them is valid (art. 368). Sunni and Shia heirs have the same religion, so this doesn't affect them.
- **Example:** a Christian wife and a son. She gets nothing and the son takes 1. If the app didn't ask, it would give 1/8, 7/8.
- **File does:** asks, and refuses on yes.

| Option | Work |
|---|---|
| **Keep refusing, cite art. 394** | None |
| Leave the barred heir out and calculate the rest | New app work. Useful later, because mixed marriages are common in Lebanon |

**Decision:**

- [x] **Keep refusing (suggested)**
- [ ] Calculate without the barred heir (new work)
- [ ] Change: ____________________

**Date:** 2026-12-26

### 22. Leaving Islam (apostasy)

> **Art. 394(2):** […] بخلاف المرتد فإنَّه يرثه قريبه المسلم أي يرث ماله الذي اكتسبه المرتد في حال إسلامه وأما ما اكتسبه في حال ردته فيوضع في بيت المال، هذا في حق المرتد الذكر، وإمّا المرأة المرتدة فيرث قريبها المسلم ما اكتسبته في حال إسلامها وفي حال ردتها.
>
> **Art. 224:** إذا ارتد أحد الزوجين عن الإسلام انفسخ الزواج ووقعت الفرقة بينهما للحال […]

- **The law:** Muslim relatives inherit what a man earned before he left Islam. For a woman, they inherit everything. The marriage also ends at once.
- **File does:** no separate question. If the *deceased* left Islam, a careful user answers "another community" and gets no shares. If an *heir* did, the religion question catches it.
- **Example:** a son who left Islam and a daughter. The app refuses on "yes" to different religions. Without him the daughter takes 1. If he were counted, they would get 2/3, 1/3.
- **Suggested:** no separate question. Cite art. 394 for this topic.

**Decision:**

- [x] **No separate question (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-26

### 23. No heirs

- **The law:** art. 393(6) to (8) and art. 374 of the 1962 law, quoted in item 10.
- **Example:** a wife alone gets no shares, with the message that part of the estate would have no heir.
- **File does:** refuses. That text is accurate, except that the law does say where the rest goes.
- **Suggested:** keep the refusal and cite art. 393.

**Decision:**

- [x] **Keep refusing, cite art. 393 (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-26

### 24. Missing person

> **Art. 436:** المفقود من انقطع خبره ولا يُدرى حياته ولا موته، وحكمه أن يوقف نصيبه من مال مورِّثه كما في الحمل […]

- **The law:** hold back the missing heir's share. If that heir would exclude the others, hold back everything.
- **File does:** nothing. The app doesn't ask in any country.
- **Example:** two sons, one missing. The app gives 1/2, 1/2. The law gives the present son 1/2 and holds the other half.

| Option | Work |
|---|---|
| **Say it in the notice** | Text |
| Add a question that refuses | New question and refusal |

**Decision:**

- [x] **Notice only (suggested)**
- [ ] Add a question
- [ ] Change: ____________________

**Date:** 2026-12-26

---

## F. Texts, currency and launch conditions

### 25. The country notice

- **Now:** "Lebanese Sunni courts apply Hanafi rules; Shia families follow Ja'fari courts; changing sect changes the applicable law."
- **Problem:** it doesn't mention the 2025 code, miri land or the app's limits.

**Suggested**

> **English:** This follows the 2025 family code of Lebanon's Sunni courts, and the Hanafi School where the code is silent. It is for a Lebanese person registered as Sunni at death. Miri land follows a different law with different shares, and property outside Lebanon may too. The app does not ask about missing heirs or wills, and it cannot enter every distant relative, such as nieces and sisters' children.
>
> **Arabic:** يتبع هذا الحساب نظام أحكام الأسرة للمحاكم الشرعية السنية في لبنان لعام 2025، والمذهب الحنفي فيما لم يرد فيه نص. وهو للبناني المقيّد على المذهب السني عند وفاته. وتخضع الأراضي الأميرية لقانون آخر بأنصبة مختلفة، وقد تخضع الأموال خارج لبنان لقانون آخر أيضًا. ولا يسأل التطبيق عن الورثة المفقودين ولا عن الوصايا، ولا يمكن إدخال جميع ذوي الأرحام فيه، مثل بنات الإخوة وأولاد الأخوات.
>
> **French:** Ce calcul suit le code de la famille de 2025 des tribunaux sunnites libanais, et l'école hanafite lorsque le code est muet. Il concerne une personne libanaise inscrite comme sunnite à son décès. Les terres miri suivent une autre loi, avec des parts différentes, et les biens situés hors du Liban peuvent aussi relever d'une autre loi. L'application n'interroge pas sur les héritiers disparus ni sur les testaments, et ne permet pas de saisir tous les parents éloignés, comme les nièces et les enfants des sœurs.

- **Work:** eight languages. The other five need translating.

**Decision:**

- [x] **Use the suggested notice (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-26

### 26. The statute name

- **Now:** the file cites the 1962 law. Its three names are accurate for that law, but it no longer sets the rules.
- **Work:** one new statute entry, for example `lb_family_code_13_2025`, in eight languages.

| Language | Suggested name |
|---|---|
| Arabic | نظام أحكام الأسرة للمحاكم الشرعية السنية في لبنان (قرار المجلس الشرعي الإسلامي الأعلى رقم 13/2025) |
| English | Family Code for the Sunni Sharia Courts in Lebanon (Supreme Sunni Islamic Council Decision 13/2025) |
| French | Code de la famille pour les tribunaux charaïques sunnites au Liban (décision n° 13/2025 du Conseil supérieur islamique sunnite) |

The first part of the Arabic is the gazette's own title. The English and French are my translations.

**Decision:**

- [x] **Add this name and cite it (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-26

### 27. The currency (`LBP`)

- **The code** itself sets amounts in Lebanese pounds (art. 339). I didn't research currency law separately.
- **In practice** many Lebanese assets are priced in US dollars. The currency doesn't change any fraction.
- **Example:** wife and daughter get 1/8, 7/8 in any currency.
- **Suggested:** keep LBP.

**Decision:**

- [x] **Keep LBP (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-26

### 28. Practice evidence and the lawyer's confirmation: your judgement needed

- **Practice evidence:** the old checklist relied on a 2007 press report. A July 2026 article by the Kallas law firm confirms that the 2025 code is in force and binding. It is unofficial, but it is current.
- **Should a court or a Lebanese lawyer confirm before launch?** The project's rule is that a qualified reviewer removes the Beta label. Your own checks allow a Beta launch. The current checklist makes the review a blocker, so the file can't launch even as Beta. I tested this: with only that blocker open, the gate refuses.

| Option | Effect |
|---|---|
| **Block only the removal of the Beta label** | Launch as Beta after your checks. Leave this blocker out of the new checklist |
| Block the launch | Wait for a reviewer |

- **Suggested:** block only the Beta label. The rules now rest on an official text. If you do speak to a lawyer, ask first about miri land (item 16), a spouse alone (item 10) and a change of sect (item 15), where my evidence is weakest.

**Decision:**

- [x] **Block only the removal of Beta (suggested)**
- [ ] Block the launch until a court or lawyer confirms
- [ ] Change: ____________________

**Date:** 2026-12-26

---

## Cases the app does not ask about

| Case | Article | Effect |
|---|---|---|
| Wills, including a will of everything when there is no other heir | 353 to 376, 393(7) | Not deducted |
| A revocable divorce, still in the waiting period | 170, 235 | The marriage has not ended, so the wife can still inherit |
| A divorce settlement (khul') during the wife's final illness | 204 | The husband's right is limited |
| A child born outside marriage or disowned by li'an | 438 | Inherits only through the mother |
| Adopted children | 258 | Adoption creates no lineage |
| A relative acknowledged by the deceased | 255 to 257, 393(6) | May inherit |
| An intersex heir | 437 | Takes the smaller of the two shares |
| Heirs who settle among themselves | 440 | Shares change by agreement |

**Decision:**

- [x] **Accept these limits for launch (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-26

## After your decisions

**Needs new app work**

1. Lebanese wording for the `other_law` question and its refusal (items 16 and 17). Today both are shared, and the refusal names the UAE law.
2. New wording for the Sunni question, two answers and the other-community refusal (items 13 to 15), and the hint about accidents (item 20).
3. The new notice and statute name in eight languages (items 25 and 26).

**Uses what already exists**

4. Create `presets/lb/2025-05-01.toml` with `distant_kin = "ranked_classes"`, the `other_law` setting, and the citations in this sheet.
5. Create its checklist, record your decisions and close each blocker with its source.
6. Rewrite the Lebanon tests. Several expect distant kin to be refused. Add the published examples from item 9.
7. Update the Lebanon section of `presets/README.md`, and correct the notes in `deferred-work.md`.
8. Run the full test suite and the capacity check.
9. Register the version and open the pull request, when you ask.

### Registry test

I ran the real go-live gate in a temporary folder with placeholder checks. "Corrected" means `ranked_classes` with the citations suggested above.

| File | Blockers | Result |
|---|---|---|
| Current file, as it is in the repository | Open | Not offered |
| Current file, set to registered, no checks | Open | Refused, 35 problems |
| Current file, with checks | Open | Refused, 20 problems |
| Current file, with checks | Closed | **Accepted, although its legal basis is out of date.** The gate can't read the law |
| Corrected, dated 2025-05-01 or 2025-04-19 | Closed | Accepted, listed as Beta |
| Corrected | Open | Refused, 20 problems |
| Corrected, only `qualified-review` open | One open | Refused, 1 problem |
| Corrected, beside the unregistered current file | Closed | Accepted. Only the corrected file is offered |
| Corrected, with `other_law` or `applies_from` | Closed | Accepted, listed as Beta |

**Tests:** the 22 Lebanon tests that need no database pass on the current file. I didn't run the two groups that need a database, because none was running, and I didn't run the capacity test or the full suite.

## Where each blocker is covered

| Blocker | Item |
|---|---|
| `effective-date-official-source` | 1, 2, 3 |
| `council-decision-46-2011` | 12 |
| `later-council-decisions` | 1, 4 |
| `articles-382-492` | 10. The articles hold no share rules. They cover minors' property, general rules and judges |
| `ottoman-family-rights-law-1917` | 4 |
| `obligatory-bequest-absence` | 12 |
| `lone-spouse-radd` | 10 |
| `distant-kin` | 11 |
| `mixed-religion` | 21 |
| `sect-conversion` | 13, 15 |
| `miri-land` | 16 |
| `foreign-property` | 17 |
| `unborn-child` | 18 |
| `simultaneous-deaths` | 19 |
| `killer-bar` | 20 |
| `difference-of-religion` | 21 (and 14) |
| `no-heir-outcome` | 23 (and 10) |
| `apostasy` | 22 |
| `practice-source-2007` | 28 |
| `qualified-review` | 28 |

Items 5 to 9 (the other share rules), 24 (missing persons), 25 and 26 (texts) and 27 (currency) have no blocker in the current checklist. The new checklist should add the first three groups.
