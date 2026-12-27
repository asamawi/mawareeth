# Wave 4 checklist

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

> The uncles are my grandmother's sons. My grandfather is her husband.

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

For a connection failure, read the web container's log on the server for lines starting `public_api mcp`, at the time of the attempt. Each has the tool, an outcome and the status, and nothing else about the request.

| Outcome | Meaning |
|---------|---------|
| no line at all | The request did not reach the app: check the URL, then Cloudflare's Security Events. A GET or DELETE also writes no such line: it gets a 405 and appears only in the access log. |
| `bad_origin` | The client sends an `Origin` that is not in `ALLOWED_ORIGINS`. |
| `invalid_params`, `header_mismatch`, `unsupported_version` | The client most likely speaks an older MCP revision than 2026-07-28, the only one served. This gate then shows the transport is not enough; decide before shipping. |
| `unknown_method`, `unknown_tool` | The client calls something the server does not offer. |
| `invalid_request`, `malformed_json`, `duplicate_key`, `too_large` | The client sends a message the server refuses. |
| `rate_limited` | The hourly limit is used up; retry after the time given. |
| `admission_unavailable`, `unavailable` | A server fault; see the `public_api failure` or `admission store failed` line beside it. |
| `discovered`, `tools_listed`, `notification`, `listed`, `calculated`, `schools_differ`, `refused` | Normal: the request was answered. |
| any other code on a tool line with status 200 | An input error in the arguments (for example `ambiguous_relationship`), which the assistant should resolve by asking. |
