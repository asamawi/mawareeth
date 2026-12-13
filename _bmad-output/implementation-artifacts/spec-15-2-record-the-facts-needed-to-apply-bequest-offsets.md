---
title: 'Record the facts needed to apply bequest offsets'
type: 'feature'
created: '2026-12-11'
status: 'done'
baseline_revision: '03b49cdee56ce296c24022495f605d0113ca67d1'
review_loop_iteration: 0
followup_review_recommended: true
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-15-context.md'
  - '{project-root}/_bmad-output/implementation-artifacts/spec-15-1-calculate-a-shared-preset-driven-obligatory-bequest-before-inheritance.md'
warnings: [oversized]
deferred:
  - summary: >-
      Offsets with odd cents can make the bequest step produce reduced fractions above the contract's safe-integer bound, so the served preview, shared link, received view and PDF fail to parse.
    evidence: |-
      The review reproduced it in read-only mode: estate SAR 900000.01, gift 0.01 and voluntary bequests of 400000.01 and 200000.02 gave a beneficiary 16200001889999971/72900009720000099, and parsePresentedResult / the Python PresentedResult parser rejected it (engine/contracts/values.py:67-71, web/src/contracts/values.ts:52-56). The arithmetic is the 15.1 engine's (offsets as fractions of estate.amount_minor). It cannot be reached in production: no eligible preset is bequest-enabled (only the unchecked testing fixture zy). It must be settled before Egypt or Morocco goes live (Stories 15.3/15.4/15.5), by rounding offsets to a declared base, bounding the denominators, or refusing with reviewed text.
    location: >-
      engine/bequest.py:319
    severity: high
---

<intent-contract>

## Intent

**Problem:** The engine from 15.1 reads `Family.gifts`/`Family.bequests`, but nothing lets a family record them. A missing entry silently counts as zero, the session and snapshots cannot hold offsets, and the estate hint tells families to deduct bequests that a bequest law deducts itself.

**Approach:** Under `bequest_offsets = credit_and_top_up`, the engine asks one gift fact for each kept branch root and each eligible beneficiary, and one voluntary-bequest fact for each beneficiary. An entry with amount 0 means confirmed none. No entry means unknown, which gives `facts_required`. The Case stores offsets through a new revision-checked `set_offset` command. Snapshots carry the offsets losslessly. The Country facts panel of the Interview and Full results asks for them, with copy about the estate amount. The died-before status control is relabelled to cover death at the same time.

## Boundaries & Constraints

**Always:**
- **Engine** (stays pure and stdlib-only; it names no country):
  - Add `OffsetFact(kind, person)` to `engine/bequest.py`. `kind` is `gift` or `bequest`.
  - `offset_facts(family, rule_set)` returns the asked facts in a fixed order: branches sorted by root id; for each branch, the root's gift first, then for each leaf, sorted by id, its gift and then its bequest.
  - It returns `()` when the rule set has no bequest rules, when `bequest_offsets` is `none`, when no branch is kept, or when the Family is refused (wrap `Refused` and return `()`).
  - It reuses the same branch and eligibility code as `apply`. Factor that code out; do not duplicate it.
- In `apply`, under `credit_and_top_up`, an asked fact with no matching entry in `family.gifts`/`family.bequests` raises `Refused('facts_required')`. This check comes after the existing `invalid_family` checks. An entry of 0 answers its fact. The existing rules still apply: a nonzero amount with no estate amount gives `facts_required`; all amounts 0 with no estate gives exact fractions.
- Add `engine.queries.offset_questions(family, rule_set)`, which returns every asked fact, and `required_offsets(...)`, which returns the asked facts with no entry. Export both the way `fact_questions`/`required_facts` are exported. The existing `required_facts` and `FACT_QUESTIONS` stay unchanged.
- **Session:**
  - `case['offsets']` is a list of `{kind, person, amount}`, at most one per `(kind, person)`, sorted by person and then kind (`gift` before `bequest`).
  - `amount` is a canonical decimal string in SAR, parsed exactly like the estate (`clean_estate`'s rules): `"0"` means none. An absent entry means unknown.
  - `_save` drops entries whose person is no longer in the case: not a first-estate heir row id and not a `died_before` id. It keeps entries that are no longer asked, so changing the Basis back restores them.
- **Command:**
  - `PATCH /api/case` with body `{offset: {kind, person, amount}, case_id, expected_revision}` runs `respond_to_command(..., 'set_offset', ...)`. `amount: null` clears the entry.
  - Field errors (HTTP 400 `errors`, nothing written):
    - `kind` is not `gift`/`bequest`: `kind: invalid`.
    - No Country pin, or `(kind, person)` is not among the facts the pinned, resolved rule set currently asks: `person: invalid`.
    - The amount is malformed or negative: `amount: invalid`. More than 2 decimals: `amount: decimals`. Too many digits: `amount: too_large`.
  - A stale revision gives the existing 409 with the live case. Success bumps the revision by exactly one.
  - Sending `offset` together with `answer`, `basis` or `madhab` is a 400.
- **Calculation input:**
  - `family_from_session` takes the stored offsets only when the caller asks for them.
  - The Country preview, Full results and PDF paths pass only the stored offsets whose `(kind, person)` the pinned rule set asks.
  - School and compare calculations never receive offsets, so they never refuse `invalid_family` because of stored offsets.
- **Preview:** a pinned Country body carries `country_offsets: {items: [{kind, person, amount}], estate_required}` beside `country_facts`, only when the asked list is not empty.
  - `amount` is the stored string or null.
  - `estate_required` is true when some asked stored amount is nonzero and the deceased's estate is empty.
  - The web parser (`web/src/api/case.ts`) is strict, like `parseCountryFacts`.
- **Snapshots:**
  - `encode_v2` writes the stored offsets as `family.gifts`/`family.bequests`, in SAR minor units.
  - `decode` maps them back instead of refusing `unsupported_content`, and the lossless round trip still holds.
  - Duplicate entries, or an entry for a person not in the case, are `unsupported_content`.
  - `reader_content()` adds the feature `offsets`. `writer_content()` emits it only when the writer is version 2 and extended.
  - `ensure_writable` treats offsets like answers: version 1 always refuses them; a `persist` save refuses them unless extended.
  - `export_snapshot`/`read_snapshot` keep `offsets`, so save, reopen, restore and the undo backup round-trip them.
- **UI:**
  - `CountryFacts` gains an offsets section after the questions, with one group per person, headed with their name or the `labels` fallback.
  - Each fact is a `fieldset`/`legend` with two radios: "None" and "An amount". "None" stores `"0"`.
  - "An amount" reveals a labelled text input (`inputMode="decimal"`) and a Save button. Neither radio is checked while the fact is unknown.
  - A field error is shown in text tied to the input by `aria-describedby`, with `aria-invalid`. The typed text stays in place, and the radios still show the server's state.
  - Targets are at least 44px (`min-h-11`), with visible focus, as the existing radios.
  - A note explains the estate amount: enter what is left after debts and funeral costs, without deducting the Obligatory bequest or the voluntary bequests listed here, because the calculation sets them aside itself.
  - When `estate_required` is set, a status line asks the family to add the estate amount in the deceased's details.
  - Mount the section wherever `CountryFacts` is mounted today, for owners only.
- **Copy:**
  - Add new keys in ar/en/fr in `web/src/i18n/messages.ts`.
  - Change `statusDiedBefore` in ar/en/fr to say before or at the same time as the deceased. Its wording is pending owner confirmation.
  - `npm run i18n` must pass. Affected review groups go to `pending` with no owner or native approval invented.
  - Record every new or changed string in `deferred-work.md` for native and owner review.

**Never:**
- Edit `presets/sa`, `presets/lb`, `presets/testing/zz`, `contracts/fixtures/` or `api/contracts/`.
- Change the Family, Result or PresentedResult contract shapes, `FACT_QUESTIONS`, refusal reasons, or the person status vocabulary.
- Change any School, compare, Saudi or Lebanon answer.
- Add an Interview step, a relationship list or a tree editor.
- Present bequest rows (Story 15.3).
- Add Egypt or Morocco presets.
- Trust browser state as the authority.
- Fake an owner or native review.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Unknown offsets | credit_and_top_up; predeceased son S with grandson G and granddaughter H; no entries | `required_offsets` = gift S, gift G, bequest G, gift H, bequest H; calculate → facts_required | no shares |
| Confirmed none, no estate | all five entries with 0; estate null | exact fractions as in the 15.1 cap/split row (G 2/9, H 1/9) | — |
| Nonzero gift, no estate | gift G = 100, the rest 0; estate null | facts_required; preview `estate_required: true` | — |
| offsets = none | same family under offsets none | no facts asked; the bequest is calculated | stored offsets are not passed |
| Store an offset | `set_offset {gift, G, "1,250.5"}` | stored `"1250.5"`; revision +1 | — |
| Bad amount | `"-5"` / `"1.234"` / 16 digits | 400 `amount: invalid` / `decimals` / `too_large` | nothing written |
| Not asked / no pin | a person outside the asked list, or School basis | 400 `person: invalid` | nothing written |
| Stale revision | an old expected_revision | 409 with the live case | nothing written |
| School after offsets | Country with offsets, then a switch to School | School preview unchanged; offsets kept in the session | no invalid_family |
| Save/reopen | case with offsets, saved and reopened | identical offsets and revision behaviour | — |

</intent-contract>

## Code Map

- `engine/bequest.py`: `_roots:60`, `possible_beneficiaries:66`, `apply:154`. Branch growth with `forbid`/`grow` is at `:169-205`. The offsets block is `:213-236`: `nonzero`, then the `offsets == 'none'` refusal, the recipient checks, `facts_required` for a missing estate, and `_amounts:144`. Extract the branch and leaf discovery (it needs the ordinary first-estate solve for `excluded_if_heir`) so `offset_facts` can share it.
- `engine/queries.py:205-214`: `fact_questions`/`required_facts`, with `_rules` guarding the arguments. Add the two offset queries beside them. Check `engine/__init__.py` for the exports.
- `engine/tests/test_bequest.py` (from 15.1, 48 tests): fixtures under `credit_and_top_up` that rely on a missing entry being zero must now give all entries, 0 included, or assert `facts_required`.
- `calc/adapters.py:19` `family_from_session`: today `'gifts': [], 'bequests': []` at `:55`, and the estate goes through `minor_units(str(estate), 'SAR')`. Add an opt-in for offsets: a parameter giving the `(kind, person)` set to include, or all of them.
- `api/anonymous_case.py`:
  - `clean_estate:104` is the amount parser to reuse or share.
  - `_clean_answers:533` is the pattern for `_clean_offsets`.
  - `read_snapshot` is near `:500-520`; answers are read at `:510`.
  - `_save:584`: answer cleaning at `:602`, the empty-key pop list at `:603`, and `ensure_writable` is called there.
  - `set_answer:659` is the model for `set_offset`.
  - `export_snapshot` is near `:1388` (`answers` are exported there).
  - The identity replacement for answers at `:1094-1097` is the model for remapping offsets' `person` when a row is promoted.
- `api/views.py:124-163`: `patch` dispatch (`answer`/`basis`/`madhab`) and `_set_answer`. Add an `offset` branch and `_set_offset`. The asked-list check needs the resolved pin; reuse `_resolved` in `api/preview.py:286`. `respond_to_command` turns `FieldErrors` into a 400 with `errors`. Check whether command names are listed anywhere, such as an allow-list or metrics in `api/case_commands.py`.
- `api/preview.py:299-307` `country_facts` and the place `served['country_facts']` is set (`:280-282`): add `country_offsets` the same way. Every Country calculation path (preview, Full results, draft PDF, `reports/`) builds the Family through `family_from_session`; pass the asked offsets on each.
- `api/snapshots.py`:
  - `ensure_writable:79`, `writer_content:105`, `reader_content:114`, `encode_v2:136`.
  - In `decode:150`, gifts and bequests are refused at `:188`; build the session value at `:211-224`.
  - `mawareeth/release_gates.py:75-81` and `mawareeth/ops_views.py:103-108` read the feature tuples; check their tests for exact tuples.
- `web/src/api/case.ts`:
  - `CountryFact`/`Preview` types: `:1198-1201`.
  - `parseCountryFacts`: `:1357`, merged into the preview at `:1352`.
  - `setAnswer:826` is the model for `setOffset`. Return `{kind:'invalid', errors}` so the UI can show the field code.
  - The Case parse has to accept `offsets` if the case body exposes it.
- `web/src/app/[locale]/interview/country-facts.tsx`: the panel. Mounted in `share-preview.tsx:434` (props at `:308-329`, `:685-700`, `:897`, `:918-947`), in `start-case.tsx:110,879` (the `perform("choose", {answer})` flow), and in `results/results-view.tsx:243-251`.
- `web/src/i18n/messages.ts`:
  - The type for `countryFacts` is near `:286`. The `countryFacts` blocks are at ar `:707`, en `:1121` and fr `:1537`.
  - `estateHint` (ar `:474`, en `:887`, fr `:1301`) stays.
  - `statusDiedBefore` (en at about `:938`, and the same key in ar/fr) changes.
  - `i18n/copy-review.json` holds the review groups. `npm run i18n` validates them; `npm run i18n:write` regenerates.
- Tests:
  - `api/test_country_basis.py` uses `zz@2026-01-01` with `override_settings(PRESETS_ALLOW_UNCHECKED=True)`. Add a bequest-enabled fixture `presets/testing/zy/2026-01-01.toml`: zz's rules plus the bequest keys `two_pass`, `sons_and_daughters`, son depth `unlimited`, daughter depth 1, `own_descendants`, excluded_if_heir true, `one_third`, `male_double`, `credit_and_top_up`, `obligatory_first`, with cited keys as the gate requires. Then fix any test that assumes zz is the only testing preset.
  - `api/test_snapshots.py:205-212` expects gifts and bequests to be `unsupported_content`; update that.
  - Web: `country-facts.test.tsx`, `case.test.ts`, `results-view.test.tsx`.
  - E2E: `web/e2e/country-law.spec.ts` mocks API routes (`PIN` at `:16`).

## Tasks & Acceptance

**Execution:**
- `engine/bequest.py`, `engine/queries.py`, `engine/__init__.py` -- `OffsetFact`, `offset_facts`, the unknown-gives-facts_required rule, and the `offset_questions`/`required_offsets` queries -- no silent defaults.
- `engine/tests/test_bequest.py` -- update the fixtures and add the matrix rows on unknown, none, the missing estate, offsets none, the fact order, and a refused family returning `()` -- engine evidence.
- `presets/testing/zy/2026-01-01.toml` -- the bequest-enabled unchecked fixture -- API tests.
- `calc/adapters.py`, `api/preview.py` (and every Country calculation caller, including PDF) -- opt-in offsets filtered to the asked facts, plus the `country_offsets` body -- School results stay unaffected.
- `api/anonymous_case.py`, `api/views.py` -- session `offsets`, cleaning, `set_offset`, the PATCH branch, and export/read/identity remap -- the command service.
- `api/snapshots.py` (and the release-gate and ops tests that pin feature tuples) -- the lossless v2 mapping and the `offsets` feature gate -- save, reopen and restore.
- `api/test_country_basis.py` (or a new `api/test_offsets.py`), `api/test_snapshots.py` -- the command, validation, conflict, preview, School isolation and round-trip tests.
- `web/src/api/case.ts` (+ `case.test.ts`) -- types, strict `country_offsets` parser, `setOffset` -- client contract.
- `web/src/app/[locale]/interview/country-facts.tsx` (+ test), `share-preview.tsx`, `start-case.tsx`, `results/results-view.tsx` (+ test) -- the offsets controls, estate note and estate-required line, error association, and wiring -- the existing answer surface.
- `web/src/i18n/messages.ts`, `i18n/copy-review.json`, any generated catalog -- new keys and the relabelled `statusDiedBefore` in ar/en/fr, with pending review -- copy.
- `web/e2e/country-law.spec.ts` -- a mocked pinned preview with `country_offsets`: keyboard entry of an amount, a 400 `decimals` error tied to the input, and "None" storing `"0"` -- an accessible surface.
- `_bmad-output/implementation-artifacts/deferred-work.md` -- the new and changed strings for native/owner review; the open valuation base and voluntary-bequest accounting [TO CONFIRM]; and the simultaneous-death wording for owner confirmation -- handoff.

**Acceptance Criteria:**
- Given the `zy` fixture pinned and a family with a predeceased son and two grandchildren, when the preview is read with no offsets, then the body is a `facts_required` refusal and `country_offsets.items` lists the five facts with `amount: null`. After `set_offset` stores `"0"` for each one, the preview shows completed shares with no estate amount.
- Given a stored nonzero gift and no estate, when the preview is read, then it refuses `facts_required` with `estate_required: true`. After the estate is set, the shares complete.
- Given offsets stored under `zy`, when the basis changes to a School or to compare, then that preview equals the preview of the same case with no offsets. Changing back to `zy` restores them.
- Given a saved case with offsets, when it is reopened or restored, then `offsets` are equal and the encoded v2 snapshot holds them as gifts and bequests in minor units.
- Given any invalid or stale `set_offset`, when it is sent, then the stored case and revision are unchanged.
- Given the Interview in ar (RTL), en and fr, when offsets are entered by keyboard, then every control has a label and a visible focus ring, is at least 44px, and shows its error through `aria-describedby`.

## Spec Change Log

## Review Triage Log

### 2026-12-12 — Review pass
- Reviewers: one combined read-only codex call (tier deep, 168 kB diff) covering blind-hunter, edge-case-hunter, verification-gap, intent-alignment and cross-story-contract. Patches went to the step-03 sonnet implementer because they touch more than 3 files.
- verdicts: 48 findings — high 6, medium 16, low 23, false 3, maybe-false 0
- findings:
  - `[medium]` `[patch]` blind: the estate field's hint says to deduct bequests while the offsets note says not to — fixed: the deceased form shows the existing `estateNote` under the hint (and in `aria-describedby`) when the pinned law asks offsets; new deceased-form.test.tsx.
  - `[low]` `[reject]` blind: a recorded offset cannot be set back to unknown from the UI — the command supports `amount: null`; adding a clear control is new UI for a rare case.
  - `[low]` `[reject]` blind: the typed draft stays after a successful save — the field then holds an equivalent value (e.g. "1,250.50" for "1250.5"); saving again is harmless.
  - `[low]` `[patch]` blind: person/kind/offset errors shown as "Enter a number" — fixed: only `errors.amount` keeps its code; other field errors use the generic text (flow.ts, results-view.tsx; tests added).
  - `[medium]` `[patch]` blind: focus lost after a successful offset save in Full results — fixed: the reload carries (kind, person) and refocuses that fact's control; asserted in results-view.test.tsx.
  - `[low]` `[reject]` blind: a 409 on Full results reloads silently — the same `write` path already handles Country answers this way; the reload shows the live state.
  - `[low]` `[patch]` blind: the browser accepts non-canonical amounts such as "0.00" — fixed: both parsers accept only the server's canonical form (at most 13 whole digits); parser tests added.
  - `[medium]` `[patch]` blind: API tests never check that a positive offset changes shares — fixed: `PositiveOffsetTests` asserts G 2/9 → 1/9 (20000 → 10000 minor) after a gift of 100 via PATCH then preview, with H unchanged.
  - `[medium]` `[patch]` blind: the e2e mock keeps revision 1 after a save — fixed: the mock's revisions advance and a stale one gets 409; the sent revisions are asserted [1, 1, 2].
  - `[low]` `[reject]` blind: no e2e for French interaction, dark mode or 320px reflow — the controls reuse the reviewed radio and field classes; keyboard entry and errors are covered in en and ar.
  - `[high]` `[defer]` edge: odd-cent offsets give fractions above the safe-integer bound — the 15.1 engine's arithmetic, not reachable in production (no eligible bequest preset); deferred (high) to be settled before 15.4/15.5.
  - `[false]` `[reject]` edge: French "12,345" is called invalid rather than decimals — the estate's rule reads a comma with three digits as a thousands separator, and the spec requires offsets to follow it.
  - `[low]` `[patch]` edge: "0.00" and over-long amounts accepted by the client — fixed with the canonical-form row above.
  - `[low]` `[reject]` edge: `country_offsets` accepted on an unpinned preview — the server never sends it there; rejecting it adds a cross-field check for no observed input.
  - `[low]` `[reject]` edge: no way back to unknown — as above.
  - `[low]` `[reject]` edge: draft persists after save — as above.
  - `[low]` `[patch]` edge: the refused field is misreported — fixed as above.
  - `[low]` `[reject]` edge: a lost revision race reloads without a notice — as above (existing answer behaviour).
  - `[medium]` `[patch]` edge: focus lost after save — fixed as above.
  - `[medium]` `[patch]` edge claim: a family refused by an answered fact (pregnancy) is still asked five offsets — fixed: `offset_facts` returns () when `facts_refusal` gives any reason other than facts_required; engine test added.
  - `[medium]` `[patch]` edge claim: the rollback positive-control test still advertises the old feature list — confirmed failing locally; fixed: the positive case lists `offsets`, the relationship-only case uses all three features, and a new case misses only `offsets`.
  - `[false]` `[reject]` edge claim: the offsets copy has no review record — the new keys live under `messages:interview.countryFacts` (i18n/copy-review.json:428), whose review stays pending, and `npm run i18n` passes.
  - `[medium]` `[patch]` verification-gap: no served-boundary check that an offset changes shares — fixed with `PositiveOffsetTests` above.
  - `[medium]` `[patch]` verification-gap: the browser test reuses the pre-save revision — fixed as above.
  - `[medium]` `[patch]` verification-gap: no mounted Interview offset submission — fixed in flow.test.ts: the refusal's field code, the generic and plain-failure fallbacks, and a retry at the current revision that clears the fault.
  - `[medium]` `[patch]` verification-gap: no focus assertion after a successful offset save — fixed with the focus patch.
  - `[medium]` `[patch]` verification-gap: the rollback positive control describes the old writer — fixed as above.
  - `[high]` `[defer]` verification-gap other: the unsafe-fraction reproduction — deferred with the edge row.
  - `[medium]` `[patch]` verification-gap other: the panel and the deceased form give opposite estate instructions — fixed with the estate-note patch.
  - `[medium]` `[patch]` intent: the estate guidance lives in the facts panel rather than at the estate field, and the interactive test ran on Full results only — fixed: the note now also shows at the estate field; the Interview path is tested in flow.test.ts.
  - `[high]` `[defer]` cross-story: the owner preview parser rejects the unsafe-fraction result — deferred with the edge row.
  - `[high]` `[defer]` cross-story: the shared link fails on the same result — deferred with the edge row.
  - `[high]` `[defer]` cross-story: the received view fails on the same result — deferred with the edge row.
  - `[false]` `[reject]` cross-story: the capacity harness would raise SetupError — its workloads are School and compare previews only, which never carry offsets.
  - `[low]` `[reject]` cross-story: Full results treats `replaced` as success — as above (existing answer behaviour).
  - `[low]` `[patch]` cross-story: the Interview shows a person error as amount copy — fixed as above.
  - `[medium]` `[patch]` cross-story: the release-test fixture advertises the old list — fixed as above.
  - `[low]` `[reject]` cross-story gap: no exact server-shaped all-zero `available` envelope through `fetchPreview` — `country_offsets` is merged by the generic served-preview parser that case.test.ts covers, and the server side is tested.
  - `[high]` `[defer]` cross-story gap: positive-offset `available` never reaches the browser — its observable failure is the unsafe-fraction defer.
  - `[low]` `[reject]` cross-story gap: the joint facts_required envelope (country_update + country_facts + country_offsets) is untested — each field has its own strict parser test, and the parser merges them independently.
  - `[medium]` `[patch]` cross-story gap: offsets asked beside another presented refusal (pregnancy) — fixed with the `offset_facts` refusal patch.
  - `[low]` `[reject]` cross-story gap: `citation_missing` with offsets is untested — the null-presented path is tested with `country_facts`, and offsets are merged the same way.
  - `[low]` `[reject]` cross-story gap: shared/received `available` with offsets is untested — both delegate to `parseServedPreview` and `parseCase`, which are tested.
  - `[low]` `[reject]` cross-story gap: shared/received `unavailable` with offsets is untested — as above.
  - `[low]` `[reject]` cross-story gap: other statuses after offsets were stored — the server omits offsets for them, and `test_offsets_do_not_change_a_school_preview_and_come_back_with_the_pin` covers the round trip.
  - `[low]` `[reject]` cross-story gap: browser PATCH 200/409 and restore fixtures carry no offsets — the snapshot is opaque to the browser, and the server tests cover the stored round trip.
  - `[low]` `[reject]` cross-story gap: no populated v2 release fixture — the spec forbids editing `contracts/fixtures/`, and `api/test_offsets.py` exercises a populated snapshot through decode and restore.
  - `[low]` `[reject]` cross-story gap: the deploy shell test forwards the old feature list — the shell forwards any list verbatim; the gate decision is tested in Python.

## Design Notes

"None" and "unknown" use the existing Family contract: an `Amount` of 0 is a confirmed none, which 15.1 already treats as needing no estate amount, and an absent entry is unknown. This needs no new contract field, and it ends the silent zero the story forbids.

Before and with death keep the single `died_before_or_with` status, because the epic context says either timing can qualify. The status control's label now names both. Its exact wording waits for owner confirmation.

Offsets reach the engine only through the asked list. A School refuses any gift with `invalid_family`, and an offset for someone who is no longer a beneficiary would refuse the same way. Filtering keeps the family's other answers working while the stored entries survive edits.

## Verification

**Commands:**
- `uv run python manage.py test engine presets api.test_country_basis api.test_snapshots api.test_case_commands api.test_contract_codes calc.test_engine_parity presentation mawareeth --noinput --parallel 2 --exclude-tag slow` -- expected: all pass. Add `api.test_offsets` if it is created.
- `cd web && npm run i18n && npx tsc --noEmit -p . && npm test` -- expected: the catalog is valid, there are no type errors, and all web unit tests pass.
- `cd web && npm run build && npm run test:e2e -- country-law.spec.ts interview.spec.ts accessibility.spec.ts --project=chromium` -- expected: pass.

## Auto Run Result

Status: done

**Summary:** Under `bequest_offsets = credit_and_top_up`, the engine now asks one lifetime-gift fact for each kept branch root and each eligible beneficiary, and one voluntary-bequest fact for each beneficiary. A stored 0 means "none"; a missing entry is "unknown" and gives `facts_required`, so nothing defaults to zero silently. The Case stores the answers through a revision-checked `set_offset` command. They pass losslessly through snapshot v2 (as `gifts`/`bequests`, behind the new `offsets` writer feature) and reach only the Country calculation that asks them. The Country facts panel in the Interview and Full results asks for them, with a note on the estate amount that also appears at the estate field, and the died-before status now names death at the same time.

**Files changed:**
- `engine/bequest.py`, `engine/queries.py`, `engine/__init__.py`: shared branch discovery, `OffsetFact`, `offset_facts`, unknown → facts_required, and the `offset_questions`/`required_offsets` queries.
- `presets/testing/zy/2026-01-01.toml` (new): the unchecked bequest-enabled test preset.
- `calc/adapters.py`, `api/preview.py`: offsets passed only when asked; the `country_offsets` preview field.
- `api/anonymous_case.py`, `api/views.py`: session `offsets`, cleaning, `set_offset`, the PATCH branch, export/read, and identity remapping.
- `api/snapshots.py`, `api/capacity.py`, `deploy/README.md`: the lossless v2 mapping and the `offsets` feature gate.
- `web/src/api/case.ts`, `web/src/interview/flow.ts`, `web/src/interview/results.ts`: the strict parsers, `setOffset`, the flow's offset choice and fault.
- `web/src/app/[locale]/interview/country-facts.tsx`, `share-preview.tsx`, `start-case.tsx`, `deceased-form.tsx`, `results/results-view.tsx`: the offsets controls, estate note and estate-required line, field errors, focus, and wiring.
- `web/src/i18n/messages.ts`, `i18n/copy-review.json`, `epic-12-copy-review-checklist.md`: new ar/en/fr copy and the relabelled `statusDiedBefore`, all pending review.
- Tests: `engine/tests/test_bequest.py`, `api/test_offsets.py` (new), `api/test_snapshots.py`, `api/test_country_basis.py`, `api/test_release_restore_checks.py`, `presets/tests.py`, `mawareeth/tests.py`, `web/src/api/case.test.ts`, `country-facts.test.tsx`, `deceased-form.test.tsx` (new), `results-view.test.tsx`, `flow.test.ts`, `web/e2e/country-law.spec.ts`.
- `deferred-work.md`: the copy for native/owner review, the open legal points, and the implementation choices.

**Review:** 48 findings. 9 entries patched (7 medium, 2 low). 1 entry deferred (high: unsafe-integer fractions from odd-cent offsets; see frontmatter). 3 false and 21 low findings rejected, each with its reason in the triage log.

**Follow-up review:** recommended. 7 medium entries were patched. Unverified risk: the estate note at the deceased form depends on a callback (`onOffsetsAsked`) from the preview controller, which is mounted only on the heirs screen. It can be stale if the Basis changes while the deceased form is open, and only a component test covers it.

**Verification:**
- `manage.py test engine presets api.test_country_basis api.test_snapshots api.test_case_commands api.test_contract_codes api.test_offsets api.test_release_restore_checks calc.test_engine_parity presentation mawareeth i18n reports --parallel 2 --exclude-tag slow`: 760 tests OK, 4 skipped.
- `npm run i18n`: exit 0. `npx tsc --noEmit`: clean. `npm test`: 1079 pass.
- `npm run build`, then `npm run test:e2e -- country-law.spec.ts interview.spec.ts accessibility.spec.ts --project=chromium`: 286 passed.
- Matrix audit: every row has a covering test in `api/test_offsets.py` or `OffsetFactTests`, and all of them ran and passed.

**Residual risks:**
- All new ar/fr copy and the `statusDiedBefore` wording (before or at the same time) need native and owner review. The valuation base and voluntary-bequest accounting are still [TO CONFIRM].
- Deferred (high): fractions above the safe-integer bound with odd-cent offsets. This must be settled before a bequest preset goes live.
- Implementation choices to confirm (in deferred-work.md): the 13-digit offset limit, "1,250.5" accepted for offsets only, the `zy` fixture's borrowed citation, and the writer-1 gating like answers.
