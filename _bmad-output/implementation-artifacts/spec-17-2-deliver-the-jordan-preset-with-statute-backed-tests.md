---
title: 'Deliver the Jordan preset with statute-backed tests'
type: 'feature'
created: '2026-12-20'
status: 'done'
baseline_revision: '67bc15ae51e07e40e2ee58b6cfc0e9f965143130'
review_loop_iteration: 0
followup_review_recommended: true
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-17-context.md'
  - '{project-root}/_bmad-output/implementation-artifacts/spec-15-4-add-the-egypt-preset-with-verified-bequest-examples.md'
  - '{project-root}/_bmad-output/implementation-artifacts/spec-17-1-add-the-radd-distant-kin-and-parent-s-share-settings-jordan-the-uae-and-algeria-need.md'
warnings: ['oversized']
deferred:
  - summary: >-
      The Interview's blocked hints for a Jordan pin use the Hanafi default School, so siblings beside a grandfather are hinted as blocked while Jordan's art. 290 gives them shares.
    evidence: |-
      api/anonymous_case.py:519-525 reduces a pin to its default School and api/heir_rules.py:36-37 rebuilds Hanafi
      blocking from it. The codex reviewer reproduced four wrongly blocked sibling relationships with the real jo file.
      Pre-existing: already deferred in 15.4 for eg and sa (pin-aware heir_options is an Epic 14 contract change).
    location: >-
      api/anonymous_case.py:519
    severity: medium
  - summary: >-
      A sister who keeps her fixed share beside a grandfather under by_siblings_present (case b) cites the Hanafi gap and art. 325, not the grandfather article.
    evidence: |-
      presentation/citations.py used_keys adds grandfather_with_siblings only for rule grandfather_by_siblings_present
      or condition with_grandfather; the case (b) sister carries fixed/single, so sources_of falls back to the default
      School, which would block her. Reproduced on jo (grandfather + sister). Pre-existing since 15.4: eg's art. 22 case
      (b) has the same path. The fix changes shared presentation citation logic, outside this data-only story.
    location: >-
      presentation/citations.py:38
    severity: medium
  - summary: >-
      A distant relative excluded by a spouse under spouse_radd = before_distant_kin cites the Hanafi gap, though Hanafi refuses that family.
    evidence: |-
      Story 17.1 reused blocked_by = "heirs" for this exclusion; used_keys maps no rule key for it, so sources_of gives
      the default-School gap text. Visible under jo (wife + son_of_daughter). Pre-existing 17.1 behaviour.
    location: >-
      presentation/citations.py:44
    severity: low
---

<intent-contract>

## Intent

**Problem:** No preset yet calculates under Jordan's Personal Status Law 15/2019. Its son's-line obligatory bequest (art. 279), the lone spouse taking the remainder before distant kin (art. 312), four-class distant kin, the grandfather with siblings (art. 290) and mushtaraka (art. 296(d)) need a cited, immutable data release, kept off in production until the owner checks it.

**Approach:** Add the immutable version `presets/jo/2019-06-02.toml` and an unregistered checklist listing every open blocker. The version uses only existing rule values, so there are no engine changes. Add the AI-drafted `preset.jo.notice` and the statute name to the ar/en/fr catalogs as `pending`. Prove it with derived known-answer tests on the real file, modelled on `presets/test_egypt.py`, including the app path through a temp registry with a synthetic passing checklist.

## Boundaries & Constraints

**Always:**
- **Owner decision (2026-12-20):** art. 290 uses the Egypt case reading, `grandfather_with_siblings = "by_siblings_present"`, not "better of". An open blocker confirms it against the Official Gazette text.
- **Version date `2019-06-02`:** the Official Gazette no. 5578 publication date (28 Ramadan 1440), per Refworld (refworld.org/node/123423) and an archived gazette copy (archive.org/download/ofsv5/ofsv5.pdf), both read 2026-12-20. It is a researched date, not an owner check, and an open blocker confirms the effective date. Every `checked_on` is `2026-11-16`, the research digest's access date (`statute-jordan-uae-r2-1.md`, jordanianlaw.com, unofficial), and a comment says so, as in `eg`.
- **Version file fields:** `schema_version = 1`, `id = "jo"`, `version = "2019-06-02"`, `default_school = "hanafi"`, `default_currency = "JOD"`, `[settings]` empty (killing, mixed religion, apostasy, pregnancy, unknown death order and no heirs all refuse). Header comments: the law, the art. 325 Hanafi gap, the owner decision, the date source and the research date.
- **Rules:**
  - `grandfather_with_siblings = "by_siblings_present"`, `akdariyya = false`, `mushtaraka = true`;
  - `father_blocks_his_mother = true`, `malikiyya_disputed = false` (the Hanafi values);
  - `spouse_radd = "before_distant_kin"`, `radd_position = "radd"`, `distant_kin = "ranked_classes"`;
  - bequest: `bequest_method = "two_pass"`, `bequest_lines = "sons"`, `bequest_son_line_depth = "unlimited"`, `bequest_daughter_line_depth = 1` (a comment says the schema requires it and it is unused while `bequest_lines = "sons"`), `bequest_ancestor_blocking = "own_descendants"`, `bequest_excluded_if_heir = true`, `bequest_cap = "one_third"`, `bequest_split = "male_double"`, `bequest_offsets = "credit_and_top_up"`, `bequest_competing = "obligatory_first"`.
- **Citations:** statute `jo_personal_status_15_2019` with article strings:
  - `grandfather_with_siblings` "290"; `mushtaraka` "296";
  - `spouse_radd` and `radd_position` "312"; `distant_kin` "301";
  - art. "279" for every bequest key;
  - `gap_provision` "325";
  - `{ gap_school = "hanafi" }` for `akdariyya` (not found in the statute), `father_blocks_his_mother` and `malikiyya_disputed`.
- **Checklist `presets/jo/2019-06-02.checklist.toml`:** `registered = false`, no `[[checks]]`, `recheck_by = "2027-06"`, and a `recheck_trigger`. Open `[[blockers]]`, each with a short note:
  - effective date (2019-06-02, Gazette 5578);
  - article numbering against the Official Gazette (the 2010 text as amended by 15/2019);
  - art. 281(c) "a Muslim apostate inherits", read as anomalous;
  - art. 279(b) "unless fixed-share heirs exhaust the estate";
  - the art. 312 lone-spouse radd ordering;
  - the art. 279(d) daughter's-line exclusion (the parliamentary snippet is low confidence and never a statute basis);
  - the art. 290 case reading (owner decision);
  - the arts. 301–310 class membership (only classes 1, 2 and 4 are supported);
  - art. 296(d) mushtaraka;
  - akdariyya as a Hanafi gap (not found in the statute);
  - the art. 325 Hanafi gap default;
  - required topics: killer art. 281(a), religion art. 281(b), apostate art. 281(c), unborn arts. 276/156, missing arts. 249–253, and no heir to the Ministry of Awqaf (art. 284), all refused for now; no simultaneous-death article was found;
  - the derived fixtures, checked at go-live;
  - the son's-line depth, limited by the relationship vocabulary (to son_of_son_of_son);
  - the notice wording and its owner review.
- **Copy, all `review: "pending"`:**
  - `statute.jo_personal_status_15_2019`: en "Jordanian Personal Status Law 15/2019", ar "قانون الأحوال الشخصية الأردني رقم 15 لسنة 2019", fr "Loi jordanienne sur le statut personnel n° 15/2019".
  - `preset.jo.notice`: en "Personal Status Law 15 of 2019; where it is silent, the court applies the preferred Hanafi opinion.", ar "قانون الأحوال الشخصية رقم 15 لسنة 2019؛ وفيما لا نص فيه تطبق المحكمة الراجح من مذهب أبي حنيفة.", fr "Loi sur le statut personnel n° 15 de 2019 ; en son silence, le tribunal applique l'opinion prépondérante de l'école hanafite."
  - Neither text makes any certified or court-approved claim. Both are recorded in `deferred-work.md` and the epic-12 copy checklist for native and owner review.
- Every expectation is labelled derived from the digest (no published Jordan worked example exists) and checked at go-live. Settings that agree with Hanafi get regression tests. Per-person statuses (`blocked_by`, bequest exclusion reasons), source keys and totals are asserted, and each total is 1 counting `unallocated`.
- Every School, compare, `sa`, `lb`, `eg`, `ma`, `zz` and `zy` result is byte-for-byte unchanged.

**Never:**
- Change `engine/`, `presentation/` logic, `calc/` or any contract code/version. The engine reads only rule values, so there is no `jo` branch.
- Edit any merged version file, any other checklist, or `presets/testing/*`.
- Register the version, add `[[checks]]` or a `reviewed_by`/`reviewed_on`, or use any date other than those above.
- Add a contract fixture or an e2e spec: the presentation path is generic and the Egypt e2e already covers it.
- Edit existing ar/en/fr message text.

## I/O & Edge-Case Matrix

All rows run on the real Jordan file through `calculate`. "Hanafi" means `school_rule_set('hanafi')`. The male Deceased is the default. "S†" is a son who died before or with the Deceased (`died_before_or_with`).

| Scenario | Input | Jordan output | Note |
|---|---|---|---|
| Cap + 2:1 | wife, son L, S† → son G + daughter Gd | G 2/9, Gd 1/9, wife 1/12, L 7/12 (S's 7/16 capped to 1/3) | Hanafi: no bequest |
| Spouse + parents, uncapped | wife, father, mother, son L, S† → son G + daughter Gd | G 13/72, Gd 13/144, wife 35/384, father 35/288, mother 35/288, L 455/1152 (S's hypothetical 13/48) | bequest step cites art. 279 |
| Grandchildren already heirs | wife, father, mother, S† → son G + daughter Gd, no living son | wife 1/8, father 1/6, mother 1/6, G 13/36, Gd 13/72; both excluded from the bequest with reason `heir` | |
| Within-branch blocking | son L; S† → son X (living) → son Y | X 1/3, L 2/3; Y excluded (`ancestor`) with no share row | |
| Depth | son L; S† → X† → son Y | Y gets S's capped 1/3, L 2/3 | unlimited son line |
| Daughter's line | son L; daughter D† → son B | no bequest step for D's branch; L 1, B 0 `blocked_by='heirs'` | art. 279(d) [TO CONFIRM] |
| Gift offset | the cap family with a lifetime gift to G | credit and top-up per `credit_and_top_up`, as in the Egypt gift test | art. 279(c) |
| Competing | the cap family with a voluntary bequest pushing the total over 1/3 | obligatory first, the excess abated | art. 279(e) |
| Unknown offsets | the cap family, offsets unanswered | `facts_required` refusal, no numbers | |
| Lone spouse vs distant kin | wife, son_of_daughter | wife 1 (`radd`), son_of_daughter 0 `blocked_by='heirs'` | Hanafi refuses `distant_kin_unsupported` |
| Wife alone | wife | 1 | Hanafi 1/4 + unallocated |
| Class 1 2:1 | son_of_daughter, daughter_of_daughter | 2/3, 1/3 | |
| Class 4 sides | paternal_aunt, maternal_uncle | 2/3, 1/3 | |
| Mushtaraka | husband, mother, 2 maternal brothers, full brother | 1/2, 1/6, then 1/9 each to the three siblings | Hanafi: full brother 0, maternal brothers 1/6 each |
| Art. 290 (a) | grandfather, full brother | 1/2, 1/2 | Hanafi: 1, 0 |
| Art. 290 (b) | grandfather, full sister | sister 1/2, grandfather 1/2 | Hanafi: 1, 0 |
| Refused facts | killing = true (and apostasy, mixed religion) | refusal, no numbers | `[settings]` empty |

</intent-contract>

## Code Map

- `presets/eg/1946-08-01.toml`, `presets/eg/1946-08-01.checklist.toml`: templates for the version file and checklist layout, citation inline tables and the header-comment style.
- `presets/test_egypt.py`: the template for `presets/test_jordan.py`.
  - `load_data`/`solved`/`run`/`person_shares`/`proof_of` and the family builders (`:49-160`);
  - `FileTests` (`:167`), `CitationTests` (`:481`), `GateTests` (`:556`);
  - `passing_checklist`/`eligible_registry` (`:591-618`, temp registry patch);
  - `AppPathTests` (`:634`): presets list with Beta in each locale, the served notice, the same fractions in every locale, save/reopen/share keep the pin, draft/shared PDF HTML via `reports.report.render_html`, refused facts give 409, no names in logs;
  - `FiftyHeirBudgetTests` (`:841`), plus the bequest tests (`:320-480`: gift, competing and unknown-offsets patterns).
- `engine/rule_set.py:16-41`: `RULE_SCHEMA`/`BEQUEST_SCHEMA`; every value above already exists. `by_siblings_present` does not require akdariyya (`:102`).
- `engine/bequest.py:78`: only `son` heads a branch when `bequest_lines = "sons"`, so `bequest_daughter_line_depth` is unused (`:97`). The exclusion reasons `ancestor`/`heir`/`depth` are at `:244-261`.
- `engine/single.py`: `_grandfather_by_siblings_present` (via `distribute`, `:722`), ranked distant kin (`:465-540`), and the `before_distant_kin` block in `distant_relative` (17.1). Read-only.
- `presets/registry.py:63-120`: `citation_problems` (a gap_school must equal default_school, and `gap_fallback` checks). `presets/tests.py`: every version cites a known `statute.*` term, and the real repo has no problems and lists nothing.
- `i18n/terms/{ar,en,fr}.json`: `statute.*` entries, and `preset.<id>.notice` near `:1001-1025`. `i18n/copy-review.json`. `i18n/tests.py:52`: the required notice ids tuple (add `'jo'`). `web/src/i18n/validate.test.ts:67`: the required-key list (add `preset.jo.notice`). Regenerate `web/src/i18n/catalog.generated.ts` with `npm run i18n`.
- `presentation/notices.py:24-33`: reads `preset.<id>.notice`; no change.
- `presets/README.md`: add a Jordan section like Egypt's.
- `_bmad-output/implementation-artifacts/deferred-work.md`, `_bmad-output/implementation-artifacts/epic-12-copy-review-checklist.md`: handoff and pending copy.

## Tasks & Acceptance

**Execution:**
- `presets/jo/2019-06-02.toml`: the version file, as in Boundaries.
- `presets/jo/2019-06-02.checklist.toml`: the unregistered checklist with every blocker.
- `i18n/terms/{ar,en,fr}.json`, `i18n/copy-review.json`, `i18n/tests.py`, `web/src/i18n/validate.test.ts`, `web/src/i18n/catalog.generated.ts` (regenerated): the statute name and the Jordan notice, pending.
- `presets/test_jordan.py` (new), modelled on `test_egypt.py`, with a module docstring saying every expectation is derived from the digest, not a published example, and is checked at go-live:
  - file tests (exact rules, citations, Beta, `checked_on`, the gap provision, comments recording the owner decision and the date source);
  - every I/O matrix row, with Hanafi comparisons and the art. 290, mushtaraka and distant-kin rows also on a reversed entry order;
  - the bequest step sources citing art. 279, and the deciding rules citing their article in ar/en/fr;
  - gate tests (the repo lists nothing and has no problems; a registered copy with no checks names its failures);
  - the app path through `eligible_registry`: presets list with Beta, the served `preset.jo.notice` in every locale, the same fractions in every locale, save/reopen/share keep `jo@2019-06-02`, draft and shared PDF HTML, the estate currency default JOD if the Egypt tests assert the equivalent, and refused facts giving no numbers and a 409 PDF;
  - an engine budget under 200 ms per matrix family, the 50-heir preview p95 under 1 s pinned to `jo`, and no answer values or names in logs.
- `presets/README.md`: the Jordan section (law, gap School, the owner decision, the researched date, unregistered, blockers).
- `_bmad-output/implementation-artifacts/deferred-work.md`, `_bmad-output/implementation-artifacts/epic-12-copy-review-checklist.md`: a 17.2 entry covering the owner decision, the researched date, the research-date `checked_on`, the open blockers and the new pending copy.

**Acceptance Criteria:**
- Given the merged repo, when the production registry loads, then `jo` is neither listed nor resolvable, `problems` is empty, and `presets/jo/2019-06-02.toml` parses with the rules above.
- Given a temp registry where a synthetic checklist passes the gate, when the cap family is pinned to `jo@2019-06-02` in each of ar, en and fr, then the preview and the draft PDF HTML show the same exact shares, the bequest row citing art. 279, Beta, the pin and the Jordan notice, and save/reopen/share keep the pin.
- Given any School, compare, `sa`, `lb`, `eg`, `ma`, `zz` or `zy` case, when it is calculated, then the result is unchanged, and the existing suites pass with no expectation edited.

## Spec Change Log

## Review Triage Log

### 2026-12-20 — Review pass
- Reviewers: one combined read-only codex call (tier deep, 92 kB diff) covering blind-hunter, edge-case-hunter, verification-gap, intent-alignment and cross-story-contract (which found no contract shape changed). Patches touched 4 files, so they went to the step-03 sonnet implementer.
- verdicts: 43 findings — high 0, medium 17, low 20, false 6, maybe-false 0
- findings:
  - `[medium]` `[defer]` blind: Interview hints use the Hanafi default for a jo pin, so siblings beside a grandfather are hinted as blocked — pre-existing `case_school()` path, already deferred in 15.4 for eg and sa; deferred again.
  - `[medium]` `[defer]` blind: the case (b) sister beside a grandfather cites the Hanafi gap and art. 325 — `used_keys` misses fixed/single siblings under `by_siblings_present`. This is pre-existing shared presentation logic (eg has the same path), so it is deferred.
  - `[false]` `[reject]` blind: the akdariyya Hanafi-gap citation does not describe the husband/mother/grandfather/sister result — the 'awl result [1/3, 2/9, 1/9, 1/3] is the art. 290 floor under `by_siblings_present`, and no allocation uses the `akdariyya` key, so nothing is mis-attributed.
  - `[low]` `[defer]` blind: the distant relative excluded by the spouse cites the Hanafi gap — this is the 17.1 `blocked_by = heirs` reuse, pre-existing, so it is deferred.
  - `[low]` `[patch]` blind: the checklist says apostate and missing-person cases are refused, but no question exists — the note is reworded: both are "not modelled: no question exists yet".
  - `[low]` `[patch]` blind: the art. 290 rows miss the floor case — added husband + mother + grandfather + sister (Jordan [1/3, 2/9, 1/9, 1/3], `sixth_of_estate`; Hanafi [1/2, 1/3, 1/6, 0]) to ROWS.
  - `[low]` `[patch]` blind: the art. 290 proof test omits the grandfather's option — now asserts `muqasama` and `residue_after_shares`.
  - `[medium]` `[patch]` blind: the citation tests omit art. 296 (and the sister case) — added the mushtaraka family, where each sibling's source is art. 296 in ar/en/fr; the sister half is the deferred citation row.
  - `[medium]` `[patch]` blind: the app assertions sort fractions, losing beneficiary identity — `assertCap` now matches each presented row's fraction to its relationship.
  - `[low]` `[reject]` blind: the report assertions search the whole HTML — the 15.4 precedent; row-level HTML parsing is new test machinery, and the per-person presented rows are now asserted.
  - `[low]` `[reject]` blind: the privacy test checks only some strings — the 15.4 pattern; the name and the yes/no question names are asserted, and widening it is low value.
  - `[low]` `[reject]` blind: the gate test needs the whole production registry empty — intended while nothing is registered (the same as eg); a future registration updates it deliberately.
  - `[false]` `[reject]` blind: synthetic November 2026 dates fail on an earlier clock — the run date is after 2026-11-30, and clocks do not move backwards in CI; the eg precedent is the same.
  - `[low]` `[reject]` blind: the engine budget uses one wall-clock call per family — the 15.4 precedent; every timed family is asserted to calculate in its own row test.
  - `[low]` `[patch]` edge: the floor branch is untested — same fix as the blind floor row.
  - `[low]` `[patch]` edge: identical fractions hide wrong options — same fix as the blind option row.
  - `[medium]` `[defer]` edge: the sister gets a Hanafi fallback attribution — same as the blind sister row.
  - `[low]` `[patch]` edge: the step-citation loops pass with no steps — added `assertTrue(block['steps'])` in `assertCap` and the art. 279 test.
  - `[low]` `[reject]` edge: an unrelated registration fails the gate test — same as the blind gate row.
  - `[false]` `[reject]` edge: a clock before the synthetic dates — same refutation as the blind row.
  - `[medium]` `[patch]` edge: swapped beneficiary fractions pass — same fix as the blind identity row.
  - `[low]` `[patch]` edge: the `replace` POST status is unchecked before reopening — now asserted.
  - `[low]` `[reject]` edge: the report rows are not tied to persons — same as the blind report row.
  - `[low]` `[reject]` edge: a refused preview might retain bequest or evidence data — the shared refusal presentation is covered by the generic api and presentation suites; no jo-specific path exists.
  - `[low]` `[reject]` edge: the logs assertion is narrow — same as the blind privacy row.
  - `[low]` `[reject]` edge: the 50-heir test does not count rows — every timed preview is parsed strictly and must be `available` with a bequest; this is the 15.4 precedent.
  - `[low]` `[reject]` edge claim: class 3 distant kin cannot be represented — already an open checklist blocker (`arts-301-310-class-membership`) and a 15.4 vocabulary limit; no fix is in scope.
  - `[false]` `[reject]` edge claim: the other bequest rows lack Hanafi comparisons — the I/O matrix gives a Hanafi comparison only on the cap row among the bequest rows, and the test has it.
  - `[medium]` `[patch]` edge claim: art. 296 is unverified across locales — same fix as the blind citation row.
  - `[low]` `[reject]` edge claim: the copy checklist has no direct 17.2 link — the deferred-work 17.2 entry names both keys and the checklist counts are updated; a backlog link is cosmetic.
  - `[medium]` `[patch]` verification-gap: art. 290 is not verified through a served jo preview — added an AppPathTests case (grandfather + brother and + sister, ar/en/fr) asserting per-person fractions, the presented option and the art. 290 source.
  - `[medium]` `[patch]` verification-gap: beneficiary identity is lost in the app and report assertions — same fix as the blind identity row.
  - `[medium]` `[patch]` verification-gap: the implicit JOD currency is never exercised — added `CurrencyTests` with `lifted()`: an estate of 12.345 with no currency resolves to JOD (implicit), and the preview amounts sum to 12345 minor units.
  - `[medium]` `[patch]` verification-gap: mushtaraka's art. 296 attribution is unverified — same fix as the blind citation row.
  - `[medium]` `[defer]` verification-gap other: Interview blocking contradicts the calculation — same as the blind Interview row.
  - `[medium]` `[defer]` verification-gap other: the fixed-share sister's evidence cites Hanafi — same as the blind sister row.
  - `[medium]` `[patch]` verification-gap other: the 17.1 VALUE_MATRIX and README still record jo art. 290 as `shares` — both now say `by_siblings_present` (owner decision 2026-12-20; akdariyya a Hanafi gap); the parse test adds akdariyya only for `shares` rows.
  - `[low]` `[patch]` intent-alignment: the art. 290 tests are two direct engine cases — fixed by the floor row, the option assertions and the served art. 290 test.
  - `[medium]` `[defer]` intent-alignment: Interview and calculation classify siblings differently — same as the blind Interview row.
  - `[medium]` `[defer]` intent-alignment: the sister evidence gets a Hanafi fallback — same as the blind sister row.
  - `[medium]` `[patch]` intent-alignment: the 17.1 matrix still says `shares` — same fix as the verification-gap matrix row.
  - `[false]` `[reject]` intent-alignment: the production checklist stays unregistered — the epic requires the preset to stay off until the owner gate; registering it is forbidden.
  - `[false]` `[reject]` intent-alignment: the diff goes beyond the art. 290 wording — the intent "epic 17" is the next story, 17.2, the whole Jordan preset; art. 290 is the owner's answer to the earlier halt.

## Design Notes

Hand readings for the bequest rows (two_pass: the root's share as if alive, capped at 1/3 and split 2:1, then the ordinary answer scaled by `1 - bequest`):
- Cap: S alive → wife 1/8, each son 7/16 → capped 1/3 → G 2/9, Gd 1/9. Remainder 2/3 → wife 1/12, L 7/12.
- Spouse + parents: S alive → wife 1/8, father 1/6, mother 1/6, each son 13/48. Remainder 35/48 → wife 35/384, father 35/288, mother 35/288, L 13/24 × 35/48 = 455/1152. Over 1152 the total is 105+140+140+455+208+104 = 1152.

`by_siblings_present` is Egypt's generic art. 22 value. The source text of Jordan's art. 290 descends from the same Egyptian 1943 article, which is why the owner chose it.

## Verification

**Commands:**
- `uv run python manage.py test presets i18n presentation reports engine calc.test_engine_parity api.test_country_basis api.test_estate_currency --noinput --keepdb --parallel 2 --exclude-tag slow` -- expected: all pass.
- `uv run python scripts/check_preset_immutability.py HEAD` -- expected: exit 0.
- `cd web && npm run i18n && npx tsc --noEmit -p . && npm test` -- expected: pass.

## Auto Run Result

Status: done

**Summary:** Jordan is now a versioned Country law, `jo@2019-06-02` (Personal Status Law 15/2019). It is data only, uses no engine change and is off in production: the checklist is unregistered with 15 open blockers. Hanafi fills the gaps (art. 325). The preset uses the son's-line-only two-pass Obligatory bequest (art. 279: cap 1/3, 2:1, credit and top-up, excluded if an heir, before voluntary bequests), the lone spouse before distant kin (art. 312, `before_distant_kin` from 17.1), ranked distant kin (art. 301), mushtaraka (art. 296) and, per the owner decision of 2026-12-20, art. 290 as the Egypt case reading `by_siblings_present`. The version date 2019-06-02 is the researched Official Gazette no. 5578 publication date (Refworld and an archived gazette copy), confirmed by an open blocker. Every `checked_on` is the 2026-11-16 research date. The Jordan notice and statute name are AI-drafted, pending review, in ar/en/fr. Every expectation is labelled derived.

**Files changed:**
- `presets/jo/2019-06-02.toml`, `presets/jo/2019-06-02.checklist.toml`: the immutable version and the unregistered checklist with open blockers.
- `presets/test_jordan.py` (new): file, rule-row, bequest-row, citation, gate, app-path (temp registry), currency and budget tests on the real file.
- `i18n/terms/{ar,en,fr}.json`, `i18n/tests.py`, `web/src/i18n/validate.ts`, `web/src/i18n/validate.test.ts`, `web/src/i18n/catalog.generated.ts`: `statute.jo_personal_status_15_2019` and `preset.jo.notice`, pending, and required in both validators.
- `engine/tests/test_jordan_uae_algeria_rules.py`, `presets/README.md`: the 17.1 value matrix now records `by_siblings_present` for jo, and the README has a Jordan section.
- `_bmad-output/implementation-artifacts/deferred-work.md`, `epic-12-copy-review-checklist.md`: the 17.2 handoff and the pending copy counts.

**Review:** 43 findings (medium 17, low 20, false 6), from one combined deep codex pass.
- **Patched:** 8 entries (5 medium, 3 low), sent to the same sonnet implementer:
  - per-person app assertions;
  - a served art. 290 preview test;
  - the implicit JOD currency test;
  - art. 296 citations in every locale;
  - the 17.1 matrix and README corrected to `by_siblings_present`;
  - art. 290 option assertions and the floor row;
  - non-empty step and replace-status assertions;
  - the checklist note on apostate and missing person.
- **Deferred:** 3 pre-existing items, in the frontmatter:
  - Interview hints use the default School for a pin;
  - the case (b) sister cites the Hanafi gap;
  - a spouse-excluded distant relative cites the Hanafi gap.
- **Rejected:** 11 low and 6 false, with reasons in the triage log (15.4 test-pattern precedents, intended gate behaviour, the class 3 vocabulary already a blocker, and scope claims).

**Follow-up review recommended:** true. Five medium entries were patched. The unverified risk is the patched test code itself: the per-person matching by Arabic relationship label after reopen and share, the served art. 290 case and the `lifted()` JOD currency test were added after review and never reviewed. The real-PDF path for jo is also not exercised on this host, where WeasyPrint is missing.

**Verification:**
- `manage.py test presets i18n presentation reports engine calc.test_engine_parity api.test_country_basis api.test_estate_currency --keepdb --parallel 2 --exclude-tag slow`: 813 OK after implementation, then 816 OK after the patches, 6 skipped both times (the real-PDF tests).
- `check_preset_immutability.py HEAD`: exit 0.
- `npm run i18n`: ok (ar, en, fr). `npx tsc --noEmit`: clean. `npm test`: 1146 pass, 0 fail.
- Matrix audit: every I/O row has a passing test in `presets/test_jordan.py`, and none is skipped.

**Residual risks:**
- All Jordan expectations are derived from an unofficial, summarised digest. The owner must close 15 blockers before go-live, including article numbering, the effective date, art. 281(c), art. 279(b), the art. 312 ordering, the art. 279(d) daughter's line and the art. 290 case reading.
- The ar/fr notice and statute name need native and owner review.
- The three deferred presentation and Interview issues remain visible under a jo pin once it is registered.
