---
title: 'Release the estate currency chooser: lift the estate_currency writer hold (Epic 16 retro item 83)'
type: 'feature'
created: '2026-12-22'
status: 'done'
baseline_revision: '41f3072e9204f875e607592d73e9e8a3b536341e'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/spec-16-1-choose-and-retain-the-estate-currency.md'
  - '{project-root}/deploy/README.md'
deferred:
  - summary: >-
      A very large estate is accepted, then cannot be calculated or saved: above about 90 trillion in a two-decimal currency, and above about 9 trillion in JOD.
    evidence: |-
      clean_estate allows 15 whole digits, but minor_units refuses more than 2**53 - 1 minor units. SAR has the same fault today; the chooser lowers the limit for JOD.
    location: >-
      api/anonymous_case.py:109
    severity: medium
  - summary: >-
      CI does not run the live browser journey that picks EGP, saves and reopens.
    evidence: |-
      web/playwright.config.ts makes the live project opt-in; CI runs only the stubbed suite.
    severity: low
  - summary: >-
      No web fixture combines a non-SAR currency with the unavailable, choose_school, Country law, shared, received or conflict responses.
    evidence: |-
      Each part is parsed and tested separately; web/src/api/case.test.ts, shares.test.ts and invites.test.ts use SAR or not_ready bodies.
    severity: low
followup_review_recommended: false
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

As a user outside Saudi Arabia, I want to choose the currency of the estate, so that the shares I see, save and share are in my own currency.

**Problem:** Story 16.1 built the currency chooser (FR-23) but shipped only the reader. `estate_currency` is in `WRITER_HELD_FEATURES`, so the chooser is hidden and every new case is SAR. No browser test exercises the chooser as a user sees it.

**Approach:** Record the active production image, which already reads `estate_currency`, in the snapshot matrix. Remove the hold, update the tests that assumed it, add a page-level chooser test, and release through the normal deploy with its rollback gate.

## Boundaries & Constraints

**Always:**
- Record before release: the new `matrix.json` entry is copied from the active production slot's own `/health/release/` answer, after confirming its `commit`. If that answer does not list `estate_currency` in `snapshot_features`, stop: the hold stays.
- The matrix entry and the hold removal may share one PR, because the reader image is already deployed.
- `SNAPSHOT_WRITE_VERSION=2` and `SNAPSHOT_WRITE_EXTENDED=1` stay as they are on the host. If production turns out to run `SNAPSHOT_WRITE_EXTENDED=0`, deploy with it off, then turn it on with a second `--rotate-config` deploy, as `deploy/README.md` describes.
- Keep the hold mechanism, and keep tests that a held `estate_currency` hides the chooser and refuses the save. They now apply the hold by patching.
- A case already in progress at the deploy stays SAR until its user picks another currency.

**Never:**
- No change to the currency list, the defaults, the precision rules, message text or saved data, and no backfill. No exchange-rate conversion.
- Do not weaken `content_gate` or the rollback gate, and do not invent or predict matrix content.
- Do not register the Jordan, UAE or Algeria presets.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| New case, School | Page in English / French / Arabic | Chooser shown on "Automatic", with USD / EUR / SAR | N/A |
| Explicit choice | Pick EGP, save, reopen, share, PDF | EGP everywhere, including after a language change | N/A |
| Case in progress at the deploy | Session without a `currency` key | SAR, explicit; chooser shown with SAR selected and no "Automatic" option | N/A |
| Existing Saved case or share | Stored SAR, explicit | Opens and shows exactly as before | N/A |
| Amount too fine | Estate `12.5`, pick LBP | Case unchanged | `estate: currency_precision` beside the field |
| Offset too fine | Implicit USD, gift `1.234` | Case unchanged | `amount: currency_precision` (was `decimals`) |
| Rolled back to the reader image | Case started, or given another currency, under the new release | Still opens and calculates | Save refused with `unsupported_content`, nothing written |
| Rollback target lacks the feature | Slot does not advertise `estate_currency` | Deploy stops before the route moves | `release_check` fails `rollback` |

</frozen-after-approval>

## Code Map

- `api/snapshots.py:26-27` -- the hold and its comment. `currency_active()` (`:132`) derives from it and switches the API and the chooser; no other production code should need to change.
- `api/fixtures/snapshots/matrix.json` -- the last entry is Epic 15 (`5e90a22b`), which does not read `estate_currency`. Epic 16 (`ef386eb3`) added the reader.
- `mawareeth/release_gates.py` -- `snapshots()` and `content_gate`: CI fails if the writer emits what the latest recorded image cannot read.
- `api/anonymous_case.py` `start()` -- writes `currency: None` once the feature is active.
- `api/test_estate_currency.py` -- `lifted()`, also used by `presets/test_{jordan,uae,algeria}.py`, and `DormantTests`.
- `web/src/app/[locale]/interview/deceased-form.tsx:144-168` -- the chooser. Its unit tests exist; page-level ones do not.
- `web/e2e/api.ts`, `web/e2e/interview.spec.ts:641` -- the stubbed API and an existing deceased-form flow to follow.
- `web/e2e-live/live.ts`, `mawareeth/settings_e2e_live.py` -- the local run against real Django. The settings set writer 2 but not `SNAPSHOT_WRITE_EXTENDED`, whose default is off, so the chooser would stay off there.
- `deploy/README.md:1337-1340` -- the paragraph that says the feature is held.

## Tasks & Acceptance

**Execution:**
- [x] Production host (Ahmad) -- read the active slot's `/health/release/` and give its JSON to the developer; confirm `SNAPSHOT_WRITE_VERSION` and `SNAPSHOT_WRITE_EXTENDED` -- the edge answers 404 for this path, so it must be read on the host. This blocks the next task.
- [x] `api/fixtures/snapshots/matrix.json` -- append that image, following the README's recording steps -- the gate then accepts the feature.
- [x] `api/snapshots.py` -- set `WRITER_HELD_FEATURES = frozenset()` and replace the `estate_currency` comment -- this turns the chooser on.
- [x] `api/test_estate_currency.py` -- make `DormantTests` apply the hold by patching. Add tests that the default code, with the writer settings production uses, offers the chooser; that a session without the key stays SAR; and that a case with `currency: None` opens but is refused at save under the hold -- covers the in-progress and rollback rows.
- [x] `api/test_release_restore_checks.py` -- add `estate_currency` to the features that pass, and assert that the list without it fails.
- [x] `mawareeth/tests.py` -- expect `estate_currency` in `snapshot_writes_features`.
- [x] `api/test_offsets.py` -- expect `currency_precision` for the `1.234` gift.
- [x] `api/test_bequest_prompt.py` -- the two `DismissalTests` that switch to an older writer must use a case that writer can save, so that they still test only the dropped dismissal.
- [x] `web/e2e/interview.spec.ts` -- add chooser tests on the stubbed API in English and Arabic: "Automatic" is selected first; choosing the same currency sends it; a refused choice shows its message beside the field; the chooser is absent when `currency_choice` is false; it works by keyboard, and axe reports no serious or critical violations.
- [x] `mawareeth/settings_e2e_live.py`, `web/e2e-live/journey.spec.ts` -- set `SNAPSHOT_WRITE_EXTENDED = True`; add a journey that picks EGP, saves, reopens and still shows EGP.
- [x] `deploy/README.md` -- replace the "held this way" paragraph with the released state and the effect of a rollback.
- [x] `_bmad-output/implementation-artifacts/deferred-work.md`, `sprint-status.yaml` -- close the writer-release follow-up and item 83 after the production check.

**Acceptance Criteria:**
- Given the merged branch, when CI runs, then the `snapshots` gate passes with the hold removed and without any change to the gate itself.
- Given the deploy, when the rollback gate runs, then it passes against the active slot, and the new slot lists `estate_currency` in `snapshot_writes_features`.
- Given production after the deploy, when I start a case in French, then the chooser shows "Automatique" with the euro; and when I pick EGP, save and reopen, then the amounts and the draft PDF are in EGP.
- Given the release note, when it is published, then it says that new cases no longer always start in SAR.

## Implementation Notes

**Production release identity (read 2026-12-22 over SSH, at the owner's request).** The Caddy route points at `app-green`,
the only running slot. `SNAPSHOT_WRITE_VERSION=2` and `SNAPSHOT_WRITE_EXTENDED=1` in both `runtime.env` and the slot. The
slot's own `/health/release/` answered (version 3.0.27, the Epic 18 image):

```json
{"status": "ok", "version": "3.0.27", "release": "39b4bf85051b56665eeae79bb72d91325cc5d725", "snapshot_reads": [1, 2], "snapshot_writes": 2, "snapshot_relationships": ["brother", "daughter", "daughter_of_daughter", "daughter_of_son", "daughter_of_son_of_son", "father", "grandfather", "husband", "maternal_aunt", "maternal_brother", "maternal_grandfather", "maternal_grandmother", "maternal_sister", "maternal_uncle", "mother", "paternal_aunt", "paternal_brother", "paternal_grandmother", "paternal_sister", "paternal_uncle", "sister", "son", "son_of_brother", "son_of_daughter", "son_of_paternal_brother", "son_of_paternal_uncle", "son_of_son", "son_of_son_of_son", "son_of_uncle", "uncle", "wife"], "snapshot_features": ["answers", "bequest_prompt_dismissal", "country_basis", "estate_currency", "offsets"], "snapshot_writes_relationships": ["brother", "daughter", "daughter_of_daughter", "daughter_of_son", "daughter_of_son_of_son", "father", "grandfather", "husband", "maternal_aunt", "maternal_brother", "maternal_grandfather", "maternal_grandmother", "maternal_sister", "maternal_uncle", "mother", "paternal_aunt", "paternal_brother", "paternal_grandmother", "paternal_sister", "paternal_uncle", "sister", "son", "son_of_brother", "son_of_daughter", "son_of_paternal_brother", "son_of_paternal_uncle", "son_of_son", "son_of_son_of_son", "son_of_uncle", "uncle", "wife"], "snapshot_writes_features": ["answers", "bequest_prompt_dismissal", "country_basis", "offsets"], "commit": "39b4bf85051b56665eeae79bb72d91325cc5d725"}
```

**Local run rules.** Commit nothing, push nothing, deploy nothing. Leave the last task (closing `deferred-work.md` and
`sprint-status.yaml`) open: it waits for the production check. Django tests need PostgreSQL on localhost:5432; run
`uv run python manage.py test <targeted labels> --noinput --keepdb --parallel 2 --exclude-tag slow`, never two Django test
runs at once. The full suite runs in CI.

## Spec Change Log

## Review Triage Log

### 2026-12-23 — Review pass
- verdicts: 38 findings — high 0, medium 17, low 21, false 0, maybe-false 0
- layers: one combined read-only codex call; intent-alignment is descriptive and reported no findings
- findings:
  - `[medium]` `[patch]` blind-hunter: the dismissal-only rollback target also lacks estate_currency — patched: the target now lacks only the dismissal
  - `[medium]` `[patch]` blind-hunter: the chooser-off test runs with the extended writer off — patched: the test runs with writer 2 and extended on, so only the hold hides the chooser
  - `[medium]` `[patch]` blind-hunter: the rollback test never opens a stored case — patched: a case saved before the hold is opened under it and its stored row is unchanged
  - `[medium]` `[patch]` blind-hunter: legacy_currency does not check that the dismissal survives — patched: the live dismissal is asserted after the SAR update
  - `[low]` `[reject]` blind-hunter: the English preview stub mixes USD and SAR — the stub mixes a USD basis with SAR amounts, but these tests assert only the form, and amounts are checked by Django and the live journey; a second presented fixture is not worth adding
  - `[low]` `[reject]` blind-hunter: no French or new-case page test — the spec asks for English and Arabic; French is covered by the Django test and by the production check
  - `[medium]` `[patch]` blind-hunter: no page test for 12.5 / LBP — patched: added the 12.5 / LBP page test in English and Arabic
  - `[low]` `[patch]` blind-hunter: the live journey accepts any EGP text — patched: each share amount in the inheritance table must be in EGP
  - `[low]` `[patch]` blind-hunter: the README overstates which cases cannot be saved — patched: the README now says an explicit SAR case still saves
  - `[medium]` `[defer]` blind-hunter: a large estate switched to JOD exceeds the safe integer — real (JOD above 9,007,199,254,740 is accepted, then cannot be calculated or saved), but SAR already fails the same way above about 90 trillion; pre-existing input limit, deferred
  - `[medium]` `[defer]` edge-case-hunter: a large estate switched to JOD — real (JOD above 9,007,199,254,740 is accepted, then cannot be calculated or saved), but SAR already fails the same way above about 90 trillion; pre-existing input limit, deferred
  - `[medium]` `[patch]` edge-case-hunter: the SAR update could clear the dismissal — patched: the live dismissal is asserted after the SAR update
  - `[medium]` `[patch]` edge-case-hunter: rollback opening of stored cases untested — patched: a case saved before the hold is opened under it and its stored row is unchanged
  - `[medium]` `[patch]` edge-case-hunter: rollback preview currency unchecked — patched: every previewed amount must be in the expected currency
  - `[low]` `[reject]` edge-case-hunter: USD basis over SAR amounts in the stub — the stub mixes a USD basis with SAR amounts, but these tests assert only the form, and amounts are checked by Django and the live journey; a second presented fixture is not worth adding
  - `[low]` `[patch]` edge-case-hunter: live journey share currency unchecked — patched: each share amount in the inheritance table must be in EGP
  - `[medium]` `[patch]` edge-case-hunter: dismissal enforcement no longer isolated — patched: the target now lacks only the dismissal
  - `[low]` `[patch]` edge-case-hunter: README claim about explicit SAR — patched: the README now says an explicit SAR case still saves
  - `[medium]` `[patch]` verification-gap: rollback test does not isolate the dismissal — patched: the target now lacks only the dismissal
  - `[medium]` `[patch]` verification-gap: held chooser test passes without the hold — patched: the test runs with writer 2 and extended on, so only the hold hides the chooser
  - `[medium]` `[patch]` verification-gap: dismissal tests can lose their precondition — patched: the live dismissal is asserted after the SAR update
  - `[low]` `[defer]` verification-gap: CI does not run the live chooser journey — the live project is local by design; deferred as a CI policy choice
  - `[medium]` `[patch]` verification-gap: rolled-back amounts are not checked for currency — patched: every previewed amount must be in the expected currency
  - `[medium]` `[patch]` verification-gap: no page test of the estate precision refusal — patched: added the 12.5 / LBP page test in English and Arabic
  - `[medium]` `[defer]` verification-gap (other): JOD range overflow — real (JOD above 9,007,199,254,740 is accepted, then cannot be calculated or saved), but SAR already fails the same way above about 90 trillion; pre-existing input limit, deferred
  - `[low]` `[reject]` verification-gap (other): inconsistent USD stub — the stub mixes a USD basis with SAR amounts, but these tests assert only the form, and amounts are checked by Django and the live journey; a second presented fixture is not worth adding
  - `[low]` `[patch]` verification-gap (other): README and explicit SAR — patched: the README now says an explicit SAR case still saves
  - `[low]` `[reject]` cross-story-contract: opening a Saved case drops the precision refusal — a Saved case keeps its Country pin, so its implicit currency does not change on opening, and every Locale default has two decimals: opening cannot meet a stricter precision today
  - `[low]` `[reject]` cross-story-contract: Save drops unsupported_content — the refusal is shown as a general save failure and nothing is written, as the spec's matrix asks; it needs a rollback, and the intent excludes message changes
  - `[low]` `[reject]` cross-story-contract: autosave drops unsupported_content — the refusal is shown as a general save failure and nothing is written, as the spec's matrix asks; it needs a rollback, and the intent excludes message changes
  - `[low]` `[reject]` cross-story-contract: Save as new drops unsupported_content — the refusal is shown as a general save failure and nothing is written, as the spec's matrix asks; it needs a rollback, and the intent excludes message changes
  - `[low]` `[defer]` cross-story-contract: untested envelope, unavailable with a currency — no defect shown: the parsers accept these envelopes and each part is tested separately; combined fixtures deferred
  - `[low]` `[defer]` cross-story-contract: untested envelope, choose_school in a non-SAR currency — no defect shown: the parsers accept these envelopes and each part is tested separately; combined fixtures deferred
  - `[low]` `[defer]` cross-story-contract: untested envelope, Country law with a currency and facts — no defect shown: the parsers accept these envelopes and each part is tested separately; combined fixtures deferred
  - `[low]` `[defer]` cross-story-contract: untested envelope, offset currency_precision — no defect shown: the parsers accept these envelopes and each part is tested separately; combined fixtures deferred
  - `[low]` `[defer]` cross-story-contract: untested envelope, shared view in EGP — no defect shown: the parsers accept these envelopes and each part is tested separately; combined fixtures deferred
  - `[low]` `[defer]` cross-story-contract: untested envelope, received view in EGP — no defect shown: the parsers accept these envelopes and each part is tested separately; combined fixtures deferred
  - `[low]` `[defer]` cross-story-contract: untested envelope, conflict and cascade with the chooser — no defect shown: the parsers accept these envelopes and each part is tested separately; combined fixtures deferred

## Design Notes

**Is the reader live?** GitHub shows successful production deploys on 2026-12-19, 2026-12-20 and 2026-12-22, following the Epic 16 (`ef386eb3`), #135 (`3d3f2565`) and Epic 18 (`39b4bf85`) merges. All three commits contain the reader. The slot itself was not queried, hence the first task.

**Trial run (2026-12-22).** The hold was lifted in a throwaway copy, on SQLite, without the `slow` tests. These failed because of the change:

- `api.test_estate_currency`: `test_a_save_carrying_non_legacy_currency_is_refused`
- `api.test_release_restore_checks`: `test_extended_writer_over_an_image_that_advertises_the_full_content_passes`, and `test_database_free`, which passes once the image is recorded
- `mawareeth.tests`: `test_release_identity_advertises_the_content_readers_accept_and_the_writer_emits`
- `api.test_offsets`: `test_bad_input_is_refused_and_nothing_is_written`
- `api.test_bequest_prompt`: the baseline-writer and version-one-writer dismissal tests
- `api.test_snapshots.ContentRolloutGateTests`: three tests, which pass once an image that reads the feature is recorded (tried with a made-up entry)

Six other failures, in `api.tests` and `api.test_case_commands`, also occur on SQLite with the hold in place. The real-PDF tests need WeasyPrint's libraries, which were not set up, and some `api` test modules were not in the run. CI on PostgreSQL is the full check.

**Rollback cost.** The older image reads the new cases but refuses to save them, and it cannot be changed now. Prefer fixing forward unless the fault is worse than lost saving.

**Related open work, not in this story:**
- Item 86, the follow-up review of 16.1 and 16.2. Do the 16.1 part before this release, which makes that code live.
- The deferred 16.1 finding about a withdrawn Country version with 3-decimal amounts. Settle it before Jordan (JOD) is registered.

## Verification

**Commands:**
- `python manage.py test --parallel auto` (PostgreSQL) -- expected: all pass
- `python manage.py release_check` -- expected: `release checks passed`
- In `web/`: `npm run i18n`, `npm run typecheck`, `npm test`, `npm run test:e2e` -- expected: all pass
- In `web/`: `npm run test:e2e:live` (local, needs PostgreSQL) -- expected: the EGP journey passes

**Manual checks:**
- After the deploy, run the French and EGP check from the acceptance criteria on production, and read the new slot's `/health/release/` on the host.

## Auto Run Result

Status: done (code complete; not merged, deployed or checked on production)

**Summary.** The hold on `estate_currency` is removed, so the currency chooser turns on with the writer settings production
uses. The active production image (`39b4bf85`) is recorded in the snapshot matrix from its own `/health/release/` answer.

**Files changed**
- `api/snapshots.py` -- the hold is empty; the only production code change.
- `api/fixtures/snapshots/matrix.json` -- the Epic 18 production image.
- `api/test_estate_currency.py` -- released, in-progress and rollback tests; the held tests patch the hold.
- `api/test_release_restore_checks.py`, `mawareeth/tests.py`, `api/test_offsets.py`, `api/test_bequest_prompt.py` -- expectations for the released feature.
- `web/e2e/interview.spec.ts` -- ten page tests of the chooser, English and Arabic.
- `mawareeth/settings_e2e_live.py`, `web/e2e-live/journey.spec.ts` -- the full writer and the EGP journey.
- `deploy/README.md` -- the released state and the effect of a rollback.

**Review.** 38 findings: 19 patched, 11 deferred, 8 rejected; the reason for each is in the Review Triage Log. The patched
findings are seven fixes (five medium, two low), all in tests or the README. Follow-up review: not recommended for this
diff, since no unverified risk from the fixes can be named. Item 86 (the follow-up review of 16.1) is separate and still open.

**Verification**
- Django on PostgreSQL without `slow` tests: 2189 ran, OK, 20 skipped, before the review fixes. After them, the three edited modules: 94 ran, OK.
- `npm run i18n`, `npm run typecheck`, `npm test` (1178): pass. `npm run test:e2e`: 939 passed.
- Live run: only the EGP journey, run by the implementation subagent: passed. The other live journeys were not run.
- `release_check`: every gate passes except `glyphs`, which fails on this workstation because the Noto fonts are not installed.

**Residual risks**
- The `slow` tests and `glyphs` are left to CI. No PDF was rendered here (WeasyPrint's libraries are missing).
- After a rollback, the older image opens the new cases but refuses to save them, except those explicitly in SAR.

**Still open:** the 16.1 part of item 86 before the release; merge and deploy; the French and EGP production check with the
draft PDF; the release note; then closing `deferred-work.md` and item 83.

**Item closed 2026-12-23, at the owner's request, before the deploy.** The 16.1 part of item 86 is done (`83a34d4b`). The merge, the deploy, the production check and the release note are still to do; `deferred-work.md` lists what to check.
