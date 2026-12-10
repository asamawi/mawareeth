---
title: 'Story 14.1: Register immutable presets behind the owner go-live gate'
type: 'feature'
created: '2026-12-05'
status: 'done'
baseline_revision: '91fac468921bcb1ce577294a779d0b5f6315e571'
review_loop_iteration: 0
followup_review_recommended: true
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-14-context.md'
warnings: ['oversized']
deferred: []
---

<intent-contract>

## Intent

**Problem:** Country presets have a schema (`engine.contracts.preset`) and a parser (`engine.parse_preset` → `RuleSet`), but nothing discovers preset files or decides which versions may be listed or executed. Every Basis resolver caller passes an empty preset map `{}`, so the go-live gate, Beta state and pin rules exist only on paper.

**Approach:** Add a shell `presets` package. It holds the version files (`presets/<iso2>/<YYYY-MM-DD>.toml`), a companion owner checklist per version (`<YYYY-MM-DD>.checklist.toml`, editable, never part of the immutable rule data) and one `registry` module. The registry discovers files, validates path/id/version agreement, feeds parsed TOML to the existing `engine.parse_preset` and is the only authority on eligibility for both listing and execution. Every existing `resolve_basis`/`basis_for_snapshot` caller reads its preset map from the registry. A CI script rejects edits or deletions of merged version files, except paired `reviewed_by`/`reviewed_on` changes. No real country preset ships in this story; production lists nothing.

## Boundaries & Constraints

**Always:**
- TOML reading (stdlib `tomllib`) and file I/O live in `presets/`, never in `engine/`. The parsed dict goes to `engine.parse_preset` unchanged; the registry adds no second parser or schema for rule data.
- Production eligibility of a version = its checklist says `registered = true` AND every gate check passes (see Design Notes). If a checklist says `registered = true` but a check fails, that is a registry problem, which the repo test turns into a CI failure. It is never a silent drop, so a once-eligible pin cannot disappear unnoticed.
- **Current** = the newest eligible version whose effective date is ≤ today. Listing returns only current versions. Resolution (execution) accepts any eligible version, including older ones, but never a future-dated one.
- An unavailable pin (unknown, malformed, ineligible, future, or a non-production fixture while fixtures are off) raises `ContractError('preset_unavailable', …)`. An id or date that does not parse raises `invalid_basis` (existing `parse_basis`). No caller substitutes a newer version or a School.
- Beta = `reviewed_by is None` (both review fields are null). Owner checks never clear Beta. Beta never makes an ineligible version eligible.
- Unchecked fixture presets under `presets/testing/<iso2>/` are discovered and treated as eligible without a checklist only when the setting `PRESETS_ALLOW_UNCHECKED` is true. Settings refuse that flag when `DJANGO_ENV=production` (`ImproperlyConfigured`, same pattern as DEBUG).

**Never:** no display text in preset or checklist files; no DB table, model or migration; no new engine rules or settings (that is 14.2); no UI or API listing endpoint (14.4); no real SA/LB preset (14.8/14.9); never count `evidence` other than `official` or `checked_by` other than `owner` as a passed check; never edit an immutable version file to record eligibility.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Eligible current | `xa/2026-01-01.toml` + complete checklist, `registered=true`, today ≥ date | listed in choices; resolves to RuleSet with preset_id/version | none |
| Newer eligible exists | xa 2026-01-01 and 2026-06-01 both eligible, today 2026-07-01 | choices list only 2026-06-01; pin 2026-01-01 still resolves | none |
| Future-dated | eligible version dated after today | not listed; pin does not resolve | `preset_unavailable` |
| Date boundary | eligible version dated exactly today | listed and resolves | none |
| Unchecked / not registered | checklist missing, or `registered=false` | not listed, not resolvable | `preset_unavailable` |
| Registered but failing a check | `registered=true`, open blocker or missing topic | not listed or resolvable; recorded in `registry.problems` | repo test fails |
| Malformed | path id ≠ file id, file date ≠ `version`, bad TOML, `parse_preset` rejects, stray file name | excluded; recorded in `problems` | `preset_unavailable` on resolve |
| Unknown / bad id | basis `preset_id='x1'` or version `2026-13-01` | — | `invalid_basis` |
| Fixture, flag off | `presets/testing/zz/…` | invisible | `preset_unavailable` |
| Fixture, flag on | same | listed and resolvable, Beta | none |
| Immutability CI | base has version file; head edits a rule / deletes it / sets only `reviewed_by` | script exits 1 naming the file | — |
| Immutability CI ok | head sets both review fields, or adds a new version file | exit 0 | — |

</intent-contract>

## Code Map

- `engine/contracts/preset.py` -- `parse_preset` contract: requires keys schema_version,id,version,default_school,default_currency,settings,rules,citations,reviewed_by,reviewed_on. Citation is `{statute_id,article,checked_on}` or `{gap_school}`. Read-only.
- `engine/rule_set.py` -- `RULE_SCHEMA` (5 rule keys), `SETTING_SCHEMA` (empty now; 14.2 extends it), `parse_preset(data)` → `RuleSet` with `preset_id`, `preset_version`, `default_currency`, `school`. Read-only; import the schemas for gate checks.
- `engine/contracts/basis.py:77-98` -- `resolve_basis(data, presets)` and `basis_for_snapshot(snapshot, presets)`: `presets` maps `(preset_id, version) -> default_school`; a miss raises `preset_unavailable`. Read-only; the registry supplies this map.
- `api/snapshots.py:56,93,111,127` -- four calls pass `{}`. Replace each with the registry map (`presets.registry.basis_presets()`).
- `calc/adapters.py:14` -- `basis_from_madhab` passes `{}`. Replace it too, so every door uses one source.
- `api/test_snapshots.py:199` -- existing test expecting `preset_unavailable` for `sa@2026-01-01`. It must still pass (production has no presets).
- `engine/tests/test_purity.py` -- engine purity gate; `engine/` must stay untouched by I/O.
- `mawareeth/settings.py:186-188` -- `IS_PRODUCTION`/DEBUG guard pattern for the new `PRESETS_ALLOW_UNCHECKED` setting.
- `.github/workflows/django.yml:74-93` -- django-tests job: shallow `actions/checkout`, then uv install, then "Engine purity gate". Insert the immutability step after it. Triggers: push to master, pull_request.
- `scripts/contract_fixtures_lock.py` -- precedent for a repo-level immutability script style (docstring, `main()`, exit codes).

## Tasks & Acceptance

**Execution:**
- `presets/__init__.py` -- new package docstring: preset version files, checklists and the shell registry (AD-17).
- `presets/registry.py` -- `PresetVersion` (frozen: id, version, rule_set, preset dict, beta, fixture flag), `Registry(root, testing_root=None, allow_unchecked=False)` with `problems` (tuple of `(path, reason)`), `choices(today)` (current versions sorted by id), `resolve(preset_id, version, today)` → `PresetVersion`, raising `ContractError('preset_unavailable')`, `basis_presets(today)` → `{(id, version): default_school}` of resolvable versions, plus module-level `default_registry()` (cached, built from `settings.BASE_DIR/'presets'` and `PRESETS_ALLOW_UNCHECKED`) and wrappers `choices()`, `resolve()`, `basis_presets()` using `django.utils.timezone.localdate()`. Implement discovery, path/id/date agreement and the gate checks in Design Notes. -- one authority for listing and execution.
- `presets/testing/zz/2026-01-01.toml` -- one unchecked fixture preset (hanbali default, SAR, all 5 rules cited as `gap_school = "hanbali"`, review fields omitted as TOML has no null: see Design Notes) for later stories' non-production use.
- `presets/README.md` -- short maintainer guide: file layout, checklist format, how a version goes live, Beta removal, immutability rule.
- `mawareeth/settings.py` -- add `PRESETS_ALLOW_UNCHECKED = config(..., default=False, cast=bool)`. Raise `ImproperlyConfigured` when it is true under production.
- `api/snapshots.py`, `calc/adapters.py` -- replace the `{}` preset maps with `basis_presets()` from the registry (import lazily if needed to avoid import cycles).
- `scripts/check_preset_immutability.py` -- `python scripts/check_preset_immutability.py <base-ref>`: for each `presets/<iso2>/<YYYY-MM-DD>.toml` in `git ls-tree -r <base-ref>`, it fails if the file is missing at HEAD's working tree, or if its parsed TOML differs from the base in anything other than `reviewed_by`/`reviewed_on`. It also fails if those two do not end up both set or both absent/null. New files and checklist files are free. It prints each violation and exits 1, otherwise exits 0. Paths under `presets/testing/` are exempt.
- `.github/workflows/django.yml` -- step "Preset version immutability" in django-tests: when the base sha (`github.event.pull_request.base.sha || github.event.before`) is non-empty and not all zeros, it runs `git fetch --depth=1 origin <sha>` and then `python scripts/check_preset_immutability.py <sha>`.
- `presets/tests.py` -- Django `SimpleTestCase`s over temp-dir roots built per test (write TOML text). They cover every I/O-matrix row, each gate check failing on its own (missing topic, non-owner or non-official evidence, gap_school ≠ default_school, gap rule without fallback check, open blocker, closed blocker without source/date/citation, uncited rule key), historical-pin retention, choices/resolution bypass attempts (`resolve` of an ineligible version listed nowhere), and the settings production guard. Add a repo test asserting the real `presets/` root has no `problems`, and one asserting the immutability script against a temp git repo (edit rule → 1, paired review set → 0, single review field → 1, delete → 1, new file → 0).

**Acceptance Criteria:**
- Given production settings and the real repo, when `basis_presets()` or `choices()` is called, then each is empty and the existing `api.test_snapshots` Country-basis case still returns `preset_unavailable`.
- Given an eligible test version and its RuleSet, when it is resolved through the registry, then `rule_set.preset_id`/`preset_version` match the file and `default_currency`/`school` come from `engine.parse_preset`, and `engine/` has no new imports (purity gate passes).
- Given `PRESETS_ALLOW_UNCHECKED=true` with `DJANGO_ENV=production`, when settings load, then `ImproperlyConfigured` is raised.
- Given a PR that edits a rule value in a merged version file, when Django CI runs, then the immutability step fails.

## Design Notes

TOML has no null. An absent `reviewed_by`/`reviewed_on` key means null: the registry adds `None` for absent review keys before calling `parse_preset`, and all other keys pass through as-is. `schema_version` comes from the file (current preset contract version, see `engine/contracts/codes.py` `CONTRACT_VERSIONS`).

Checklist (`presets/<iso2>/<date>.checklist.toml`):
```toml
registered = true
[[checks]]           # one per rule key, setting key and required topic
key = "radd_position"; source = "Personal Status Law M/73"; article = "231"
evidence = "official"; checked_by = "owner"; outcome = "approved"   # or "gap_fallback" for gap_school rules
checked_on = 2026-11-20
[[blockers]]         # every [TO CONFIRM] point
id = "apostasy"; status = "closed"; source = "..."; resolved_on = 2026-11-21; citation = "radd_position"
```
Gate (all required for eligibility): every `RULE_SCHEMA` and `SETTING_SCHEMA` key is cited in the version file, either with a statute citation or with `gap_school` equal to `default_school`. Every such key has a passed check: `evidence="official"`, `checked_by="owner"`, `checked_on` a date ≤ today, outcome `approved` for statute citations and `gap_fallback` for gap ones. The required topics `unborn_child`, `simultaneous_deaths`, `killer_bar`, `apostate_bar`, `difference_of_religion` and `no_heir_outcome` each have a passed check (outcome `approved`). Every blocker is `closed` with `source`, `resolved_on` and a `citation` key that has a statute citation in the version file. A malformed checklist is a problem, not a pass.

## Verification

**Commands:**
- `uv run python -m unittest engine.tests.test_purity` -- expected: OK
- `uv run python manage.py test presets api.test_snapshots calc.test_engine_parity --noinput --keepdb --parallel 2 --exclude-tag slow` -- expected: all pass
- `uv run python manage.py check` -- expected: no issues

## Review Triage Log

### 2026-12-05 — Review pass
- Reviewers: one combined read-only codex call (tier standard) covering blind-hunter, edge-case-hunter, verification-gap, intent-alignment and cross-story-contract. No fallback was needed.
- verdicts: 42 findings — high 0, medium 21, low 15, false 1, maybe-false 0 (5 descriptive/duplicate rows graded with their group)
- findings:
  - `[false]` `[reject]` blind: eligible preset rule overrides never reach calculation. calc/adapters builds School/Compare only, and Country calculation is story 14.2/14.4. No Country calculation path exists for this map to feed.
  - `[low]` `[patch]` blind: blocker `citation` array/table raises TypeError in every snapshot read. Citation is now looked up only when it is a str; otherwise the gate fails.
  - `[medium]` `[patch]` blind: closed blocker with future `resolved_on` passes. Now requires `resolved_on <= today`.
  - `[medium]` `[patch]` blind: an older approval masks a later conflicting owner outcome. The latest dated owner+official check per key now decides.
  - `[medium]` `[patch]` blind: deleting a checklist or setting `registered=false` silently drops once-eligible pins. The immutability script now fails unless a checklist that is registered at base stays registered at head.
  - `[low]` `[reject]` blind: reviewer name can change without its date while both stay set. Correcting a recorded name is a legitimate paired-field edit, git records it, and no number changes.
  - `[low]` `[reject]` blind: real-repo test asserts an empty production list. That is the intended state until 14.8/14.9 register real presets, which update the test.
  - `[low]` `[reject]` blind: dict equality treats 1/1.0/true as equal in the immutability check. Engine contract validation (`boolean`/`integer`) already rejects the swapped type, so the file becomes a registry problem and the repo test fails CI. A type-tagged comparison adds complexity for an unlikely edit.
  - `[low]` `[reject]` blind: `PresetVersion.preset` is a mutable dict. No caller mutates it, and freezing adds complexity.
  - `[low]` `[patch]` edge: unhashable blocker citation (same root as blind row 2). Patched as above.
  - `[medium]` `[patch]` edge: future blocker resolution date (same as blind row 3). Patched as above.
  - `[medium]` `[patch]` edge: conflicting owner outcomes (same as blind row 4). Patched as above.
  - `[medium]` `[patch]` edge: a gap-cited key could override the default School's value. Gap-cited rule values must now equal `school_rule_set(default_school)`.
  - `[low]` `[patch]` edge: a statute citation's own `checked_on` in the future passes. Now requires `<= today`.
  - `[low]` `[reject]` edge: a Ja'fari-default preset could be registered. No such preset is planned in this epic, and the guard would protect state not shown to be reachable.
  - `[low]` `[reject]` edge: directory becomes unreadable mid-scan. A deploy-time filesystem race inside the image; not worth a guard.
  - `[low]` `[reject]` edge: mutable cached preset dict (same as blind row 9).
  - `[medium]` `[patch]` edge: v1 decode drops an eligible Country pin to its School. The new `_refuse_country` in api/snapshots.py raises `unsupported_content` after successful resolution in decode v1/v2 and encode_v2. Unavailable pins still raise `preset_unavailable` first.
  - `[medium]` `[patch]` edge: v2 round trip emits a School basis for a Country pin. Same patch.
  - `[medium]` `[patch]` edge: backfill loses the explicit Basis. Same patch (encode/decode refuse, so lossless_v1 returns None).
  - `[low]` `[reject]` edge (claim): immutability type equality (same as blind row 8).
  - `[low]` `[patch]` edge (claim): blocker-field tests not isolated. Added isolated cases for missing source, resolved_on and citation, a future resolved_on, and array/table citations, each with statute citations.
  - `[medium]` `[patch]` verification-gap: no positive Country test at the snapshot encoder. Added an api/test_snapshots test with an eligible pin, asserting `unsupported_content` for decode v1/v2 and encode_v2.
  - `[medium]` `[patch]` verification-gap: historical pins not asserted in `basis_presets`. The two-version test now asserts the older pin is in the map.
  - `[medium]` `[patch]` verification-gap: Django wrappers untested with the flag on. Added an override_settings test that clears the cache and shows `zz@2026-01-01` through choices/resolve/basis_presets.
  - `[medium]` `[patch]` verification-gap other: schema-2 decode fails its own round trip for an eligible pin. Snapshot refusal patch.
  - `[low]` `[patch]` verification-gap other: blocker citation TypeError (same as blind row 2).
  - `[low]` `[reject]` verification-gap other: true→1 passes the immutability check (same as blind row 8).
  - `[medium]` `[patch]` intent-alignment: historical/pinned Country Cases are not exercised through save/load/restore. Snapshot refusal patch plus tests. Carrying pins through sessions is story 14.6.
  - `[medium]` `[patch]` cross-story: schema-2 decoder rejects its own Country output. Snapshot refusal patch.
  - `[medium]` `[patch]` cross-story: live session reader reads an eligible v1 Country pin as a School. Snapshot refusal patch.
  - `[medium]` `[patch]` cross-story: saved-case list shows a v1 Country row as a School row. The snapshot refusal patch now omits it as unsupported.
  - `[medium]` `[patch]` cross-story: saved-case open discards the pin, or returns 400. It now refuses consistently with `unsupported_content`.
  - `[medium]` `[patch]` cross-story: shared view/PDF serves School output for a v1 Country pin. Snapshot refusal patch.
  - `[medium]` `[patch]` cross-story: received view/PDF serves School output. Snapshot refusal patch.
  - `[medium]` `[patch]` cross-story: save writes a School snapshot after loading a Country pin. Loading is now refused.
  - `[low]` `[patch]` cross-story: backfill counts an eligible Country v1 row as malformed. Same patch; it is still skipped, now by an explicit refusal.
  - `[low]` `[reject]` cross-story: Undo restore returns invalid_snapshot for a Country v1 snapshot. Refusal is the correct behaviour until 14.6, and sessions never hold a Country Basis.
  - `[low]` `[reject]` cross-story: release gate has no Country fixture. Country writes are not enabled (AD-20), and 14.6 owns the reader/writer matrix.
  - `[medium]` `[patch]` cross-story: restore_check passes a v1 Country row after losing its pin. Decode now refuses it.
  - `[medium]` `[patch]` cross-story: untested eligible v1 Country input. Covered by the new api/test_snapshots test.
  - `[medium]` `[patch]` cross-story: untested eligible v2 Country output/read. Covered by the new api/test_snapshots test.

## Auto Run Result

Status: done

**Summary:** Added the shell `presets` package with one registry. It discovers `presets/<iso2>/<YYYY-MM-DD>.toml` with its owner checklist, checks that path, id and version agree, and feeds parsed TOML to `engine.parse_preset`. It is the only authority for listing (current = newest eligible, not future) and for execution (any eligible pin). Unavailable pins get typed `preset_unavailable` errors. The owner go-live gate covers every rule/setting citation, the six required topics and closed blockers. Beta = null review metadata. Non-production unchecked fixtures sit behind `PRESETS_ALLOW_UNCHECKED`, which settings refuse in production. A CI script and workflow step reject edits or deletions of merged version files, except paired review fields, and also the unregistering of registered checklists. Every Basis resolver caller now uses the registry map. Snapshot readers refuse eligible Country pins (`unsupported_content`) rather than reducing them to a School until story 14.6. No real preset ships; production lists nothing.

**Files changed:**
- `presets/__init__.py`, `presets/registry.py` — registry, discovery, gate, wrappers.
- `presets/testing/zz/2026-01-01.toml` — unchecked non-production fixture preset.
- `presets/README.md` — maintainer guide.
- `presets/tests.py` — registry, gate, settings-guard and immutability-script tests.
- `scripts/check_preset_immutability.py` — merge-base immutability check.
- `.github/workflows/django.yml` — "Preset version immutability" step.
- `mawareeth/settings.py` — `PRESETS_ALLOW_UNCHECKED` with production guard.
- `api/snapshots.py`, `calc/adapters.py` — registry map replaces `{}`; Country pins are refused in snapshots.
- `api/test_snapshots.py` — eligible-pin refusal test.

**Review findings breakdown:** 42 findings. Patched: 31 rows in 9 root-cause groups (21 medium, 10 low by row). Deferred: none. Rejected: 11 (1 false, 10 low with reasons above).

**Follow-up review recommended:** true. Two or more medium entries were patched. The specific unverified risks are (a) the snapshot-level refusal of eligible Country pins, which lists, opens and shares now treat as unsupported, and which 14.6 must replace rather than layer on, and (b) the "latest owner check per key decides" semantics, which no owner has used against a real checklist yet. Patched counts by entry verdict: medium 6 groups, low 3 groups.

**Verification:** `uv run python -m unittest engine.tests.test_purity` OK. `manage.py check` reported no issues. `manage.py test presets api.test_snapshots calc.test_engine_parity mawareeth --keepdb --parallel 2 --exclude-tag slow` ran 171 tests, OK (2 skipped), on local Postgres 18 (started with pg_ctl). The matrix audit found every I/O row covered by a passing test in presets/tests.py.

**Residual risks:** The CI immutability step (shallow `git fetch --depth=1 origin <sha>`) has not run on GitHub yet. The full calc+api suite was not run here (the driver runs it per batch).
