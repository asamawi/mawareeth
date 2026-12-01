---
title: 'Story 12.3: Clarify proof and refusal wording without implying scholarly approval'
type: 'feature'
created: '2026-12-01'
baseline_commit: 'ab2e18a1c5224bd6cfed2b4e7ceded14ac946e5e'
baseline_revision: 'ab2e18a1c5224bd6cfed2b4e7ceded14ac946e5e'
status: 'done'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-12-context.md'
  - '{project-root}/web/AGENTS.md'
warnings: ['oversized']
deferred:
  - summary: >-
      No shared contract fixture sends a grandmother group (two grandmothers sharing 1/6) through the Python and TS parsers, the web or the PDF.
    evidence: |-
      The grandmother case is verified only by the producer test SharedGroupTests; contracts/fixtures/presented_result/shared-group.json covers two wives only. A one-fixture addition would close it.
    location: >-
      contracts/fixtures/presented_result/
    severity: low
---

<intent-contract>

## Intent

**Problem:** The proof puts the group's fraction beside each member of a group, for example 1/8 beside each of two wives. Nothing explains that two wives share the 1/8, so each gets 1/16 (`deferred-work.md:163`). Two refusals need work: the Malikiyya refusal mostly repeats the School's name, and the invalid-family refusal ends by telling the family to "check the heirs". The landing, about and FAQ pages never say that the Ja'fari school is not supported, yet the Interview offers it and refuses it. The owner has no single packet of the proof, refusal and kinship wording with its examples and open scholar questions.

**Approach:**
1. The server adds a typed, worded `group` field to each evidence heir. It comes from the engine table's existing `group_span` and `prescribed` values. The web and the PDF only display it (PresentedResult contract 4 → 5).
2. Rewrite the two refusals in ar/en/fr.
3. Add the Ja'fari sentence to the public coverage copy.
4. Add a generated, drift-checked owner review packet.

Nothing is marked reviewed.

## Boundaries & Constraints

**Always:**

**1. The `group` field** (`presentation/present.py`):
- Every evidence heir gets `group`: `null`, or `{count: int, fraction: FractionLeaf, share: FractionLeaf, text: str}`.
- `FractionLeaf` is the existing `_fraction(fmt, x)` shape.
- **When it is non-null:** only when all of these hold:
  - the heir's rule is `fixed` or `fixed_and_residuary`;
  - the heir sits in that estate's engine table in a group whose first row has `group_span` > 1 and whose `prescribed` is not null;
  - the group has more than one non-blocked member.
- **The values:**
  - `count` = that number of members;
  - `fraction` = the group's `prescribed`;
  - `share` = `prescribed / count`, an exact `Fraction`, computed server-side only;
  - `text` = the new catalog term `proof.group.shared`, formatted with `{count}` (Babel integer), `{fraction}` and `{share}` (Babel fraction text).
- A lone heir, a residuary group or a blocked heir gets `null`.
- **Which table:** estate `order` n uses table n. That is the single table, or `table['layers'][n-1]['table']`.

**2. The contract bump to 5:**
- `engine/contracts/codes.py`, `web/src/contracts/codes.ts`, `contracts/manifest.json` and `contracts/codes.json` (if it carries versions) all bump the PresentedResult contract to 5.
- The Python and TS parsers require the `group` key and validate it:
  - `count` ≥ 2;
  - `share * count == fraction`;
  - non-null only on a `fixed` or `fixed_and_residuary` rule;
  - `text` non-empty.
- **Fixtures:**
  - regenerate every `contracts/fixtures/presented_result/*.json` and `api/contracts/preview-presented-fixtures.json`, plus any version-pinned e2e/web fixture (e.g. `web/e2e/fixtures/fifty-heirs.json`, `web/src/test/preview-fixtures.ts`), from the producer, never by hand;
  - add invalid cases for each new rule to `contracts/fixtures/invalid/presented_result.json`;
  - run `python scripts/contract_fixtures_lock.py`.

**3. The new catalog term `proof.group.shared`:**
- Add it to `i18n/terms/{ar,en,fr}.json` with `review: "pending"` and `placeholders: ["count", "fraction", "share"]`.
- en: `"{count} heirs share {fraction} together, so each receives {share}"`.
- ar: `"يشترك {count} من الورثة في {fraction}، فلكل واحد منهم {share}"`.
- fr: `"{count} héritiers se partagent {fraction}, soit {share} chacun"`.
- Regenerate `catalog.generated.ts`.

**4. Consumers:**
- **Web:** `web/src/interview/table.ts` `evidenceNotes` adds `labels.group = heir.group?.text ?? null`. Every proof panel that lists labels shows it as its own line. Show it before the condition line where the label order is explicit.
- **PDF:** `reports/report.py` adds `group` to `LABEL_KINDS` (its `_label` returns `entry['group']['text']` or None).
- Neither the web nor the PDF does any arithmetic on fractions.

**5. Refusal rewrites** (`i18n/terms/*.json`):

`refusal.malikiyya_disputed`:
- en: "For this exact family (a husband, a mother or grandmother, a grandfather, two or more maternal siblings and a paternal brother), Maliki scholars give different answers, so Mawareeth does not choose between them and shows no shares."
- ar: "في هذه الأسرة بعينها (زوج، وأم أو جدة، وجد، واثنان فأكثر من الإخوة لأم، وأخ لأب) اختلفت أجوبة علماء المالكية، فلا يرجّح مواريث بينها ولا تُعرض أنصبة."
- fr: "Pour cette famille précise (un mari, une mère ou grand-mère, un grand-père, au moins deux frères ou sœurs utérins et un frère consanguin), les savants malikites donnent des réponses différentes ; Mawareeth ne tranche pas et n'affiche aucune part."

`refusal.invalid_family`:
- en: "These relatives cannot all be present together (for example two fathers, or a husband for a male deceased), so no shares are shown. Changing or removing the relative that does not fit will show the shares."
- ar: "لا يمكن أن يجتمع هؤلاء الأقارب معًا (مثل أبوين، أو زوج لمتوفى ذكر)، فلا تُعرض أنصبة. عند تعديل القريب غير المناسب أو حذفه تظهر الأنصبة."
- fr: "Ces proches ne peuvent pas être tous présents ensemble (par exemple deux pères, ou un mari pour un défunt de sexe masculin) ; aucune part n'est donc affichée. Modifiez ou retirez le proche qui ne convient pas pour voir les parts."

**6. Ja'fari copy** (`web/src/i18n/public-pages.ts`, ar/en/fr):
- Append a sentence to the landing "Four Sunni schools" coverage body, the FAQ "Which schools…" answer, and the about `limitsBody`.
  - en: "The Ja'fari school is not supported yet: if you choose it, Mawareeth says so and shows no shares."
  - ar: "المذهب الجعفري غير مدعوم بعد: إذا اخترته تُبيّن مواريث ذلك ولا تعرض أنصبة."
  - fr: "L'école jafarite n'est pas encore prise en charge : si vous la choisissez, Mawareeth le signale et n'affiche aucune part."
- Append only. Do not change the structure or other sentences, and keep the four-Sunni-School wording as it is.

**7. The owner review packet:**
- `api/management/commands/proof_review_packet.py` writes `_bmad-output/implementation-artifacts/epic-12-proof-refusal-review-packet.md`, and `--check` exits non-zero on drift.
- It opens with the rule, in bold: **No outside legal or scholarly sign-off is claimed. Only the owner sets owner-reviewed; no test, AI edit or browser test may.**
- Its sections, all built from live sources:
  - **Proof codes:** every `proof.*` term key with its en/ar/fr text and catalog review state.
  - **Verses by relationship:** `calc/proof.py` `VERSES` and `VERSE_RULES`, with the relationship labels in en/ar/fr.
  - **Grandmother positions:** `father_blocks_his_mother`, `grandmother_inherits_with_her_son`, `radd`, `radd_later_scholars` (including whether plain radd should mention the spouse).
  - **Refusals:** every `refusal.*` term in en/ar/fr. Malikiyya and unsupported-School are each shown with the old en text from baseline `ab2e18a1` beside the new text.
  - **Kinship and lineage:** all 23 `api/kinship.py` `PATHS` (relationship, path code, en/ar/fr label).
  - **Hints, ambiguity questions and spouse wording:** these live in `messages.ts`. List them as keys pointing at their rows in `epic-12-copy-review-checklist.md`.
  - **Worked examples:** `api.preview.preview(case)` under `translation.override` for each of en/ar/fr. Show the shares and the proof group/refusal text for:
    - two wives and a son;
    - paternal grandmother, maternal grandmother and a son, under School `hanbali`;
    - a single wife and a son (no group line);
    - the Malikiyya family under School `maliki`;
    - School `jafari`;
    - an invalid family (two fathers).
  - **Manasikhat:** the refusal text in en/ar/fr.
  - **Open questions for a qualified scholar:** quote `deferred-work.md` and do not resolve them. Cover:
    - the derivation table and ambiguity questions (l.3-5);
    - layered previews (l.103-105);
    - the Malikiyya ruling and Shibh al-Malikiyya (l.143, l.147);
    - the verses by relationship (l.159-160);
    - the grandmother rules (l.167-168);
    - radd later scholars (l.171);
    - the manasikhat matrix (l.229).
- The packet is byte-stable: no timestamps, sorted keys.

**8. Checklist and backlog:**
- `i18n/copy-review.json` adds `catalog:proof.group.shared`:
  - topics `["proof"]`, `follow_up: "story-12.3"`;
  - ar and fr `owner: awaiting-scholar, native: pending`;
  - backlog `deferred-work.md: Calculation engine & proof — Say in the proof when a fixed share is split`.
- Regenerate the checklist view with `npm run i18n:write`.
- Append a `## Story 12.3` section to `deferred-work.md`. It records that the new and changed ar/fr text needs owner and native review: `proof.group.shared`, the two refusals and the Ja'fari sentences. It also points at the packet. Leave the old entries in place.

**Never:**
- No change to engine shares, blocking, lineage or refusal decisions. Do not change `engine/` apart from `engine/contracts/` (codes and presented parsing).
- No fraction arithmetic in the browser or the PDF.
- No Ja'fari rules, no Shibh al-Malikiyya decision, and no removal of any refusal.
- Never set `review: reviewed`, `owner-reviewed` or `native-reviewed`.
- Never remove the law or translation Beta status or claim outside sign-off.
- Do not change any user-facing text besides items 3, 5 and 6.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Two wives | wife, wife, son (en) | each wife's evidence `group` = count 2, fraction 1/8, share 1/16, text "2 heirs share 1/8 together, so each receives 1/16" | — |
| Grandmothers | paternal + maternal grandmother, son (hanbali) | each `group` count 2, fraction 1/6, share 1/12 | — |
| Single heir | one wife, son | wife `group` null | — |
| Residuary group | two sons | `group` null | — |
| Arabic | two wives, `ar` | text uses Arabic-Indic digits from Babel | — |
| Contract misuse | group count 1, or share×count≠fraction, or group on residuary rule | parser fails (Python and TS) | invalid fixture |
| Old version | PresentedResult version 4 | rejected as unsupported version | existing rule |
| Packet drift | sources changed, packet not rewritten | `proof_review_packet --check` exits 1 | test fails |

</intent-contract>

## Code Map

- `presentation/present.py:44-73` -- `_evidence_heir`/`_estate_evidence`/`_evidence`: add `group`. Here `result` comes with `table` (raw engine table, `evaluation.table`, :154/:181). Pass the table into `_evidence` and pick table n per estate order. `_fraction` :23 and `fmt.integer` (`presentation/formatting.py`) do the formatting.
- `engine/proof.py:84-125` -- `build_table`: `group_span` is the size on a group's first row, 0 on the other rows and 1 for an ungrouped heir. Each row has a `prescribed` fraction or None. Read-only.
- `engine/contracts/presented.py:191-210` -- `_evidence` parser: add `group` to the `obj(...)` keys and validate it. `engine/contracts/codes.py:3` -- `CONTRACT_VERSIONS`.
- `web/src/contracts/presented.ts:20-30,165-185` -- Evidence type and reader. `web/src/contracts/codes.ts:3` -- the version.
- `web/src/interview/table.ts:30-90` -- `ProofText.labels`, `evidenceNotes`. Grep for `labels.condition` / `ProofText` to find the panels that render labels (results view, share preview, tree), and update their tests.
- `reports/report.py:22-28,60-66` -- `LABEL_KINDS`, `_label`. `reports/templates/reports/draft.html:52-55` loops over labels and needs no template change.
- `i18n/terms/{ar,en,fr}.json` -- the term shape is `{text, review, placeholders}` (`engine/contracts/catalog.py:14-45`). `refusal.*` is at en.json :335-354. `i18n/__init__.py:57` `term()` returns the raw text; format it with `str.format` in present.py.
- `web/src/i18n/public-pages.ts` -- en landing coverage :425-430, about `limitsBody` :471, FAQ schools :487-488. The ar blocks are at :57-60, :103, :119; the fr blocks at :793-796, :839, :855.
- `contracts/` -- `manifest.json`, `codes.json`, `fixtures/presented_result/*.json`, `fixtures/invalid/presented_result.json`, `fixtures.lock.json` (`scripts/contract_fixtures_lock.py`). `engine/tests/test_contracts.py` checks them.
- `api/contracts/preview-presented-fixtures.json` -- `api/tests.py:1482` asserts it equals the bridge output. Regenerate it from `preview.preview` exactly as that test builds it. `api/tests.py:1517` pins `presented['version'] == 4`; change it to 5.
- Story 11.1's commit `9fe5f1419b777447b59c647f9c7e3012d58ab83a` is the template for a presented-contract bump. Follow its file list: `git show --stat`.
- `api/kinship.py:8-21` -- `PATHS` (23). `calc/proof.py:31-32,54-59` -- `VERSE_RULES`, `VERSES`. `api/preview.py` -- `preview(case)`. `api/tests.py:1305` -- the `PREVIEW_FIXTURES` case shape, to copy for the packet examples.
- `_bmad-output/implementation-artifacts/epic-12-legal-review-checklist.md` -- the packet's tone and header to mirror.
- `i18n/copy-review.json`, `web/scripts/i18n.mjs`, `web/src/i18n/validate.ts` -- Story 12.2's checklist (`npm run i18n` / `i18n:write`).

## Tasks & Acceptance

**Execution:**
- `i18n/terms/{ar,en,fr}.json` -- add `proof.group.shared` and rewrite the two refusals (Constraints 3, 5). Then run `npm run i18n:write`.
- `presentation/present.py` -- produce `group` (Constraint 1).
- `engine/contracts/codes.py`, `engine/contracts/presented.py`, `web/src/contracts/codes.ts`, `web/src/contracts/presented.ts`, `contracts/manifest.json` (and `codes.json` if versioned) -- bump to 5, parse and validate `group`.
- `contracts/fixtures/**`, `api/contracts/preview-presented-fixtures.json`, version-pinned web/e2e fixtures -- regenerate, add the invalid cases, relock.
- `web/src/interview/table.ts` and the proof panels -- show the group line.
- `reports/report.py` -- show the group line.
- `web/src/i18n/public-pages.ts` -- add the Ja'fari sentences (Constraint 6).
- `api/management/commands/proof_review_packet.py` -- the packet generator (Constraint 7). Write the packet file.
- `i18n/copy-review.json`, `deferred-work.md` -- Constraint 8.
- Tests:
  - `presentation/tests/test_present.py`: every matrix row on the producer side.
  - `engine/tests/test_contracts.py` (via the invalid fixtures) and `web/src/contracts/*.test.ts`: the parser rules.
  - `reports/tests.py`: the PDF context shows the group text for two wives (en and ar) and none for a single wife.
  - A web unit test: `evidenceNotes` passes the group text through.
  - `api/tests.py`: `call_command('proof_review_packet', '--check')` passes on the committed file and fails after a term changes (patch `i18n.term`), and the version pin moves to 5.
  - `web/e2e/results.spec.ts` (or `interview.spec.ts`): Full results for a two-wives fixture shows the group sentence in the proof panel.

**Acceptance Criteria:**
- Given two wives and a son, when Full results opens and when the draft PDF is built, then each wife's proof says that 2 heirs share 1/8 and each receives 1/16. The value comes from the server's text, and a single wife's proof has no such line.
- Given the Malikiyya family under School maliki in ar/en/fr, when the preview is refused, then the refusal states the disputed family composition and that no shares are shown, without being only the School's name. The engine still refuses.
- Given the landing, about and FAQ pages in ar/en/fr, when they render, then each states that the Ja'fari school is not supported yet. The four-Sunni-School wording, the calculation-aid disclaimer and the qualification advice are unchanged.
- Given the packet, when the owner opens it, then it lists every required item with en/ar/fr text, worked examples and open scholar questions, and it claims no review or sign-off.
- Given the checklist and catalog after this run, when they are read, then no term is `reviewed` and no entry is `owner-reviewed` or `native-reviewed`.

## Spec Change Log

## Review Triage Log

### 2026-12-01 — Review pass
- Layers ran as one combined sonnet `general-purpose` call (codex/gemini/hermes/qwen not in the agent roster; final fallback). No layer skipped.
- Note: the working tree also holds the owner's own concurrent review-UI edits (catalog `reviewed` flips, `owner-reviewed` checklist entries dated 2026-11-30, Arabic proof-term wording fixes, one `.po` msgstr). They are not part of this change and were left untouched.
- verdicts: 41 findings — high 0, medium 4, low 28, false 8, maybe-false 1
- findings:
  - blind-hunter
    - `[medium]` `[patch]` Arabic `refusal.invalid_family` gives "مثل أبوين" (father and mother, a valid family) as the impossible example — wrong meaning, from the spec's own drafted text. Fixed: "مثل أكثر من أب واحد" (the pre-change wording of that example). The spec text is AI-drafted copy, not intent, and remains pending owner/native review.
    - `[medium]` `[patch]` "so each receives {share}" is false when awl or radd changes the paid share. Fixed: the term now says the prescribed fraction and "{share} each before any adjustment" (en/ar/fr), still `pending`.
    - `[low]` `[reject]` French generic masculine "héritiers … chacun" for wives — standard French generic; the sentence is listed for native review (deferred-work Story 12.3).
    - `[low]` `[reject]` ASCII apostrophes in the new public-page sentences and the landing test's `&#x27;` unescape — cosmetic; the test still compares the full rendered text.
    - `[low]` `[reject]` brand name "مواريث" as a grammatical subject reads ambiguously — native-review item, listed in deferred-work.
    - `[low]` `[reject]` Malikiyya text names the family without a test tying it to the engine predicate — the wording describes the existing predicate (deferred-work l.143); a coupling test would need a second source of truth.
    - `[low]` `[patch]` group line is a `<dd>` with no `<dt>` inside the `<dl>` — fixed (see inheritance-table row below).
    - `[low]` `[patch]` packet's hard-coded `BASELINE_EN` lists the unchanged `school_not_supported`, and a missing open question degrades to "not found" — fixed: only the two changed refusals show old text; a missing question raises `CommandError`.
    - `[medium]` `[patch]` packet embeds catalog review states, so each owner review flip breaks `ProofReviewPacketTests` — fixed: review states removed from the packet.
    - `[low]` `[patch]` vacuous assertion in the lone/residuary/blocked group test — fixed with exact assertions.
    - `[low]` `[patch]` `calc/adapters.py:171` docstring still says v4 — fixed. The `fifty-heirs.json` `heir_id`/`room` churn is the fixture generator's own current output (`api/test_fifty_heir_fixture.py`), not a hand edit.
    - `[low]` `[reject]` Arabic group sentence asserted only against `term()` formatting — the producer test pins the formatted values; wording review belongs to the owner.
  - edge-case-hunter
    - `[false]` `[reject]` layered table indexed by `order-1` — table layers are validated as orders 1..3 in sequence (`engine/contracts/presented.py` `_table`), and evidence orders must equal their index+1 (`web/src/contracts/presented.ts:238`).
    - `[false]` `[reject]` truncated group / blocked member inside a span — the engine adds only heirs with a positive quote to a fixed group (`engine/single.py:526-536`), so a span never contains a blocked member and always has `span` rows.
    - `[false]` `[reject]` count from table members vs allocations — same refutation: group members are exactly the unblocked heirs of that group.
    - `[low]` `[patch]` awl/radd wording — same fix as the blind-hunter awl row.
    - `[low]` `[reject]` no upper bound on `count` in the parsers — a producer-only field; the 50-heir limit is enforced upstream.
    - `[low]` `[reject]` `group.text` not pinned to its numbers — text is server-worded like every other label; parsers do not re-derive any label text.
    - `[low]` `[reject]` TS reads `rule.code` after an earlier validation loop — ordering is correct today; a refactor concern only.
    - `[false]` `[reject]` `--check` fails without `_bmad-output` — that folder is tracked and always present in checkouts and CI.
    - `[low]` `[reject]` an example with an unexpected status prints "not ready" — the examples are fixed families; a change in status changes the packet and fails `--check`.
    - `[low]` `[patch]` missing open question silently embedded — same fix as the packet row above.
    - `[low]` `[reject]` `proof.group.shared` added by hand to Python and TS required-key lists — matches how every other required term is listed.
    - `[low]` `[reject]` future panels might omit the group line — speculative; the one renderer of `ProofText` shows it.
    - `[false]` `[reject]` claim "no term is reviewed" is false against the tree — the reviewed flips are the owner's own edits, not this change; this change sets none.
    - `[low]` `[reject]` PDF verified only as rendered HTML — the existing reports tests use the same HTML path; the PDF engine is unchanged.
  - verification-gap
    - `[low]` `[patch]` no layered fixture/test with a non-null group — fixed: layered producer test with a group on a later estate.
    - `[low]` `[defer]` grandmother group not sent through any consumer fixture — filed as defer; one-fixture addition.
    - `[low]` `[patch]` vacuous blocked-member assertion — same as the blind-hunter row.
    - `[low]` `[patch]` `ProofList` group line not unit-tested — fixed: render test added.
    - `[medium]` `[patch]` packet check coupled to owner-edited review state — same root cause as the blind-hunter packet row.
    - `[low]` `[reject]` Arabic/French refusal wording not asserted — AI-drafted copy pending review; asserting it would only pin the draft.
    - `[low]` `[patch]` `calc/adapters.py` docstring — same as above.
  - intent-alignment
    - `[false]` `[reject]` owner-reviewed recording left to the owner — the intent requires the owner to do it; the owner has started through the review UI.
    - `[low]` `[reject]` group shown on screen tested in English e2e only — Arabic and English are covered at PDF-context level, and the web renders the server's text unchanged.
    - `[low]` `[patch]` Arabic refusal contains a wrong example — same as the blind-hunter أبوين row.
    - `[maybe-false]` `[reject]` kinship/hajb wording is listed in the packet but not rewritten — the AC asks that revised text explain reasons plainly; which kinship strings need rewording is an owner decision from the packet. If true it would be low.
    - `[false]` `[reject]` public copy tested at data level — `landing.test.tsx` renders the pages and compares the rendered text.
  - cross-story-contract
    - `[low]` `[reject]` choose_school "chosen" previews carry no non-null group — the stored families there have no shared fixed group; the null path is the correct envelope.
    - `[false]` `[reject]` layered and grandmother variants would be rejected by a parser — both parsers accept any valid group regardless of estate order; the patched layered test sends one through the Python parser.
    - `[low]` `[reject]` `count` not cross-checked against the number of group heirs — consistent with how parsers treat other producer-derived numbers.

## Design Notes

**Why the server works out the group.** AD-19 and AD-25 forbid division in the consumers, so the presentation layer computes `prescribed / count`. The engine already records the group in the table (`group_span`, merged only when every member has the same prescribed share), so no engine change is needed. Both grandmothers fall in one engine group even though their relationships differ. `share` is the nominal per-person entitlement (1/16). An awl or radd adjustment is still explained by the existing steps and shown in the row's final share.

**Wording.** All new ar and fr text is AI-drafted. It ships as `pending` / `awaiting-scholar` and is listed for owner and native review, the same way Story 12.1 shipped its draft legal copy.

## Verification

**Commands:**
- `cd web && npm run i18n && npm run lint && npm run typecheck && npm test` -- expected: pass.
- `uv run python scripts/contract_fixtures_lock.py` and then `git diff --exit-code contracts/fixtures.lock.json` after it -- expected: the lock is up to date.
- `uv run python manage.py test presentation engine reports api.tests i18n --noinput --keepdb --parallel 2 --exclude-tag slow` -- expected: pass.
- `uv run python manage.py proof_review_packet --check` -- expected: exit 0.
- `cd web && npm run build && npx playwright test e2e/results.spec.ts e2e/interview.spec.ts e2e/french-journey.spec.ts e2e/shared.spec.ts --project=chromium` -- expected: pass.
- `git grep -n "owner-reviewed\|native-reviewed" -- i18n/copy-review.json` and `git grep -n '"reviewed"' -- i18n/terms` -- expected: no states set (only the field-name references the validator allows).

## Auto Run Result

Status: done

The owner's concurrent review-UI edits (catalog `reviewed` flips, Arabic proof wording fixes, `owner-reviewed` checklist entries and one `.po` msgstr) were committed separately first, at the owner's request, as 1559cda4be6ef97fa47c0a1fc9b7f0581800d756. This story's commit holds only its own changes.

**Summary:**
- **Shared fixed shares:** the proof now states the group's fraction, the number of heirs sharing it and each heir's prescribed share before any adjustment. Examples: two wives sharing 1/8 get 1/16 each; two grandmothers sharing 1/6 get 1/12 each.
  - The server produces the field from the engine table's `group_span` and `prescribed`, as a typed, worded `group` on each evidence heir. A lone heir gets `null`.
  - Full results and the draft PDF display it and do no arithmetic.
  - PresentedResult contract 4 → 5.
- **Refusals:** the Malikiyya and invalid-family refusals are rewritten in ar/en/fr.
- **Public pages:** the landing, about and FAQ pages say the Ja'fari school is not supported yet.
- **Review packet:** a generated, drift-checked owner review packet lists the proof, refusal and kinship wording, with worked examples and open scholar questions.
- **Review states:** this run marked nothing reviewed. Every new or changed term is `pending`.

**Files changed:**
- `presentation/present.py` — `group` producer (`_groups`, `_group`, `_estate_table`).
- `engine/contracts/codes.py`, `engine/contracts/presented.py`, `web/src/contracts/codes.ts`, `web/src/contracts/presented.ts`, `contracts/manifest.json` — v5 and `group` validation.
- `contracts/fixtures/**`, `contracts/fixtures.lock.json`, `api/contracts/preview-presented-fixtures.json`, `api/contracts/preview-fixtures.json`, `web/e2e/fixtures/fifty-heirs.json` — regenerated fixtures, a new `shared-group.json`, and invalid group cases.
- `i18n/terms/{ar,en,fr}.json`, `web/src/i18n/catalog.generated.ts` — `proof.group.shared` and the two rewritten refusals.
- `web/src/interview/table.ts`, `web/src/app/[locale]/results/inheritance-table.tsx` — the group line in the proof panel.
- `reports/report.py` — the group line in the PDF proof.
- `web/src/i18n/public-pages.ts` — the Ja'fari sentences.
- `api/management/commands/proof_review_packet.py`, `_bmad-output/implementation-artifacts/epic-12-proof-refusal-review-packet.md` — the packet generator and the packet.
- `i18n/copy-review.json`, `_bmad-output/implementation-artifacts/epic-12-copy-review-checklist.md`, `_bmad-output/implementation-artifacts/deferred-work.md` — the checklist entry, the regenerated view and the Story 12.3 review backlog.
- `calc/adapters.py` — docstring set to v5.
- `i18n/tests.py`, `web/src/i18n/validate.ts` — required-key lists.
- Tests:
  - `presentation/tests/test_present.py`, `reports/tests.py`, `api/tests.py`;
  - `web/src/interview/table.test.ts`, `web/src/app/[locale]/results/inheritance-table.test.tsx`, `web/src/app/[locale]/landing.test.tsx`, `web/src/app/[locale]/results/results-view.test.tsx`, `web/src/api/case.test.ts`, `web/src/interview/preview.test.ts`, `web/src/i18n/validate.test.ts`;
  - `web/e2e/results.spec.ts`.

**Review findings:** 41 in total: high 0, medium 4, low 28, false 8, maybe-false 1.
- **Patched (5 entries: 3 medium, 2 low):**
  - The Arabic invalid-family example used "أبوين" (parents); it now says "more than one father".
  - The group wording now says the prescribed share before any adjustment, which stays correct under awl and radd.
  - The packet no longer embeds review states, so the owner's review flips no longer break its check. A missing open question now fails the check, and old text is shown only for the two refusals that changed.
  - `<dl>` structure: the group line is now a `<p>` placed after the list.
  - Tests and docstring: a real test replaces the vacuous blocked-member assertion; new tests cover a layered group and the `ProofList` render; the stale v4 docstring is corrected.
- **Deferred (1 entry, low):** no grandmother-group fixture goes through the consumers.
- **Rejected:** every other finding, each with its reason in the Review Triage Log.

**Follow-up review recommended: false** (this pass patched 0 high entries and 3 medium entries; each medium patch is a direct correction whose result is pinned by a test or the packet check).

**Verification (after patches):**
- `npm run i18n` ok; lint 0 errors (11 existing warnings); typecheck clean; `npm test` 942/942.
- Contract fixture lock: rerunning `scripts/contract_fixtures_lock.py` leaves the file byte-identical.
- `manage.py proof_review_packet --check`: up to date.
- Django `presentation engine reports i18n api.tests api.test_fifty_heir_fixture api.test_contract_codes calc`: 697 tests, OK (2 skipped).
- `npm run build` ok. Playwright chromium on `results`, `interview`, `french-journey` and `shared`: 290 passed.
- `messages.ts` is unchanged. `proof.group.shared` and the two refusals are `pending` in all three locales. The `reviewed` values in the ar/fr catalogs and the `owner-reviewed` entries in the checklist are the owner's own 2026-11-30 edits.

**Residual risks:**
- All new and changed ar/fr text (the group sentence, the refusals and the Ja'fari sentence) is AI-drafted and still needs owner and native review. No outside legal or scholarly sign-off is claimed.
- The Arabic group sentence uses Latin digits, because the ar locale is configured for `latn`.
- Tooling: the codex, gemini, hermes and qwen agents were not in the roster, so implementation and review ran on sonnet, and the review layers ran as one combined call.
