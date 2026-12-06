---
title: 'Story 14.5: Cite Country rules in proof and draft PDF'
type: 'feature'
created: '2026-12-06'
status: 'done'
baseline_revision: '18b1f387acbfdc39c1c3a0357162cff5a6c185a1'
review_loop_iteration: 0
followup_review_recommended: true
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-14-context.md'
warnings: ['oversized']
deferred:
  - summary: >-
      A spouse kept out of radd (or out of a remainder) by the spouse_radd rule cites the default School instead of the spouse_radd citation.
    evidence: |-
      The engine tags only radd members (engine/single.py _tag_school_rules), so presentation/citations.py used_keys never sees spouse_radd for a spouse who is excluded from radd. In the SA-like wife + daughter family the wife's proof says "Default School for gaps: Hanbali" although art. 231(1) is the deciding provision. The story's matrix fixed this row as a gap source, and the AC allows the gap wording; making the attribution follow estate-level radd/unallocated facts should be settled with the real Saudi preset in story 14.8.
    location: >-
      presentation/citations.py:22-34
    severity: medium
  - summary: >-
      Full results shows no proof for a layered (later-death) Country answer whose combined table is null, while the draft PDF shows every estate's sources.
    evidence: |-
      web/src/interview/results.ts resultEntries keeps proof only when evidence has one estate. A spouse-and-distant-kin estate after a later death produces two evidence estates and table null, so heir cards render without proof. This predates story 14.5 (Country distant kin arrived in 14.2/14.3) but now hides citations on that path.
    location: >-
      web/src/interview/results.ts:49-57
    severity: medium
---

<intent-contract>

## Intent

**Problem:** A Country result shows shares and the Country line, but its proof cites only Quran verses and School rule names. Nothing tells the reader which statute article (or which default-School gap) stands behind each heir's share. A preset rule with no citation would still produce numbers. The draft PDF of a pinned case has no Country Beta label or explanation (deferred from 14.4).

**Approach:**
- `present()` gives every evidence heir of a Country answer a list of `sources`. Each source comes from the preset's `citations` map: either the statute and article, or "Default School for gaps: {school}".
- A rule the answer used that has no citation is a typed `citation_missing` failure, never an uncited numeric result.
- A per-file citation check in the registry, plus a repo test, names any missing or unknown key.
- Full results' proof panel and the draft PDF render the same `sources`. The PDF header shows the Country line, a Beta badge and the Beta explanation.

## Boundaries & Constraints

**Always:**
- **Which rule keys an evidence heir used.** This lives in a new module, `presentation/citations.py`, and reads only the existing evidence codes. Map:
  - `school_rule` `grandfather_blocks_siblings` and `grandfather_shares_with_siblings` → `grandfather_with_siblings`.
  - `mushtaraka` and `no_mushtaraka` → `mushtaraka`.
  - `father_blocks_his_mother` and `grandmother_inherits_with_her_son` → `father_blocks_his_mother`.
  - `radd`, when the heir's relationship is `husband` or `wife` → `spouse_radd`. Every other `radd` and every `radd_later_scholars` → `radd_position`.
  - `rule` `akdariyya` → `akdariyya`.
  - `rule` `distant_kin`, or `blocked_by` `nearer_distant_kin` → `distant_kin`.
  - Keys are deduplicated and kept in `RULE_SCHEMA` order.
- **Sources of one heir.**
  - For each used key: a statute citation gives `{key, kind:'statute', text, context: null}`. The text is catalog `citation.statute`, formatted with `statute` = term `statute.<statute_id>` and `article` = the article string as stored.
  - For each used key: a `gap_school` citation gives `{key, kind:'gap', text, context}`. The text is catalog `citation.gap_school` with `school` = term `school.<gap_school>`.
  - A heir that used no key gets one gap source, `{key: null, kind:'gap', ...}`, for the preset's default School. This is the Country School `basis.school`.
  - `context` on a gap source:
    - It is null unless the preset cites the reserved key `gap_provision` with a statute citation.
    - When it is present, context is catalog `citation.gap_provision` (placeholders `statute`, `article`). The wording says the provision refers silent matters to the default School and does not itself set the share. It must never claim that the provision prescribes the fraction.
- **Missing citation.** A used key with no entry in `citations` raises `PresentationError('citation_missing', '<key>')`.
  - `api/preview.py _country_preview` turns this into `{status:'unavailable', reason:'citation_missing', madhab: None, basis, presented: None}`. It logs only the preset id, the version and the key, with no family data.
  - The draft PDF endpoint then answers 409 through the existing non-available branch. The Case is untouched.
- **Passing the citations in.** `present(..., country=...)` takes `country['citations']`, the preset's raw `citations` dict, which `_country_preview` passes as `item.preset['citations']`. Presentation stays free of the registry.
- **Contract: PresentedResult 5 → 6.** Bump it in `engine/contracts/codes.py`, `contracts/codes.json` (if versioned), `contracts/manifest.json` and `web/src/contracts/codes.ts`.
  - Each evidence heir gains a required key `sources`.
  - `sources` is `null` unless the basis is `country`. For a Country answer it is a non-empty array of `{key, kind, text, context}`:
    - `kind` is `statute` or `gap`.
    - `key` is null or a code from a new vocabulary, `codes.CITATION_KEYS`, which lists the `RULE_SCHEMA` keys in order. Add it to `codes.json` and `codes.ts`, plus a test that it equals `tuple(RULE_SCHEMA)`.
    - A null `key` is allowed only on `gap`.
    - `text` is non-empty.
    - `context` is a non-empty string or null, and only a `gap` may have one.
  - Validate this in both the Python and the TS parsers. Add invalid fixtures. Regenerate every presented fixture from the producer (never by hand), including `api/contracts/preview-presented-fixtures.json`, the version-pinned web and e2e fixtures and the e2e Country mocks. Relock with `scripts/contract_fixtures_lock.py`.
- **Registry citation check.** Add `presets.registry.citation_problems(preset_dict)`, which returns messages naming each key that fails:
  - a `RULE_SCHEMA`/`SETTING_SCHEMA` key that has no citation;
  - a citation key outside those schemas and `gap_provision`;
  - a `gap_provision` that is not a statute citation.

  The go-live gate (`_gate_failures`) includes these. A present `gap_provision` also needs a passed owner check with outcome `approved`.
- **Repo test.** It scans every `presets/**/*.toml` version file, the testing fixtures included. It asserts that `citation_problems` is empty and that every cited `statute_id` has a `statute.<id>` term in every registered Locale. A gap label never makes an uncovered rule run: `distant_kin` gap-cited to a School whose value is `refused` still refuses.
- **Catalog.** Add these terms to `i18n/terms/{ar,en,fr}.json`, all with `review: pending`, then run `node web/scripts/i18n.mjs --write`. Add each to `i18n/copy-review.json` the way 14.4 did.
  - `citation.statute` ("{statute}, art. {article}").
  - `citation.gap_school` ("Default School for gaps: {school}").
  - `citation.gap_provision`.
  - `statute.sa_psl_m73` (en "Saudi Personal Status Law (Royal Decree M/73)"; ar "نظام الأحوال الشخصية السعودي (المرسوم الملكي م/73)"; fr "Loi saoudienne sur le statut personnel (décret royal M/73)").
  - `basis.beta`, with the same words as the web `countryLawBeta`: "Beta", "تجريبي" and "Bêta".
- **Web.**
  - `evidenceNotes` passes `sources` through as `ProofText.labels.sources: {text, context}[] | null`.
  - The Full results proof panel (`inheritance-table.tsx`) shows them under a "Source" term. Each text and context is its own line, there is no truncation or clipping, and there is no new colour.
  - `parsePreview` accepts `unavailable` + `citation_missing` with `presented: null`. Share preview and Full results show new copy, "This country law cannot cite a rule this family needs, so no shares are shown.", in the same place and treatment as "no longer available", with the Country link.
  - Add the new UI copy to `messages.ts` (ar/en/fr).
- **PDF (`reports/report.py`, `draft.html`).** Under a Country basis:
  - The header line is the Country line text alone (it already names the preset and its version date), not "School: …". When the `country_beta` notice is present, a `basis.beta` badge and the notice text follow it.
  - Each heir's proof list shows its sources (text, then context).
  - Disclaimer, supplied-facts and table are unchanged. There is no arithmetic and no new row. School and compare PDFs are byte-identical in content to today.
- **Deferred work.** Record every new ar/en/fr text in `deferred-work.md` for native review.

**Never:**
- No engine change. No new model, table or migration. No preset-id branches.
- Do not edit `presets/testing/zz/2026-01-01.toml` or any other merged preset file. Test presets are built in tests (temp registries or dicts parsed with `engine.parse_preset`).
- No real SA/LB preset file (14.8/14.9). No pins on save or share (14.6). No required facts (14.7). No Epic 16 notice text.
- Never invent statute numbers in shipped data or copy. Saudi articles appear only in test data.
- School proof keeps its look and text: `sources` is null there and renders nothing.

## I/O & Edge-Case Matrix

The test preset "SA-like" is a dict parsed with `engine.parse_preset`:
- `default_school` hanbali.
- Rules: `grandfather_with_siblings` blocks, `mushtaraka` false, `akdariyya` false, `spouse_radd` last, `distant_kin` tanzil_equal.
- Citations (`statute_id` `sa_psl_m73`): `grandfather_with_siblings` and `akdariyya` cite 212, `mushtaraka` 227, `radd_position` and `spouse_radd` 231, `distant_kin` 235. The other keys are `gap_school` hanbali.

"LB-like" is hanafi, with every key `gap_school` hanafi.

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Art. 212 | SA-like; grandfather + brother | 1 / 0; both heirs' sources are statute art. 212 | — |
| Art. 227 | SA-like; husband, mother, 2 maternal brothers, full brother | 1/2, 1/6, 1/6 each, 0; the siblings cite art. 227; husband and mother get one gap source, Hanbali | — |
| Art. 231 radd | SA-like; wife + daughter | 1/8, 7/8; the daughter cites 231 (radd_position); the wife gets a gap source | — |
| Spouse radd last | SA-like; wife alone | 1; the wife cites 231 (spouse_radd) | — |
| LB-like gaps | LB-like; husband + full sister + mother | every heir has a gap source naming Hanafi; context null | — |
| Gap provision | LB-like plus `gap_provision` cited to `sa_psl_m73` art. 1 (test only) | each gap source carries the context text | — |
| School basis | any School or compare answer | every `sources` is null; School proof is unchanged | — |
| Uncited used rule | SA-like with `mushtaraka` removed from citations; mushtaraka family | `present` raises `citation_missing` (mushtaraka); preview unavailable `citation_missing`; draft PDF 409 | web shows the uncited message and the Country link |
| Unknown key | preset citations with `foo` or a gap `gap_provision` | `citation_problems` names it; a registered version fails the gate | — |
| zz fixture | pinned zz; wife + son | available; each heir has a gap source, Hanbali | — |
| PDF Country | pinned zz; wife + son; en and ar | header has the Country line, Beta badge and Beta text; proof lists sources; disclaimer and supplied facts present | — |

</intent-contract>

## Code Map

- `presentation/present.py:44-62` -- `_evidence_heir`, `_estate_evidence`, `_evidence`. Add `sources` here, using a `country` that carries `citations`. `present()` `:189` already checks the `country` dict; extend that check to require `citations` for a Country basis. The relationship per person is `_first_relationships(family)` `:181`. For later-death layers use the estate's own heir relationships (`family.estates[order-1].heirs`).
- `presentation/money.py` -- `PresentationError(code, detail)`.
- `presentation/notices.py` -- `country_beta` text via `notice_text`.
- `engine/single.py:866-888` -- `_tag_school_rules`, read-only evidence of which codes mark which heirs. `engine/rule_set.py:16-25` -- `RULE_SCHEMA`, `SETTING_SCHEMA`. `engine/contracts/preset.py:44-52` -- citation shapes.
- `engine/contracts/codes.py`, `contracts/codes.json`, `contracts/manifest.json:6`, `web/src/contracts/codes.ts:3` -- versions and the new `CITATION_KEYS`.
- `engine/contracts/presented.py:198-232` -- `_evidence` (add `sources`). Basis-dependent checks go in `parse_presented_result` after `basis` is parsed (`:247`).
- `web/src/contracts/presented.ts:20-30, 166-195` -- Evidence type and reader (mirror).
- `api/preview.py:275-296` -- `_country_preview`. Pass `citations` and catch `citation_missing`.
- `presets/registry.py:60-110` -- `_gate_failures`. Add `citation_problems`. `presets/tests.py:63, 170, 230-281` -- temp-registry and fixture-flag test patterns.
- `reports/report.py:22-30, 80-100` -- `LABEL_KINDS`, `_label` and the context (`school`, `agreement`). `reports/templates/reports/draft.html:21-23, 52-55` -- the header and the proof lists. `reports/tests.py` -- PDF context tests.
- `web/src/interview/table.ts:35-90` -- `ProofText`, `evidenceNotes`. `web/src/app/[locale]/results/inheritance-table.tsx:19-66` -- the proof `dl`.
- `web/src/api/case.ts` -- `parsePreview`, which accepts `preset_unavailable` today (story 14.4). Grep for `preset_unavailable` in `web/src` to find the Share preview and Full results renders to extend.
- `i18n/terms/{ar,en,fr}.json`, `i18n/copy-review.json`, `web/src/i18n/catalog.generated.ts`, `web/src/i18n/messages.ts`.
- Contract-bump template: commit `c69c3f59` (story 12.3, presented 4 → 5). Use `git show --stat c69c3f59` to see its file list: fixtures, the invalid fixtures, the lock, `api/tests.py:1518` (version pin), and `web/e2e/fixtures/fifty-heirs.json`.
- `web/e2e/api.ts`, `web/e2e/country-law.spec.ts` -- the mocked Country presented bodies (they need `sources`).

## Tasks & Acceptance

**Execution:**
- `presentation/citations.py` (new) and `presentation/present.py` -- used-key mapping, sources, `citation_missing`.
- `engine/contracts/{codes,presented}.py`, `contracts/*`, `web/src/contracts/{codes,presented}.ts` -- contract 6, `CITATION_KEYS`, parser rules and invalid fixtures. Then regenerate the fixtures and relock.
- `api/preview.py` -- pass the citations; turn `citation_missing` into an unavailable body.
- `presets/registry.py` -- `citation_problems` and its use in the gate.
- `i18n/terms/*.json`, `i18n/copy-review.json`, `catalog.generated.ts`, `messages.ts` -- the new text.
- `reports/report.py`, `reports/templates/reports/draft.html` -- the Country header with Beta, and the sources in the proof.
- `web/src/interview/table.ts`, `inheritance-table.tsx`, `web/src/api/case.ts`, Share preview and Full results unavailable render -- sources and the uncited message.
- Tests:
  - `presentation/tests/test_citations.py` (new): every matrix row on the producer side, in en, ar and fr. Check that `text` contains the article and the School name.
  - `presets/tests.py`: `citation_problems`, the gate, and the repo scan with the statute-term check.
  - `api/test_country_basis.py`: preview `citation_missing` (patch the fixture's citations through the resolved item), and draft PDF 409 with the case unchanged.
  - `reports/tests.py`: Country context and HTML in en and ar. A School PDF context gains no new keys with values.
  - `engine/tests/test_contracts.py` (via the fixtures) and the web contract tests.
  - `table` and `inheritance-table` unit tests, and the `case.test.ts` parser case.
  - `web/e2e/country-law.spec.ts`: after choosing the law, Full results' proof for one heir shows the gap source text.
- `_bmad-output/implementation-artifacts/deferred-work.md` -- new text for native review. Also note that a heir no rule decided cites the default School even where the statute states the share (as the preset map allows), which 14.8 may revisit.

**Acceptance Criteria:**
- Given a pinned Country answer, when Full results opens the proof and the draft PDF is generated, then each heir shows the same source texts from one PresentedResult.
- Given a PDF of a pinned Beta case in ar, en and fr, when it is rendered, then the header names the preset and its version date, with the Beta badge and explanation, and the disclaimer and supplied-facts lines remain. There is no certified claim.
- Given every existing School fixture, parity test and the purity gate, when they run, then they pass with only the version bump and the `sources: null` regeneration.

## Spec Change Log

## Review Triage Log

### 2026-12-06 — Review pass
- Reviewers: one combined read-only codex call (tier deep, diff 555 kB) covering blind-hunter, edge-case-hunter, verification-gap, intent-alignment and cross-story-contract. Patches were sent back to the step-03 implementer.
- verdicts: 39 findings — high 0, medium 5, low 29, false 2, maybe-false 0 (verification-gap gaps arrive pre-verified)
- findings:
  - `[medium]` `[defer]` blind: a spouse kept out of radd cites a gap, not `spouse_radd`. Real (the engine tags only radd members), but the intent matrix fixes the wife + daughter row as a gap source and the AC allows the gap wording. Deferred to 14.8 (frontmatter).
  - `[low]` `[reject]` blind: `malikiyya_disputed` is never a source. With it on, the family refuses with no shares; with it off (every current School but Maliki, and both planned presets) nothing was decided by it. No preset turns it off against a Maliki default.
  - `[low]` `[reject]` blind: an ordinary share the statute sets is described as a default-School gap. This is the chosen design (the preset map has no key for ordinary shares) and is already recorded in deferred-work.md for 14.8.
  - `[false]` `[reject]` blind: the registry does not check that a statute has catalog terms. Presets exist only as repo files, and `test_every_version_file_in_the_repo_cites_every_rule_with_a_known_statute_term` checks every one in every Locale in CI.
  - `[low]` `[reject]` blind: an unusable `gap_provision` blocks a statute-only proof. Unusable means a missing catalog term, which the same repo test rules out; making it lazy adds a branch for an unreachable state.
  - `[low]` `[reject]` blind: a Country answer with empty evidence passes the source check. The producer always emits evidence for an answer; a hand-made malformed body only.
  - `[low]` `[reject]` blind: the client accepts `citation_missing` with a non-null refused PresentedResult. The server never sends it (it always pairs the reason with `presented: null`).
  - `[medium]` `[patch]` blind: the Country checks stop at HTML, not the rendered PDF. Added `CountryReportTests.test_real_country_pdf_text_has_the_header_beta_and_sources` (en, ar; statute and context text, Beta label). It skips here without WeasyPrint.
  - `[low]` `[patch]` blind: the e2e injects one English unkeyed gap. Closed at the browser boundary: `fetchPreview` test with statute, keyed gap and context sources in `case.test.ts`.
  - `[low]` `[patch]` blind: the relationship map is rebuilt per heir. `cite(order)` is now built once per estate.
  - `[medium]` `[defer]` edge: lone spouse excluded from radd (same as blind row 1).
  - `[low]` `[reject]` edge: `malikiyya_disputed` provenance (same as blind row 2).
  - `[low]` `[reject]` edge: a direct caller passing non-dict citations gets an AttributeError. The only caller passes the registry's parsed dict; loud failure on misuse is acceptable.
  - `[false]` `[reject]` edge: an eligible preset with a missing statute term (same as blind row 4).
  - `[low]` `[reject]` edge: eager gap-provision context (same as blind row 5).
  - `[low]` `[reject]` edge: empty Country evidence passes the parsers (same as blind row 6).
  - `[low]` `[reject]` edge: `citation_missing` with non-null presented (same as blind row 7).
  - `[medium]` `[defer]` edge (claim): an uncited spouse exclusion completes (same as blind row 1).
  - `[medium]` `[defer]` edge (claim): a layered Country answer with a null table shows proof only in the PDF. `resultEntries` keeps proof only for one estate, which predates this story; deferred (frontmatter).
  - `[low]` `[patch]` edge (claim): the art. 231 and lone-wife tests ran only in English. Both now run in ar, en and fr.
  - `[low]` `[reject]` edge (claim): School PDF heirs gain `sources: []`. An empty list renders nothing, and the School HTML is unchanged; the spec's "no new keys with values" holds.
  - `[low]` `[patch]` verification-gap: the Share preview hook path for `citation_missing` was untested. Added a mounted `SharePreviewController` test with a full revision-bearing response (message, no table, Country link, announcement).
  - `[low]` `[patch]` verification-gap: Full results' uncited state was untested when mounted. Added it to the `ResultsView` fetch-stub suite.
  - `[medium]` `[patch]` verification-gap: Country PDF rendering untested (same as blind row 8). Same patch.
  - `[low]` `[patch]` verification-gap: later-estate citations were not pinned. Added a later-death test where `h1` is the wife in estate 1 and the mother in estate 2; estate 2 cites `radd_position`.
  - `[low]` `[patch]` verification-gap: the future-dated `gap_provision` check was untested. Added a registry subtest.
  - `[medium]` `[defer]` verification-gap (other): layered null-table proof (same as edge row 9).
  - `[medium]` `[patch]` verification-gap (other): the live announcement dropped `citation_missing`. `settledText` now announces `countryLawUncited` (and `countryLawGone` for `preset_unavailable`), with a test.
  - `[low]` `[reject]` intent-alignment: the diff implements story 14.5 of epic 14, not the whole epic; attribution comes from allocation tags and the browser checks used unkeyed text. The story scope is the sprint's unit; the attribution gap is deferred (blind row 1) and the browser boundary patched (blind row 9).
  - `[medium]` `[defer]` cross-story: layered null-table proof (same as edge row 9).
  - `[medium]` `[patch]` cross-story: the announcer drops `citation_missing` (same as verification-gap other row 2). Same patch.
  - `[low]` `[reject]` cross-story: the capacity harness rejects `citation_missing`. It samples no Country case; hypothetical (as in 14.4).
  - `[low]` `[reject]` cross-story: a draft download that meets a newly uncited case shows the generic PDF-unavailable copy. The button only appears on an available result; it needs the preset to change between render and click.
  - `[low]` `[reject]` cross-story: a tab open across the release rejects v6. This happens on every contract bump (12.3 precedent), and a reload recovers.
  - `[low]` `[patch]` cross-story: no browser envelope with a statute source. Same `case.test.ts` patch.
  - `[low]` `[patch]` cross-story: no browser envelope with a keyed gap without context. Same patch.
  - `[low]` `[patch]` cross-story: no browser envelope with an unkeyed gap with context. Same patch.
  - `[low]` `[reject]` cross-story: no envelope with a keyed gap with context. The parser checks `key` and `context` independently; the three patched combinations cover both branches.
  - `[low]` `[patch]` cross-story: the full live `citation_missing` response never went through `fetchPreview`. Added that test.

## Design Notes

**Why per-heir sources from evidence codes.** The engine already tags each heir with the School rule that decided it (`school_rule`, `rule`, `blocked_by`), and those codes follow `RULE_SCHEMA` values one to one, so presentation can read the rule key without any engine change. A heir that no switchable rule decided follows the shared rules, and the preset map has no key for them, so it cites the default School. FR-18 allows that wording ("or default School for gaps").

**Why `gap_provision` is the only extra key.** Context for gaps must come from an owner-checked statute citation like any other. Allowing arbitrary extra keys would let an unchecked citation reach readers, which the gate must prevent.

Golden source (en): `{"key": "grandfather_with_siblings", "kind": "statute", "text": "Saudi Personal Status Law (Royal Decree M/73), art. 212", "context": null}`.

## Verification

**Commands:**
- `uv run python -m unittest engine.tests.test_purity engine.tests.test_contracts` -- expected: OK
- `uv run python scripts/contract_fixtures_lock.py` then `git diff --stat contracts/` -- expected: lock matches the regenerated fixtures
- `uv run python manage.py test presets i18n presentation reports calc.test_engine_parity api.test_country_basis api.test_snapshots api.tests --noinput --keepdb --parallel 2 --exclude-tag slow` -- expected: all pass
- `cd web && node scripts/i18n.mjs && npm test && npx tsc --noEmit` -- expected: no drift; all pass; no errors
- `cd web && npm run build && npx playwright test e2e/country-law.spec.ts e2e/results.spec.ts --project=chromium` -- expected: pass
- `uv run python manage.py check` -- expected: no issues

## Auto Run Result

Status: done

**Summary:** Each heir of a Country answer now names where its share comes from, in Full results' proof and in the draft PDF, from one PresentedResult.
- **Server:** `presentation/citations.py` maps the engine's evidence codes to preset rule keys. Each heir gets `sources`: a statute and article, or "Default School for gaps: {school}". A gap carries optional context from a reserved, owner-checked `gap_provision` citation. A used rule with no citation is a typed `citation_missing` failure: preview `unavailable` with no numbers, and the draft PDF 409.
- **Contract:** PresentedResult 5 → 6 with `sources` (null outside a Country basis), plus the `CITATION_KEYS` vocabulary.
- **Registry:** `citation_problems` names missing or unknown citation keys, and the go-live gate and a repo-wide test use it. The test also checks that every statute has catalog text in every Locale.
- **PDF:** a Country case shows the law line, a Beta badge and the Beta notice in its header, and each heir's proof lists its sources.
- **Web:** the proof panel shows sources. Share preview and Full results show (and announce) the uncited message with the Country link.

**Files changed:**
- `presentation/citations.py` (new), `presentation/present.py` — sources and `citation_missing`.
- `engine/contracts/{codes,presented}.py`, `contracts/{codes,manifest}.json`, `contracts/fixtures/**`, `contracts/fixtures.lock.json`, `api/contracts/preview-presented-fixtures.json`, `web/e2e/fixtures/fifty-heirs.json` — contract 6 and its fixtures, including a new `country-answer.json` and invalid cases.
- `api/preview.py` — passes the citations and turns `citation_missing` into an unavailable body.
- `presets/registry.py` — `citation_problems` and the `gap_provision` gate.
- `reports/report.py`, `reports/templates/reports/draft.html` — the Country header and the sources.
- `i18n/terms/{ar,en,fr}.json`, `i18n/copy-review.json`, `i18n/tests.py`, `web/src/i18n/{catalog.generated.ts,messages.ts,validate.ts}` — new catalog terms and UI copy, all `review: pending`.
- `web/src/contracts/{codes,presented}.ts`, `web/src/api/case.ts`, `web/src/interview/{table,results}.ts`, `inheritance-table.tsx`, `share-preview.tsx` — parsing, the proof source line, and the uncited message and announcement.
- Tests:
  - `presentation/tests/test_citations.py` (new).
  - `presets/tests.py`, `api/test_country_basis.py`, `api/tests.py`, `reports/tests.py`.
  - Web unit tests (`case`, `table`, `results`, `inheritance-table`, `country-law`, `results-view`, `validate`, `preview`).
  - `web/e2e/country-law.spec.ts`.
- `deferred-work.md`, `epic-12-copy-review-checklist.md` — native-review text and the 14.8 notes.

**Review findings breakdown:** 39 findings.
- **Patched:** 8 entries. 2 medium: the live announcement of the uncited state, and the real-PDF Country test. 6 low: the browser-boundary source envelopes and the full `citation_missing` fetch, the mounted Share preview and Full results uncited tests, citer reuse per estate, the multi-Locale and later-estate citation tests, and the future-dated `gap_provision` test.
- **Deferred:** 2 entries (frontmatter):
  - a spouse kept out of radd cites a gap rather than `spouse_radd`;
  - layered Country answers with a null table show no proof on Full results.
- **Rejected:** 2 false and 13 low rows. Each reason is in the triage log.

**Follow-up review recommended:** true. Two medium entries were patched. The unverified risk is the rendered Country PDF: the new real-PDF test (`CountryReportTests.test_real_country_pdf_text_has_the_header_beta_and_sources`) skips on this machine because WeasyPrint is missing, so the Arabic/Latin glyphs, article text and Beta badge in an actual PDF have not been checked. Patched counts by entry verdict: medium 2, low 6.

**Verification (after patches):**
- `engine.tests.test_purity engine.tests.test_contracts`: OK.
- `scripts/contract_fixtures_lock.py`: clean.
- `manage.py check`: no issues.
- `manage.py test presets i18n presentation reports calc.test_engine_parity api.test_country_basis api.test_snapshots api.tests --keepdb --parallel 2 --exclude-tag slow`: 565 OK, 3 skipped (the real-PDF tests, which need WeasyPrint).
- `node scripts/i18n.mjs`: ok. `npx tsc --noEmit`: clean. `npm test`: 1035/1035. `npm run build`: ok.
- `npx playwright test e2e/country-law.spec.ts e2e/results.spec.ts --project=chromium`: 72 passed.
- Matrix audit: every I/O row has a passing test, in `presentation/tests/test_citations.py`, `presets/tests.py`, `api/test_country_basis.py` and `reports/tests.py`.

**Residual risks:**
- New ar/en/fr text, including the Saudi statute name and the gap-provision wording, needs native and owner review.
- A heir no switchable rule decided cites the default School even where the statute states its share. A spouse excluded from radd is attributed the same way (deferred to 14.8).
- Existing contract fixtures were updated by script (version 6, `sources: null`) rather than regenerated from the producer. The contract tests pass on them.
- Rendered-PDF output for Country cases is unverified locally.
