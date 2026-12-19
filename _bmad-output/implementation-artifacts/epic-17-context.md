# Epic 17 Context: Jordan, UAE and Algeria presets

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Let users in Jordan, the UAE and Algeria calculate under their Country law. Each preset is pure data on the shared engine and goes live only through the owner-run go-live gate. Everything unverified stays a recorded blocker, so no preset presents uncertain law as settled.

## Stories

- Story 17.1: Add the radd, distant-kin and parent's-share settings Jordan, the UAE and Algeria need
- Story 17.2: Deliver the Jordan preset with statute-backed tests
- Story 17.3: Deliver the UAE preset with statute-backed tests
- Story 17.4: Deliver the Algeria preset with a configurable daughters' line

## Requirements & Constraints

- Each preset must carry a cited, checked rule for every setting. A rule left to the default School cites that School as a gap reference instead. Never invent a checked_on date, effective date or reviewer. Reviewer fields stay null, so the version stays Beta.
- A preset is unavailable in every consumer until every article is owner-checked and each [TO CONFIRM] blocker is closed. Beta never waives a blocker.
- Per-country settings (derived from research digests, medium to low confidence):
  - **Jordan:** Personal Status Law 15/2019, Hanafi gap school. Obligatory bequest for the son's line only, at any depth. Cap 1/3, 2:1 split, gift offset and top-up, excluded if the grandchild already inherits. Radd excludes spouses, and a lone spouse takes the remainder ahead of distant kin. Four-class 2:1 distant kin. Grandfather takes the better of sharing or residue, with a 1/6 floor. Mushtaraka shares. The daughter's line gets no bequest. Blockers: article numbering against the Official Gazette, the apostate-inherits wording (art. 281(c)), the art. 279(b) wording, and the lone-spouse radd ordering.
  - **UAE:** Federal Decree-Law 41/2024, Maliki gap school (assumption, the statute names only "Islamic Sharia"). Bequest for sons' and daughters' children at any depth, with the same cap, split, exclusion and offset. Radd excludes spouses. Distant kin inherit beside a sole spouse (husband alone with a daughter's son gives 1/2 and 1/2). Akdariyya follows art. 239. No heir means charitable waqf. Simultaneous deaths give no mutual inheritance. An unborn child's reserve needs a medical report. Blockers: the mushtaraka split (art. 240), the grandfather article, the art. 179 offset wording and the Maliki default. All articles come from an unofficial translation.
  - **Algeria:** Family Code (Law 84-11 as amended 2005), Maliki gap school (assumption). Tanzil covers deaths before or with the grandparent. Cap 1/3, 2:1. Radd excludes spouses unless no other heir exists. Distant kin inherit. No heir means treasury. The daughters' line is unsettled, and the holding of Supreme Court decision 932349 was not retrieved. That holding is a go-live blocker, and `daughter_line_depth` is set only from retrieved text, never guessed. Excluded-if-heir is unconfirmed. The offset wording, grandfather, mushtaraka and akdariyya are all [TO CONFIRM].
- Fixtures are derived from the digests, labelled as derived (no published worked examples exist), and checked at go-live. Settings that match the gap School get regression tests only.
- UAE notice source text is "Non-Muslims may follow a separate civil law." Non-Muslim estates and home-country-law elections are refused with a localized reason and no shares. The notice is never filtered by visitor location and never activates the preset.
- Jordan and Algeria notices are AI-drafted in every registered Locale, with review status recorded and no certified or court-approved claim. Notices live in the catalog, outside the TOML.
- Engine stays pure and exact, with entry-order independence, conservation including unallocated shares, and a 200 ms budget. No family data goes in diagnostics.

## Technical Decisions

- A preset is an immutable `presets/<iso2>/<YYYY-MM-DD>.toml` (`jo`, `ae`, `dz`). It holds id, version, default_school, all settings, default_currency, a citations map and null reviewed_by/reviewed_on. A merged version is never edited. A rule change is a new file, and only the reviewer fields may change. It holds no display text.
- Add no schema, parser, preset-table or country-id branch. The engine (`engine.parse_preset` into an immutable RuleSet) takes only new setting values. Unsupported values fail validation or refuse without numbers.
- Story 17.1 first builds a value matrix against Epic 14.2's settings (radd, distant kin, grandfather, mushtaraka, akdariyya) and Epic 15.1's shared bequest step (lines, depths, cap, split, offset, method). Only values missing from the matrix are implemented. Expected new values:
  - a lone-spouse-before-distant-kin radd value (Jordan);
  - a distant-kin-with-sole-spouse value (UAE);
  - a parent's-share bequest method, only if the existing two-pass method does not give identical results on fixtures. The cap is shared across branches, and hypothetical estates never mutate the Case or recurse.
- The registry is the sole eligibility authority for listing and execution (UI, API, MCP, restore, saved Cases). Pinned historical versions always resolve. The current version is the newest eligible one not dated in the future.
- Each new value needs a fixture that distinguishes it from the default School (Hanafi for Jordan, Maliki for UAE and Algeria). All existing School, compare, Saudi, Lebanon, Egypt and Morocco fixtures must stay unchanged.

## Cross-Story Dependencies

- Story 17.1 must land before 17.2, 17.3 and 17.4. All three also depend on Stories 14.1 to 14.9 (go-live gate, facts and refusals via 14.7), 15.1 to 15.3 (bequest step) and 16.3 (Country notices).
- The UAE civil-law refusal uses the Epic 16.4 boundary.
- Go-live for every preset runs through the Epic 14.1 gate. Results, proof and PDF must show the pin, Beta, citations and notice, with matching exact shares in every registered Locale.
- Apostate, no-heir, unborn-reserve and simultaneous-death outcomes go through Story 14.7 facts or refusals, never defaults.
