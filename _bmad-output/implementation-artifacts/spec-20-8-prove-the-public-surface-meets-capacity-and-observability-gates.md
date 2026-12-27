---
title: 'Story 20.8: Prove the public surface meets capacity and observability gates'
type: 'feature'
created: '2026-12-27'
status: 'in-review'
baseline_revision: 'e512abfb354b93be85a7c287517a791920946e5c'
review_loop_iteration: 0
followup_review_recommended: true
context: ['{project-root}/_bmad-output/implementation-artifacts/epic-20-context.md', '{project-root}/AGENTS.md']
warnings: ['oversized']
deferred:
  - summary: >-
      Archive the API key revocation export (and the support deletion export) with the host state in the off-site backup.
    evidence: |-
      `monitor.sh clear-sessions` writes both only to the host's state directory, and `deploy/backup.sh` does not
      archive them. After the loss of a host, a key revoked after the chosen backup works again until the operator
      revokes it by hand (restore step 9 says so). True since Story 20.6.
    location: >-
      deploy/backup.sh, host-state.tar
    severity: medium
---

<intent-contract>

## Intent

**Problem:** Nothing measures the public API and MCP server under load, a stalled counter store makes a request hang, no metric or alert covers the public endpoints or the prefill cleanup, and the restore runbook cannot be followed as written (its step 8 deploy refuses while the timers it stopped are inactive). Wave 4 has no recorded gates beyond the connector run.

**Approach:** Bound every store call of a public request. Add a load command that drives both slots over HTTP and proves latency, exact counters, bounded lock waits, the 503 on a stall and an empty data scan. Publish metrics from the redacted log lines with alerts and drills. Repair and extend the restore runbook. List every gate in the wave-4 checklist, with the host runs left pending for the owner.

## Boundaries & Constraints

**Always:**
- A store call of a public request (key lookup, admission, event count, prefill token, usage) waits at most `PUBLIC_API_STORE_TIMEOUT_MS = 500` (a plain constant in settings) for a lock or a statement. Stalled admission, key lookup or usage answers 503; a stalled event count or token write keeps the answer, as today. Limits are transaction-local, and are skipped inside an outer transaction, which they would outlive.
- A canceled statement must not put its text (family data, hashes) into the PostgreSQL log: in the same transaction set `log_min_error_statement` to `panic` when the role is a superuser, without failing when it is not.
- Log lines and metric labels hold only fixed codes: endpoint, outcome class, latency bucket. Never a key, IP, name, token or free text; a log line is parsed only when the whole line matches the logger's own format.
- The load command cleans up after itself, also on failure: its windows, tokens, keys, usage and event counts. It never changes another caller's rows and locks only rows it made itself. A real client's limits and counts are unaffected.
- A load result says where it ran (`--label`), which release each target reported, and is a pass only when every gate passed.
- Wave-4 gates that need the shared host with both slots, a restored test host, the operator's inbox or the hosted connectors stay `pending`, each with exact steps and who runs it. A local result is recorded only as local, in its own table, and never as the gate's result.
- After a restore a revoked key gets 401 (owner decision of 2026-11-16; the story line about the free limit is superseded).

**Never:** Loading, connecting to or changing production or the shared host; running the load command from `release.sh`; a header or setting that lets a request skip limits or counts; a new table or a database write per request for metrics; changing Contact's limits or timeouts; storing or printing a raw key or token; new or changed user-facing text; editing `sprint-status.yaml`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Admission row locked by another transaction | API and MCP request of that caller | 503 `unavailable` in under 1 s, no engine work | nothing counted; the next request after release is 200 |
| Key row, or usage row, stalled | keyed calculation | 503 in under 1 s | not billed |
| Event count or token insert stalled | calculation | 200; count missing, or `case_link: null` | logged by type only |
| Load run, all well | two targets on one release | JSON with each gate `passed: true`, exit 0, no row of its own left | |
| A gate misses | p95 of any group at or over 1000 ms, a wrong total, a hit in the scan | that gate `passed: false`, its name printed, exit 1 | rows still removed |
| Load cannot be trusted | target unreachable, public API off, targets report different releases or another release than the command's, unexpected status or body | exit 2 with the cause, no result file | rows still removed |
| Metrics timer, log lines present | last 15 minutes of both slots' logs | counts by endpoint and outcome class, latency buckets by endpoint, last-success time | |
| Forged or foreign log text | access-log line quoting `public_api outcome=...`, old-format line | not counted | |
| Metrics command fails or prints an unknown line | | previous file unchanged, unit fails, stale alert in 30 min | |
| Prefill cleanup | succeeds / fails | time and deleted count published / old time stays, unit fails | stale alert after 36 h |
| Every daily cleanup command slow | each uses its own full timeout | the unit deadline is longer than their sum | three failed starts still end in `failed` |
| Restore, runbook followed | data rollback with timers stopped | app starts without Caddy, checks and replays run, then Caddy and timers | |
| Restored database pins a preset version the image lacks | Saved case or prefill row | `restore_check` fails and names `id@version` | |

</intent-contract>

## Code Map

- `metrics/admission.py` `admit()` -- shared with Contact (`support`), so the limit is an optional argument; put the reusable `bounded(timeout_ms)` context manager here (one transaction, `SET LOCAL lock_timeout`/`statement_timeout`, the conditional `log_min_error_statement`). Skip pattern for an outer transaction and non-PostgreSQL: `mawareeth/ops_views.py` `_readiness_checks`. Statements must start with `SET`, because `test_admission.py` counts SELECT/INSERT statements (psycopg2 2.9, client-side binding, several statements in one execute are allowed).
- `metrics/record.py` `record()` / `_write()` -- event count on commit; swallows `DatabaseError`. Optional timeout argument, unchanged for other callers.
- `public_api/admission.py` `_key`, `admit`, `bill`; `public_api/keys.py` `find`, `record_usage`; `public_api/prefill.py` `issue`/`link` -- the five store calls.
- `public_api/views.py` -- `CalculateView.post` logs `public_api outcome=%s status=%d latency_ms=%d heirs=%s`; `_log` for lists and the document. Add `endpoint=calculate|relationships|bases|openapi` before `outcome`. `public_api/mcp.py` `_log` writes `public_api mcp tool=... outcome=... status=... latency_ms=... heirs=...`: keep it. Tests on the format: `test_calculate.py:268`, `test_lists.py:197`, `test_mcp.py:517`. Log format: `LOGGING` "verbose" in `mawareeth/settings.py` (`[LEVEL] asctime name: message`).
- `api/capacity.py` -- existing in-process harness: reuse `stats`, `SetupError` and the answering idea of `build_country`; leave its behavior alone. `engine.facts.passing_answer`; `country_offsets` answers `questions`/`offsets` of a `facts_required` body.
- `public_api/request.py` -- bounds (50 Heir entries over every estate, 2 deaths); `public_api/tests/base.py`, `test_mcp.py:18-60` -- request bodies and MCP headers. `presets.registry.choices()` -- live versions (`.preset` dict).
- Client address: `ClientIdent` reads `X-Forwarded-For` ("client, cloudflare"); the country is `X-Mawareeth-Country` (`metrics/record.py`). Gunicorn is reachable inside the Compose network as `app-blue:8000` and `app-green:8000`; send the site's Host and `X-Forwarded-Proto: https`. `/health/release/` names version and commit.
- `deploy/monitor.sh` -- `cmd_clear_sessions` (8 container commands, each up to `sessions_timeout + 30`), `sessions_service_content` (`TimeoutStartSec` = timeout + 120, `StartLimitIntervalSec=7200`, burst 3, restart after 900 s), `cmd_support_outbox` + `support_metrics_valid` + `support_service_content` (the pattern for the new unit), `support_drill_content` / `cmd_support_drill`, `cmd_install`, usage text and header comment. Tests: `deploy/tests/test_monitor.sh` (docker stub ~1800, install assertions, promtool tests, static rule/runbook checks).
- `deploy/release.sh` `host_timers` and `deploy/tests/test_release.sh` ~809-820. `deploy/runtime.sh` `runtime_up` and its dispatch.
- `deploy/monitoring/mawareeth-alerts.yml` -- every rule has `project`, `severity`, and a `runbook` anchor in `deploy/README.md`.
- `deploy/README.md` -- Manual restore runbook (~539-645), host setup and Support metrics/drill (~713-917), runbooks (~949), Capacity evidence (~1318). Only one slot runs outside a deploy; the idle slot's container holds the previous release.
- `api/management/commands/restore_check.py`, `mawareeth/release_gates.py` `catalogs()`, `api/snapshots.py` `decode`, `api/test_release_restore_checks.py`.
- `_bmad-output/implementation-artifacts/wave-4-checklist.md` -- holds the pending connector gate; its log table quotes line starts.

## Tasks & Acceptance

**Execution:**
- `mawareeth/settings.py`, `metrics/admission.py`, `metrics/record.py`, `public_api/{admission,keys,prefill}.py` -- the bounded store calls.
- `public_api/{views,mcp}.py` -- the `endpoint` field.
- `public_api/log_metrics.py`, `public_api/management/commands/public_api_metrics.py` -- read container log lines from stdin (no database) and print Prometheus text: `mawareeth_public_api_requests_last_15m{endpoint,outcome}` and `mawareeth_public_api_latency_last_15m{endpoint,bucket}`, every combination, zeros included. Endpoints: the four and `mcp`. Outcomes: `ok`, `refused`, `invalid`, `limited`, `revoked`, `unavailable` (any 5xx). Buckets: `le_100`, `le_250`, `le_500`, `le_1000`, `gt_1000`.
- `public_api/load.py`, `public_api/management/commands/public_api_load.py` -- options `--target URL` (at least two), `--label` (required), `--samples` (default 20 for each group), `--concurrency` (default 4), `--json PATH`. Groups: {keyless API, keyed API, keyless MCP} x {50 Heirs; 50 Heirs of which some in 2 later deaths} x {compare, one School, the largest live preset (most preset data)}, plus one 50-Heir group for each other live preset. Requests alternate between the targets, ask for the Case link, carry a fixed sentinel in names and person ids, and each answer must equal the in-process calculation. Keyless requests use synthetic addresses from 198.18.0.0/15, none over the limit in this phase. Gates:
  - `latency`: p95 of every group under 1000 ms (client-side, connection included);
  - `admission`: windows and event counts equal the requests admitted; then one address and one small-quota key each send 20 more than their limit concurrently to both targets, API and MCP mixed, and exactly the limit is admitted. This part starts only with a minute or more left in the hourly window;
  - `usage`: the key's usage equals its answered calculations;
  - `lock_wait`: the longest lock wait on these tables, sampled from `pg_stat_activity`, is under 500 ms and no request of the timed phase got 503;
  - `stall`: with the run's own window row, then its own usage row, locked, each target answers 503 in under 1000 ms, and 200 after release;
  - `database_scan`: no table holds the sentinel, a raw key, a raw token or a synthetic address.
  Event counts are kept apart from real ones by the country header of an uninhabited territory (`BV`), whose `api_call`/`mcp_call` rows of the run's days it deletes. It first removes what a killed run left (its keys are marked in `contact_reference`). Beside the result it writes `PATH.hashes`: SHA-256 of each token and key it used.
- `public_api/management/commands/public_api_scan_logs.py` -- reads logs from stdin with `--hashes PATH`; counts lines with the sentinel, anything shaped like a key, a prefill URL with its token, or a value whose hash is listed; prints counts and line numbers, never the text; exit 1 on a hit, 2 when the input holds no public API line.
- `deploy/monitor.sh`, `deploy/tests/test_monitor.sh` -- `public-api-metrics`: pipe `docker logs --since 15m` of each running slot into `public_api_metrics` in the active slot, validate every line, write `mawareeth-public-api.prom` with a last-success time; its 5-minute service and timer; `clear-sessions` publishes `mawareeth-prefill-cleanup.prom` (last-success time, tokens deleted); the unit deadline and start limit from the number of commands; drill conditions `apierrors`, `apilimit`, `prefillcleanup`.
- `deploy/monitoring/mawareeth-alerts.yml` -- `MawareethPublicApiUnavailable` (5 or more in 15 minutes, for 5m), `MawareethPublicApiOverLimit` (100 or more in 15 minutes, for 30m), `MawareethPublicApiMetricsStale` (30m, also absent), `MawareethPrefillCleanupStale` (36h), with promtool tests beside the existing ones.
- `deploy/release.sh`, `deploy/tests/test_release.sh` -- the new timer in `host_timers`.
- `deploy/runtime.sh` and its test -- `up --no-edge`: PostgreSQL and the active slot, not Caddy, without waiting for readiness (a restored schema may need `migrate` first).
- `mawareeth/release_files.py` -- standard library only, `python -m mawareeth.release_files` prints the counts and one SHA-256 over the preset versions with checklists, `i18n` data and compiled `locale` catalogs. `restore_check` prints the same line, fails on a pinned preset version the image cannot resolve, and fails without a live preset.
- `deploy/README.md` -- the runbook steps (below), metrics, drills, alert runbooks, the load run with both slots, the cleanup deadline, the new timer wherever timers are listed.
- `public_api/tests/test_store_limits.py`, `test_log_metrics.py`, `test_load.py` (live server, few samples), `api/test_release_restore_checks.py` and the existing format tests -- the matrix rows.
- `wave-4-checklist.md` -- one table of gates (capacity and exactness on the shared host, alert drill, restore rehearsal, log and database scan, connector acceptance), each with who runs it, exact commands, pass condition and `pending`; "Wave 4 does not ship while any gate is not a pass"; a separate local table for this story's own runs. Update the outcome table where log lines changed.
- `metrics/DICTIONARY.md` -- the load run removes its own counts.

**Acceptance Criteria:**
- Given two local server processes on one scratch database, when `public_api_load` runs with a small sample, then it exits 0 with every gate passed, and the database holds none of its rows.
- Given a key revoked after the backup, when the replay has run, then API and MCP calls with it answer 401.
- Given the drill for each new condition, when it starts, then the series it writes satisfies its alert's expression with the `project: mawareeth` route labels.
- Given the restore runbook, when it is read in order, then no step needs a timer or an edge that an earlier step stopped, and traffic opens only after both replays and `restore_check` pass.
- Given the checklist, when the owner opens it, then every shared-host, restore, inbox and connector gate is `pending`.

## Spec Change Log

## Review Triage Log

### 2026-12-27 — Review pass
- verdicts: 109 findings — high 2, medium 34, low 66, false 7, maybe-false 0
- layers: one combined read-only `codex` review of all five; cross-story-contract reported "No contract shape changed" and no finding
- found by the author in the same pass and patched: the run's stall phase would itself fire `MawareethPublicApiUnavailable`, now said in the README and the checklist; the rehearsal did not say to copy the revocation export to the test host
- findings:
  - `[medium]` `[patch]` blind-hunter: a 429 in the timed phase counts as a fast sample — a group now passes only when every request in it was answered 200
  - `[low]` `[patch]` blind-hunter: two URLs of one server satisfy the two-target check — a target may now be only scheme, host and port; two names for one container remain possible, but the documented commands name both slots
  - `[medium]` `[patch]` blind-hunter: the comparison drops the Case link unchecked — one regular expression now requires a 43-character token at the end of the link, and the run checks that each token has its row
  - `[low]` `[reject]` blind-hunter: any 429 or 503 body is accepted — requests go straight to gunicorn with no proxy between, and the stall gate also needs 200 after release; the bodies are tested in `test_store_limits.py` and `test_admission.py`
  - `[low]` `[reject]` blind-hunter: usage and admission are judged before the stall phase — `test_store_limits.py` proves that a stalled usage row is not billed; the story asks for the totals of the concurrent phases
  - `[medium]` `[patch]` blind-hunter: lock sampling stops before the burst — the burst is now sampled too
  - `[low]` `[reject]` blind-hunter: the sampler counts time since the statement started — it can only overstate a wait, and these statements touch one row
  - `[low]` `[reject]` blind-hunter: cleanup deletes every BV count — Bouvet Island is uninhabited, so its rows can only be a run's; the design is stated in the module, the README and `metrics/DICTIONARY.md`
  - `[low]` `[reject]` blind-hunter: leftover cleanup rests on an address range and a marker — 198.18.0.0/15 is reserved for benchmarking and never routed, and only this command writes the marker
  - `[low]` `[patch]` blind-hunter: a failed hash write or a lost response leaves rows — keys and tokens are now registered for removal before the file is written; a token whose response is lost cannot be known, expires in 7 days, and the README says so
  - `[low]` `[reject]` blind-hunter: the scan misses a family stored without the sentinel — names, ids and the raw values are what must not be stored; the name-free family of a prefill row is stored by design
  - `[medium]` `[patch]` blind-hunter: an empty or malformed hashes file is accepted — the command now exits 2 for it
  - `[low]` `[patch]` blind-hunter: a listed token inside a longer value is missed — every position of a longer run is hashed
  - `[low]` `[reject]` blind-hunter: 55 samples are counted, not compared — the exporter builds them from a dictionary, so a duplicate cannot occur
  - `[low]` `[reject]` blind-hunter: a stopped slot takes its last minutes out of the counts — documented in the README; the new slot has the traffic within one run
  - `[low]` `[reject]` blind-hunter: the prefill cleanup alert needs an existing series — a failing or missing first run fails the unit and fires `MawareethSystemdUnitFailed`; an absent rule would fire on every host for up to a day after this release
  - `[medium]` `[patch]` blind-hunter: the bootstrap restore opens the edge for a moment — the restored data is not there yet, but a visitor could use a site about to be emptied; step 6 now says to keep DNS or the cloud firewall closed until step 10
  - `[medium]` `[patch]` blind-hunter: the edge opens even after a failed backup gate — `runtime.sh up` is now chained to the gate
  - `[medium]` `[patch]` blind-hunter: a failing log reader can yield a clean scan — both procedures now set `pipefail` and print the exit status; the pass condition is `exit 0`
  - `[high]` `[patch]` blind-hunter: the rehearsal has no isolation from production — restored data on a host with production credentials could send real Support emails and write to the production backup repository; the checklist now blocks SMTP, uses its own `runtime.env`, no timers and no backup, and destroys the host. The key on the command line is a revoked test key
  - `[low]` `[patch]` edge-case-hunter: targets that differ only by path — targets with a path are refused
  - `[low]` `[patch]` edge-case-hunter: a target with credentials, query or another scheme — refused by the same check
  - `[false]` `[reject]` edge-case-hunter: a release answer other than 200 counts — the body must name the same version, release and commit, which only the release view writes
  - `[low]` `[reject]` edge-case-hunter: a free limit smaller than the number of targets — the default is 60; the run then exits 2, it does not pass
  - `[low]` `[reject]` edge-case-hunter: a free limit of 1 — the run fails, it does not pass; not a limit anyone sets
  - `[medium]` `[patch]` edge-case-hunter: a timed 429 is a latency sample — a group now passes only when every request in it was answered 200
  - `[low]` `[reject]` edge-case-hunter: a proxy error can stand for the expected status — as above: there is no proxy between
  - `[low]` `[reject]` edge-case-hunter: MCP id and text are not compared — `test_mcp.py` covers them; the run compares the calculation
  - `[medium]` `[patch]` edge-case-hunter: a Case link without a valid token passes — one regular expression now requires a 43-character token at the end of the link, and the run checks that each token has its row
  - `[low]` `[patch]` edge-case-hunter: a key survives a failed hash write — the key is registered before the write; tested
  - `[low]` `[patch]` edge-case-hunter: a token survives a lost response — it cannot be known to the client; documented, it expires in 7 days
  - `[low]` `[patch]` edge-case-hunter: a token survives a failed hash write — registered before the write; tested
  - `[low]` `[reject]` edge-case-hunter: a server keeps writing after a client timeout — needs a request over 30 s against a 500 ms store limit; what it leaves expires
  - `[low]` `[reject]` edge-case-hunter: the burst crosses the hour — it starts with a minute or more left and sends about 110 small requests
  - `[low]` `[reject]` edge-case-hunter: a six-digit free limit — not a limit this service uses
  - `[false]` `[reject]` edge-case-hunter: the stall warm-up status is ignored — without its row nothing is locked and the probe fails; a probe also needs 200 after release
  - `[low]` `[reject]` edge-case-hunter: wrong hours or months cancel out in totals — `test_admission.py` and `test_keys.py` check the stored window and month
  - `[low]` `[reject]` edge-case-hunter: cleanup deletes other BV counts — Bouvet Island is uninhabited, so its rows can only be a run's; the design is stated in the module, the README and `metrics/DICTIONARY.md`
  - `[low]` `[reject]` edge-case-hunter: a failed preflight deletes BV counts — Bouvet Island is uninhabited, so its rows can only be a run's; the design is stated in the module, the README and `metrics/DICTIONARY.md`
  - `[low]` `[reject]` edge-case-hunter: an ordinary key with both markers — only this command writes the marker text in both fields
  - `[low]` `[reject]` edge-case-hunter: a foreign hash in the hashes file — the operator would have to put it there
  - `[low]` `[reject]` edge-case-hunter: synthetic windows without a run — that range is never routed
  - `[low]` `[patch]` edge-case-hunter: temporary tables break the scan — temporary schemas are left out, as in `backup.sh`
  - `[low]` `[reject]` edge-case-hunter: an exclusive lock blocks the scan — the operator sees the command stop; nothing else waits on it
  - `[low]` `[reject]` edge-case-hunter: execution time counts as lock wait — as above: it can only overstate
  - `[low]` `[reject]` edge-case-hunter: other traffic counts in the lock gate — it is the same table and the same budget; the run is in a quiet hour
  - `[low]` `[reject]` edge-case-hunter: the sampler query hangs — a database that does not answer fails the timed requests as well
  - `[low]` `[reject]` edge-case-hunter: a second run removes the first one's result — both would have to use one path; the operator runs one
  - `[low]` `[reject]` edge-case-hunter: a failed write leaves part of a result — the exit status is 2 and the file does not parse
  - `[medium]` `[patch]` edge-case-hunter: a bad hashes file is accepted — exits 2 now
  - `[low]` `[reject]` edge-case-hunter: text that quotes the logger prefix — the input is the containers' own logs of the run
  - `[low]` `[patch]` edge-case-hunter: a token inside a longer string — found now; tested
  - `[low]` `[reject]` edge-case-hunter: a duplicate sample — as above
  - `[low]` `[reject]` edge-case-hunter: the slots change during collection — the next run, 5 minutes later, is right
  - `[false]` `[reject]` edge-case-hunter: conflicting purge counts — the command prints one line
  - `[low]` `[reject]` edge-case-hunter: the cleanup series never appears — as above: the failed unit alerts
  - `[low]` `[reject]` edge-case-hunter: `up --no-edge` while Caddy runs — steps 0, 1 and 6 stop it, and the option only says that it does not start it
  - `[low]` `[patch]` edge-case-hunter: step 6 needs the manifest exported — step 6 now says to export it first
  - `[medium]` `[patch]` edge-case-hunter: the edge opens after a failed backup — chained
  - `[medium]` `[defer]` edge-case-hunter: a rebuilt host lacks the revocation export — since Story 20.6 the export lives only on the host; step 9 tells the operator to revoke such keys again by hand
  - `[medium]` `[patch]` edge-case-hunter: log collection fails part way — `pipefail`
  - `[low]` `[patch]` edge-case-hunter: the idle slot is still starting — the run exits 2; both procedures now say to run it again
  - `[false]` `[reject]` edge-case-hunter: the test goes on without its lock — the request would then answer 200 and the test fail
  - `[low]` `[patch]` edge-case-hunter: "3 starts in 2 hours" is left in two places — both corrected
  - `[false]` `[reject]` edge-case-hunter: claim: MCP lines have no endpoint field — the spec keeps the MCP line; the parser and the checklist name both forms
  - `[low]` `[patch]` edge-case-hunter: claim: both slots served — same fix as the target check
  - `[medium]` `[patch]` edge-case-hunter: claim: every answer equals the calculation — a group now passes only when every request in it was answered 200; one regular expression now requires a 43-character token at the end of the link, and the run checks that each token has its row
  - `[medium]` `[patch]` edge-case-hunter: claim: lock waits under concurrency — the burst is sampled
  - `[low]` `[reject]` edge-case-hunter: claim: usage equals answers — as above
  - `[low]` `[patch]` edge-case-hunter: claim: everything a killed run left is removed — the README names the exception
  - `[low]` `[reject]` edge-case-hunter: claim: only its own counts — Bouvet Island is uninhabited, so its rows can only be a run's; the design is stated in the module, the README and `metrics/DICTIONARY.md`
  - `[low]` `[patch]` edge-case-hunter: claim: any listed value is found — fixed as above
  - `[medium]` `[patch]` edge-case-hunter: claim: traffic opens only after the checks — step 6 now says to keep visitors out
  - `[false]` `[reject]` edge-case-hunter: claim: the commands need the compose file — `docker compose -p` finds existing containers by their labels for `start`, `exec`, `logs`, `cp` and `stop`; the runbooks already rely on it
  - `[medium]` `[patch]` verification-gap: the workload can shrink unnoticed — `GroupTests` pins the groups, 50 Heirs, 2 deaths and the largest preset; the run test pins the samples
  - `[medium]` `[patch]` verification-gap: the 1000 ms limit is not pinned — pinned, with p95 on both sides of it
  - `[medium]` `[patch]` verification-gap: wrong totals are not tested — `test_each_wrong_total_misses_its_gate`
  - `[medium]` `[patch]` verification-gap: the sampler is not tested — `test_the_sampler_sees_a_wait_for_a_counter_row`
  - `[medium]` `[patch]` verification-gap: failing stall probes are not tested — `test_each_failed_stall_condition_misses_the_probe`
  - `[medium]` `[patch]` verification-gap: the database scan test uses the sentinel only — each forbidden value is now tested alone
  - `[medium]` `[patch]` verification-gap: cleanup is tested only after good responses — failed hash writes at a key and at a token are tested; a lost response is documented
  - `[medium]` `[patch]` verification-gap: the hashes file is never scanned with — a run's own file must find its token, bare and inside a longer value
  - `[medium]` `[patch]` verification-gap: endpoint names can drift from the parser — `EndpointTests` passes each endpoint's real line to the parser
  - `[medium]` `[patch]` verification-gap: the exporter and the shell check use separate text — the Python output is pinned to the text the shell test accepts
  - `[medium]` `[patch]` verification-gap: the release digest is tested on one category — one change in each category
  - `[medium]` `[patch]` verification-gap: the 500 ms default is not pinned — pinned
  - `[medium]` `[patch]` verification-gap: other: a timed 429 — a group now passes only when every request in it was answered 200
  - `[medium]` `[patch]` verification-gap: other: sampling ends before the burst — sampled
  - `[low]` `[reject]` verification-gap: other: verdicts precede the stall calls — as above
  - `[low]` `[reject]` verification-gap: other: BV rows — Bouvet Island is uninhabited, so its rows can only be a run's; the design is stated in the module, the README and `metrics/DICTIONARY.md`
  - `[low]` `[reject]` verification-gap: other: a stalled billing leaves an undelivered prefill row — it holds no name, nobody has the link, and the daily run deletes it after 7 days; writing it later would delay every answer
  - `[low]` `[reject]` verification-gap: other: a repeated series — as above
  - `[low]` `[reject]` verification-gap: other: a missing cleanup series — as above
  - `[medium]` `[patch]` verification-gap: other: the log scan can pass without evidence — the hashes are checked
  - `[low]` `[patch]` intent-alignment: two-slot evidence rests on URLs — targets checked; the gate itself stays pending for the shared host
  - `[low]` `[reject]` intent-alignment: the edge and the connectors are outside the measured time — AD-27 sets the budget at the application; the connector gate covers the rest
  - `[medium]` `[patch]` intent-alignment: successful calculations with prefill writes — fixed as above
  - `[low]` `[reject]` intent-alignment: exactness stops before the stall phase — as above
  - `[medium]` `[patch]` intent-alignment: lock waits leave out the burst — sampled
  - `[low]` `[reject]` intent-alignment: a frozen PostgreSQL is outside the bound — documented; a server that is frozen cannot cancel its own statement
  - `[low]` `[reject]` intent-alignment: 405 and 406 write no outcome line — they do no work and are in the access log
  - `[low]` `[reject]` intent-alignment: a batch counts each message — documented; one unit is one message
  - `[low]` `[reject]` intent-alignment: cleanup has no duration or failure count — the failed unit and the stale time alert
  - `[low]` `[reject]` intent-alignment: alert delivery is pending — as the caller requires; the stale-metrics alert uses the same route as the drilled ones
  - `[medium]` `[defer]` intent-alignment: revocations after the backup on a rebuilt host — same entry as above
  - `[high]` `[patch]` intent-alignment: the rehearsal is not isolated — same entry as above
  - `[low]` `[reject]` intent-alignment: release files are compared between two containers of one image — the image is pinned by digest in the slot record
  - `[low]` `[reject]` intent-alignment: the scans look for chosen markers — as above
  - `[false]` `[reject]` intent-alignment: the direct Compose commands may not run — as above: containers are found by label

## Design Notes

**Why logs, not a table, for metrics.** When the store is down, a counter in the store cannot record the 503 it caused; the log line can. It also adds no write per request (AD-22).

**What the timeout does not cover.** A PostgreSQL server that is frozen as a whole cannot cancel its own statement; the readiness probe and gunicorn's 60 s limit cover that. Say so in the README.

**Both slots on one release.** Deploy the same release twice, so that both slots record it, then `docker compose -p mawareeth start app-<idle>`; stop that slot after the run. The command refuses mixed releases.

**Runbook order.** Step 8: with Caddy and timers still stopped, `runtime.sh up --no-edge`, then `migrate --noinput` in the slot (a no-op for a same-release backup), then readiness. A host without a slot record bootstraps with `release.sh deploy`, which does not check timers, and Caddy is stopped again at once. Step 9: purge, both replays, `restore_check` with exit 0, `release_files` compared with the same command in a fresh container of the manifest's image. Step 10: timers, backup and gate, and last `runtime.sh up`, which starts Caddy. Moving to another release is a normal deploy afterwards.

## Verification

**Commands:**
- `uv run python scripts/test_changed.py --base HEAD` -- expected: OK (never while a load run is going, never two at once)
- `bash deploy/tests/test_monitor.sh`, `test_release.sh`, `test_compose_runtime.sh` (in `deploy/tests/`) -- expected: exit 0; tools missing here are named as skipped
- `uv run python manage.py makemigrations --check --dry-run` -- expected: no changes
- Two local server processes on a scratch database, then `public_api_load` with a small sample, then `public_api_scan_logs` on their logs -- expected: exit 0 each, recorded as local only

## Auto Run Result

Status: done

**Summary:** Every store call of a public request now gives up after 500 ms, so a stalled counter store answers 503 instead of hanging. `public_api_load` drives both slots and judges six gates (latency, admission, usage, lock wait, stall, database scan); `public_api_scan_logs` searches the logs. A 5-minute timer publishes counts and latency read from the redacted log lines, and four alerts with drills cover 503s, an over-limit surge, a silent metrics timer and a missed prefill cleanup. The restore runbook can be followed in order. All five wave-4 gates are `pending`, each with its steps and who runs it.

**Files changed:**
- `mawareeth/settings.py`, `metrics/admission.py`, `metrics/record.py`, `public_api/admission.py`, `public_api/keys.py`, `public_api/prefill.py` -- the bounded store calls.
- `public_api/views.py` -- the endpoint in each log line.
- `public_api/load.py`, `public_api/log_metrics.py`, `public_api/management/commands/` (`public_api_load`, `public_api_metrics`, `public_api_scan_logs`) -- the load run, the counts and the log scan.
- `mawareeth/release_files.py`, `api/management/commands/restore_check.py` -- release file fingerprint, pinned presets, live presets.
- `deploy/monitor.sh`, `deploy/monitoring/mawareeth-alerts.yml`, `deploy/release.sh`, `deploy/runtime.sh` -- timer, alerts, drills, cleanup deadline, `up --no-edge`.
- `deploy/README.md`, `metrics/DICTIONARY.md`, `wave-4-checklist.md` -- runbooks, metrics, gates.
- Tests: `public_api/tests/` (new `test_load.py`, `test_log_metrics.py`, `test_store_limits.py`; `test_calculate.py`, `test_lists.py`), `api/test_release_restore_checks.py`, `deploy/tests/` (`test_monitor.sh`, `test_release.sh`, `test_compose_runtime.sh`).

**Follow-up review recommended: true.** Patched findings: high 2 (one entry, the rehearsal's isolation), medium 32, low 17. The unverified risk: the restore runbook, the rehearsal steps and the two-slot commands have only been read and tested with stubs, never run on a host with Docker; a mistake there would show during a real recovery.

**Deferred (medium):** the API key revocation export is not in the off-site backup, so a rebuilt host cannot replay revocations made after the chosen backup.

**Verification:**
- `uv run python scripts/test_changed.py --base HEAD`: 1484 tests, OK (3 skipped)
- `bash deploy/tests/test_monitor.sh`, `test_release.sh`, `test_compose_runtime.sh`: exit 0 each. `promtool` and `amtool` are not installed here, so the alert rule tests and route checks were skipped (CI has them), as were the symlink checks that Windows cannot make.
- `uv run python manage.py makemigrations --check --dry-run`: no changes.
- Local only: two `runserver` processes on a scratch database, 20 samples, concurrency 4: `public_api_load` exit 0, six gates passed, worst p95 292 ms, longest lock wait 54 ms, stall 503 in 565-702 ms; `public_api_scan_logs` exit 0; no row left.

**Pending, not run:** gates 1 to 4 (operator: shared-host load run and scans, alert drill with emails, restore rehearsal) and gate 5 (owner: hosted Claude and ChatGPT).

**Residual risks:** a PostgreSQL server frozen as a whole is outside the 500 ms limit. A slot stopped by a deploy takes its last minutes out of the counts. A token whose answer never reached the load run stays until it expires.

**Rejected findings:**
- blind-hunter: any 429 or 503 body is accepted: requests go straight to gunicorn with no proxy between, and the stall gate also needs 200 after release; the bodies are tested in `test_store_limits.py` and `test_admission.py`.
- blind-hunter: usage and admission are judged before the stall phase: `test_store_limits.py` proves that a stalled usage row is not billed; the story asks for the totals of the concurrent phases.
- blind-hunter: the sampler counts time since the statement started: it can only overstate a wait, and these statements touch one row.
- blind-hunter: cleanup deletes every BV count: Bouvet Island is uninhabited, so its rows can only be a run's; the design is stated in the module, the README and `metrics/DICTIONARY.md`.
- blind-hunter: leftover cleanup rests on an address range and a marker: 198.18.0.0/15 is reserved for benchmarking and never routed, and only this command writes the marker.
- blind-hunter: the scan misses a family stored without the sentinel: names, ids and the raw values are what must not be stored; the name-free family of a prefill row is stored by design.
- blind-hunter: 55 samples are counted, not compared: the exporter builds them from a dictionary, so a duplicate cannot occur.
- blind-hunter: a stopped slot takes its last minutes out of the counts: documented in the README; the new slot has the traffic within one run.
- blind-hunter: the prefill cleanup alert needs an existing series: a failing or missing first run fails the unit and fires `MawareethSystemdUnitFailed`; an absent rule would fire on every host for up to a day after this release.
- edge-case-hunter: a release answer other than 200 counts: the body must name the same version, release and commit, which only the release view writes.
- edge-case-hunter: a free limit smaller than the number of targets: the default is 60; the run then exits 2, it does not pass.
- edge-case-hunter: a free limit of 1: the run fails, it does not pass; not a limit anyone sets.
- edge-case-hunter: a proxy error can stand for the expected status: as above: there is no proxy between.
- edge-case-hunter: MCP id and text are not compared: `test_mcp.py` covers them; the run compares the calculation.
- edge-case-hunter: a server keeps writing after a client timeout: needs a request over 30 s against a 500 ms store limit; what it leaves expires.
- edge-case-hunter: the burst crosses the hour: it starts with a minute or more left and sends about 110 small requests.
- edge-case-hunter: a six-digit free limit: not a limit this service uses.
- edge-case-hunter: the stall warm-up status is ignored: without its row nothing is locked and the probe fails; a probe also needs 200 after release.
- edge-case-hunter: wrong hours or months cancel out in totals: `test_admission.py` and `test_keys.py` check the stored window and month.
- edge-case-hunter: cleanup deletes other BV counts: Bouvet Island is uninhabited, so its rows can only be a run's; the design is stated in the module, the README and `metrics/DICTIONARY.md`.
- edge-case-hunter: a failed preflight deletes BV counts: Bouvet Island is uninhabited, so its rows can only be a run's; the design is stated in the module, the README and `metrics/DICTIONARY.md`.
- edge-case-hunter: an ordinary key with both markers: only this command writes the marker text in both fields.
- edge-case-hunter: a foreign hash in the hashes file: the operator would have to put it there.
- edge-case-hunter: synthetic windows without a run: that range is never routed.
- edge-case-hunter: an exclusive lock blocks the scan: the operator sees the command stop; nothing else waits on it.
- edge-case-hunter: execution time counts as lock wait: as above: it can only overstate.
- edge-case-hunter: other traffic counts in the lock gate: it is the same table and the same budget; the run is in a quiet hour.
- edge-case-hunter: the sampler query hangs: a database that does not answer fails the timed requests as well.
- edge-case-hunter: a second run removes the first one's result: both would have to use one path; the operator runs one.
- edge-case-hunter: a failed write leaves part of a result: the exit status is 2 and the file does not parse.
- edge-case-hunter: text that quotes the logger prefix: the input is the containers' own logs of the run.
- edge-case-hunter: a duplicate sample: as above.
- edge-case-hunter: the slots change during collection: the next run, 5 minutes later, is right.
- edge-case-hunter: conflicting purge counts: the command prints one line.
- edge-case-hunter: the cleanup series never appears: as above: the failed unit alerts.
- edge-case-hunter: `up --no-edge` while Caddy runs: steps 0, 1 and 6 stop it, and the option only says that it does not start it.
- edge-case-hunter: the test goes on without its lock: the request would then answer 200 and the test fail.
- edge-case-hunter: claim: MCP lines have no endpoint field: the spec keeps the MCP line; the parser and the checklist name both forms.
- edge-case-hunter: claim: usage equals answers: as above.
- edge-case-hunter: claim: only its own counts: Bouvet Island is uninhabited, so its rows can only be a run's; the design is stated in the module, the README and `metrics/DICTIONARY.md`.
- edge-case-hunter: claim: the commands need the compose file: `docker compose -p` finds existing containers by their labels for `start`, `exec`, `logs`, `cp` and `stop`; the runbooks already rely on it.
- verification-gap: other: verdicts precede the stall calls: as above.
- verification-gap: other: BV rows: Bouvet Island is uninhabited, so its rows can only be a run's; the design is stated in the module, the README and `metrics/DICTIONARY.md`.
- verification-gap: other: a stalled billing leaves an undelivered prefill row: it holds no name, nobody has the link, and the daily run deletes it after 7 days; writing it later would delay every answer.
- verification-gap: other: a repeated series: as above.
- verification-gap: other: a missing cleanup series: as above.
- intent-alignment: the edge and the connectors are outside the measured time: AD-27 sets the budget at the application; the connector gate covers the rest.
- intent-alignment: exactness stops before the stall phase: as above.
- intent-alignment: a frozen PostgreSQL is outside the bound: documented; a server that is frozen cannot cancel its own statement.
- intent-alignment: 405 and 406 write no outcome line: they do no work and are in the access log.
- intent-alignment: a batch counts each message: documented; one unit is one message.
- intent-alignment: cleanup has no duration or failure count: the failed unit and the stale time alert.
- intent-alignment: alert delivery is pending: as the caller requires; the stale-metrics alert uses the same route as the drilled ones.
- intent-alignment: release files are compared between two containers of one image: the image is pinned by digest in the slot record.
- intent-alignment: the scans look for chosen markers: as above.
- intent-alignment: the direct Compose commands may not run: as above: containers are found by label.
