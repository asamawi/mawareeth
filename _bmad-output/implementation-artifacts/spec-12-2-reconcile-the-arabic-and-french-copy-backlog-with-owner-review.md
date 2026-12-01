---
title: 'Story 12.2: Reconcile the Arabic and French copy backlog with owner review'
type: 'feature'
created: '2026-11-29'
baseline_commit: 'fd7be6a640a53e6b7008f23b1afcb5880030ce92'
baseline_revision: 'fd7be6a640a53e6b7008f23b1afcb5880030ce92'
status: 'done'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-12-context.md'
  - '{project-root}/web/AGENTS.md'
warnings: ['oversized']
deferred:
  - summary: >-
      Nothing in code stops an AI edit from writing an owner-reviewed state with by "owner", a date and the computed sha.
    evidence: |-
      validateCopyReview checks only the fields and that the sha matches the current text; anyone can compute that sha. The rule "only the owner sets owner-reviewed" lives in the generated view's prose. An enforcing control needs an out-of-band signal, such as CODEOWNERS on i18n/copy-review.json or an AGENTS.md pitfall, which edits agent-context files.
    location: >-
      web/src/i18n/validate.ts (validateCopyReview, owner proof check)
    severity: medium
---

<intent-contract>

## Intent

**Problem:** About 40 `deferred-work.md` entries say Arabic and French text is unreviewed. They are scattered and name keys that have since moved or gone. Nothing records a review outcome per string. Nothing notices when a reviewed string changes later. There is also no French Interview browser journey, although Arabic and English journeys exist.

**Approach:**
1. Add a machine-readable keyed checklist, `i18n/copy-review.json`. Each entry maps one current key (or one subtree) to its consumer, backlog reference, Voice-and-Tone topics and a separate owner and native review state per locale.
2. Extend Epic 8's validator (`web/src/i18n/validate.ts`, run by `npm run i18n`) to check the checklist against the live sources. It also generates an owner-readable markdown view.
3. Add a stubbed French Interview journey to `web/e2e`.

Nothing is marked owner-reviewed in this run.

## Boundaries & Constraints

**Always:**
- **Entry shape.** The JSON is `{ "schema_version": 1, "entries": [...] }`, and each entry has these fields:
  - `key`: one of `messages:<path>`, `public:<path>`, `po:<msgid>` or `catalog:<term key>`. A `<path>` uses `flatten()`'s path syntax. A path that names a subtree covers every string leaf under it.
  - `consumer`: where the text shows, in plain words.
  - `backlog`: a non-empty list of references, each `deferred-work.md: <section heading> — <first words of the summary>`, or `EXPERIENCE.md Voice and Tone: <moment>`.
  - `topics`: a list.
  - optional `follow_up`, `moved_from`, `proposal` (`{ar?, fr?}` AI-drafted wording, not applied), `note`.
  - `review`: `{ar: State, fr: State, en?: State}`. A State is `{owner, native}`:
    - `owner` is one of `pending`, `owner-reviewed`, `rejected`, `awaiting-scholar` or `owner-question`.
    - `native` is `pending` or `native-reviewed`.
    - `owner-reviewed` and `native-reviewed` require `by` (`"owner"` for owner review), `on` (an ISO date) and `sha` (the sha256 hex of that locale's current text). For a subtree, the hash covers the sorted `path\ttext` lines.
- **Obsolete entries** are `{key, status: "obsolete", evidence, backlog}` and have no `review`.
- **Validator rules.** `validateCopyReview(review, sources)`, with `sources` = flattened messages, public-pages, po msgids per locale and catalogs. Each problem is an error string in the existing `file: locale: detail` style:
  1. An active key must resolve to at least one string in every listed locale.
  2. An obsolete key must NOT resolve. If it does, it is not obsolete.
  3. A `moved_from` key must not resolve.
  4. A reviewed state's `sha` must equal the current text's hash. On a mismatch, the error says `changed since owner review on <date>: needs renewed owner review` (native: `...native review...`).
  5. `by` must be `"owner"` for `owner-reviewed`.
  6. A catalog term whose AD-21 `review` is `reviewed` needs a checklist entry with `owner-reviewed` and a matching `sha` for that locale. The reverse holds too: a catalog entry cannot claim `owner-reviewed` while the term is `pending`.
  7. Duplicate keys are rejected.
  8. Every required topic is covered by at least one entry. The required topics are: `deceased`, `died-before`, `died-later`, `edit-status`, `breadcrumb`, `blocked`, `agreement`, `preview`, `full-results`, `disclaimer`, `beta-law`, `beta-translation`, `smart-prompt`, `undo`, `refused-add`, `heir-limit`, `female-deceased`.
  9. Every entry with topic `proof`, `refusal` or `fiqh` has `follow_up: "story-12.3"`.
- **Checklist contents.**
  - Cover every unreviewed ar/fr item in `deferred-work.md`: Cancel, preview text, kinship/hajb hints and errors, invitations/email, WhatsApp/fallback, add-heir picker, password change, landing/about/FAQ/footer/metadata, legal text (subtree entries `public:<locale-free page>` that reference the 12.1 checklist), pageError, School-choice/PDF agreement, the basis/table/notice catalog terms, the Story 9.x/10.x/11.x interview tables, the moved page msgids, Rounding/"The case is busy" (check whether they are still used), and the radd label.
  - Cover the 16 Voice and Tone moments. Future Country/Beta/smart-prompt copy that has no key yet gets an entry keyed to the disabled notice slot (`catalog:`) only if that key exists. Otherwise it gets an obsolete-style `{status: "not-built"}` entry. Extend the shape with `not-built`, which is never validated against sources, needs `evidence`, and carries its topics.
  - The female-deceased Arabic form of `interview.treeDeceased` is `owner: owner-question`.
  - Every state starts `pending` (or `awaiting-scholar` for proof/refusal/fiqh, or `owner-question`).
  - The old "webste" po msgids and strings of the deleted legacy results pages are obsolete, with grep evidence.
  - Keys that moved (e.g. landing/about/FAQ from `messages.ts` to `public-pages.ts`) carry `moved_from`.
- **Markdown view.** `npm run i18n:write` regenerates `_bmad-output/implementation-artifacts/epic-12-copy-review-checklist.md` from the JSON and sources. `npm run i18n` fails on drift, as it does for `catalog.generated.ts`. The view:
  - groups rows by backlog reference;
  - shows key, consumer, en/ar/fr text (a subtree shows its leaf count and the first leaf, truncated to 80 characters), ar and fr owner/native states, follow-up and proposal;
  - lists obsolete, not-built and owner-question rows in their own sections;
  - opens with the rule: only the owner sets `owner-reviewed`, and no test, AI edit or browser test may.
- **French journey.** `web/e2e/french-journey.spec.ts` runs at `/fr/` with the stubbed `Api` and `messages.fr`, and uses `family.ts`/`api.ts` helpers and the shared preview fixtures, as `interview.spec.ts` does. It covers:
  1. family entry by add buttons;
  2. an edit (rename) on the edit sheet;
  3. delete, then Undo, which restores;
  4. the Share preview sheet;
  5. School choice on the "Differ" fixture;
  6. Full results at `/fr/results/` naming the chosen School;
  7. a refused add (`400 {errors:{heirs:"limit"}}`) showing `fieldErrors.heirs.limit` in French with the family unchanged;
  8. a failed preview (500) showing `previewFailed` with the family still listed.

  It asserts that no visible text in `main` is empty or a raw key (`/^[a-z]+(\.[a-zA-Z_]+)+$/`), and that `html[lang=fr]`. It asserts UI labels from `messages.fr`. Presented text inside the shared fixtures may be English (the fixtures are server output from another locale), so only check that text by the fixture's own value.

**Never:**
- Do not change any user-facing text in `messages.ts`, `public-pages.ts`, `.po` or the catalogs. Corrections go in `proposal` only.
- Never set `owner-reviewed`, `native-reviewed` or a catalog `review: reviewed`.
- Do not move general copy into the fiqh catalog.
- No change to engine, presentation, API or app components.
- No new Playwright project, and no `e2e-live` change.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Clean | the shipped checklist | `npm run i18n` prints ok | — |
| Text changed after review | entry `owner-reviewed` with an old sha | error naming the key, locale and date, saying it needs renewed owner review | fails |
| Stale key | `messages:interview.gone` active | `...: key messages:interview.gone does not resolve` | fails |
| Obsolete still present | obsolete key that resolves | error: still present, not obsolete | fails |
| Catalog mismatch | term `reviewed`, no matching entry; or entry owner-reviewed, term pending | error | fails |
| Missing topic | no entry tagged `undo` | `missing topic undo` | fails |
| Proof without link | topic `refusal`, no `follow_up` | error | fails |
| Wrong reviewer | `by: "ai"` | error | fails |
| Epic 8 rules | empty message key / broken placeholder / generated drift | still fail, as before | existing tests stay |

</intent-contract>

## Code Map

- `web/src/i18n/validate.ts` -- add `validateCopyReview`, `textSha(texts)` (Node `crypto` sha256 via `node:crypto` is fine; the loader runs under node), and `renderCopyReview(...)` for the markdown view. `flatten` (:206) gives the paths. `parsePo` (:265) gives msgids. Catalog `Term.review` (:48). Reuse the `REVIEW_STATES`/error style.
- `web/src/i18n/validate.test.ts` -- add one test per I/O matrix row with small fixtures. The existing tests at :62-:191 must stay green unchanged.
- `web/scripts/i18n.mjs` -- after the existing checks, read `i18n/copy-review.json`, run the validator, and write or drift-check the markdown view (mirror the `GENERATED_FILE` write/drift at :52-60). Also read the `.po` files under `--write` for the view.
- `i18n/copy-review.json` -- new keyed checklist.
- `_bmad-output/implementation-artifacts/epic-12-copy-review-checklist.md` -- generated view.
- `_bmad-output/implementation-artifacts/deferred-work.md` -- backlog source. Its relevant lines are 5, 159-230, 268-342, 348-399, 411, 425, 471-571, 626-659, 686-692. Append one line under a new "## Story 12.2" section that points the native/owner review backlog at the checklist. Do not delete old entries.
- `_bmad-output/implementation-artifacts/epic-12-legal-review-checklist.md` -- Story 12.1's per-section legal rows. The `public:terms`/`public:privacy` entries reference it.
- `_bmad-output/planning-artifacts/ux-designs/ux-mawareeth-2026-11-16/EXPERIENCE.md:46-74` -- Voice and Tone table (16 moments) and the naming rules.
- `web/src/i18n/messages.ts` (ar :364, en :717, fr :1071), `web/src/i18n/public-pages.ts`, `locale/{ar,en,fr}/LC_MESSAGES/django.po`, `i18n/terms/*.json` -- the sources. Read-only.
- `i18n/tests.py:126` -- asserts that every catalog term is `pending`. Keep it.
- `web/e2e/interview.spec.ts` -- patterns to reuse:
  - fixture loading (:44-65);
  - School differ to Full results (:294-345);
  - the add-relatives `open` helper and the refused bulk add (:410-557);
  - failed preview (:1931);
  - `restoreBody` for Undo.
- `web/e2e/family.ts` (`openPreview`, `closePreview`, `sheetOf`) and `web/e2e/api.ts` (`Api`, `json`, `fullCase`, `sessionAnonymous`, the restore and heir stubs) -- the helpers.
- `web/e2e-live/journey.spec.ts` -- the existing Arabic and English journeys, used as a coverage reference only.
- `scripts/epic_e2e_gate.py` -- reruns the e2e specs that the epic's commits changed, so the new spec joins the epic gate automatically.

## Tasks & Acceptance

**Execution:**
- `web/src/i18n/validate.ts` -- add the validator, hashing and markdown rendering per the Constraints.
- `web/src/i18n/validate.test.ts` -- add tests for every matrix row, plus a test that a `not-built` entry needs evidence.
- `web/scripts/i18n.mjs` -- wire the checklist validation and the view's write/drift.
- `i18n/copy-review.json` -- build the checklist. Map each deferred item to its current keys, check each key against the sources, and record moves and obsolete items with evidence. A one-off helper script is allowed, but do not commit it.
- `_bmad-output/implementation-artifacts/epic-12-copy-review-checklist.md` -- generate it with `npm run i18n:write`.
- `web/e2e/french-journey.spec.ts` -- add the French journey per the Constraints.
- `_bmad-output/implementation-artifacts/deferred-work.md` -- append the Story 12.2 pointer.

**Acceptance Criteria:**
- Given the checklist, when the owner opens the markdown view, then every deferred ar/fr item appears with its current key, its English source text, consumer and backlog reference. Moved keys show where they came from, proof/refusal/fiqh rows link to Story 12.3, and removed legacy strings are listed as obsolete with evidence.
- Given the checklist after this run, when it is read, then no entry is `owner-reviewed` or `native-reviewed`. Native and owner states are shown separately, and the female-deceased wording is an owner question.
- Given the built export, when `npx playwright test e2e/french-journey.spec.ts --project=chromium` runs, then the French journey passes with French labels and no empty or raw-key strings.
- Given an entry was owner-reviewed and its text later changes, when `npm run i18n` runs, then it fails and says the entry needs renewed owner review.

## Spec Change Log

## Review Triage Log

### 2026-11-29 — Review pass
- Layers ran as one combined sonnet `general-purpose` call (codex/gemini/hermes/qwen not in the agent roster; final fallback). No layer skipped.
- verdicts: 42 findings — high 0, medium 2, low 27, false 12, maybe-false 1
- findings:
  - blind-hunter
    - `[medium]` `[defer]` an AI edit can still write `owner-reviewed` with `by: "owner"`, a date and the computed sha — real: no code check can tell who made a commit; the fix needs an out-of-band signal (CODEOWNERS or an AGENTS.md pitfall), which means editing agent-context files. Deferred.
    - `[low]` `[patch]` the sha covers only the reviewed locale's text, so an English-only change does not stale an ar/fr review — the intent's "source changes after review" is read as the reviewed string's own text, and projects record changed English in deferred-work for native review. Fixed: a test pins this behaviour.
    - `[low]` `[patch]` ISO_DATE accepts impossible and future dates — direct correction. Fixed: real calendar date, not after today (UTC), with tests.
    - `[false]` `[reject]` topic coverage met by not-built stubs — the spec gives not-built entries their topics on purpose (beta-law, beta-translation, smart-prompt have no live key); the shipped JSON covers undo, preview and disclaimer with active entries.
    - `[low]` `[patch]` the shipped-checklist test forbids any reviewed state, so the owner's first review breaks `npm test` — fixed: that assertion is dropped; this run's "nothing reviewed" is checked by grep at finalize (0 matches).
    - `[low]` `[reject]` proposals are not checked for placeholders or bound to a sha — proposals are never shipped; the owner copies an approved one into the source, where Epic 8's placeholder check runs.
    - `[low]` `[patch]` `noEmptyOrRawText` misses unreplaced `{name}` placeholders — direct addition. Fixed.
    - `[low]` `[reject]` server-presented text in the French journey is checked against the fixture — documented in Design Notes (stubbed harness); French client labels are asserted from `messages.fr`. A live French journey is listed under residual risks.
    - `[low]` `[patch]` unescaped `RegExp` from `fr.undoDone` and hard-coded `/ajouté/i` — direct corrections. Fixed: escaped, and derived from `fr.heirAdded`.
    - `[false]` `[reject]` the webste msgids should be obsolete — they still exist in all three `.po` files, so they are not removed; the intent asks for obsolete only for removed strings, and their removal is already a deferred catalog clean-up.
    - `[low]` `[reject]` obsolete evidence is free text and a mistyped key passes — evidence is reviewed in the diff; a guard against typos would need a second source of truth.
    - `[low]` `[reject]` `proofOf` branch combinations are untested — the shipped JSON uses none of them; the owner and native staleness tests cover the used paths.
    - `[low]` `[reject]` subtree rows show one string — the view format is the spec's; legal subtrees are reviewed per section in the 12.1 checklist.
  - edge-case-hunter
    - `[false]` `[reject]` en catalog term reviewed has no way to pass — an entry can carry an optional `en` state with `owner-reviewed`, which satisfies the cross-check.
    - `[low]` `[reject]` native proof with owner reviewed and no `native_on` gives a generic error — the error still fails the run and names the key; wording only.
    - `[low]` `[patch]` impossible or future dates — same fix as the blind-hunter date finding.
    - `[low]` `[reject]` a not-built key that resolves is not flagged — the spec says not-built entries are never checked against sources; the only one with a po-style key ("The case is busy") does not resolve.
    - `[false]` `[reject]` topics only from not-built — same refutation as above.
    - `[false]` `[reject]` a stale overlapping catalog entry hides behind a matching one — each entry's own sha is checked by rule 4, so the stale entry still fails.
    - `[low]` `[reject]` an unpublished locale reports "does not resolve" — the run still fails with the key named; only ar/en/fr are published.
    - `[low]` `[reject]` hash separator collisions and the subtree-to-one-leaf shape change — theoretical; a shape change only forces a re-review, which is the safe direction.
    - `[low]` `[reject]` partial `native_*` fields fall back to owner fields — a partial record still has to match the current text's sha, so it cannot pass on stale text.
    - `[maybe-false]` `[reject]` the refused-add family comparison may flake — passed in the full chromium run (214/214); would be settled by repeated runs; if true it is low.
    - `[low]` `[patch]` unreplaced placeholders pass the journey — same fix as the blind-hunter placeholder finding.
    - `[false]` `[reject]` the view write fails when the folder is missing — `_bmad-output/implementation-artifacts` is tracked and always exists.
    - `[false]` `[reject]` claim: webste msgids recorded obsolete — same refutation as the blind-hunter webste finding; the Auto Run Result states it.
    - `[false]` `[reject]` claim: legacy results strings not recorded obsolete — their msgids (e.g. "Calc Union", locale/fr/LC_MESSAGES/django.po:1115) still exist and the catalog keys are covered by `catalog:table.column`; nothing was removed.
    - `[low]` `[reject]` claim: French server text checked as French — same as the blind-hunter fixture finding.
  - verification-gap
    - `[medium]` `[defer]` no enforcing check for "no AI edit may mark owner-reviewed" — same root cause as the blind-hunter tamper finding; deferred.
    - `[low]` `[patch]` English-only drift behaviour is unpinned — fixed with the pinning test.
    - `[low]` `[reject]` the shipped JSON is checked against live sources only by `npm run i18n` — CI runs it (.github/workflows/django.yml:396-397) and so does the spec's Verification.
    - `[low]` `[reject]` the French journey asserts server text against its fixture — same as the blind-hunter fixture finding.
    - `[low]` `[patch]` raw-key check misses placeholders — same fix as above.
    - `[low]` `[patch]` (other) the shipped-checklist test breaks on the first owner review — same fix as above.
    - `[low]` `[patch]` (other) unescaped `RegExp` — same fix as above.
    - `[low]` `[reject]` (other) nothing verifies that every deferred-work entry maps to a backlog reference — deferred-work.md is free prose with no stable ids; the mapping is in the diff for review.
  - intent-alignment
    - `[false]` `[reject]` the owner review itself is not performed — only the owner can review; the intent forbids marking review complete without it.
    - `[low]` `[reject]` the French journey is stubbed rather than live — a defensible reading recorded in Design Notes; residual risk noted.
    - `[false]` `[reject]` nothing records a run of the French journey — it ran in step 3 (214/214 chromium) and is recorded in the Auto Run Result.
    - `[low]` `[patch]` the hash covers only the same locale — same as the English-drift finding; behaviour pinned by a test.
    - `[false]` `[reject]` the keyed companion checklist — a description of conformance, not a defect.
    - `[false]` `[reject]` only one obsolete entry — same refutation as the webste and legacy-caption findings.
  - cross-story-contract: no contract shape changed (0 findings).

## Design Notes

**Stubbed journey.** The French journey uses the stubbed `web/e2e` harness rather than `e2e-live`. That way it runs in CI and in the epic gate, and a refused add and a failed preview can be forced deterministically. The live Arabic and English journeys exercise the same app flows, and nothing in the product is rebuilt.

**Hash-bound reviews.** The epic left review invalidation unspecified. Binding each review to a sha of the reviewed text makes any later source change fail `npm run i18n` until the owner re-reviews. A test cannot stop an AI from writing `owner-reviewed`, but such an edit needs `by: "owner"`, a date and the exact hash, so it is deliberate and visible in the diff. The rule is stated at the top of the view.

Example entry:
```json
{"key": "messages:interview.previewFailed", "consumer": "Interview summary bar and Share preview sheet",
 "backlog": ["deferred-work.md: Story 9.10 — Native review of the new Interview status copy"],
 "topics": ["preview"], "review": {"ar": {"owner": "pending", "native": "pending"}, "fr": {"owner": "pending", "native": "pending"}}}
```

## Verification

**Commands:**
- `cd web && npm run i18n && npm run lint && npm run typecheck && npm test` -- expected: pass.
- `uv run python manage.py test i18n --noinput --keepdb --parallel 2 --exclude-tag slow` -- expected: pass.
- `cd web && npm run build && npx playwright test e2e/french-journey.spec.ts e2e/interview.spec.ts --project=chromium` -- expected: pass.
- `git diff --stat fd7be6a640a53e6b7008f23b1afcb5880030ce92 -- web/src/i18n/messages.ts web/src/i18n/public-pages.ts locale i18n/terms` -- expected: empty.

## Auto Run Result

Status: done

**Summary:** The Arabic and French copy backlog is now one keyed checklist, `i18n/copy-review.json`, with 160 entries:
- 153 active entries, each mapping a current key (or subtree) to its consumer, backlog reference and Voice-and-Tone topics. Each records separate owner and native review states for ar and fr.
- 6 not-built entries, 1 obsolete entry (`po:Rounding`).

Every state is `pending`, `awaiting-scholar` (proof, refusal and fiqh, linked to Story 12.3) or `owner-question` (the female-deceased Arabic wording, with an unapplied proposal). Nothing is marked owner-reviewed or native-reviewed.

`npm run i18n` now also validates the checklist against the live sources. It fails when:
- a key goes stale;
- an obsolete key comes back;
- a moved key still resolves;
- a review's sha no longer matches its text (renewed review needed);
- a review is by anyone but the owner, or has an impossible or future date;
- the catalog's AD-21 review field disagrees with the checklist;
- a required topic is missing;
- a proof, refusal or fiqh entry has no Story 12.3 link.

It also generates and drift-checks the owner's view, `epic-12-copy-review-checklist.md`. A stubbed French Interview journey covers family entry, rename, delete and Undo, the Share preview, School choice to Full results, a refused add and a failed preview. No user-facing text was changed.

**Files changed:**
- `web/src/i18n/validate.ts` — checklist validator, hashing, resolution and the markdown renderer.
- `web/src/i18n/validate.test.ts` — 21 new tests: every matrix row, real past dates, English-only change, view drift and the shipped file's owner question.
- `web/scripts/i18n.mjs` — runs the checklist validation and writes or drift-checks the view.
- `i18n/copy-review.json` — the keyed checklist.
- `_bmad-output/implementation-artifacts/epic-12-copy-review-checklist.md` — generated owner view.
- `web/e2e/french-journey.spec.ts` — 8 stubbed French journey tests.
- `_bmad-output/implementation-artifacts/deferred-work.md` — Story 12.2 pointer to the checklist.

**Review findings:** 42 total: high 0, medium 2, low 27, false 12, maybe-false 1.
- **Patched (low, 6 entries):** date validation, the point-in-time "nothing reviewed" test, the English-only change test, unreplaced-placeholder detection, the regex escape and the derived "added" text.
- **Deferred (1 entry, medium):** an AI edit can still compute the sha and write an owner-reviewed state; enforcing that needs CODEOWNERS or an agent-context rule.
- **Rejected:** every other finding, each with its reason in the Review Triage Log.

**Follow-up review recommended: false** (patched: 0 high, 0 medium, 6 low).

**Verification (after patches):**
- `npm run i18n`: ok.
- `npm run typecheck`: clean.
- `npm test`: 917/917.
- `npm run lint`: 0 errors (11 existing warnings).
- `manage.py test i18n`: OK.
- `npm run build`: OK.
- Playwright `french-journey.spec.ts` + `interview.spec.ts` on chromium: 214/214.
- The git diff of messages.ts, public-pages.ts, locale and i18n/terms is empty.
- The checklist has 0 owner-reviewed or native-reviewed states.
- Every I/O matrix row is covered by a passing validate.test.ts test. The Epic 8 rows are covered by the unchanged existing tests.

**Residual risks:**
- All review is still owed by the owner and native speakers. No outside legal or scholarly sign-off is claimed.
- The French journey uses stubbed responses, so French server-presented text (agreement line, proof rows, PDF agreement) is not browser-verified. A live French journey in `e2e-live` would cover it.
- The "webste" msgids remain active checklist entries until the deferred `.po` clean-up removes them.
- "The case is busy. Try again." has no ar/fr translation and is recorded as not-built.
- Native reviews use separate `native_by`/`native_on`/`native_sha` fields, an extension of the spec's single `by`/`on`/`sha` triple.
- An AI edit could still forge an owner review (deferred).
- Tooling: codex/gemini/hermes/qwen agents were absent, so implementation and review ran on sonnet, and the five review layers ran as one combined call.
