# Metric dictionary

What each daily count means, how to read the success metrics from them, and what they cannot answer. Kept in step with `metrics/events.py` by `metrics.tests.DictionaryTests`. Read the counts in the Django admin (Metrics, Daily counts), owner only.

## 1. Events

| Code | Trigger | Dimensions | Dedup scope | Status | Owner epic |
|------|---------|------------|-------------|--------|------------|
| `case_started` | A new Case is created and the request answers 201. Opening a saved Case does not count. | day, locale, country | once per Case | wired | Epic 12 (Story 12.4) |
| `first_preview_with_shares` | The first preview of a started Case that answers 200 with status available. | day, locale, country | once per Case | wired | Epic 12 (Story 12.4) |
| `full_results_opened` | A preview requested by the results page (view=results) answers 200 with status available. | day, locale, country | none (every success counts) | wired | Epic 12 (Story 12.4) |
| `pdf_downloaded` | A draft, shared or received report answers 200 with the PDF. | day, locale, country | none (every success counts) | wired | Epic 12 (Story 12.4) |
| `case_saved` | A Case is saved by the person (200/201, or a new Saved case after a conflict). Autosave never counts. | day, locale, country | none (every success counts) | wired | Epic 12 (Story 12.4) |
| `basis_chosen` | A set_basis command succeeds. The kind and value come from the new Basis: a school code, a preset id, or compare with no value. | day, locale, country, basis_kind, basis_id | none (every success counts) | wired | Epic 12 (Story 12.4) |
| `locale_used` | The first available preview of a started Case in a Locale; once per Case per Locale. | day, locale, country | once per Case per Locale | wired | Epic 12 (Story 12.4) |
| `ticket_opened` | A support Ticket is opened. | day, locale, country | none (every success counts) | planned | Epic 13 |
| `ticket_first_reply` | The first staff reply is sent on a Ticket. | day, locale, country | none (every success counts) | planned | Epic 13 |
| `api_call` | A public API call is admitted (counted apart from billable usage). | day, locale, country | none (every success counts) | wired | Epic 20 (Story 20.3) |
| `mcp_call` | An MCP tool call is admitted (counted apart from billable usage). | day, locale, country | none (every success counts) | wired | Epic 20 (Story 20.5) |
| `prefill_opened` | A prefilled link's confirm page is first shown or, failing that, the link is redeemed; once per link. | day, locale, country | none here (once per link, marked on the token row) | wired | Epic 20 (Story 20.4) |

Rules:

- Counts are UTC-day totals of events, not unique people. Events with dedup `none` count each success. Once-per-Case events count once per Case, so a person with several Cases still counts several times. None of them count people.
- The aggregate rows hold no names, family data, IP, user, session, API key or Case ids, and no cookies. They hold only the UTC day, event, Locale, country, and the Basis kind and preset where relevant. Separately, the dedup marker table keeps a random Case id and a marker name for 30 days (purged by `purge_metric_markers`). It is never joined to the aggregates, never logged and not shown in the admin.
- `case_saved` excludes autosave. Only a save by the person counts.
- `basis_chosen` counts each successful command, so one Case can count more than once.
- A planned event has no producer yet, so its count is absent, not zero.
- The deploy capacity check (`capacity_check`, run before every route switch) never counts: its requests are excluded in `metrics.record.counted`. Before that fix, the deploy test of 2026-12-01 and its re-run on 2026-12-02 each added 8 `case_started`, 7 `first_preview_with_shares`, 7 `locale_used`, 3 `case_saved` and 2 `basis_chosen` (hanbali), all `ar`/`unknown`. Those rows were deleted from production on 2026-12-02, after a backup of both metrics tables.

## 2. SM-2 (completion)

Completion = sum of `first_preview_with_shares` divided by sum of `case_started`, over the same UTC-day window. Both are counted once per Case, but a Case started near a window edge may reach its preview in the next window, so this is a window ratio, not a cohort. A Case opened from Saved cases counts in neither.

- A window with zero `case_started` has no defined rate. Report "no starts", not 0% or 100%.
- A window ratio can exceed 100%, because previews can belong to Cases started in an earlier window.
- The relative rise is undefined when the earlier rate is zero or its baseline is unavailable.

To select a 90-day window in the admin, open the Daily counts page with the URL query `?day__gte=YYYY-MM-DD&day__lt=YYYY-MM-DD` (UTC dates), combined with the event filter, for example `&event=case_started`.

The target is a 20% relative rise, comparing the 90 days after a wave ships with the 90 days before it.

## 3. Baselines

Counting began with the Story 12.4 release, inside wave 1. There is no pre-release baseline for wave 1, nor for any metric before its producer exists. Write it as "baseline unavailable", never as zero. The Cloudflare Web Analytics page views are not a substitute.

## 4. SM-1

SM-1 is measured only by Story 12.6's moderated FR-45 protocol, never inferred from page views or these counts. The pack and its owner guide are in `metrics/usability/README.md`.

## 5. SM-3 to SM-6

- **SM-3.** Needs a per-Case country-law count from the country epic's producer. `basis_chosen` counts commands, not Cases.
- **SM-4.** Uses `locale_used` per Locale per ISO week.
- **SM-5.** Cannot be computed from `ticket_opened` and `ticket_first_reply` totals. Per-Ticket first-reply latency, the business-day calendar and its time zone are explicit handoffs to Epic 13. The two-business-day target cannot be checked from the totals.
- **SM-6.** Uses `api_call` plus `mcp_call` per week, and Cases opened from prefilled links. Redemption has no event of its own, so the prefilled-link Cases part is unavailable: `prefill_opened` counts links opened, not Cases.

## 6. SM-C2 gap

FR-44 lists no delete or Undo event, so SM-C2 cannot be calculated today.

Proposal, not active:

- `tree_delete`, counted on a successful delete command.
- `tree_delete_undone`, counted when an Undo reverses a delete. The Undo is linked through the Case's own undo stack, never through an id in the aggregate.
- Dimensions are day, Locale and country, with no dedup.

Owner decision: open, not yet recorded.

## 7. Handoff contracts

Wave 1 stays releasable without any of these producers.

### Tickets (Epic 13)

- `ticket_opened`: A support Ticket is opened. Counted after the Ticket commits. Dimensions: day, locale, country. No dedup. Owner epic 13.
- `ticket_first_reply`: The first staff reply is sent on a Ticket. Counted when the first owner reply is successfully sent (AD-24 first-reply time); it happens once per Ticket by construction. Dimensions: day, locale, country. Owner epic 13.

### Country choices (Epic 14 / wave 2)

`basis_chosen` with `basis_kind=country` and the preset id. Dimensions: day, locale, country, basis_kind, basis_id. No dedup. Open owner question: count per command or once per Case for SM-3.

### API/MCP (Epic 20)

`api_call` and `mcp_call` count admitted invocations. Dimensions: day, locale, country. No dedup. Owner epic 20. This is separate from AD-23 billable usage, which lives in `public_api` billing rows and excludes validation errors.

`api_call` is wired (Story 20.3): each request to `calculate/`, `relationships/`, `bases/` or `openapi.json` that admission lets through counts once, refusals included; validation errors, 429s and 503s from the counter store do not. Locale: the calculation's; for a list the one asked for (none is `en`, `all` is `unknown`); for the document `en`.

`mcp_call` is wired (Story 20.5): each MCP tool call that admission lets through counts once, refusals included, and never as `api_call`; each call of a batch counts. `server/discover`, `initialize`, `ping`, `tools/list`, notifications, invalid calls, 429s and 503s from the counter store do not count. All served MCP revisions count alike, and neither the revision nor the client is recorded. Locale: as for `api_call`.

The load run (`public_api_load`, Story 20.8) is not use of the product: it counts under the country `BV`, which has no inhabitants, and removes its own `api_call` and `mcp_call` counts when it ends.

### Prefill (Epic 20)

`prefill_opened` is wired (Story 20.4). It is counted once per link: when its confirm page is first shown or, failing that, when it is redeemed (AD-22). Repeat opens of one link are marked on the token row (`opened_at`), never by an id in the counts. Redemption has no event of its own, and opening a link counts no `case_started`, like opening a Saved case. Locale: the one of the calculation. Country: that of the request that was counted. Dimensions: day, locale, country. Owner epic 20.
