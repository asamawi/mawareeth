---
title: 'Story 20.1: Calculate a family through the public endpoint'
type: 'feature'
created: '2026-12-26'
status: 'done'
baseline_commit: '69063568ee35d548a9eab7ba16757ee14dc18d59'
route: 'dispatch'
review_loop_iteration: 0
context: ['{project-root}/_bmad-output/implementation-artifacts/epic-20-context.md', '{project-root}/AGENTS.md']
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Apps and AI assistants cannot get a Mawareeth calculation without driving the web Interview, so they guess shares.

**Approach:** Add a `public_api` app with one stateless endpoint, `POST /api/public/v1/calculate/`. It turns a strict JSON request into the engine's `Family`, calls `presentation.outcome` and `presentation.present`, and returns the same fractions, statuses and proof as the web app.

## Boundaries & Constraints

**Always:**
- Shares, comparison, rounding, labels and notices come only from `presentation`. A Country Basis resolves through `presets.registry`; an omitted `preset_version` means the current one, and the response always names the version used.
- Check bounds before any engine work: body 64 KiB, 50 Heirs in total, 2 later deaths, parent chain 6 links and no cycle. Exactly 50 + 2 succeeds. A 10 s execution budget is checked between stages.
- Unknown keys, bad links and answers about the wrong person are typed errors, never silently dropped.
- Public codes are the engine's, except `full_paternal_uncle` and `son_of_full_paternal_uncle` replace `uncle` and `son_of_uncle`, which are rejected as ambiguous with candidates. One small map holds this, for Story 20.2 to reuse.
- School and compare answers carry the web app's Obligatory-bequest prompt when it applies, through one helper extracted from `api/preview.py`.
- Zero ORM queries. CSRF-exempt, no authentication class, never reads or sets the session cookie.
- Names appear only in their own response. Logs hold a fixed outcome code, status, latency and Heir count: no body, name, family, key, exception message or locals.
- `PUBLIC_API_ENABLED` decides whether the route exists: on by default outside production, off in production, and settings refuse to start with it on in production until Story 20.3 removes that guard.

**Never:** OpenAPI and list endpoints (20.2), rate limits (20.3), Case link (20.4), MCP (20.5), API keys (20.6). No change to engine answers, `PresentedResult`, preset files or translations. No migration.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| School or Country answer | valid family | 200 `status:"calculated"`, one entry per Heir | N/A |
| Compare, Schools agree | `basis.kind:"compare"` | 200 `calculated`, agreement stated | N/A |
| Compare, Schools differ | same | 200 `status:"schools_differ"`, each School's shares, no single answer | N/A |
| Refusal | Ja'fari, Malikiyya, impossible family, unavailable pin | 200 `{status:"refused", reason, text, disclaimer}`, no shares | N/A |
| Country facts missing | no `answers` | 200 refused `facts_required`, plus `questions` listing what to answer | N/A |
| Unknown or ambiguous code | `"cousin"`, `"uncle"` | no numbers | 400 `unknown_relationship` or `ambiguous_relationship`, with `candidates` |
| Too much | 51 Heirs, 3 deaths, deep chain | no engine call | 400 `too_many_heirs`, `too_many_deaths`, `graph_too_deep` |
| Large body | over 64 KiB | not parsed | 413 `too_large` |
| Malformed request, bad link, non-live Locale, bad amount | — | no engine call | 400 with a specific code |
| Unexpected failure or budget passed | — | no partial result | 503 `unavailable` |

</frozen-after-approval>

## Code Map

- `presentation/{compare,present}.py` -- `outcome`, `refused_outcome` (spouse of the Deceased's own sex) and `present`. Reuse unchanged.
- `api/preview.py` -- `_country_preview` shows how to resolve, label and present a Country Basis, including `citation_missing`; `country_facts` gives question rows; `bequest_choices` gives the prompt.
- `calc/adapters.py` `family_from_session` -- the `Family` document to match, including one person heading several estates. Gifts and bequests go to the engine only when `engine.offset_questions` asks.
- `engine/contracts/family.py` `parse_family` -- final structural check. `engine/placement.py` `ANCHORS` with `api/anonymous_case.py` `_edge_valid` -- which links are allowed.
- `api/anonymous_case.py` -- `clean_name`, `_answer_orders`, `_clean_offsets` hold the rules to match. They drop bad input; this endpoint rejects it.
- `support/views.py` `TicketCreateView.initial` -- bounded body read before DRF parses.
- `api/views.py` `ApiView`, `PreviewView` -- `login_not_required`, and logging an error's type and frames only.
- `mawareeth/settings.py` `PRESETS_ALLOW_UNCHECKED` -- pattern for the production guard. CI runs tests with `DJANGO_ENV=production`, so tests need their own URLconf.
- `engine/tests/corpus.py`, `engine/tests/test_layered.py` -- shared known-answer families.

## Tasks & Acceptance

**Execution:**
- [x] `public_api/{__init__,apps,urls}.py`, `mawareeth/settings.py`, `mawareeth/urls.py`, `scripts/test_changed.py` -- register the app, flag and route -- the route is absent when off.
- [x] `public_api/codes.py` -- public relationship codes and candidates for ambiguous or unknown terms -- the one source 20.2 reuses.
- [x] `public_api/request.py` -- strict parser from JSON to `Family`, basis, currency and Locale, with bounds and typed errors.
- [x] `public_api/calculate.py` -- resolve, evaluate, present and shape the response, with the time budget -- callable without HTTP, for MCP later.
- [x] `public_api/views.py` -- the bounded, stateless view and redacted outcome log.
- [x] `public_api/tests/` -- every matrix row, parity, privacy, bounds and settings guard.

**Acceptance Criteria:**
- Given the shared known-answer families, when each is calculated publicly and through `api.preview`, then fractions, statuses and proof codes are equal for every School, compare and each live preset with its facts answered.
- Given a descendant of a child who died before the Deceased and a preset with bequest rules, when links, answers and gifts are sent, then the bequest matches the web app's.
- Given success, refusal, error and exception requests with distinctive names, when logs are captured, then no name, relationship or amount appears.
- Given a request carrying a session cookie, when it is answered, then there are zero queries and no `Set-Cookie`.
- Given each live Locale, when a family is calculated, then all text is in that Locale; an omitted Locale gives English.

## Implementation Notes

## Spec Change Log

## Review Triage Log

| Layer | Finding | Verdict | Route | Evidence |
|---|---|---|---|---|
| blind-hunter | unknown key crashes | high | patch | Reproduced: key `\ud800` gives an HTML 500 after the view has returned. |
| blind-hunter | contradictory parentage | medium | patch | Reproduced: a child with two mothers gets shares under sa, jo and lb. The claimed dependence on link order did not reproduce. |
| blind-hunter | reversed spouse link | low | patch | Reproduced: both directions accepted; shares stay correct. Direct correction. |
| blind-hunter | budget misses two returns | medium | patch | Confirmed in `calculate.py`: this path has no check between the stages, against the spec. |
| blind-hunter | budget cannot interrupt a stage | false | reject | The spec states the engine is not interrupted mid-stage; bounds limit the work and Gunicorn kills at 60 s. |
| blind-hunter | any media type | low | reject | JSON is accepted under any content type; no cookie or authority is involved, and a check adds a branch. |
| blind-hunter | gifts and bequests not applied silently | false | reject | The approved spec sends gifts and bequests only when the preset asks, as the web app does. Raised with the owner at presentation. |
| blind-hunter | unavailable preset skips currency check | low | reject | The answer is a refusal without numbers, so the unchecked amount changes nothing. |
| blind-hunter | identity shape differs | medium | patch | Confirmed: `_schools` and `_heirs` give the same person different shapes, costly to change once clients exist. |
| blind-hunter | vocabulary derived from the engine | low | reject | No collision or unintended code exists today; the public list is Story 20.2. |
| blind-hunter | unknown key reflected | low | patch | The text goes only to its own caller and is never logged; the docstring overclaims and is corrected. |
| blind-hunter | parity drops links | medium | patch | Confirmed in `test_parity.py`: the two sides can differ in input. |
| blind-hunter | parity sends engine codes | medium | patch | Confirmed in `test_parity.py`: the two sides can differ in input. |
| blind-hunter | comparison fields stripped | medium | patch | Confirmed: parity strips or skips these fields and no other test checks them. |
| blind-hunter | locale test unordered | medium | patch | Confirmed: both sides are sorted before comparison. |
| blind-hunter | stream limit untested | medium | patch | Confirmed: the test client always sends a true Content-Length. |
| blind-hunter | depth boundary untested | medium | patch | Confirmed: only seven links and a cycle are tested. |
| blind-hunter | selector misses inputs | low | patch | Confirmed for country files in `select`; direct one-line correction. |
| edge-case-hunter | surrogate key | high | patch | Reproduced: key `\ud800` gives an HTML 500 after the view has returned. |
| edge-case-hunter | spouse both ways | low | patch | Reproduced: both directions accepted; shares stay correct. Direct correction. |
| edge-case-hunter | two mothers | medium | patch | Reproduced: a child with two mothers gets shares under sa, jo and lb. The claimed dependence on link order did not reproduce. |
| edge-case-hunter | same-gender parents | medium | patch | Reproduced: a child with two mothers gets shares under sa, jo and lb. The claimed dependence on link order did not reproduce. |
| edge-case-hunter | link contradicts another estate | maybe-false | defer | `a` and `b` both sons, `b` also son of `a`: calculated with and without the link, so not caused by link checks. Medium, unverified: the web app shares the path. |
| edge-case-hunter | gift with a trailing zero decimal | low | reject | `1.000` SAR for a gift is the value 1; nothing is miscounted. |
| edge-case-hunter | unavailable preset, bad amount | low | reject | The answer is a refusal without numbers, so the unchecked amount changes nothing. |
| edge-case-hunter | slow resolve, unavailable | medium | patch | Confirmed in `calculate.py`: this path has no check between the stages, against the spec. |
| edge-case-hunter | slow family build | medium | patch | Confirmed in `calculate.py`: this path has no check between the stages, against the spec. |
| edge-case-hunter | slow offset discovery | false | reject | The spec states the engine is not interrupted mid-stage; bounds limit the work and Gunicorn kills at 60 s. |
| edge-case-hunter | slow citation refusal | medium | patch | Confirmed in `calculate.py`: this path has no check between the stages, against the spec. |
| edge-case-hunter | slow fact discovery | false | reject | The spec states the engine is not interrupted mid-stage; bounds limit the work and Gunicorn kills at 60 s. |
| edge-case-hunter | stage never returns | false | reject | The spec states the engine is not interrupted mid-stage; bounds limit the work and Gunicorn kills at 60 s. |
| edge-case-hunter | unrelated media type | low | reject | JSON is accepted under any content type; no cookie or authority is involved, and a check adds a branch. |
| edge-case-hunter | Accept or format | medium | patch | Reproduced: 404, 405 and 406 have an Arabic `detail` and no `error`. |
| edge-case-hunter | serialization fails after logging | high | patch | Same cause as the surrogate key, the only unencodable value found. |
| edge-case-hunter | parity edges | medium | patch | Confirmed in `test_parity.py`: the two sides can differ in input. |
| edge-case-hunter | parity died-before codes | medium | patch | Confirmed in `test_parity.py`: the two sides can differ in input. |
| edge-case-hunter | swapped translations | medium | patch | Confirmed: both sides are sorted before comparison. |
| edge-case-hunter | country file selection | low | patch | Confirmed for country files in `select`; direct one-line correction. |
| edge-case-hunter | messages.ts selection | low | reject | CI runs the whole suite; a branch for one web file is not worth it. |
| edge-case-hunter | claim: no Set-Cookie | high | patch | Reproduced: an empty or short session cookie returns a deleting Set-Cookie and Vary: Cookie, against an acceptance criterion. |
| edge-case-hunter | claim: typed errors | high | patch | Reproduced: key `\ud800` gives an HTML 500 after the view has returned. |
| edge-case-hunter | claim: time budget | medium | patch | Confirmed in `calculate.py`: this path has no check between the stages, against the spec. |
| edge-case-hunter | claim: all text in the Locale | false | reject | `original` is the Arabic source term the web contract also carries, labelled `lang: ar`. |
| edge-case-hunter | claim: matrix covered | medium | patch | Confirmed: no public test reads `offsets` or `estate_required`. |
| verification-gap | missing offsets | medium | patch | Confirmed: no public test reads `offsets` or `estate_required`. |
| verification-gap | historical version | medium | patch | Confirmed: only current versions are swept. |
| verification-gap | currency defaults | medium | patch | Confirmed: every tested amount is explicit SAR. |
| verification-gap | budget tests | medium | patch | Confirmed: a budget of -1 always stops at the first check. |
| verification-gap | stream limit | medium | patch | Confirmed: the test client always sends a true Content-Length. |
| verification-gap | cookie lengths | high | patch | Reproduced: an empty or short session cookie returns a deleting Set-Cookie and Vary: Cookie, against an acceptance criterion. |
| verification-gap | cache headers | medium | patch | Confirmed: no test asserts Cache-Control. |
| verification-gap | repeated names | medium | patch | Confirmed: neither the merge nor `conflicting_name` is tested. |
| verification-gap | comparison identity | medium | patch | Confirmed: parity strips or skips these fields and no other test checks them. |
| verification-gap | partial refusal summary | medium | patch | Confirmed: parity strips or skips these fields and no other test checks them. |
| verification-gap | six links | medium | patch | Confirmed: only seven links and a cycle are tested. |
| verification-gap | voluntary bequests | medium | patch | Confirmed: every tested voluntary bequest is 0. |
| verification-gap | refusal text by Locale | medium | patch | Confirmed: both sides are sorted before comparison. |
| verification-gap | surrogate key test | high | patch | Reproduced: key `\ud800` gives an HTML 500 after the view has returned. |
| verification-gap | selector test | low | reject | The selector is a local convenience without tests; CI runs everything. |
| verification-gap | dispatch errors | medium | patch | Reproduced: 404, 405 and 406 have an Arabic `detail` and no `error`. |
| verification-gap | other: short cookie | high | patch | Reproduced: an empty or short session cookie returns a deleting Set-Cookie and Vary: Cookie, against an acceptance criterion. |
| verification-gap | other: surrogate | high | patch | Reproduced: key `\ud800` gives an HTML 500 after the view has returned. |
| verification-gap | other: refusals skip budget | medium | patch | Confirmed in `calculate.py`: this path has no check between the stages, against the spec. |
| verification-gap | other: country file selection | low | patch | Confirmed for country files in `select`; direct one-line correction. |
| cross-story-contract | parity drops identity | medium | patch | Confirmed: parity strips or skips these fields and no other test checks them. |
| cross-story-contract | parity skips comparison refusals | medium | patch | Confirmed: parity strips or skips these fields and no other test checks them. |
| cross-story-contract | parity skips reason and text | medium | patch | Confirmed: parity strips or skips these fields and no other test checks them. |
| cross-story-contract | parity drops links | medium | patch | Confirmed in `test_parity.py`: the two sides can differ in input. |
| cross-story-contract | parity died-before codes | medium | patch | Confirmed in `test_parity.py`: the two sides can differ in input. |
| cross-story-contract | error helper ignores detail | low | reject | `detail` is set by one constructor argument that is required. |
| cross-story-contract | historical pin | medium | patch | Confirmed: only current versions are swept. |
| cross-story-contract | Country currency | medium | patch | Confirmed: every tested amount is explicit SAR. |
| cross-story-contract | Locale currency | medium | patch | Confirmed: every tested amount is explicit SAR. |
| cross-story-contract | voluntary component | medium | patch | Confirmed: every tested voluntary bequest is 0. |
| cross-story-contract | bequest without an estate | low | reject | The `bequest` body is the presenter's own, compared whole in parity. |
| cross-story-contract | later-supplied name | medium | patch | Confirmed: neither the merge nor `conflicting_name` is tested. |
| cross-story-contract | named comparison | medium | patch | Confirmed: parity strips or skips these fields and no other test checks them. |
| cross-story-contract | comparison with prompt | medium | patch | Confirmed: parity strips or skips these fields and no other test checks them. |
| cross-story-contract | question with a date | low | reject | The rows come unchanged from `preview.country_facts`, which the web suite tests. |
| cross-story-contract | child questions | low | reject | The rows come unchanged from `preview.country_facts`, which the web suite tests. |
| cross-story-contract | questions in several estates | low | reject | The rows come unchanged from `preview.country_facts`, which the web suite tests. |
| cross-story-contract | offsets, estate not required | medium | patch | Confirmed: no public test reads `offsets` or `estate_required`. |
| cross-story-contract | offsets, estate required | medium | patch | Confirmed: no public test reads `offsets` or `estate_required`. |
| cross-story-contract | disqualifying answer | medium | patch | Confirmed: only passing answers are sent. |
| cross-story-contract | excessive bequest | medium | patch | Confirmed: every tested voluntary bequest is 0. |
| cross-story-contract | real citation failure | low | reject | The real citation failure is tested through the web path; the public branch is tested with that same error. |
| cross-story-contract | conflicting_name | medium | patch | Confirmed: neither the merge nor `conflicting_name` is tested. |
| cross-story-contract | other candidate lists | low | reject | Candidate lists are passed straight from constants. |
| cross-story-contract | surrogate key | high | patch | Reproduced: key `\ud800` gives an HTML 500 after the view has returned. |
| cross-story-contract | 413 from the stream | medium | patch | Confirmed: the test client always sends a true Content-Length. |
| cross-story-contract | late 503 | medium | patch | Confirmed: a budget of -1 always stops at the first check. |
| cross-story-contract | 404 format | medium | patch | Reproduced: 404, 405 and 406 have an Arabic `detail` and no `error`. |
| cross-story-contract | 406 | medium | patch | Reproduced: 404, 405 and 406 have an Arabic `detail` and no `error`. |
| cross-story-contract | 405 | medium | patch | Reproduced: 404, 405 and 406 have an Arabic `detail` and no `error`. |
| cross-story-contract | OPTIONS | low | reject | OPTIONS returns harmless metadata; the published description is Story 20.2. |
| orchestrator | Arabic, uncoded 405 and 406 | medium | patch | Reproduced: 404, 405 and 406 have an Arabic `detail` and no `error`. |
| orchestrator | surrogate key | high | patch | Reproduced: key `\ud800` gives an HTML 500 after the view has returned. |

## Design Notes

Request (`id` is needed only when something refers to that person; the same `id` in a later estate is the same person):

```json
{"family": {"deceased": {"gender": "male"}, "heirs": [{"id": "s1", "relationship": "son"}],
  "deaths": [{"person": "s1", "heirs": [{"relationship": "wife"}]}], "died_before": [], "links": [],
  "answers": [], "gifts": [], "bequests": []},
 "estate": {"amount": "1000.00", "currency": "SAR"}, "basis": {"kind": "school", "school": "hanbali"}, "locale": "en"}
```

The engine cannot be interrupted safely mid-calculation. The bounds are the real limit, the 10 s check stops further stages, and Gunicorn's 60 s timeout is the backstop.

## Verification

**Commands:**
- `uv run python scripts/test_changed.py --list` -- expected: includes `public_api`
- `uv run python scripts/test_changed.py` -- expected: all pass
- `uv run python manage.py makemigrations --check --dry-run` -- expected: no changes
