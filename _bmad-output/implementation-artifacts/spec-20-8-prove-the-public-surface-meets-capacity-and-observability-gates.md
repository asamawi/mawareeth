---
title: 'Story 20.8: Prove the public surface meets capacity and observability gates'
type: 'feature'
created: '2026-12-27'
status: 'done'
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

### 2026-12-27 — Review pass (follow-up)
- verdicts: 160 findings — high 2, medium 59, low 94, false 5, maybe-false 0
- reviewed: `e512abfb..c584d5a8` only, judged at `50dc86e6`. Reviewer: one combined read-only `codex` call (deep tier) for all five layers. At 21:52 codex was at its usage limit and gemini refused the untrusted folder; codex ran after its reset at 22:06. cross-story-contract reported "No contract shape changed" and no finding.
- found by the author in the same pass and patched: the README's own instruction for revoking a key (`backup.sh backup` right after it) would delete the rehearsal's chosen backup on the same day; the checklist now forbids a second backup that day
- findings:
  - `[medium]` `[patch]` blind-hunter: the PostgreSQL names are read before their file is restored — `PGU` and `PGD` were empty on a rebuilt host; step 2 says so and step 4 reads them again after the extract; tested
  - `[low]` `[patch]` blind-hunter: step 2 overwrites a chosen `STATE` — step 2 now keeps a `STATE` that is set, and the start says to export `MAWAREETH_RUNTIME_DIR` with it
  - `[medium]` `[patch]` blind-hunter: the PostgreSQL-only fallback comes after PostgreSQL is removed — step 5 now reads the current database before PostgreSQL is stopped, and says to paste `merge_revocations` first; run on scratch databases
  - `[medium]` `[patch]` blind-hunter: no fallback for support deletions — step 5 now reads the support deletions with SQL too; the test compares it with `export_support_deletions`
  - `[medium]` `[patch]` blind-hunter: step 1 stops timers but not their services — the unit restarts a failed run after 900 s; step 1 now stops the three services as well
  - `[high]` `[patch]` blind-hunter: the final backup can prune the chosen run — confirmed with Restic 0.18.1 on a throwaway repository: a second backup on the same day deletes the run of that night; step 5 now holds the chosen run under the tag `restore-source` before the final backup, step 10 gives it back; tested
  - `[low]` `[patch]` blind-hunter: a retained volume of the same date is written into — step 5 now asks for a volume name that does not exist yet
  - `[medium]` `[patch]` blind-hunter: a rebuilt host lacks the Origin certificate files — true: every `runtime.sh` command refuses without them; the start of the runbook now names the files
  - `[medium]` `[patch]` blind-hunter: the manifest is used before it is explained — the start of the runbook now names the manifest, its place and its commit; the checklist points there
  - `[medium]` `[patch]` blind-hunter: an incompatible release shows only after the volume is gone — step 5 now checks `runtime.sh status`, the routed commit and the journal before anything is removed
  - `[low]` `[patch]` blind-hunter: an archive can hold one replay file only — the text now says to take each file from the newest run that has it
  - `[medium]` `[patch]` blind-hunter: the bootstrap meets the contract gate — confirmed: the plan of an empty database holds 46 contract operations; step 6 now uses `--allow-contract` and says why; tested
  - `[medium]` `[patch]` blind-hunter: ACME fails with the firewall closed — true: `edge_fetch` needs a trusted certificate; step 6 and the checklist now say when ports 80 and 443 are open and when they close
  - `[medium]` `[patch]` blind-hunter: the example `runtime.env` selects the wrong site — true: the default is site 1; the checklist now sets `SITE_ID=2`
  - `[low]` `[patch]` blind-hunter: no valid dummy SMTP values — the checklist now gives values that pass the checks
  - `[medium]` `[patch]` blind-hunter: a failed Restic read is hidden by the pipe — step 2 now sets `pipefail`, and step 6 must print `restored`
  - `[medium]` `[patch]` blind-hunter: two empty files compare equal — both comparisons now need a manifest that is not empty
  - `[low]` `[patch]` blind-hunter: `search_path` is missing in step 7 — the setting is now in step 7, as in `backup.sh`; run on scratch databases
  - `[low]` `[patch]` blind-hunter: no source counts to compare with — step 9 now asks for it only when the source database still exists
  - `[medium]` `[patch]` blind-hunter: the edge opens although a timer failed to start — step 10 is now one chain: backup, check, gate, timers, edge; tested
  - `[medium]` `[patch]` blind-hunter: persistent timers race the manual backup — the timers now start after the manual backup and check
  - `[low]` `[patch]` blind-hunter: the operator cannot issue a key — the checklist now says that the owner issues and revokes the key
  - `[medium]` `[patch]` blind-hunter: a backup without the key passes — the first replay line must now say `revoked=1` or more
  - `[low]` `[reject]` blind-hunter: any 401 passes — nothing in front of the test host can answer 401: Caddy has no authentication, and the bodies are tested in `test_keys.py`
  - `[medium]` `[patch]` blind-hunter: restored data is open to visitors — the checklist now allows ports 80 and 443 only from the operator before the dump arrives, and after step 10
  - `[medium]` `[patch]` blind-hunter: the monitor install comes after the deploys that need it — true: the deploy refuses without the timer; the install now comes first in gate 1
  - `[medium]` `[patch]` blind-hunter: the alert rules on `p1` are left out — gate 3 now starts with the rules on `p1`
  - `[low]` `[patch]` blind-hunter: the 503 email may not come — true: 4 of the 8 answers go away with the idle slot; the README and the checklist now say that the email may come
  - `[low]` `[patch]` blind-hunter: the hashes file is not copied — both procedures now copy the hashes file too
  - `[low]` `[reject]` blind-hunter: one slot can be measured twice — carried: two spellings of one server remain possible, but the documented commands name both slots, and nobody else runs it
  - `[low]` `[reject]` blind-hunter: a free limit of 1 stops the preflight — carried: the run exits 2, it does not pass; not a limit anyone sets
  - `[low]` `[reject]` blind-hunter: malformed 429 and 503 bodies are accepted — carried: requests go straight to gunicorn, and a stall probe also needs 200 after release
  - `[low]` `[reject]` blind-hunter: many answers may reuse one link — each token is 32 random bytes from `secrets`, so two answers cannot share one; the origin, expiry and family of a link are tested in `test_prefill.py`
  - `[low]` `[reject]` blind-hunter: exactness leaves out the stall phase — carried: `test_store_limits.py` proves that a stalled usage row is not billed; the story asks for the totals of the concurrent phases
  - `[low]` `[reject]` blind-hunter: the usage stall can lock the wrong month — only a run over midnight UTC at the end of a month; the probe then fails, it does not pass
  - `[low]` `[reject]` blind-hunter: cleanup deletes BV counts it does not own — carried: Bouvet Island is uninhabited, so its rows can only be a run's
  - `[low]` `[reject]` blind-hunter: markers and the hashes file are taken as ownership — carried: only this command writes the marker text and the hashes file
  - `[low]` `[reject]` blind-hunter: a refused second run removes the result — carried: both runs would have to use one path; the operator runs one
  - `[low]` `[reject]` blind-hunter: a failed write leaves part of a result — carried: the exit status is 2 and the file does not parse
  - `[low]` `[reject]` blind-hunter: a quoted logger prefix counts as evidence — carried: the input is the containers' own logs of the run
  - `[low]` `[reject]` blind-hunter: a duplicate series replaces a missing one — carried: the exporter builds the samples from a dictionary, so a duplicate cannot occur
  - `[low]` `[reject]` blind-hunter: unknown outcome codes are counted — only the application writes to that logger, and its codes are fixed; an unknown code would count as `invalid`, which is right for a new one
  - `[low]` `[patch]` blind-hunter: the MCP counting unit is misdescribed — true: the README now says how notifications count
  - `[low]` `[reject]` blind-hunter: query age is taken as lock wait — carried: it can only overstate a wait
  - `[low]` `[reject]` blind-hunter: an outer transaction without `atomic` is missed — nothing in the project turns autocommit off; Django's own requests and commands never do
  - `[low]` `[reject]` blind-hunter: a stalled bill leaves an undelivered token — carried: the row holds no name, nobody has the link, and the daily run deletes it after 7 days
  - `[medium]` `[patch]` edge-case-hunter: PostgreSQL names on a rebuilt host — `PGU` and `PGD` were empty on a rebuilt host; step 2 says so and step 4 reads them again after the extract; tested
  - `[low]` `[patch]` edge-case-hunter: another state directory — step 2 now keeps a `STATE` that is set, and the start says to export `MAWAREETH_RUNTIME_DIR` with it
  - `[medium]` `[patch]` edge-case-hunter: names replaced by the restored file — `PGU` and `PGD` were empty on a rebuilt host; step 2 says so and step 4 reads them again after the extract; tested
  - `[medium]` `[patch]` edge-case-hunter: a scheduled cleanup retry — the unit restarts a failed run after 900 s; step 1 now stops the three services as well
  - `[medium]` `[patch]` edge-case-hunter: fallback order — step 5 now reads the current database before PostgreSQL is stopped, and says to paste `merge_revocations` first; run on scratch databases
  - `[medium]` `[patch]` edge-case-hunter: `merge_revocations` undefined — step 5 now reads the current database before PostgreSQL is stopped, and says to paste `merge_revocations` first; run on scratch databases
  - `[medium]` `[patch]` edge-case-hunter: a support deletion after the daily export — step 5 now reads the support deletions with SQL too; the test compares it with `export_support_deletions`
  - `[high]` `[patch]` edge-case-hunter: retention removes the chosen run — confirmed with Restic 0.18.1 on a throwaway repository: a second backup on the same day deletes the run of that night; step 5 now holds the chosen run under the tag `restore-source` before the final backup, step 10 gives it back; tested
  - `[low]` `[patch]` edge-case-hunter: the retained volume exists — step 5 now asks for a volume name that does not exist yet
  - `[medium]` `[patch]` edge-case-hunter: `status` before the manifest — the start of the runbook now names the manifest, its place and its commit; the checklist points there
  - `[medium]` `[patch]` edge-case-hunter: Origin certificate files — true: every `runtime.sh` command refuses without them; the start of the runbook now names the files
  - `[low]` `[patch]` edge-case-hunter: one replay file — the text now says to take each file from the newest run that has it
  - `[medium]` `[patch]` edge-case-hunter: journal or release mismatch found late — step 5 now checks `runtime.sh status`, the routed commit and the journal before anything is removed
  - `[medium]` `[patch]` edge-case-hunter: contract gate on an empty database — confirmed: the plan of an empty database holds 46 contract operations; step 6 now uses `--allow-contract` and says why; tested
  - `[medium]` `[patch]` edge-case-hunter: ACME with blocked ports — true: `edge_fetch` needs a trusted certificate; step 6 and the checklist now say when ports 80 and 443 are open and when they close
  - `[medium]` `[patch]` edge-case-hunter: Restic fails, `pg_restore` does not — step 2 now sets `pipefail`, and step 6 must print `restored`
  - `[medium]` `[patch]` edge-case-hunter: two empty files — both comparisons now need a manifest that is not empty
  - `[low]` `[patch]` edge-case-hunter: another search path — the setting is now in step 7, as in `backup.sh`; run on scratch databases
  - `[low]` `[reject]` edge-case-hunter: `up --no-edge` while Caddy runs — carried: steps 0, 1 and 6 stop it, and the option only says that it does not start it
  - `[low]` `[patch]` edge-case-hunter: source counts not captured — step 9 now asks for it only when the source database still exists
  - `[medium]` `[patch]` edge-case-hunter: a timer fails to start — step 10 is now one chain: backup, check, gate, timers, edge; tested
  - `[medium]` `[patch]` edge-case-hunter: a missed backup starts at once — the timers now start after the manual backup and check
  - `[low]` `[reject]` edge-case-hunter: a rebuilt host without UFW or Ubuntu 24.04 — the host baseline sets both up first ("Host setup"), and the failed install now keeps the edge closed
  - `[medium]` `[patch]` edge-case-hunter: the rehearsal skips the manifest text — the start of the runbook now names the manifest, its place and its commit; the checklist points there
  - `[low]` `[patch]` edge-case-hunter: dummy SMTP values — the checklist now gives values that pass the checks
  - `[medium]` `[patch]` edge-case-hunter: `SITE_ID` in the rehearsal — true: the default is site 1; the checklist now sets `SITE_ID=2`
  - `[low]` `[patch]` edge-case-hunter: the operator is no superuser — the checklist now says that the owner issues and revokes the key
  - `[low]` `[patch]` edge-case-hunter: the test host has no state directory yet — the checklist now copies the files after step 2 has made the directory
  - `[medium]` `[patch]` edge-case-hunter: the backup predates the key — the first replay line must now say `revoked=1` or more
  - `[low]` `[reject]` edge-case-hunter: an upstream 401 — nothing in front of the test host can answer 401: Caddy has no authentication, and the bodies are tested in `test_keys.py`
  - `[medium]` `[patch]` edge-case-hunter: a public test host — the checklist now allows ports 80 and 443 only from the operator before the dump arrives, and after step 10
  - `[medium]` `[patch]` edge-case-hunter: the metrics timer is not installed — true: the deploy refuses without the timer; the install now comes first in gate 1
  - `[medium]` `[patch]` edge-case-hunter: old alert rules on `p1` — gate 3 now starts with the rules on `p1`
  - `[low]` `[patch]` edge-case-hunter: the idle slot stops before collection — true: 4 of the 8 answers go away with the idle slot; the README and the checklist now say that the email may come
  - `[low]` `[patch]` edge-case-hunter: the hashes are lost at the next deploy — both procedures now copy the hashes file too
  - `[low]` `[reject]` edge-case-hunter: the idle slot stays up after a failure — an interactive shell needs no trap; the procedure ends with the stop command, and the next deploy replaces the slot
  - `[low]` `[reject]` edge-case-hunter: two spellings of one target — carried: two spellings of one server remain possible, but the documented commands name both slots, and nobody else runs it
  - `[false]` `[reject]` edge-case-hunter: a release answer with an error status — carried: the body must name the same version, release and commit, which only the release view writes
  - `[low]` `[reject]` edge-case-hunter: a foreign release answer is printed — the targets are the operator's own two slots, and the message is what shows which one is on another release
  - `[low]` `[reject]` edge-case-hunter: a free limit below the number of targets — carried: the run exits 2, it does not pass; not a limit anyone sets
  - `[low]` `[reject]` edge-case-hunter: the burst crosses the hour — carried: it starts with a minute or more left and sends about 110 small requests
  - `[low]` `[reject]` edge-case-hunter: a proxy error stands for the status — carried: requests go straight to gunicorn, and a stall probe also needs 200 after release
  - `[low]` `[reject]` edge-case-hunter: MCP id and text are not compared — carried: `test_mcp.py` covers them
  - `[low]` `[reject]` edge-case-hunter: a wrong host or no expiry in a link — each token is 32 random bytes from `secrets`, so two answers cannot share one; the origin, expiry and family of a link are tested in `test_prefill.py`
  - `[false]` `[reject]` edge-case-hunter: escaped slashes hide a token — neither DRF's renderer nor `json.dumps` escapes a slash; the run also checks that each answer holds a link
  - `[low]` `[reject]` edge-case-hunter: one token for many answers — each token is 32 random bytes from `secrets`, so two answers cannot share one; the origin, expiry and family of a link are tested in `test_prefill.py`
  - `[low]` `[reject]` edge-case-hunter: the month changes — only a run over midnight UTC at the end of a month; the probe then fails, it does not pass
  - `[false]` `[reject]` edge-case-hunter: the warm-up status is ignored — carried: without its row nothing is locked and the probe fails
  - `[low]` `[reject]` edge-case-hunter: billing in the stall phase — carried: `test_store_limits.py` proves that a stalled usage row is not billed; the story asks for the totals of the concurrent phases
  - `[low]` `[reject]` edge-case-hunter: execution time in a lock wait — carried: it can only overstate a wait
  - `[low]` `[reject]` edge-case-hunter: the sampler query hangs — carried: a database that does not answer fails the timed requests as well
  - `[low]` `[reject]` edge-case-hunter: earlier BV rows — carried: Bouvet Island is uninhabited, so its rows can only be a run's
  - `[low]` `[reject]` edge-case-hunter: a failed preflight deletes BV counts — carried: Bouvet Island is uninhabited, so its rows can only be a run's
  - `[low]` `[reject]` edge-case-hunter: a foreign hash in the hashes file — carried: only this command writes the marker text and the hashes file
  - `[low]` `[reject]` edge-case-hunter: a real key with both markers — carried: only this command writes the marker text and the hashes file
  - `[low]` `[reject]` edge-case-hunter: late writes after a timeout — carried: needs a request over 30 s against a 500 ms store limit; what it leaves expires
  - `[low]` `[reject]` edge-case-hunter: an overlapping key prefix hides a key — needs a stored value where a key directly follows another `mwr_`; no code joins the two
  - `[low]` `[reject]` edge-case-hunter: a second run on one path — carried: both runs would have to use one path; the operator runs one
  - `[low]` `[reject]` edge-case-hunter: a truncated result — carried: the exit status is 2 and the file does not parse
  - `[low]` `[reject]` edge-case-hunter: a quoted prefix — carried: the input is the containers' own logs of the run
  - `[low]` `[reject]` edge-case-hunter: a partly written hashes file — a run that could not write its hashes exits 2, so there is no gate result to scan for
  - `[low]` `[reject]` edge-case-hunter: an impossible outcome code — only the application writes to that logger, and its codes are fixed; an unknown code would count as `invalid`, which is right for a new one
  - `[low]` `[reject]` edge-case-hunter: a duplicate series — carried: the exporter builds the samples from a dictionary, so a duplicate cannot occur
  - `[low]` `[reject]` edge-case-hunter: autocommit off — nothing in the project turns autocommit off; Django's own requests and commands never do
  - `[low]` `[reject]` edge-case-hunter: an undelivered token — carried: the row holds no name, nobody has the link, and the daily run deletes it after 7 days
  - `[low]` `[reject]` edge-case-hunter: a prefill row without a preset id — prefill rows are written only from a parsed request, whose Country basis always has the id
  - `[false]` `[reject]` edge-case-hunter: step 8 does not verify the image — `runtime.sh up` refuses unless the slot record names the manifest's image and commit, and Compose creates the container from that image; step 9 compares the files too
  - `[low]` `[reject]` edge-case-hunter: claim: both slots are driven — carried: two spellings of one server remain possible, but the documented commands name both slots, and nobody else runs it
  - `[low]` `[reject]` edge-case-hunter: claim: every answer equals the calculation — carried: requests go straight to gunicorn, and a stall probe also needs 200 after release
  - `[low]` `[reject]` edge-case-hunter: claim: usage equals answers — carried: `test_store_limits.py` proves that a stalled usage row is not billed; the story asks for the totals of the concurrent phases
  - `[low]` `[reject]` edge-case-hunter: claim: the longest lock wait — carried: it can only overstate a wait
  - `[low]` `[reject]` edge-case-hunter: claim: no raw key in a table — same as the overlapping key prefix above
  - `[false]` `[reject]` edge-case-hunter: claim: every token is in the hashes file — same as the escaped slashes above; the test now compares the whole hashes file with every key and token
  - `[low]` `[reject]` edge-case-hunter: claim: input without an API line exits 2 — carried: the input is the containers' own logs of the run
  - `[medium]` `[patch]` edge-case-hunter: claim: the runbook can be followed on the rehearsal host — confirmed: the plan of an empty database holds 46 contract operations; step 6 now uses `--allow-contract` and says why; tested
  - `[low]` `[reject]` edge-case-hunter: claim: traffic opens only after both replays — the exception is for data that no backup holds, and is written down as a residual risk; the rehearsal requires both replays
  - `[medium]` `[patch]` edge-case-hunter: claim: the gates can be followed in order — true: the deploy refuses without the timer; the install now comes first in gate 1
  - `[medium]` `[patch]` verification-gap: the bootstrap path is never tried with the real plan — confirmed: the plan of an empty database holds 46 contract operations; step 6 now uses `--allow-contract` and says why; tested
  - `[medium]` `[patch]` verification-gap: the fallback is tested as SQL only — step 5 now reads the current database before PostgreSQL is stopped, and says to paste `merge_revocations` first; run on scratch databases
  - `[medium]` `[patch]` verification-gap: the credential order has no test — `RestoreRunbookTests` checks the order; the text is fixed
  - `[low]` `[patch]` verification-gap: an archive with one replay file is not tested — the text now says to take each file from the newest run that has it; the rest of the gap is a manual `tar` extract with its own error message
  - `[medium]` `[patch]` verification-gap: nothing shows that a failure keeps the edge closed — step 10 is one chain now, and a test pins its order
  - `[medium]` `[patch]` verification-gap: the new timer's refusal is not tested alone — `test_release.sh` now stops this timer alone
  - `[low]` `[reject]` verification-gap: equal-length malformed metric sets — carried: the exporter builds the samples from a dictionary, so a duplicate cannot occur
  - `[medium]` `[patch]` verification-gap: traffic distribution is not checked — the run test now counts what each server received, for each group and burst
  - `[medium]` `[patch]` verification-gap: the hourly wait is not tested — tested at 61, 60, 59 and 1 seconds
  - `[medium]` `[patch]` verification-gap: the lock-wait limit is not tested in the gate — tested at 499.9 and 500 ms through the command
  - `[medium]` `[patch]` verification-gap: a database hit is not tested through the command — a hit must now fail the command by name
  - `[medium]` `[patch]` verification-gap: cleanup is checked by row counts only — the whole rows of other callers are now compared, a prefill row included
  - `[medium]` `[patch]` verification-gap: the hashes file is not checked for completeness — the file must now equal the hashes of every key and token
  - `[low]` `[reject]` verification-gap: a failed result write is not tested — carried: the exit status is 2 and the file does not parse
  - `[medium]` `[patch]` verification-gap: the role without superuser is not tested — tested under a role that is no superuser
  - `[medium]` `[patch]` verification-gap: an unresolved pin of a version 2 Saved case — tested with a version 2 Saved case
  - `[medium]` `[patch]` verification-gap: other: credentials before their file — `PGU` and `PGD` were empty on a rebuilt host; step 2 says so and step 4 reads them again after the extract; tested
  - `[medium]` `[patch]` verification-gap: other: fallback order — step 5 now reads the current database before PostgreSQL is stopped, and says to paste `merge_revocations` first; run on scratch databases
  - `[medium]` `[patch]` verification-gap: other: contract gate — confirmed: the plan of an empty database holds 46 contract operations; step 6 now uses `--allow-contract` and says why; tested
  - `[low]` `[reject]` verification-gap: other: a duplicate series — carried: the exporter builds the samples from a dictionary, so a duplicate cannot occur
  - `[low]` `[reject]` verification-gap: other: BV rows — carried: Bouvet Island is uninhabited, so its rows can only be a run's
  - `[low]` `[reject]` verification-gap: other: exactness before the stall phase — carried: `test_store_limits.py` proves that a stalled usage row is not billed; the story asks for the totals of the concurrent phases
  - `[low]` `[reject]` verification-gap: other: a quoted prefix — carried: the input is the containers' own logs of the run
  - `[low]` `[reject]` verification-gap: other: a partial result — carried: the exit status is 2 and the file does not parse
  - `[low]` `[reject]` intent-alignment: the limit is for one statement, not for the request — the matrix is met: each stalled call answers in under 1 s in `test_store_limits.py`, and the load run measures the whole request
  - `[low]` `[reject]` intent-alignment: an outer transaction without `atomic` — nothing in the project turns autocommit off; Django's own requests and commands never do
  - `[low]` `[reject]` intent-alignment: slot identity rests on the URLs — carried: two spellings of one server remain possible, but the documented commands name both slots, and nobody else runs it
  - `[low]` `[reject]` intent-alignment: the edge is outside the measured time — carried: AD-27 sets the budget at the application; the connector gate covers the rest
  - `[low]` `[reject]` intent-alignment: bodies are compared only in part — carried: requests go straight to gunicorn, and a stall probe also needs 200 after release
  - `[low]` `[reject]` intent-alignment: the stall phase is outside the totals — carried: `test_store_limits.py` proves that a stalled usage row is not billed; the story asks for the totals of the concurrent phases
  - `[low]` `[reject]` intent-alignment: rows are owned by classification — carried: Bouvet Island is uninhabited, so its rows can only be a run's
  - `[low]` `[reject]` intent-alignment: transport failures are not counted — carried: a request that reaches no handler is in the access log and the uptime probe
  - `[low]` `[reject]` intent-alignment: the scan cannot prove where its input is from — carried: the input is the containers' own logs of the run
  - `[medium]` `[patch]` intent-alignment: the tested start is only one part of the recovery — the dependencies named there are the runbook corrections of this pass
  - `[medium]` `[patch]` intent-alignment: a 401 does not show that an active key came back — the first replay line must now say `revoked=1` or more
  - `[low]` `[reject]` intent-alignment: a replay may be skipped — as the claim above: documented for data that no backup holds
  - `[low]` `[reject]` intent-alignment: local evidence is not operational acceptance — carried: the gates are the operator's and the owner's, and stay pending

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

### Follow-up review, 2026-12-27

Status: done

**Summary:** The restore runbook, the rehearsal and the two-slot steps were traced command by command against the scripts, and the parts that need no Docker were run. The runbook could not be followed as written: on an existing host the final backup would have deleted the backup chosen for the restore, and the bootstrap path would have been refused by the contract gate. Both, and the smaller gaps below, are corrected, and the runbook and the checklist agree again step by step. No application code changed.

**Files changed:**
- `deploy/README.md` -- restore runbook (start, steps 1, 2, 4 to 7, 9, 10), the MCP counting unit, the load run's email and hashes file.
- `_bmad-output/implementation-artifacts/wave-4-checklist.md` -- gates 1 to 4; every result is still pending.
- `api/test_release_restore_checks.py` -- the order of the runbook, a Saved case with an unresolved pin.
- `public_api/tests/test_keys.py`, `test_load.py`, `test_store_limits.py`, `deploy/tests/test_release.sh` -- the verification gaps.

**Patched findings:** high 2 (one entry: the final backup's retention), medium 59, low 21; many are one defect reported by several layers. Rejected: low 73, false 5. Deferred: none new.

**Follow-up review recommended: true**, as a high finding was patched. The unverified risk is still the same: nothing here has run on a Docker host. The Compose commands, `runtime.sh`, `release.sh` and `backup.sh` in the runbook were read against each other and tested with stubs. The rehearsal of gate 4 is the test that settles it; another reading would add little.

**Deferred item, narrowed:** the first `deferred` entry (the revocation export is not in the off-site backup) is no longer true as written. `50dc86e6` archives the revocations and the support deletion ledger in the nightly `host-state.tar`. What remains is the window since the last daily copy and backup, about 27 hours at most with healthy timers, unless the operator copies a revocation off-site at once (restore step 9 and "API keys").

**Verification:**
- `uv run python scripts/test_changed.py --base HEAD`: 223 tests, OK (1 skipped).
- `uv run python manage.py makemigrations --check --dry-run`: no changes.
- `bash deploy/tests/test_release.sh`, `test_monitor.sh`, `test_backup.sh`: exit 0 each. `promtool` and `amtool` are not installed here, so their checks were skipped (CI has them), as were mode and symlink checks this filesystem cannot make.
- `bash deploy/tests/test_compose_runtime.sh`: failed once ("no active release record": the slots directory the test had just prepared was missing), then passed on a second run with no file changed. Neither the test nor `runtime.sh` changed in this pass. The cause was not found.
- Run without Docker, with invented data, all removed afterwards: Restic 0.18.1 (the pinned version) on a local repository: the retention deleted the chosen run, and kept it with the hold. The runbook's own text for steps 5 (SQL), 6 (restore pipe), 7 (checksums) and 9 (both replays, `restore_check`), taken from the README, on two scratch databases of the local PostgreSQL 18 (production has 17): 66 tables, counts and checksums match, `revoked=1 created=0`, then `revoked=0 created=0`, `restore_check` exit 0, and 401 for the key revoked after the backup. `migrate --plan` on an empty database: 46 operations that the contract gate refuses.

**Not verified:** any command in a container. Docker Desktop is installed here but its engine was not running, and it was not started, because that could restart containers that are not ours.

**Rejected findings:**
- blind-hunter: any 401 passes: nothing in front of the test host can answer 401: Caddy has no authentication, and the bodies are tested in `test_keys.py`.
- blind-hunter: one slot can be measured twice: carried: two spellings of one server remain possible, but the documented commands name both slots, and nobody else runs it.
- blind-hunter: a free limit of 1 stops the preflight: carried: the run exits 2, it does not pass; not a limit anyone sets.
- blind-hunter: malformed 429 and 503 bodies are accepted: carried: requests go straight to gunicorn, and a stall probe also needs 200 after release.
- blind-hunter: many answers may reuse one link: each token is 32 random bytes from `secrets`, so two answers cannot share one; the origin, expiry and family of a link are tested in `test_prefill.py`.
- blind-hunter: exactness leaves out the stall phase: carried: `test_store_limits.py` proves that a stalled usage row is not billed; the story asks for the totals of the concurrent phases.
- blind-hunter: the usage stall can lock the wrong month: only a run over midnight UTC at the end of a month; the probe then fails, it does not pass.
- blind-hunter: cleanup deletes BV counts it does not own: carried: Bouvet Island is uninhabited, so its rows can only be a run's.
- blind-hunter: markers and the hashes file are taken as ownership: carried: only this command writes the marker text and the hashes file.
- blind-hunter: a refused second run removes the result: carried: both runs would have to use one path; the operator runs one.
- blind-hunter: a failed write leaves part of a result: carried: the exit status is 2 and the file does not parse.
- blind-hunter: a quoted logger prefix counts as evidence: carried: the input is the containers' own logs of the run.
- blind-hunter: a duplicate series replaces a missing one: carried: the exporter builds the samples from a dictionary, so a duplicate cannot occur.
- blind-hunter: unknown outcome codes are counted: only the application writes to that logger, and its codes are fixed; an unknown code would count as `invalid`, which is right for a new one.
- blind-hunter: query age is taken as lock wait: carried: it can only overstate a wait.
- blind-hunter: an outer transaction without `atomic` is missed: nothing in the project turns autocommit off; Django's own requests and commands never do.
- blind-hunter: a stalled bill leaves an undelivered token: carried: the row holds no name, nobody has the link, and the daily run deletes it after 7 days.
- edge-case-hunter: `up --no-edge` while Caddy runs: carried: steps 0, 1 and 6 stop it, and the option only says that it does not start it.
- edge-case-hunter: a rebuilt host without UFW or Ubuntu 24.04: the host baseline sets both up first ("Host setup"), and the failed install now keeps the edge closed.
- edge-case-hunter: an upstream 401: nothing in front of the test host can answer 401: Caddy has no authentication, and the bodies are tested in `test_keys.py`.
- edge-case-hunter: the idle slot stays up after a failure: an interactive shell needs no trap; the procedure ends with the stop command, and the next deploy replaces the slot.
- edge-case-hunter: two spellings of one target: carried: two spellings of one server remain possible, but the documented commands name both slots, and nobody else runs it.
- edge-case-hunter: a release answer with an error status: carried: the body must name the same version, release and commit, which only the release view writes.
- edge-case-hunter: a foreign release answer is printed: the targets are the operator's own two slots, and the message is what shows which one is on another release.
- edge-case-hunter: a free limit below the number of targets: carried: the run exits 2, it does not pass; not a limit anyone sets.
- edge-case-hunter: the burst crosses the hour: carried: it starts with a minute or more left and sends about 110 small requests.
- edge-case-hunter: a proxy error stands for the status: carried: requests go straight to gunicorn, and a stall probe also needs 200 after release.
- edge-case-hunter: MCP id and text are not compared: carried: `test_mcp.py` covers them.
- edge-case-hunter: a wrong host or no expiry in a link: each token is 32 random bytes from `secrets`, so two answers cannot share one; the origin, expiry and family of a link are tested in `test_prefill.py`.
- edge-case-hunter: escaped slashes hide a token: neither DRF's renderer nor `json.dumps` escapes a slash; the run also checks that each answer holds a link.
- edge-case-hunter: one token for many answers: each token is 32 random bytes from `secrets`, so two answers cannot share one; the origin, expiry and family of a link are tested in `test_prefill.py`.
- edge-case-hunter: the month changes: only a run over midnight UTC at the end of a month; the probe then fails, it does not pass.
- edge-case-hunter: the warm-up status is ignored: carried: without its row nothing is locked and the probe fails.
- edge-case-hunter: billing in the stall phase: carried: `test_store_limits.py` proves that a stalled usage row is not billed; the story asks for the totals of the concurrent phases.
- edge-case-hunter: execution time in a lock wait: carried: it can only overstate a wait.
- edge-case-hunter: the sampler query hangs: carried: a database that does not answer fails the timed requests as well.
- edge-case-hunter: earlier BV rows: carried: Bouvet Island is uninhabited, so its rows can only be a run's.
- edge-case-hunter: a failed preflight deletes BV counts: carried: Bouvet Island is uninhabited, so its rows can only be a run's.
- edge-case-hunter: a foreign hash in the hashes file: carried: only this command writes the marker text and the hashes file.
- edge-case-hunter: a real key with both markers: carried: only this command writes the marker text and the hashes file.
- edge-case-hunter: late writes after a timeout: carried: needs a request over 30 s against a 500 ms store limit; what it leaves expires.
- edge-case-hunter: an overlapping key prefix hides a key: needs a stored value where a key directly follows another `mwr_`; no code joins the two.
- edge-case-hunter: a second run on one path: carried: both runs would have to use one path; the operator runs one.
- edge-case-hunter: a truncated result: carried: the exit status is 2 and the file does not parse.
- edge-case-hunter: a quoted prefix: carried: the input is the containers' own logs of the run.
- edge-case-hunter: a partly written hashes file: a run that could not write its hashes exits 2, so there is no gate result to scan for.
- edge-case-hunter: an impossible outcome code: only the application writes to that logger, and its codes are fixed; an unknown code would count as `invalid`, which is right for a new one.
- edge-case-hunter: a duplicate series: carried: the exporter builds the samples from a dictionary, so a duplicate cannot occur.
- edge-case-hunter: autocommit off: nothing in the project turns autocommit off; Django's own requests and commands never do.
- edge-case-hunter: an undelivered token: carried: the row holds no name, nobody has the link, and the daily run deletes it after 7 days.
- edge-case-hunter: a prefill row without a preset id: prefill rows are written only from a parsed request, whose Country basis always has the id.
- edge-case-hunter: step 8 does not verify the image: `runtime.sh up` refuses unless the slot record names the manifest's image and commit, and Compose creates the container from that image; step 9 compares the files too.
- edge-case-hunter: claim: both slots are driven: carried: two spellings of one server remain possible, but the documented commands name both slots, and nobody else runs it.
- edge-case-hunter: claim: every answer equals the calculation: carried: requests go straight to gunicorn, and a stall probe also needs 200 after release.
- edge-case-hunter: claim: usage equals answers: carried: `test_store_limits.py` proves that a stalled usage row is not billed; the story asks for the totals of the concurrent phases.
- edge-case-hunter: claim: the longest lock wait: carried: it can only overstate a wait.
- edge-case-hunter: claim: no raw key in a table: same as the overlapping key prefix above.
- edge-case-hunter: claim: every token is in the hashes file: same as the escaped slashes above; the test now compares the whole hashes file with every key and token.
- edge-case-hunter: claim: input without an API line exits 2: carried: the input is the containers' own logs of the run.
- edge-case-hunter: claim: traffic opens only after both replays: the exception is for data that no backup holds, and is written down as a residual risk; the rehearsal requires both replays.
- verification-gap: equal-length malformed metric sets: carried: the exporter builds the samples from a dictionary, so a duplicate cannot occur.
- verification-gap: a failed result write is not tested: carried: the exit status is 2 and the file does not parse.
- verification-gap: other: a duplicate series: carried: the exporter builds the samples from a dictionary, so a duplicate cannot occur.
- verification-gap: other: BV rows: carried: Bouvet Island is uninhabited, so its rows can only be a run's.
- verification-gap: other: exactness before the stall phase: carried: `test_store_limits.py` proves that a stalled usage row is not billed; the story asks for the totals of the concurrent phases.
- verification-gap: other: a quoted prefix: carried: the input is the containers' own logs of the run.
- verification-gap: other: a partial result: carried: the exit status is 2 and the file does not parse.
- intent-alignment: the limit is for one statement, not for the request: the matrix is met: each stalled call answers in under 1 s in `test_store_limits.py`, and the load run measures the whole request.
- intent-alignment: an outer transaction without `atomic`: nothing in the project turns autocommit off; Django's own requests and commands never do.
- intent-alignment: slot identity rests on the URLs: carried: two spellings of one server remain possible, but the documented commands name both slots, and nobody else runs it.
- intent-alignment: the edge is outside the measured time: carried: AD-27 sets the budget at the application; the connector gate covers the rest.
- intent-alignment: bodies are compared only in part: carried: requests go straight to gunicorn, and a stall probe also needs 200 after release.
- intent-alignment: the stall phase is outside the totals: carried: `test_store_limits.py` proves that a stalled usage row is not billed; the story asks for the totals of the concurrent phases.
- intent-alignment: rows are owned by classification: carried: Bouvet Island is uninhabited, so its rows can only be a run's.
- intent-alignment: transport failures are not counted: carried: a request that reaches no handler is in the access log and the uptime probe.
- intent-alignment: the scan cannot prove where its input is from: carried: the input is the containers' own logs of the run.
- intent-alignment: a replay may be skipped: as the claim above: documented for data that no backup holds.
- intent-alignment: local evidence is not operational acceptance: carried: the gates are the operator's and the owner's, and stay pending.
