---
title: 'Refuse a Saved case name with a lone UTF-16 surrogate as invalid (400), not a 500'
type: 'bugfix'
created: '2026-11-29'
status: 'done'
baseline_revision: '57066ec30eb2cacc75403ab1a7cea810a5fdd8db'
review_loop_iteration: 0
followup_review_recommended: false
context: []
warnings: []
deferred:
  - summary: >-
      No test pins the order of the name refusal against the replay and stale-state 409 branches on Save as a new case.
    evidence: |-
      `_parse_name` runs at api/views.py after `_replay` and the resolve_stale check in `SavedCaseCreateView._create`; the new create test uses only the fresh setUp state. Pre-existing ordering: those branches write nothing, so no 500 is reachable, but moving the call would not fail any test.
    location: >-
      api/views.py SavedCaseCreateView._create
    severity: low
---

<intent-contract>

## Intent

**Problem:** A Saved case name containing an unpaired UTF-16 surrogate (JSON `"\ud800"`, which Python decodes to the lone code point U+D800) passes `_parse_name` in `api/views.py` (type, NUL and grapheme-length checks only) and fails at the PostgreSQL write with a 500, instead of the 400 `errors.name = invalid` every other bad name gets. Deferred-work entry from `spec-10-1b-resolve-a-save-conflict-with-two-choices.md`. All three routes that call `_parse_name` are affected: first Save (`SavedCasesView.post`), Save as a new case (`SavedCaseCreateView`) and Rename (`SavedCaseRenameView`).

**Approach:** In `_parse_name`, refuse any name containing a code point in Unicode category `Cs` (a lone surrogate) with the existing 400 body `{'detail': 'Invalid input.', 'errors': {'name': 'invalid'}}`, the same way `api/anonymous_case.py` `clean_name` already refuses `Cs` in heir names. A correctly paired surrogate escape in JSON (`"😀"`) is decoded by the JSON parser into one astral character and stays legal.

## Boundaries & Constraints

**Always:** Reuse the existing `invalid` code and 400 body shape; no new error code. The check runs before anything is written, so a refused request stores and changes nothing (no new row, no rename, no revision bump, no `SavedCaseCreateRequest`). Order of checks inside `_parse_name` stays: absent → None; non-str, NUL or lone surrogate → `invalid`; then strip and grapheme length → `too_long`.

**Never:** Do not change `clean_name`, the web client, `messages.ts`, `.po` files or any user-facing text. Do not add other new character restrictions (controls, bidi marks) to Saved case names — only `Cs`. Do not change the routes' other validation or ordering.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Lone high surrogate on first Save | raw JSON body `{"case_id": "<id>", "name": "a\ud800b"}` | 400, `errors == {'name': 'invalid'}`, no `SavedCase` row | Refused before any write |
| Lone low surrogate on Rename | raw JSON `{"name": "\udc00", "expected_revision": 1}` | 400, `errors == {'name': 'invalid'}`; row name and revision unchanged | Refused before lock/write |
| Lone surrogate on Save as a new case | otherwise valid create body with `"name": "\ud800"` | 400, `errors == {'name': 'invalid'}`; no new row, no `SavedCaseCreateRequest` | Refused before write |
| Paired surrogate escape | raw JSON `"name": "😀"` on first Save | 201, stored name is `'😀'` (U+1F600) | No error expected |

</intent-contract>

## Code Map

- `api/views.py:444-453` -- `_parse_name(data)`: the single fix point; shared by `SavedCasesView.post` (:402), `SavedCaseCreateView._create` (:606) and `SavedCaseRenameView.post` (:639). `unicodedata` may need importing here.
- `api/anonymous_case.py:145-160` -- `clean_name`: precedent; refuses `unicodedata.category(char) == 'Cs'` as `invalid` for heir names. Read-only.
- `api/tests.py:3557` `SavedCaseTests` -- `save_named` helper (:3597), `test_too_long_or_non_string_names_are_refused_and_store_nothing` (:3646), `rename` helper (:3676), `test_rename_refuses_bad_names_and_revisions_without_changing_the_row` (:3713). Add new tests in this class.
- `api/test_saved_case_upgrade.py:311` `SaveAsNewCaseCases` -- Save-as-new-case (create route) tests, mixed into `SaveAsNewCaseDefaultWriterTests` and `SaveAsNewCaseSchemaTwoTests`; reuse its existing valid-body helper for the create-route test.

## Tasks & Acceptance

**Execution:**
- `api/views.py` -- in `_parse_name`, treat a name containing any `Cs` code point as `invalid` alongside the non-str/NUL check -- the only shared gate before the DB write.
- `api/tests.py` -- in `SavedCaseTests`, add tests for the first-Save and Rename rows of the matrix plus the paired-escape row; send the bodies as raw JSON strings (`content_type='application/json'`, keeping the CSRF headers the helpers use) because DRF's test JSON renderer cannot UTF-8-encode a lone surrogate -- proves the HTTP surface, not just the helper.
- `api/test_saved_case_upgrade.py` -- in `SaveAsNewCaseCases`, add the create-route row of the matrix with a raw JSON body -- covers the third caller.

**Acceptance Criteria:**
- Given a signed-in owner with a complete working case, when any of the three Saved case name routes receives a JSON name containing a lone surrogate escape, then the response is 400 with `errors.name == 'invalid'` and the database is unchanged.
- Given the existing name tests, when the suite runs, then all existing too-long, non-string, NUL and rename-refusal tests still pass unchanged.

## Verification

**Commands:**
- `uv run python manage.py test api.tests.SavedCaseTests api.test_saved_case_upgrade --noinput --keepdb --parallel 2 --exclude-tag slow` -- expected: all pass, including the new lone-surrogate tests.
- `uv run python manage.py check` -- expected: no issues.

## Spec Change Log

## Review Triage Log

### 2026-11-29 — Review pass
- reviewers: codex, gemini, hermes and qwen agents are not available in this session, so per the routing fallback all five layers ran as one combined read-only sonnet subagent call.
- verdicts: 22 findings — high 0, medium 0, low 13, false 9, maybe-false 0
- findings:
  - `[low]` `[patch]` blind: `_parse_name` validates `value` but strips `data['name']` — fixed: now `value.strip()`.
  - `[low]` `[reject]` blind: the `Cs` scan runs over the whole string before the length limit — the body is already bounded by Django's upload size, and the NUL check and `grapheme_count` scan the same string; no new order of cost.
  - `[false]` `[reject]` blind: generic `invalid` code; `case_id` not guarded — `invalid` is the specified code, and `case_id` is only compared, never stored, so it cannot reach the failing write.
  - `[low]` `[reject]` blind: more boundary tests (lone low surrogate on Save, reversed pair, edges, surrogate in an over-long name) — the guard is per code point, so each is the same branch; extra tests add bulk for inputs no client sends.
  - `[low]` `[reject]` blind: paired escape tested on first Save only — all three routes share `_parse_name`; repeating it adds no coverage.
  - `[false]` `[reject]` blind: create test relies on `json.dumps` `ensure_ascii` — that is the stdlib default; a change would raise loudly in the test, not pass silently.
  - `[low]` `[reject]` blind: `post_raw` not reused by the create test — the files use different helper bases; cosmetic.
  - `[low]` `[reject]` blind: create test does not assert the original row is unchanged — the refusal returns before any write; no named harm.
  - `[false]` `[reject]` edge: create route's 409/replay may answer before the name refusal — those branches write nothing, so no 500 and no stored name; the bad outcome does not occur.
  - `[low]` `[reject]` edge: CPU cost of the scan — same as the blind finding above.
  - `[low]` `[reject]` edge: create test does not check the original row and session link — same as the blind finding above.
  - `[low]` `[reject]` edge: invalid-before-too_long order is unpinned — ordering is documented in the spec; no user-visible harm either way (both 400).
  - `[false]` `[reject]` edge: `case_id` carries a surrogate — compared, not stored.
  - `[false]` `[reject]` edge (claim): matrix row 3 holds only on the fresh path — the other paths store nothing either, so the claim "no new row, no request record" holds on all paths.
  - `[low]` `[defer]` verification-gap: name refusal vs replay/stale ordering on create is not pinned by a test — pre-existing ordering; recorded in frontmatter `deferred`.
  - `[low]` `[reject]` verification-gap: no prefix-plus-surrogate test on create/rename — same branch as the first-Save `a\ud800b` test.
  - `[low]` `[reject]` verification-gap: `Cs` logic duplicated from `clean_name` — the two validators already differ by design (heir names refuse more categories); sharing would add a public helper.
  - `[false]` `[reject]` verification-gap: raw JSON bodies exercise the parser — a positive note, no defect.
  - `[false]` `[reject]` intent: only one deferred item resolved — the backlog holds mostly decisions, native reviews and ops tasks; earlier `spec-deferred-*` runs resolve one actionable item per run.
  - `[low]` `[patch]` intent: `deferred-work.md` still lists the resolved entry — fixed: entry removed (completed items are removed per the file's rules).
  - `[false]` `[reject]` intent: web client surface not exercised — browsers' `JSON.stringify` sends a lone surrogate as the `\ud800` escape, the exact body the API tests send.
  - `[false]` `[reject]` intent: browser Save/Rename flows untested — same reason; the web already handles `errors.name = invalid`, unchanged.
  - cross-story-contract: no contract shape changed (no findings).

## Auto Run Result

Status: done

**Summary:** Intent "deferred items" resolved to one actionable entry of `deferred-work.md` (from spec 10.1b): a Saved case name with a lone UTF-16 surrogate returned 500 at the PostgreSQL write. `_parse_name` now refuses any `Cs` code point with the existing 400 `errors.name = invalid`, covering first Save, Save as a new case and Rename.

**Files changed:**
- `api/views.py` — `_parse_name` refuses lone surrogates; strips the validated value.
- `api/tests.py` — first-Save, paired-escape and Rename tests with raw JSON bodies.
- `api/test_saved_case_upgrade.py` — create-route test (runs under both writer versions).
- `_bmad-output/implementation-artifacts/deferred-work.md` — resolved entry removed.

**Review:** 22 findings; 2 low patches applied, 1 low deferred, 19 rejected (reasons in the triage log). Patched by verdict: high 0, medium 0, low 2. Follow-up review recommended: false.

**Verification:** `manage.py test api.tests.SavedCaseTests api.test_saved_case_upgrade --keepdb --parallel 2 --exclude-tag slow` on PostgreSQL 18: 80 tests OK (after patches too). `manage.py check`: no issues. With the fix reverted, the three lone-surrogate tests error with the original `UnicodeEncodeError` 500 on all three routes, so the tests prove the bug. The implementation subagent first ran tests on SQLite because Postgres was stopped; the parent started Postgres with `pg_ctl` (as `scripts/auto-dev.ps1` does) and re-ran on it.

**Residual risk:** Low. Other free-text fields stored by other routes were not audited for lone surrogates (heir names already refuse them in `clean_name`).
