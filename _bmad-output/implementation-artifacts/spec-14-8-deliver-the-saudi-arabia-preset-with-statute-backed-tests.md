---
title: 'Story 14.8: Deliver the Saudi Arabia preset with statute-backed tests'
type: 'feature'
created: '2026-12-08'
baseline_revision: '743fc59db4d2e6929cb58e9418aaba596743fa41'
status: 'done'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-14-context.md'
  - '{project-root}/presets/README.md'
warnings: ['oversized']
deferred:
  - summary: >-
      The story's two-slot capacity and rollback-file evidence for the Saudi version is not produced; capacity_check has no Country workload.
    evidence: |-
      api/capacity.py and the capacity_check command build only School/compare workloads (noted in 14.7 review too).
      The Saudi 50-Heir preview budget is covered only by presets.test_saudi FiftyHeirBudgetTests through a temp registry.
      Rollback readers for Country rows share the 14.6/14.7 deferred rollback-gate root cause (mawareeth/release_gates.py:55).
      The Saudi version is not eligible in production, so no production run can exercise it yet.
    location: >-
      api/capacity.py
    severity: medium
  - summary: >-
      No browser proof test and no generated (WeasyPrint) Saudi PDF check; the Saudi report is verified as HTML only.
    evidence: |-
      presets/test_saudi.py patches reports.views.render_pdf with render_html; WeasyPrint is not installed on this machine.
      The web proof and PDF code paths are generic (no Saudi-specific branch) and are covered by the zz-based tests from 14.4-14.7.
    location: >-
      presets/test_saudi.py
    severity: low
---

<intent-contract>

## Intent

**Problem:** Stories 14.1–14.7 built the Country machinery and tested it only with the fixture `zz`. The repo has no real Saudi preset. So no file, test or go-live checklist ties Saudi Arabia's Personal Status Law (Royal Decree M/73) to the engine settings that encode it.

**Approach:**
- Add the immutable version file `presets/sa/2022-06-18.toml` with the Saudi settings and statute citations from research [8].
- Add an unregistered go-live checklist beside it that lists every open blocker. This keeps the version off in production.
- Add tests that load the real file. They cover:
  - the known answers the statute gives;
  - distinguishing and regression fixtures against Hanbali;
  - distant-kin fixtures derived from the research;
  - refusal coverage;
  - citations;
  - the gate;
  - the full app path (select, preview, save, reopen, share, PDF in ar/en/fr) through a temporary registry where a synthetic checklist passes the gate.

## Boundaries & Constraints

**Always:**

Owner decisions (2026-12-08, recorded in this conversation):
- The effective date is **2022-06-18**.
- Every statute citation's `checked_on` is **2026-11-16**, the access date of research [8]. A TOML comment in the file says this date records the research check, not an owner check.

**Version file.** `presets/sa/2022-06-18.toml` holds exactly:
- `schema_version = 1`, `id = "sa"`, `version = "2022-06-18"`, `default_school = "hanbali"`, `default_currency = "SAR"`.
- No `reviewed_by` or `reviewed_on`, so the version is Beta.
- An empty `[settings]`. The 14.7 defaults then apply: `sect = not_asked`, and pregnancy, killing, mixed_religion, unknown_death_order and no_heirs are all `refused`.
- `[rules]` with the Saudi departures and the agreeing values stated explicitly:
  - `grandfather_with_siblings = "blocks"`
  - `akdariyya = false`
  - `mushtaraka = false`
  - `spouse_radd = "last"`
  - `distant_kin = "tanzil_equal"`
  - `radd_position = "radd"`
- `[citations]`. Every statute citation uses `statute_id = "sa_psl_m73"`; the term already exists in ar/en/fr.

  | Rule key | Citation |
  |---|---|
  | `grandfather_with_siblings` | art. `212` |
  | `akdariyya` | art. `212` |
  | `mushtaraka` | art. `227` |
  | `radd_position` | art. `231` |
  | `spouse_radd` | art. `231` |
  | `distant_kin` | art. `235` |
  | `father_blocks_his_mother` | `{ gap_school = "hanbali" }` (no Saudi article found) |
  | `malikiyya_disputed` | `{ gap_school = "hanbali" }` (no Saudi article found) |

- **No `gap_provision`.** Art. 251 refers gaps to the Sharia opinion "most consistent with this law's preferences", not to Hanbali. The `citation.gap_provision` text would claim it names the default School. Hanbali is the owner's decision.
- A header comment cites research [8]: the Qadha edition with its ordinal article numbering, laws.boe.gov.sa not reached, and checked_on as the research date.

**Checklist.** `presets/sa/2022-06-18.checklist.toml` is editable and stays out of production:
- `registered = false` and **no `[[checks]]`**: no owner check has happened, and AI research never counts as one.
- One `[[blockers]]` per open point, each with `id`, `status = "open"` and a `note` in plain English:
  - `effective-date-official-source`: owner chose 2022-06-18; secondary sources say 17 or 18 June; confirm against Umm al-Qura.
  - `official-text-and-article-numbers`: the numbering follows the Qadha edition; laws.boe.gov.sa was not reached.
  - `apostasy`: no article found.
  - `obligatory-bequest-absence`: negative finding; "الوصية الواجبة" does not occur in the PDF.
  - `regulations-2025-effects`: the 2025 executive regulations, published 1446/8/22, need checking for effects.
  - `distant-kin-membership-and-cross-class-fractions` [TO CONFIRM].
  - `hanbali-gap-default`: an owner decision; art. 251 names no School.
  - `killing-accidental-estate-vs-diya` (art. 200): refused for now.
  - `unborn-medical-report-reserve` (art. 240): refused.
  - `simultaneous-deaths-no-mutual-inheritance` (art. 203): refused.
  - `religion-bar` (art. 202): refused.
  - `unknown-owner-property` (art. 237): refused, with no treasury and no ordinary allocation.
- The registry ignores unknown keys, so `note` is allowed.

**Tests load the real file.** They go through `tomllib` → `engine.parse_preset`, or through the registry, and never use a hand-built copy. Each Saudi expectation carries the comment `derived from research [8] art. N; checked at the owner gate`.

**Never:**
- No engine, contract, schema, web, copy or migration change. If a test shows the engine disagrees with a statute answer below, HALT and report it; do not change the engine.
- No owner check, `reviewed_by`, `registered = true` or real-looking sign-off in the repo. Synthetic passing checklists exist only in test temp directories.
- No edit to `presets/testing/zz/2026-01-01.toml`.
- No invented article numbers beyond those above. No obligatory-bequest arithmetic. No Lebanon preset.

## I/O & Edge-Case Matrix

Rule set: `SA` = `parse_preset` of the real file. All four yes/no facts are answered false unless the row says otherwise.

| Scenario | Family | SA expected | Against Hanbali |
|---|---|---|---|
| Art. 212 | grandfather, full brother | 1, 0 (brother blocked by grandfather) | distinguishing: Hanbali shares 1/2, 1/2 |
| Akdariyya family | husband, mother, grandfather, full sister | 1/2, 1/3, 1/6, 0 | distinguishing: Hanbali akdariyya 9/27, 6/27, 8/27, 4/27 |
| Art. 227 | husband, mother, 2 maternal brothers, full brother | 1/2, 1/6, 1/6, 1/6, 0 | regression vs Hanbali; distinguishing vs Shafi'i (mushtaraka) |
| Art. 231(1) | wife, daughter | 1/8, 7/8 | regression |
| Art. 231(2) | wife alone | 1, no unallocated rest | distinguishing: Hanbali 1/4, 3/4 unallocated |
| Arts. 232–236 | one daughter's son and that daughter's daughter (daughter predeceased) | 1/2, 1/2 | Hanbali refuses `distant_kin_unsupported` |
| Arts. 232–236 | wife, daughter's son | 1/4, 3/4 | Hanbali refuses |
| Distant-kin classes | the 14.3 cross-class and nearer-in-class families | same as 14.3's SA-shaped expectations | — |
| Entry order | each row above, relationships reversed | the same share per relationship | — |
| Facts | wife, son; no answers | `fact_questions` = the 4 yes/no questions, no sect; `facts_required` | — |
| Refusals | each yes/no fact = true | `pregnancy_unsupported` / `killing_unsupported` / `mixed_religion_unsupported` / `unknown_death_order_unsupported` | — |
| Gate (repo) | real `presets/` | `sa` is not listed in choices and cannot be resolved; `problems == ()` | — |
| Gate (registered, no checks) | temp copy, `registered = true` | not eligible; failures name every cited key and every `REQUIRED_TOPICS` topic, plus open blockers | — |

</intent-contract>

## Code Map

- `presets/registry.py`:
  - `Registry(root, testing_root, allow_unchecked)`;
  - `citation_problems`;
  - `_gate_failures` (statute keys need an `approved` owner check, gap keys need `gap_fallback`, plus `REQUIRED_TOPICS` and blockers);
  - `problems_on`, `choices`, `resolve`.
- `presets/tests.py`:
  - `checklist_text`, `blocker` helpers;
  - `:247` `test_every_version_file_in_the_repo_cites_every_rule_with_a_known_statute_term`, which picks up the new file;
  - `:311` `test_real_repo_has_no_problems_and_lists_nothing_in_production`, which must still pass.
- `presets/README.md`: file layout, checklist and gate rules.
- `engine/rule_set.py`: `RULE_SCHEMA`, `SETTING_SCHEMA`, `COUNTRY_SETTING_DEFAULTS`, `school_rule_set`, `parse_preset`.
- `engine/contracts/preset.py:44-50`: the citation shape (`checked_on` required; `article` is a string).
- `engine` exports: `calculate`, `evaluate`, `fact_questions`, `required_facts`.
- `engine/tests/test_core.py`: `family`, `answer_all`.
- `engine/tests/test_country_rules.py`: the `SA`-shaped preset and the `by(...)` helper.
- `engine/tests/test_distant_kin.py:29-180`: `shares`, `refusal`, `linked_document` and the distant-kin families to reuse with the real rule set (cross-class `:118`, nearer `:122`, wife + daughter's son `:78`).
- `presentation/citations.py:51-70`: `sources_of`. A statute source gives `"{statute}, art. {article}"`; heirs no switchable rule decided get the Hanbali gap source. Deferred hand-off `deferred-work.md:884` (shared-rule citations) stays deferred.
- `presentation/countries.py:9`: the Country name comes from Babel territories, so no copy is needed for `sa`.
- `api/test_country_basis.py`:
  - `CountryBase` (`basis`, `answer_all`, `preview`);
  - `:296` `registry_with_versions` (temp-registry patch pattern: `patch('presets.registry.default_registry', return_value=built)`);
  - `:317` `PinnedSavedCaseTests` (save/reopen, `SNAPSHOT_WRITE_VERSION=2`);
  - `:452` shared view and PDF via `reports.report.render_html`.
- `api/test_fifty_heir_fixture.py`, `api/capacity.py`: `Harness` builds the 50-Heir Case through the real API.
- `scripts/check_preset_immutability.py <base-ref>`: new files pass.

## Tasks & Acceptance

**Execution:**
- `presets/sa/2022-06-18.toml`: the version file exactly as in Boundaries.
- `presets/sa/2022-06-18.checklist.toml`: `registered = false`, no checks, the open blockers listed in Boundaries.
- `presets/README.md`: one short "Saudi Arabia" note pointing at the checklist and saying the version stays off until the owner's checks pass.
- `presets/test_saudi.py` (new, `SimpleTestCase`/`TransactionTestCase` as needed; runs under `manage.py test presets`):
  - **File tests:** path/id/version agree; the exact rules, settings and citations; no `gap_provision`; Beta; `checked_on == 2026-11-16`.
  - **Every I/O matrix row** at engine level through `calculate`/`evaluate`:
    - per-person shares, statuses (`blocked_by`) and rule keys;
    - total allocated == 1 where there is no rest;
    - reversed entry order;
    - Hanbali (and Shafi'i for art. 227) comparisons.
  - **Citations:** `sources_of` for each known-answer heir decided by a rule gives art. 212, 227, 231 or 235 in en/ar/fr. A heir no switchable rule decided gives the Hanbali gap text.
  - **Gate:**
    - the real repo still has no problems and lists nothing;
    - a temp copy with `registered = true` lists the expected failures.
  - **App path** (`TransactionTestCase` + `InterviewHelpers`, `SNAPSHOT_WRITE_VERSION=2`). It uses a temp registry holding a copy of the real SA file plus a test-built checklist that passes the gate (owner checks on every key/topic, no blockers), with `today` after 2022-06-18. Checks:
    - `GET /api/v1/presets/` lists `sa` / `2022-06-18` with Beta in ar/en/fr;
    - the grandfather + full brother case pinned to SA with facts answered false previews 1 and 0, with the art. 212 citation;
    - save, reopen and share keep the pin and give the same shares;
    - the shared PDF HTML (via `render_html`) shows `sa 2022-06-18`, Beta and art. 212;
    - a refused fact (killing = true) gives no numbers and a PDF 409.
  - **Budgets:**
    - engine `calculate` on every matrix family is under 200 ms;
    - with the temp registry, the 50-Heir case from `api.capacity.Harness` pinned to SA with all facts answered: 20 preview GETs, p95 under 1 s;
    - no answer values or names appear in captured logs.
- `_bmad-output/implementation-artifacts/deferred-work.md`: add a 14.8 entry:
  - the effective date (owner choice; official source pending);
  - checked_on is the research date;
  - the open checklist blockers;
  - the shared-rule-citation hand-off still stands;
  - no Country capacity workload in `capacity_check`.

**Acceptance Criteria:**
- Given the merged repo, when the production registry loads, then Saudi Arabia is neither listed nor resolvable and `problems` is empty, while the version file parses under `engine.parse_preset` with the settings above.
- Given a registry where a test-only checklist passes the gate, when a family is pinned to `sa@2022-06-18` through the API, then preview, saved, shared and PDF views show the same exact shares, Beta, the version date and the statute citation in ar/en/fr.
- Given any School or compare case, when it is calculated, then nothing changes (no engine or contract diff).

## Spec Change Log

## Review Triage Log

### 2026-12-10 — Review pass

Reviewers: one combined read-only `codex` call (tier standard, diff 48 kB) covering all five layers. The cross-story-contract layer reported "No contract shape changed".

- verdicts: 20 findings — high 0, medium 4, low 15, false 1, maybe-false 0
- findings:
  - `[low]` `[patch]` blind-hunter: the checklist omits the intentional/quasi-intentional killing bars and unknown-order deaths. Fixed: the art. 200 and art. 203 blocker notes now state both (ids kept).
  - `[low]` `[reject]` blind-hunter: no `no_heirs` refusal test for Saudi Arabia. With spouse-last radd and distant kin, no non-empty Saudi estate leaves an unallocated rest; an empty estate stays `not_ready`. The `no_heirs` refusal is tested on `zz` in 14.7, and the setting is asserted `refused`.
  - `[low]` `[patch]` blind-hunter: distant-kin rule keys and blocked statuses are asserted for one family only. Fixed: a test now checks every `DISTANT` row (`distant_kin` key, `blocked_by`).
  - `[low]` `[patch]` blind-hunter: the preview checks Beta outside the locale loop and matches art. 212 anywhere in the body. Fixed: per-locale Beta, the full pin, and art. 212 in each heir's own sources.
  - `[low]` `[patch]` blind-hunter: save/reopen/share check only pin and fractions, once. Fixed: the share view loops over ar/en/fr with Beta and art. 212 in sources.
  - `[medium]` `[patch]` blind-hunter: the report test would pass with no heir rows. Fixed: `RenderedReport` asserts the grandfather's share cell and the brother's localized "Blocked" cell per locale.
  - `[low]` `[patch]` blind-hunter: the proof data is not checked for the article. Fixed together with the preview row (art. 212 in `presented.evidence` sources).
  - `[medium]` `[defer]` blind-hunter: no two-slot capacity or rollback evidence. `capacity_check` has no Country workload (pre-existing, also noted in 14.7), and the rollback root cause is the deferred 14.6/14.7 gate item. Deferred in frontmatter.
  - `[low]` `[reject]` blind-hunter: the diagnostics test submits only `false` answers. The same logging path is covered by `api.test_country_basis` `test_no_answer_value_is_logged`; this story adds no logging.
  - `[false]` `[reject]` edge-case-hunter: blockers without a matching citation key can never close. `_gate_failures` accepts any key with a statute citation (`presets/registry.py` blocker loop), and the file has six such keys.
  - `[low]` `[patch]` edge-case-hunter: distant-kin blocking and rule evidence are partly unasserted. Same as the distant-kin row above.
  - `[low]` `[patch]` edge-case-hunter: citations are checked on one of three maternal brothers and one of two grandchildren. Fixed: every deciding heir is looped.
  - `[low]` `[patch]` edge-case-hunter: locale metadata is lost in preview, share and report. Same as the preview, share and report rows above.
  - `[low]` `[reject]` edge-case-hunter: the share link comes from `sharing.issue`, not the endpoint. Link creation is generic and covered by the sharing suites; the 14.6/14.7 Country tests use the same helper.
  - `[low]` `[reject]` edge-case-hunter: diagnostics use only false answers. Same as the diagnostics row above.
  - `[low]` `[reject]` edge-case-hunter: the timing loop skips the facts and refusal paths. Those paths stop before the solve, so they are cheaper than the timed families; a timing test adds nothing.
  - `[medium]` `[patch]` verification-gap: no live API preview exercises Saudi distant kin. Fixed: a new test builds wife + a predeceased daughter's son through the API and checks 1/4, 3/4 and art. 235 in ar/en/fr.
  - `[low]` `[patch]` verification-gap: the shared preview's localized Beta and citations are not asserted. Same as the share row above.
  - `[low]` `[patch]` verification-gap: the shared report's heir shares are not asserted. Same as the report row above.
  - `[medium]` `[defer]` intent-alignment: the evidence stops at server responses and report HTML; there is no browser proof test, no generated PDF and no Saudi two-slot capacity or rollback run. The web and PDF paths are generic and tested with `zz`, and WeasyPrint is missing locally. The capacity part shares the deferred root cause above. Deferred in frontmatter.

## Design Notes

**Why no `gap_provision`.** The presenter's gap-provision text says the statute "refers matters it does not address to the default School". Art. 251 does not name Hanbali, so using it would put a false claim in the app. The AC says Hanbali is the owner's decision, "not a claim that art. 251 names it".

**Why settings stay empty.** The 14.7 defaults already refuse every situation the engine cannot yet apply Saudi-style: the accidental-killing estate/diya split, the medical-report unborn reserve, and no mutual inheritance at simultaneous deaths. Citing these articles against a `refused` value would read as if the law refuses. The articles go in the checklist blockers instead, for the owner to turn into supported modes later.

**Why the app path uses a synthetic checklist.** The last AC needs an eligible version. The repo must not hold owner checks that never happened, so eligibility is simulated in a temp directory only.

## Verification

**Commands:**
- `uv run python -m unittest engine.tests.test_purity engine.tests.test_country_rules engine.tests.test_distant_kin engine.tests.test_facts`: expected OK (no engine change).
- `uv run python manage.py test presets presentation i18n api.test_country_basis reports --noinput --keepdb --parallel 2 --exclude-tag slow`: expected all pass.
- `uv run python scripts/check_preset_immutability.py 743fc59db4d2e6929cb58e9418aaba596743fa41`: expected pass.
- `uv run python manage.py check`: expected no issues.

## Auto Run Result

Status: done

**Summary.**
- **Preset file.** The real Saudi Arabia preset `sa@2022-06-18` (Royal Decree M/73) is in the repo. It is Beta, with Hanbali as the default for gaps, and these rules:
  - the grandfather excludes siblings, so akdariyya cannot arise;
  - no mushtaraka sharing;
  - radd to a spouse only as a last resort;
  - three-class, equal-share tanzil for distant kin.
- **Citations.** Rules cite arts. 212, 227, 231 and 235. Two rules fall back to Hanbali for gaps. There is no `gap_provision`, because art. 251 names no School.
- **Owner decisions (2026-12-08).** The effective date is 2022-06-18. Every `checked_on` is 2026-11-16, the research date; a comment in the file says so.
- **Checklist.** It is unregistered, has no owner checks and has 12 open blockers, so the version stays off in production.
- **No engine, contract, web or copy change.**

**Files changed.**
- `presets/sa/2022-06-18.toml` (new): the immutable version file.
- `presets/sa/2022-06-18.checklist.toml` (new): `registered = false` and the open blockers with notes.
- `presets/README.md`: a Saudi Arabia note.
- `presets/test_saudi.py` (new, 29 tests). It covers:
  - the file, citations and checklist;
  - every matrix row against Hanbali and Shafi'i;
  - the distant-kin families, with keys and blocking;
  - entry order;
  - facts and refusals;
  - `sources_of` in ar/en/fr;
  - the gate (repo and registered-without-checks);
  - the API path through a temp registry with a synthetic passing checklist: list, preview, distant-kin preview, save, reopen, share, report HTML rows, refusal and 409, logs;
  - engine and 50-Heir preview budgets.
- `_bmad-output/implementation-artifacts/deferred-work.md`: the 14.8 entry.

**Review findings.**
- **Pass.** One combined `codex` pass (tier standard) produced 20 findings: high 0, medium 4, low 15, false 1.
- **Patched (13 rows).** These came to 7 fixes, all test or checklist-note changes:
  - checklist notes for the killing bars and unknown-order deaths (low);
  - distant-kin keys and blocking (low);
  - every deciding heir's citation (low);
  - per-locale Beta, pin and per-heir sources in preview and share (low);
  - report heir rows (medium);
  - a live distant-kin API preview (medium).
- **Deferred (2).**
  - Saudi two-slot capacity and rollback evidence: `capacity_check` has no Country workload, which is pre-existing (medium).
  - No browser proof test and no generated-PDF check: WeasyPrint is missing locally, and the paths are generic (low here; medium as filed).
- **Rejected (5), with reasons in the triage log:**
  - the Saudi `no_heirs` test, unreachable for a non-empty Saudi estate;
  - diagnostics with false answers only, covered by the 14.7 logging test (two rows);
  - the share endpoint versus `sharing.issue`, which is generic;
  - timing of the refusal paths, which are cheaper.
- **False (1).** Blockers without a citation key: the gate accepts any statute-cited key.

**Follow-up review recommendation:** false.
- Patched counts: high 0, medium 2, low 5 entries.
- Two medium entries were patched, which on a first pass suggests `true`. But both are test additions that ran and passed, and no specific unverified risk can be named.

**Verification.** All passed after the patches, on Postgres:
- `unittest engine.tests.test_purity engine.tests.test_country_rules engine.tests.test_distant_kin engine.tests.test_facts`: 72 OK.
- `manage.py test presets presentation i18n api.test_country_basis reports --keepdb --parallel 2 --exclude-tag slow`: 234 OK (2 skipped, WeasyPrint).
- `check_preset_immutability.py 743fc59d`: pass.
- `manage.py check`: no issues.
- Matrix test audit: every I/O row has a covering test that ran.

**Residual risks.**
- **Unverified legal inputs.**
  - The effective date rests on the owner's choice and secondary sources (17 vs 18 June); Umm al-Qura confirmation is a blocker.
  - The article numbers follow the Qadha edition, not laws.boe.gov.sa.
  - Every `checked_on` is a research date. The file is immutable, so any correction needs a new version.
- **Shared-rule citations.** Heirs whose shares the statute states, but that no switchable rule decides, still cite "Default School for gaps: Hanbali" (the 14.5 hand-off stays open).
- **Parallel runner.** During its serial fixes, the subagent saw `--parallel 2` crash with a pickling error while it reported a subtest failure. The final parallel run here passed cleanly.
