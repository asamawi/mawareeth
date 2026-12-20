---
title: "Deliver the Algeria preset with a configurable daughters' line"
type: 'feature'
created: '2026-12-20'
status: 'done'
baseline_revision: '49c43ac7decb38e4ba5e2a273883913f3f2ecb9c'
review_loop_iteration: 0
followup_review_recommended: true
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-17-context.md'
  - '{project-root}/_bmad-output/implementation-artifacts/spec-17-3-deliver-the-uae-preset-with-statute-backed-tests.md'
warnings: ['oversized']
deferred:
  - summary: >-
      The Algeria notice says the daughters'-line tanzil question "is not settled", which may be untrue if decision 932349 settled it.
    evidence: |-
      maybe-false. The research digest (statute-algeria-morocco-r2-1.md:6) says the question is disputed in case law, and that one study
      reports the Supreme Court settled it by decision 932349 of 12-11-2015, without retrieving which way. If the holding settled it, the
      notice (i18n/terms/{ar,en,fr}.json preset.dz.notice, pending) states something untrue (if true: medium). Settled by retrieving the
      holding (checklist blockers decision-932349-daughters-line and notice-and-statute-name-owner-review). The preset is unregistered, so
      no user sees the notice before then.
    location: >-
      i18n/terms/en.json:1046
    severity: medium (unverified)
---

<intent-contract>

## Intent

**Problem:** No preset calculates under the Algerian Family Code (Law 84-11 as amended 2005). Its tanzil (arts. 169–172), its radd that reaches a spouse only when no other heir remains (art. 167), and its distant kin need a cited, immutable data release. The release must stay off in production until the owner checks it, and it must never guess the unsettled daughters'-line question (Supreme Court decision 932349, holding not retrieved).

**Approach:** Add the immutable version `presets/dz/2005-02-27.toml` and an unregistered checklist that lists every open blocker. Only existing rule values are used, so the engine does not change. Add the statute name and an AI-drafted `preset.dz.notice` to the ar/en/fr catalogs as `pending`. Prove the release with derived known-answer tests on the real file, modelled on `presets/test_uae.py`.

## Boundaries & Constraints

**Always:**
- **Version file fields:**
  - `schema_version = 1`, `id = "dz"`, `version = "2005-02-27"`;
  - `default_school = "maliki"` ([ASSUMPTION]: art. 222 refers only to "Islamic Sharia");
  - `default_currency = "DZD"`;
  - `[settings]` empty (killing, mixed religion, pregnancy, unknown death order and no heirs all refuse).
- **Header comments:**
  - The law, and the art. 222 gap with the Maliki assumption.
  - The version date: Ordinance 05-02 of 27 February 2005. The date comes from the agent's general knowledge, not the research digest (which names only "2005"), and an open blocker confirms it.
  - The research source: `statute-algeria-morocco-r2-1.md` (mohamah.net partial quotes of arts. 169, 170 and 172, plus secondary paraphrases of arts. 167 and 171), with low-medium confidence.
  - The daughters'-line reading: art. 169 says "أحفاد" (grandchildren) with no line named, and art. 172 speaks of what they inherited "من أبيهم أو أمهم" (from their father or their mother). So the retrieved text includes a daughter's children, one generation down. Decision 932349's holding is not retrieved and is a go-live blocker.
  - Every `checked_on` is `2026-11-16`, the research access date. It records the research check, not an owner check.
- **Rules:**
  - `grandfather_with_siblings = "shares"`, `akdariyya = true`, `mushtaraka = true`, `father_blocks_his_mother = true`, `malikiyya_disputed = true`;
  - `spouse_radd = "last"`, `radd_position = "radd"`, `distant_kin = "ranked_classes"`;
  - bequest:
    - `bequest_method = "two_pass"` (the parent's-share reading, per the 17.1 matrix);
    - `bequest_lines = "sons_and_daughters"`;
    - `bequest_son_line_depth = "unlimited"` (commentary paraphrase; a blocker);
    - `bequest_daughter_line_depth = 1` (an integer, per the 17.1 matrix);
    - `bequest_ancestor_blocking = "own_descendants"`, `bequest_excluded_if_heir = true`, `bequest_cap = "one_third"`, `bequest_split = "male_double"`, `bequest_offsets = "credit_and_top_up"`, `bequest_competing = "obligatory_first"`.
- **Citations** (statute `dz_family_code_84_11`, `checked_on = "2026-11-16"`):
  - `spouse_radd`, `radd_position` and `distant_kin`: "167". Art. 167's spouse clause names the dhawi al-arham;
  - `bequest_lines`, `bequest_son_line_depth`, `bequest_daughter_line_depth` and `bequest_ancestor_blocking`: "169";
  - `bequest_method`, `bequest_cap` and `bequest_competing`: "170";
  - `bequest_excluded_if_heir` and `bequest_offsets`: "171";
  - `bequest_split`: "172";
  - `gap_provision`: "222".
  - `{ gap_school = "maliki" }` for `grandfather_with_siblings`, `akdariyya`, `mushtaraka`, `father_blocks_his_mother` and `malikiyya_disputed`. Each value equals Maliki's.
- **Checklist `presets/dz/2005-02-27.checklist.toml`:** `registered = false`, no `[[checks]]`, `recheck_by = "2027-06"`, and a `recheck_trigger`. Open `[[blockers]]`, each with a short note:
  - `effective-date-2005-02-27`;
  - `official-journal-text`: joradp.dz returned 404, and arts. 167 and 169–172 come from secondary sources;
  - `maliki-default-art-222`;
  - `decision-932349-daughters-line`: the holding is not retrieved. The value `sons_and_daughters` at depth 1 rests on the retrieved arts. 169 and 172 only;
  - `son-line-depth-commentary`: "unlimited" rests on a commentary paraphrase;
  - `art-171-excluded-if-heir-and-offsets`: paraphrase only, and the addendum lists excluded-if-heir as stated only for other countries;
  - `art-172-inherited-from-parent-condition`: the "did not inherit from their father or mother at least the parent's share" condition is not modelled;
  - `competing-bequests-order`: not in the retrieved text;
  - `art-167-radd-and-distant-kin`: a paraphrase; the distant-kin class order and 2:1 (arts. 173–190 not retrieved) are also open;
  - `grandfather-mushtaraka-akdariyya`: Maliki gaps, with no article retrieved;
  - `required-topics`:
    - killer and religion, simultaneous deaths beyond tanzil, and unborn are refused;
    - no heir goes to the treasury, and that case is refused (`no_heirs_unsupported`);
    - apostate and missing person are not modelled;
  - `derived-fixtures`;
  - `daughter-line-depth-vocabulary`: the relationship vocabulary ends at the daughter's children anyway;
  - `notice-and-statute-name-owner-review`.
- **Copy**, all with `review: "pending"`:
  - `statute.dz_family_code_84_11`:
    - en "Algerian Family Code (Law 84-11, as amended in 2005)";
    - ar "قانون الأسرة الجزائري (القانون رقم 84-11 المعدل سنة 2005)";
    - fr "Code de la famille algérien (loi n° 84-11, modifiée en 2005)".
  - `preset.dz.notice`:
    - en "Family Code of 1984 as amended in 2005; where it is silent, Islamic Sharia applies. Whether a daughter's children inherit by substitution (tanzil) is not settled.";
    - ar "قانون الأسرة لسنة 1984 المعدل سنة 2005؛ وفيما لا نص فيه تطبق أحكام الشريعة الإسلامية. ولم تُحسم بعد مسألة تنزيل أولاد البنت.";
    - fr "Code de la famille de 1984 modifié en 2005 ; en son silence, la charia islamique s'applique. La question de l'héritage par substitution (tanzil) des enfants d'une fille n'est pas tranchée."
  - No certified or court-approved claim. Record both terms in `deferred-work.md` and in the epic-12 copy checklist counts.
- Every expectation is labelled as derived from the digest (no published Algerian worked example exists) and is checked at go-live. Settings that agree with Maliki get regression tests only. Assert per-person shares, `blocked_by`, the `school_rule` tag where shown, the bequest exclusion reasons and source keys, and that each total is 1 counting `unallocated`.
- Every School, compare, `sa`, `lb`, `eg`, `ma`, `jo`, `ae`, `zz` and `zy` result stays byte for byte the same.

**Never:**
- Change `engine/`, `presentation/` logic, `calc/`, contract code or contract versions. Add no `dz` branch anywhere.
- Edit any merged version file, any other checklist, `presets/testing/*`, or any existing message text.
- Register the version, or add `[[checks]]`, `reviewed_by` or `reviewed_on`.
- Add a setting value, a fact question, a refusal code, a contract fixture or an e2e spec.

## I/O & Edge-Case Matrix

Every row runs on the real file through `calculate`. "Maliki" means `school_rule_set('maliki')`. Families are as named in `presets/test_uae.py`, and S†/D† have the status `died_before_or_with`. All values were computed on the engine with these exact rules on 2026-12-20.

| Scenario | Input | Algeria | Maliki |
|---|---|---|---|
| Son's line, capped | `son_line` (W, L, S† → G, Gd) | W 1/12, L 7/12, G 2/9, Gd 1/9; branch S capped at 1/3 | W 1/8, L 7/8, G and Gd 0 `son` |
| Daughter's line, depth 1 | `daughter_line` (L, D† → B, Bd) | L 2/3, B 2/9, Bd 1/9; branch line `daughter` | L 1, B and Bd 0 `heirs` |
| Both lines, aggregate cap | `both_lines` | L 2/3, G 2/9, B 1/9 | L 1 |
| Great-grandson (son depth unlimited) | L, S† → son_of_son GS† → son_of_son_of_son GG | L 2/3, GG 1/3 | L 1, GG 0 `son` |
| Grandchildren already heirs | `no_living_son` | W 1/8, F 1/6, M 1/6, G 13/36, Gd 13/72; G and Gd excluded with reason `heir` | same shares |
| Daughter's son already an heir | `daughters_son_is_heir` (W, D† → B) | W 1/4, B 3/4; B excluded with reason `heir` | refused `distant_kin_unsupported` |
| Gift offset, competing, unknown offsets | as in `test_uae.py` | the same numbers and the same `facts_required` as the UAE file (the same son's-line rules) | — |
| Wife alone (art. 167) | wife | 1, `radd` | 1/4, unallocated 3/4 (treasury) |
| Husband alone | husband | 1, `radd` | 1/2, unallocated 1/2 |
| Wife and daughter's son | wife, son_of_daughter | 1/4, 3/4 | refused `distant_kin_unsupported` |
| Husband and aunt | husband, paternal_aunt | 1/2, 1/2 | refused |
| Radd excludes a spouse beside a fixed heir | wife, daughter / wife, mother | 1/8, 7/8 / 1/4, 3/4; the fixed heir tagged `radd` | the same shares, tagged `radd_later_scholars` |
| Distant-kin classes | son_of_daughter + daughter_of_daughter; son_of_daughter + maternal_grandfather + paternal_aunt; paternal_aunt + maternal_uncle | 2/3, 1/3; 1, 0, 0 (`nearer_distant_kin`); 2/3, 1/3 | refused |
| Regressions | akdariyya, mushtaraka (both sexes), grandfather + brother, as in UAE `ROWS` | the same as Maliki | the same |
| Refused facts | killing, mixed_religion, pregnancy, unknown_death_order = true | refusal, no numbers | — |

</intent-contract>

## Code Map

- `presets/ae/2025-04-15.toml`, `presets/ae/2025-04-15.checklist.toml`: templates for the layout, comments, inline citation tables and blocker notes.
- `presets/test_uae.py` (~900 lines): the template for `presets/test_algeria.py`. Copy its helpers, families, `ROWS`, file, checklist, row, bequest, citation, gate, `AppPathTests`, currency and budget tests. Swap `ae`→`dz`, the version, the statute id, AED→DZD, art. 179→169–172, and art. 233/236→167. Drop what is UAE-only, such as the art. 239/240 citation tests: here akdariyya and mushtaraka are Maliki gaps citing art. 222.
- `engine/tests/test_bequest.py:37` `doc(...)` and `:58` `filled(...)`: the family builders. `engine/bequest.py`: the exclusion reasons `ancestor`, `heir` and `depth`, and a `daughter` heading a branch with `line = 'daughter'`.
- `engine/rule_set.py:16-41`: `RULE_SCHEMA` and `BEQUEST_SCHEMA` (a depth is an int ≥ 1 or `"unlimited"`). `SETTING_SCHEMA` / `COUNTRY_SETTING_DEFAULTS` at `:43-60`.
- `presets/registry.py:62-125`: `citation_problems` / `_gate_failures`. A gap value must equal the School's, and a bequest key cannot be gap-cited. `REQUIRED_TOPICS` is at `:20`.
- `engine/tests/test_jordan_uae_algeria_rules.py:24,33-34,45,52`: the `DZ` matrix rows already match these values. Do not edit it.
- `i18n/terms/{ar,en,fr}.json`:
  - add `statute.dz_family_code_84_11` after `statute.ae_personal_status_41_2024` (en `:101`);
  - add `preset.dz.notice` after `preset.ae.notice` (en `:1036`).
- `i18n/tests.py:46-52`: the statute list and the `preset.{c}.notice` tuple (add `'dz'`). `PresetNoticeCoverageTests` (`:55`) fails until every locale has `preset.dz.notice`, because it scans the `presets/` directories.
- `web/src/i18n/validate.ts:71-74`: add the statute key and `"dz"` to the notice ids.
- `web/src/i18n/validate.test.ts:67-69`: add the new keys as 17.3 did. Regenerate `web/src/i18n/catalog.generated.ts` with `npm run i18n`.
- `presets/README.md`:
  - the Algeria matrix rows `:55` and `:61`: settled, citing arts. 169 and 167;
  - an `## Algeria` section after `## UAE` (`:95`).
- `_bmad-output/implementation-artifacts/deferred-work.md`: a `## Story 17.4 (Algeria preset)` section, after the 17.3 one (at about `:1075`).
- `_bmad-output/implementation-artifacts/epic-12-copy-review-checklist.md`: the pending copy counts, as 17.2 changed them.
- `i18n/currencies.json` already lists DZD, and `presentation/countries.py:11` names the country through Babel's territory `DZ`, so neither changes.

## Tasks & Acceptance

**Execution:**
- `presets/dz/2005-02-27.toml`: the version file, as set out in Boundaries.
- `presets/dz/2005-02-27.checklist.toml`: the unregistered checklist, with every blocker.
- `i18n/terms/{ar,en,fr}.json`, `i18n/tests.py`, `web/src/i18n/validate.ts`, `web/src/i18n/validate.test.ts`, and the regenerated `web/src/i18n/catalog.generated.ts`: the statute name and the notice, pending, and required in both validators.
- `presets/test_algeria.py` (new). Its module docstring says that every expectation is derived from the digest, is not a published example, and is checked at go-live. It contains:
  - file tests:
    - the exact rules, with `bequest_daughter_line_depth` the integer 1;
    - empty settings, the citations, Beta and `checked_on`;
    - the gap provision art. 222;
    - comments that record the Maliki assumption, the date source and the daughters'-line reading;
  - checklist tests: unregistered, no checks, and exactly the blocker ids above;
  - every I/O row with its Maliki comparison. The wife-alone, distant-kin, radd and both-lines rows also run in reversed entry order;
  - a test that the single status `died_before_or_with` (a death before or *with* the grandparent) opens tanzil;
  - the bequest proof:
    - the `daughter` and `son` branches, the hypothetical and capped values, and the exclusion reasons;
    - steps citing art. 169/170 in ar/en/fr;
  - the deciding rules citing art. 167 in ar/en/fr on the wife-alone and distant-kin rows, and a Maliki-gap heir (akdariyya) giving the gap text with art. 222;
  - gate tests: the repo lists nothing and has no problems, and a registered copy with no checks names its failures;
  - the app path through `eligible_registry`, as in `test_uae.py`:
    - the presets list with Beta in every locale;
    - the served `preset.dz.notice` in every locale;
    - the same per-person fractions in every locale for the daughter's-line family, checked per row with `RenderedReport`;
    - save, reopen and share keep `dz@2005-02-27`;
    - draft and shared PDF HTML;
    - the implicit DZD currency;
    - refused facts giving no numbers and a 409 PDF;
    - no names or answer values in the logs;
  - an engine budget under 200 ms per matrix family, and the 50-heir preview p95 under 1 s, pinned to `dz`.
- `presets/README.md`: the Algeria section and its matrix rows.
- `_bmad-output/implementation-artifacts/deferred-work.md`: a 17.4 section covering:
  - the pending statute name and notice;
  - decision 932349;
  - the unmodelled art. 172 condition.
- `epic-12-copy-review-checklist.md`: the pending counts.

**Acceptance Criteria:**
- Given the merged repo, when the production registry loads, then `dz` is neither listed nor resolvable, `problems` is empty, and `presets/dz/2005-02-27.toml` parses with the rules above.
- Given a temp registry where a synthetic checklist passes the gate, when the daughter's-line family is pinned to `dz@2005-02-27` in each of ar, en and fr, then:
  - the preview and the draft PDF HTML show the same exact per-person shares, the bequest citing art. 169, Beta, the pin and the Algeria notice;
  - save, reopen and share keep the pin.
- Given any School, compare, `sa`, `lb`, `eg`, `ma`, `jo`, `ae`, `zz` or `zy` case, when it is calculated, then the result is unchanged, and the existing suites pass with no expectation edited.

## Spec Change Log

## Review Triage Log

### 2026-12-20 — Review pass
- Reviewers: one combined read-only codex call (tier deep, 91 kB diff) covering blind-hunter, edge-case-hunter, verification-gap, intent-alignment and cross-story-contract. The cross-story-contract layer found no contract shape changed. Every patch is in 1 file (`presets/test_algeria.py`), so the patches went to codex (tier standard), and the parent ran the tests. Before review, the parent removed two stray SQLite files (`default_1.sqlite3`, `default_2.sqlite3`) that the implementer's SQLite test run left behind, and re-ran verification on Postgres.
- verdicts: 30 findings — high 0, medium 4, low 19, false 6, maybe-false 1 (blind 14, edge 8, verification-gap 4, intent-alignment 4, cross-story-contract 0)
- findings:
  - `[low]` `[reject]` blind: the version id uses an ordinance date from general knowledge — this is spec-directed (Boundaries) and follows the Morocco precedent of an agent-chosen date. The `effective-date-2005-02-27` blocker confirms it, and under the immutability rule a correction is a new version file. The version is unregistered.
  - `[low]` `[reject]` blind: daughter-line depth 1 is inferred while decision 932349 is unavailable — the AC requires the value from retrieved text. Arts. 169/172 are that text, the 17.1 matrix records 1, and the holding is an open blocker. With the current vocabulary, depth 1 and unlimited give the same results.
  - `[low]` `[reject]` blind: the art. 172 inherited-from-parent condition is not modelled — no production user can see it (the version is unregistered, and the `art-172-inherited-from-parent-condition` blocker stops go-live). The fix needs a new fact question, which the spec forbids. It is recorded in deferred-work.md.
  - `[low]` `[reject]` blind: obligatory-first is cited to art. 170 though the retrieved text does not state the order — `presets/registry.py` forbids a gap citation on a bequest key, so some statute article must be cited. The `competing-bequests-order` blocker records that the order is unconfirmed.
  - `[low]` `[reject]` blind: ranked distant kin is cited to art. 167 though the class order was not retrieved — art. 167's paraphrase names the dhawi al-arham, a Maliki gap is impossible (Maliki is `refused`), and the `art-167-radd-and-distant-kin` blocker covers the order.
  - `[low]` `[reject]` blind: unlimited son-line depth is cited to art. 169 though it rests on commentary — a bequest key needs a statute citation, and the `son-line-depth-commentary` blocker records the basis.
  - `[maybe-false]` `[defer]` blind: the notice's "not settled" may be untrue — the digest says one study reports decision 932349 settled the question, with the direction unknown. Retrieving the holding would settle it (if true: medium). Deferred in the frontmatter. The copy is pending owner review, which is a go-live blocker.
  - `[low]` `[patch]` blind: the status subtest never uses its `status` variable — the dead loop was removed, and the single `died_before_or_with` assertion was kept.
  - `[low]` `[reject]` blind: the daughter-line tests cannot tell depth 1 from unlimited — the vocabulary ends at the daughter's children, so no family can tell them apart. The checklist records this (`daughter-line-depth-vocabulary`).
  - `[low]` `[reject]` blind: the competing test has the same shares as the capped baseline — under `proportional` the shares differ, so the test does tell `obligatory_first` apart (the 17.3 precedent).
  - `[low]` `[patch]` blind: the gate test requires the whole production registry to be empty — it now asserts only that `dz` is not among the production choices.
  - `[false]` `[reject]` blind: the synthetic passing checklist removes every blocker — that is how a gate-passing version is simulated. The real checklist must not pass until its blockers close with sources, which is the intended behaviour.
  - `[low]` `[patch]` blind: the privacy test checks `sunni` and one question id only — this has the same root cause as the verification-gap logging finding below, and the same fix.
  - `[low]` `[patch]` blind: three test names say `ae`/`aed`, and the 50-heir comment describes a deceased son — the names were renamed to `dz`/`dzd`, and the comment was fixed.
  - `[low]` `[reject]` edge: art. 172 condition — same as the blind art. 172 row.
  - `[false]` `[reject]` edge: a clock earlier than the synthetic 2026-11-30 checks — the run date is 2026-12-20, CI clocks do not run backwards (the 17.2/17.3 precedent).
  - `[low]` `[patch]` edge: the gate test breaks if another country goes live — same fix as the blind gate row.
  - `[false]` `[reject]` edge: duplicate rows are dropped silently — `by_relationship` asserts `len(found) == len(rows)` (`presets/test_algeria.py:704`), and the Django runner does not run with `-O`.
  - `[low]` `[reject]` edge: a refused preview could keep bequest or table numbers — the shared refusal presentation is covered by the generic api and presentation suites. There is no dz-specific path (the 17.2/17.3 precedent).
  - `[low]` `[reject]` edge: the 50-heir benchmark could pass with a zero bequest — with 24 sons, 24 daughters and a deceased daughter, the branch share is positive by construction, and `shown.bequest` is asserted present. A positivity guard adds nothing users or developers would meet.
  - `[low]` `[patch]` edge: the engine budget omits the great-grandson family — the family was added to `timed_families()`.
  - `[false]` `[reject]` edge: validate.test.ts edits an existing expectation — the spec's Code Map directs adding the new required keys there. The AC's "no expectation edited" covers the result suites (School, compare and preset cases), and those are unedited.
  - `[medium]` `[patch]` verification-gap: no test ties the exclusion step to art. 171 — a citation test now presents `daughters_son_is_heir()` and checks the exclusion step's localized art. 171 source in ar/en/fr.
  - `[medium]` `[patch]` verification-gap: the obligatory-bequest prompt never offers Algeria in a test — the school-switch test now asserts the Maliki preview offers `dz@2005-02-27` for the daughter's-line family, and a counterexample checks it is not offered when the daughter's son already inherits.
  - `[medium]` `[patch]` verification-gap: DZD is not checked through save, share and the report — a lifted-writer round-trip now checks the preview basis, the reopened case, the shared result and the draft report heading.
  - `[medium]` `[patch]` verification-gap: the logging test does not establish that answer values are absent — `sunni` was dropped, and a distinctive nonzero offset plus every question id and the name are asserted absent from the log lines and the record extras.
  - `[low]` `[reject]` intent-alignment: the effective date is unverified while the epic says "verified effective date" — same as the blind version-date row. No date can be verified without the owner, and a blocker holds go-live.
  - `[false]` `[reject]` intent-alignment: no heir is refused rather than computed as the treasury — epic-17-context says no-heir outcomes go through Story 14.7 facts or refusals, never defaults. `no_heirs_unsupported` is that refusal.
  - `[false]` `[reject]` intent-alignment: death "before" and "with" are not told apart at input — the family model has one status, `died_before_or_with`, for both, which is the AC's "a death with the grandparent is treated as tanzil".
  - `[low]` `[reject]` intent-alignment: the PDF is checked as HTML, and the executable data commits to choices the checklist marks unconfirmed — WeasyPrint is missing on this host (the real-PDF tests are skipped, the 17.3 precedent). The concrete choices are required for the engine to run at all, and each one has an open blocker.

## Design Notes

The daughters' line is "set from retrieved text": art. 172's "from their father or their mother" means a predeceased *daughter* can head a branch. "أحفاد" (grandchildren) gives depth 1, which the 17.1 matrix already records. Because the vocabulary stops at `son_of_daughter`/`daughter_of_daughter`, depth 1 and `unlimited` give the same results today. The integer still records the textual reading. The notice says the question is unsettled because the holding is still unretrieved.

The AC contrast "a wife alone with a daughter's son differs from Maliki's treasury outcome" shows up on the engine in two ways:
- for wife + son_of_daughter, Algeria gives 1/4 and 3/4, while the engine's Maliki refuses `distant_kin_unsupported`;
- for a wife alone, Algeria gives 1 by spouse radd, while Maliki leaves 3/4 unallocated (the treasury).

Assert both.

## Verification

**Commands:**
- `uv run python manage.py test presets i18n presentation reports engine calc.test_engine_parity api.test_country_basis api.test_estate_currency --noinput --keepdb --parallel 2 --exclude-tag slow` -- expected: all pass.
- `uv run python scripts/check_preset_immutability.py HEAD` -- expected: exit 0.
- `cd web && npm run i18n && npx tsc --noEmit -p . && npm test` -- expected: pass.

## Auto Run Result

Status: done

**Summary:** Algeria is now a versioned Country law, `dz@2005-02-27` (Family Code, Law 84-11 as amended in 2005).
- It is data only, with no engine, presentation or contract change.
- It is off in production: the checklist is unregistered with 14 open blockers.
- Maliki fills the gaps under art. 222. That is an assumption, and a blocker confirms it.
- The preset applies:
  - tanzil per arts. 169-172: a death before or with the grandparent, the parent's share, a 1/3 cap shared across branches, 2:1, credit and top-up, excluded if an heir, before voluntary bequests;
  - the son's line at any depth (commentary; a blocker);
  - the daughter's line at the integer depth 1, set only from the retrieved arts. 169 ("أحفاد") and 172 ("from their father or their mother");
  - radd reaching a spouse only when no other heir remains (`spouse_radd = "last"`, art. 167);
  - ranked distant kin.
- No heir (the treasury) is refused as `no_heirs_unsupported`.
- Decision 932349's holding is not retrieved and is a go-live blocker. The art. 172 inherited-from-parent condition is not modelled (a blocker).
- The version date 2005-02-27 (Ordinance 05-02) comes from the agent's general knowledge, not the research digest. A blocker confirms it.
- The statute name and `preset.dz.notice` are AI-drafted, pending review, in ar/en/fr. Every expectation is labelled as derived from the digest.

**Files changed:**
- `presets/dz/2005-02-27.toml`, `presets/dz/2005-02-27.checklist.toml`: the immutable version and the unregistered checklist with 14 open blockers.
- `presets/test_algeria.py` (new, 53 tests): file, checklist, rule-row, bequest-row, citation, gate, app-path (temp registry), prompt, currency, privacy and budget tests on the real file.
- `i18n/terms/{ar,en,fr}.json`, `i18n/tests.py`, `web/src/i18n/validate.ts`, `web/src/i18n/validate.test.ts`, `web/src/i18n/catalog.generated.ts`: `statute.dz_family_code_84_11` and `preset.dz.notice`, pending, required in both validators.
- `presets/README.md`: the Algeria section and its matrix rows.
- `_bmad-output/implementation-artifacts/deferred-work.md`, `epic-12-copy-review-checklist.md`: the 17.4 handoff (blockers, decision 932349, art. 172, pending copy) and the pending copy counts.

**Review:** 30 findings (medium 4, low 19, false 6, maybe-false 1), from one combined deep codex pass. No contract shape changed.
- **Patched:** 8 entries (4 medium, 4 low; 13 finding rows), applied by codex (tier standard, 1 file):
  - the exclusion step's art. 171 citation in ar/en/fr;
  - the Maliki obligatory-bequest prompt offering `dz`, plus the counterexample where the grandchild already inherits;
  - the DZD round-trip through save, reopen, share and the report heading;
  - log privacy for names, a nonzero offset, every question id and record extras;
  - the gate test scoped to `dz`;
  - the great-grandson family added to the budget;
  - the dead status loop removed;
  - the stale `ae`/`aed` names and a wrong comment fixed.
- **Deferred:** 1 maybe-false item: the notice's "not settled" may be untrue if decision 932349 settled the question. It is in the frontmatter, and owner review of the notice is a go-live blocker.
- **Rejected:** 13 low and 6 false, with reasons in the triage log:
  - the citations and the date are spec-directed, the registry forbids gap citations on bequest keys, and each has a blocker;
  - art. 172 cannot be reached while the version is unregistered;
  - depth 1 and unlimited give the same results under the current vocabulary;
  - the 17.2/17.3 precedents cover the clock, refusal and competing rows;
  - no-heir and the single before-or-with status follow the epic's sanctioned refusal and status model.

**Follow-up review recommended:** true, because four medium entries were patched. The unverified risk is the patched test code itself, added after review and never reviewed: the Maliki prompt assertions (the `bequest_prompt` body shape), the DZD report-heading round-trip, and the log-extras privacy capture. The real-PDF path for `dz` is also not exercised on this host, where WeasyPrint is missing.

**Verification:**
- `manage.py test presets i18n presentation reports engine calc.test_engine_parity api.test_country_basis api.test_estate_currency --keepdb --parallel 2 --exclude-tag slow` on Postgres: 916 OK after implementation, then 918 OK after the patches. 6 were skipped both times (the real-PDF tests). `presets.test_algeria` alone: 53 OK.
- `check_preset_immutability.py HEAD`: exit 0.
- `npm run i18n`: ok. `npx tsc --noEmit`: clean. `npm test`: 1146 pass, 0 fail.
- Matrix audit: every I/O row has a passing test in `presets/test_algeria.py`, and none is skipped.
- The implementer first ran the Django tests on SQLite because Postgres was down. The parent started Postgres, re-ran everything on Postgres, and deleted the two stray `default_{1,2}.sqlite3` files that run left behind.

**Residual risks:**
- Every Algerian article comes from a secondary source. The Official Journal portal returned 404. The owner must close 14 blockers before go-live, including the effective date, decision 932349, the Maliki default, arts. 167 and 171, and the art. 172 condition.
- The ar/fr statute name and notice need native and owner review, and the notice's "not settled" claim depends on decision 932349.
