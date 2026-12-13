---
title: 'Show bequests separately with cited calculation steps'
type: 'feature'
created: '2026-12-12'
status: 'done'
baseline_revision: '9a2c57d3560a0a208d2511647d617ad93a53086e'
review_loop_iteration: 0
followup_review_recommended: true
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-15-context.md'
  - '{project-root}/_bmad-output/implementation-artifacts/spec-15-2-record-the-facts-needed-to-apply-bequest-offsets.md'
  - '{project-root}/_bmad-output/implementation-artifacts/spec-14-5-cite-country-rules-in-proof-and-draft-pdf.md'
warnings: [oversized]
deferred:
  - summary: >-
      Shared and received views show a generic error when the owner's case needs a School choice (`choose_school`), instead of explaining it.
    evidence: |-
      The cross-story review found that shared-view.tsx:107-109 and received-view.tsx:88-90 explain only `unavailable`; a `choose_school` preview falls through to the generic error. This predates story 15.3 (no bequest involvement) and has no browser test.
    location: >-
      web/src/app/[locale]/shared/shared-view.tsx:107
    severity: low
---

<intent-contract>

## Intent

**Problem:** The engine (15.1) sets the Obligatory bequest aside and emits `kind: 'bequest'` allocations and `proof['obligatory_bequest']` evidence, but presentation drops that evidence. Beneficiaries look like ordinary heirs. Their proof cites "Default School for gaps" instead of the bequest articles. Nothing shows the set-aside total, the steps, or that the scholars' table divides only the remainder.

**Approach:** Bump PresentedResult to v7 with one nullable `bequest` block built in `presentation/present.py` from the engine's bequest evidence: a group total with cited sources, the beneficiaries, the remainder, and typed localized proof steps. The Share preview, Full results and draft PDF render it from the server's text. No surface computes or words it.

## Boundaries & Constraints

**Always:**
- **Contract (`engine/contracts/presented.py`, `web/src/contracts/presented.ts`, codes in py/json/ts):**
  - `presented_result` becomes version 7. It gains the top-level key `bequest`, which is null or this shape:
    ```
    { label: str,
      share: Fraction-obj,               # of the original estate
      amount: Money|null,
      beneficiaries: [person id],
      method: {code: 'two_pass'|'two_phase', text},
      sources: [source],                 # same shape as an evidence heir's sources
      remainder: {share: Fraction-obj, amount: Money|null, text: str},
      steps: [{key, text, persons: [person id], sources: [source]}] }
    ```
  - Step `key` is one of `eligibility`, `excluded_heirs`, `hypothetical_share`, `cap`, `offset`, `split` or `remainder`.
  - Both parsers (Python and TS) reject a block unless every rule below holds:
    - `bequest` is non-null only when the basis kind is `country` and the state is `answer`.
    - `beneficiaries` is unique and is exactly the person ids of the rows with kind `bequest`, in row order.
    - With one evidence entry, `share` equals the sum of the beneficiary rows' shares.
    - `remainder.share` equals 1 − `share`.
    - `amount` and `remainder.amount` are both null, or both money, exactly when the rows' amounts are null, or money.
    - `steps` is non-empty, and `sources` is non-empty whenever `share` > 0.
    - Every step has at least one source.
  - Add the ten `bequest_*` rule keys to `CITATION_KEYS` in `engine/contracts/codes.py`, `contracts/codes.json` and the TS codes.
- **Presentation (`presentation/present.py`, `presentation/citations.py`):**
  - The block is present exactly when a Country answer's first-estate proof has `obligatory_bequest` evidence. It is null for School, compare, Saudi and Lebanon, so their dumps are unchanged apart from `bequest: null` and the version.
  - `share` is the evidence's `bequest`. `amount` is the sum, over beneficiaries, of `round_minor(estate, the first-estate bequest share)`. `remainder.amount` is the estate minus `amount`, minus the rows' rounding line if there is one. Totals still reconcile through the existing signed rounding line. Fractions never change.
  - Steps, in this order:
    - `eligibility`: persons are the beneficiaries.
    - `excluded_heirs`: only when the evidence's `excluded` is non-empty; persons are those excluded.
    - `hypothetical_share`: one per branch; persons are `[root]`. The text gives the hypothetical fraction of the estate, plus the two-phase factor when it is present.
    - `cap`: the text has the cap fraction and the total before and after the cap. Use one template for within the cap and another for reduced to the cap.
    - `offset`: only under `credit_and_top_up`. One step per beneficiary with a nonzero credit, and one per root with a nonzero gift: the credit and the top-up. If every offset is zero, a single "none recorded" step with persons `[]`.
    - `split`: one per branch; persons are the branch's beneficiaries. The text gives the capped branch amount and says `male_double` or `equal`.
    - `remainder`: persons `[]`. The text says the heirs share the remaining fraction and that the table divides that remainder.
  - Each step's sources are the statute source for its key: `eligibility`→`bequest_lines`, `excluded_heirs`→`bequest_excluded_if_heir`, `hypothetical_share`→`bequest_method`, `cap`→`bequest_cap`, `offset`→`bequest_offsets`, `split`→`bequest_split`, `remainder`→`bequest_competing`.
  - The block's `sources` are the deduplicated step sources, in step order.
  - Any missing or non-statute bequest citation raises `PresentationError('citation_missing', key)` through the existing path. Never emit an uncited bequest.
  - `used_keys` maps rule `obligatory_bequest` to `bequest_lines`, `bequest_cap` and `bequest_split`, so a beneficiary's evidence cites the statute and not the default School.
  - Every number in the text is Babel's (`fmt.fraction`). Texts never embed person names. Persons travel as ids, and surfaces render names inside `<bdi>`.
  - Zero entitlement (roots, but a bequest of 0): the block is still emitted, with `share` 0, `beneficiaries` holding any zero-share bequest rows, and its steps. No surface shows it as a positive row.
  - Layered (later-death) Country results take the block from the first estate's bequest evidence and allocations. If `build_layered` drops that evidence, carry it through without changing `Result`.
- **Copy:**
  - New server templates go in `i18n/terms/{ar,en,fr}.json`: the label, the method labels, the step templates and the remainder text.
  - New web labels go in `web/src/i18n/messages.ts`, then `npm run i18n:write`.
  - Copy-review groups stay `pending`. Record every new string in `deferred-work.md` for native and owner review.
- **Surfaces:**
  - `previewRows` (`web/src/interview/preview.ts`) exposes `bequest` so every consumer gets the same data.
  - Share preview (`share-preview.tsx`) and Full results (`results-view.tsx`):
    - Before the person rows, a group row marked `data-bequest-group`: the label, the fraction, the amount when there is one, the sources in small type, and the beneficiaries' names.
    - The group row is not a person row and is never added into any total. It is rendered only when `share` > 0.
    - Beneficiary rows (kind `bequest`) carry visible text saying the person receives a bequest, not an inheritance.
    - After the rows, a remainder line: `remainder.text` plus its amount.
  - Full results' proof lists the steps: the text, the person names in `<bdi>`, and the sources. It also shows the zero-entitlement steps.
  - Shared and received views follow from the shared components. If they do not render the rows through them, wire them in.
  - `inheritance-table.tsx` shows `remainder.text` as a caption note when the block is non-null.
  - Draft PDF (`reports/report.py`, `draft.html`): the same group row, remainder line, table note and step list, with names resolved as for heirs.
  - Use the existing table caption, proof controls, 44px targets, focus ring, RTL and reflow classes. Build no new notice or formatting machinery.
  - Basis, version, Beta, notices and the calculation-aid disclaimer stay as they are.
- **Fixtures:**
  - Bump every `contracts/fixtures/presented_result/*.json` to version 7 with `bequest: null`.
  - Add `country-bequest.json`: the 900 example, with SAR estate 90000 minor.
  - Add invalid cases for each parser rule above.
  - Relock with `scripts/contract_fixtures_lock.py`.
  - Update `api/contracts/preview-presented-fixtures.json` and `web/e2e/fixtures/fifty-heirs.json`, plus any other v6 literal found by grep.

**Never:**
- Change the engine's arithmetic, `Result`/`Family` contracts, refusal reasons, or any School, compare, Saudi or Lebanon fraction.
- Edit `presets/sa`, `presets/lb`, `presets/testing/zz` or `presets/testing/zy`.
- Add Egypt or Morocco presets (15.4/15.5), or the School-result prompt (15.6).
- Compute or word bequest values in the browser or the PDF template.
- Show a predeceased parent as a row, or give them an allocation.
- Fake an owner or native review.
- Fix the deferred unsafe-integer offsets issue from 15.2: it stays deferred.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Worked 900 | `cap_split` (wife W, son X, predeceased S → G, H), zero offsets, estate SAR 900 | `bequest.share` 1/3, amount 300.00; beneficiaries [G, H] with rows 2/9 → 200.00 and 1/9 → 100.00; remainder 2/3 → 600.00; W 1/12 → 75.00, X 7/12 → 525.00; S has no row | — |
| No estate | the same family, estate null | the same fractions; `amount` and `remainder.amount` null; no money anywhere | — |
| Offsets | gift G 50 | an `offset` step for G with its credit and top-up; G's row is 150/900 | — |
| Zero entitlement | gift S ≥ the branch | `share` 0; the steps explain it; no group row on screen | — |
| Excluded heir | a grandchild who already inherits | an `excluded_heirs` step naming them; they get no bequest row | — |
| Missing citation | `bequest_cap` absent from the citations | `PresentationError('citation_missing','bequest_cap')`: preview unavailable, draft PDF 409 | no numbers |
| School/compare | the same family under Hanafi, or compare | `bequest` null; dumps equal to v6 apart from version and `bequest` | — |
| Refused | facts_required (unknown offsets) | refused body; no block, no rows | — |
| Locales | ar / en / fr | step and remainder text from the catalogs; Babel digits; names isolated | — |

</intent-contract>

## Code Map

- `engine/bequest.py:apply` (≈:254-345): evidence keys `method`, `cap`, `bequest`, `branches[{root, line, hypothetical, factor, capped, offset}]`, `beneficiaries[{person, branch, split, credit, top_up, voluntary, final}]`, `excluded`, `proof[{key, citation}]` (`PROOF_KEYS` :28). Bequest allocations: `_bequest_row` (kind `bequest`, rule `obligatory_bequest`, stage `obligatory_bequest`). Fractions in the evidence are `fraction_body` dicts. These are read-only.
- `engine/core.py:186-230`: where the bequest evidence joins the first estate's proof. For a layered result the proof comes from `proof_module.build_layered(...)` (`engine/proof.py`), whose `entries[i]['proof']` holds each estate's proof. Check that the first entry's bequest evidence survives `freeze`/`thaw`.
- `presentation/present.py`:
  - `present:183` is where the block goes, beside `shown['rows']` (≈:248-262).
  - `_Money.of` does the rounding.
  - The rounding line is computed at :258-261.
  - `_citer:131` is the Country-only gate.
  - `PresentedResult(...)` is built at :263. Add the field in dataclass order.
- `presentation/citations.py`: `used_keys:22` (add the `obligatory_bequest` mapping; it filters by `RULE_SCHEMA`, so use `ALL_RULE_SCHEMA` order for the bequest keys), `_statute:39`, `sources_of:57`.
- `engine/contracts/presented.py`: the dataclass at :17, `parse_presented_result:228`, `_sources:196` (reuse it for the block and step sources), and the dump helpers (`bequest` is a plain dict, so deep copy is enough).
- `engine/contracts/codes.py:3` (the version) and `:23` (`CITATION_KEYS`). `contracts/codes.json` and `contracts/manifest.json` hold the mirrored values.
- Story 14.5's commit `47eca7a6` is the template for a PresentedResult bump: every file it touched (fixtures, lock, `api/contracts/preview-presented-fixtures.json`, the web contract and parsers, `case.test.ts`, the table, the report). Use `git show 47eca7a6 --stat`.
- `presentation/tests/test_citations.py:41` `country()` round-trips through parse and dump. `engine/tests/test_bequest.py`'s `cap_split`/`rules`/`filled` build the 900 family. Reuse both.
- `i18n/terms/en.json` (`proof.rule.obligatory_bequest` :370, `proof.step.obligatory_bequest` :440): add keys under a new `bequest.*` prefix, in all three locales. `i18n/tests.py` checks parity and placeholders. `i18n/copy-review.json` holds the groups.
- `web/src/contracts/presented.ts` (the parser) and `web/src/contracts/codes.ts` (the version and keys).
- `web/src/interview/preview.ts:143` `previewRows`, `web/src/interview/results.ts:56-64` `resultEntries`, and `web/src/interview/table.ts:45-86` (evidence sources).
- `web/src/app/[locale]/interview/share-preview.tsx:476-520`: rows, unallocated and rounding. `web/src/app/[locale]/results/results-view.tsx:389-475`: the same in Full results, with the proof. `inheritance-table.tsx`: the table caption.
- `reports/report.py:34` `build_context` (shares, evidence and names at :41-69) and `reports/templates/reports/draft.html:29-56`: the shares rows, unallocated and rounding lines, and evidence sources.
- `api/preview.py` serves `present` output. A `citation_missing` there already gives `unavailable`. `api/test_offsets.py`'s `OffsetBase.lineage()` + `all_none()` gives a served zy case with a bequest. `presets/testing/zy` cites every bequest key with statute `sa_psl_m73`.
- `web/e2e/country-law.spec.ts`: mocked pinned previews (`PIN` :16). Add an available preview with a bequest block.

## Tasks & Acceptance

**Execution:**
- `engine/contracts/codes.py`, `contracts/codes.json`, `contracts/manifest.json`, `engine/contracts/presented.py`: version 7, `CITATION_KEYS` plus the bequest keys, the `bequest` field, its parse and dump, and the cross-checks. This is the contract.
- `presentation/citations.py`, `presentation/present.py` (and `engine/core.py`/`engine/proof.py` only if layered evidence is lost): build the block, cite the beneficiaries' evidence, and keep `citation_missing` on any gap. This is the single producer.
- `i18n/terms/{ar,en,fr}.json`, `i18n/copy-review.json`: the templates, as pending copy.
- `presentation/tests/test_bequest_presentation.py` (new): every matrix row except the served, PDF and locale-UI rows, plus a parse/dump round trip and a layered case if 15.1 supports one. This is the evidence.
- `contracts/fixtures/**`, `contracts/fixtures.lock.json`, `api/contracts/preview-presented-fixtures.json`, `web/e2e/fixtures/*.json`: the v7 relock, `country-bequest.json` and the invalid cases. These keep the cross-language contract.
- `web/src/contracts/presented.ts`, `codes.ts` (+ `contracts.test.ts`): the strict TS parser for the same rules. This gives parser parity.
- `web/src/interview/preview.ts`, `results.ts`, `table.ts` and their tests: expose `bequest` and the step view model. These are the shared view helpers.
- `web/src/app/[locale]/interview/share-preview.tsx`, `results/results-view.tsx`, `results/inheritance-table.tsx`, the shared/received views if needed, and their tests: the group row, beneficiary text, remainder line, table note and proof steps. These are the surfaces.
- `web/src/i18n/messages.ts` (+ generated catalog): the new web labels, pending review.
- `reports/report.py`, `reports/templates/reports/draft.html`, `reports/tests.py`: the PDF block, with a test that the rendered HTML has the same fractions and amounts as the presented result for the 900 case. This is screen/PDF parity.
- `api/test_offsets.py` (or `api/test_country_basis.py`): a served zy preview, after `all_none` and an estate of 900, carries the v7 block; the draft PDF renders it; a School switch gives `bequest: null`. This is the served boundary.
- `web/e2e/country-law.spec.ts`: a mocked bequest preview and Full results. Check the group row, the beneficiary text, the remainder line, the proof steps reachable by keyboard, and the RTL `ar` render. This is the accessible surface.
- `_bmad-output/implementation-artifacts/deferred-work.md`: the new strings for native and owner review, and the zero-entitlement-in-proof assumption. This is the handoff.

**Acceptance Criteria:**
- Given the zy fixture served with zero offsets and a SAR 900 estate, when the preview, Full results and draft PDF are read, then all three show a group row of 1/3 (300.00) citing the statute, G 200.00 and H 100.00 marked as receiving a bequest, and a remainder of 2/3 (600.00). S has no row, and the sum of the person rows plus the rounding line equals 900.00.
- Given the same case in Full results, when the proof is opened, then the steps for eligibility, hypothetical share, cap, offsets, split and remainder appear in order, each with its source. The table note says the table divides the remaining 2/3.
- Given a missing bequest citation or a refused calculation, when any surface renders, then no bequest row, numbers or stale block appear.
- Given ar, en and fr, when the result is rendered, then the bequest text comes from the shared catalogs, names are bidi-isolated, the layout works in RTL at 320px, and the Basis line, Beta and notices are unchanged.

## Spec Change Log

## Review Triage Log

### 2026-12-12 — Review pass
- Reviewers: one combined read-only codex call (tier deep, 155 kB code diff; the generated fixture JSON was left out of the diff file and remains covered by the contract tests in both languages) covering blind-hunter, edge-case-hunter, verification-gap, intent-alignment and cross-story-contract. Patches went to the step-03 sonnet implementer because they touch more than 3 files.
- verdicts: 43 findings — high 0, medium 17, low 24, false 2, maybe-false 0
- findings:
  - `[medium]` `[patch]` blind: a layered result's remainder amount can go negative (SAR 0.03, two later deaths), so the readers reject an available preview — fixed: layered remainder = estate − bequest minor; a SAR 0.03 layered test parses.
  - `[medium]` `[patch]` blind: excluded descendants are all told they already inherit, even when excluded by depth or ancestor — fixed: the `excluded_heirs` step lists only the already-an-heir exclusions.
  - `[medium]` `[patch]` blind: the split step states the capped amount before the root's gift is deducted — fixed: it states capped − offset.
  - `[low]` `[reject]` blind: the proof does not explain the competing-bequest reduction — the numbers are right and the step cites `bequest_competing`; a new reduction step needs new copy and branches for a rare case (voluntary bequests over the third).
  - `[low]` `[reject]` blind: in a later-death result the group total counts a beneficiary who has no row — rare (a beneficiary dying later), recorded in deferred-work.md; the fix needs a new contract field.
  - `[low]` `[patch]` blind: a fully credited beneficiary is named in the group as if paid — fixed: the group names and the beneficiary note cover only positive-share bequest rows.
  - `[medium]` `[patch]` blind: the PDF proof drops a named predeceased parent — fixed: the report's name lookup includes `died_before` persons.
  - `[low]` `[reject]` blind: two unnamed predeceased sons both read "Son" — the same relationship fallback as unnamed heirs elsewhere; numbering them adds new UI.
  - `[low]` `[reject]` blind: Full results' table shows the wife's 1/8 of the remainder, not the exact 1/12 — the table's note says it divides the remainder, and the row shows the original-estate percent, kirat and amount; adding an exact-fraction column changes the existing table projection.
  - `[low]` `[patch]` blind: the remainder text points to "the table below", which does not exist in the Share preview — fixed: the table clause is gone in ar/en/fr.
  - `[low]` `[patch]` blind: the readers accept bequest rows with `bequest: null` — fixed in both parsers, with an invalid fixture.
  - `[low]` `[patch]` blind: a default-School gap passes as a bequest source — fixed: block and step sources must be statute sources with a `bequest_*` key, in both parsers.
  - `[medium]` `[patch]` edge: negative layered remainder — fixed as above.
  - `[medium]` `[patch]` edge: wrong exclusion reason — fixed as above.
  - `[medium]` `[patch]` edge: when no descendant qualifies, the eligibility text still says some qualify — fixed: new `bequest.step.eligibility_none` term (pending review).
  - `[medium]` `[patch]` edge: the split amount ignores the root's gift — fixed as above.
  - `[low]` `[reject]` edge: competing reduction unexplained — as above.
  - `[medium]` `[patch]` edge: the PDF drops the parent's name — fixed as above.
  - `[low]` `[patch]` edge: bequest rows accepted with a null block — fixed as above.
  - `[low]` `[patch]` edge: gap sources accepted — fixed as above.
  - `[false]` `[reject]` edge claim: a depth exclusion can be shown while its own citation is missing — after the exclusion patch, depth and ancestor exclusions emit no step, so no citation is asked for them; the `bequest_lines` and depth keys still go through `citation_missing` wherever a step uses them.
  - `[medium]` `[patch]` verification-gap: no layered test with nonzero rounding — fixed with the SAR 0.03 test.
  - `[medium]` `[patch]` verification-gap: the bequest PDF checks stop at HTML — fixed: a bequest case added to the real-PDF extraction test (skipped where WeasyPrint is missing, as the existing one is).
  - `[low]` `[reject]` verification-gap: the Arabic e2e uses the English payload — the Arabic server text is checked in the Python locale test; the e2e checks RTL layout at 320px; a locale-matched browser fixture is a new fixture set.
  - `[medium]` `[patch]` verification-gap: the zero-entitlement UI tests mutate a positive fixture — fixed: a produced zero-entitlement block drives the component test.
  - `[low]` `[reject]` verification-gap: no positive-to-refusal transition test — the block comes from the same `preview` object as the rows (`previewRows`), so it cannot outlive them; a refused preview renders no available content.
  - `[low]` `[reject]` intent: Full results omits the exact 1/12 — as the blind row above.
  - `[medium]` `[patch]` intent: localized/PDF output checked at HTML and with an English mock — the PDF half fixed with the real-PDF test; the locale half rejected as the verification-gap row above.
  - `[medium]` `[patch]` cross-story: the Python reader rejects the layered SAR 0.03 result — the negative-remainder fix.
  - `[medium]` `[patch]` cross-story: the owner browser reader fails the same result — the same fix.
  - `[medium]` `[patch]` cross-story: the shared view fails the same result — the same fix.
  - `[medium]` `[patch]` cross-story: the received view fails the same result — the same fix.
  - `[low]` `[patch]` cross-story: the draft PDF prints the negative remainder — the same fix.
  - `[false]` `[reject]` cross-story: open v6 tabs reject v7 across a deploy or rollback — the exact-version check is the established contract policy, used for every bump (14.5's v5→v6 the same); the deploy and rollback gates handle it.
  - `[low]` `[reject]` cross-story gap: the positive browser mock lacks revision and Country sidecars — each sidecar has its own strict parser test, and the parser merges them independently (as in 15.2).
  - `[low]` `[reject]` cross-story gap: no browser positive bequest without an estate — the TS parser test covers nullable amounts, and the producer round-trip covers the shape.
  - `[low]` `[patch]` cross-story gap: zero entitlement is only tested by mutating a positive fixture — the produced zero fixture above.
  - `[low]` `[reject]` cross-story gap: no layered bequest in the browser — the Python layered test now parses the produced dump through the same rules the TS parser mirrors.
  - `[low]` `[reject]` cross-story gap: the full unavailable envelope with offsets — unchanged by this story (15.2 rejected the same gap).
  - `[low]` `[reject]` cross-story gap: shared/received Country bequest in the browser — both delegate to the tested `parsePreview`.
  - `[low]` `[reject]` cross-story gap: shared/received compare agreement — not changed by this story.
  - `[low]` `[reject]` cross-story gap: shared/received unavailable — not changed by this story.
  - `[low]` `[defer]` cross-story gap: shared and received views show a generic error for `choose_school` — this predates the story; deferred.

## Design Notes

- One block, not new row kinds: the per-person rows stay the source of the totals and the rounding line. The group row only summarises them, so nothing is counted twice. `amount` is the sum of the beneficiaries' rounded amounts, so the group row always agrees with its own rows on screen and in the PDF.
- Texts carry fractions but never names. A name inside translated text would need bidi control characters in the catalog. Ids plus `<bdi>` rendering keep isolation in the existing pattern.
- Example `remainder.text` (en): "The heirs share the remaining 2/3 of the estate. The table below divides this remainder; each person's fraction above is of the whole estate."

## Verification

**Commands:**
- `python scripts/contract_fixtures_lock.py` and then `git diff --stat contracts/`: expected, the lock is regenerated and only intended fixtures change.
- `uv run python manage.py test engine presets presentation i18n reports api.test_offsets api.test_country_basis api.test_snapshots api.tests calc.test_engine_parity calc.test_switch_gate mawareeth --noinput --keepdb --parallel 2 --exclude-tag slow`: expected, all pass.
- `cd web && npm run i18n && npx tsc --noEmit -p . && npm test`: expected, the catalog is valid, there are no type errors, and all unit tests pass.
- `cd web && npm run build && npm run test:e2e -- country-law.spec.ts accessibility.spec.ts interview.spec.ts --project=chromium`: expected, pass.

## Auto Run Result

Status: done

**Summary:** A Country answer whose law sets an Obligatory bequest aside now carries one `bequest` block in PresentedResult v7, built only by presentation. The block holds the group total, its amount, the beneficiaries, the method, the statute sources, the remainder the heirs share, and typed, localized proof steps: eligibility, excluded heirs, the hypothetical share, the cap, offsets, the split and the remainder. The Share preview, Full results and draft PDF show a separate cited group row (hidden when it is zero). Beneficiary rows are marked as receiving a bequest, the remainder is stated, and the scholars' table carries a note. Full results and the PDF list the cited steps. A beneficiary's own evidence now cites the bequest articles instead of the default School. A missing or non-statute bequest citation fails closed through `citation_missing`. School, compare, Saudi and Lebanon answers carry `bequest: null` and are otherwise unchanged.

**Files changed:**
- `engine/contracts/presented.py`, `engine/contracts/codes.py`, `contracts/codes.json`, `contracts/manifest.json`, `web/src/contracts/presented.ts`, `web/src/contracts/codes.ts`: v7, the `bequest` block and its cross-checks, and the `bequest_*` citation keys, in both readers.
- `presentation/bequest.py` (new), `presentation/present.py`, `presentation/compare.py` (`Outcome.rule_set`), `presentation/citations.py`: the single producer and the beneficiary citations.
- `i18n/terms/{ar,en,fr}.json`, `i18n/copy-review.json`, `i18n/tests.py`, `web/src/i18n/*`: the bequest catalog terms and web labels, all pending review.
- `web/src/interview/preview.ts`, `results.ts`, `bequest.ts` (new), `web/src/app/[locale]/results/bequest.tsx` (new), `share-preview.tsx`, `results-view.tsx`, `inheritance-table.tsx`: the group row, beneficiary note, remainder line, table note and proof steps.
- `reports/report.py`, `reports/templates/reports/draft.html`: the same in the draft PDF, with predeceased parents named.
- Fixtures: all presented fixtures moved to v7. New `country-bequest.json` and `country-bequest-zero.json`, new invalid cases, `api/contracts/preview-presented-fixtures.json`, `web/e2e/fixtures/fifty-heirs.json`, and the relocked `contracts/fixtures.lock.json`.
- Tests: `presentation/tests/test_bequest_presentation.py` (new), `test_present.py`, `test_citations.py`, `api/test_offsets.py`, `api/tests.py`, `reports/tests.py`, `web/.../bequest.test.tsx` (new), `share-preview.test.tsx`, `preview.test.ts`, `case.test.ts`, `contracts.test.ts`, `web/e2e/country-law.spec.ts`.
- `deferred-work.md`, `epic-12-copy-review-checklist.md`: the copy and the choices for native and owner review.

**Review:** 43 findings (medium 17, low 24, false 2), from one combined deep codex pass.
- **Patched:** 9 fixes, covering 25 findings (17 medium, 8 low): the negative layered remainder, the exclusion reason, the split amount after the root's gift, no-one-qualifies copy, the remainder copy, the parent's name in the PDF, stricter readers (a null block with bequest rows, and gap sources), the zero-share naming with a produced zero fixture, and a real-PDF test.
- **Deferred:** 1 (low, predates this story): the shared and received views on `choose_school`.
- **Rejected:** 17 (2 false, 15 low), each with its reason in the triage log.
- **Parent fixes:** after the patches, the parent added a 150/900 assertion to the gift test (matrix audit) and moved `country-bequest.json` to the new copy. Only its three text fields changed. The fixture lock entry was dropped and regenerated, because v7 is not yet released.

**Follow-up review:** recommended (7 patched entries were medium). Unverified risk: the new real-PDF bequest test and the existing Country PDF extraction test are skipped on this host (WeasyPrint's native libraries are missing), so the downloaded PDF layout of the group row, proof list and Arabic text was checked only as HTML. The layered remainder fix is verified only at the producer and parser level, not in the browser.

**Verification:**
- `scripts/contract_fixtures_lock.py`: relocked.
- `manage.py test engine presets presentation i18n reports api.test_offsets api.test_country_basis api.test_snapshots api.tests calc.test_engine_parity calc.test_switch_gate mawareeth --keepdb --parallel 2 --exclude-tag slow`: 1058 ran, 5 skipped, 1 error. The error is `ProofReviewPacketTests.test_the_committed_packet_is_up_to_date`. It is pre-existing: `proof_review_packet --check` fails the same way on a clean worktree at the baseline `9a2c57d3`, and the committed epic-12 packet needs regenerating.
- `npm run i18n`: exit 0. `npx tsc --noEmit`: clean. `npm test`: 1086 pass, 0 fail.
- `npm run build`, then the e2e for country-law, accessibility and interview (chromium): 288 passed.
- Matrix audit: every row has a passing test in `test_bequest_presentation.py` or `api/test_offsets.py`. The gift row gained the 150/900 assertion.

**Residual risks:**
- All new ar/fr bequest copy, and the reworded split and remainder sentences, need native and owner review.
- Recorded in deferred-work.md for confirmation:
  - A later-death group amount counts a beneficiary with no row.
  - Unnamed persons are left out of step name lists.
  - Competing-bequest reductions have no step of their own.
- The 15.2 deferred unsafe-integer fractions from odd-cent offsets must still be settled before Egypt or Morocco goes live.
- The pre-existing stale proof review packet should be regenerated separately.
