---
title: 'Algeria launch fixes: blocked distant relative wording, numbered dead children'
type: 'bugfix'
created: '2026-12-26'
status: 'done'
baseline_commit: '91482fa8'
route: 'oneshot'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The proof says a distant relative is "Blocked by a nearer distant relative of the same class" even when the nearer relative is in another class, which is always so under the ranked-class rules. And two dead children entered without names are both called "Son" (or "Daughter") in the questions about them, so a visitor cannot tell which one is meant.

**Approach:** Drop "of the same class" from that text in all 8 languages, which is true in every case that uses it. Give an unnamed dead child the same number the family tree shows ("Son 2") wherever `bequestLabels` names them. No share, rule, code or contract changes; Algeria stays unregistered.

</frozen-after-approval>

## Implementation Notes

- One text serves both blocking cases in `engine/single.py` `distant_relative` (a lower class, or the same place at a nearer degree), so a second `blocked_by` code was not needed.
- `bequestLabels` reuses `heirLabels(numberingGroup(...))`, the grouping `rowLabels` and the tree already use, so all three show the same number.
- The translations stay `review: pending`. The Algeria checklist header still lists these two fixes; it was left alone because the owner asked for no checklist edits.

## Review Triage Log

Codex, one read-only pass, 2026-12-26.

- high, patched: `epic-12-proof-refusal-review-packet.md` held the old text, and `api/tests.py` fails on drift. Regenerated with `manage.py proof_review_packet`.
- low, patched: a name of only spaces gave an invisible label. It falls back to the relationship again, with a test.
- low, patched: the new test did not compare with the tree. It now checks the labels against `treeDescription(estateModel(...))` in all 8 languages.
- low, patched: the comment on `numberingGroup` said only living rows' labels are used.
- No finding: numbering, callers and memo dependencies, later estates, contracts, fixtures. French and Hindi read a little awkwardly but correctly; native review is pending for all 8.
