---
title: 'Story 16.1: Choose and retain the estate currency'
type: 'feature'
created: '2026-12-13'
status: 'done'
baseline_revision: '05cff4b974060cec2d6209b6398dc96b17b3a9cd'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-16-context.md'
  - '{project-root}/deploy/README.md'
warnings: ['oversized']
deferred:
  - summary: >-
      A Case pinned to a Country version that later becomes unavailable falls back to the Locale default currency, so a 3-decimal estate stored under that preset's currency (JOD) may no longer convert.
    evidence: |-
      maybe-false (if true: medium, unverified). calc/adapters.py pinned_preset returns None on ContractError, so session_currency falls back to the Locale's 2-digit default. Settle it with a test that pins a JOD preset, stores estate 1.234, withdraws the version from the registry, and opens preview, the case payload and the draft PDF. Today no live preset uses a 3-digit currency.
    location: >-
      calc/adapters.py pinned_preset / session_currency
    severity: medium (unverified)
  - summary: >-
      The e2e test "the obstruction follows the bar plus the floating toast, and the bar alone when the toast flows" (web/e2e/interview.spec.ts:2260) fails intermittently: the undo toast is still present after the 10.5 s fake-clock fast-forward while the pending preview times out.
    evidence: |-
      Pre-existing flakiness, not caused by this story. It passed in the two earlier full runs of this story. It then failed in the third full run and in 3 of 3 single repeats. It also failed 3 of 3 repeats on a build with the only interview-page change of the last patch set (share-preview.tsx) reverted. The page snapshot shows "Son 2 added. The preview could not be loaded." That points to a race between the toast's 10 s timer and the preview timeout under page.clock.
    location: >-
      web/e2e/interview.spec.ts:2260
    severity: low
  - summary: >-
      Before any Country law is registered, fix how gifts and bequests behave when the currency changes: an unsaved amount is kept under the new currency, kept questions take the new label early, a hidden offset can block a currency change, a large JOD offset overflows, the standalone school selector shows a general failure, and alerts can be read twice.
    evidence: |-
      Follow-up review 2026-12-23 (item 86). Offsets exist only under a Country law, and every presets checklist has registered = false. The results refusals and the offsets label also need page-level tests with a non-SAR case.
    location: >-
      web/src/app/[locale]/interview/country-facts.tsx, share-preview.tsx, madhab-selector.tsx; api/anonymous_case.py set_offset
    severity: medium
  - summary: >-
      The snapshots release gate re-encodes a v2-only fixture with an implicit currency under the running Locale, so such a fixture would fail.
    evidence: |-
      mawareeth/release_gates.py decodes without frozen=True. No fixture has an implicit currency today.
    location: >-
      mawareeth/release_gates.py:42
    severity: low
  - summary: >-
      The e2e test "too tall at 320x400 with text spacing" (web/e2e/interview.spec.ts:2950) fails intermittently: the forced click on Undo finds the toast button outside the viewport.
    evidence: |-
      Pre-existing. On 2026-12-23 it failed 3 of 40 repeats on a build without this review's change, and 2 of 50 with it. CI has no retries, so it can fail a run at random.
    location: >-
      web/e2e/interview.spec.ts:2965
    severity: low
---

<intent-contract>

## Intent

**Problem:** Every estate is treated as SAR: the working case stores a bare decimal, `calc/adapters.py` hard-codes `Currency('SAR', explicit=True)` with 2 minor digits, and the SavedCase v2 reader refuses any other currency. Users outside Saudi Arabia see their estate split in riyals and cannot pick their own currency.

**Approach:** Add a case-level `currency` input (`{code, explicit}`) with one shared list of 16 codes (`i18n/currencies.json`), an implicit default (pinned Country preset's `default_currency`, else the request Locale's `default_currency`), and a revision-aware way to choose it explicitly through the existing deceased command. Estate and offset amounts use the effective currency's Babel precision everywhere: preview, summary sheet, Full results, shares and the draft PDF. Under the project's "read first, write later" rollout, this release adds the snapshot reader for the new content as feature `estate_currency`, held in `WRITER_HELD_FEATURES`. While it is held, the feature stays dormant and new cases behave exactly as today (SAR explicit, no chooser). A later release removes the hold.

## Boundaries & Constraints

**Always:**
- One shared definition: `i18n/currencies.json` lists the 16 codes, in order SAR, AED, EGP, JOD, MAD, DZD, LBP, USD, EUR, GBP, PKR, INR, TRY, IDR, MYR, CNY. Python loads it, and the server sends options to the browser in the case payload as `[{code, label, minor_digits}]`. The label is Babel's `get_currency_name(code, locale=<registry babel_locale>)` plus the code, and `minor_digits` comes from Babel's `get_currency_precision` (LBP 0, JOD 3, all others 2). The browser keeps no currency list of its own.
- Session representation: a missing `currency` key means a legacy case (SAR, explicit). `currency: None` means implicit. `currency: {'code': X, 'explicit': True}` means chosen. When the feature is active, `start()` writes `currency: None`. When dormant, it writes nothing, so the case is legacy SAR as today.
- Effective currency: explicit → its code. Implicit → the pinned Country preset's `default_currency` (resolved from the exact pinned version through `presets.registry`), else `default_currency` of the locale from `_asked_language(request)`. Legacy → SAR. Compute it in one server helper and use it in every consumer: `family_from_session`, preview, PDF heading, capacity and offsets eligibility.
- Amount validity follows the effective currency's minor digits for both the estate and the offsets. A command that would leave the estate or any stored offset with more decimals than the new effective currency allows raises `FieldErrors` and changes nothing. This covers an explicit currency choice, a Basis or madhab change that re-defaults an implicit currency, and an estate edit. Field codes: `{'estate': 'currency_precision'}` for the estate, `{'currency': 'offsets_precision'}` for offsets. An unknown or non-listed code raises `{'currency': 'invalid_currency'}`.
- Choosing a currency, including the one already shown as the default, sets `explicit: true`. A Locale or Basis change never alters an explicit currency.
- Snapshot v2 stores `family.estate.currency` as the effective `{code, explicit}` at save time, even when no amount is entered. Legacy SAR explicit stays byte-identical, so existing fixtures and the 8.10 backfill do not change. On decode, `explicit: false` becomes session `currency: None`, which re-defaults on reopen. `explicit: true` becomes `{code, explicit: true}`. Offsets amounts decode with the stored currency's precision, not ×100.
- Read-only consumers use the stored currency of the SavedCase snapshot as saved and never re-default it: live share views, received invitations and the PDF of a saved or shared case.
- Feature `estate_currency` goes into `FEATURES`, `WRITER_HELD_FEATURES` and the save check. A save is refused with `unsupported_content` when the feature is absent from `writer_content()` and the case carries non-legacy currency content, meaning anything other than a missing key or SAR explicit. Feature active ⇔ `'estate_currency' in writer_content()[1]`. Tests lift the hold with `override_settings` or by patching `WRITER_HELD_FEATURES`.
- The chooser goes beside the estate field in `deceased-form.tsx`, using the same label/`aria-invalid`/`aria-describedby`/`FieldError` pattern, a native `<select>` with targets of at least 44px and visible focus, and reflow in RTL. It renders only when the case payload says the feature is active.
- No exchange-rate conversion. The entered number is kept as typed.

**Never:**
- No browser `Intl` formatting of amounts, and no second currency list in TypeScript or in messages.
- No silent rounding or rescaling of the estate or offsets on a currency change.
- Do not change existing ar/en/fr message text. New UI strings (chooser label, hint and the two precision errors) go in all three locale trees of `web/src/i18n/messages.ts`, and are listed in `deferred-work.md` for native review.
- Do not remove the writer hold in this story. Do not add a backfill. Do not modify `api/fixtures/snapshots/matrix.json` entries.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Implicit default, School | Feature active, new case, `Accept-Language: fr`, estate 1000 | Case payload has currency `{EUR, explicit:false}`, and the preview shows amounts in € with 2 digits | none |
| Implicit default, Country | Implicit, Lebanon pinned, estate 1000 | Effective LBP with 0 digits | none |
| Re-default refused | Implicit, estate `1000.5`, Basis → Lebanon (LBP) | 400 `{estate: currency_precision}`, Basis unchanged, revision unchanged | field error on estate |
| Explicit choice | PUT deceased `{gender, estate:"12.345", currency:"JOD"}` | `{JOD, explicit:true}`, estate minor 12345, amounts shown with 3 digits | none |
| Explicit = default | Choose USD while the implicit default is USD | `explicit:true`, and a later Locale change keeps USD | none |
| Precision too fine | Estate `12.5`, choose LBP | 400 `{estate: currency_precision}`, nothing changes | field error on estate |
| Offsets too fine | Stored offset `10.25`, choose LBP | 400 `{currency: offsets_precision}`, nothing changes | field error on chooser |
| Unknown code | currency `XXX` or `JPY` | 400 `{currency: invalid_currency}` | field error on chooser |
| Stale or offline | Old `expected_revision` / offline | 409 conflict with the current case, or the existing offline block, with no partial change | existing handling |
| No estate | Implicit or explicit, no amount | No amounts invented, and currency is still persisted on save | none |
| Legacy | Session without a key / v1 or SAR v2 snapshot | SAR explicit, and snapshots round-trip byte-identically | none |
| Dormant (held) | Default build | No chooser, new cases SAR as today, a save carrying non-legacy currency → `unsupported_content` | refused |

</intent-contract>

## Code Map

- `i18n/__init__.py:16` -- loads `locales.json`. Add a `currencies()` loader for the new `i18n/currencies.json` here.
- `presentation/money.py:23-49` -- `currency_precision`, `minor_units` (raises `PresentationError('invalid_amount')` on excess decimals) and `default_currency(locale, preset)`, which expects `.default_currency`. The registry item is a mapping, so bridge it.
- `presentation/present.py:206-221` -- substitutes the viewer locale's default when `explicit=false`. Use the code it is given, since the effective code is already resolved by the caller.
- `calc/adapters.py:19-78` -- `_minor` (×100 SAR) and `family_from_session`, which hard-codes SAR. Take the effective currency and use its precision for the estate and the offsets. Callers: `api/preview.py:207,217,309,325,365,368,405,431,454`, `api/views.py:194`, `api/capacity.py:572`, `api/anonymous_case.py:1010`, `api/snapshots.py:158`, and `calc/adapters.py:195-201` for legacy calculations.
- `api/preview.py:189-190` -- the legacy row formatter hard-codes 2 decimals. `:291-301` resolves the Country preset. `:375,461` call `present(...)`.
- `api/anonymous_case.py:108-175` -- `_clean_amount` caps the fraction at 2 digits and the whole part at 15, with an ambiguity rule. `clean_estate` and `clean_deceased` live here. Allow up to 3 decimals syntactically, then check against the effective currency. Also `:145-157` (offsets amounts, 13 whole digits), `:525 read_snapshot`, `:604-625` (offsets cleaning), `:633 start`, `:658 _save`, `:700-732 set_madhab/set_basis` (add the re-default precision check), `:804 set_deceased` (accept the optional `currency`), `:1496-1502 export_snapshot` (include `currency`), `:1548 load_snapshot`.
- `api/views.py:255-303` -- `CaseWriteView.write` and `respond_to_command`. FieldErrors give 400 `errors`. `DeceasedView.put`, `:332-362`. `_with_snapshot` at `:272` is the case payload: add effective `currency`, `currency_choice` (feature active) and `currency_options`. Basis PATCH is at `:126-224`. `_asked_language` is the request locale. Shares are at `:944-984`.
- `api/case_commands.py:60-110,192` -- the revision-aware command service and the Undo exact-export check. It must round-trip `currency`.
- `api/snapshots.py:9-22,91-137,156-174,227-280` -- FEATURES, FEATURE_FIELDS, the HELD sets, `ensure_writable`, `encode_v2`, `decode`. The SAR-only refusal is at `:227-230`, and offsets ×100 at `:257-261`. Feature presence is value-based, so the generic `FEATURE_FIELDS` truthiness check is not enough: add an explicit currency check in `ensure_writable`.
- `api/management/commands/backfill_saved_cases.py:36-41` and `api/snapshots.py:65-78 lossless_v1` -- legacy path. Must stay SAR explicit and unchanged.
- `mawareeth/release_gates.py:32-67` -- the `snapshots`/`content_gate` check. Holding the new feature keeps it green.
- `engine/contracts/family.py:58-66,207-240` -- Family v1 already carries nullable `{code, explicit}`. No contract change.
- `reports/report.py:87-89,111` -- the PDF estate heading reads the raw decimal. Format it with the effective currency through presentation.
- `web/src/app/[locale]/interview/deceased-form.tsx:43,97-123` -- the estate field pattern. `start-case.tsx:342,723-748` and `heir-list.tsx:35-39` hold the deceased summary.
- `web/src/api/case.ts:607,705,819,1023-1142,1370` -- case parsing, the deceased PUT and writes. `:991-1001,1655-1660` already send `Accept-Language`, so send it on case reads and writes too.
- `web/src/interview/answers.ts:45-57,115,197` -- local decimal validation. Use `minor_digits` from the options. `web/src/interview/flow.ts:869-892,923-924,1376` -- the submit, offline and conflict flow. `web/src/interview/preview.ts:9,179-202` -- the preview key. Include the currency in it.
- `web/src/i18n/messages.ts:77,495,930,1366` -- the locale trees. `web/scripts/i18n.mjs` and `npm run i18n` validate them.
- Test models: `api/test_snapshots.py:118,159,205,504,707-775` (replace the USD-refusal fixture with an unknown-code one), `api/test_saved_case_upgrade.py:56,125,198`, `api/test_case_commands.py:91,587`, `presentation/tests/test_present.py:142,196-207`, `reports/tests.py:279`, `web/src/app/[locale]/interview/deceased-form.test.tsx:28`, `web/src/interview/answers.test.ts`, `web/src/api/case.test.ts:357,448,550`.

## Tasks & Acceptance

**Execution:**
- `i18n/currencies.json`, `i18n/__init__.py` -- add the 16-code list and its loader. A test asserts that every Locale `default_currency` and every preset `default_currency` is in the list.
- `presentation/money.py` -- add the helpers `currency_options(locale)` (code, label, minor_digits) and `effective_currency(case_currency, country_preset, locale)`, keeping exactly one resolver.
- `api/snapshots.py` -- add `estate_currency` to FEATURES and WRITER_HELD_FEATURES with a value-based save check. Add the `currency_active()` predicate. Make encode/decode carry the currency and per-currency offsets precision, and remove the SAR-only refusal in favour of the allowed-list check (unknown → `invalid_snapshot`).
- `api/anonymous_case.py` -- add the session `currency` key to start, read_snapshot, export and load. Add the optional `currency` on `set_deceased` with atomic precision validation of the estate and offsets, and the re-default precision check on `set_madhab` and `set_basis`. Relax `_clean_amount` to 3 decimals syntactically.
- `calc/adapters.py` -- make `family_from_session` take and use the effective currency for the estate and the offsets. Update every caller in the Code Map to pass it.
- `api/views.py`, `api/preview.py`, `api/case_commands.py`, `reports/report.py` -- add the payload fields, request-locale resolution, use of the stored currency in read-only views, and the PDF heading.
- `web/src/api/case.ts`, `web/src/interview/answers.ts`, `web/src/interview/flow.ts`, `web/src/interview/preview.ts`, `web/src/app/[locale]/interview/deceased-form.tsx`, `start-case.tsx`, `heir-list.tsx`, `web/src/i18n/messages.ts` -- parse the payload fields, add the chooser (shown only when `currency_choice`), validate precision locally, include the currency in submit and preview, associate field errors, add the new copy in ar/en/fr, then run `npm run i18n:write`.
- Tests: Django tests for every I/O matrix row with the hold lifted, plus the dormant row with the hold in place. Add web unit tests for the chooser, rendering, error association and precision. `_bmad-output/implementation-artifacts/deferred-work.md` -- add an entry listing the new strings for native review, and the follow-up release step: remove `estate_currency` from `WRITER_HELD_FEATURES` once the reader image is active and recorded in `matrix.json`, with the staged rollout described in deploy/README.
- Start point (iteration 1): apply `_bmad-output/implementation-artifacts/spec-16-1-attempt-1.patch` with `git apply`. It is the reviewed first attempt, and everything in it is kept except what the amendments A1–A8 below change. Then make A1–A8.
- A1 `web/src/app/[locale]/interview/deceased-form.tsx`, `web/src/i18n/messages.ts` -- the shown default must be choosable. While the currency is implicit, the `<select>` gets a first option with value `""` labelled "Automatic: {label of the effective currency}" (new copy in ar/en/fr), and that option is selected. Choosing any listed currency, including the same code as the automatic one, is a change and is sent as `currency`. While the currency is explicit, there is no automatic option.
- A2 `web/src/api/case.ts` (`setBasis`, `setMadhab`), `web/src/interview/flow.ts` and the Basis/School chooser UI that consumes them -- a 400 with an `errors` body (`estate: currency_precision`, `currency: offsets_precision`) becomes a typed invalid result, not `failed`. The visitor sees that field's message in the existing Basis-change failure notice, plus a short line (new copy) saying to correct the estate amount or offsets first. The accepted case stays unchanged.
- A3 `api/views.py` -- remove the global `ApiView.initial` language activation. Instead, activate `_asked_language(request)` only in the case-related views: the case GET/POST/PATCH, `CaseWriteView` and its subclasses, preview, and the draft report. Every other API view keeps its current language precedence. The web preview fetch in the interview and results must pass the page locale, as case reads and writes do, so `basisKey` matches.
- A4 `api/anonymous_case.py`, `api/case_commands.py` -- `_decimals_read` reads 2 decimals when the stored currency value equals LEGACY_CURRENCY. `restore` (Undo) and `load_snapshot` refuse a snapshot whose estate or offsets do not fit its effective currency (`FieldErrors` via `_precision_errors`, nothing written), so no stored case can make `minor_units` or `_minor` raise.
- A5 `api/anonymous_case.py` `set_offset`, `api/contracts/interview.json`, `web/src/i18n/messages.ts` -- an offset with more decimals than the currency allows returns `{'amount': 'currency_precision'}`. Its message, like the estate's `currency_precision`, says the amount has more decimal places than the chosen currency allows. It never says "2 decimal places". Add `currency_precision` to the `amount` error codes.
- A6 `api/views.py` `_currency_fields` -- send `currency_options` only when `currency_choice` is true. A dormant build's case payload grows only by `currency`, `currency_choice` and `estate_text`.
- A7 `reports/report.py` -- the estate heading's currency comes from the preview body's effective currency (`basis.currency`, else SAR for a legacy case), not from the first presented row.
- A8 tests --
  - `web/src/api/case.test.ts`: `parsePreview` or `parseServedPreview` accepts an `available` and a `choose_school` body whose `basis.currency` is `"EUR"`, and rejects a malformed value.
  - `api/test_estate_currency.py`: assert `body['basis']['currency']`, and add a madhab-change re-default refusal.
  - Undo after a currency choice restores the previous currency, and a crafted Undo snapshot finer than its currency is refused.
  - PDF heading text for JOD and LBP in ar and fr.
  - Web tests for A1 (automatic option, then choosing the same code sends it) and A2 (the 400 errors envelope through `setBasis`).
  - Remove the vacuous `hasattr(registry, 'all_versions')` loop from `test_every_locale_and_preset_default_is_offered`.

**Acceptance Criteria:**
- Given an implicit currency USD shown as "Automatic: US Dollar (USD)", when I select "US Dollar (USD)" and save, then the case currency is `{USD, explicit:true}` and a later Locale change keeps USD.
- Given an implicit case with estate 1000.5, when I choose the Lebanon Country law in the browser, then a notice tells me the amount does not fit the new currency and the Basis stays unchanged.
- Given the feature active, when I open the deceased form, then a labelled currency `<select>` sits beside the estate field, lists exactly the 16 shared options with server-provided labels, and shows the effective currency selected.
- Given a saved case with currency `{EGP, explicit:true}` and estate 1000, when it is reopened, opened through a live share link, or its draft PDF regenerated, then amounts show in EGP and the PDF estate heading shows EGP.
- Given a saved case with implicit currency, when it is reopened under a different Locale, then the working case re-defaults, while a share view of the same SavedCase keeps the stored code.
- Given `deferred-work.md`, when the story is done, then it records the new strings for native review and the writer-release follow-up.

## Spec Change Log

### 2026-12-14 — Iteration 1 (bad_spec loopback)
- **Triggering findings:**
  - The chooser could not make the shown default explicit in the browser, since a native select emits no change for the already-selected option.
  - A Basis or madhab change refused for currency precision showed only a generic failure.
  - `ApiView.initial` activated Accept-Language for every API view, changing language precedence outside the case surface.
  - Undo, restore and load skipped the precision check.
  - The offset precision error reused the "2 decimal places" text.
  - `currency_options` was sent even while dormant.
  - The PDF heading took its currency from the first presented row.
  - Test gaps: the TS preview `basis.currency` parse, madhab re-default, Undo with a currency, and PDF headings for 0- and 3-digit currencies.
- **Amended:** Tasks & Acceptance, items A1–A8 and two acceptance criteria. The attempt is saved as `spec-16-1-attempt-1.patch` and is the start point.
- **Known-bad states avoided:**
  - An implicit currency cannot be made explicit through the UI.
  - A Basis refusal leaves the user without a reason.
  - Browser Accept-Language silently overrides the site language for support and auth endpoints.
  - An Undo snapshot can store an estate its currency cannot hold, which makes preview and PDF raise.
- **KEEP:**
  - The shared list `i18n/currencies.json` with `i18n.currencies()`.
  - The single resolver: `presentation.money.effective_currency`, `calc.adapters.session_currency`.
  - Session key semantics: a missing key is legacy SAR, `None` is implicit, a dict is explicit. Explicit SAR is normalized to legacy.
  - Snapshot encode and decode with per-currency precision, the `frozen=True` share and invite decode, and `estate_currency` held in `WRITER_HELD_FEATURES` with the value-based save check and `currency_active()`.
  - `present()` uses the given code.
  - The legacy preview row digits.
  - `api/test_estate_currency.py` and its `lifted()` helper.
  - The web parse, preview key and local precision validation.
  - The deploy/README and deferred-work.md notes.

## Review Triage Log

### 2026-12-14 — Review pass
- verdicts: 53 findings — high 0, medium 13, low 18, false 17, maybe-false 5
- Layers ran as one combined call.
  - Codex stalled with no codex process and was stopped.
  - The gemini fallback was denied by the permission classifier as unsanctioned outside communication.
  - The hermes and qwen fallbacks were skipped, because they also send the code to an outside service.
  - A sonnet subagent ran all five layers.
- findings:
  - blind-hunter:
    - `[medium]` `[bad_spec]` B1 select cannot re-pick the shown default to make it explicit — amended A1.
    - `[medium]` `[bad_spec]` B2 read_snapshot/restore/load skip precision; preview/PDF raise later — amended A4.
    - `[low]` `[bad_spec]` B3 explicit SAR read with 3 decimals then dropped to legacy — amended A4.
    - `[medium]` `[bad_spec]` B4 `decimals` copy says 2 places for LBP/JOD offsets — amended A5.
    - `[medium]` `[bad_spec]` B5 ApiView.initial activates Accept-Language globally — amended A3.
    - `[low]` `[bad_spec]` B6 currency_options on every case response, including while dormant — amended A6.
    - `[false]` `[reject]` B7 present() contract change hits present_calculation — its only other caller (calc/adapters.py:237) passes family.estate.currency, which is SAR explicit for legacy calculations, so its output is unchanged.
    - `[low]` `[reject]` B8 client STORED_ESTATE accepts 3 decimals — the server validates every stored amount against its currency, so the looser client parse has no reachable bad state.
    - `[low]` `[reject]` B9 "12,345" rejected for JOD — genuinely ambiguous (thousands vs decimal); the pre-existing ambiguity rule asks for correction; rare.
    - `[low]` `[bad_spec]` B10 vacuous hasattr loop in the preset-default test — amended A8 (deletion).
    - `[false]` `[reject]` B11 load_snapshot makes two writes — start() and _save run in one request, as before the change; the pop edits the session before _save, and no extra revision is produced.
    - `[false]` `[reject]` B12 Locale change re-defaults to different digits unguarded — every registered and planned Locale default (SAR, USD, EUR, PKR, INR, TRY, IDR, MYR, CNY) has 2 minor digits; un-pinning goes through the guarded set_basis.
    - `[low]` `[reject]` B13 chooser and save disagree during a mid-session hold flip — only inside the operator's documented staged-deploy window, where refusal is the documented behaviour.
    - `[low]` `[reject]` B14 estate_text fallback uses browser formatEstate — reachable only on PresentationError, which A4 closes; the fallback is pre-existing code.
  - edge-case-hunter:
    - `[medium]` `[bad_spec]` E1 import/restore precision guard — same as B2, A4.
    - `[low]` `[bad_spec]` E2 SAR-explicit 3-decimal read — same as B3, A4.
    - `[false]` `[reject]` E3 Locale-driven re-default — same refutation as B12.
    - `[maybe-false]` `[defer]` E4 unavailable pin falls back to the Locale default and breaks a JOD estate — settle with a withdrawn-version test; deferred (medium, unverified).
    - `[false]` `[reject]` E5 non-string currency in the PUT — is_offered checks isinstance(code, str) and returns invalid_currency.
    - `[low]` `[reject]` E6 "1250.0" under LBP refused — asking for correction instead of rounding matches the no-silent-rounding rule; trailing-zero entry with a 0-digit currency is rare.
    - `[false]` `[reject]` E7 decode of 0-digit offsets relies on the round trip — no defect: the exact encode round trip refuses any mismatch.
    - `[maybe-false]` `[reject]` E8 saved-case list decodes without frozen — would matter only if the list showed amounts or currency; settle by checking the list payload. If true it is low (a label), so rejected.
    - `[false]` `[reject]` E9 malformed stored currency 500s _currency_fields — _read_currency normalizes any malformed value to implicit on read.
    - `[false]` `[reject]` E10 activated language leaks across threads — LocaleMiddleware activates per request; A3 removes the global activation anyway.
    - `[false]` `[reject]` E11 case['deceased'] None AttributeError — a pre-existing expression; callers pass a deceased dict (encode_v2 substitutes {'estate': None}).
    - `[medium]` `[bad_spec]` E12 _minor raises in uncaught preview/capacity paths — same root as B2, A4.
    - `[low]` `[bad_spec]` E13 PDF heading currency from the first row — amended A7.
    - `[false]` `[reject]` E14 estateDigits for an unknown picked code — picks come only from the served options.
    - `[maybe-false]` `[reject]` E15 spurious estate validation on currency change — settle by an empty-estate change test; if true it is low, so rejected.
    - `[medium]` `[bad_spec]` E16 setBasis/setMadhab turn a 400 errors body into a generic failure — amended A2.
    - `[medium]` `[bad_spec]` E17 offset decimals message — same as B4, A5.
    - `[medium]` `[bad_spec]` E18 claim: shown default not choosable in the UI — same as B1, A1.
    - `[false]` `[reject]` E19 claim: read-only consumers keep the stored code — the consumers the spec names (share views, invitations, their PDFs) decode with frozen=True; the list is not named.
    - `[low]` `[bad_spec]` E20 no payload-budget check for the options — same root as B6, A6.
  - verification-gap:
    - `[medium]` `[bad_spec]` V1 no TS test parses a preview with basis.currency — A8.
    - `[medium]` `[bad_spec]` V2 madhab re-default untested, and no web test of the 400 — A2/A8.
    - `[medium]` `[bad_spec]` V3 Undo/restore with a currency untested — A4/A8.
    - `[low]` `[bad_spec]` V4 PDF heading only EGP/en — A7/A8.
    - `[low]` `[reject]` V5 no page-level or e2e chooser test while held — the built site runs the held writer, so an e2e needs lifted-hold infrastructure; the writer-release follow-up in deferred-work.md must add it.
    - `[low]` `[bad_spec]` V6 vacuous test branch — same as B10, A8.
    - `[medium]` `[bad_spec]` V7 Accept-Language activation untested — same root as B5, A3.
  - intent-alignment:
    - `[low]` `[reject]` I1 tests exercise the API with the hold lifted rather than the deployed surface — dormancy is the documented read-first rollout (deploy/README, Epic 15 retro item 13).
    - `[medium]` `[bad_spec]` I2 the shown default is choosable server-side only — same as B1, A1.
    - `[low]` `[reject]` I3 summary sheet and Full results amounts not separately tested — they render the server's presented amounts unchanged, which presentation tests cover.
    - `[low]` `[reject]` I4 offline/failed currency request has no new test — the existing deceased-write offline and conflict handling is reused unchanged.
    - `[false]` `[reject]` I5 Locale defaults tested only for ar/en/fr — only these Locales are registered; the others arrive with Epic 18 and the test iterates the registry.
  - cross-story-contract:
    - `[medium]` `[bad_spec]` C1 setBasis/setMadhab 400 — same as E16, A2.
    - `[medium]` `[bad_spec]` C2 offset amount decimals copy — same as B4, A5.
    - `[low]` `[bad_spec]` C3 served preview basis.currency unexercised — same as V1, A8.
    - `[maybe-false]` `[bad_spec]` C4 preview without a locale header re-defaults differently from the case and is dropped as replaced — settle by listing the fetchPreview callers; A3 makes every preview call pass the page locale.
    - `[low]` `[reject]` C5 estate_text fallback — same as B14.
    - `[maybe-false]` `[reject]` C6 saved-case list re-defaults per viewer — same as E8.
    - `[low]` `[bad_spec]` C7 capacity budgets ignore the options payload — same root as B6, A6.

### 2026-12-14 — Review pass (after iteration 1)
- verdicts: 47 findings — high 0, medium 20, low 24, false 2, maybe-false 1
- Layers ran as one combined call.
  - Codex started (a codex.exe was seen), then exited without returning a report, and was stopped.
  - The gemini, hermes and qwen fallbacks were skipped for the same reason as the first pass: gemini was denied by the permission classifier, and the other two send code to an outside service.
  - A sonnet subagent ran all five layers.
- Patches went to the iteration-1 implementation subagent; the fix IDs are below.
  - P1 `currency_options` only when `currency_choice` (A6 had not been applied).
  - P2 results-view CountryLawHost maps `invalid` through `currencyFault`.
  - P3 `AskedLanguageMixin` on the saved-case list, autosave, create and open views.
  - P4 share and received bodies carry a server `estate_text`.
  - P5 new `amountLabelCurrency` offsets label (existing strings untouched).
  - P6 tests.
- findings:
  - blind-hunter:
    - `[low]` `[reject]` B1 trailing-zero estate refused under a 0-digit currency — carried: same claim as pass-1 E6, the no-silent-rounding rule.
    - `[low]` `[reject]` B2 "12,345" rejected for JOD — carried: same claim as pass-1 B9.
    - `[medium]` `[patch]` B3 offsets control labelled "Amount in SAR" for any currency — P5.
    - `[low]` `[reject]` B4 per-response Babel/registry cost — with P1 a dormant response does one resolve; no budget breach shown (the capacity check runs in the driver batch).
    - `[medium]` `[patch]` B5 summary falls back to browser `formatEstate` without `estate_text` — P4.
    - `[medium]` `[patch]` B6 save, autosave and open resolve the implicit currency from the middleware language — P3.
    - `[low]` `[reject]` B7 the old present() explicit=False behaviour has no test — the behaviour was deliberately replaced; the new rule (given code used, none gives the Locale default) is tested.
    - `[low]` `[patch]` B8 offset precision test too weak — P6 asserts `{'amount': 'currency_precision'}` exactly, plus a JOD 3-decimal offset accepted.
    - `[low]` `[reject]` B9 the USD-unsupported test was replaced — the new reader tests (`test_a_reader_decodes_the_new_content_while_the_writer_is_held`, unknown code → `invalid_snapshot`) cover decode.
    - `[false]` `[reject]` B10 the write_version 1 branch refuses an SAR-explicit currency key — `_save` and `export_snapshot` never store or export an SAR-explicit key (normalized to legacy), so any key that reaches it is non-legacy.
    - `[low]` `[reject]` B11 a malformed stored currency silently reads as implicit — session values are server-written; normalization matches the other `_read_*` helpers.
    - `[low]` `[reject]` B12 `offsets_precision` filed under `currency` — the UI maps it through `currencyFault`; a naming preference with no user harm.
    - `[false]` `[reject]` B13 load_snapshot can leave a replaced session — `ensure_writable` and `_precision_errors` both run before `start()` (anonymous_case.py:1640-1645).
  - edge-case-hunter:
    - `[low]` `[reject]` E1 trailing zeros — carried, as B1.
    - `[low]` `[reject]` E2 comma JOD — carried, as B2.
    - `[medium]` `[patch]` E3 save views use a non-asked language — P3.
    - `[medium]` `[patch]` E4 results-view.tsx:264 shows "could not reach the service" — P2.
    - `[low]` `[reject]` E5 estateDigits while held for an opened JOD snapshot — no JOD snapshot can be saved while the writer is held.
    - `[low]` `[reject]` E6 hold flip mid-session refuses saves — carried: same claim as pass-1 B13.
    - `[medium]` `[patch]` E7 `estate_text` silently absent — P4 for the share and received bodies, which lacked it entirely.
    - `[maybe-false]` `[defer]` E8 an unavailable pinned preset falls back to a 2-digit Locale currency — carried: already deferred in the frontmatter (pass-1 E4), not re-deferred.
    - `[low]` `[patch]` E9 the open-saved-case 400 has no test — P6 adds it.
    - `[medium]` `[patch]` E10 claim A6 not applied — P1.
    - `[medium]` `[patch]` E11 claim: save and open do not use the asked language — P3.
  - verification-gap:
    - `[low]` `[patch]` V1 open refusal untested — P6.
    - `[medium]` `[patch]` V2 estateDigits flow untested — P6 flow.test.ts.
    - `[low]` `[reject]` V3 start-case wiring untested — carried: same claim as pass-1 V5; it needs page-level or lifted-hold e2e infrastructure, which is recorded for the writer-release follow-up.
    - `[medium]` `[patch]` V4 results-page refusal copy and the missed call site — P2, with a results-view test.
    - `[low]` `[patch]` V5 legacy SAR PDF heading not pinned — P6 pins the en and ar text.
    - `[low]` `[patch]` V6 weak offset precision test — P6.
    - `[low]` `[reject]` V7 basis.currency on the unavailable and Country envelopes — the same `parseBasis` handles every envelope and is tested on two of them.
    - `[medium]` `[patch]` V8 language-mismatch save untested — P3 test (cookie ar, Accept-Language fr, stores EUR).
    - `[medium]` `[patch]` V9 (other) formatEstate fallback for share and received views — P4.
  - intent-alignment:
    - `[low]` `[reject]` I1 the default build shows no new behaviour; tests sit below the UI — carried: same claim as pass-1 I1, the documented read-first rollout.
    - `[low]` `[reject]` I2 summary sheet and Full results are covered only through presented rows — carried: same claim as pass-1 I3.
    - `[medium]` `[patch]` I3 offsets copy names SAR — P5.
    - `[medium]` `[patch]` I4 estate summary uses browser Intl in shares — P4.
    - `[medium]` `[patch]` I5 results-page Country-law host lacks the refusal notice — P2.
    - `[low]` `[reject]` I6 mechanics verified on the API and parser surfaces only — carried, as I1.
  - cross-story-contract:
    - `[medium]` `[patch]` C1 results-view.tsx:264 — P2.
    - `[low]` `[reject]` C2 other preview envelopes — as V7.
    - `[medium]` `[patch]` C3 share and received bodies without estate_text — P4.
    - `[medium]` `[patch]` C4 currency_options sent while dormant — P1.
    - `[medium]` `[patch]` C5 offsets client copy and validation — P5 (there is no client-side offset amount check; the server validates).
    - `[low]` `[patch]` C6 the open-saved-case 400 envelope has no test — P6.
    - `[low]` `[reject]` C7 legacy preview `amount` with 0 or 3 decimals — no consumer reads it with a fixed 2-decimal pattern (reviewer's own search).
    - `[medium]` `[patch]` C8 save, autosave and open language — P3.

### 2026-12-23 — Follow-up review pass (Epic 16 retro item 86, 16.1 part)
- verdicts: 104 findings — high 0, medium 22, low 78, false 4, maybe-false 0
- One combined deep-tier codex call read the story diff against the working tree, plus a separate read by the session. intent-alignment is descriptive and is not counted.
- The four patches named as unverified are correct as written: `AskedLanguageMixin`, the read-only `estate_text`, the results refusal mapping and the offsets label. The defects found lie elsewhere in the story.
- findings:
  - `[low]` `[reject]` blind-hunter: the list offers a case that opening refuses — carried from spec-retro-16-item-83: opening cannot meet a stricter precision today, since pins are kept and every Locale default has two decimals
  - `[low]` `[reject]` blind-hunter: the browser drops the open refusal reason — carried from spec-retro-16-item-83: opening cannot meet a stricter precision today, since pins are kept and every Locale default has two decimals
  - `[low]` `[reject]` blind-hunter: a language with q=0 is accepted — the web app always sends the page's Locale and browsers do not send q=0
  - `[low]` `[reject]` blind-hunter: Content-Language can differ from the body — pre-existing middleware behaviour on every overridden view; nothing in the app reads Content-Language
  - `[low]` `[reject]` blind-hunter: shared page never shows the estate total — the shares carry the stored currency on these pages, which never showed an estate total; an unused field harms no one, and showing it is a design choice
  - `[low]` `[reject]` blind-hunter: received page never shows the estate total — the shares carry the stored currency on these pages, which never showed an estate total; an unused field harms no one, and showing it is a design choice
  - `[low]` `[reject]` blind-hunter: two refusals, one shown — nothing is written, and the second amount is named on the next try
  - `[low]` `[defer]` blind-hunter: the school selector shows a general failure — real or plausible, but reachable only with a Country law, and every preset has `registered = false`; deferred until one is registered
  - `[low]` `[defer]` blind-hunter: duplicate alerts — real or plausible, but reachable only with a Country law, and every preset has `registered = false`; deferred until one is registered
  - `[low]` `[defer]` blind-hunter: kept questions take the next currency label — real or plausible, but reachable only with a Country law, and every preset has `registered = false`; deferred until one is registered
  - `[medium]` `[defer]` blind-hunter: an unsaved offset survives a currency change — real or plausible, but reachable only with a Country law, and every preset has `registered = false`; deferred until one is registered
  - `[medium]` `[defer]` blind-hunter: a hidden offset blocks a currency change — real or plausible, but reachable only with a Country law, and every preset has `registered = false`; deferred until one is registered
  - `[medium]` `[patch]` blind-hunter: four decimals say "2 decimal places" — reproduced: `decimals` names two places; patched on both sides to `currency_precision` when a currency is in force (amendment A5's intent)
  - `[low]` `[reject]` blind-hunter: trailing zeros differ between estate and offsets — carried from pass 1 E6: no silent rounding of the estate; offsets need a Country law
  - `[medium]` `[patch]` blind-hunter: a restored draft loses its currency — reproduced: `valuesFor` restored only gender and estate, so the amount came back in the old currency; patched, with unit and page tests
  - `[medium]` `[defer]` blind-hunter: a large JOD estate overflows — real, already deferred on 2026-12-23 in spec-retro-16-item-83; SAR has the same limit fault above about 90 trillion
  - `[low]` `[defer]` blind-hunter: a large JOD offset overflows — real, but offsets need a Country law and none is registered; deferred with the Country group
  - `[low]` `[reject]` blind-hunter: Undo accepts an implicit currency as fixed — needs a crafted Undo body sent by the owner against their own session; the UI sends only snapshots the server exported
  - `[low]` `[defer]` blind-hunter: the release gate re-defaults an implicit fixture — no matrix fixture has an implicit currency, so the gate passes today; deferred for whoever adds one
  - `[low]` `[reject]` edge-case-hunter: q=0 language — the web app always sends the page's Locale and browsers do not send q=0
  - `[low]` `[reject]` edge-case-hunter: list offers a refused case — carried from spec-retro-16-item-83: opening cannot meet a stricter precision today, since pins are kept and every Locale default has two decimals
  - `[low]` `[reject]` edge-case-hunter: open refusal reason dropped — carried from spec-retro-16-item-83: opening cannot meet a stricter precision today, since pins are kept and every Locale default has two decimals
  - `[low]` `[reject]` edge-case-hunter: two refusals, one shown — nothing is written, and the second amount is named on the next try
  - `[low]` `[defer]` edge-case-hunter: school selector general failure — real or plausible, but reachable only with a Country law, and every preset has `registered = false`; deferred until one is registered
  - `[low]` `[defer]` edge-case-hunter: kept questions under a new label — real or plausible, but reachable only with a Country law, and every preset has `registered = false`; deferred until one is registered
  - `[medium]` `[defer]` edge-case-hunter: unsaved offset under another currency — real or plausible, but reachable only with a Country law, and every preset has `registered = false`; deferred until one is registered
  - `[medium]` `[defer]` edge-case-hunter: inactive offset blocks a change — real or plausible, but reachable only with a Country law, and every preset has `registered = false`; deferred until one is registered
  - `[medium]` `[patch]` edge-case-hunter: reload loses the picked currency — reproduced: `valuesFor` restored only gender and estate, so the amount came back in the old currency; patched, with unit and page tests
  - `[medium]` `[defer]` edge-case-hunter: JOD estate out of range — real, already deferred on 2026-12-23 in spec-retro-16-item-83; SAR has the same limit fault above about 90 trillion
  - `[low]` `[defer]` edge-case-hunter: JOD offset out of range — real, but offsets need a Country law and none is registered; deferred with the Country group
  - `[low]` `[reject]` edge-case-hunter: Undo with explicit false — needs a crafted Undo body sent by the owner against their own session; the UI sends only snapshots the server exported
  - `[false]` `[reject]` edge-case-hunter: currency null is accepted — a null currency means no choice was made, the same as leaving it out; nothing changes
  - `[low]` `[defer]` edge-case-hunter: release gate fixture under another Locale — no matrix fixture has an implicit currency, so the gate passes today; deferred for whoever adds one
  - `[low]` `[reject]` edge-case-hunter: the client accepts a 3-decimal legacy estate — carried from pass 1 B8: the server validates every stored amount
  - `[low]` `[reject]` edge-case-hunter: the client accepts a 3-decimal legacy offset — carried from pass 1 B8: the server validates every stored amount
  - `[false]` `[reject]` edge-case-hunter: claim: other views keep their language — intended: pass-2 patch P3 added the mixin there on purpose
  - `[medium]` `[defer]` edge-case-hunter: claim: no stored case can make minor_units raise — real, already deferred on 2026-12-23 in spec-retro-16-item-83; SAR has the same limit fault above about 90 trillion
  - `[medium]` `[patch]` edge-case-hunter: claim: excess decimals never say two places — reproduced: `decimals` names two places; patched on both sides to `currency_precision` when a currency is in force (amendment A5's intent)
  - `[medium]` `[patch]` verification-gap: autosave and copy language untested — patched: autosave, copy and open are tested with an Arabic cookie and a French page
  - `[medium]` `[patch]` verification-gap: open language untested — patched: autosave, copy and open are tested with an Arabic cookie and a French page
  - `[medium]` `[patch]` verification-gap: received estate text untested — patched: received explicit JOD and implicit EUR are tested on the view
  - `[low]` `[reject]` verification-gap: estate_text not shown on read-only pages — the shares carry the stored currency on these pages, which never showed an estate total; an unused field harms no one, and showing it is a design choice
  - `[low]` `[defer]` verification-gap: results refusals tested for the estate only — real or plausible, but reachable only with a Country law, and every preset has `registered = false`; deferred until one is registered
  - `[low]` `[defer]` verification-gap: offsets label tested below both pages — real or plausible, but reachable only with a Country law, and every preset has `registered = false`; deferred until one is registered
  - `[medium]` `[patch]` verification-gap: the offset refusal is not checked for atomicity — patched: state is captured after the JOD change and compared after the refusal
  - `[medium]` `[patch]` verification-gap: draft restore untested — reproduced: `valuesFor` restored only gender and estate, so the amount came back in the old currency; patched, with unit and page tests
  - `[medium]` `[patch]` verification-gap: the PDF precision test can pass on a wrong amount — patched: the exact number is compared in ar and fr
  - `[medium]` `[patch]` verification-gap: (other) draft restore loses the currency — reproduced: `valuesFor` restored only gender and estate, so the amount came back in the old currency; patched, with unit and page tests
  - `[low]` `[reject]` verification-gap: (other) estate total not rendered — the shares carry the stored currency on these pages, which never showed an estate total; an unused field harms no one, and showing it is a design choice
  - `[medium]` `[defer]` verification-gap: (other) JOD out of range — real, already deferred on 2026-12-23 in spec-retro-16-item-83; SAR has the same limit fault above about 90 trillion
  - `[low]` `[defer]` verification-gap: (other) release gate re-defaults — no matrix fixture has an implicit currency, so the gate passes today; deferred for whoever adds one
  - `[low]` `[reject]` cross-story-contract: saved-case opener — carried from spec-retro-16-item-83: opening cannot meet a stricter precision today, since pins are kept and every Locale default has two decimals
  - `[low]` `[reject]` cross-story-contract: saved-case list — carried from spec-retro-16-item-83: opening cannot meet a stricter precision today, since pins are kept and every Locale default has two decimals
  - `[low]` `[reject]` cross-story-contract: autosave conflict open — carried from spec-retro-16-item-83: opening cannot meet a stricter precision today, since pins are kept and every Locale default has two decimals
  - `[low]` `[reject]` cross-story-contract: results conflict open — carried from spec-retro-16-item-83: opening cannot meet a stricter precision today, since pins are kept and every Locale default has two decimals
  - `[low]` `[reject]` cross-story-contract: shared results total — the shares carry the stored currency on these pages, which never showed an estate total; an unused field harms no one, and showing it is a design choice
  - `[low]` `[reject]` cross-story-contract: received results total — the shares carry the stored currency on these pages, which never showed an estate total; an unused field harms no one, and showing it is a design choice
  - `[low]` `[reject]` cross-story-contract: interview shows one of two refusals — nothing is written, and the second amount is named on the next try
  - `[low]` `[reject]` cross-story-contract: results Country handler shows one of two — nothing is written, and the second amount is named on the next try
  - `[low]` `[reject]` cross-story-contract: results school handlers show one of two — nothing is written, and the second amount is named on the next try
  - `[low]` `[defer]` cross-story-contract: school selector general failure — real or plausible, but reachable only with a Country law, and every preset has `registered = false`; deferred until one is registered
  - `[low]` `[reject]` cross-story-contract: Undo drops precision errors — needs a crafted Undo body sent by the owner against their own session; the UI sends only snapshots the server exported
  - `[low]` `[reject]` cross-story-contract: save drops unsupported_content — carried from spec-retro-16-item-83: the general failure is shown and nothing is written
  - `[low]` `[reject]` cross-story-contract: autosave drops unsupported_content — carried from spec-retro-16-item-83: the general failure is shown and nothing is written
  - `[low]` `[reject]` cross-story-contract: copy drops unsupported_content — carried from spec-retro-16-item-83: the general failure is shown and nothing is written
  - `[low]` `[reject]` cross-story-contract: editable reader accepts explicit false — needs a crafted Undo body sent by the owner against their own session; the UI sends only snapshots the server exported
  - `[low]` `[defer]` cross-story-contract: JOD offset beyond the contract maximum — real, but offsets need a Country law and none is registered; deferred with the Country group
  - `[medium]` `[defer]` cross-story-contract: JOD estate beyond the maximum — real, already deferred on 2026-12-23 in spec-retro-16-item-83; SAR has the same limit fault above about 90 trillion
  - `[false]` `[reject]` cross-story-contract: preview parser allows basis and rows to differ — the reviewer saw no such mismatch; it generated 1,600 case and preview pairs and all parsed
  - `[false]` `[reject]` cross-story-contract: capacity harness allows them to differ — the reviewer saw no such mismatch; it generated 1,600 case and preview pairs and all parsed
  - `[low]` `[defer]` cross-story-contract: release harness re-defaults — no matrix fixture has an implicit currency, so the gate passes today; deferred for whoever adds one
  - `[medium]` `[patch]` cross-story-contract: untested envelope: received draft, explicit JOD — patched: received explicit JOD and implicit EUR are tested on the view
  - `[medium]` `[patch]` cross-story-contract: untested envelope: received draft, implicit EUR in Arabic — patched: received explicit JOD and implicit EUR are tested on the view
  - `[low]` `[defer]` cross-story-contract: untested envelope: started 201 — no defect shown: the reviewer parsed 1,600 generated pairs across eight Locales; combined fixtures are already deferred in spec-retro-16-item-83
  - `[low]` `[defer]` cross-story-contract: untested envelope: start-existing 409 — no defect shown: the reviewer parsed 1,600 generated pairs across eight Locales; combined fixtures are already deferred in spec-retro-16-item-83
  - `[low]` `[defer]` cross-story-contract: untested envelope: missing person 404 — no defect shown: the reviewer parsed 1,600 generated pairs across eight Locales; combined fixtures are already deferred in spec-retro-16-item-83
  - `[low]` `[defer]` cross-story-contract: untested envelope: cascade 409 — no defect shown: the reviewer parsed 1,600 generated pairs across eight Locales; combined fixtures are already deferred in spec-retro-16-item-83
  - `[low]` `[defer]` cross-story-contract: untested envelope: stale preview 409 — no defect shown: the reviewer parsed 1,600 generated pairs across eight Locales; combined fixtures are already deferred in spec-retro-16-item-83
  - `[low]` `[defer]` cross-story-contract: untested envelope: stale report 409 — no defect shown: the reviewer parsed 1,600 generated pairs across eight Locales; combined fixtures are already deferred in spec-retro-16-item-83
  - `[low]` `[defer]` cross-story-contract: untested envelope: resolve_stale 409 — no defect shown: the reviewer parsed 1,600 generated pairs across eight Locales; combined fixtures are already deferred in spec-retro-16-item-83
  - `[low]` `[defer]` cross-story-contract: untested envelope: open conflict 409 — no defect shown: the reviewer parsed 1,600 generated pairs across eight Locales; combined fixtures are already deferred in spec-retro-16-item-83
  - `[low]` `[defer]` cross-story-contract: untested envelope: open 400 estate — no defect shown: the reviewer parsed 1,600 generated pairs across eight Locales; combined fixtures are already deferred in spec-retro-16-item-83
  - `[low]` `[defer]` cross-story-contract: untested envelope: open 400 offsets — no defect shown: the reviewer parsed 1,600 generated pairs across eight Locales; combined fixtures are already deferred in spec-retro-16-item-83
  - `[low]` `[defer]` cross-story-contract: untested envelope: open 400 both — no defect shown: the reviewer parsed 1,600 generated pairs across eight Locales; combined fixtures are already deferred in spec-retro-16-item-83
  - `[low]` `[defer]` cross-story-contract: untested envelope: basis 400 offsets only — no defect shown: the reviewer parsed 1,600 generated pairs across eight Locales; combined fixtures are already deferred in spec-retro-16-item-83
  - `[low]` `[defer]` cross-story-contract: untested envelope: basis 400 both — no defect shown: the reviewer parsed 1,600 generated pairs across eight Locales; combined fixtures are already deferred in spec-retro-16-item-83
  - `[low]` `[defer]` cross-story-contract: untested envelope: offset 400 through both pages — no defect shown: the reviewer parsed 1,600 generated pairs across eight Locales; combined fixtures are already deferred in spec-retro-16-item-83
  - `[low]` `[defer]` cross-story-contract: untested envelope: Undo 400 — no defect shown: the reviewer parsed 1,600 generated pairs across eight Locales; combined fixtures are already deferred in spec-retro-16-item-83
  - `[low]` `[defer]` cross-story-contract: untested envelope: unsupported_content after overflow — no defect shown: the reviewer parsed 1,600 generated pairs across eight Locales; combined fixtures are already deferred in spec-retro-16-item-83
  - `[low]` `[defer]` cross-story-contract: untested envelope: available school JOD — no defect shown: the reviewer parsed 1,600 generated pairs across eight Locales; combined fixtures are already deferred in spec-retro-16-item-83
  - `[low]` `[defer]` cross-story-contract: untested envelope: available comparison — no defect shown: the reviewer parsed 1,600 generated pairs across eight Locales; combined fixtures are already deferred in spec-retro-16-item-83
  - `[low]` `[defer]` cross-story-contract: untested envelope: available Country with offsets — no defect shown: the reviewer parsed 1,600 generated pairs across eight Locales; combined fixtures are already deferred in spec-retro-16-item-83
  - `[low]` `[defer]` cross-story-contract: untested envelope: choose_school — no defect shown: the reviewer parsed 1,600 generated pairs across eight Locales; combined fixtures are already deferred in spec-retro-16-item-83
  - `[low]` `[defer]` cross-story-contract: untested envelope: unavailable school — no defect shown: the reviewer parsed 1,600 generated pairs across eight Locales; combined fixtures are already deferred in spec-retro-16-item-83
  - `[low]` `[defer]` cross-story-contract: untested envelope: unavailable comparison — no defect shown: the reviewer parsed 1,600 generated pairs across eight Locales; combined fixtures are already deferred in spec-retro-16-item-83
  - `[low]` `[defer]` cross-story-contract: untested envelope: facts_required with JOD — no defect shown: the reviewer parsed 1,600 generated pairs across eight Locales; combined fixtures are already deferred in spec-retro-16-item-83
  - `[low]` `[defer]` cross-story-contract: untested envelope: preset_unavailable — no defect shown: the reviewer parsed 1,600 generated pairs across eight Locales; combined fixtures are already deferred in spec-retro-16-item-83
  - `[low]` `[defer]` cross-story-contract: untested envelope: citation_missing — no defect shown: the reviewer parsed 1,600 generated pairs across eight Locales; combined fixtures are already deferred in spec-retro-16-item-83
  - `[low]` `[defer]` cross-story-contract: untested envelope: public shared draft — no defect shown: the reviewer parsed 1,600 generated pairs across eight Locales; combined fixtures are already deferred in spec-retro-16-item-83
  - `[low]` `[defer]` cross-story-contract: untested envelope: private shared draft — no defect shown: the reviewer parsed 1,600 generated pairs across eight Locales; combined fixtures are already deferred in spec-retro-16-item-83
  - `[low]` `[defer]` cross-story-contract: untested envelope: family fixture without amount — no defect shown: the reviewer parsed 1,600 generated pairs across eight Locales; combined fixtures are already deferred in spec-retro-16-item-83
  - `[low]` `[defer]` cross-story-contract: untested envelope: implicit fixture in the release harness — no defect shown: the reviewer parsed 1,600 generated pairs across eight Locales; combined fixtures are already deferred in spec-retro-16-item-83
  - `[low]` `[defer]` cross-story-contract: untested envelope: shared PDF with a cookie — no defect shown: the reviewer parsed 1,600 generated pairs across eight Locales; combined fixtures are already deferred in spec-retro-16-item-83
  - `[low]` `[defer]` cross-story-contract: untested envelope: received PDF with a cookie — no defect shown: the reviewer parsed 1,600 generated pairs across eight Locales; combined fixtures are already deferred in spec-retro-16-item-83

## Design Notes

Dormancy rationale: the latest recorded production reader rejects any currency other than SAR explicit, as `api/snapshots.py:227` shows, and `content_gate` fails CI if the full writer emits content that reader cannot read. If the chooser were live while the writer is held, every en or fr case with an estate (implicit USD or EUR) would be refused on save, which would regress today's saving. Tying activation to the writer hold keeps this release a pure reader. The follow-up release turns the feature on by removing one entry, following the Epic 15 retro, P-4 / item 13.

Golden snapshot for an implicit currency with no amount: `"estate": {"amount_minor": null, "currency": {"code": "EUR", "explicit": false}}`.

## Verification

**Commands:**
- `uv run python manage.py test api.test_estate_currency api.test_snapshots api.test_saved_case_upgrade api.test_case_commands api.test_offsets api.test_country_basis api.test_bequest_prompt api.tests presentation reports i18n presets calc.tests --noinput --parallel 2 --exclude-tag slow` -- expected: all pass (no `--keepdb` only if a migration is added).
- `uv run python manage.py test api.test_snapshots.ContentRolloutGateTests --noinput --parallel 2` -- expected: pass with the feature held (the CI `snapshots` release gate).
- `cd web && npm run i18n && npm run typecheck && npm run lint && npm test` -- expected: all pass.
- `cd web && npx playwright test e2e/interview.spec.ts e2e/results.spec.ts --project=chromium` after `npm run build` -- expected: no regressions (feature dormant by default).

## Auto Run Result

Status: done

**Summary:** Story 16.1 adds the estate currency end to end, held dormant under the "read first, write later" rollout.

- **Shared list and resolver:**
  - `i18n/currencies.json` holds the 16 codes.
  - One resolver: `effective_currency` / `session_currency`. Its order is explicit choice, then the pinned Country preset's default, then the Locale default. A case without the key is legacy SAR.
- **Case input and command:**
  - The session `currency` key is carried through start, export, read, load and Undo.
  - The deceased PUT accepts `currency`.
  - Precision checks are atomic on the estate, offsets, Basis/madhab re-default, Undo and open (`currency_precision`, `offsets_precision`, `invalid_currency`). Nothing is rounded or rescaled.
- **Snapshots:** v2 `family.estate.currency` is read and written with per-currency precision. Share and invitation reads keep the saved code (`frozen`). Feature `estate_currency` is in `WRITER_HELD_FEATURES`, so the chooser is off and new cases stay SAR until a later release lifts the hold.
- **Presentation:** preview rows, the PDF estate heading and `estate_text` use the effective currency's digits and symbol. The request Locale is activated only on the case, preview, report and saved-case views.
- **Web:**
  - A labelled `<select>` beside the estate field, with an "Automatic: …" option while the currency is implicit.
  - Local precision checks from the server's `minor_digits`.
  - A typed Basis/School refusal notice on the interview and results pages.
  - A currency-aware offsets label.
  - The currency is part of the preview key.

**Files changed:**
- `i18n/currencies.json` (new), `i18n/__init__.py` — the shared list and its loader.
- `presentation/money.py`, `presentation/formatting.py`, `presentation/present.py`, `presentation/__init__.py` — the resolver, options and `format_money`; present() uses the given code.
- `calc/adapters.py` — `session_currency`, `pinned_preset`, and per-currency estate and offset minor units.
- `api/anonymous_case.py` — the session key, 3-decimal reading, precision checks, re-default guard, `set_deceased` currency, and load/export.
- `api/case_commands.py` — the Undo precision refusal.
- `api/snapshots.py` — the `estate_currency` feature (held), value-based save check, encode/decode with currency, and `frozen` decode.
- `api/preview.py` — `basis.currency` and the legacy row digits.
- `api/views.py` — `AskedLanguageMixin` (case, preview, saved-case views), the case payload `currency`/`currency_choice`/`currency_options`/`estate_text`, read-only `estate_text`, and the open refusal.
- `reports/report.py`, `reports/views.py` — the currency-formatted PDF estate heading and the 409 payload fields.
- `api/contracts/interview.json` — the new error codes.
- `deploy/README.md` — the `estate_currency` rollout note.
- `_bmad-output/implementation-artifacts/deferred-work.md` — new strings for native review and the writer-release follow-up.
- `_bmad-output/implementation-artifacts/epic-12-copy-review-checklist.md` — regenerated by `i18n:write`.
- `web/src/api/case.ts` — parses the new fields, sends `Accept-Language` on case calls, `basis.currency`, typed Basis/madhab `invalid`.
- `web/src/interview/answers.ts`, `flow.ts`, `preview.ts` — precision by currency digits, refusal mapping, preview key.
- `web/src/app/[locale]/interview/deceased-form.tsx`, `start-case.tsx`, `heir-list.tsx`, `school-choice.tsx`, `country-law.tsx`, `country-facts.tsx`, `share-preview.tsx`, `web/src/app/[locale]/results/results-view.tsx` — the chooser, the summary text, refusal notices and the offsets label.
- `web/src/i18n/messages.ts` — new ar/en/fr strings. Existing strings are unchanged.
- Tests:
  - New file `api/test_estate_currency.py`.
  - Updated: `api/test_snapshots.py`, `api/tests.py`, `mawareeth/tests.py`, `presentation/tests/test_present.py`.
  - Web tests: `case.test.ts`, `deceased-form.test.tsx`, `country-facts.test.tsx`, `results-view.test.tsx`, `answers.test.ts`, `flow.test.ts`, `preview.test.ts`.

**Review findings breakdown:**
- **Pass 1:** 53 findings, routed to one bad_spec loopback. The spec was amended (A1–A8) and the code re-derived from the saved attempt.
- **Pass 2:** 47 findings. 23 were patched (P1–P6), at entry verdicts of 15 medium and 8 low.
- **Deferred:** 2 items in the frontmatter:
  - An unavailable pinned preset falls back to the Locale currency (maybe-false, medium if true).
  - The pre-existing flaky e2e at `interview.spec.ts:2260`.
- **Rejected:** every rejected finding and its reason is recorded row by row in the Review Triage Log above.

**Follow-up review recommendation: true.** This is a first-pass run, and pass 2 patched 15 medium entries.

The named unverified risk is that the pass-2 patches have not been reviewed. They are:
- The `AskedLanguageMixin` added to four saved-case views.
- The new read-only `estate_text` helper on the share and invitation responses.
- The results-page refusal mapping.
- The offsets currency label.

The full suites cover them, but no reviewer has read them.

**Verification:**
- **Django:** the spec's Verification labels plus `mawareeth`, `--parallel 2 --exclude-tag slow --keepdb` ran 1295 tests, OK, 7 skipped. The skips are PDF render tests, because WeasyPrint's native libraries are missing on this host. The run includes `ContentRolloutGateTests`, so the content gate is green with the feature held.
- **Web:** `npm run i18n` OK, `typecheck` OK, `lint` 0 errors (22 warnings), `npm test` 1123/1123.
- **Build and e2e:** `npm run build` OK. Playwright `interview.spec.ts` + `results.spec.ts` (chromium): 271 passed and 1 failed. The failure is the flaky `interview.spec.ts:2260`, shown to fail equally on a build without the last patch set's interview-page change (deferred above). Both earlier full runs in this story passed 272/272.
- **Fallbacks:** codex stalled in both review passes. Gemini was refused by the permission classifier. Hermes and qwen were skipped, because they send the code to an outside service. Sonnet subagents ran the review layers.

**Residual risks:**
- The feature stays dormant until a later release removes `estate_currency` from `WRITER_HELD_FEATURES`, after this image is the active slot and recorded in `matrix.json`, with the staged `SNAPSHOT_WRITE_EXTENDED` rollout.
- All new ar/en/fr copy needs native review (listed in deferred-work.md).
- No page-level or e2e test exercises the chooser with the hold lifted; the writer-release follow-up should add one.
- The legacy SAR PDF estate heading is now currency-formatted (for example `SAR1,234.50`), a visible change to existing PDFs.

### Follow-up review, 2026-12-23 (Epic 16 retro item 86, 16.1 part)

**Result.** 104 findings: 13 patched, 55 deferred, 36 rejected, none high; 31 of the deferred rows are one entry about untested combined envelopes. The reason for each is in the Review Triage Log. The four patches this review was asked to check are correct as written.

**Fixed**
- `web/src/interview/answers.ts` -- a restored deceased form keeps the currency picked but not saved. Before, a reload or language switch brought the amount back in the old currency.
- `web/src/interview/answers.ts`, `api/anonymous_case.py` -- more than three decimals now reports `currency_precision` when a currency is in force, not "2 decimal places".
- `api/test_estate_currency.py`, `web/src/interview/answers.test.ts`, `web/e2e/interview.spec.ts` -- tests for both fixes, for the language of autosave, copy and open, for received cases, for an unchanged case after an offset refusal, and for exact PDF heading numbers.

**Verification.** The Django labels above: 1418 ran, OK, 18 skipped. i18n, typecheck and lint: no errors. Web unit tests: 1179 passed. Full browser suite on a fresh build: 940 passed, 1 failed; the failure is the pre-existing intermittent test now deferred above.

**Follow-up review recommendation: false.** This pass patched no high finding.

**Superseded above.** The hold was lifted in `4c5758bb`, so the feature is no longer dormant, and page tests now cover the chooser.
