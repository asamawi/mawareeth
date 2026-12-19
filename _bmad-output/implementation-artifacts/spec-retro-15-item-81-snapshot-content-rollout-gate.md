---
title: 'Snapshot content rollout gate: read first, write later, checked in CI'
type: 'chore'
created: '2026-12-13'
status: 'done'
route: 'oneshot'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Epic 15 added the `offsets` and `bequest_prompt_dismissal` snapshot features to both the reader and the writer in one release. With `SNAPSHOT_WRITE_EXTENDED=1` on the host, the master-merge deploy was refused by `release_check`'s rollback gate (retro P-4, item 13, sprint-status item 81), and it took a manual two-step `--rotate-config` rollout to ship. Nothing caught it before the merge.

**Approach:** (1) Read first, write later: a release adds the reader for a new relationship code or feature with the writer held back in code; a later release releases the writer. (2) CI check: `api/fixtures/snapshots/matrix.json` records the content each released image reads and writes, and the `snapshots` release gate (run by `release_check` in CI) fails when this code's full writer emits content the latest released image cannot read, or the latest released image writes content this code cannot read.

</frozen-after-approval>

## Implementation Notes

- Held content is refused on a persisting save like any other unsupported content (`unsupported_content`, nothing written), except the prompt dismissal, which `_prepare_save` already drops when `writer_content()` lacks it. The live session is unaffected.
- The matrix's content fields are added only to entries for images that are released (the active production slot); an entry added before its deploy would defeat the check. Entries without content fields are not checked for content.
- Files changed: `api/snapshots.py` (FEATURES, WRITER_HELD_*, `full_writer_content()`, generic persist check in `ensure_writable`), `api/fixtures/snapshots/matrix.json` (two released entries with content), `mawareeth/release_gates.py` (content check in `snapshots()`), `deploy/README.md`, `api/test_snapshots.py` (`ContentRolloutGateTests`, lineage-image assertion no longer assumes last entry).
- Review fixes: the gate now requires this code to read what every recorded image wrote (`content_gate` in `mawareeth/release_gates.py`); the save-time check is driven by `FEATURE_FIELDS`, and a test requires every feature in `FEATURES` to be in `FEATURE_FIELDS` or `SAVE_DROPPED_FEATURES`; the README explains the dropped dismissal and how to record an image's content from `/health/release/`.

## Review Triage Log

- Gate checked only the latest image's writes, not all stored snapshots: medium, patched (union over every recorded image).
- Per-feature save checks were hard-coded, so a newly held feature could still be saved: medium, patched (`FEATURE_FIELDS` plus a completeness test).
- Schema-1 backfill bypasses writer holds: false. A held code or feature is new in that release, so no schema-1 row written by an earlier image can carry it.
- README said held content is always refused, but a held dismissal is dropped: low, patched (doc).
- README did not say how to record an image's content: low, patched (doc: read the active slot's `/health/release/`, confirm `commit`).
