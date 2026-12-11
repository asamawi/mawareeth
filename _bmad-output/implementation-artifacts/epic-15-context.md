# Epic 15 Context: Obligatory bequest for grandchildren — Egypt and Morocco

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Add Egypt and Morocco as versioned Country laws and calculate the Obligatory bequest (*wasiyya wajiba*) for qualifying descendants whose parent died before or with the Deceased. Set aside the bequest before dividing the remaining estate, and show families what each beneficiary receives and which law governs it. Families viewing a School or compare result can choose an applicable live Country law when it would award these descendants a bequest.

## Stories

- Story 15.1: Shared bequest calculation
- Story 15.2: Death timing and offset facts
- Story 15.3: Separate bequest row and cited proof
- Story 15.4: Egypt preset and verified examples
- Story 15.5: Morocco preset and two-phase example
- Story 15.6: Country-law prompt on School results

## Requirements & Constraints

- Apply one aggregate cap of one third across qualifying branches and split eligible allocations two to one, male to female, within each group. Apply country rules for lineage depth, blocking within each branch, and excluding descendants who already inherit. Credit lifetime gifts and voluntary bequests to their recipients, top up only positive shortfalls, and apply the preset's rules for competing bequests. School, compare, Saudi Arabia and Lebanon calculations continue without a bequest.
- Distinguish confirmed zero from unknown. Request missing valuation, approval or other required facts and return a refusal for unsupported cases. Confirm each preset's valuation base and accounting order before activation. Exact fractions can be calculated without an estate amount when zero offsets are confirmed.
- Release requires dated owner checks against official text across the full preset, including documented lawful gaps, resolution of open blockers, and passing known-answer tests for the worked examples and each departure from the default School. Use the full families and allocations from Dar al-Ifta fatwa 8330 and the Moroccan commentary example associated with 49/960. The planning digests leave gaps in the family details and intermediate shares, including what the Moroccan fraction represents. Keep Beta until qualified review and recheck the reported Egypt constitutional challenge and Morocco reform by January 2027.
- Keep exact fractions deterministic across screen, PDF and API, with allocations conserving the estate, including any treasury or unallocated share. Keep the standard-family engine under 200 ms and Share preview p95 under one second for up to 50 heirs, including the prompt query.

## Technical Decisions

- Use one pure pre-distribution step driven by the resolved rule set. Versioned Family data carries stable person IDs, lineage edges, death status and recipient-attributed offsets. Use lineage to identify branches and apply blocking within the affected branch. Hypothetical estates are temporary calculations and consume no later-death slot. Return typed allocations and proof keys with exact reduced fractions that identify their stage base and original-estate equivalent.
- **Egypt.** Laws 77/1943 and 71/1946 use a two-pass method. Compute the hypothetical parent's share, apply the bequest rules, then recalculate inheritance on the remainder. Use Hanafi for gaps, spouse-last *radd*, four ranked distant-kin classes with 2:1 shares, and the grandfather's better of sharing or residue with a one-sixth floor. Verify art. 76 lineage limits, simultaneous-death scope and zero-residue heir status, and confirm priority and abatement under arts. 77–79.
- **Morocco.** Family Code 70-03 (2004), arts. 369–372, supports the son's line at any depth and the daughter's children at the first generation, subject to official-text verification. The commentary's two-phase method can model the hypothetical parent's succession, including a spouse, to establish the bequest before the final partition. Verify concurrent-bequest treatment under arts. 369 and 302. Use Maliki for gaps, no distant-kin inheritance, treasury last, configured grandfather options and equal *mushtaraka* sharing. Spouse-inclusive *radd* requires confirmation. Keep the two methods distinct unless sourced examples establish equivalence.
- Use immutable effective-date TOML presets under `presets/<iso2>/`. Record statute, article and check date or the documented default-School gap, with separate qualified-review metadata. The registry gates both production listing and execution. Country Basis pins the preset ID and version for saved, shared and PDF results. Persist facts, Basis and prompt dismissal through atomic server Case commands checked against the expected revision.

## UX & Interaction Patterns

- Capture offsets and death timing in the existing Interview edit and answer controls. Explain the estate amount expected before the automatic bequest deduction so families avoid deducting it twice. Use shared Arabic, English and French catalogs, 44px controls, labelled errors, keyboard and screen-reader support, visible focus, RTL and 320px/400% reflow in both colour modes.
- Show a separate cited bequest row with identifiable beneficiaries and no duplicate counting of the group total. Shared presentation keeps preview, Full results and PDF aligned and explains eligibility, method, cap, offsets, split and the inheritance remainder. Preserve the Basis, version, Beta and calculation-aid notice. When money is available, use half-up rounding and show any rounding adjustment on its own line.
- Place a non-blocking prompt after shares in preview and Full results without moving focus. On School or compare results, either death timing can qualify. Offer only current live presets whose completed result awards a positive bequest and changes per-person allocations. Selection explicitly changes Basis. “Not now” preserves the country-law link and persists for the Case until a family edit affects eligibility. Undo restores the earlier dismissal state.

## Cross-Story Dependencies

Epic 14 supplies supported relationships, preset loading and eligibility, Basis selection, citations and the required-facts/refusal flow. That builds on Epic 8's shared contracts and calculation core and Epic 11's results surfaces. Both presets use the shared bequest calculation, facts and presentation. The prompt offers each preset once it qualifies for production. Epic 17 reuses the shared step, and Epic 16 owns country-specific notices.
