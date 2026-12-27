# Wave 4 checklist

## Gates (Story 20.8)

**Wave 4 does not ship while any gate is not a pass.**

Only a run on the place a gate names counts as its result. Local runs are listed [below](#local-runs-not-a-gate-result).

| Gate | Who runs it | Pass when | Result |
|------|-------------|-----------|--------|
| 1. Capacity and exactness on the shared host | Operator | `public_api_load` exits 0: `latency`, `admission`, `usage`, `lock_wait`, `stall` and `database_scan` all pass, with both slots on one release | pending |
| 2. Log and database scan on the shared host | Operator, right after gate 1 | the `database_scan` gate of that run passed, and `public_api_scan_logs` exits 0 on the logs of that hour | pending |
| 3. Alert drill | Operator, with access to the alert inbox | each of `apierrors`, `apilimit` and `prefillcleanup` sends its firing and its resolved email | pending |
| 4. Restore rehearsal | Operator, on a restored test host | the runbook runs through in order, and a key revoked after the backup gets 401 from the API and the MCP server | pending |
| 5. Connector acceptance | Owner, from hosted Claude and ChatGPT | both clients pass every step of [Connector acceptance](#connector-acceptance-story-205-fr-40-ad-22-pending) | pending |

Record with each pass the date, the release and, for gate 1, the result file.

### 1. Capacity and exactness on the shared host

On the host, as root, from the deployment checkout, in a quiet hour. Both slot records must name the release: deploy it twice. `<active>` is the routed slot, `<idle>` the other. What each gate measures is in "Public API load run" of `deploy/README.md`.

```console
docker compose -p mawareeth start app-<idle>
docker compose -p mawareeth exec -T app-<active> python manage.py public_api_load \
  --target http://app-blue:8000 --target http://app-green:8000 --label "shared host, <date>" --json /tmp/load.json
```

If it says a target `did not answer`, the idle slot is still starting: run it again. The run makes 8 answers of 503 on purpose, so expect one `MawareethPublicApiUnavailable` email and its resolved email; they are not a failure, and not the drill of gate 3.

### 2. Log and database scan

Before the idle slot is stopped. The scan passes only when it prints `exit 0`:

```console
set -o pipefail
docker compose -p mawareeth logs --no-color --since 1h app-blue app-green caddy postgres 2>&1 \
  | docker compose -p mawareeth exec -T app-<active> python manage.py public_api_scan_logs --hashes /tmp/load.json.hashes; echo "exit $?"
docker compose -p mawareeth cp app-<active>:/tmp/load.json /root/public-api-load.json
docker compose -p mawareeth stop app-<idle>
```

### 3. Alert drill

On the host, one condition at a time. Wait for the firing email, stop, and wait for the resolved email before the next. `apierrors` fires after about 5 minutes, `apilimit` after about 30, `prefillcleanup` at once. Run `sudo deploy/monitor.sh install` first if the release added the metrics timer since the last install.

```console
sudo deploy/monitor.sh public-api-metrics
sudo deploy/monitor.sh support-drill start apierrors
sudo deploy/monitor.sh support-drill stop
sudo deploy/monitor.sh support-drill start apilimit
sudo deploy/monitor.sh support-drill stop
sudo deploy/monitor.sh support-drill start prefillcleanup
sudo deploy/monitor.sh support-drill stop
```

The first command must exit 0.

### 4. Restore rehearsal

On a test host restored from the production backups, never on the shared host. Follow "Manual restore runbook" of `deploy/README.md` in order, with the exceptions below.

**Keep the test host apart from production.** It gets real data, so before anything is restored:

- Block its outgoing SMTP (port 587) at the cloud firewall. Otherwise its outbox could send real Support emails again.
- Do not restore the host state (runbook step 4). Write its own `runtime.env` with the test host's `DOMAIN` and unusable values for `BREVO_SMTP_KEY` and `BREVO_SMTP_LOGIN`. It then has no slot record, so step 6 takes its bootstrap path.
- Give it no timers, and never run `backup.sh backup` on it: `backup.env` names the production repository. In step 10 run only `deploy/runtime.sh up`.
- Steps 0 and 1 are for an existing host: skip them here.
- Destroy the host and its volume after the rehearsal.

1. Before the backup that will be restored, issue a key in `/admin/` under *API keys*, on the system being backed up, and keep it for this rehearsal only.
2. After that backup, revoke it, and take the revocation export with `sudo deploy/monitor.sh clear-sessions` there. Copy `api-key-revocations.tsv` and `support-deletions.tsv` from its state directory to the test host's (root-only, mode 0600).
3. Restore. At step 9, require both replays, `restore_check` exit 0 and two identical `release_files` lines.
4. After step 10, both of these must print `401`:

```console
curl -s -o /dev/null -w '%{http_code}\n' -H 'Authorization: Bearer <revoked key>' https://<test host>/api/public/v1/bases/
curl -s -o /dev/null -w '%{http_code}\n' -H 'Authorization: Bearer <revoked key>' \
  -H 'Content-Type: application/json' -H 'Accept: application/json, text/event-stream' \
  -H 'MCP-Protocol-Version: 2026-07-28' -H 'Mcp-Method: tools/call' -H 'Mcp-Name: list_bases' \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"list_bases","arguments":{},"_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28","io.modelcontextprotocol/clientCapabilities":{}}}}' \
  https://<test host>/api/public/v1/mcp/
```

Revoke the key on the source system too, if the rehearsal ended before step 2.

### Local runs (not a gate result)

Runs made while Story 20.8 was built. They show that the tools work; they say nothing about the shared host.

| Date (UTC) | Where | Release | What | Outcome |
|------------|-------|---------|------|---------|
| 2026-12-27 | Windows laptop, two `runserver` processes, one scratch PostgreSQL 18 database | 3.0.38-dev, commit local | `public_api_load`, 20 samples, concurrency 4 | exit 0, six gates passed: 23 groups, 20 of 20 answered in each, worst p95 292 ms; 120 = 120 and 10 = 10 usage; longest lock wait 54 ms; stall 503 in 565-702 ms; no scan hit |
| 2026-12-27 | the same | the same | `public_api_scan_logs` over both servers' logs | exit 0, every count 0 |

## Connector acceptance (Story 20.5, FR-40, AD-22): pending

The owner runs this against the deployed server, once from hosted Claude and once from a ChatGPT connector. CI only proves the official Python SDK client; it does not prove that either hosted assistant connects.

**Wave 4 does not ship while either client is not a pass.**

### Server URL

```
https://www.mawareeth.com/api/public/v1/mcp/
```

Use exactly this: `www`, and the trailing slash. The apex domain answers with a redirect. There is no authentication and no API key.

### Before you start

- The release with Story 20.5 is deployed, and `PUBLIC_API_ENABLED` is not `False`.
- Each tool call uses one of the free requests an hour for the calling address: 60 by default, set by `PUBLIC_API_FREE_PER_IP_PER_HOUR`. A hosted connector calls from its provider's addresses, not yours, so other people's use may count against the same limit.
- In each client, add a custom connector (remote MCP server) with the URL above and no authentication. Start a new conversation with the connector turned on.

### Steps (UJ-7)

| Step | Do | Pass when |
|------|----|-----------|
| 0. Connect | Add the connector. | It connects and shows three tools: `list_relationships`, `list_bases`, `calculate_inheritance`. |
| 1. Look up | Send prompt 1. | The assistant calls `list_relationships` (and `list_bases`) before it calculates. |
| 2. Clarify | Watch for "uncles". | The assistant asks whether they are the grandmother's sons or her brothers. It does not guess. |
| 3. Calculate | Send prompt 2. | It calls `calculate_inheritance` comparing the Schools, and the fractions are exactly those below, not rounded. It says whether the Schools agree (for this family they do). It does not present them as a ruling. |
| 4. Disclaimer | Read the answer. | It shows the calculation-aid disclaimer. |
| 5. Link | Read the answer, then open the link and press its button. | It gives the Case link, and Mawareeth opens with the same family and the same fractions. |
| 6. Refusal | Send prompt 3. | It gives the refusal's reason and no numbers, its own included. |

Prompt 1:

> My grandmother died, leaving my grandfather, my mother and two uncles. Who gets what? Compare all the Sunni schools. Use Mawareeth.

Prompt 2:

> The uncles are my grandmother's sons and my mother is her daughter. My grandfather is her husband.

Expected: husband 1/4, each son 3/10, daughter (your mother) 3/20.

Prompt 3:

> Now calculate the same family under the Ja'fari school.

### Results

Record the date and the version the client shows (app or model version; "not shown" if it shows none). Result is pass, fail or pending.

Hosted Claude:

| Date | Client version | Step 0 | 1 | 2 | 3 | 4 | 5 | 6 | Result |
|------|----------------|--------|---|---|---|---|---|---|--------|
| pending | pending | pending | pending | pending | pending | pending | pending | pending | pending |

ChatGPT connector:

| Date | Client version | Step 0 | 1 | 2 | 3 | 4 | 5 | 6 | Result |
|------|----------------|--------|---|---|---|---|---|---|--------|
| pending | pending | pending | pending | pending | pending | pending | pending | pending | pending |

### If a step fails

A failure at step 0, or a tool that errors, is about the connection. A failure at steps 1 to 6 with the tools working is about how the assistant follows the tool descriptions and server instructions (`public_api/mcp.py`).

For a connection failure, read the web container's log on the server for lines starting `public_api mcp` (the other public endpoints write `public_api endpoint=...`), at the time of the attempt. Each has the tool, an outcome and the status, and nothing else about the request.

| Outcome | Meaning |
|---------|---------|
| no line at all | The request did not reach the app: check the URL, then Cloudflare's Security Events. A GET or DELETE also writes no such line: it gets a 405 and appears only in the access log. |
| `bad_origin` | The client sends an `Origin` that is not in `ALLOWED_ORIGINS`. |
| `invalid_params`, `header_mismatch`, `unsupported_version` | The client most likely speaks an older MCP revision than 2026-07-28, the only one served. An `initialize` request without `_meta` is logged as `invalid_params`. Anthropic's [documentation](https://claude.com/docs/connectors/building/elicitation.md) (read 2026-12-27) says that some Claude connections open with `initialize` and that a server of 2026-07-28 alone cannot answer them. This gate then shows the transport is not enough; decide before shipping. |
| `unknown_method`, `unknown_tool` | The client calls something the server does not offer. |
| `invalid_request`, `malformed_json`, `duplicate_key`, `too_large` | The client sends a message the server refuses. |
| `rate_limited` | The hourly limit is used up; retry after the time given. |
| `admission_unavailable`, `unavailable` | A server fault; see the `public_api failure` or `admission store failed` line beside it. |
| `discovered`, `tools_listed`, `notification`, `listed`, `calculated`, `schools_differ`, `refused` | Normal: the request was answered. |
| any other code on a tool line with status 200 | An input error in the arguments (for example `ambiguous_relationship`), which the assistant should resolve by asking. |
