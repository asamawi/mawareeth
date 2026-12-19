---
status: blocked
---

# BMad Build Auto Result

Status: blocked
Blocking condition: owner decision needed on how a UAE estate of a non-Muslim deceased, or one electing home-country law, is refused (Story 17.3 AC 6)

## Context

Invocation: `/bmad-build-auto epic 17`. Stories 17.1 and 17.2 are done, so the next story is 17.3, "Deliver the UAE preset with statute-backed tests". The run stopped during planning (step 01). No spec was written and no code was changed.

## The unresolved question

Story 17.3 requires: "Given a UAE estate of a non-Muslim deceased, or one where the family elects home-country law, when the UAE preset is the Basis, then the calculation is refused with a localized reason and no shares" (owner decision 2026-11-16; FR-21, FR-25).

No existing mechanism can do this as plain preset data, which is what the epic's technical decisions allow ("no schema, parser, preset-table or country-id branch; the engine takes only new setting values"):

- The only religion question is `sect = "sunni_only"` (Lebanon). Its `other_religion` refusal text names Lebanon's law: "Inheritance for a person of another religion falls under the 1959 law for non-Muslims…". That text is wrong for the UAE, and existing copy must not be edited. It would also refuse every Shia deceased (`sect_shia_unsupported`), which the UAE statute does not call for.
- No fact question exists for a home-country-law election.
- The Epic 16.4 civil-law notice is shown only under a School or compare Basis, never under a Country Basis. It is a notice, not a refusal.

A real refusal therefore needs new surface: a fact question or `sect` setting value, a refusal reason code in `engine/contracts/codes.py` (a contract enum change), new ar/en/fr copy, and the Interview question UI.

## Options for the owner

1. **Recommended: deliver the data now and defer the refusal.** Story 17.3 ships `presets/ae/2025-04-15.toml` as pure data, unregistered. An open go-live blocker, `non-muslim-and-home-country-refusal`, keeps the preset off until a follow-up story adds the question and refusal (engine, contract, copy and Interview). The UAE notice "Non-Muslims may follow a separate civil law." is served as it is today.
2. **Build the refusal inside 17.3.** Add a new `sect` value, for example `muslim_only` (asks the religion question; refuses only `other_religion` with a new UAE-neutral reason such as `religion_other_civil_law`), and a yes/no question `home_country_law` with its own refusal. This changes the contract enums and adds copy that needs native review.
3. **Reuse `sect = "sunni_only"` with new UAE-specific refusal copy.** This still needs a new reason code, because refusal text is per code, not per preset. It also refuses Shia deceased.

Also confirm whether a Shia Muslim deceased should be calculated under the UAE preset (the statute names no sect) or refused.

## Planned values, for the owner to object to before the rerun

If nothing is said, the rerun uses these defaults from the digest (`statute-jordan-uae-r2-1.md`, shushin.io, an unofficial translation). Each is cited, and each open point becomes an open blocker:

- Version `2025-04-15` (the digest's in-force date, to be checked); `default_school = "maliki"` ([ASSUMPTION]: art. 1 names only "Islamic Sharia"); `default_currency = "AED"`; `[settings]` empty, so killing, mixed religion, pregnancy, unknown death order and no heirs all refuse.
- `spouse_radd = "excluded"` and `radd_position = "radd"` (art. 233: radd goes to the fixed-share heirs, not the Maliki treasury reading).
- `distant_kin = "ranked_classes"` (arts. 234–238; the class order is [TO CONFIRM]). Husband + daughter's son gives 1/2 and 1/2 (art. 236).
- `akdariyya = true` (art. 239). `mushtaraka = true`, the equal Maliki split, while art. 240's "males double" stays a blocker, since the engine has no 2:1 mushtaraka value.
- `grandfather_with_siblings = "shares"`, `father_blocks_his_mother = true` and `malikiyya_disputed = true` are Maliki gap values, because no grandfather-with-siblings article was found.
- Bequest (art. 179): `two_pass`, `sons_and_daughters`, both depths `unlimited`, `own_descendants`, excluded if an heir, a 1/3 cap, `male_double`, `credit_and_top_up` (the art. 179 offset wording is a blocker) and `obligatory_first`.
- The statute name `statute.ae_personal_status_41_2024` is new pending copy in ar/en/fr. `preset.ae.notice` already exists (Epic 16.3).
