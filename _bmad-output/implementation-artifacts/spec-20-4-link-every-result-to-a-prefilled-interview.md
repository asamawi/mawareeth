---
title: 'Story 20.4: Link every result to a prefilled Interview'
type: 'feature'
created: '2026-12-27'
status: 'done'
baseline_revision: '32c1fb405e2e8ead18d8cbc7a5ff2351bda6d899'
review_loop_iteration: 0
followup_review_recommended: false
context: ['{project-root}/_bmad-output/implementation-artifacts/epic-20-context.md', '{project-root}/AGENTS.md', '{project-root}/web/AGENTS.md']
warnings: ['oversized']
deferred:
  - summary: >-
      The privacy text still describes prefilled links as planned, although a name-free family is now kept for up to 7 days.
    evidence: |-
      Story 20.4 stores the family and Basis behind a hashed token by default. The text is legal text in 8 Locales and was excluded from this story. Also recorded in deferred-work.md.
    location: >-
      web/src/i18n/public-pages.ts
    severity: medium
  - summary: >-
      The five daily cleanup commands share one systemd deadline that is shorter than the sum of their own timeouts.
    evidence: |-
      deploy/monitor.sh gives each command up to 300 s inside, but the unit has TimeoutStartSec=420. The shared deadline is older than Story 20.4, which adds a fifth short command. If it is hit, the unit fails, retries and alerts.
    location: >-
      deploy/monitor.sh (cmd_clear_sessions, sessions_service_content)
    severity: low
---

<intent-contract>

## Intent

**Problem:** A person who got an answer from an assistant cannot open that family on Mawareeth: they must type it again to check the tree or download the draft PDF.

**Approach:** Store each calculated family, without names, behind a random single-use token and return a Case link. The link opens a confirm page; only its button redeems the token, through the Case command service, into a new guest Case that opens in the Interview.

## Boundaries & Constraints

**Always:**
- `include_case_link` is optional and true by default. When true, the body has `case_link`: `{url, expires_at}`, or null when there is no Case to open (the Country version is unavailable) or the token could not be stored. When false, the key is absent and nothing is written. Every other result, engine refusals included, gets a link.
- The stored payload is the schema 2 snapshot (family and Basis) with no name, and every person id the client sent is replaced: a client id can itself be a name.
- Token: 256 random bits; only its SHA-256 is stored. It expires 7 days after issue. The URL is `/{locale}/open/#<token>`: the fragment never reaches a server, log or Referer. The page sends it in POST bodies only.
- The page load may check the token, but never consumes it. One explicit POST redeems.
- Redeem is one database transaction, with or without a session cookie: lock and claim the token, write and save the new session Case, delete the payload, bump the revision. Any failure leaves the previous Case, its saved link and the token as they were.
- Any live Case that is not fully saved to My cases is replaced only after the visitor agrees, and only the Case they were asked about.
- The redeemed Case is computed in the stored Locale and keeps the currency of the answer.
- `prefill_opened` is counted once per link, when its confirm page is first shown or, failing that, when it is redeemed. No `case_started`: like opening a Saved case.
- No log line, error report, metric or URL holds a token, hash, name or family data. The public endpoint stays sessionless.
- The migration only adds a table.

**Never:** MCP (20.5), API keys (20.6), the API page (20.7), capacity gates and alert rules (20.8). No new event. No change to `engine/`, `contracts/` or snapshot versions. No change to existing translations or to the privacy text.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Default | any calculable request | body as before plus `case_link` | N/A |
| Opt-out | `include_case_link: false` | no key, no row | not a boolean: 400 `invalid_request` |
| Token store fails | insert raises | 200, `case_link: null` | warning with the error type only |
| Check | live token | 200 `{status: "ready", locale, expires_at}`; not consumed | unknown or malformed 404 `unknown`; expired 410 `expired`; used 410 `used` |
| Redeem | live token, no live Case | 200, new Case at revision 2, stored Locale | same three codes |
| Two redeems at once | same token, two visitors | exactly one Case | the other gets `used` |
| Unsaved Case | live Case, no `replace` | nothing changes | 409 `case_exists` with `case_id` and `revision` |
| Agreed | `replace: true` with that id and revision | Case replaced | another id or revision: 409 again |
| Unreadable stored Case | session Case of an unsupported version | asked, `case_id` and `revision` null | N/A |
| Saved Case | live Case linked and in step with My cases | replaced without asking | N/A |
| Lock busy | token or session row locked | nothing changes | existing 503 `busy` |
| Preset gone or family now refused | redeemed later | Case opens; the Interview shows the reason, no numbers | N/A |

</intent-contract>

## Code Map

- `public_api/calculate.py` -- `calculate(request, admit)` builds `case` in `_case` (amounts and effective currency resolved, `country` pin exact). Only caller: `CalculateView.post`. The `preset_unavailable` return has no case.
- `public_api/request.py` -- `parse_request`, `CalculationRequest`. Case shape: `heirs`, `deaths[{heir_id, order, gender, heirs}]`, `died_before`, `edges[{kind, from, to}]` (`root` is the Deceased), `answers[{question, person, value}]`, `offsets[{kind, person, amount}]`; a repeated person is a row `id="<pid>~<order>"`, `same_as=<pid>`.
- `public_api/apps.py` -- says "no models"; the app has no `migrations/`.
- `api/snapshots.py` -- `encode_v2(case)`, `decode(2, snapshot, id, started_at, frozen=)`: `frozen=True` keeps the stored code of an implicit currency. Read-only.
- `api/anonymous_case.py` -- `load_snapshot`, `export_snapshot`, `get`, `get_saved_link`, `_saved_state` (`saved.revision` against `revision`), `SESSION_KEY`, `SAVED_LINK_KEY`. `calc/adapters.py` `session_currency(case, locale)`.
- `api/case_commands.py` -- the only module that bumps a revision; `execute` needs a live Case, so redeem is a sibling. `api/views.py` `OpenSavedCaseView` is the nearest precedent; `CsrfProtectedWrites`, `CaseWriteThrottle`, `_with_snapshot`; `ApiView.handle_exception` maps SnapshotError to 422.
- `mawareeth/middleware.py` -- `CaseWriteLockMiddleware` wraps writes under `/api/v1/case/` in one transaction, but only with a session cookie; so redeem opens its own `atomic`, sets the same local `lock_timeout` and calls `request.session.save()` inside. `is_lock_timeout`, `busy_response`. `FOUNDATION_ROUTES` gives a redacted outcome log line per route name.
- `api/invites.py`, `api/sharing.py` -- token and fragment-link precedent.
- `metrics/events.py`, `metrics/DICTIONARY.md` (rows, SM-6, Prefill section), `metrics/tests.py` (`WIRED`, `PLANNED`).
- `deploy/monitor.sh` `cmd_clear_sessions` -- daily; a failed command fails the unit, which already alerts. `deploy/tests/test_monitor.sh:1833,1868`. `deploy/README.md` runbook step 9, retention table and commands, and line 1430.
- `api/management/commands/restore_check.py`, `api/test_release_restore_checks.py:137`.
- `public_api/openapi.py`, `openapi.json` (generated), `public_api/tests/base.py` (forbids queries; admission is patched there).
- `web/src/app/[locale]/invite/`, `shared/` -- fragment to sessionStorage, then POST. `web/src/api/case.ts` `write`, `parseCase`. `web/src/interview/open-handoff.ts` `writeOpenHandoff` lets the Interview open the Case directly. `web/src/app/robots.ts`, `web/src/seo/seo.test.ts:66`. `web/e2e/api.ts` route mocks. `messages.interview.expiredTitle`, `startOverNo`, `cases.newCase`, `shared.throttled`, `shared.retry` are reusable.

## Tasks & Acceptance

**Execution:**
- [x] `public_api/models.py`, `public_api/migrations/0001_initial.py`, `public_api/apps.py` -- `PrefillToken`: unique `token_hash`, nullable JSON `family_and_basis`, `locale`, `created_at`, indexed `expires_at`, nullable `opened_at` and `redeemed_at`.
- [x] `public_api/prefill.py` -- issue, check, claim and purge; new person ids in family order; no Django admin.
- [x] `public_api/request.py`, `calculate.py`, `views.py` -- the option and `case_link`, written after the calculation through a callable argument, so MCP can share it.
- [x] `api/case_commands.py` -- `redeem` with a typed "case exists" outcome; `api/views.py`, `api/urls.py`, `mawareeth/middleware.py` -- `POST case/prefill/` (check) and `POST case/prefill/redeem/`.
- [x] `public_api/openapi.py`, `openapi.json` -- the option and `case_link`; regenerate.
- [x] `metrics/events.py`, `DICTIONARY.md`, `metrics/tests.py` -- `prefill_opened` wired, Story 20.4; once per link; redemption has no event of its own.
- [x] `public_api/management/commands/purge_prefill_tokens.py`, `deploy/monitor.sh`, `deploy/tests/test_monitor.sh` -- delete rows at or past `expires_at` daily; a database failure exits non-zero.
- [x] `restore_check.py`, its tests, `deploy/README.md` -- a `prefill tokens=N expired=N` line, expired above 0 is a failure; the runbook purges first, then checks; retention row and command.
- [x] `public_api/tests/` (new `test_prefill.py`), `api/` tests -- every API row of the matrix on PostgreSQL, with real concurrency and a cookie-less visitor; fraction, amount and refusal parity between the answer and the preview of the redeemed Case for a School, compare, a Country, later deaths, links and offsets.
- [x] `web/src/api/prefill.ts`, `web/src/app/[locale]/open/`, `web/src/i18n/messages.ts` (new `prefill` group, 8 Locales), `paths.ts`, `robots.ts` -- confirm page, replace question with the safe choice focused, Expired state with the 7-day lifetime and one new-Case action; unit tests.
- [x] `web/e2e/api.ts`, `web/e2e/prefill.spec.ts` -- the journey in en and ar, with axe.
- [x] `_bmad-output/implementation-artifacts/deferred-work.md` -- native review of `prefill.*`; the privacy page still lists prefilled links as planned.

**Acceptance Criteria:**
- Given a request whose names and person ids are recognisable, when it is answered, then none of them is in the URL, the logs or the token row.
- Given the page is only loaded, when it is loaded again or by another visitor, then the token still redeems.
- Given an unusable token, when the page shows it, then the Expired state has one action and no family data.
- Given a live Case, when the visitor declines, then the Case and the token are unchanged and the link still works.
- Given a redeemed link, when the Interview opens, then it opens the new Case directly in the stored Locale, with its tree, preview, disclaimer, agreement fact and draft PDF.
- Given tokens past expiry, when the purge runs, then only they are deleted.

## Spec Change Log

## Review Triage Log

### 2026-12-27 — Review pass

Reviewer: one combined read-only codex call (deep tier) ran all five layers. The patches were applied by the parent, as the implementation subagent could only have been resumed in the background.

- verdicts: 155 findings — high 0, medium 43, low 101, false 11, maybe-false 0
- findings:
  - `[medium]` `[patch]` blind-hunter: the saved copy counted as in step although another device had saved over it — confirmed: only existence was checked; `_fully_saved` now also compares the row revision with the base revision, tested with a changed, a transferred and a deleted row
  - `[low]` `[reject]` blind-hunter: consent for one unreadable Case is accepted for another — true, but it needs a second unreadable Case between the question and the answer; binding it needs a new fingerprint field, and the intent fixes both values as null
  - `[low]` `[patch]` blind-hunter: revision `true` or `2.0` passes the equality check — confirmed; the type must match too, tested with `2.0`
  - `[medium]` `[patch]` blind-hunter: the final read and the response were built after the commit, so a failure there lost the token and the old Case — confirmed; `redeem` now builds the answer inside the transaction, tested with a failing response builder
  - `[low]` `[reject]` blind-hunter: SessionMiddleware saves the session a second time after the commit — true, but it needs the database to fail in the milliseconds after a successful commit; avoiding it means changing shared session handling
  - `[low]` `[patch]` blind-hunter: with the schema 1 writer a family with links got a link that could never be opened — confirmed for the default settings; production runs the schema 2 writer; `issue` now calls `ensure_writable`, so the link is null, tested
  - `[low]` `[patch]` blind-hunter: check read the token without a lock and could answer ready for a token just used or purged — confirmed; check and redeem now share the locked `claim`
  - `[low]` `[reject]` blind-hunter: `expires_at` drops the fraction of a second — true; the shown time is under one second early, which is the safe side
  - `[low]` `[reject]` blind-hunter: storing the token is outside the calculation budget and has no lock timeout of its own — true; one insert of a new row waits on nothing in ordinary use, and dropping a finished answer would be worse
  - `[false]` `[reject]` blind-hunter: building the URL can raise outside the handler — it raises only for a disallowed host, which CommonMiddleware refuses before the view
  - `[low]` `[reject]` blind-hunter: the broad handler can hide a programming error as a null link — the intent asks for a result whatever the store does; each case logs a warning with the error type, and the parity tests would show it
  - `[low]` `[reject]` blind-hunter: a visit without a fragment offers the last unopened link of the tab — true; that is how a reload keeps the link, the token is the visitor's own, and nothing opens without the button
  - `[medium]` `[patch]` blind-hunter: the same link pasted again left the page on the loading text — confirmed; each read of a link now starts a new check, tested
  - `[low]` `[patch]` blind-hunter: an earlier request in the tab could act on a newer link — confirmed; a new fragment aborts it and frees the buttons, tested
  - `[low]` `[patch]` blind-hunter: a second conflict did not focus the safe choice again — confirmed; the focus now follows every new question, tested
  - `[low]` `[reject]` blind-hunter: without session storage the Interview asks to resume the Case just opened — true; one extra press and the right Case, and the same as opening from My cases
  - `[low]` `[reject]` blind-hunter: a lost answer after a successful open shows Expired on retry — true, but the button there leads to the Interview, which offers exactly the Case that was opened
  - `[low]` `[reject]` blind-hunter: New case on the expired page fails when the stored Case is unreadable — true; needs a stored Case newer than the running version
  - `[low]` `[reject]` blind-hunter: the page does not use `expires_at` after the check — true; pressing the button then shows the Expired state, which is the correct answer
  - `[low]` `[reject]` blind-hunter: a malformed conflict reads as an unreadable Case — the server always sends both fields, and it checks the identity again before it replaces anything
  - `[low]` `[reject]` blind-hunter: the count is taken at the check, not when the page is drawn — true and as the intent defines it; the server cannot see the drawing
  - `[low]` `[reject]` blind-hunter: a failed count is never repeated for that link — true for every event here: counts are best effort and never change an answer
  - `[low]` `[defer]` blind-hunter: five cleanup commands share one service deadline of 420 s — real and older than this story, which adds one short DELETE; the unit fails and alerts if it is hit
  - `[low]` `[reject]` blind-hunter: the purge has no batch limit — one DELETE by indexed time of at most a day of small rows; no realistic volume nears 300 s
  - `[low]` `[reject]` blind-hunter: a restore can bring back a link that was used after the backup — true; it needs a restore within 7 days, and only the holder of the token could open that name-free family again; listed as a residual risk
  - `[low]` `[reject]` blind-hunter: the restore check does not decode the stored payloads — true; a broken payload means one link that does not open, for at most 7 days
  - `[medium]` `[patch]` blind-hunter: the privacy test read the row after its payload was deleted — confirmed; it now reads the stored row before the link is opened, and checks the new ids
  - `[medium]` `[patch]` blind-hunter: the rollback tests had no saved link and no failing final save — confirmed; four failure points now run on a Case with a saved link
  - `[medium]` `[patch]` blind-hunter: parity ignored who gets each share — confirmed; the answer is now compared person by person, with bequest, evidence and notices
  - `[medium]` `[patch]` blind-hunter: the browser journey ended before the family, shares, notice and PDF — confirmed; it now checks the tree, fractions, disclaimer, agreement and the PDF download, on stubbed answers
  - `[medium]` `[patch]` blind-hunter: no real link was validated against the published document — confirmed; six kinds of result are validated with a link, without one and with a failed store
  - `[medium]` `[defer]` blind-hunter: the privacy text still calls prefilled links planned — real: the text is older than this story and is legal text in 8 Locales; recorded in deferred-work.md and in the deferred list, to be changed before the release
  - `[medium]` `[patch]` edge-case-hunter: the saved copy counted as in step although another device had saved over it — confirmed: only existence was checked; `_fully_saved` now also compares the row revision with the base revision, tested with a changed, a transferred and a deleted row
  - `[low]` `[reject]` edge-case-hunter: the Saved case can change between the check and the replacement — a window of milliseconds between two devices of one person; a lock on a second table for it is not worth it
  - `[low]` `[reject]` edge-case-hunter: consent for one unreadable Case is accepted for another — true, but it needs a second unreadable Case between the question and the answer; binding it needs a new fingerprint field, and the intent fixes both values as null
  - `[low]` `[reject]` edge-case-hunter: `replace: true` without identity fields replaces an unreadable Case — true, but only our page calls this and it always sends both; `POST /api/v1/case/` has the same rule
  - `[low]` `[patch]` edge-case-hunter: revision `true` or `2.0` passes the equality check — confirmed; the type must match too, tested with `2.0`
  - `[low]` `[reject]` edge-case-hunter: a malformed stored payload reads as a temporary fault — the server writes and validates every payload; needs a damaged database row
  - `[low]` `[patch]` edge-case-hunter: with the schema 1 writer a family with links got a link that could never be opened — confirmed for the default settings; production runs the schema 2 writer; `issue` now calls `ensure_writable`, so the link is null, tested
  - `[medium]` `[patch]` edge-case-hunter: the final read and the response were built after the commit, so a failure there lost the token and the old Case — confirmed; `redeem` now builds the answer inside the transaction, tested with a failing response builder
  - `[medium]` `[patch]` edge-case-hunter: the final read and the response were built after the commit, so a failure there lost the token and the old Case — confirmed; `redeem` now builds the answer inside the transaction, tested with a failing response builder
  - `[low]` `[reject]` edge-case-hunter: SessionMiddleware saves the session a second time after the commit — true, but it needs the database to fail in the milliseconds after a successful commit; avoiding it means changing shared session handling
  - `[low]` `[patch]` edge-case-hunter: check read the token without a lock and could answer ready for a token just used or purged — confirmed; check and redeem now share the locked `claim`
  - `[low]` `[patch]` edge-case-hunter: check read the token without a lock and could answer ready for a token just used or purged — confirmed; check and redeem now share the locked `claim`
  - `[low]` `[reject]` edge-case-hunter: `expires_at` drops the fraction of a second — true; the shown time is under one second early, which is the safe side
  - `[low]` `[reject]` edge-case-hunter: storing the token is outside the calculation budget and has no lock timeout of its own — true; one insert of a new row waits on nothing in ordinary use, and dropping a finished answer would be worse
  - `[low]` `[reject]` edge-case-hunter: storing the token is outside the calculation budget and has no lock timeout of its own — true; one insert of a new row waits on nothing in ordinary use, and dropping a finished answer would be worse
  - `[false]` `[reject]` edge-case-hunter: building the URL can raise outside the handler — it raises only for a disallowed host, which CommonMiddleware refuses before the view
  - `[low]` `[reject]` edge-case-hunter: a failed count is never repeated for that link — true for every event here: counts are best effort and never change an answer
  - `[low]` `[reject]` edge-case-hunter: a visit without a fragment offers the last unopened link of the tab — true; that is how a reload keeps the link, the token is the visitor's own, and nothing opens without the button
  - `[low]` `[reject]` edge-case-hunter: a storage failure can leave an older token for a reload — needs a browser that lets the first write through and refuses the second; the link itself still works
  - `[medium]` `[patch]` edge-case-hunter: the same link pasted again left the page on the loading text — confirmed; each read of a link now starts a new check, tested
  - `[low]` `[patch]` edge-case-hunter: an earlier request in the tab could act on a newer link — confirmed; a new fragment aborts it and frees the buttons, tested
  - `[low]` `[patch]` edge-case-hunter: an earlier request in the tab could act on a newer link — confirmed; a new fragment aborts it and frees the buttons, tested
  - `[low]` `[patch]` edge-case-hunter: a second conflict did not focus the safe choice again — confirmed; the focus now follows every new question, tested
  - `[low]` `[reject]` edge-case-hunter: a lost answer after a successful open shows Expired on retry — true, but the button there leads to the Interview, which offers exactly the Case that was opened
  - `[low]` `[reject]` edge-case-hunter: New case on the expired page fails when the stored Case is unreadable — true; needs a stored Case newer than the running version
  - `[low]` `[reject]` edge-case-hunter: the page does not use `expires_at` after the check — true; pressing the button then shows the Expired state, which is the correct answer
  - `[low]` `[reject]` edge-case-hunter: a malformed conflict reads as an unreadable Case — the server always sends both fields, and it checks the identity again before it replaces anything
  - `[low]` `[defer]` edge-case-hunter: five cleanup commands share one service deadline of 420 s — real and older than this story, which adds one short DELETE; the unit fails and alerts if it is hit
  - `[low]` `[reject]` edge-case-hunter: the purge has no batch limit — one DELETE by indexed time of at most a day of small rows; no realistic volume nears 300 s
  - `[low]` `[reject]` edge-case-hunter: a restore can bring back a link that was used after the backup — true; it needs a restore within 7 days, and only the holder of the token could open that name-free family again; listed as a residual risk
  - `[low]` `[reject]` edge-case-hunter: the restore check does not decode the stored payloads — true; a broken payload means one link that does not open, for at most 7 days
  - `[false]` `[reject]` edge-case-hunter: two-argument callers of `calculate` break — a search finds one caller, and it was updated
  - `[false]` `[reject]` edge-case-hunter: a client id such as `p1` can appear in storage — it is the new number, not the submitted value; numbering ignores what was sent
  - `[medium]` `[patch]` edge-case-hunter: the final read and the response were built after the commit, so a failure there lost the token and the old Case — confirmed; `redeem` now builds the answer inside the transaction, tested with a failing response builder
  - `[low]` `[reject]` edge-case-hunter: without session storage the Interview asks to resume the Case just opened — true; one extra press and the right Case, and the same as opening from My cases
  - `[low]` `[patch]` edge-case-hunter: a second conflict did not focus the safe choice again — confirmed; the focus now follows every new question, tested
  - `[low]` `[reject]` edge-case-hunter: the count is taken at the check, not when the page is drawn — true and as the intent defines it; the server cannot see the drawing
  - `[medium]` `[patch]` edge-case-hunter: the privacy test read the row after its payload was deleted — confirmed; it now reads the stored row before the link is opened, and checks the new ids
  - `[medium]` `[patch]` edge-case-hunter: parity ignored who gets each share — confirmed; the answer is now compared person by person, with bequest, evidence and notices
  - `[medium]` `[patch]` edge-case-hunter: the browser journey ended before the family, shares, notice and PDF — confirmed; it now checks the tree, fractions, disclaimer, agreement and the PDF download, on stubbed answers
  - `[medium]` `[patch]` verification-gap: the privacy test read the row after its payload was deleted — confirmed; it now reads the stored row before the link is opened, and checks the new ids
  - `[medium]` `[patch]` verification-gap: no real link was validated against the published document — confirmed; six kinds of result are validated with a link, without one and with a failed store
  - `[low]` `[patch]` verification-gap: opting out was tested for one kind of result only — confirmed; now tested for all six kinds, with explicit true as well
  - `[low]` `[reject]` verification-gap: no budget test covers storing the token — true; there is deliberately no deadline after a finished answer
  - `[medium]` `[patch]` verification-gap: the rollback tests had no saved link and no failing final save — confirmed; four failure points now run on a Case with a saved link
  - `[medium]` `[patch]` verification-gap: the saved copy counted as in step although another device had saved over it — confirmed: only existence was checked; `_fully_saved` now also compares the row revision with the base revision, tested with a changed, a transferred and a deleted row
  - `[low]` `[reject]` verification-gap: consent for one unreadable Case is accepted for another — true, but it needs a second unreadable Case between the question and the answer; binding it needs a new fingerprint field, and the intent fixes both values as null
  - `[medium]` `[patch]` verification-gap: parity ignored who gets each share — confirmed; the answer is now compared person by person, with bequest, evidence and notices
  - `[low]` `[patch]` verification-gap: the missing-version test accepted any failure — confirmed; it now asserts the status, the reason, the pin and no result
  - `[medium]` `[patch]` verification-gap: the browser journey ended before the family, shares, notice and PDF — confirmed; it now checks the tree, fractions, disclaimer, agreement and the PDF download, on stubbed answers
  - `[low]` `[patch]` verification-gap: a Locale other than that of the page was not tested — confirmed; a browser test covers both directions; a browser without storage stays untested
  - `[medium]` `[patch]` verification-gap: reload, a repeated link and a second link were not tested — confirmed; component tests added, and they cover the stuck page fixed above
  - `[low]` `[patch]` verification-gap: failures of the open request were not tested in the page — confirmed; a table of 404, 410, 429, 503 and 403 answers now runs through the page
  - `[low]` `[patch]` verification-gap: the Locale and country of the count and two checks at once were not tested — confirmed; tested with two simultaneous checks
  - `[low]` `[patch]` verification-gap: no test noticed the two foundation routes — confirmed; the privacy test now asserts both log records
  - `[low]` `[defer]` verification-gap: five cleanup commands share one service deadline of 420 s — real and older than this story, which adds one short DELETE; the unit fails and alerts if it is hit
  - `[low]` `[patch]` verification-gap: with the schema 1 writer a family with links got a link that could never be opened — confirmed for the default settings; production runs the schema 2 writer; `issue` now calls `ensure_writable`, so the link is null, tested
  - `[low]` `[patch]` verification-gap: the third query was not identified — confirmed; it must be the insert into the token table, and opting out makes two
  - `[medium]` `[patch]` verification-gap other: the same link pasted again left the page on the loading text — confirmed; each read of a link now starts a new check, tested
  - `[low]` `[patch]` verification-gap other: an earlier request in the tab could act on a newer link — confirmed; a new fragment aborts it and frees the buttons, tested
  - `[medium]` `[patch]` verification-gap other: the saved copy counted as in step although another device had saved over it — confirmed: only existence was checked; `_fully_saved` now also compares the row revision with the base revision, tested with a changed, a transferred and a deleted row
  - `[low]` `[reject]` verification-gap other: consent for one unreadable Case is accepted for another — true, but it needs a second unreadable Case between the question and the answer; binding it needs a new fingerprint field, and the intent fixes both values as null
  - `[medium]` `[patch]` verification-gap other: the final read and the response were built after the commit, so a failure there lost the token and the old Case — confirmed; `redeem` now builds the answer inside the transaction, tested with a failing response builder
  - `[low]` `[reject]` verification-gap other: storing the token is outside the calculation budget and has no lock timeout of its own — true; one insert of a new row waits on nothing in ordinary use, and dropping a finished answer would be worse
  - `[low]` `[reject]` verification-gap other: a failed count is never repeated for that link — true for every event here: counts are best effort and never change an answer
  - `[low]` `[reject]` verification-gap other: a restore can bring back a link that was used after the backup — true; it needs a restore within 7 days, and only the holder of the token could open that name-free family again; listed as a residual risk
  - `[false]` `[reject]` intent-alignment: some results carry a null link — the intent names exactly these cases
  - `[low]` `[patch]` intent-alignment: with the schema 1 writer a family with links got a link that could never be opened — confirmed for the default settings; production runs the schema 2 writer; `issue` now calls `ensure_writable`, so the link is null, tested
  - `[false]` `[reject]` intent-alignment: no MCP result carries a link — the intent leaves MCP to Story 20.5
  - `[medium]` `[patch]` intent-alignment: the privacy test read the row after its payload was deleted — confirmed; it now reads the stored row before the link is opened, and checks the new ids
  - `[medium]` `[patch]` intent-alignment: reload, a repeated link and a second link were not tested — confirmed; component tests added, and they cover the stuck page fixed above
  - `[medium]` `[patch]` intent-alignment: the final read and the response were built after the commit, so a failure there lost the token and the old Case — confirmed; `redeem` now builds the answer inside the transaction, tested with a failing response builder
  - `[false]` `[reject]` intent-alignment: two simultaneous opens can also give busy — the intent has that row; the busy answer changes nothing and can be retried
  - `[medium]` `[patch]` intent-alignment: the saved copy counted as in step although another device had saved over it — confirmed: only existence was checked; `_fully_saved` now also compares the row revision with the base revision, tested with a changed, a transferred and a deleted row
  - `[false]` `[reject]` intent-alignment: declining follows a check that already marked the link opened — marking is not consuming; declining sends nothing and the link still works
  - `[low]` `[patch]` intent-alignment: the missing-version test accepted any failure — confirmed; it now asserts the status, the reason, the pin and no result
  - `[medium]` `[patch]` intent-alignment: the browser journey ended before the family, shares, notice and PDF — confirmed; it now checks the tree, fractions, disclaimer, agreement and the PDF download, on stubbed answers
  - `[medium]` `[patch]` intent-alignment: the browser journey ended before the family, shares, notice and PDF — confirmed; it now checks the tree, fractions, disclaimer, agreement and the PDF download, on stubbed answers
  - `[medium]` `[patch]` intent-alignment: the browser journey ended before the family, shares, notice and PDF — confirmed; it now checks the tree, fractions, disclaimer, agreement and the PDF download, on stubbed answers
  - `[medium]` `[patch]` intent-alignment: the browser journey ended before the family, shares, notice and PDF — confirmed; it now checks the tree, fractions, disclaimer, agreement and the PDF download, on stubbed answers
  - `[low]` `[reject]` intent-alignment: the count is taken at the check, not when the page is drawn — true and as the intent defines it; the server cannot see the drawing
  - `[low]` `[reject]` intent-alignment: an expired family stays up to a day until the purge — true; it cannot be opened in that time, and the purge is daily by design
  - `[low]` `[reject]` intent-alignment: no test delivers a real operator alert — the unit failure path is existing and tested; Story 20.8 tests the alert
  - `[low]` `[reject]` cross-story-contract: the page does not use `expires_at` after the check — true; pressing the button then shows the Expired state, which is the correct answer
  - `[low]` `[reject]` cross-story-contract: a malformed conflict reads as an unreadable Case — the server always sends both fields, and it checks the identity again before it replaces anything
  - `[low]` `[reject]` cross-story-contract: `replace: true` without identity fields replaces an unreadable Case — true, but only our page calls this and it always sends both; `POST /api/v1/case/` has the same rule
  - `[low]` `[patch]` cross-story-contract: revision `true` or `2.0` passes the equality check — confirmed; the type must match too, tested with `2.0`
  - `[low]` `[reject]` cross-story-contract: a permanent snapshot refusal shows the retry text — true, but `ensure_writable` now stops such links at issue; only a later switch back to the schema 1 writer reaches it
  - `[low]` `[reject]` cross-story-contract: the page ignores `Retry-After` on busy — true; the text asks to try again, and one second has passed by then
  - `[low]` `[patch]` cross-story-contract: opting out was tested for one kind of result only — confirmed; now tested for all six kinds, with explicit true as well
  - `[medium]` `[patch]` cross-story-contract: no real link was validated against the published document — confirmed; six kinds of result are validated with a link, without one and with a failed store
  - `[medium]` `[patch]` cross-story-contract: no real link was validated against the published document — confirmed; six kinds of result are validated with a link, without one and with a failed store
  - `[medium]` `[patch]` cross-story-contract: no real link was validated against the published document — confirmed; six kinds of result are validated with a link, without one and with a failed store
  - `[low]` `[patch]` cross-story-contract: opting out was tested for one kind of result only — confirmed; now tested for all six kinds, with explicit true as well
  - `[medium]` `[patch]` cross-story-contract: no real link was validated against the published document — confirmed; six kinds of result are validated with a link, without one and with a failed store
  - `[medium]` `[patch]` cross-story-contract: no real link was validated against the published document — confirmed; six kinds of result are validated with a link, without one and with a failed store
  - `[low]` `[patch]` cross-story-contract: opting out was tested for one kind of result only — confirmed; now tested for all six kinds, with explicit true as well
  - `[medium]` `[patch]` cross-story-contract: no real link was validated against the published document — confirmed; six kinds of result are validated with a link, without one and with a failed store
  - `[medium]` `[patch]` cross-story-contract: no real link was validated against the published document — confirmed; six kinds of result are validated with a link, without one and with a failed store
  - `[low]` `[patch]` cross-story-contract: opting out was tested for one kind of result only — confirmed; now tested for all six kinds, with explicit true as well
  - `[medium]` `[patch]` cross-story-contract: no real link was validated against the published document — confirmed; six kinds of result are validated with a link, without one and with a failed store
  - `[low]` `[patch]` cross-story-contract: this failure was not sent through the page — both requests share one classifier; the new table of failures runs it through the open request
  - `[low]` `[patch]` cross-story-contract: this failure was not sent through the page — both requests share one classifier; the new table of failures runs it through the open request
  - `[low]` `[patch]` cross-story-contract: this failure was not sent through the page — both requests share one classifier; the new table of failures runs it through the open request
  - `[low]` `[patch]` cross-story-contract: this failure was not sent through the page — both requests share one classifier; the new table of failures runs it through the open request
  - `[low]` `[patch]` cross-story-contract: this failure was not sent through the page — both requests share one classifier; the new table of failures runs it through the open request
  - `[false]` `[reject]` cross-story-contract: no browser test sends this full body — the body is the one of `GET /api/v1/case/`, made by the same function and read by the same `parseCase`, which has tests for these fields; the redeemed Case is compared with the answer on the server
  - `[low]` `[patch]` cross-story-contract: no browser test opened a comparison link — confirmed; the journey now opens a comparison Case
  - `[false]` `[reject]` cross-story-contract: no browser test sends this full body — the body is the one of `GET /api/v1/case/`, made by the same function and read by the same `parseCase`, which has tests for these fields; the redeemed Case is compared with the answer on the server
  - `[false]` `[reject]` cross-story-contract: no browser test sends this full body — the body is the one of `GET /api/v1/case/`, made by the same function and read by the same `parseCase`, which has tests for these fields; the redeemed Case is compared with the answer on the server
  - `[low]` `[patch]` cross-story-contract: a Locale other than that of the page was not tested — confirmed; a browser test covers both directions; a browser without storage stays untested
  - `[low]` `[patch]` cross-story-contract: the null pair was not tested end to end — confirmed; both sides now send explicit nulls
  - `[low]` `[patch]` cross-story-contract: a second conflict did not focus the safe choice again — confirmed; the focus now follows every new question, tested
  - `[low]` `[patch]` cross-story-contract: failures of the open request were not tested in the page — confirmed; a table of 404, 410, 429, 503 and 403 answers now runs through the page
  - `[low]` `[patch]` cross-story-contract: failures of the open request were not tested in the page — confirmed; a table of 404, 410, 429, 503 and 403 answers now runs through the page
  - `[low]` `[patch]` cross-story-contract: failures of the open request were not tested in the page — confirmed; a table of 404, 410, 429, 503 and 403 answers now runs through the page
  - `[low]` `[patch]` cross-story-contract: failures of the open request were not tested in the page — confirmed; a table of 404, 410, 429, 503 and 403 answers now runs through the page
  - `[low]` `[patch]` cross-story-contract: failures of the open request were not tested in the page — confirmed; a table of 404, 410, 429, 503 and 403 answers now runs through the page
  - `[low]` `[patch]` cross-story-contract: failures of the open request were not tested in the page — confirmed; a table of 404, 410, 429, 503 and 403 answers now runs through the page
  - `[low]` `[reject]` cross-story-contract: a permanent snapshot refusal shows the retry text — true, but `ensure_writable` now stops such links at issue; only a later switch back to the schema 1 writer reaches it
  - `[low]` `[reject]` cross-story-contract: a malformed stored payload reads as a temporary fault — the server writes and validates every payload; needs a damaged database row
  - `[low]` `[patch]` cross-story-contract: failures of the open request were not tested in the page — confirmed; a table of 404, 410, 429, 503 and 403 answers now runs through the page
  - `[low]` `[reject]` cross-story-contract: framework errors read as a temporary fault — only a broken client or proxy sends them; retry text is a fair answer

### 2026-12-27 — Review pass (follow-up)

Reviewer: one combined read-only codex call (deep tier) ran all five layers on `32c1fb40..b690803f`, judged at `3d637e7f`. The last row was found by the parent in the live journey. The parent applied the patches; no implementation subagent was left to continue.

- verdicts: 129 findings — high 0, medium 13, low 106, false 10, maybe-false 0
- findings:
  - `[low]` `[reject]` blind-hunter: a failed second session save can spend the only link of a visitor without a cookie — carried: SessionMiddleware saves a second time after the commit; it needs the database to fail in the milliseconds after a successful commit
  - `[low]` `[reject]` blind-hunter: with a cookie, an error returned after the first save still commits — true that a returned error does not roll back the outer transaction, but the second save writes a row this request already holds locked, and a lost connection also fails the outer commit, which undoes everything; a fix changes shared session handling
  - `[false]` `[reject]` blind-hunter: the response is rendered after the commit — the body holds only plain JSON values, built from a Case that was just read from a JSON session; building it, the part that can fail, is inside the transaction
  - `[low]` `[reject]` blind-hunter: a redemption whose response is lost cannot be recovered — carried: a lost answer after a successful open shows Expired on retry; its button leads to the Interview, which offers the Case that was opened
  - `[low]` `[reject]` blind-hunter: consent for an unreadable Case is not bound to that Case — carried: consent for one unreadable Case is accepted for another; the intent fixes both values as null
  - `[low]` `[reject]` blind-hunter: an unreadable Case is replaced without its identity fields — carried: only our page calls this and it always sends both fields
  - `[low]` `[reject]` blind-hunter: the fully-saved check races another device — carried: a window of milliseconds between two devices of one person
  - `[low]` `[reject]` blind-hunter: a failed count is never repeated — carried: counts are best effort and never change an answer
  - `[low]` `[reject]` blind-hunter: the count is taken before the page is shown — carried: the count is taken at the check, as the intent defines it
  - `[low]` `[reject]` blind-hunter: the count after the commit has no time limit — true, and the same for every event of the website: one upsert of one row, held for milliseconds; the token and the Case are already safe
  - `[low]` `[reject]` blind-hunter: the check answers ready for a payload that cannot be opened — needs a damaged row, or a switch back to the schema 1 writer within 7 days; `ensure_writable` stops such links at issue
  - `[low]` `[reject]` blind-hunter: a restore can bring back a used link — carried: needs a restore within 7 days, and only the holder of the token can open that name-free family
  - `[low]` `[reject]` blind-hunter: the restore check accepts an unusable payload — carried: a broken payload means one link that does not open, for at most 7 days
  - `[low]` `[reject]` blind-hunter: a visit without a fragment offers the earlier link of the tab — carried: that is how a reload keeps the link, and nothing opens without the button
  - `[low]` `[reject]` blind-hunter: a second link pasted during a redemption does not undo the first — true, but needs a second link pasted in the moment the first is opening; the visitor had pressed the button for the first, and any Case it would replace is asked about
  - `[low]` `[reject]` blind-hunter: the direct opening is lost without browser storage — carried: without session storage the Interview asks to resume the Case just opened; one extra press
  - `[low]` `[reject]` blind-hunter: the only action of the expired page fails on an unreadable Case — carried: needs a stored Case newer than the running version
  - `[low]` `[reject]` blind-hunter: the shown expiry drops the fraction of a second — carried: the shown time is under one second early, which is the safe side
  - `[low]` `[reject]` blind-hunter: a failed billing write leaves a stored family — already rejected in Story 20.6, which added billing: a name-free row behind a token nobody holds, removed after 7 days
  - `[low]` `[reject]` blind-hunter: the confirm text promises shares and a PDF for results that have none — true for a refused or undecided result, but the Interview then shows the reason or asks for a School at once; other text needs a result state in the check and 8 reviewed translations
  - `[medium]` `[defer]` blind-hunter: the privacy text still calls prefilled links planned — carried: already in the deferred list; the text is a separate task that follows this review
  - `[low]` `[reject]` blind-hunter: the purge is one transaction without batches — carried: one DELETE by indexed time of at most a day of small rows
  - `[low]` `[patch]` blind-hunter: a canceled lookup can put the token hash in the database log — confirmed: PostgreSQL logs the text of a canceled statement by default, and that text holds the token hash, which the intent forbids in any log; both endpoints now use `prefill.limit_lock_wait`, with the protection Story 20.8 gave the public calls; tested
  - `[low]` `[reject]` edge-case-hunter: the second session save fails without a cookie — carried: SessionMiddleware saves a second time after the commit; it needs the database to fail in the milliseconds after a successful commit
  - `[low]` `[reject]` edge-case-hunter: the second session save fails with a cookie — true that a returned error does not roll back the outer transaction, but the second save writes a row this request already holds locked, and a lost connection also fails the outer commit, which undoes everything; a fix changes shared session handling
  - `[false]` `[reject]` edge-case-hunter: rendering fails after the redemption — the body holds only plain JSON values, built from a Case that was just read from a JSON session; building it, the part that can fail, is inside the transaction
  - `[low]` `[reject]` edge-case-hunter: another kind of error escapes the count after the commit — the callback catches database errors, and no other error was shown to be reachable
  - `[low]` `[reject]` edge-case-hunter: the saved copy changes after the check — carried: a window of milliseconds between two devices of one person
  - `[low]` `[reject]` edge-case-hunter: a different unreadable Case is live before the confirmation — carried: consent for one unreadable Case is accepted for another; the intent fixes both values as null
  - `[low]` `[reject]` edge-case-hunter: `replace: true` without identity fields — carried: only our page calls this and it always sends both fields
  - `[low]` `[reject]` edge-case-hunter: a stored Case without an id is treated as absent — needs a session Case without an id, which nothing writes; every other Case endpoint treats it as absent too
  - `[low]` `[reject]` edge-case-hunter: an unredeemed token with a null payload — needs a damaged row, or a switch back to the schema 1 writer within 7 days; `ensure_writable` stops such links at issue
  - `[low]` `[reject]` edge-case-hunter: the running version cannot decode or write the snapshot — needs a damaged row, or a switch back to the schema 1 writer within 7 days; `ensure_writable` stops such links at issue
  - `[low]` `[reject]` edge-case-hunter: the issue time has microseconds — carried: the shown time is under one second early, which is the safe side
  - `[low]` `[reject]` edge-case-hunter: the token expires between the claim and its use — a recorded time a few milliseconds past the expiry harms nothing; the row was valid when it was claimed
  - `[low]` `[reject]` edge-case-hunter: the browser disconnects before the page is shown — carried: the count is taken at the check, as the intent defines it
  - `[low]` `[reject]` edge-case-hunter: the count fails after the marker is stored — carried: counts are best effort and never change an answer
  - `[low]` `[reject]` edge-case-hunter: the count of a check waits on a locked row — true, and the same for every event of the website: one upsert of one row, held for milliseconds; the token and the Case are already safe
  - `[low]` `[reject]` edge-case-hunter: the count of a redemption waits on a locked row — true, and the same for every event of the website: one upsert of one row, held for milliseconds; the token and the Case are already safe
  - `[low]` `[patch]` edge-case-hunter: the token lookup of a redemption is canceled — confirmed: PostgreSQL logs the text of a canceled statement by default, and that text holds the token hash, which the intent forbids in any log; both endpoints now use `prefill.limit_lock_wait`, with the protection Story 20.8 gave the public calls; tested
  - `[low]` `[patch]` edge-case-hunter: the token lookup of a check is canceled — confirmed: PostgreSQL logs the text of a canceled statement by default, and that text holds the token hash, which the intent forbids in any log; both endpoints now use `prefill.limit_lock_wait`, with the protection Story 20.8 gave the public calls; tested
  - `[low]` `[reject]` edge-case-hunter: the backup is older than a redemption — carried: needs a restore within 7 days, and only the holder of the token can open that name-free family
  - `[low]` `[reject]` edge-case-hunter: a restored token holds an invalid snapshot — carried: a broken payload means one link that does not open, for at most 7 days
  - `[low]` `[reject]` edge-case-hunter: the backlog is larger than the purge can delete in time — carried: one DELETE by indexed time of at most a day of small rows
  - `[low]` `[reject]` edge-case-hunter: a visit without a fragment after an abandoned link — carried: that is how a reload keeps the link, and nothing opens without the button
  - `[low]` `[reject]` edge-case-hunter: storing the second token fails while the first stays readable — true only if the browser itself fails to change its address or to navigate; nothing in ordinary use does
  - `[low]` `[reject]` edge-case-hunter: the browser refuses to change the address — true only if the browser itself fails to change its address or to navigate; nothing in ordinary use does
  - `[low]` `[reject]` edge-case-hunter: a second fragment arrives after the first redemption was sent — true, but needs a second link pasted in the moment the first is opening; the visitor had pressed the button for the first, and any Case it would replace is asked about
  - `[low]` `[reject]` edge-case-hunter: the response is lost after the commit — carried: a lost answer after a successful open shows Expired on retry; its button leads to the Interview, which offers the Case that was opened
  - `[low]` `[reject]` edge-case-hunter: session storage refuses the hand-off — carried: without session storage the Interview asks to resume the Case just opened; one extra press
  - `[low]` `[reject]` edge-case-hunter: navigation fails after the token is forgotten — true only if the browser itself fails to change its address or to navigate; nothing in ordinary use does
  - `[low]` `[reject]` edge-case-hunter: New case meets an unreadable session Case — carried: needs a stored Case newer than the running version
  - `[low]` `[reject]` edge-case-hunter: a `case_exists` answer without its identity — carried: the server always sends both fields and checks the identity again
  - `[low]` `[reject]` edge-case-hunter: a ready answer without a usable `expires_at` — carried: the page does not use `expires_at`; pressing the button then shows the Expired state
  - `[false]` `[reject]` edge-case-hunter: claim: each calculated family is stored — the intent allows null when the token cannot be stored, and production runs the schema 2 writer
  - `[false]` `[reject]` edge-case-hunter: claim: only the button redeems — the intent asks for one explicit POST; the CSRF check keeps other sites from sending it, and the page sends it from the button only
  - `[low]` `[reject]` edge-case-hunter: claim: counted once per link — carried: counts are best effort and never change an answer
  - `[low]` `[reject]` edge-case-hunter: claim: the Case opens directly — carried: without session storage the Interview asks to resume the Case just opened; one extra press
  - `[false]` `[reject]` edge-case-hunter: claim: every link gives shares, agreement and a PDF — the intent has a row for families that are refused: the Interview shows the reason and no numbers
  - `[low]` `[reject]` verification-gap: no test fails the second save without a cookie — carried: SessionMiddleware saves a second time after the commit; it needs the database to fail in the milliseconds after a successful commit
  - `[low]` `[reject]` verification-gap: no test fails the second save with a cookie — true that a returned error does not roll back the outer transaction, but the second save writes a row this request already holds locked, and a lost connection also fails the outer commit, which undoes everything; a fix changes shared session handling
  - `[false]` `[reject]` verification-gap: no test fails the rendering — the body holds only plain JSON values, built from a Case that was just read from a JSON session; building it, the part that can fail, is inside the transaction
  - `[low]` `[reject]` verification-gap: no test fails the count itself after the commit — carried: counts are best effort and never change an answer
  - `[low]` `[reject]` verification-gap: the race tests use a longer lock limit than production — both outcomes are in the intent and each is tested: `used` in the race test, `busy` with a held lock at the configured limit
  - `[low]` `[reject]` verification-gap: no test changes the saved copy during a redemption — carried: a window of milliseconds between two devices of one person
  - `[low]` `[reject]` verification-gap: no test swaps one unreadable Case for another — carried: consent for one unreadable Case is accepted for another; the intent fixes both values as null
  - `[medium]` `[patch]` verification-gap: the privacy test has no later estate — confirmed; the privacy test now has a later estate with a repeated named person and a new one
  - `[low]` `[reject]` verification-gap: no test switches the writer between issue and redemption — needs a damaged row, or a switch back to the schema 1 writer within 7 days; `ensure_writable` stops such links at issue
  - `[low]` `[patch]` verification-gap: the expiry boundary is not pinned — confirmed; a test with a fixed clock checks one microsecond before the expiry and the expiry itself, for the check and the purge
  - `[medium]` `[patch]` verification-gap: the write limit is not tested on the new endpoints — confirmed; a test uses up the limit through the check and sees 429 from both endpoints, with the token unspent
  - `[medium]` `[patch]` verification-gap: the browser journey uses a made-up answer and Case — confirmed; `web/e2e-live/prefill.spec.ts` runs a real calculation, its link, the page, redeem, the Interview and the real PDF against Django and PostgreSQL
  - `[medium]` `[patch]` verification-gap: the PDF in the browser journey is a stub — confirmed; `web/e2e-live/prefill.spec.ts` runs a real calculation, its link, the page, redeem, the Interview and the real PDF against Django and PostgreSQL
  - `[medium]` `[patch]` verification-gap: the language of the preview is not checked across the journey — confirmed; `web/e2e-live/prefill.spec.ts` runs a real calculation, its link, the page, redeem, the Interview and the real PDF against Django and PostgreSQL
  - `[medium]` `[patch]` verification-gap: New case with an existing or unreadable Case is not tested — confirmed for a live Case (409) and an unreadable one (422); both answers now run through the page
  - `[low]` `[reject]` verification-gap: parity compares only part of disagreements and refusals — the compared rows already prove the family, Basis and Locale; the other fields come from the same presenter on that same family
  - `[low]` `[reject]` verification-gap: the restore test accepts an unusable payload — carried: a broken payload means one link that does not open, for at most 7 days
  - `[low]` `[reject]` verification-gap: the billing failure tests do not look at stored families — already rejected in Story 20.6, which added billing: a name-free row behind a token nobody holds, removed after 7 days
  - `[low]` `[reject]` verification-gap other: the session is saved again after the last step — carried: SessionMiddleware saves a second time after the commit; it needs the database to fail in the milliseconds after a successful commit
  - `[low]` `[reject]` verification-gap other: any unreadable Case is accepted, also without identity fields — carried: consent for one unreadable Case is accepted for another; the intent fixes both values as null
  - `[low]` `[reject]` verification-gap other: the count precedes the page, and a failed count is not repeated — carried: the count is taken at the check, as the intent defines it
  - `[low]` `[reject]` verification-gap other: the shown expiry is less precise than the enforced one — carried: the shown time is under one second early, which is the safe side
  - `[low]` `[reject]` verification-gap other: an earlier token of the tab is reused — carried: that is how a reload keeps the link, and nothing opens without the button
  - `[low]` `[reject]` verification-gap other: New case cannot get past an unreadable Case — carried: needs a stored Case newer than the running version
  - `[low]` `[reject]` verification-gap other: a broken payload passes the restore check, and a used link can come back — carried: a broken payload means one link that does not open, for at most 7 days
  - `[low]` `[reject]` verification-gap other: a failed billing write keeps a family — already rejected in Story 20.6, which added billing: a name-free row behind a token nobody holds, removed after 7 days
  - `[low]` `[reject]` intent-alignment: success of the command is not success of the request — carried: SessionMiddleware saves a second time after the commit; it needs the database to fail in the milliseconds after a successful commit
  - `[low]` `[reject]` intent-alignment: a visitor without a cookie can have a session but no cookie — carried: SessionMiddleware saves a second time after the commit; it needs the database to fail in the milliseconds after a successful commit
  - `[low]` `[reject]` intent-alignment: a returned error does not undo the outer transaction — true that a returned error does not roll back the outer transaction, but the second save writes a row this request already holds locked, and a lost connection also fails the outer commit, which undoes everything; a fix changes shared session handling
  - `[low]` `[reject]` intent-alignment: a sent response is not a received one — carried: a lost answer after a successful open shows Expired on retry; its button leads to the Interview, which offers the Case that was opened
  - `[low]` `[reject]` intent-alignment: the Case asked about against any unreadable Case — carried: consent for one unreadable Case is accepted for another; the intent fixes both values as null
  - `[low]` `[reject]` intent-alignment: the saved copy at the decision against the commit — carried: a window of milliseconds between two devices of one person
  - `[low]` `[reject]` intent-alignment: the loser of a race can get busy instead of used — both outcomes are in the intent and each is tested: `used` in the race test, `busy` with a held lock at the configured limit
  - `[false]` `[reject]` intent-alignment: a family the writer refuses gets a null link — the intent allows null when the token cannot be stored, and production runs the schema 2 writer
  - `[low]` `[reject]` intent-alignment: shown page against successful check — carried: the count is taken at the check, as the intent defines it
  - `[low]` `[reject]` intent-alignment: one count against one attempt — carried: counts are best effort and never change an answer
  - `[low]` `[reject]` intent-alignment: the shown expiry against the stored one — carried: the shown time is under one second early, which is the safe side
  - `[false]` `[reject]` intent-alignment: stored ids such as `p1` can equal what a client sent — the wording is satisfied as meant: the ids are new numbers whatever was sent
  - `[false]` `[reject]` intent-alignment: opting out still writes admission and counts — the wording is satisfied as meant: nothing of the family is written
  - `[false]` `[reject]` intent-alignment: the link itself holds the token — the wording is satisfied as meant: the intent itself puts the token in the fragment
  - `[low]` `[patch]` intent-alignment: the application logs are clean, but the database log is not covered — confirmed: PostgreSQL logs the text of a canceled statement by default, and that text holds the token hash, which the intent forbids in any log; both endpoints now use `prefill.limit_lock_wait`, with the protection Story 20.8 gave the public calls; tested
  - `[medium]` `[patch]` intent-alignment: server and browser tests use separate surfaces — confirmed; `web/e2e-live/prefill.spec.ts` runs a real calculation, its link, the page, redeem, the Interview and the real PDF against Django and PostgreSQL
  - `[medium]` `[patch]` intent-alignment: the language of the answer is not checked in the browser — confirmed; `web/e2e-live/prefill.spec.ts` runs a real calculation, its link, the page, redeem, the Interview and the real PDF against Django and PostgreSQL
  - `[medium]` `[patch]` intent-alignment: the browser test downloads a made-up PDF — confirmed; `web/e2e-live/prefill.spec.ts` runs a real calculation, its link, the page, redeem, the Interview and the real PDF against Django and PostgreSQL
  - `[low]` `[reject]` intent-alignment: the text promises output that some results do not have — true for a refused or undecided result, but the Interview then shows the reason or asks for a School at once; other text needs a result state in the check and 8 reviewed translations
  - `[low]` `[reject]` intent-alignment: single use does not survive a restore — carried: needs a restore within 7 days, and only the holder of the token can open that name-free family
  - `[low]` `[reject]` cross-story-contract: the load tool rejects a null link — the load tool must measure real token writes, so a missing link rightly stops the run; it is an operator tool
  - `[low]` `[reject]` cross-story-contract: the load tool ignores the expiry and most of the URL — the tool measures load; the URL and the expiry are checked by the tests of the link
  - `[low]` `[reject]` cross-story-contract: the page drops `expires_at` — carried: the page does not use `expires_at`; pressing the button then shows the Expired state
  - `[low]` `[reject]` cross-story-contract: a 422 shows the retry text — needs a damaged row, or a switch back to the schema 1 writer within 7 days; `ensure_writable` stops such links at issue
  - `[medium]` `[patch]` cross-story-contract: no complete real answer goes through the TypeScript parser — confirmed; `web/e2e-live/prefill.spec.ts` runs a real calculation, its link, the page, redeem, the Interview and the real PDF against Django and PostgreSQL
  - `[medium]` `[patch]` cross-story-contract: no family with a later death goes through the browser — confirmed; `web/e2e-live/prefill.spec.ts` runs a real calculation, its link, the page, redeem, the Interview and the real PDF against Django and PostgreSQL
  - `[low]` `[reject]` cross-story-contract: no Country, facts or offsets go through the browser — `GET /api/v1/case/` sends the same body through the same `parseCase`, which has tests for these fields
  - `[low]` `[patch]` cross-story-contract: no expired answer at the check — both requests share one classifier; the table of failures now runs through the check as well
  - `[low]` `[patch]` cross-story-contract: no complete busy answer at the check — both requests share one classifier; the table of failures now runs through the check as well
  - `[low]` `[patch]` cross-story-contract: no unavailable answer at the check — both requests share one classifier; the table of failures now runs through the check as well
  - `[low]` `[patch]` cross-story-contract: no throttled answer at the check — both requests share one classifier; the table of failures now runs through the check as well
  - `[low]` `[patch]` cross-story-contract: no CSRF refusal at the check — both requests share one classifier; the table of failures now runs through the check as well
  - `[low]` `[reject]` cross-story-contract: no test of a 422 from a stored payload — needs a damaged row, or a switch back to the schema 1 writer within 7 days; `ensure_writable` stops such links at issue
  - `[low]` `[reject]` cross-story-contract: the 503 body is not compared exactly on the server — the body is one constant; the log line is already tested to hold no message
  - `[medium]` `[patch]` cross-story-contract: no real 429 from the prefill endpoints — confirmed; a test uses up the limit through the check and sees 429 from both endpoints, with the token unspent
  - `[low]` `[reject]` cross-story-contract: no MCP disagreement without a link — MCP passes the body of `calculate` on unchanged, and each kind of result is tested over HTTP
  - `[low]` `[reject]` cross-story-contract: no MCP refusal without a link — MCP passes the body of `calculate` on unchanged, and each kind of result is tested over HTTP
  - `[low]` `[reject]` cross-story-contract: no MCP disagreement with a failed store — MCP passes the body of `calculate` on unchanged, and each kind of result is tested over HTTP
  - `[low]` `[reject]` cross-story-contract: no MCP test of the unavailable-version and uncited refusals — MCP passes the body of `calculate` on unchanged, and each kind of result is tested over HTTP
  - `[low]` `[reject]` cross-story-contract: no real link on a disagreement with a bequest prompt — the link is added in one place for every kind of result, and each kind is tested with a real link
  - `[low]` `[reject]` cross-story-contract: no real link on a facts-required refusal with offsets — the link is added in one place for every kind of result, and each kind is tested with a real link
  - `[low]` `[reject]` cross-story-contract: no MCP test of an invalid `include_case_link` — MCP passes the body of `calculate` on unchanged, and each kind of result is tested over HTTP
  - `[low]` `[reject]` cross-story-contract: no page test of an error from the second save — carried: SessionMiddleware saves a second time after the commit; it needs the database to fail in the milliseconds after a successful commit
  - `[low]` `[patch]` live journey (parent): a first-time visitor is welcomed back — confirmed: a Case with a School opened with "Welcome back. Your case has been resumed."; only a Case from My cases says so now, tested in the flow and in the live journey

## Design Notes

"Counted once" settles the open question in the metric dictionary: repeat opens of one link count once, marked on the token row (`opened_at`), never by an id in the counts.

A used row stays without its payload until it expires, so a second visitor learns "used" and not "unknown". The page shows one Expired state for all three.

Currency: an implicit currency re-defaults on read. If the default no longer gives the code of the answer (for example the preset is gone), redeem stores that code as explicit.

```json
"case_link": {"url": "https://<host>/en/open/#<43 characters>", "expires_at": "2027-01-03T11:00:00Z"}
```

## Verification

**Commands:**
- `uv run python manage.py public_api_openapi --check` -- expected: exit 0
- `uv run python manage.py makemigrations --check --dry-run` -- expected: no changes
- `uv run python scripts/test_changed.py` -- expected: all pass (first run without a kept database, as a migration is new)
- `bash deploy/tests/test_monitor.sh` -- expected: pass (GitHub Actions runs it if this host cannot)
- in `web/`: `npm run lint`, `npm run typecheck`, `npm run i18n`, `npm test`, then `npm run build` with `WHATSAPP_NUMBER=+15555550100` and `npx playwright test e2e/prefill.spec.ts --project=chromium` -- expected: all pass

## Auto Run Result

Status: done

**Summary:** Every calculation result now carries a `case_link` by default. The link opens a confirm page, and its button moves the family, without names, into a new guest Case that opens in the Interview in the Locale of the answer. A token works once, for 7 days, and only its hash is stored. A live Case that is not fully saved is replaced only after the visitor agrees.

**Files changed:**
- `public_api/models.py`, `public_api/migrations/0001_initial.py`, `public_api/prefill.py` -- the token table; issue, claim, consume and purge.
- `public_api/calculate.py`, `request.py`, `views.py`, `apps.py`, `openapi.py`, `openapi.json` -- `include_case_link` and `case_link`.
- `api/case_commands.py`, `api/views.py`, `api/urls.py`, `mawareeth/middleware.py` -- the check and redeem endpoints and their outcome logs.
- `metrics/events.py`, `metrics/DICTIONARY.md` -- `prefill_opened` is wired, once per link.
- `public_api/management/commands/purge_prefill_tokens.py`, `api/management/commands/restore_check.py`, `deploy/monitor.sh`, `deploy/README.md` -- the daily purge, and the purge and check after a restore.
- `web/src/app/[locale]/open/`, `web/src/api/prefill.ts`, `web/src/i18n/messages.ts`, `web/src/i18n/paths.ts`, `web/src/app/robots.ts` -- the confirm page in 8 Locales.
- Tests: `public_api/tests/` (new `test_prefill.py`), `api/test_release_restore_checks.py`, `metrics/tests.py`, `deploy/tests/test_monitor.sh`, `open-view.test.tsx`, `web/src/seo/seo.test.ts`, `web/e2e/prefill.spec.ts`, `web/e2e/api.ts`.
- `_bmad-output/implementation-artifacts/deferred-work.md` -- native review of the new text; the privacy text.

**Review:** 155 findings from five layers. 24 entries patched (high 0, medium 9, low 15) and 2 deferred: the privacy text and the shared cleanup deadline. Rejected, one line for each distinct finding:
- Consent for one unreadable Case is accepted for another: true, but it needs a second unreadable Case between the question and the answer; binding it needs a new fingerprint field, and the intent fixes both values as null.
- `replace: true` without identity fields replaces an unreadable Case: true, but only our page calls this and it always sends both; `POST /api/v1/case/` has the same rule.
- SessionMiddleware saves the session a second time after the commit: true, but it needs the database to fail in the milliseconds after a successful commit; avoiding it means changing shared session handling.
- `expires_at` drops the fraction of a second: true; the shown time is under one second early, which is the safe side.
- Storing the token is outside the calculation budget and has no lock timeout of its own: true; one insert of a new row waits on nothing in ordinary use, and dropping a finished answer would be worse.
- Building the URL can raise outside the handler: it raises only for a disallowed host, which CommonMiddleware refuses before the view.
- The broad handler can hide a programming error as a null link: the intent asks for a result whatever the store does; each case logs a warning with the error type, and the parity tests would show it.
- A visit without a fragment offers the last unopened link of the tab: true; that is how a reload keeps the link, the token is the visitor's own, and nothing opens without the button.
- A storage failure can leave an older token for a reload: needs a browser that lets the first write through and refuses the second; the link itself still works.
- Without session storage the Interview asks to resume the Case just opened: true; one extra press and the right Case, and the same as opening from My cases.
- A lost answer after a successful open shows Expired on retry: true, but the button there leads to the Interview, which offers exactly the Case that was opened.
- New case on the expired page fails when the stored Case is unreadable: true; needs a stored Case newer than the running version.
- The page does not use `expires_at` after the check: true; pressing the button then shows the Expired state, which is the correct answer.
- A malformed conflict reads as an unreadable Case: the server always sends both fields, and it checks the identity again before it replaces anything.
- The count is taken at the check, not when the page is drawn: true and as the intent defines it; the server cannot see the drawing.
- A failed count is never repeated for that link: true for every event here: counts are best effort and never change an answer.
- The purge has no batch limit: one DELETE by indexed time of at most a day of small rows; no realistic volume nears 300 s.
- A restore can bring back a link that was used after the backup: true; it needs a restore within 7 days, and only the holder of the token could open that name-free family again; listed as a residual risk.
- The restore check does not decode the stored payloads: true; a broken payload means one link that does not open, for at most 7 days.
- The Saved case can change between the check and the replacement: a window of milliseconds between two devices of one person; a lock on a second table for it is not worth it.
- Two-argument callers of `calculate` break: a search finds one caller, and it was updated.
- A client id such as `p1` can appear in storage: it is the new number, not the submitted value; numbering ignores what was sent.
- No budget test covers storing the token: true; there is deliberately no deadline after a finished answer.
- Some results carry a null link: the intent names exactly these cases.
- No MCP result carries a link: the intent leaves MCP to Story 20.5.
- Two simultaneous opens can also give busy: the intent has that row; the busy answer changes nothing and can be retried.
- Declining follows a check that already marked the link opened: marking is not consuming; declining sends nothing and the link still works.
- An expired family stays up to a day until the purge: true; it cannot be opened in that time, and the purge is daily by design.
- No test delivers a real operator alert: the unit failure path is existing and tested; Story 20.8 tests the alert.
- A permanent snapshot refusal shows the retry text: true, but `ensure_writable` now stops such links at issue; only a later switch back to the schema 1 writer reaches it.
- The page ignores `Retry-After` on busy: true; the text asks to try again, and one second has passed by then.
- No browser test sends this full body: the body is the one of `GET /api/v1/case/`, made by the same function and read by the same `parseCase`, which has tests for these fields; the redeemed Case is compared with the answer on the server.
- Framework errors read as a temporary fault: only a broken client or proxy sends them; retry text is a fair answer.
- A malformed stored payload reads as a temporary fault: the server writes and validates every payload; needs a damaged database row.

**Follow-up review:** recommended, because 9 medium entries were patched. The unverified risk: no test runs the whole journey (a real calculation, its link, the page, redeem, the Interview) in a browser against the real server. The browser tests use stubbed answers, and the server tests use no browser. The patches also moved what is inside the redeem transaction.

**Verification (after the patches):**
- `uv run python manage.py public_api_openapi --check` -- exit 0, current.
- `uv run python manage.py makemigrations --check --dry-run` -- exit 0, no changes.
- `uv run python scripts/test_changed.py` -- exit 0, 1677 tests OK, 3 skipped.
- `bash deploy/tests/test_monitor.sh` -- exit 0; promtool and amtool are not installed here, so the rule unit tests and Alertmanager route checks were skipped.
- In `web/`: `npm run lint` (0 errors, 28 warnings), `npm run typecheck`, `npm run i18n`, `npm test` (1215 pass) and `npm run build` with `WHATSAPP_NUMBER=+15555550100` -- all exit 0.
- `npx playwright test e2e/prefill.spec.ts --project=chromium` -- exit 0, 6 passed.

**Residual risks:**
- A restore within 7 days of a redemption can make that used link work again for the person who holds it.
- If the answer to a successful redeem is lost, a retry shows Expired; its button leads to the Case that was opened.
- With the schema 1 writer, a family with links between people gets `case_link: null`.
- The new text has had no native review.

### Follow-up review, 2026-12-27

Status: done

**Summary:** The redeem transaction holds up: no reachable path was found that spends a link without giving a Case. The whole journey now has a test in a browser against the real server, and it passes. Two small faults were fixed.

**Files changed:**
- `public_api/prefill.py`, `api/case_commands.py`, `api/views.py` -- one helper bounds the lock wait of both endpoints and keeps the token hash out of the PostgreSQL log.
- `web/src/interview/flow.ts` -- a Case from a link is no longer greeted as a resumed one.
- `web/e2e-live/prefill.spec.ts` (new) -- the live journey, local only.
- `public_api/tests/test_prefill.py`, `web/src/app/[locale]/open/open-view.test.tsx`, `web/src/interview/flow.test.ts` -- the tests named in the triage log.

**Review:** 129 findings. 8 entries patched (high 0, medium 4, low 4). Nothing new was deferred; the privacy text stays in the deferred list. Rejected, one line for each distinct finding:
- A failed second session save can spend the only link of a visitor without a cookie: carried: SessionMiddleware saves a second time after the commit; it needs the database to fail in the milliseconds after a successful commit.
- With a cookie, an error returned after the first save still commits: true that a returned error does not roll back the outer transaction, but the second save writes a row this request already holds locked, and a lost connection also fails the outer commit, which undoes everything; a fix changes shared session handling.
- The response is rendered after the commit: the body holds only plain JSON values, built from a Case that was just read from a JSON session; building it, the part that can fail, is inside the transaction.
- A redemption whose response is lost cannot be recovered: carried: a lost answer after a successful open shows Expired on retry; its button leads to the Interview, which offers the Case that was opened.
- Consent for an unreadable Case is not bound to that Case: carried: consent for one unreadable Case is accepted for another; the intent fixes both values as null.
- An unreadable Case is replaced without its identity fields: carried: only our page calls this and it always sends both fields.
- The fully-saved check races another device: carried: a window of milliseconds between two devices of one person.
- A failed count is never repeated: carried: counts are best effort and never change an answer.
- The count is taken before the page is shown: carried: the count is taken at the check, as the intent defines it.
- The count after the commit has no time limit: true, and the same for every event of the website: one upsert of one row, held for milliseconds; the token and the Case are already safe.
- The check answers ready for a payload that cannot be opened: needs a damaged row, or a switch back to the schema 1 writer within 7 days; `ensure_writable` stops such links at issue.
- A restore can bring back a used link: carried: needs a restore within 7 days, and only the holder of the token can open that name-free family.
- The restore check accepts an unusable payload: carried: a broken payload means one link that does not open, for at most 7 days.
- A visit without a fragment offers the earlier link of the tab: carried: that is how a reload keeps the link, and nothing opens without the button.
- A second link pasted during a redemption does not undo the first: true, but needs a second link pasted in the moment the first is opening; the visitor had pressed the button for the first, and any Case it would replace is asked about.
- The direct opening is lost without browser storage: carried: without session storage the Interview asks to resume the Case just opened; one extra press.
- The only action of the expired page fails on an unreadable Case: carried: needs a stored Case newer than the running version.
- The shown expiry drops the fraction of a second: carried: the shown time is under one second early, which is the safe side.
- A failed billing write leaves a stored family: already rejected in Story 20.6, which added billing: a name-free row behind a token nobody holds, removed after 7 days.
- The confirm text promises shares and a PDF for results that have none: true for a refused or undecided result, but the Interview then shows the reason or asks for a School at once; other text needs a result state in the check and 8 reviewed translations.
- The purge is one transaction without batches: carried: one DELETE by indexed time of at most a day of small rows.
- Another kind of error escapes the count after the commit: the callback catches database errors, and no other error was shown to be reachable.
- A stored Case without an id is treated as absent: needs a session Case without an id, which nothing writes; every other Case endpoint treats it as absent too.
- The token expires between the claim and its use: a recorded time a few milliseconds past the expiry harms nothing; the row was valid when it was claimed.
- Storing the second token fails while the first stays readable: true only if the browser itself fails to change its address or to navigate; nothing in ordinary use does.
- A `case_exists` answer without its identity: carried: the server always sends both fields and checks the identity again.
- A ready answer without a usable `expires_at`: carried: the page does not use `expires_at`; pressing the button then shows the Expired state.
- Claim: each calculated family is stored: the intent allows null when the token cannot be stored, and production runs the schema 2 writer.
- Claim: only the button redeems: the intent asks for one explicit POST; the CSRF check keeps other sites from sending it, and the page sends it from the button only.
- Claim: every link gives shares, agreement and a PDF: the intent has a row for families that are refused: the Interview shows the reason and no numbers.
- The race tests use a longer lock limit than production: both outcomes are in the intent and each is tested: `used` in the race test, `busy` with a held lock at the configured limit.
- Parity compares only part of disagreements and refusals: the compared rows already prove the family, Basis and Locale; the other fields come from the same presenter on that same family.
- Stored ids such as `p1` can equal what a client sent: the wording is satisfied as meant: the ids are new numbers whatever was sent.
- Opting out still writes admission and counts: the wording is satisfied as meant: nothing of the family is written.
- The link itself holds the token: the wording is satisfied as meant: the intent itself puts the token in the fragment.
- The load tool rejects a null link: the load tool must measure real token writes, so a missing link rightly stops the run; it is an operator tool.
- The load tool ignores the expiry and most of the URL: the tool measures load; the URL and the expiry are checked by the tests of the link.
- No Country, facts or offsets go through the browser: `GET /api/v1/case/` sends the same body through the same `parseCase`, which has tests for these fields.
- The 503 body is not compared exactly on the server: the body is one constant; the log line is already tested to hold no message.
- No MCP disagreement without a link: MCP passes the body of `calculate` on unchanged, and each kind of result is tested over HTTP.
- No real link on a disagreement with a bequest prompt: the link is added in one place for every kind of result, and each kind is tested with a real link.

**Follow-up review:** not recommended; no high entry was patched.

**Verification (after the patches):**
- `uv run python scripts/test_changed.py` -- 2066 tests, 3 skipped, 1 failure: the new privacy assertion expected another order of ids. Only that assertion was changed; then `uv run python manage.py test public_api.tests.test_prefill public_api.tests.test_store_limits --noinput --keepdb --parallel 2` -- exit 0, 39 tests OK. The full selection was not run again.
- `uv run python manage.py public_api_openapi --check` and `uv run python manage.py makemigrations --check --dry-run` -- both exit 0.
- In `web/`: `npm run lint` (0 errors), `npm run typecheck`, `npm run i18n`, `npm test` (1236 pass) and `npm run build` with `WHATSAPP_NUMBER=+15555550100` -- all exit 0.
- `npx playwright test e2e/prefill.spec.ts e2e/cases.spec.ts --project=chromium` -- 91 passed.
- `npm run test:e2e:live -- prefill.spec.ts` with a temporary database (`DATABASE_NAME`, dropped afterwards) and `WEASYPRINT_DLL_DIRECTORIES` set -- 3 passed.
- `bash deploy/tests/test_monitor.sh` was not run: no file under `deploy/` changed.

**Residual risks:** as listed above. The live journey runs on `next dev`, not behind Caddy with the production export, and GitHub Actions does not run it.
