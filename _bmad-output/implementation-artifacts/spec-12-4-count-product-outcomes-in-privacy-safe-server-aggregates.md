---
title: 'Story 12.4: Count product outcomes in privacy-safe server aggregates'
type: 'feature'
created: '2026-12-01'
baseline_commit: 'd1eb9b64eaf2e41af3ff0742d1f9cd8ab4485e96'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-12-context.md'
  - '{project-root}/web/AGENTS.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Nothing counts product outcomes (FR-44), so SM-2 and the wave comparisons have no data. GA is gone, and any replacement must not track people.

**Approach:** Add a `metrics` Django app with an event registry, a daily aggregate table and a single `record()` call. Wire it after the success points of the existing wave-1 actions. Rebuild a trusted country header at Caddy. Document the later-epic events in the registry without building them.

## Boundaries & Constraints

**Always:**
- **Registry.** `metrics/events.py` holds one entry per event: a stable `code`, its `trigger` (a sentence), its `dimensions`, its `dedup` scope, and its `status`:
  - `wired`: `case_started`, `first_preview_with_shares`, `full_results_opened`, `pdf_downloaded`, `case_saved`, `basis_chosen`, `locale_used`;
  - `planned`, with an `owner_epic`: `ticket_opened`, `ticket_first_reply` (13), `api_call`, `mcp_call` (20), `prefill_opened` (20; distinct from redemption).
- **Aggregate rows.** `DailyCount` has `day` (UTC date), `event`, `locale`, `country`, `basis_kind`, `basis_id` and `count`, unique on all the dimensions.
  - It has no other fields.
  - `basis_kind` and `basis_id` are non-empty only for `basis_chosen`: `compare`/`school`/`country`, plus the school code or preset id.
- **Writing a count.** `record(event, *, locale, request, basis_kind='', basis_id='')` validates the event and dimensions against the registry and runs `transaction.on_commit`, so a rolled-back action never counts.
  - The write is one `INSERT … ON CONFLICT DO UPDATE SET count = count + 1` inside a savepoint.
  - On `DatabaseError`, log `metrics write failed event=<code> error=<ClassName>` to logger `mawareeth.metrics` and return. The user's response never changes. No per-process counter, no retry.
- **Locale.** The locale comes from the view's existing `_asked_language(request)`. Values outside `settings.LANGUAGES` become `unknown`.
- **Country.** Django reads only `X-Mawareeth-Country`.
  - Caddy always deletes any client-sent copy.
  - It sets the header from `CF-IPCountry` only in edge mode `cloudflare-aop`, or in `cloudflare` mode when the direct peer `remote_ip` is in the Cloudflare ranges (the same list as `cloudflare-ips.txt`).
  - Django accepts only upper-case ISO 3166-1 alpha-2 codes (a static list in `metrics/countries.py`). Missing, `XX`, `T1` or any other value becomes `unknown`.
- **Success-only triggers.** Each event is recorded only after its success response is built:
  - `case_started`: `CaseView.post` returns 201. Opening a saved case does not count.
  - `first_preview_with_shares`: `PreviewView.get` returns 200 with `status == 'available'`, AND the dedup marker is newly set (see Dedup).
  - `full_results_opened`: the same 200/`available` preview, requested with `?view=results`. The results page adds that parameter.
  - `pdf_downloaded`: a 200 PDF from `DraftReportView`, `SharedReportView` or `ReceivedReportView`.
  - `case_saved`: `SavedCasesView.post` returns 200/201, or `SavedCaseCreateView` returns 201 (not a replay). **Autosave never counts** (owner decision 2026-12-01).
  - `basis_chosen`: a successful `set_basis` command. The kind and value come from the new madhab (`compare` when cleared).
  - `locale_used`: **once per Case per Locale**, on the Case's first `available` preview in that Locale (owner decision 2026-12-01). Marker `locale:<code>`. Like the first preview, it requires the `started` marker.
  - Any 4xx/5xx, conflict, stale revision, refusal, `choose_school`, `not_ready` or rejected command records nothing.
- **Dedup** (owner decision 2026-12-01: marker table, a deliberate AD-23 deviation):
  - `metrics.CaseMarker(case_id uuid, marker, created_on date)` is unique on `(case_id, marker)`. Rows are inserted with `INSERT … ON CONFLICT DO NOTHING`, and only a newly inserted row counts.
  - Markers: `started` (at the 201), `first_preview`, `locale:<code>`.
  - `purge_metric_markers` deletes rows older than 30 days.
  - The table is never joined to `DailyCount` and is never logged.
  - Repeat requests, concurrent requests, reloads and restore/undo never count twice. A case not started through `CaseView.post` never counts a first preview or `locale_used`.
  - The marker insert runs inside the same `on_commit` + savepoint as the count, so a failure is logged and swallowed the same way.
- `metrics` imports nothing from `engine`, `calc`, `presentation` or `api`. Views import `metrics`, not the other way round.

**Never:**
- No names, family data, IP, user/session/API-key/Case id, token or URL in any aggregate row or log line.
- No cookies, browser storage, fingerprinting or client analytics identifier.
- No admin view or metric dictionary (that is Story 12.5). No Tickets, public API, MCP or prefill code. No change to engine shares or to any response body.
- Do not count inside `anonymous_case.start()`: `load_snapshot` calls it too.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Start | POST case, 201, `Accept-Language: ar` | `case_started/ar/unknown` +1 | — |
| Start conflict | POST case returns 409 | no row change | — |
| First preview | started case, preview `available` twice, then undo, then preview again | `first_preview_with_shares` +1 total | — |
| Concurrent | two threads preview the same new case | +1 total | — |
| Refused | Malikiyya family, `unavailable` | nothing | — |
| Opened saved case | open saved case, preview available | no first-preview count | — |
| Locale switch | started case, available preview in `en`, again in `en`, then in `fr` | `locale_used/en` +1, `locale_used/fr` +1 | — |
| Autosave | autosave 200 | nothing | — |
| Results | preview `?view=results` available | `full_results_opened` +1 | — |
| PDF fail | draft PDF 409 | nothing | — |
| Basis | `set_basis` hanbali | `basis_chosen/…/school/hanbali` +1 | — |
| Country | via CF peer, `CF-IPCountry: LB` | country `LB` | — |
| Spoof | direct client sends `X-Mawareeth-Country: LB` or `CF-IPCountry: LB` | `unknown` | Caddy strips it |
| Bad value | `XX`, `T1`, `lb`, `ZZZ` | `unknown` | — |
| DB down | upsert raises `OperationalError` | action still 2xx; one redacted warning | logged |

</frozen-after-approval>

## Code Map

- `api/views.py` -- the trigger sites:
  - `CaseView.post` :84 (201 at :115);
  - `CaseView.patch` :117 → `respond_to_command` :169-215 (`set_basis`);
  - `_asked_language` :318;
  - `PreviewView.get` :342 (200 at :365; `status` values `available`/`unavailable`/`choose_school`/`not_ready`);
  - `SavedCasesView.post` :399 (201/200 at :441-442);
  - `SavedCaseAutosaveView.post` :505 (200 at :543);
  - `SavedCaseCreateView` :552 (201 at :608; `_replay` :576 answers 200).
- `api/anonymous_case.py` -- `SESSION_KEY` :26, `MADHABS` :28, `start()` :485 (also called by `load_snapshot` :1288), `_save` :510 rewrites the dict. Case `id` is a uuid. Read-only for this story.
- `reports/views.py` -- `DraftReportView.get` :40 (200 at :70; 409 at :64; 503 at :69), `SharedReportView` :78, `ReceivedReportView` :94.
- `web/src/api/case.ts:1142` `fetchPreview`; `web/src/app/[locale]/results/results-view.tsx:55,58` -- the results page passes `view: 'results'`. Interview callers are unchanged.
- `mawareeth/settings.py` -- `INSTALLED_APPS` :180-202 (add `'metrics.apps.MetricsConfig'`), `LOGGING` :452 (add logger `mawareeth.metrics`), `LANGUAGES` :367.
- `mawareeth/middleware.py:146-200` -- the existing redacted outcome-log style to mirror. Do not change it.
- `deploy/Caddyfile:10-31` (DOMAIN site block), `deploy/caddy/edge/{acme,cloudflare,cloudflare-aop}/site.caddy`, `deploy/cloudflare-ips.txt`. Locate the offline tests that compare the Caddy IP list (grep `cloudflare-ips.txt` in `deploy/` and the test folders) and extend them to the new matcher list.
- `engine/contracts/codes.py:9` `BASIS_KINDS` -- copy the three literals into the registry. Do not import them (no engine import).
- `api/tests.py:155` `CaseTests` (APIClient with CSRF via `/api/v1/session/`, `secure=True`), `:1321` `PreviewTests(TransactionTestCase)`. Follow these for the trigger tests; use `TransactionTestCase` where `on_commit` must fire.

## Tasks & Acceptance

**Execution:**
- [x] `metrics/{__init__,apps,events,countries,models,record}.py`, `metrics/migrations/0001_initial.py` -- the registry, ISO list, `DailyCount`, `CaseMarker`, and `record()`/`mark()`/`country_of(request)`.
- [x] `metrics/management/commands/purge_metric_markers.py` -- deletes `CaseMarker` rows older than 30 days. Add a test.
- [x] `mawareeth/settings.py` -- the app and the logger.
- [x] `api/views.py`, `reports/views.py` -- the `record()` calls at the trigger sites.
- [x] `web/src/api/case.ts`, `results-view.tsx` (+ their tests) -- the `view=results` parameter.
- [x] `deploy/Caddyfile`, `deploy/caddy/edge/*/site.caddy` (+ offline deploy tests) -- strip and rebuild `X-Mawareeth-Country`.
- [x] `metrics/tests.py`, plus trigger tests in `api/tests.py` and `reports/tests.py` -- every matrix row. Also:
  - registry completeness;
  - the `DailyCount` field allowlist;
  - no `engine|calc|presentation|api` import under `metrics/` (an AST scan);
  - a write failure (patch the upsert to raise) still returns the 2xx and logs one line without the Case id.

**Acceptance Criteria:**
- Given any wired event, when its action fails or is refused, then no `DailyCount` changes.
- Given a `DailyCount` row or a `mawareeth.metrics` log line, when inspected, then it holds only the allowed dimensions and the event code. No id, name, IP, token or URL.
- Given the planned events, when the registry is read, then each has a trigger, dimensions, dedup and owner epic, and no producer exists for it.
- Given the response headers before and after this change, when any wired action runs, then no new cookie or `Set-Cookie` header appears.

## Implementation Notes

- Implemented by a sonnet `general-purpose` subagent (routing rule: implementation is never codex).
- `record()` returns silently for a dedup event whose `case_id` is not a uuid (planted fixture Cases such as `c1`); such a Case can never carry a `started` marker anyway.
- `basis_chosen` always records `school/<madhab>`: `set_basis` has no clearing path today, so the `compare` branch is unused.
- `pdf_downloaded` is recorded once in `draft_pdf_response`, which serves the draft, shared and received PDFs.
- The parent added two matrix tests the first pass lacked: undo/restore after a first preview (`test_undo_restore_cannot_erase_the_first_preview_marker`) and a real opened saved case (`test_an_opened_saved_case_never_counts_a_start_first_preview_or_locale`).
- Local PostgreSQL service is stopped and needs admin rights to start, so the Python suites ran on SQLite (`DATABASE_URL=sqlite:///…`). The concurrency guarantee of `ON CONFLICT DO NOTHING` still needs a PostgreSQL run. Caddy is not installed; only the offline deploy script checks the Caddy files.
- Review pass 1 patches were applied by the same sonnet implementation agent (9 items across more than 3 files, so not codex).
- Final verification (2026-12-01, SQLite): `makemigrations --check` clean; `test metrics api.tests reports` ran 395 tests, 8 skipped, and the only 4 errors are PostgreSQL-only tests calling `pg_get_serial_sequence` (InterviewDeathsTests x3, PreviewTests.test_no_rows_remain_after_any_outcome), unrelated to this change; `deploy/tests/test_compose_runtime.sh` and `test_monitor.sh` pass; web lint 0 errors (11 existing warnings), typecheck clean, `npm test` 944/944; no forbidden imports under `metrics/`.
- Still to run before release: the Python suites on PostgreSQL (including the distinct-case concurrency test, skipped on SQLite) and `caddy validate` / the CI Caddy adapt check in each edge mode.

## Spec Change Log

## Review Triage Log

### 2026-12-01 — Review pass 1
- Layers ran as ONE combined read-only `codex` call (Codex tier: standard; 54 kB diff). No fallback was needed and no layer was skipped.
- verdicts: 27 findings — high 0, medium 5, low 18, false 4, maybe-false 0.
- findings:
  - blind-hunter
    - `[medium]` `[patch]` Cloudflare mode erases the country it just set. Caddy 2.11.4 (`deploy/runtime-images.lock`) sorts a matched `request_header` ahead of an unmatched one, so the `@cloudflare_peer` setter runs before the Caddyfile delete. Fix: an explicitly ordered `route` block in both Cloudflare snippets.
    - `[low]` `[reject]` a blocked aggregate row could delay a response. `on_commit` runs after the action's commit, and every other holder of that row is another single-statement metrics transaction, so waits are milliseconds. A wait budget would add complexity for an unlikely case.
    - `[low]` `[reject]` a failed `case_started` write also rolls back the `started` marker, which silences that Case's later first-preview and locale counts. This is the spec's own savepoint design. It is reachable only during a DB outage, and the fix would add a second write path.
    - `[low]` `[reject]` the purge can remove the `started` marker of a Case still active after 30 days with no preview yet. Rare (guests expire 24 h after their last change), and the fix would add marker-refresh logic.
    - `[medium]` `[patch]` nothing in production runs `purge_metric_markers` (the timer runs only `clearsessions`, `deploy/monitor.sh:413`), so the Case-uuid markers would grow forever. Fix: run it in the same clear-sessions step.
    - `[low]` `[patch]` shared and received PDFs are counted before their audit row is written (`reports/views.py:85-107`), so an audit failure answers 500 with the download already counted. A direct move of the call.
    - `[low]` `[reject]` the results counter can count a preview the page then discards after another tab's edit. Rare race, and the fix needs a revision check in the event.
    - `[low]` `[patch]` `compare` accepts any `basis_id`. Direct fix: require an empty id.
    - `[low]` `[patch]` the daily test compares a row's date to itself. Direct test fix.
  - edge-case-hunter
    - `[medium]` `[patch]` the Caddy ordering issue (same as blind-hunter).
    - `[low]` `[reject]` the metrics write has no timeout (same as blind-hunter).
    - `[low]` `[reject]` a failed start write suppresses later events (same as blind-hunter).
    - `[low]` `[reject]` the purge drops the eligibility of active Cases (same as blind-hunter).
    - `[false]` `[reject]` purge between the `started` check and the marker insert. The purge deletes only rows older than 30 days, and a Case that old is not mid-request at that moment in practice. Even if it were, the result is one count, which is correct.
    - `[false]` `[reject]` the marker and the aggregate can fall on different dates at midnight. The marker date is used only for purge age, never for counting.
    - `[low]` `[patch]` a trailing newline or a non-string `basis_id` slips through `.match`. Use `fullmatch` and a type check.
    - `[low]` `[patch]` the concurrency test has no barrier or join timeout.
    - `[low]` `[patch]` claim: PDF counted before the audit (same as blind-hunter).
    - `[medium]` `[patch]` claim: the Caddy order (same as above).
    - `[low]` `[patch]` claim: `compare` id pass-through (same as above).
    - `[false]` `[reject]` claim: `mark()` is missing. Only the non-frozen Tasks line names it, no caller needs it, and dedup goes through `record()` as the frozen intent describes.
  - verification-gap
    - `[medium]` `[patch]` the deploy checks miss the adapted header order. Assert the route-wrapped order in `test_compose_runtime.sh`.
    - `[low]` `[patch]` no count assertion for the `not_ready` and `choose_school` previews.
    - `[low]` `[patch]` no count assertion for the shared and received PDF endpoints.
    - `[low]` `[patch]` no concurrency test across distinct Cases in one bucket (PostgreSQL only).
    - `[low]` `[patch]` Other: PDF counted before the audit (same as above).
  - cross-story-contract
    - `[false]` `[reject]` no contract shape changed. Response bodies are untouched; `view=results` is an optional query parameter.

## Design Notes

**Why `on_commit` plus a savepoint.** `on_commit` means a rolled-back save or command never counts. The savepoint keeps a failed count write from poisoning an outer transaction, which satisfies the owner decision of 2026-11-16 that a count write never blocks the action. API admission (AD-23, fail-closed) is a later, separate path.

**Upsert:**
```sql
INSERT INTO metrics_dailycount (day, event, locale, country, basis_kind, basis_id, count)
VALUES (%s,%s,%s,%s,%s,%s,1)
ON CONFLICT (day, event, locale, country, basis_kind, basis_id)
DO UPDATE SET count = metrics_dailycount.count + 1
```
This syntax runs on both PostgreSQL and SQLite.

**Country in `cloudflare` mode.** The host firewall is invisible to Caddy, so each request proves itself instead: the header is trusted only when the TCP peer is a Cloudflare address. AOP mode proves it with the client certificate.

## Verification

**Commands:**
- `uv run python manage.py makemigrations --check --dry-run` -- expected: no changes.
- `uv run python manage.py test metrics api.tests reports --noinput --keepdb --parallel 2 --exclude-tag slow` -- expected: pass.
- The deploy offline tests found through the Code Map -- expected: pass.
- `cd web && npm run lint && npm run typecheck && npm test` -- expected: pass.
- `git grep -nE "^(from|import) (engine|calc|presentation|api)" -- metrics/` -- expected: no output.
