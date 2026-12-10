# Epic 14 Context: Calculate under a country's law — Saudi Arabia and Lebanon

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Let users switch the Basis from Share preview or Full results from "compare the four Schools" to a live Country law, and get shares with statute citations, a Beta label, version stamps on saved, shared and PDF results, and honest refusals where a preset is silent. The epic ships the preset machinery (versioned TOML presets; rule switches for radd, distant kin, grandfather with siblings, mushtaraka, akdariyya; default School for gaps), the extended relationship list, the owner go-live gate, and the first two presets, which have no Obligatory bequest: Saudi Arabia (Hanbali default) and Lebanon (Sunni, with a sect question).

## Stories

- Story 14.1: Register immutable presets behind the owner go-live gate
- Story 14.2: Apply Country rule settings through the shared engine
- Story 14.3: Add the relationships reached by descendants and distant-kin rules
- Story 14.4: Change the Basis from Share preview and Full results
- Story 14.5: Cite Country rules in proof and draft PDF
- Story 14.6: Preserve pinned versions and offer explicit recalculation
- Story 14.7: Ask required Country facts and refuse uncovered rules
- Story 14.8: Deliver the Saudi Arabia preset with statute-backed tests
- Story 14.9: Deliver the Lebanon Sunni preset with a sect boundary

## Requirements & Constraints

- Country law is optional. A new Case starts on compare, with no Interview Basis step. A quiet "Calculate under a country's law" action sits in Share preview, its summary sheet and Full results, including incomplete and refused states.
- Choice-cards list only registry-eligible live versions, with name and version date, a Beta label and a "Back to all four Schools" action. Country name and date show even when shares match every School.
- Every rule used by a Country result must cite statute and article, or say "default School for gaps: {school}". A missing citation is a typed failure, never an uncited numeric result. The statutory fallback provision gives context only and is never presented as prescribing a fraction.
- Beta stays until a qualified reviewer's name and date are recorded in git. Owner statute approval alone does not remove Beta. Beta never waives an open go-live blocker.
- A preset is not selectable in production until every rule has an owner-checked official source (AI research and tests never count) and every [TO CONFIRM] point is resolved and recorded. Open Saudi blockers include apostasy and missing articles. Open Lebanon blockers include Council decision 46/2011 and later decisions, arts. 382–492, Ottoman provisions, miri land and mixed religion.
- Uncovered situations refuse with no numbers: pregnancy, unknown death order, killing, mixed religion, no heirs, Shia or non-Muslim Lebanese deceased, and unknown sect. A stale or partial result must never be shown, and refusal gives a Contact us path.
- Wording and dates rest on research: the Saudi effective date, PSL M/73 (2022) and Lebanon art. 242 (1962 law, amended by Law 177/2011) must be verified and never invented. Lebanon findings are re-checked by 2027-05 or on a Council change.
- Expectations for the SA/LB family fixtures are derived from research, not quoted. Never rewrite an approved School fixture to hide a difference. Lone-spouse radd for Lebanon is [TO CONFIRM].
- Performance: engine under 200 ms for standard families, preview p95 under 1 s up to 50 Heirs. No family data or religious facts in logs, metrics or diagnostics.
- Accessibility and i18n: ar/en/fr, RTL, light/dark, 320px and 400% zoom, 44px targets, bidi-isolated names and fractions, PDF glyph checks.

## Technical Decisions

- Presets are `presets/<iso2>/<YYYY-MM-DD>.toml`. Path, id and effective date must agree. The file holds id, version, default_school, every addendum §A setting and §E rule, default_currency, a citations map `{statute_id, article, checked_on}` or `gap_school`, and `reviewed_by` / `reviewed_on` (null means Beta). It has no display text (the catalog owns text).
- Immutability: a merged file is never edited or deleted, except for paired reviewed_by / reviewed_on changes. CI enforces this against the merge base. Number or citation fixes need a new version. Eligibility history lives in a version-controlled companion manifest or checklist [ASSUMPTION], not in the immutable files.
- The shell presets registry does file discovery and is the only authority on eligibility, for listing and execution in every consumer (UI, internal API, save/load, restore, future API/MCP/prefill). Current means the newest eligible version whose date is not in the future. A once-eligible pinned version always resolves, and an unavailable pin returns a typed error, never a substituted version or School. Unchecked fixtures run only in explicitly configured non-production environments.
- Reuse the Epic 8 foundation: `engine.parse_preset` produces an immutable RuleSet, and the Basis and preset schemas already exist. Do not add a parser, schema, table or migration. The engine stays pure and exact, with no preset-id branches or per-country engines. Country settings take precedence over the default School only where explicitly permitted. Only the SA/LB-required settings and existing School modes are enabled, and unsupported values refuse.
- Basis is `{kind:"compare"}`, `{kind:"school", school}` or `{kind:"country", preset_id, preset_version}`. The Country School is derived from the preset and never stored. Basis changes go through the existing revision-aware command with expected_revision. Results are never persisted, and no engine-version stamp is stored.
- Relationships are extended in the Family contracts and catalog (no new Family model): predeceased-child marker, son's-line descendants at any depth within Case limits, daughter's children, maternal grandfather, and the SA three-class and Hanafi distant-kin relationships. Stable codes and person ids are kept, and intermediate lineage is stored in existing schema-2 storage. Each code needs labels in every registered Locale through the Epic 8.5 validator. Predeceased people get no ordinary share, and no Obligatory bequest arithmetic is enabled (that is Epic 15).
- Required facts and refusals come as typed codes from the engine (Epic 8.4 queries) and are rendered by localized shell controls. There are no fiqh tables in the browser. Minimal eligibility facts (such as sect) persist as Case inputs and are re-evaluated per rule set and deceased/estate.
- Saudi settings: spouse-last radd, three-class equal-treatment tanzil, grandfather excludes siblings (so no akdariyya), no mushtaraka sharing, Hanbali default, no Obligatory bequest. Lebanon settings: Hanafi default, all arithmetic overrides off, no Obligatory bequest.
- Proof and PDF share one PresentedResult. The PDF header carries preset name, version date and Beta. The PDF does no independent arithmetic, and the disclaimer stays with no certified claim.
- Saved and share views resolve the stored pin. Recalculate is explicit only, with no GET or background mutation. Autosave must never change a pinned version. SavedCase changes only by explicit save with compare-and-swap. Active and rollback reader-writer round-trip tests must pass before Country writes are enabled.

## UX & Interaction Patterns

- The Country list replaces the current sheet's state (no stacked dialogs). Close or Escape returns to the opener. Empty or failed lists explain themselves without invented choices.
- Beta label ("Beta"/"تجريبي") comes with a nearby non-dismissible explanation. Use existing link, list, choice-card and Beta tokens, 2px checked borders and visible focus.
- Lebanon sect question: "Was the deceased Sunni?" with Sunni, Shia, another religion and unknown. Sunni continues. Shia explains that Ja'fari courts are not supported. Another religion explains the 1959 non-Muslim law. Unknown gives no numbers. There is no upfront Basis step.
- Refusals use the existing notice/alert treatment: plain, no blame, no new status colours. Family inputs stay editable, with a way back to comparison.
- Saved case: "A newer version exists. Recalculate?" with both dates. Declining keeps the pin. The shared-case-banner is read-only and shows preset name and date. Only an authorized owner gets the editable path, and other viewers get informational text.

## Cross-Story Dependencies

- Builds on Epic 8 (Basis and preset schemas, parse_preset and RuleSet, required-facts and refusal queries, catalog validator, schema-2 writers), Epic 9 (editor), Epic 10 (save, autosave and share) and Epic 11.1 (School-selection prompt, which must not be reimplemented).
- Order inside the epic: 14.1 registry and 14.2 engine first, then 14.3 relationships. 14.4 (UI), 14.5 (citations), 14.6 (pins) and 14.7 (facts and refusals) layer on top. The 14.8 Saudi and 14.9 Lebanon presets are delivered last and use all of the above, and 14.9 depends on the 14.7 sect question. Stories 14.1–14.7 use test-only presets.
- Hand-offs: later-country distant-kin classes go to Epics 15 and 17. Obligatory bequest goes to Epic 15. Country and civil notice publication goes to Epic 16. Later Locales are not in scope.
