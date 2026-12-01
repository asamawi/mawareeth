---
title: 'Story 12.5: Expose daily counts and document metric interpretation'
type: 'feature'
created: '2026-12-01'
baseline_revision: '64c641c4aaa0a401a0d7cbe38dd4d242086d3a15'
status: 'done'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-12-context.md'
warnings: ['oversized']
deferred: []
---

<intent-contract>

## Intent

**Problem:** Story 12.4 writes `metrics.DailyCount` aggregates, but the owner has no way to inspect them. There is also no written guide to what each count means, how SM-2 to SM-6 use them, or which metrics they cannot answer.

**Approach:** Register a read-only, owner-only `DailyCount` view in the existing Django admin. Write `metrics/DICTIONARY.md`, a metric dictionary kept in step with `metrics/events.py` by a test. It covers the event definitions, how to read SM-1 to SM-6 and SM-C2, missing baselines, and the event contracts handed to Epics 13, 14 and 20.

## Boundaries & Constraints

**Always:**
- **Admin view** (`metrics/admin.py`, `DailyCountAdmin`):
  - Columns: `day`, `event`, `locale`, `country`, `basis_kind`, `basis_id`, `count`.
  - Filters: `event`, `locale`, `country`, `basis_kind`, `basis_id`, and `day` with Django's date filter. Add `date_hierarchy = 'day'` and default ordering `-day, event`.
  - Read-only: no add, change or delete permission, no bulk actions, and `list_display_links = None`, so no row opens a detail page.
- **Owner-only.** The owner is an active superuser. `has_view_permission` and `has_module_permission` are true only for `request.user.is_active and request.user.is_superuser`. Staff without superuser status, even with the `view_dailycount` permission, and anonymous visitors cannot see the view. Anonymous visitors go to the admin login, as Django does by default.
- **Empty selection.** When the filtered selection has no rows, the change list says `No recorded events for this selection.` and shows no zero or baseline figure. When it has rows, it shows `Total events in this selection: <sum of count>`.
  - Use a `metrics/templates/admin/metrics/dailycount/change_list.html` override that extends `admin/change_list.html`.
  - Compute the sum in `changelist_view` from the change list's filtered queryset.
  - These owner-only admin strings are plain English, not translatable (no `.po` change).
- `CaseMarker` is never registered in the admin. It holds Case ids.
- **Metric dictionary** (`metrics/DICTIONARY.md`, English) has these sections:
  1. **Events.** One row per `EVENTS` code: its `trigger` sentence copied verbatim, its dimensions, dedup scope, status and owner epic. Then the rules: counts are UTC-day totals of events, never unique people; nothing about a person is stored; `case_saved` excludes autosave; `basis_chosen` counts each successful command, so one Case can count more than once.
  2. **SM-2.** Completion = Σ`first_preview_with_shares` ÷ Σ`case_started` over the same UTC-day window. Both are once per Case, but a Case started near a window edge may preview in the next window, so this is a window ratio, not a cohort. A Case opened from Saved cases counts in neither. The target is a 20% relative rise, comparing the 90 days after a wave ships with the 90 days before.
  3. **Baselines.** Counting began with the Story 12.4 release, inside wave 1. There is no pre-release baseline for wave 1 (or for any metric before its producer exists). Write it as "baseline unavailable", never as zero. The Cloudflare Web Analytics page views are not a substitute.
  4. **SM-1.** Measured only by Story 12.6's moderated FR-45 protocol, never inferred from page views or these counts.
  5. **SM-3 to SM-6.**
     - SM-3 needs a per-Case country-law count from the country epic's producer. `basis_chosen` counts commands, not Cases.
     - SM-4 uses `locale_used` per Locale per ISO week.
     - SM-5 cannot be computed from `ticket_opened`/`ticket_first_reply` totals. Per-Ticket first-reply latency, the business-day calendar and its time zone are explicit handoffs to Epic 13.
     - SM-6 uses `api_call` + `mcp_call` per week and prefilled-link Cases.
  6. **SM-C2 gap.** FR-44 lists no delete or Undo event, so SM-C2 cannot be calculated today.
     - Proposal, not active: `tree_delete`, counted on a successful delete command, and `tree_delete_undone`, counted when an Undo reverses a delete. The Undo is linked through the Case's own undo stack, never through an id in the aggregate. Dimensions are day, Locale and country, with no dedup.
     - Owner decision: **open, not yet recorded.**
  7. **Handoff contracts**, one subsection each, giving registry trigger, dimensions, dedup and owner epic:
     - **Tickets (Epic 13).** `ticket_opened` after the Ticket commits. `ticket_first_reply` when the first owner reply is successfully sent (AD-24 first-reply time; it happens once per Ticket by construction).
     - **Country choices (Epic 14 / wave 2).** `basis_chosen` with `basis_kind=country` and the preset id. Open owner question: count per command or once per Case for SM-3.
     - **API/MCP (Epic 20).** `api_call`/`mcp_call` count admitted invocations. This is separate from AD-23 billable usage, which lives in `public_api` billing rows and excludes validation errors.
     - **Prefill (Epic 20).** `prefill_opened` (confirm page shown) is distinct from explicit POST redemption. Open owner questions: whether redemption gets its own event, and whether repeat opens or requests of the same link count each time.
     - Wave 1 stays releasable without any of these producers.
- **Drift test.** Every `EVENTS` code and its exact `trigger` sentence appear in `DICTIONARY.md`, and so do the phrases `baseline unavailable`, `not unique people` and `open, not yet recorded`.

**Never:**
- No change to `DailyCount`/`CaseMarker` fields, `record()`, the trigger sites, or the registry's statuses. No new wired event; SM-C2 events stay proposed only.
- No person-level drill-down, no export of markers, and no non-owner access.
- Never claim SM-1, SM-C2 or the SM-5 two-business-day target can be computed from the totals, and never invent an owner decision.
- No public or translated page, and no `.po` or `messages.ts` change.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Owner list | superuser GETs the `DailyCount` changelist, with rows | 200; rows listed; total shown | — |
| Filter | `?event=case_started&locale=ar` | only matching rows; total of those rows | — |
| Empty range | filter to a date with no rows | 200; "No recorded events for this selection."; no total figure | — |
| Anonymous | no login | redirect (302) to the admin login | — |
| Staff, not superuser | `is_staff` with the `view_dailycount` permission | 403; no metrics link on the admin index | — |
| Write attempt | superuser POSTs the add URL, or opens the change URL of a row | 403 | — |
| Markers | admin registry | `CaseMarker` not registered | — |

</intent-contract>

## Code Map

- `metrics/models.py` -- `DailyCount` (day, event, locale, country, basis_kind, basis_id, count) and `CaseMarker`. Read-only for this story.
- `metrics/events.py` -- `EVENTS` registry; `WIRED`/`PLANNED`, `DEDUP_*`, `owner_epic` for planned events. The dictionary mirrors it. Read-only.
- `metrics/record.py` -- trigger and dedup behaviour the dictionary describes (`started`, `first_preview` and `locale:<code>` markers, savepoint, failure log). Read-only.
- `metrics/tests.py` -- existing `RegistryTests`, `RecordTests`, `PurgeMarkersTests`. Add the admin and dictionary tests here.
- `mawareeth/urls.py:93` -- admin is mounted under `i18n_patterns` at `/<lang>/admin/`. Use `reverse('admin:metrics_dailycount_changelist')` in tests.
- `mawareeth/settings.py:199,263-264` -- `django.contrib.admin` installed and `APP_DIRS: True`, so the app template override is picked up.
- `calc/admin.py`, `user_auth/admin.py` -- the only existing admin registrations. There is no owner or staff helper to reuse.
- `_bmad-output/planning-artifacts/prds/prd-mawareeth-2026-11-16/prd.md:530-546,593-611` -- FR-44 and §8 SM-1 to SM-6, SM-C2 (source for the dictionary wording).
- `_bmad-output/planning-artifacts/architecture/architecture-mawareeth-2026-11-16/ARCHITECTURE-SPINE.md:214-262` -- AD-22 prefill (confirm page, POST-only redemption), AD-23 admission versus billable usage, AD-24 first-reply time.
- `_bmad-output/implementation-artifacts/spec-12-4-count-product-outcomes-in-privacy-safe-server-aggregates.md` -- owner decisions of 2026-12-01: autosave never counts, `locale_used` once per Case per Locale, marker table.
- `_bmad-output/implementation-artifacts/deferred-work.md` -- append the open owner questions.

## Tasks & Acceptance

**Execution:**
- [ ] `metrics/admin.py` -- `DailyCountAdmin` as specified (read-only, owner-only, filters, total in `changelist_view`) -- the owner measurement view.
- [ ] `metrics/templates/admin/metrics/dailycount/change_list.html` -- the empty-selection message and the total -- no fabricated baseline.
- [ ] `metrics/DICTIONARY.md` -- the seven sections -- the metric dictionary.
- [ ] `metrics/tests.py` -- `MeasurementAdminTests(TestCase)` covering every matrix row, plus `DictionaryTests(SimpleTestCase)` for the drift test -- regression guard.
- [ ] `_bmad-output/implementation-artifacts/deferred-work.md` -- add a Story 12.5 entry listing the open owner questions: SM-C2 events, SM-3 per-command or per-Case counting, prefill redemption event and repeat counting. Note that the admin strings are English-only -- keep them visible.

**Acceptance Criteria:**
- Given a superuser on `/en/admin/`, when the admin index renders, then a Metrics › Daily counts link exists. For a non-superuser staff user it does not.
- Given the `DailyCount` admin, when inspected, then no add, change, delete or action endpoint succeeds, and no row links anywhere.
- Given `metrics/DICTIONARY.md`, when `EVENTS` gains or rewords an event without a matching dictionary update, then the drift test fails.
- Given the dictionary, when read, then SM-1 is reserved to Story 12.6, SM-C2 shows the open owner decision, and SM-5 latency is handed to Epic 13.

## Spec Change Log

## Review Triage Log

### 2026-12-01 — Review pass
- Layers ran as ONE combined read-only `codex` call (Codex tier: standard; 16.6 kB diff). Patches (3 files) went to `codex`, which made no edits (Windows sandbox setup failed); the `gemini` fallback was blocked by the session permission classifier before it ran. Hermes/Qwen were not tried, to avoid working around that block with another unattended edit-mode CLI; the patches were applied by the step-03 sonnet implementation agent instead.
- verdicts: 18 findings — high 0, medium 1, low 15, false 2, maybe-false 0
- findings:
  - blind-hunter
    - `[low]` `[patch]` no way described to select a 90-day window in the admin — DICTIONARY.md now documents the `?day__gte=…&day__lt=…` (UTC) query.
    - `[low]` `[patch]` SM-2 undefined for zero starts, ratios above 100%, zero prior rate — DICTIONARY.md covers all three.
    - `[low]` `[patch]` "counted each time" contradicts once-per-Case dedup — rule reworded by dedup scope; "not unique people" kept.
    - `[low]` `[patch]` SM-6 prefilled-link Cases unclear while only opens are counted — DICTIONARY.md says that part is unavailable until a redemption event exists.
    - `[low]` `[patch]` drift test checks code and trigger independently — now asserts the exact row prefix per event.
    - `[low]` `[patch]` "no Case ids stored" contradicts `CaseMarker` — DICTIONARY.md separates aggregate rows (no ids) from the 30-day marker table.
  - edge-case-hunter
    - `[low]` `[patch]` "Today" date filter uses Asia/Riyadh while `day` is UTC — `UTCDateFieldListFilter` (super init inside `timezone.override(utc)`) plus `test_day_filter_uses_utc_dates`.
    - `[low]` `[reject]` empty Basis values render an unlabeled filter link — cosmetic, owner-only; a fix needs custom filter classes.
    - `[low]` `[reject]` total and rows read in separate queries can differ by a concurrent increment — negligible, self-corrects on reload; a snapshot transaction adds complexity.
    - `[low]` `[patch]` drift test passes with a shortened trigger — same fix as the blind-hunter drift row (exact row prefix).
  - verification-gap
    - `[medium]` `[patch]` admin tests use HTTP; CI runs with `DJANGO_ENV=production` (`SECURE_SSL_REDIRECT`) so they would get 301 — `secure=True` on every request; re-run with `SSL_REDIRECT=true`: 13 tests OK.
    - `[low]` `[patch]` rendered grid unasserted — owner and filtered tests assert `column-event`/`column-count` headers and row cells.
    - `[low]` `[patch]` country/Basis/date controls untested — `test_sidebar_filters_select_only_matching_rows` follows rendered links with distinct fixtures.
    - `[low]` `[patch]` total only tested on one page — `test_total_covers_the_whole_selection_on_every_page` (list_per_page 2, same total on p=1 and p=2).
    - `[low]` `[patch]` history route untested — write-endpoint test asserts 403 on `admin:metrics_dailycount_history`.
    - `[low]` `[patch]` Other: Today uses Riyadh date — same root cause and fix as the edge-case row.
  - intent-alignment
    - `[false]` `[reject]` the story asks for a recorded SM-C2 owner decision, the diff leaves it open — the epic rule (epic-12-context: owner-recorded decision records stay "open" until the owner records them; no AI or test may mark review complete) requires exactly this; the question is in deferred-work.md.
    - `[false]` `[reject]` producer-to-admin path not exercised — the admin reads the same `DailyCount` rows that Story 12.4's trigger tests already verify end to end; no separate path exists.
  - cross-story-contract: no contract shape changed (no finding).

## Design Notes

**Owner = active superuser.** The project has no owner role; superuser is the narrowest existing flag, and `is_staff` alone would let a future support helper (Epic 13) read business totals.

**Total in `changelist_view`:**
```python
def changelist_view(self, request, extra_context=None):
    response = super().changelist_view(request, extra_context)
    cl = getattr(response, 'context_data', {}).get('cl')
    if cl is not None:
        response.context_data['metrics_total'] = cl.queryset.aggregate(t=Sum('count'))['t'] or 0
    return response
```
The template shows the empty message when `cl.result_count == 0`, and the total otherwise.

## Verification

**Commands:**
- `uv run python manage.py makemigrations --check --dry-run` -- expected: no changes.
- `uv run python manage.py test metrics --noinput --keepdb --parallel 2 --exclude-tag slow` -- expected: pass.
- `git grep -nE "^(from|import) (engine|calc|presentation|api)" -- metrics/` -- expected: no output.
- `git diff --stat -- locale web` -- expected: no output.

## Auto Run Result

Status: done

**Summary.** Added an owner-only (active superuser), read-only Django admin view of `metrics.DailyCount`, filterable by UTC day, event, Locale, country, Basis kind and preset, with a selection total and a "No recorded events for this selection." empty state; `CaseMarker` stays unregistered. Added `metrics/DICTIONARY.md` (events, SM-2, baselines, SM-1, SM-3 to SM-6, SM-C2 gap, Epic 13/14/20 handoffs) guarded by a drift test against `metrics/events.py`.

**Files changed**
- `metrics/admin.py` -- `DailyCountAdmin` (read-only, owner-only, 403 on change/history, UTC date filter, total).
- `metrics/templates/admin/metrics/dailycount/change_list.html` -- empty message and total.
- `metrics/DICTIONARY.md` -- the metric dictionary.
- `metrics/tests.py` -- `MeasurementAdminTests` (11) and `DictionaryTests` (2).
- `_bmad-output/implementation-artifacts/deferred-work.md` -- open owner questions and the English-only admin strings.

**Review findings.** 18 findings: 14 patched (1 medium, 13 low), 0 deferred, 4 rejected (2 low: unlabeled empty Basis filter link -- cosmetic, needs custom filters; total/rows read in two queries -- negligible race; 2 false: SM-C2 decision must stay open per the epic rule; producer path already covered by Story 12.4 tests). Fallback: codex sandbox failure, gemini blocked by permissions, patches applied by the sonnet implementation agent.

**Follow-up review recommendation:** false (patched: high 0, medium 1, low 13).

**Verification (2026-12-01, PostgreSQL started with pg_ctl):** `makemigrations --check --dry-run` no changes; `test metrics --parallel 2 --exclude-tag slow` 33 tests OK (fresh test DB; the kept `--keepdb` clone was stale); `SSL_REDIRECT=true test metrics.tests.MeasurementAdminTests metrics.tests.DictionaryTests` 13 OK; no `engine|calc|presentation|api` import under `metrics/`; no diff under `locale` or `web`.

**Residual risks.**
- Anonymous admin requests go to `/accounts/login/` (the project's `LOGIN_URL` via its login-required middleware), not Django's admin login; access is still denied.
- The SM-C2, SM-3 counting and prefill-redemption owner decisions are open (deferred-work.md).
- Owner-only admin strings are English-only.
