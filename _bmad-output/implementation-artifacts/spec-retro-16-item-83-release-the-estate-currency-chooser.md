---
title: 'Release the estate currency chooser: lift the estate_currency writer hold (Epic 16 retro item 83)'
type: 'feature'
created: '2026-12-22'
status: 'ready-for-dev'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/spec-16-1-choose-and-retain-the-estate-currency.md'
  - '{project-root}/deploy/README.md'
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
- [ ] Production host (Ahmad) -- read the active slot's `/health/release/` and give its JSON to the developer; confirm `SNAPSHOT_WRITE_VERSION` and `SNAPSHOT_WRITE_EXTENDED` -- the edge answers 404 for this path, so it must be read on the host. This blocks the next task.
- [ ] `api/fixtures/snapshots/matrix.json` -- append that image, following the README's recording steps -- the gate then accepts the feature.
- [ ] `api/snapshots.py` -- set `WRITER_HELD_FEATURES = frozenset()` and replace the `estate_currency` comment -- this turns the chooser on.
- [ ] `api/test_estate_currency.py` -- make `DormantTests` apply the hold by patching. Add tests that the default code, with the writer settings production uses, offers the chooser; that a session without the key stays SAR; and that a case with `currency: None` opens but is refused at save under the hold -- covers the in-progress and rollback rows.
- [ ] `api/test_release_restore_checks.py` -- add `estate_currency` to the features that pass, and assert that the list without it fails.
- [ ] `mawareeth/tests.py` -- expect `estate_currency` in `snapshot_writes_features`.
- [ ] `api/test_offsets.py` -- expect `currency_precision` for the `1.234` gift.
- [ ] `api/test_bequest_prompt.py` -- the two `DismissalTests` that switch to an older writer must use a case that writer can save, so that they still test only the dropped dismissal.
- [ ] `web/e2e/interview.spec.ts` -- add chooser tests on the stubbed API in English and Arabic: "Automatic" is selected first; choosing the same currency sends it; a refused choice shows its message beside the field; the chooser is absent when `currency_choice` is false; it works by keyboard, and axe reports no serious or critical violations.
- [ ] `mawareeth/settings_e2e_live.py`, `web/e2e-live/journey.spec.ts` -- set `SNAPSHOT_WRITE_EXTENDED = True`; add a journey that picks EGP, saves, reopens and still shows EGP.
- [ ] `deploy/README.md` -- replace the "held this way" paragraph with the released state and the effect of a rollback.
- [ ] `_bmad-output/implementation-artifacts/deferred-work.md`, `sprint-status.yaml` -- close the writer-release follow-up and item 83 after the production check.

**Acceptance Criteria:**
- Given the merged branch, when CI runs, then the `snapshots` gate passes with the hold removed and without any change to the gate itself.
- Given the deploy, when the rollback gate runs, then it passes against the active slot, and the new slot lists `estate_currency` in `snapshot_writes_features`.
- Given production after the deploy, when I start a case in French, then the chooser shows "Automatique" with the euro; and when I pick EGP, save and reopen, then the amounts and the draft PDF are in EGP.
- Given the release note, when it is published, then it says that new cases no longer always start in SAR.

## Implementation Notes

## Spec Change Log

## Review Triage Log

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
