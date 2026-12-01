---
title: 'Story 12.6: Give the owner a repeatable five-Heir usability test'
type: 'feature'
created: '2026-12-02'
status: 'done'
baseline_revision: 'e619a7c08b5040aec399843d2ac00d13c4eda329'
review_loop_iteration: 0
followup_review_recommended: true
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-12-context.md'
warnings: ['oversized']
deferred: []
---

<intent-contract>

## Intent

**Problem:** SM-1 (five Heirs in 5 or fewer actions, a typical Case under 3 minutes) can only be measured by FR-45's moderated test, and no test pack exists. Without a fixed family, script, counting rules and sheet, results from different sessions or releases cannot be compared.

**Approach:** Add a versioned usability pack in `metrics/usability/`: an owner README with a rerun checklist, matching Arabic and English moderator protocols (setup and reset, start state, a neutral task script, timing, counting rules, and how to record), an empty recording sheet, and a `usability_summary` command that scores a filled sheet without dropping any attempt. Drift tests keep the two languages and the UI labels in step.

## Boundaries & Constraints

**Always:**
- **Pack version.** Every pack file carries `Pack version: 1`. The README says that any change to the family, script, counting rules or scoring needs a new version, and that results from different versions are not compared.
- **Review status, stated honestly.** The README begins with `Status: draft — awaiting owner review` and lists these owner confirmations as **open, not yet recorded**: (1) the fixture family; (2) the start and stop boundaries and the counting rules; (3) the median scoring method; (4) native review of the Arabic protocol. It also states: no participant has been tested yet; SM-1 has not been measured; and this pack alone cannot show SM-1 is achieved.
- **Fixture.** A male deceased leaves a wife, mother, father, one son and one daughter. There is no estate amount, names are left at their default labels, and there are no real names or estate data. The expected Share preview shows Wife 1/8, Mother 1/6, Father 1/6, Son 13/36 and Daughter 13/72. All four Sunni Schools agree on this family, so no School choice should appear. If one does appear, it counts as a deviation. These shares were checked against the engine under all four Schools on 2026-12-02. The protocol tells the moderator to check that the fractions shown are equal to these values, because the preview may print them over a common denominator.
- **Protocols.** There are two protocol files: `protocol.en.md` (English) and `protocol.ar.md` (Arabic, RTL prose, the same content). Both have the same sections in the same order, and each heading starts with a stable id from `[U1]` to `[U9]`:
  - `[U1]` **Before the session.** Use a fresh private/incognito window on the release under test. There is no sign-in, no account and no recording. Note the release shown in the footer.
  - `[U2]` **Setup** (moderator, not timed, not counted). Open `/<lang>/interview/` in the script language. A fresh private window opens a new Case directly at the deceased form. Choose Male, leave the estate empty, then Save and continue. If a previous Case appears instead (a "case in progress" prompt), choose Start over and confirm with Yes, start over. If the page shows a Start now button (for example after an expired Case), press it.
  - `[U3]` **Start state.** The heirs screen shows an empty Add relatives panel. The participant has not yet seen the screen.
  - `[U4]` **Task script.** A neutral text the moderator reads aloud. It describes the family in plain words, says names are not needed, and asks the participant to enter the family and say when they believe the shares are shown. It never names a button, a panel or a gesture.
  - `[U5]` **Timing.** The timer starts when the moderator finishes reading the task. It stops at the first moment when exactly the five correct heirs are listed and the Share preview shows a share for each, with the line "Same result in all four Sunni schools". A participant's claim of being done does not stop the timer. Time is recorded in whole seconds. The session stops as **unfinished** at 10 minutes, or when the participant gives up.
  - `[U6]` **Counted actions.**
    - Counted: every activation of an on-screen control during the timed task (press, tap, click, or keyboard Enter/Space), each completed drag-and-drop, and each committed text edit, counted once when it saves.
    - Counted, including stepper presses, refused adds, error recoveries, corrections, Undo presses and removal confirmations.
    - Not counted: scrolling, panning, keyboard focus moves, and the moderator's own actions.
    - Under these rules, the ideal path is 5 actions: one press of each relationship button.
  - `[U7]` **Moderator help.** Allowed prompts are the task text repeated word for word, and "Please carry on as you think best." Any other hint counts as assistance. Log each instance; the timer keeps running and the attempt is marked assisted. The moderator never touches the device during the task.
  - `[U8]` **Recording.** Fill one sheet row per attempt. Never discard an unfinished or assisted attempt. Record deviations, such as a School prompt, an outage, an interruption or a different device.
  - `[U9]` **Reset after the session.** Choose Start over, confirm, close the private window, and clear nothing else.
  - **UI labels.** Each protocol ends with a `UI labels` list of the exact labels it quotes, in its own language, each in backticks. Both lists must cover: Male, Save and continue, Add relatives, Start over, Yes start over, Share preview, Same result in all four Sunni schools, Undo, and the five relationship terms. Start now may also be listed. Relationship terms come from `i18n/terms/{en,ar}.json` (generated into `web/src/i18n/catalog.generated.ts`). They are taken from `web/src/i18n/messages.ts` and `web/src/i18n/catalog.generated.ts`.
- **Sheet** (`metrics/usability/recording-sheet.csv`). UTF-8, with a header row and no data rows. The columns are exactly: `pack_version,release,session_date,participant_code,script_language,device,input_method,attempt_status,assisted,assistance_count,action_count,elapsed_seconds,undo_count,refused_or_error_count,deviations,notes`.
  - `attempt_status` ∈ `completed|unfinished`.
  - `assisted` ∈ `yes|no`.
  - `script_language` ∈ `ar|en`.
  - `participant_code` is an anonymous code such as `P01`. The README forbids names, contact details, account ids, Case links, screenshots or recordings.
- **Summary command** (`python manage.py usability_summary <csv>`). It prints one line per attempt, in file order, including unfinished and assisted attempts. It then prints, per pack version:
  - n;
  - completed, unassisted and unfinished counts;
  - the median `elapsed_seconds` and median `action_count` of completed attempts, and the same medians for completed unassisted attempts;
  - how many completed attempts used 5 or fewer actions;
  - whether the completed median is under 180 s.
  
  It always ends with this line: `Small moderated sample: not a statistical result and not a production baseline.` It warns when fewer than 5 attempts were completed.
- Arabic protocol text is AI-drafted and needs native and owner review. Record it in `deferred-work.md`.

**Never:**
- No change to the product UI, `messages.ts`, the catalog, `.po` files, metrics events, models or migrations. No new analytics, cookies or stored participant data.
- Never mark the pack owner-reviewed. Never claim participants were tested or SM-1 achieved, and never infer SM-1 from page views or `DailyCount`.
- The summary command never drops, imputes or merges rows, and never compares rows across pack versions.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Mixed sheet | 6 rows: 4 completed unassisted, 1 completed assisted, 1 unfinished | 6 attempt lines in file order. Medians over the 5 completed rows and over the 4 unassisted rows. Unfinished count 1. Closing sample line. | — |
| Fewer than 5 completed | 3 completed rows | Summary plus `Fewer than 5 completed attempts: SM-1 cannot be assessed.` | — |
| Empty sheet | the shipped header-only CSV | `No attempts recorded.` No median, no target verdict. | exit 0 |
| Bad row | `elapsed_seconds=abc`, or `attempt_status=done` | — | `CommandError` naming the row number and column |
| Wrong header | missing or renamed column | — | `CommandError` listing the expected columns |
| Two versions | rows with pack_version 1 and 2 | separate summary per version, none combined | — |

</intent-contract>

## Code Map

- `metrics/DICTIONARY.md` -- its SM-1 section reserves SM-1 to Story 12.6. Add one sentence pointing to `metrics/usability/README.md`. Leave the drift-tested phrases and the event rows untouched.
- `metrics/tests.py` -- existing `DictionaryTests(SimpleTestCase)` is the pattern for reading a doc file from `settings.BASE_DIR`. Add the new tests here.
- `metrics/management/commands/purge_metric_markers.py` -- the existing command pattern (`BaseCommand`, `self.stdout.write`) to follow.
- `web/src/app/[locale]/interview/start-case.tsx:590-672` -- start state. The `none` view shows Start now. `existing` shows Resume or Start over. `confirmStartOver` asks for confirmation. After start, `screenOf` (`web/src/interview/flow.ts:236`) goes to the deceased form, then heirs. A School is asked only when the Schools disagree.
- `web/src/app/[locale]/interview/add-relatives.tsx:127-194` -- one button per relationship (`Add {relationship}`, visible term plus " +"), with an optional −/+ count stepper (a bulk add of N in one press). Buttons can also be dragged onto tree drop targets.
- `web/src/app/[locale]/interview/share-preview.tsx:404-430` -- each preview row shows a fraction and a percent.
- `web/src/i18n/messages.ts` -- en (from line 715) and ar (from line 360) `interview` labels:
  - `start` Start now / ابدأ الآن
  - `genderMale` Male / ذكر
  - `deceasedSave` Save and continue / حفظ ومتابعة
  - `addRelativesHeading` Add relatives / إضافة أقارب
  - `startOver` Start over / البدء من جديد
  - `startOverYes` Yes, start over / نعم، ابدأ من جديد
  - `previewHeading` Share preview / معاينة الأنصبة
  - `undoAction` Undo / تراجع
  
  Read-only.
- `web/src/i18n/catalog.generated.ts:247-268,364-385` -- relationship terms. Arabic: زوجة، أم، أب، ابن، بنت. English: Wife, Mother, Father, Son, Daughter. Read-only.
- `_bmad-output/planning-artifacts/prds/prd-mawareeth-2026-11-16/prd.md:541-546,598` -- FR-45 and SM-1 wording.
- `_bmad-output/implementation-artifacts/deferred-work.md` -- append a Story 12.6 entry.

## Tasks & Acceptance

**Execution:**
- [ ] `metrics/usability/README.md` -- owner guide: status and open confirmations, what the pack contains, the privacy rules, a rerun checklist, how to score with `usability_summary`, how to read the result against SM-1 (no statistical claim), and the versioning rule.
- [ ] `metrics/usability/protocol.en.md` -- `[U1]`–`[U9]` plus the UI labels list, as specified.
- [ ] `metrics/usability/protocol.ar.md` -- the same content in Arabic, with the same section ids and order, plus the Arabic UI labels list.
- [ ] `metrics/usability/recording-sheet.csv` -- header-only sheet.
- [ ] `metrics/management/commands/usability_summary.py` -- the scoring command, as specified. Use the stdlib `csv` and `statistics.median`. No imports from engine, calc, presentation or api.
- [ ] `metrics/DICTIONARY.md` -- add the pointer to the pack in the SM-1 section.
- [ ] `metrics/tests.py` -- add `UsabilityPackTests(SimpleTestCase)`:
  - Both protocols have identical ordered `[Un]` ids and `Pack version: 1`.
  - Every backticked UI label appears in `messages.ts` or `catalog.generated.ts`, and the required labels are present in each language.
  - The CSV header matches exactly, with no data rows.
  - The README contains `awaiting owner review` and `open, not yet recorded`.
  
  Add `UsabilitySummaryTests(SimpleTestCase)` covering every matrix row, using temp CSV files.
- [ ] `_bmad-output/implementation-artifacts/deferred-work.md` -- Story 12.6 entry: the four open owner confirmations, and that the Arabic protocol is AI-drafted and needs native review.

**Acceptance Criteria:**
- Given the pack, when the owner reads the README and either protocol, then setup, start state, task, timing, counting (bulk-add, errors, corrections, Undo, help) and recording are defined identically in Arabic and English, with no real names or estate data.
- Given a later rerun, when the owner follows the README checklist, then the same family, pack version, rules and scoring are reused, with the release, date and deviations recorded on the sheet.
- Given a UI label used in a protocol is renamed in `messages.ts` or the catalog, when the metrics tests run, then the drift test fails.
- Given the repository, when searched, then nothing marks the pack owner-reviewed or claims SM-1 measured or achieved.

## Spec Change Log

## Review Triage Log

### 2026-12-02 — Review pass
- Layers ran as ONE combined read-only `codex` call (Codex tier: standard; 27.2 kB diff). The patches touched 5 files, so they went to the step-03 sonnet implementation agent.
- verdicts: 24 findings — high 0, medium 6, low 15, false 1, maybe-false 0
- findings:
  - blind-hunter
    - `[medium]` `[patch]` Repeat attempts by one participant can suppress the fewer-than-5 warning. The warning now counts distinct completed `participant_code` values; a test runs five rows from one code.
    - `[low]` `[patch]` Releases could be pooled, and the row line omitted the release and date. Row lines now print both, and the README requires one working sheet per release run.
    - `[medium]` `[patch]` A wrong fraction could still stop the timer. [U5] in both languages now says the timer stops only when the five shares equal the expected values.
    - `[medium]` `[patch]` The bulk-add count was ambiguous. [U6] in both languages: one press counts as one action, and each stepper press counts separately.
    - `[low]` `[patch]` No rounding rule for whole seconds. Time is now rounded down, as a stopwatch shows it (protocols and README).
    - `[medium]` `[patch]` `assisted` and `assistance_count` could disagree, so an assisted attempt could enter the unassisted median. Agreement is now enforced, and the mixed-sheet fixture is fixed.
    - `[low]` `[patch]` The Start over and Start now fallbacks ended before the start state. [U2] step 5 is added in both languages.
  - edge-case-hunter
    - `[low]` `[patch]` A decode error raised a traceback. `UnicodeError` and `csv.Error` now become a `CommandError` with the line.
    - `[medium]` `[patch]` An unclosed quote silently absorbed later rows (reproduced locally). Reading now uses `csv.reader(strict=True)`, and a test was added.
    - `[low]` `[patch]` Row numbers were wrong after multi-line fields. They now use `reader.line_num`.
    - `[low]` `[patch]` A blank participant_code, release or session_date was accepted. These are now required, and a test was added.
    - `[medium]` `[patch]` assisted/count mismatch: same root cause and fix as the blind-hunter row.
    - `[low]` `[reject]` A digit string over Python's int-conversion limit (more than 4300 digits) raises a traceback. Nobody types that into a hand-filled sheet, and the fix adds a guard.
    - `[low]` `[patch]` A completed row could exceed the 10-minute cutoff. Completed rows with more than 600 s are now rejected, and a test was added.
    - `[medium]` `[patch]` Distinct-participant minimum: same fix as the blind-hunter row.
    - `[low]` `[patch]` Fallback setup branches: same fix as the blind-hunter row.
    - `[low]` `[patch]` Bulk-add count: same fix as the blind-hunter row.
    - `[low]` `[reject]` The drift test searches the concatenated catalogues, so a duplicate string elsewhere could hide a rename. A label surviving only as an unrelated duplicate is unlikely, and a fix needs key-by-key lookups.
  - verification-gap
    - `[low]` `[patch]` The exact 180 s cutoff was untested. A test now asserts "no" at exactly 180.
    - `[low]` `[patch]` An unfinished-only sheet was untested. A test was added, including blank time and actions.
    - `[low]` `[patch]` The shipped CSV was never passed to the command. A `call_command` test now runs on `recording-sheet.csv`.
    - `[low]` `[patch]` Arabic rows were untested. A test accepts an `ar` row and checks the output.
    - `[low]` `[patch]` Other: unclosed quote. Same root cause and fix as the edge-case row.
  - intent-alignment
    - `[false]` `[reject]` The tests do not observe a live session or a participant sample. The story's tooling delivery is "owner review and an empty reusable sheet … without falsely claiming participants were tested", so the pack must not run or simulate sessions.
  - cross-story-contract: no contract shape changed (no finding).

## Design Notes

**Why the moderator does the deceased step.** SM-1 counts actions to enter the *family* (heirs). Making the start state a saved male deceased keeps every session's timed task the same and keeps the ideal path at exactly 5 presses. It is listed as owner confirmation (2).

**Median.** The primary figure is the median over completed attempts, with assisted attempts included and flagged. The median over completed unassisted attempts is shown beside it. Unfinished attempts are counted and listed but have no completion time, so they never shorten the median. This is owner confirmation (3).

## Verification

**Commands:**
- `uv run python manage.py test metrics --noinput --keepdb --parallel 2 --exclude-tag slow` -- expected: pass.
- `uv run python manage.py usability_summary metrics/usability/recording-sheet.csv` -- expected: `No attempts recorded.`, exit 0.
- `uv run python manage.py makemigrations --check --dry-run` -- expected: no changes.
- `git grep -nE "^(from|import) (engine|calc|presentation|api)" -- metrics/` -- expected: no output.
- `git diff --stat -- locale web` -- expected: no output.

## Auto Run Result

Status: done

**Summary.** Added a versioned (v1) five-Heir usability pack for FR-45 / SM-1 in `metrics/usability/`. It contains:
- an owner README, marked draft and awaiting owner review, with four open confirmations;
- matching English and Arabic moderator protocols `[U1]`–`[U9]`: setup and reset, start state, a neutral task script, timing, counting rules, help and recording;
- a header-only recording sheet;
- a `usability_summary` command that scores a filled sheet per pack version without dropping, imputing or merging attempts.

Drift tests keep the two protocols' section ids aligned, keep the quoted UI labels in step with `messages.ts` and the catalogue, and check the sheet header. The fixture family (male deceased; wife, mother, father, son, daughter) was checked against the engine under all four Schools: 1/8, 1/6, 1/6, 13/36, 13/72.

**Files changed**
- `metrics/usability/README.md` -- owner guide, status, rerun checklist, reading the result, versioning.
- `metrics/usability/protocol.en.md`, `metrics/usability/protocol.ar.md` -- the moderator protocol in both languages (Arabic is an AI draft).
- `metrics/usability/recording-sheet.csv` -- empty sheet.
- `metrics/management/commands/usability_summary.py` -- strict CSV scoring, with medians, target checks and a sample warning.
- `metrics/DICTIONARY.md` -- SM-1 points to the pack.
- `metrics/tests.py` -- `UsabilityPackTests` and `UsabilitySummaryTests` (19 tests).
- `_bmad-output/implementation-artifacts/deferred-work.md` -- open owner confirmations, and the Arabic text needing native review.

**Review findings.** 24 findings: 21 patched (5 medium root causes, the rest low), 0 deferred, 3 rejected:
- low: int-conversion overflow on a digit string over 4300 digits, which is unrealistic and needs a guard;
- low: drift test searching concatenated catalogues, where an unrelated duplicate hiding a rename is unlikely and the fix needs key lookups;
- false: no live-session test, because the story must not claim participants were tested.

The patches were applied by the sonnet implementation agent, since they touched more than 3 files.

**Follow-up review recommendation:** true (patched: high 0, medium 5, low 16 rows). Unverified risk: no review layer has re-read the patched protocol rules ([U2] step 5, [U5] stop and rounding, [U6] bulk-add) or the new strict CSV validation (assisted/count agreement, 600 s cutoff, required fields). In particular, nobody has checked that the Arabic wording of the new rules matches the English.

**Verification (2026-12-02):**
- `test metrics --parallel 2 --exclude-tag slow`: 52 tests OK.
- `usability_summary metrics/usability/recording-sheet.csv`: prints "No attempts recorded.", exit 0.
- `makemigrations --check --dry-run`: no changes.
- No `engine|calc|presentation|api` import under `metrics/`.
- No diff under `locale` or `web`.

**Residual risks.**
- Four owner confirmations are open: the fixture, the boundaries and counting rules, the median method, and native review of the Arabic text. Nothing is marked reviewed.
- The protocols were not dry-run in a browser. The setup steps rely on the current Interview flow (fresh private window → deceased form → Add relatives).
- The drift test checks that each label string exists, not which message key holds it.
