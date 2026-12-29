---
title: 'Story 20.2: Publish the OpenAPI document and code lists'
type: 'feature'
created: '2026-12-27'
status: 'done'
baseline_revision: '9c8f15db7865ac4c612089bb065f3ee6295200da'
review_loop_iteration: 0
followup_review_recommended: false
context: ['{project-root}/_bmad-output/implementation-artifacts/epic-20-context.md', '{project-root}/AGENTS.md']
warnings: ['oversized']
deferred:
  - summary: >-
      Local test selection picks no public API test when a document input under api/ changes.
    evidence: |-
      `public_api/openapi.py` reads `MAX_NAME_LENGTH` from `api/anonymous_case.py`, but `scripts/test_changed.py`
      selects no `public_api` test for that file. GitHub Actions runs the full suite and catches it.
    location: >-
      scripts/test_changed.py:22
    severity: low
---

<intent-contract>

## Intent

**Problem:** A client of `POST /api/public/v1/calculate/` has no published description of it, and no way to look up valid relationship, School and Country codes or show their names in its user's language.

**Approach:** Add `GET relationships/`, `GET bases/` and `GET openapi.json` under `/api/public/v1/`. All three are built from the engine codes, preset registry and Locale catalogs that `calculate/` uses. The OpenAPI document is a committed, generated file, and a test fails with the differing codes when it is out of date.

## Boundaries & Constraints

**Always:**
- Relationship codes come from `public_api/codes.py`, Schools from `engine.contracts.codes.SCHOOLS`, Countries from `presets.registry`. Every code or `basis` a list returns is accepted by `calculate/`.
- A name is read strictly in its own Locale: a missing or empty catalog entry, or a missing Babel territory, raises. It never falls back to another language or to the code.
- `?locale=<live code>` returns names in that Locale; `?locale=all` returns every live Locale; no `locale` means English (owner decision, 2026-11-16, Story 20.3), as in `calculate/`.
- Preset entries show the current version, its `beta` state, and every version that can be pinned today. Unchecked, future-dated and blocked versions never appear.
- The document is OpenAPI 3.1, always generated without unchecked fixtures whatever the environment, and deterministic (stable order, UTF-8, LF).
- New endpoints keep 20.1's rules: sessionless, no authentication class, zero queries, no `Set-Cookie`, English JSON errors with a stable `error`, `never_cache`, absent when `PUBLIC_API_ENABLED` is off.
- The document says that clients must ignore response keys they do not know, so later stories can add keys within `/v1/`.

**Never:** Admission or real 429/401 behaviour (20.3, 20.6), Case link (20.4), MCP (20.5), API page (20.7). No change to `calculate/` responses, engine, preset files, translations or the production guard. No migration. No runtime dependency.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Relationships | `?locale=fr` | 200, every public code once, in engine order, French names | N/A |
| Bases | `?locale=ar` | 200, compare, five Schools (Ja'fari `supported: false`), live presets | N/A |
| Every Locale | `?locale=all` | 200, `names` has every live Locale | N/A |
| No Locale | no query, any `Accept-Language` | 200, names in `en` only | N/A |
| Locale not live | `?locale=de`, `?locale=` | no list | 400 `unsupported_locale`, `candidates` = live codes |
| Unknown or repeated parameter | `?lang=fr`, `?locale=fr&locale=en` | no list | 400 `unknown_key` or `invalid_request` |
| Wrong method | `POST relationships/` | no list | 405 `method_not_allowed`, `Allow` header, detail names GET |
| No live preset | registry empty | 200, `countries: []` | N/A |
| Missing name | catalog lacks a term | no partial list | build test fails; at run time 503 `unavailable` |
| Document | `GET openapi.json` | 200 `application/json`, equal to the committed file | N/A |
| Document out of date | code, School, preset version or anything else differs | test and `--check` fail | message names the added and removed codes |

</intent-contract>

## Code Map

- `public_api/codes.py` -- `PUBLIC_RELATIONSHIPS`, `engine_code`; catalog keys use the engine code (`relationship.uncle` names `full_paternal_uncle`).
- `engine/kinship.py` `RELATIONSHIP_GENDERS` -- gender by engine code.
- `public_api/request.py` -- the input contract to describe: key sets, bounds (`MAX_HEIRS`, `MAX_DEATHS`, `MAX_CHAIN`, `MAX_DECIMALS`), `DEFAULT_LOCALE`, every `RequestError` code. `ID_RE`, `EDGE_KINDS`, `FACT_QUESTIONS`, `GENDERS` are imported there. `api/anonymous_case.py` holds name length, amount and answer-value rules.
- `public_api/calculate.py` -- the output to describe: `_head`, `_shape`, `_basis_body`, `_schools`, `_heirs`, plus `bequest_prompt`, `questions`, `offsets`.
- `engine/contracts/presented.py` -- exact shape and vocabulary of rows, evidence, comparison, notices, refusals, bequest. `api/preview.py` `country_facts`, `country_offsets`, `bequest_choices` -- question, offset and prompt rows.
- `public_api/refusal_texts.py` `TEXTS` -- two refusal reasons beyond `codes.REFUSAL_REASONS`.
- `public_api/views.py` -- `CalculateView` holds the stateless setup, redacted failure log and `handle_exception`, whose 405 text says "only POST". Extract a shared base view.
- `public_api/middleware.py` -- `sessionless = True` is read from the view class.
- `presets/registry.py` -- `choices()` is the current version per Country, `basis_presets()` the keys of every resolvable version, `resolve()` one of them. `Registry(root, allow_unchecked=False)` is the production view. Read-only.
- `presentation/countries.py` `country_label` -- Babel name and version label; falls back silently to the id, so check the territory first.
- `i18n/__init__.py` -- `published_codes`, `catalog(code).terms[key].text` (strict), `term` (falls back, do not use for names), `currencies`.
- `i18n/tests.py` `required_keys` and `web/scripts/i18n.mjs` -- the existing catalog validators; relationship, School and `basis.*` keys are already required.
- `public_api/tests/base.py`, `tests/urls.py`, `tests/test_parity.py` -- test client held to zero queries, and family builders to reuse. CI runs with `DJANGO_ENV=production`.
- `scripts/test_changed.py` `ALSO`, `select` -- local test selection.

## Tasks & Acceptance

**Execution:**
- [x] `public_api/lists.py` -- `relationships(locale)` and `bases(locale)`, callable without HTTP for MCP later; strict names -- one source for endpoints and MCP.
- [x] `public_api/views.py`, `public_api/urls.py` -- shared stateless base view, the three GET views, strict query parsing. Log only a fixed outcome, status and latency.
- [x] `public_api/openapi.py` -- `build()` from the live vocabularies and constants, and `differences(document)` naming added and removed codes per list.
- [x] `public_api/management/commands/public_api_openapi.py` -- writes the file; `--check` exits non-zero with the differences.
- [x] `public_api/openapi.json` -- the generated file; the view serves it.
- [x] `pyproject.toml`, `uv.lock` -- add `openapi-spec-validator` and `jsonschema` to the `test` group only.
- [x] `scripts/test_changed.py` -- run the public API tests for i18n changes and its document test for `presets/<country>/` changes.
- [x] `public_api/tests/test_lists.py`, `test_openapi.py` -- every matrix row and the criteria below.

**Acceptance Criteria:**
- Given every code and `basis` the lists return, when each is sent to `calculate/`, then none is an input error, and only bases marked `supported: false` give `school_not_supported`.
- Given a registry holding unchecked, future-dated and blocked versions beside live ones, when `bases/` and the document are built, then only the live versions appear.
- Given the committed document, when validated, then it is valid OpenAPI 3.1 and describes all four paths, the bounds, the optional key header, and the 400, 401, 405, 413, 429 (with `Retry-After`) and 503 responses where they apply.
- Given real responses for School, compare agreeing, compare differing, Country with an estate and a bequest, refusal, facts-required and input errors, and real list responses, when validated against the document with undocumented keys forbidden, then all pass. Valid request bodies pass the request schema.
- Given every error code raised in `public_api`, when compared with the document's error enum, then the two sets are equal.
- Given a preset version, relationship or School added to or removed from the live registries, when the document test runs, then it fails and names that code.
- Given a request carrying a session cookie, when a new endpoint answers, then there are zero queries and no `Set-Cookie`.

## Spec Change Log

## Review Triage Log

### 2026-12-27 — Review pass

Reviewer: the combined call failed with codex (out of memory), gemini (not signed in, folder not trusted), hermes (provider 404) and qwen (free model withdrawn), so one Sonnet subagent ran all five layers.

- verdicts: 46 findings — high 0, medium 12, low 19, false 15, maybe-false 0
- findings:
  - `[false]` `[reject]` blind-hunter: document depends on the date — the story requires CI to fail when a preset goes live without regeneration, and the matrix fixes the served file as the committed one; `presets/README.md` now says when to regenerate
  - `[false]` `[reject]` blind-hunter: 401 and 429 published but not implemented — the story requires describing the key header and 429 before Stories 20.3 and 20.6 add them; production stays off until 20.3
  - `[low]` `[patch]` blind-hunter: calculate 404 missing from the document — reproduced; a 404 `Error` response is now described on `calculate/`
  - `[low]` `[reject]` blind-hunter: openapi.json accepts any query — true and harmless: the document takes no parameter; refusing them adds a branch
  - `[low]` `[reject]` blind-hunter: over 1000 parameters give an HTML 400 — reproduced (HTML 400), but no ordinary client sends over 1000 parameters and the fix adds a guard
  - `[medium]` `[patch]` blind-hunter: clients warned only about new keys — response enums are closed, so a strict client would fail on a new country; the description now says to accept unknown codes
  - `[medium]` `[patch]` blind-hunter: no guide says to regenerate the document — confirmed; added to `presets/README.md` and `i18n/ADD_A_LOCALE.md`
  - `[low]` `[reject]` blind-hunter: --check crashes on JSON that is not an object — reproduced; only a hand-broken generated file reaches it, and it still fails loudly
  - `[false]` `[reject]` blind-hunter: document served no-store without ETag — the approved contract requires `never_cache` on the new endpoints
  - `[low]` `[reject]` blind-hunter: request schema looser than the parser — the server answers a clear typed 400, and the schema cannot express every parser rule
  - `[low]` `[reject]` blind-hunter: bases/ repeats the registry gate per version — 56 gate runs confirmed, but a request takes 7 ms with 7 live versions; a fix needs a new registry function
  - `[false]` `[reject]` edge-case-hunter: version becomes eligible by date — the story requires CI to fail when a preset goes live without regeneration, and the matrix fixes the served file as the committed one; `presets/README.md` now says when to regenerate
  - `[low]` `[reject]` edge-case-hunter: over 1000 parameters — reproduced (HTML 400), but no ordinary client sends over 1000 parameters and the fix adds a guard
  - `[low]` `[reject]` edge-case-hunter: document parses to a non-object — reproduced; only a hand-broken generated file reaches it, and it still fails loudly
  - `[low]` `[reject]` edge-case-hunter: openapi.json query parameters ignored — true and harmless: the document takes no parameter; refusing them adds a branch
  - `[low]` `[reject]` edge-case-hunter: empty PresetId enum with no live preset — several countries are live and a registered version may not be unregistered
  - `[low]` `[reject]` edge-case-hunter: date rolls over between two registry reads — needs midnight between two calls in one request and an eligibility change; the answer is a retryable 503
  - `[low]` `[reject]` edge-case-hunter: OPTIONS marked with the request language — harmless metadata, handled as in `calculate/` since Story 20.1
  - `[low]` `[reject]` edge-case-hunter: claim: errors are English JSON — reproduced (HTML 400), but no ordinary client sends over 1000 parameters and the fix adds a guard
  - `[low]` `[patch]` edge-case-hunter: claim: responses described where they apply — reproduced; a 404 `Error` response is now described on `calculate/`
  - `[medium]` `[patch]` verification-gap: command write path and --check failures untested — `CommandTests` cover the written bytes and the missing, non-JSON and reformatted files
  - `[medium]` `[patch]` verification-gap: unreadable document 503 untested — now asserted, with the redacted log
  - `[medium]` `[patch]` verification-gap: published envelopes never validated — the envelope is now validated against the strict schema, with optional keys asserted present
  - `[low]` `[defer]` verification-gap: local test selection misses api/ inputs — filed evidence accepted; CI runs the full suite
  - `[false]` `[reject]` verification-gap: other: date-dependent staleness — the story requires CI to fail when a preset goes live without regeneration, and the matrix fixes the served file as the committed one; `presets/README.md` now says when to regenerate
  - `[false]` `[reject]` verification-gap: other: unimplemented 401 and 429 — the story requires describing the key header and 429 before Stories 20.3 and 20.6 add them; production stays off until 20.3
  - `[low]` `[patch]` verification-gap: other: ?format= 404 — reproduced; a 404 `Error` response is now described on `calculate/`
  - `[false]` `[reject]` intent-alignment: default Locale is English, not the registry default — the owner decision of 2026-11-16 (Story 20.3) says English and overrides the assumption
  - `[false]` `[reject]` intent-alignment: document changes within /v1/ — code lists must follow the registries by the same story; shapes change only by a new path
  - `[false]` `[reject]` intent-alignment: served file can lag the registry — the story requires CI to fail when a preset goes live without regeneration, and the matrix fixes the served file as the committed one; `presets/README.md` now says when to regenerate
  - `[false]` `[reject]` intent-alignment: key header and 429 exist only in the document — the story requires describing the key header and 429 before Stories 20.3 and 20.6 add them; production stays off until 20.3
  - `[false]` `[reject]` intent-alignment: missing names rely on existing validators plus a run-time 503 — the story asks for the existing validator; the strict read only adds to it
  - `[false]` `[reject]` intent-alignment: nothing exercises staleness by date in a deployment — the story requires CI to fail when a preset goes live without regeneration, and the matrix fixes the served file as the committed one; `presets/README.md` now says when to regenerate
  - `[false]` `[reject]` cross-story-contract: date-driven PresetId and x-live-presets — the story requires CI to fail when a preset goes live without regeneration, and the matrix fixes the served file as the committed one; `presets/README.md` now says when to regenerate
  - `[false]` `[reject]` cross-story-contract: 401 and 429 never produced — the story requires describing the key header and 429 before Stories 20.3 and 20.6 add them; production stays off until 20.3
  - `[low]` `[patch]` cross-story-contract: 404 not in the responses — reproduced; a 404 `Error` response is now described on `calculate/`
  - `[low]` `[reject]` cross-story-contract: HTML 400 matches no documented shape — reproduced (HTML 400), but no ordinary client sends over 1000 parameters and the fix adds a guard
  - `[low]` `[reject]` cross-story-contract: invalid dates and zero amounts pass the schema — the server answers a clear typed 400, and the schema cannot express every parser rule
  - `[false]` `[reject]` cross-story-contract: unknown preset_id rejected by the schema, refused by the server — deliberate and tested: the enum lists what a client should send, and the refusal is described
  - `[medium]` `[patch]` cross-story-contract: calculate 503 not validated — the envelope is now validated against the strict schema, with optional keys asserted present
  - `[medium]` `[patch]` cross-story-contract: openapi.json 503, 405 and 406 not validated — the envelope is now validated against the strict schema, with optional keys asserted present
  - `[medium]` `[patch]` cross-story-contract: list 400, 405, 406 and 503 not validated — the envelope is now validated against the strict schema, with optional keys asserted present
  - `[medium]` `[patch]` cross-story-contract: citation_missing not validated — the envelope is now validated against the strict schema, with optional keys asserted present
  - `[medium]` `[patch]` cross-story-contract: bequest.voluntary not validated — the envelope is now validated against the strict schema, with optional keys asserted present
  - `[medium]` `[patch]` cross-story-contract: question.share not validated — the envelope is now validated against the strict schema, with optional keys asserted present
  - `[medium]` `[patch]` cross-story-contract: empty countries not validated — the envelope is now validated against the strict schema, with optional keys asserted present

### 2026-12-27 — Review pass (follow-up)

Reviewer: codex (OpenAI Codex CLI, deep tier) ran all five layers in one read-only call, on the diff `9c8f15db..8a82543c` only; each finding was judged against the code at HEAD, after Story 20.8.

- verdicts: 69 findings — high 0, medium 11, low 47, false 11, maybe-false 0
- findings:
  - `[false]` `[reject]` blind-hunter: CountryBasis lists only live preset ids — carried: deliberate and tested; the enum lists what a client should send, and the refusal is described
  - `[low]` `[reject]` blind-hunter: estate and offset amounts are an unrestricted string — carried: the server answers a clear typed 400, and the schema cannot express every parser rule
  - `[low]` `[reject]` blind-hunter: every question accepts every answer value — carried: the server answers a clear typed 400, and the schema cannot express every parser rule
  - `[low]` `[reject]` blind-hunter: an answer without its required person validates — carried: the server answers a clear typed 400, and the schema cannot express every parser rule
  - `[low]` `[reject]` blind-hunter: impossible calendar dates pass the version pattern — carried: the server answers a clear typed 400, and the schema cannot express every parser rule
  - `[low]` `[reject]` blind-hunter: response enums are closed although new codes may come — true, but the description tells clients to accept unknown codes, and the story wants the live codes in the document; open response enums would need a second set of vocabularies
  - `[low]` `[patch]` blind-hunter: a changed code inside a schema is not named — `differences` now collects the enums at any depth under each schema name; a test changes a notice code
  - `[low]` `[reject]` blind-hunter: --check crashes on JSON of the wrong structure — carried: only a hand-broken generated file reaches it, and it still fails loudly
  - `[low]` `[reject]` blind-hunter: the file is rewritten in place while it can be read — only the developer command writes the file, never a running server, and a truncated file fails the freshness test; the fix adds a temporary file
  - `[low]` `[reject]` blind-hunter: openapi.json ignores its query — carried: harmless, the document takes no parameter; refusing them adds a branch
  - `[low]` `[reject]` blind-hunter: too many query fields give a framework 400 — carried: no ordinary client sends over 1000 parameters and the fix adds a guard
  - `[low]` `[reject]` blind-hunter: bases/ scans the registry once per version — carried: a request takes 7 ms with 7 live versions; a fix needs a new registry function
  - `[low]` `[reject]` blind-hunter: a listing can span midnight — carried: needs midnight between two registry reads and an eligibility change; the answer is a retryable 503
  - `[low]` `[patch]` blind-hunter: the preset test fails when unchecked fixtures are enabled — reproduced with `PRESETS_ALLOW_UNCHECKED=True` (2 failures); the shared test base now sets it to False
  - `[low]` `[patch]` blind-hunter: tests assume that German is never published — the public list and document tests now ask for `xx`, which is no language
  - `[low]` `[reject]` edge-case-hunter: too many query fields — carried: no ordinary client sends over 1000 parameters and the fix adds a guard
  - `[low]` `[reject]` edge-case-hunter: OPTIONS answers 200 metadata — true (200 metadata, no family data, not counted); no ordinary client meets it and the fix adds a method restriction
  - `[low]` `[reject]` edge-case-hunter: eligibility changes between two registry reads — carried: needs midnight between two registry reads and an eligibility change; the answer is a retryable 503
  - `[false]` `[reject]` edge-case-hunter: a catalog can declare another Locale than its file name — `i18n/tests.py:287` fails the build when it does
  - `[low]` `[reject]` edge-case-hunter: a lone surrogate in catalog text breaks rendering — catalogs are committed and reviewed text, none holds one, and the fix adds a guard
  - `[low]` `[reject]` edge-case-hunter: generation can stop after truncating the file — only the developer command writes the file, never a running server, and a truncated file fails the freshness test; the fix adds a temporary file
  - `[false]` `[reject]` edge-case-hunter: the view can serve an invalid document — the served file is the committed one, and a test holds it byte for byte to the generator
  - `[low]` `[reject]` edge-case-hunter: the document parses to a non-object — carried: only a hand-broken generated file reaches it, and it still fails loudly
  - `[low]` `[reject]` edge-case-hunter: a stale enum holds non-string codes — only a hand-broken generated file reaches it, and it still fails loudly
  - `[false]` `[reject]` edge-case-hunter: an error constructor called with keywords crashes the code test — no such call exists, and the test would fail loudly
  - `[low]` `[patch]` edge-case-hunter: unchecked fixtures enabled in the preset test — reproduced with `PRESETS_ALLOW_UNCHECKED=True` (2 failures); the shared test base now sets it to False
  - `[low]` `[patch]` edge-case-hunter: German becomes a published Locale — the public list and document tests now ask for `xx`, which is no language
  - `[low]` `[reject]` edge-case-hunter: claim: strict query parsing on all three views — carried: harmless, the document takes no parameter; refusing them adds a branch
  - `[false]` `[reject]` edge-case-hunter: claim: valid request bodies pass the schema — carried: deliberate and tested; the enum lists what a client should send, and the refusal is described
  - `[low]` `[patch]` edge-case-hunter: claim: differences name the codes — `differences` now collects the enums at any depth under each schema name; a test changes a notice code
  - `[medium]` `[patch]` verification-gap: operation-to-schema references can drift — real bodies are now validated through the schema their own path and status reference; swapping the two list schemas fails
  - `[medium]` `[patch]` verification-gap: localized names can be wrong under the right key — `all` names are now compared with each Locale's catalog and Babel territory
  - `[medium]` `[patch]` verification-gap: the missing-name test cannot see a fallback — only the French catalog is now broken, for `fr` and `all`; a fallback to English fails the test
  - `[medium]` `[patch]` verification-gap: a nested basis can point to another choice — each nested basis is now asserted exactly, and the Basis `calculate/` echoes must equal it
  - `[medium]` `[patch]` verification-gap: version state and date have no independent check — a new test adds a later version with another `beta` state and compares every row and its date
  - `[low]` `[patch]` verification-gap: the empty registry never builds the document — the document is now built and validated with no live preset
  - `[low]` `[patch]` verification-gap: nested vocabulary diagnostics are untested — `differences` now collects the enums at any depth under each schema name; a test changes a notice code
  - `[low]` `[patch]` verification-gap: the local test selection has no test — `LocalTestSelectionTests` checks a catalog, a preset and a checklist
  - `[low]` `[patch]` verification-gap: other: fixtures in the preset test — reproduced with `PRESETS_ALLOW_UNCHECKED=True` (2 failures); the shared test base now sets it to False
  - `[low]` `[reject]` verification-gap: other: structurally malformed JSON — carried: only a hand-broken generated file reaches it, and it still fails loudly
  - `[false]` `[reject]` verification-gap: other: keyword-only error constructor — no such call exists, and the test would fail loudly
  - `[false]` `[reject]` intent-alignment: an unknown preset id is left out of request validation — carried: deliberate and tested; the enum lists what a client should send, and the refusal is described
  - `[low]` `[reject]` intent-alignment: some invalid inputs still validate — carried: the server answers a clear typed 400, and the schema cannot express every parser rule
  - `[medium]` `[patch]` intent-alignment: the failure fixture cannot prove Locale isolation — only the French catalog is now broken, for `fr` and `all`; a fallback to English fails the test
  - `[medium]` `[patch]` intent-alignment: the row and its resolved basis are not compared — each nested basis is now asserted exactly, and the Basis `calculate/` echoes must equal it
  - `[false]` `[reject]` intent-alignment: the served file can lag the registry by date — carried: the story requires CI to fail until the document is regenerated; `presets/README.md` says when
  - `[low]` `[patch]` intent-alignment: nested enum changes get a generic diagnostic — `differences` now collects the enums at any depth under each schema name; a test changes a notice code
  - `[low]` `[reject]` intent-alignment: response enums are closed — true, but the description tells clients to accept unknown codes, and the story wants the live codes in the document; open response enums would need a second set of vocabularies
  - `[low]` `[reject]` intent-alignment: the document view accepts any query — carried: harmless, the document takes no parameter; refusing them adds a branch
  - `[low]` `[reject]` intent-alignment: too many query fields escape the JSON errors — carried: no ordinary client sends over 1000 parameters and the fix adds a guard
  - `[false]` `[reject]` intent-alignment: the endpoints are no longer free of queries — Story 20.3 added admission on purpose; its own tests cover those queries
  - `[false]` `[reject]` cross-story-contract: an accepted country request fails the schema — carried: deliberate and tested; the enum lists what a client should send, and the refusal is described
  - `[false]` `[reject]` cross-story-contract: the MCP input schema inherits the live-country enum — same deliberate choice: the enum lists what a client should send; MCP is Story 20.5
  - `[low]` `[reject]` cross-story-contract: amount schema hides the bounds — carried: the server answers a clear typed 400, and the schema cannot express every parser rule
  - `[low]` `[reject]` cross-story-contract: answers lose their question-specific types — carried: the server answers a clear typed 400, and the schema cannot express every parser rule
  - `[low]` `[reject]` cross-story-contract: date syntax is not date validity — carried: the server answers a clear typed 400, and the schema cannot express every parser rule
  - `[low]` `[reject]` cross-story-contract: the comparison schema allows impossible combinations — the responses the server really sends do validate; only a server fault would produce this body, and `presented.py` checks it first; a stricter schema adds conditional branches
  - `[low]` `[reject]` cross-story-contract: a resolved country may lack its metadata — the responses the server really sends do validate; only a server fault would produce this body, and `presented.py` checks it first; a stricter schema adds conditional branches
  - `[low]` `[reject]` cross-story-contract: refusal fields are optional whatever the reason — the responses the server really sends do validate; only a server fault would produce this body, and `presented.py` checks it first; a stricter schema adds conditional branches
  - `[low]` `[reject]` cross-story-contract: proof parameters and zero denominators validate — the responses the server really sends do validate; only a server fault would produce this body, and `presented.py` checks it first; a stricter schema adds conditional branches
  - `[low]` `[reject]` cross-story-contract: direction enums are wider than the wire — the responses the server really sends do validate; only a server fault would produce this body, and `presented.py` checks it first; a stricter schema adds conditional branches
  - `[low]` `[reject]` cross-story-contract: `locales` and the keys of `names` are not tied — JSON Schema cannot express it, the description says it, and `names` is now checked against every Locale
  - `[low]` `[reject]` cross-story-contract: a cached schema rejects a new code — true, but the description tells clients to accept unknown codes, and the story wants the live codes in the document; open response enums would need a second set of vocabularies
  - `[low]` `[reject]` cross-story-contract: MCP treats a null locale as left out — Story 20.5 code; more lenient than its schema and answers in English
  - `[medium]` `[patch]` cross-story-contract: schools_differ with bequest_prompt not validated — a real response with the prompt is now validated
  - `[medium]` `[patch]` cross-story-contract: schools_differ with names not validated — the same response now has named heirs
  - `[medium]` `[patch]` cross-story-contract: facts_required with estate_required not validated — a real response to a gift without an estate is now validated
  - `[medium]` `[patch]` cross-story-contract: calculate 406 not validated — now validated against the document
  - `[low]` `[reject]` cross-story-contract: OPTIONS envelope is undocumented — true (200 metadata, no family data, not counted); no ordinary client meets it and the fix adds a method restriction

## Design Notes

`names` is always a map, so one Locale and all Locales have the same shape. `basis` can be sent unchanged to `calculate/`.

```json
{"locales": ["en"], "relationships": [{"code": "full_paternal_uncle", "gender": "male", "names": {"en": "..."}}]}
{"locales": ["en"], "compare": {"basis": {"kind": "compare"}, "names": {"en": "..."}},
 "schools": [{"code": "jafari", "supported": false, "basis": {"kind": "school", "school": "jafari"}, "names": {}}],
 "countries": [{"code": "sa", "preset_version": "2025-02-21", "beta": true, "names": {},
   "basis": {"kind": "country", "preset_id": "sa", "preset_version": "2025-02-21"},
   "versions": [{"preset_version": "2025-02-21", "current": true, "beta": true, "labels": {}}]}]}
```

- The document lists the live presets in an `x-live-presets` array of `{preset_id, preset_version, versions}` on the Country basis schema, beside the `preset_id` enum, so a new version of a known Country is also detected. A version that becomes live on a later date fails the test from that day until the file is regenerated, which is intended.
- The key header is `Authorization: Bearer <key>`, optional (`security: [{}, {apiKey: []}]`). Admission and keys arrive in 20.3 and 20.6; production stays off until 20.3, so describing 429 and 401 now misleads no client.

## Verification

**Commands:**
- `uv run python manage.py public_api_openapi --check` -- expected: exit 0
- `uv run python scripts/test_changed.py --list` -- expected: includes the `public_api` tests
- `uv run python scripts/test_changed.py` -- expected: all pass
- `uv run python manage.py makemigrations --check --dry-run` -- expected: no changes

## Auto Run Result

Status: done

**Summary:** Added `GET relationships/`, `GET bases/` and `GET openapi.json` under `/api/public/v1/`, built from the codes, registries and catalogs `calculate/` uses. The document is a committed, generated file; a test and `public_api_openapi --check` fail with the differing codes when it is out of date.

**Files changed:**
- `public_api/lists.py` -- the two code lists, callable without HTTP, with strict names.
- `public_api/openapi.py`, `public_api/openapi.json`, `public_api/management/commands/public_api_openapi.py` -- the generator, its output and the write/check command.
- `public_api/views.py`, `public_api/urls.py` -- shared stateless base view and three GET routes.
- `public_api/tests/test_lists.py`, `public_api/tests/test_openapi.py` -- matrix, contract and drift tests.
- `presets/README.md`, `i18n/ADD_A_LOCALE.md` -- when to regenerate the document.
- `scripts/test_changed.py` -- selects the public API tests for i18n and preset changes.
- `pyproject.toml`, `uv.lock` -- `jsonschema` and `openapi-spec-validator`, test group only.

**Review:** 6 entries patched (high 0, medium 5, low 1) and 1 deferred. Rejected, one line per cause:
- document depends on the date: the story requires CI to fail when a preset goes live without regeneration, and the matrix fixes the served file as the committed one; `presets/README.md` now says when to regenerate.
- 401 and 429 published but not implemented: the story requires describing the key header and 429 before Stories 20.3 and 20.6 add them; production stays off until 20.3.
- openapi.json accepts any query: true and harmless: the document takes no parameter; refusing them adds a branch.
- over 1000 parameters give an HTML 400: reproduced (HTML 400), but no ordinary client sends over 1000 parameters and the fix adds a guard.
- --check crashes on JSON that is not an object: reproduced; only a hand-broken generated file reaches it, and it still fails loudly.
- document served no-store without ETag: the approved contract requires `never_cache` on the new endpoints.
- request schema looser than the parser: the server answers a clear typed 400, and the schema cannot express every parser rule.
- bases/ repeats the registry gate per version: 56 gate runs confirmed, but a request takes 7 ms with 7 live versions; a fix needs a new registry function.
- empty PresetId enum with no live preset: several countries are live and a registered version may not be unregistered.
- date rolls over between two registry reads: needs midnight between two calls in one request and an eligibility change; the answer is a retryable 503.
- OPTIONS marked with the request language: harmless metadata, handled as in `calculate/` since Story 20.1.
- default Locale is English, not the registry default: the owner decision of 2026-11-16 (Story 20.3) says English and overrides the assumption.
- document changes within /v1/: code lists must follow the registries by the same story; shapes change only by a new path.
- missing names rely on existing validators plus a run-time 503: the story asks for the existing validator; the strict read only adds to it.
- unknown preset_id rejected by the schema, refused by the server: deliberate and tested: the enum lists what a client should send, and the refusal is described.

**Follow-up review recommended:** true (five medium entries patched). Unverified risk: the implementer and the only reviewer were the same model, so no other model has reviewed the published contract in depth.

**Verification:** `public_api_openapi --check` exit 0; `makemigrations --check --dry-run` no changes; `scripts/test_changed.py` 216 tests, OK, 1 skipped. The full suite was not run; GitHub Actions runs it on the pull request.

**Residual risks:** A preset version that goes live by date fails CI, for every pull request, until the document is regenerated. Stories 20.3 and 20.6 must add their 429 and 401 codes to `ERROR_CODES`, and describe them on the lists if those are limited too.

### Follow-up review (2026-12-27)

**Summary:** A second model reviewed this story's own diff, and found no real response that the published contract describes wrongly; the schemas are only looser than the server in places. The fixes are one diagnostic and stronger tests; `openapi.json` and every endpoint are unchanged.

**Files changed:**
- `public_api/openapi.py` -- `differences` also names a changed code inside a schema, such as a notice or a proof rule.
- `public_api/tests/test_openapi.py` -- bodies validated through their own path and status; four more response variants; the document built with no live preset.
- `public_api/tests/test_lists.py` -- names, nested bases and version rows compared with their sources; the missing-name test can see a fallback.
- `public_api/tests/base.py` -- the tests do not depend on `PRESETS_ALLOW_UNCHECKED`.
- `mawareeth/tests.py` -- the local test selection for catalogs and presets.

**Review:** 14 entries patched (high 0, medium 9, low 5), nothing deferred. Rejected, one line per cause:
- CountryBasis lists only live preset ids: deliberate and tested; the enum lists what a client should send, and the refusal is described.
- estate and offset amounts are an unrestricted string: the server answers a clear typed 400, and the schema cannot express every parser rule.
- response enums are closed although new codes may come: true, but the description tells clients to accept unknown codes, and the story wants the live codes in the document; open response enums would need a second set of vocabularies.
- --check crashes on JSON of the wrong structure: only a hand-broken generated file reaches it, and it still fails loudly.
- the file is rewritten in place while it can be read: only the developer command writes the file, never a running server, and a truncated file fails the freshness test; the fix adds a temporary file.
- openapi.json ignores its query: harmless, the document takes no parameter; refusing them adds a branch.
- too many query fields give a framework 400: no ordinary client sends over 1000 parameters and the fix adds a guard.
- bases/ scans the registry once per version: a request takes 7 ms with 7 live versions; a fix needs a new registry function.
- a listing can span midnight: needs midnight between two registry reads and an eligibility change; the answer is a retryable 503.
- OPTIONS answers 200 metadata: true (200 metadata, no family data, not counted); no ordinary client meets it and the fix adds a method restriction.
- a catalog can declare another Locale than its file name: `i18n/tests.py:287` fails the build when it does.
- a lone surrogate in catalog text breaks rendering: catalogs are committed and reviewed text, none holds one, and the fix adds a guard.
- the view can serve an invalid document: the served file is the committed one, and a test holds it byte for byte to the generator.
- a stale enum holds non-string codes: only a hand-broken generated file reaches it, and it still fails loudly.
- an error constructor called with keywords crashes the code test: no such call exists, and the test would fail loudly.
- the served file can lag the registry by date: the story requires CI to fail until the document is regenerated; `presets/README.md` says when.
- the endpoints are no longer free of queries: Story 20.3 added admission on purpose; its own tests cover those queries.
- the MCP input schema inherits the live-country enum: same deliberate choice: the enum lists what a client should send; MCP is Story 20.5.
- the comparison schema allows impossible combinations: the responses the server really sends do validate; only a server fault would produce this body, and `presented.py` checks it first; a stricter schema adds conditional branches.
- `locales` and the keys of `names` are not tied: JSON Schema cannot express it, the description says it, and `names` is now checked against every Locale.
- MCP treats a null locale as left out: Story 20.5 code; more lenient than its schema and answers in English.

**Follow-up review recommended:** false (no high entry patched).

**Verification:** `public_api_openapi --check` exit 0; `makemigrations --check --dry-run` no changes; `scripts/test_changed.py --base HEAD` 386 tests, OK, 1 skipped; `test_lists` and `test_openapi` also pass with `PRESETS_ALLOW_UNCHECKED=True`. Four faults put in by hand (English fallback, wrong nested School, one date for every version, swapped list schemas) each failed the new tests. The full suite was not run; GitHub Actions runs it on the pull request.

**Residual risks:** A preset version that goes live by date still fails CI until the document is regenerated. A client that enforces the response enums of an old copy of the document rejects a new code; the description tells it not to.
