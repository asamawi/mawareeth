---
title: 'Local translation review UI (Story 12.2 follow-up)'
type: 'feature'
created: '2026-11-30'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: '19436ae9acffd34ce1187384d232068cdcea6da7'
context:
  - '{project-root}/_bmad-output/implementation-artifacts/spec-12-2-reconcile-the-arabic-and-french-copy-backlog-with-owner-review.md'
  - '{project-root}/web/AGENTS.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Reviewing Arabic and French copy today means reading a generated markdown file, editing four kinds of source files by hand, and hand-computing a sha256 into `i18n/copy-review.json`. That is too slow for the owner to actually do.

**Approach:** Add `npm run i18n:review-ui` in `web/`. It starts a localhost-only page for the owner to:
- browse the checklist entries with en/ar/fr side by side;
- edit ar/fr text in place, written back to the real source;
- record review outcomes, with date and sha filled in.

Decided by the owner (2026-11-30): local-only and owner-only; the scope is review plus text editing.

## Boundaries & Constraints

**Always:**
- **Server:** a Node `http` server bound to `127.0.0.1`. The port comes from `--port`, default 4317. On start it prints the URL.
  - Every write request must carry a random per-run token. The token is embedded in the served page and sent as a header.
  - The server also checks the `Host` and `Origin` headers, so another site in the browser cannot post to it.
  - No new npm dependencies. Not part of `next build`, the export or any deployed route.
- **Page:** one self-contained HTML page with inline JS and CSS, no CDN. It has:
  - filters for owner state, native state, locale, topic, backlog group and follow-up, plus a free-text search over key and en/ar/fr text;
  - one row per entry: key, consumer, en text, ar text (`dir="rtl" lang="ar"`), fr text, per-locale owner and native state, proposal and note;
  - for a subtree key, its leaves listed under it, each editable;
  - keyboard-usable controls with visible focus;
  - the rule shown at the top: only the owner records owner review.
- **Edit ar/fr text:** written back to its real source.
  - `messages:` and `public:` paths: replace exactly that string literal in `web/src/i18n/messages.ts` or `web/src/i18n/public-pages.ts`, located with the TypeScript compiler API (`typescript`, already a devDependency) inside the locale's object. A leaf that is not a string literal is shown read-only with a pointer to the catalog key it comes from, for example relationship names from `term()`.
  - `po:`: replace that msgstr in `locale/<lang>/LC_MESSAGES/django.po`, then run `uv run python manage.py compile_catalog` from the repo root.
  - `catalog:`: replace `text` in `i18n/terms/<lang>.json`, then regenerate `catalog.generated.ts`.
  - **Before writing**, refuse an empty text, or named placeholders that differ from en (Epic 8's rules). Show the reason in the page.
  - **After every write**, run the full `npm run i18n` checks and show any errors. Then regenerate the markdown view, as `i18n:write` does.
  - Preserve file formatting except for the changed literal. The changed literal keeps the file's quote style where possible.
  - An edit resets that locale's review state, because the reviewed text changed (owner decision, 2026-11-30, replacing "reset everything"):
    - `owner-reviewed` and `rejected` become `pending`;
    - `native-reviewed` becomes `pending`;
    - `awaiting-scholar` and `owner-question` are kept;
    - the catalog `review` goes to `pending`;
    - every other entry whose recorded sha no longer matches after the write is reset the same way, for example a `messages:` entry that resolves through an edited catalog term.
  - On an `awaiting-scholar` item the only outcome accepted is `pending`.
- **Record outcomes** per entry and locale: `owner-reviewed`, `rejected`, `owner-question` or back to `pending`, plus `native-reviewed` with a reviewer name the owner types.
  - The server fills in `by: "owner"` (or `native_by: <name>`), today's local date and `copySha` of the current text.
  - For `catalog:` entries, `owner-reviewed` also sets the catalog term's `review` to `reviewed` for that locale, and any other outcome sets it to `pending`, so validator rule 6 holds.
  - `awaiting-scholar` items can be viewed, but owner-reviewed cannot be set on them unless the owner first switches them to `pending`.
- **No restart needed:** after a write, reload the sources so the page always shows the files as they are on disk (a fresh child process or a cache-busting import).
- Writes are atomic: write a temporary file, then rename it.

**Never:**
- No auto-commit or git commands.
- No editing of en text, keys, `consumer`, `backlog` or `topics` from the UI.
- No network access beyond localhost.
- No change to the deployed app, `next.config`, or the export pipeline.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Edit messages string | ar `interview.previewFailed` → new text | only that literal changes in messages.ts; state → pending; view regenerated | — |
| Placeholder lost | fr text drops `{heir}` | nothing written | 400 with reason shown |
| Empty text | "  " | nothing written | 400 with reason |
| Non-literal leaf | `interview.relationships.son` | read-only, "edit in catalog: relationship.son" | — |
| Edit po | ar msgstr | .po and .mo updated | compile failure is shown, .po kept |
| Mark owner-reviewed | ar on an active entry | `owner-reviewed`, `by:"owner"`, today's date, correct sha; `npm run i18n` passes | — |
| Catalog review | `catalog:refusal.x` fr owner-reviewed | checklist and `i18n/terms/fr.json` review both updated | — |
| Native review | fr + name "Amina" | `native-reviewed`, `native_by`, `native_on`, `native_sha` | name required |
| Foreign request | POST with no or wrong token, or an Origin that is not local | 403, nothing written | — |

</frozen-after-approval>

## Code Map

- `web/src/i18n/validate.ts` -- reuse `flatten`, `parsePo`, `poTexts`, `resolveCopy`, `copySha`, `validateCopyReview`, `renderCopyReview`, `generateModule`, `validateTrees`/`validatePo`/`validateCatalogs`, `COPY_REVIEW_VIEW_FILE`, `GENERATED_FILE`. Placeholder helper `placeholdersOf`; export it if needed.
- `web/scripts/i18n.mjs` -- the full check and the `--write` flow. Factor its body into an importable function, or spawn it, so the server can run it after a write.
- `web/src/i18n/messages.ts` (locales at :364 ar, :717 en, :1071 fr; JSON-style quoted and bare keys mixed; `term()` calls at :29-39) and `web/src/i18n/public-pages.ts` (`publicText`, arrays of blocks and parts) -- write targets.
- `locale/{ar,fr}/LC_MESSAGES/django.po`, `i18n/terms/{ar,fr}.json` -- write targets. `calc/management/commands/compile_catalog.py` -- the compile step.
- `i18n/copy-review.json` -- the state store. `_bmad-output/implementation-artifacts/epic-12-copy-review-checklist.md` -- regenerated view.
- `i18n/tests.py:126` -- currently asserts every catalog term is `pending`. Relax it to "`pending` or `reviewed`": the TS validator (rule 6) enforces agreement with the checklist.
- `web/src/test/loader.mjs` -- the TS import hook. Run the server with `node --import ./src/test/loader.mjs scripts/review-ui.mjs`.

## Tasks & Acceptance

**Execution:**
- [x] `web/src/i18n/review-edit.ts` -- add pure functions:
  - `replaceTsLiteral(source, rootName, locale, path, text)`, which returns the new source or a reason;
  - `replacePoMsgstr(po, msgid, text)`;
  - `setCatalogText` and `setCatalogReview`;
  - `checkEdit(en, text)`, for empty text and placeholders;
  - `recordOutcome(review, key, locale, outcome, {date, sha, nativeBy?})`;
  - `resetOnEdit`.

  Keep them pure so they can be tested.
- [x] `web/src/i18n/review-edit.test.ts` -- cover every matrix row that does not need the server: a real-shaped TS snippet with mixed quoting, a nested path and an array path; po escapes and multi-line msgstr; the catalog review sync; the reset on edit; outcome recording (owner and native).
- [x] `web/scripts/review-ui.mjs` -- the server: token and Origin checks, JSON endpoints (`GET /api/state`, `POST /api/edit`, `POST /api/outcome`), the served page, atomic writes, compile_catalog and generation, and a re-check after each write.
- [x] `web/scripts/review-ui.test.mjs`, or a test under `src/`, -- start the server against a temp copy of the repo files (or with injectable root paths) and check the 403 on a bad token or Origin, an edit round-trip, and an outcome round-trip.
- [x] `web/package.json` -- add the `i18n:review-ui` script.
- [x] `i18n/tests.py` -- relax the all-pending assertion as above.
- [x] `_bmad-output/implementation-artifacts/epic-12-copy-review-checklist.md` -- add a line to the generated header (in `renderCopyReview`) saying to use `npm run i18n:review-ui` to review. Regenerate the file.

**Acceptance Criteria:**
- Given `npm run i18n:review-ui`, when the owner opens the printed URL, then all checklist entries show with filters working, and Arabic renders right to left.
- Given an edit and an outcome made in the page, when `npm run i18n`, `npm test` and `manage.py test i18n` run, then they pass, and `git diff` shows only the edited literal, the checklist state and the regenerated view.
- Given the server, when it is started, then it listens only on 127.0.0.1.

## Implementation Notes

## Spec Change Log

- 2026-11-30, review pass 1. Trigger: edge-case and blind-hunter findings that an edit wiped `awaiting-scholar` and `owner-question`, and that outcomes could overwrite `awaiting-scholar`. The owner chose "reset reviews only", and the frozen rule above was amended by the owner. Applied as a patch to the working code instead of a revert, with the owner present. KEEP: the TypeScript-literal editing, the token, Host and Origin checks, the atomic writes and the child-process source reload, all verified in the browser.

## Review Triage Log

### 2026-11-30 — Review pass 1
- Layers ran as one combined sonnet `general-purpose` call (codex/gemini/hermes/qwen not in the agent roster). No layer skipped.
- findings:
  - blind-hunter
    - `[medium]` `[patch]` an outcome records the sha of whatever is on disk at click time, not of the text the owner saw — fixed: the page sends `expectedSha`, and a mismatch is refused with 409.
    - `[low]` `[patch]` child processes have no timeout, so a hang blocks the serial queue — fixed: kill after 180 s.
    - `[low]` `[reject]` the edit is not transactional across files — needs an EPERM rename failure mid-edit, which is rare on a local tool; a rollback adds complexity. The post-write check shows any inconsistency.
    - `[low]` `[reject]` several node spawns per save — a cost of always reading the files as they are on disk; acceptable for a local tool.
    - `[low]` `[patch]` `--port=N` silently ignored — fixed. The 413 delivered as a reset connection is rejected: a 1 MB body from the page cannot occur.
    - `[false]` `[reject]` `compile_` declared after use — it is read only when a request runs, after initialisation; style only.
    - `[medium]` `[patch]` the po check accepts extra placeholders, and Django raises KeyError on an unknown `%(x)s` — fixed: extras are refused.
    - `[medium]` `[patch]` `resetOnEdit` wipes `awaiting-scholar`, `rejected` and `owner-question` — the owner chose "reset reviews only" (see Spec Change Log). Fixed.
    - `[medium]` `[patch]` `recordOutcome` lets other outcomes overwrite `awaiting-scholar` — fixed: only `pending` is accepted on scholar items.
    - `[low]` `[patch]` a failed reload after a successful save looks like a failed save — fixed with separate error handling. Losing other open editors on re-render is rejected: low, and fixing it needs per-card rendering.
    - `[low]` `[reject]` no confirmation before recording, and a hard-coded follow-up filter — deliberate clicks that can be reverted in the page; one follow-up value exists today.
    - `[false]` `[reject]` duplicate keys make `locateTsLiteral` pick the wrong literal — TypeScript rejects duplicate object-literal keys (TS1117), and `npm run typecheck` runs in CI.
    - `[low]` `[reject]` `i18n/tests.py:126` is weaker — rule 6 in the Node validator ties `reviewed` to the checklist, and CI runs `npm run i18n` (.github/workflows/django.yml:396-397).
    - `[low]` `[patch]` server paths lack tests (public edit, malformed JSON) — added. 404, 413 and EADDRINUSE are rejected as low.
  - edge-case-hunter
    - `[medium]` `[patch]` editing a catalog term leaves a `messages:` entry that resolves through it with a stale owner-reviewed sha — fixed: after a write, every entry whose recorded sha no longer matches is reset.
    - `[medium]` `[patch]` `resetOnEdit` wipes scholar and question states — same fix as above.
    - `[medium]` `[patch]` `recordOutcome` over `awaiting-scholar` — same fix as above.
    - `[medium]` `[patch]` outcome against changed text — same fix as above (409).
    - `[low]` `[patch]` hung child — same fix as above.
    - `[low]` `[reject]` non-transactional write — same as above.
    - `[low]` `[reject]` broken i18n state left with HTTP 200 — by spec: "after every write, run the full checks and show any errors"; the page shows them.
    - `[low]` `[patch]` non-JSON output from the source dump — fixed: a readable 500.
    - `[low]` `[reject]` 413 is not delivered — same as above.
    - `[low]` `[patch]` `--port=` parsing — same fix as above.
    - `[medium]` `[patch]` po extra placeholders — same fix as above.
    - `[false]` `[reject]` duplicate property names — same refutation as above.
    - `[low]` `[patch]` save then reload failure — same fix as above.
    - `[low]` `[reject]` unsaved text in other open editors is lost — same as above.
    - `[low]` `[reject]` lost update from a concurrent external editor — the new `expectedSha` check covers outcomes; a concurrent edit while the tool writes is unlikely for one owner.
    - `[low]` `[reject]` the tool records `by: "owner"` for whoever runs it — this is the owner-only local decision; the forgery risk is already deferred from 12.2.
  - verification-gap
    - `[low]` `[defer]` the page's own JS has no automated test — the browser smoke test ran (scratchpad) but is not in `npm test`.
    - `[low]` `[patch]` public edit and malformed JSON are untested — added. The other paths are rejected as low.
    - `[low]` `[patch]` the `if (derived)` conditional assertion — fixed: `assert.ok(derived)`.
    - `[low]` `[reject]` the Python test no longer checks catalog review — same as above.
    - `[medium]` `[patch]` cross-kind reset is untested — fixed together with the reset itself.
    - `[low]` `[reject]` (other) heavy server tests and a junction symlink — the tests run in about a minute; the repo is developed on Windows, and node treats `junction` as a plain symlink type on other platforms.
  - cross-story-contract
    - `[low]` `[reject]` the `unchanged` edit response has no `check` key — the page handles it (`reportResult` falls back); it is a local tool API with one consumer.

## Design Notes

**Why the TypeScript compiler API.** `messages.ts` mixes quoted and bare keys and has duplicate texts across keys, so a text search could hit the wrong string. Parsing with `ts.createSourceFile` and walking the property path to the `StringLiteral` node gives the exact span to replace. The rest of the file stays byte for byte.

**Who can record a review.** The tool records owner review for whoever runs it. That matches the owner-only, local decision. The deferred "AI can forge a review" risk from 12.2 is unchanged, and still needs CODEOWNERS.

## Verification

**Commands:**
- `cd web && npm run i18n && npm run lint && npm run typecheck && npm test` -- expected: pass.
- `uv run python manage.py test i18n --noinput --keepdb --parallel 2 --exclude-tag slow` -- expected: pass.

**Manual checks:**
- Start `npm run i18n:review-ui`. Edit one ar string, then revert it. Mark one fr entry owner-reviewed, then set it back to pending. Each time, `npm run i18n` passes. Afterwards `git status` shows no leftover change and no temp files.
