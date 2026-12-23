# Saudi Arabia go-live review sheet

Prepared 2026-12-23 for the owner's review of `presets/sa/2022-06-18.toml`. Every "Suggested" answer is AI research; only the ticks and dates record the owner's check. An item counts only once you have read the article, ticked your decision and dated it.

**Status, 2026-12-23:** the owner accepted every suggested option and gave 2026-12-23 as the date they checked the articles, for all 22 decisions.

## Summary

- The six rule values that cite an article all match the official text, and so do the two that don't.
- **Two citations need correcting.** Two rules are marked as gaps in the law, but articles 214 and 212 settle them. No share changes.
- **The effective date looks wrong.** The gazette date plus article 252 points to 17 June 2022, not 18 June.
- CI forbids editing a merged version file, so these corrections need a new file. A new file dated `2022-06-17` solves both. The old file stays unregistered.
- The 2025 regulations contain nothing that changes a share.
- Four points need your judgement, not just a comparison with the text: the date (1), apostasy (13), the default School (15) and the notice wording (17).

## Sources

| Source | Used for |
|---|---|
| [Bureau of Experts, official Arabic text](https://laws.boe.gov.sa/BoeLaws/Laws/LawDetails/4d72d829-947b-45d5-b9b5-ae5800d6bac2/1) | Every Arabic quotation below. Status shown: in force (ساري) |
| [Umm al-Qura, the law as published, 18 March 2022](https://www.uqn.gov.sa/details?p=19139) | Publication date and a second copy of the text |
| [Umm al-Qura, 2025 regulations, 21 February 2025](https://www.uqn.gov.sa/details?p=27013) | Item 16 |
| [Bureau of Experts English translation](https://misa.gov.sa/app/uploads/2025/07/Family-Law.pdf) | Guidance only. The Arabic governs |

A script compared the two Arabic copies. Articles 197 to 251 have the same numbering and wording, apart from list numbers and small spelling differences.

## How to fill this in

For each item, open the official text, read the article, then tick one option (`[x]`) and write the date. The suggested option is in bold. A tick records your decision. The date records your own check, so it must be the day you read the article.

---

## A. The version

### 1. Effective date

> **Art. 252:** يعمل بهذا النظام بعد مضي (تسعين) يوماً من تاريخ نشره، ويلغي كل ما يتعارض معه من أحكام.

- **File says:** 2022-06-18.
- **Evidence:** published 15 Sha'ban 1443, 18 March 2022. The 90th day after that is 16 June, so the law applies once it has passed: 17 June. Secondary sources say 17 or 18 June. I found no official statement of the date itself.
- **Effect:** the date appears as the version label on results, saved cases and PDFs. It changes no share.
- **Suggested:** 2022-06-17.

**Decision:**

- [x] **2022-06-17 (suggested).** The new file also carries the corrected citations.
- [ ] Keep 2022-06-18. Items 9 and 10 would then need another way in, because CI forbids editing that file.
- [ ] Another date: ____________________

**Date:** 2026-12-23

### 2. Official text and article numbers

- **Evidence:** the official text is now reachable, and all the article numbers in the file match it.
- **Suggested:** approve.

**Decision:**

- [x] **Approved (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-23

---

## B. The rules that decide shares

The examples are real output from the engine using the current file.

### 3. The grandfather excludes siblings (`grandfather_with_siblings = "blocks"`)

> **Art. 212:** الجد الوارث كل من ليس في نسبته إلى الميت أنثى.
>
> يرث الجد عند عدم الأب، ويسقط الجد الأعلى عند وجود جد وارث أقرب.
>
> يكون ميراث الجد مثل ميراث الأب ويحجب الإخوة. وإذا انحصر الورثة في أحد الزوجين وأمٍ وجَد؛ فيرث الباقي تعصيباً بعد أخذ أحد الزوجين نصيبه، وأخذ الأم (ثلثها) من كل التركة.

- **Example:** grandfather and brother. The grandfather takes everything and the brother nothing. The Hanbali School would give each half.
- **Also checked:** with a husband, mother and grandfather, the mother takes 1/3 of the whole estate (1/2, 1/3, 1/6), as the last sentence requires.
- **Suggested:** approve.

**Decision:**

- [x] **Approved (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-23

### 4. No akdariyya (`akdariyya = false`)

- **Article:** 212, quoted above. Akdariyya needs a sister to inherit beside the grandfather, and here he excludes her.
- **Example:** husband, mother, grandfather, sister: 1/2, 1/3, 1/6, 0.
- **Suggested:** approve.

**Decision:**

- [x] **Approved (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-23

### 5. Full brothers do not share with maternal siblings (`mushtaraka = false`)

> **Art. 227:** إذا انفرد العاصب بالنفس أخذ التركة كلها، وإذا كان مع وارث بالفرض أخذ ما بقي من التركة بعد الفروض، ويسقط العاصب بالنفس إذا استغرقت الفروض التركة في جميع الأحوال بما في ذلك إذا كان الورثة زوجاً وإخوةً لأم وأخاً شقيقاً -فأكثر- وأماً أو جَدَّةً.

- **Example:** husband, mother, two maternal brothers, full brother: 1/2, 1/6, 1/6, 1/6, 0.
- **Suggested:** approve.

**Decision:**

- [x] **Approved (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-23

### 6. The surplus returns to blood heirs, not the spouse (`radd_position = "radd"`)

> **Art. 231:** إذا لم تستغرق الفروض التركة، ولم يوجد عاصب؛ رد الباقي على غير الزوجين من أصحاب الفروض بنسبة فروضهم.
>
> إذا لم يوجد وارث من ذوي الفروض أو العصبات أو ذوي الأرحام؛ رد الباقي على أحد الزوجين.

- **Example:** wife and daughter: 1/8 and 7/8.
- **Suggested:** approve. This is paragraph 1.

**Decision:**

- [x] **Approved (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-23

### 7. A spouse takes the surplus only when nobody else is left (`spouse_radd = "last"`)

- **Article:** 231, paragraph 2, quoted above.
- **Examples:** wife alone: the whole estate. Wife and a daughter's son: 1/4 and 3/4.
- **Suggested:** approve.

**Decision:**

- [x] **Approved (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-23

### 8. Distant kin take the place of the heir they are linked through, male and female equally (`distant_kin = "tanzil_equal"`)

> **Art. 233:** لذوي الأرحام (ثلاث) جهات على النحو الآتي:
>
> جهة الأبوة، وتشمل كل من يتصل رحمه بالميت بواسطة الأب، وهم القرابات الآتية:
>
> أ- الجد غير الوارث وفقاً لحكم الفقرة (1) من المادة (الثانية عشرة بعد المائتين) من هذا النظام.
>
> ب- الجدة غير الوارثة وفقاً لحكم الفقرة (1) من المادة (الرابعة عشرة بعد المائتين) من هذا النظام.
>
> ج- العم لأم.
>
> د- العمة.
>
> هـ- بنت العم.
>
> و- بنت الأخ لغير أم.
>
> ز- ولد الأخت لغير أم.
>
> ح- أولاد القرابات السابقة.
>
> جهة الأمومة، وتشمل كل من يتصل رحمه بالميت بواسطة الأم، وهم القرابات الآتية:
>
> أ- الجد غير الوارث وفقاً لحكم الفقرة (1) من المادة (الثانية عشرة بعد المائتين) من هذا النظام.
>
> ب- الجدة غير الوارثة وفقاً لحكم الفقرة (1) من المادة (الرابعة عشرة بعد المائتين) من هذا النظام.
>
> ج- الخال.د- الخالة.
>
> هـ- ولد الأخ والأخت لأم.
>
> و- أولاد القرابات السابقة.
>
> جهة البنوة، وتشمل كل فروع الميت، وهم القرابات الآتية:
>
> أ- ولد البنت.
>
> ب- ولد بنت الابن.
>
> ج- أولاد القرابات السابقة.

> **Art. 234:** يرث ذوو الأرحام في أي من الحالتين الآتيتين:
>
> إذا لم يوجد وارث بفرض أو تعصيب.
>
> إذا وجد أحد الزوجين ولم يوجد معه وارث بفرض أو تعصيب.

> **Art. 235:** يكون توريث ذوي الأرحام بتنزيل كل واحد منهم منزلة من أدلى به من الورثة إرثاً وحجباً، دون تفاضل بين سهم الذكر وسهم الأنثى.

> **Art. 236:** إذا اتحدت جهات ذوي الأرحام وكان بعضهم أقرب للميت، فيسقط الأبعد، وإذا اختلفت الجهات فيرث البعيد مع وجود القريب.

| Family | Result | Why |
|---|---|---|
| Daughter's son and daughter's daughter (same mother) | 1/2, 1/2 | Equal, art. 235 |
| Mother's father, maternal uncle, maternal aunt | 1, 0, 0 | Same side, the nearer excludes, art. 236 |
| Daughter's daughter and mother's father | 3/4, 1/4 | Different sides; they stand for a daughter (1/2) and the mother (1/6), then radd |
| Paternal aunt and maternal uncle | 2/3, 1/3 | They stand for the father and the mother |
| Husband, paternal aunt, maternal aunt | 1/2, 1/3, 1/6 | The husband first, then as above |

- **Membership:** the app offers six distant relatives: a daughter's son and daughter, the mother's father, the full paternal aunt, and the full maternal uncle and aunt. All six are on the correct side under art. 233.
- **Not offered:** the other relatives in art. 233, such as a sister's children, a brother's daughter, an uncle's daughter and half-blood aunts and uncles. Such families can't be entered.
- **Please check closely:** the article doesn't give the fractions across different sides. They follow from art. 235 plus the ordinary shares.
- **Suggested:** approve.

**Decision:**

- [x] **Approved (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-23

### 9. The father does not exclude his mother (`father_blocks_his_mother = false`): citation needs correcting

> **Art. 214:** لا ترث الجدة إلا من هذه الجهات: أم الأم، وأم الأب، وأم أبي الأب، وإن علون أمومة، ولا يحجب الأب أمه ولا أم أبيه.
>
> ترث الجدة (السدس) عند عدم الأم، وتشترك الجدات الوارثات عند تعددهن في (السدس)، وتسقط الجدة البعيدة بالجدة القريبة ولو اختلفت الجهات.

- **File says:** gap in the law, filled from the Hanbali School.
- **Problem:** art. 214 paragraph 1 states the rule directly. The value is right and the source is wrong, so users would see the wrong one.
- **Example:** father and father's mother: 5/6 and 1/6.
- **Suggested:** approve the value and cite art. 214.

**Decision:**

- [x] **Keep the value and cite art. 214 (suggested)**
- [ ] Keep the value and the Hanbali gap citation
- [ ] Change: ____________________

**Date:** 2026-12-23

### 10. The disputed Maliki case does not apply (`malikiyya_disputed = false`): citation needs correcting

- **File says:** gap in the law, filled from the Hanbali School.
- **Problem:** this case is about brothers inheriting beside a grandfather. Art. 212 excludes them, so it can't arise.
- **Suggested:** approve the value and cite art. 212.

**Decision:**

- [x] **Keep the value and cite art. 212 (suggested)**
- [ ] Keep the value and the Hanbali gap citation
- [ ] Change: ____________________

**Date:** 2026-12-23

---

## C. Situations where the app gives no shares

For the cases in items 11, 12 and 14, the app asks about the situation or detects it, then shows no numbers. You are confirming that refusing is acceptable for launch.

### 11. Unborn child, killing and deaths in unknown order

> **Art. 240 (unborn child):** يحفظ للحمل من تركة مورثه أوفر النصيبين لذكر أو أنثى أو أكثر بناء على تقرير طبي معتمد يحدد عدد الأجنة، ويعطى باقي الورثة أقل النصيبين. فإذا وضع وتبين موته أو حياته وجنسه وعدده، فيُوزع باقي التركة على الورثة بحسب أنصبتهم.

> **Art. 200 (killing):** لا يرث من قتل مورثه عمداً عدواناً أو شبهَ عمدٍ سواء أكان فاعلاً أصليًّا أم شريكاً.
>
> لا يرث من تسبب أو أمر بالقتل عدواناً أو شبه عمد.
>
> يرث من قتل مورثه خطأً من التركة دون الدية.

> **Art. 203 (deaths together or in unknown order):** لا توارث بين الموتى إذا كان موتهم في وقت واحد، أو لم يعلم المتقدم وفاةً منهم.

- **Unborn child:** the law reserves the larger share based on a medical report. The app doesn't calculate this.
- **Killing:** someone who kills by mistake still inherits from the estate, but not the blood money. The app refuses every killing, including this one.
- **Unknown order of death:** neither inherits from the other. The question asks whether it is unknown who died first. It doesn't mention deaths at the same moment, which art. 203 also covers.
- **Suggested:** approve refusing all three.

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

### 12. Difference of religion

> **Art. 202:** مع مراعاة أحكام الوصية الواردة في هذا النظام وبخاصة المادة (الثامنة والسبعون بعد المائة)؛ لا توارث مع اختلاف الدين.

- **The app asks:** "Do the deceased and any heir follow different religions?" and refuses if yes.
- **Suggested:** approve.

**Decision:**

- [x] **Approve refusing (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-23

### 13. Apostasy: your judgement needed

- **Evidence:** the words for apostasy and apostate don't appear in the law or the 2025 regulations. The app has no separate question about it.
- **Option A (suggested):** treat it as covered by item 12. An heir who left Islam has a different religion from a Muslim deceased, so the honest answer is "yes" and the app refuses. The basis is art. 202, with art. 251 for what the law leaves unsaid.
- **Option B:** add a separate question first. This delays launch.

**Decision:**

- [x] **Option A (suggested):** covered by item 12, no separate question
- [ ] Option B: add a separate question before launch
- [ ] Change: ____________________

**Date:** 2026-12-23

### 14. Nobody left to inherit

> **Art. 237:** إذا لم يوجد وارث بفرض ولا وارث بتعصيب ولا وارث برحم؛ فتأخذ التركة أو ما بقي منها حكم الأموال التي جُهِل مالكها.

- **The law:** the estate is treated as property whose owner is unknown. The app shows no shares and names no recipient.
- **When it applies:** rarely, because a lone spouse takes everything (item 7).
- **Suggested:** approve.

**Decision:**

- [x] **Approve refusing (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-23

---

## D. Remaining points

### 15. Hanbali as the default School: your judgement needed

> **Art. 251:** فيما لم يرد فيه نص في هذا النظام، تطبق أحكام الشريعة الإسلامية الأكثر ملاءمة لترجيحات هذا النظام.

- **Evidence:** the article names no School. It points to the Sharia rulings that best fit this law's own choices. Hanbali was your decision, not the law's.
- **Effect:** if you approve items 9 and 10, none of the eight rules depends on it. It would still appear as "Default School for gaps: Hanbali" beside heirs whose share no listed rule decided, such as a wife's 1/8, even though the law states that share itself.
- **Suggested:** keep Hanbali and cite art. 251 as context, so users see that the law names no School.

**Decision:**

- [x] **Keep Hanbali and cite art. 251 as context (suggested)**
- [ ] Keep Hanbali without citing art. 251
- [ ] Another School: ____________________

**Date:** 2026-12-23

### 16. No obligatory bequest, and the 2025 regulations

- **Obligatory bequest:** the law's inheritance part never mentions one. The word "واجبة" appears in the law only about maintenance. Grandchildren through a child who died earlier get no automatic bequest. This is a finding of absence, so please skim the wills part (up to art. 196) yourself.
- **2025 regulations:** I read all 41 articles. Only two come near this subject: art. 39 (redirecting a bequest) and art. 40 (heirs' right to information about the estate). Neither changes a share.
- **Suggested:** approve both.

**Obligatory bequest:**

- [x] **Approved: none applies (suggested)**, after skimming the wills part
- [ ] Change: ____________________

**Date:** 2026-12-23

**2025 regulations:**

- [x] **Approved: no share changes (suggested)**
- [ ] Change: ____________________

**Date:** 2026-12-23

### 17. The notice users see: your judgement needed

- **Now:** "Personal Status Law of 2022 (Royal Decree M/73); where it is silent, the court applies Islamic law."
- **Problem:** art. 251 is narrower than that.
- **Suggested English:** "Personal Status Law of 2022 (Royal Decree M/73); where it is silent, the Sharia rulings most consistent with this law apply."
- **Suggested Arabic:** «نظام الأحوال الشخصية لعام 2022 (المرسوم الملكي م/73)؛ وفيما لم يرد فيه نص، تطبق أحكام الشريعة الإسلامية الأكثر ملاءمة لترجيحات هذا النظام.»
- The other languages would be updated to match.

**Decision:**

- [x] **Use the suggested English and Arabic wording (suggested)**
- [ ] Keep the current wording
- [ ] Other wording: ____________________

**Date:** 2026-12-23

---

## Cases the app does not ask about

These aren't on the current checklist. Please confirm you accept them for a Beta launch.

- **Divorce (art. 201):** a wife still in her waiting period after a revocable divorce inherits, and so can one divorced during the husband's final illness. The app relies on the user to enter her as a wife.
- **Missing heir (art. 238):** the law reserves a missing person's share. The app doesn't ask.
- **Suggested:** accept both for Beta. Neither changes a rule value in the file. The risk is that the app shows shares without a warning: a user may leave out a divorced wife who still inherits, or enter a missing heir as an ordinary one. Add a question for each after launch.

**Divorce:**

- [x] **Accept for Beta, add a question later (suggested)**
- [ ] Add a question before launch. This delays launch.
- [ ] Change: ____________________

**Date:** 2026-12-23

**Missing heir:**

- [x] **Accept for Beta, add a question later (suggested)**
- [ ] Add a question before launch. This delays launch.
- [ ] Change: ____________________

**Date:** 2026-12-23

---

## After your decisions

1. Create the corrected version file, with the new citations and articles 200, 202, 203, 237, 240 and 251 cited for section C and item 15.
2. Record your decisions and dates in its checklist, and close each blocker with its source.
3. Update the notice text and the Saudi tests.
4. Add the Saudi capacity test and run it on both production slots (Epic 14 retro item 58, still open).
5. Register the version and open the pull request.

I tried steps 1 and 2 in a temporary folder with placeholder checks. The registry accepted the corrected file and listed Saudi Arabia.

Saudi Arabia would launch as **Beta**. Your checks don't remove that label; only a qualified reviewer's sign-off does.
