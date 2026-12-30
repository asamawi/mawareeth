# Country presets

Layout: `presets/<iso2>/<YYYY-MM-DD>.toml` is one immutable version (path id and date must match the file's `id` and
`version`). Beside it, `<YYYY-MM-DD>.checklist.toml` is the owner's go-live checklist, which is editable.
`presets/testing/<iso2>/` holds unchecked fixtures that only load when `PRESETS_ALLOW_UNCHECKED=true` (never in production).

Version files hold rule data only, with no display text. An absent `reviewed_by` / `reviewed_on` means null, which is Beta.

## Going live

A version is listed and runnable only when its checklist has `registered = true` and every gate check passes:

- every rule and setting key is cited, by statute or by `gap_school` equal to `default_school`;
- each such key, and each required topic (`unborn_child`, `simultaneous_deaths`, `killer_bar`, `apostate_bar`,
  `difference_of_religion`, `no_heir_outcome`), has a `[[checks]]` entry with `evidence = "official"`,
  `checked_by = "owner"`, a `checked_on` date, and outcome `approved` (or `gap_fallback` for gap citations);
- every `[[blockers]]` entry is `closed` with `source`, `resolved_on` and a `citation` key that has a statute citation.

A registered version that fails a check shows up in `registry.problems` and fails the repo test. Owner checks never
remove Beta; a qualified reviewer's `reviewed_by` and `reviewed_on` (set together) do.

The public API document lists the live versions: after registering one, run `uv run python manage.py public_api_openapi`
and commit `public_api/openapi.json`. A version dated or checked in the future needs this on the day it becomes live.

## Date of death

`applies_from` is an optional `[settings]` key: the day the law took effect, as a real `YYYY-MM-DD` date. It has no
default. A preset without it asks nothing about the date. A preset with it asks, for the first estate only, whether the
deceased died before that day (`died_before_law`; later deaths come after the first one). "Yes" refuses
(`death_before_law_unsupported`), an unanswered question shows no shares (`facts_required`), and no date of death is
stored. The served fact carries the date, so the question can name it.

A preset that sets `applies_from` must cite it, or the gate refuses it. Countries may use different dates, because the
stored yes or no is only ever about one of them:

- an answer to `died_before_law` carries the `date` its question named, and the server stores it only when that is the
  pinned version's `applies_from` (the date is checked, not stored);
- a change of basis drops the answer unless the old and new basis are both Country versions with the same date (an old
  version that no longer resolves counts as another date). Every other answer is kept.

## Religion and another law

Two optional `[settings]` keys, both absent by default, so a preset without them asks nothing new. Each is asked of
every estate, after `sect`.

- `religion = "sunni_muslim_only"` asks `religion`: `sunni` goes on; `shia`, `not_muslim` and `unknown` refuse, each
  with its own reason (`religion_shia_unsupported`, `religion_not_muslim`, `religion_unknown`). It is a separate question
  from `sect`, which carries Lebanon's texts, so a saved Lebanese answer is never reused.
- `other_law = "refused"` asks `other_law`: "yes" refuses (`other_law_unsupported`).

The shared question and refusal name the UAE. A Country can have its own wording under the same codes: `lb` has its own
`other_law` question (miri land, property abroad, foreign nationals) and `killing` question (`countryLegends` in
each `web/src/i18n/locales/<code>.messages.ts`), and its own refusal (`_COUNTRY_REFUSALS` in `presentation/present.py`). A new Country that
uses `other_law` needs its own too.

## Grandfather with siblings

`grandfather_with_siblings = "refused_except_akdariyya"` refuses a grandfather who meets full or paternal siblings
(`grandfather_siblings_unsupported`), except the akdariyya, so it needs `akdariyya = true`. It never refuses a dead
child's own estate in a `two_phase` bequest: only the children's total is read there, and that split cannot change it.

## Obligatory bequest rules

A preset may add the `bequest_` rules to its `[rules]` table: all of them or none (a preset with none applies no
bequest, and every built-in School has none). `bequest_excluded_if_inherited` alone is optional, and needs the others. Each is cited and owner-checked like any other rule key, and a
`gap_school` citation on a bequest key fails the gate, because the default School has no bequest.

- `bequest_method`: `two_pass` or `two_phase`.
- `bequest_lines`: `sons` or `sons_and_daughters` (which predeceased children head a branch).
- `bequest_son_line_depth`, `bequest_daughter_line_depth`: an integer of 1 or more, or `unlimited` (generations below the predeceased child).
- `bequest_ancestor_blocking`: `own_descendants`.
- `bequest_excluded_if_heir`: `true`, `false`, `if_share` (only an heir who receives a share is excluded: one the fixed shares leave with nothing takes the bequest) or `refused_if_no_share` (as `true`, but a grandchild heir left with nothing refuses the family, `heir_without_share_unsupported`).
- `bequest_cap`: `one_third`.
- `bequest_split`: `male_double` or `equal`.
- `bequest_offsets`: `none`, `credit_and_top_up`, `credit_and_top_up_with_approval` (the same, and a voluntary bequest above the beneficiary's part is refused, `bequest_above_part_unsupported`: the heirs' approval is not modelled), `credit_own_and_top_up` (as `credit_and_top_up`, but a gift to the dead parent is neither asked for nor deducted), or `credit_own_and_top_up_with_approval` (both of these).
- `bequest_competing`: `refused`, `obligatory_first` or `proportional`.
- `bequest_excluded_if_inherited` (optional): `at_least_share` (Algeria art. 172). For each child who died first and
  whose descendants would take, the interview asks (`child_already_inherited`) whether they already inherited from that
  child at least what the child would have received if alive. Until every such question is answered no shares are shown.
  "Yes" gives that branch nothing: it does not count when another branch is sized, and it is asked for no gifts, wills
  or other child question (stored amounts are kept, not used). "No" (less, or nothing) gives the full bequest; there is
  no top-up. The served fact carries `share`, the fraction of the estate to compare with, before the one-third cap,
  sized without the branches answered "yes". No value of an inheritance is asked or compared.

`two_phase` divides the dead child's own estate, which the interview does not hold, so it asks about each such child:
`child_spouse_alive`, `child_other_parent` (or `child_parent_alive` when the deceased left no spouse) and, where half
siblings would change the share, `child_half_siblings`. A family it cannot place is refused (`bequest_family_unsupported`).

The bequest is calculated in the first estate only. Under any preset with these rules, a later estate that may owe one
is refused (`manasikhat_unsupported`), and an unknown parentage counts as possible.

The UAE's `2024-10-14` uses `credit_own_and_top_up` and `if_share` (owner's decisions of 2026-12-26). Egypt uses `credit_own_and_top_up` and `if_share` (fatwa 3228 and the owner's decision
of 2026-12-23), as Jordan's `2019-07-02` does (the owner's decisions of 2026-12-24); Morocco's `2021-07-29` uses `credit_own_and_top_up_with_approval` and `refused_if_no_share` (the owner's
decision of 2026-12-23); Algeria's `2005-06-22` uses `credit_own_and_top_up` and `refused_if_no_share` (the owner's
decisions of 2026-12-24).

## Radd and distant-kin values

`spouse_radd` accepts:

- `excluded`: a spouse never takes the radd (School default).
- `last`: a spouse takes the radd only when no other heir remains; distant kin beside a spouse share the rest.
- `included`: a spouse shares the radd with the other heirs.
- `before_distant_kin`: unless `distant_kin = "excluded"`, an unblocked spouse excludes every distant relative (`blocked_by = "heirs"`). When distant kin are excluded, `blocked_by = "not_an_heir"` takes precedence. A lone spouse takes the remainder. Jordan art. 312, [TO CONFIRM] (research [11][12], medium confidence).
- `included_before_distant_kin`: a spouse shares the radd with the other heirs, as `included`, and excludes distant kin,
  as `before_distant_kin`. Jordan arts. 312 and 301.

`distant_kin` accepts `refused` (School default), `excluded` (they never inherit), `tanzil_equal` (each takes the place
of the heir they are related through), `ranked_classes` (the nearest class inherits, male double female) and
`ranked_classes_equal` (the same classes, male and female equal; the fourth class keeps two thirds for the father's side
and one third for the mother's). Jordan art. 310.
`first_class_equal` is for a law that names only the first class (daughters' and son's daughters' descendants): that
class inherits in equal shares and excludes every other distant relative. When only other distant kin would inherit,
alone or beside a spouse, the family is refused (`distant_kin_unsupported`). Algeria art. 168, used by `dz`
`2005-06-22`. The app only allows entry of a daughter's own son and daughter in this class.

## Jordan, UAE and Algeria value matrix

Derived from the addendum section A digests and, for Jordan's 2019 rules and Algeria's `2005-06-22`, the owner's review
sheets of 2026-12-24; never published examples. Mirrored by `VALUE_MATRIX` in `engine/tests/test_jordan_uae_algeria_rules.py`.

| Country | Setting | Value | Status |
|---|---|---|---|
| Jordan | `bequest_lines`, `bequest_son_line_depth` | `sons`, `unlimited` | supported |
| UAE | `bequest_lines`, `bequest_daughter_line_depth` | `sons_and_daughters`, `unlimited` | supported |
| Algeria | `bequest_lines`, `bequest_daughter_line_depth` | `sons_and_daughters`, `1` (who qualifies: art. 169 and decision 932349; the depth: Ministry of Religious Affairs fatwa no. 04 of 14 March 2010, unofficial copy, as art. 169 sets none; the app has no deeper relationship) | supported |
| All | `person_status` (family document) | `died_before_or_with` (death before or with the grandparent) | supported |
| All | `bequest_cap`, `bequest_split`, `bequest_competing` | `one_third`, `male_double`, `obligatory_first` | supported |
| UAE | `bequest_offsets`, `bequest_excluded_if_heir` (arts. 179, 207) | `credit_own_and_top_up`, `if_share` | supported |
| Algeria | `bequest_offsets`, `bequest_excluded_if_heir` (art. 171) | `credit_own_and_top_up`, `refused_if_no_share` | supported |
| Algeria | `bequest_excluded_if_inherited` (art. 172) | `at_least_share` | supported |
| Algeria | `bequest_method` | `two_pass` (the parent's-share reading, proven by fixture) | supported |
| UAE | `bequest_method` (art. 179) | `two_phase` | supported |
| UAE | `distant_kin` (arts. 235-238) | `tanzil_equal` | supported |
| Jordan | `distant_kin` (arts. 301-310) | `ranked_classes_equal` | new |
| Algeria | `distant_kin` (art. 168) | `first_class_equal` | new |
| UAE | distant kin beside a sole spouse (art. 236) | existing behaviour | supported |
| UAE | `spouse_radd` (art. 233) | `excluded` | supported |
| Algeria | `spouse_radd` (art. 167) | `last` (a spouse takes radd only when no other heir remains) | supported |
| Jordan | `grandfather_with_siblings` (art. 290) | `by_siblings_present` (Egypt case reading, owner decision 2026-12-20; art. 290 also settles akdariyya) | supported |
| Jordan | `mushtaraka` (art. 296(d)) | `true` | supported |
| Jordan | `spouse_radd` (art. 312) | `included_before_distant_kin` | new |
| Jordan | `bequest_method` (art. 279) | `two_phase` | supported |
| Jordan | `bequest_excluded_if_heir` (art. 279(b)) | `if_share` | supported |
| Jordan | `bequest_offsets` (art. 279(c)) | `credit_own_and_top_up` | supported |
| UAE | `grandfather_with_siblings` (art. 239) | `refused_except_akdariyya` | new |
| UAE | `father_blocks_his_mother` (art. 216) | `false` | supported |
| UAE | `mushtaraka` (art. 240, equal shares) | `true` | supported |
| UAE | `religion`, `other_law` (art. 1) | `sunni_muslim_only`, `refused` | new |
| UAE | the official gazette text | read by the owner, 2026-12-25 | closed |
| Algeria | the official gazette text | read by the owner, 2026-12-30 | closed |
| Algeria | grandfather, akdariyya, mushtaraka, father and his mother | arts. 158, 175, 176, 161 | supported |
| UAE | no heirs, unborn child, deaths in an unknown order (arts. 241, 243, 205) | refused | supported |
| Algeria | no-heir treasury, unborn reserve, deaths in an unknown order (arts. 180, 173, 129) | refused | supported |

## Immutability

A merged version file is never edited or deleted, except for the paired `reviewed_by` / `reviewed_on` change. A number or
citation fix is a new version. CI runs `scripts/check_preset_immutability.py <base-ref>`.

## Saudi Arabia

`presets/sa/2022-06-17.toml` is the Saudi Arabia version (Royal Decree M/73). Its checklist,
`presets/sa/2022-06-17.checklist.toml`, records the owner's checks of 2026-12-23, closes every blocker and has
`registered = true`: cases pinned to it keep resolving, and new cases get `2025-02-21`. The Saudi capacity test passed on the live production slot on
2026-12-23.
`presets/sa/2022-06-18.toml` is the superseded first version (a wrong date and two wrong citations, the same shares)
and is never registered.
`presets/sa/2025-02-21.toml` has the same rules and cites arts. 234-236, not art. 235 alone, for `distant_kin`. It is
dated the day the 2025 regulations were published, which change no share; the rules have applied since 2022-06-17. Its
checklist carries the owner's checks of 2026-12-23 and has `registered = true` (approved by the owner on 2026-12-24), so it
is the version offered, as Beta, from the next deploy. Every deploy runs its capacity test on the candidate slot before that
slot serves traffic.

## Egypt

`presets/eg/2017-12-31.toml` is the Egypt version (Inheritance Law 77/1943, last amended by Law 219/2017, and Wills Law
71/1946). Hanafi is the default School (Law 1/2000 art. 3), but no rule rests on it. It uses two generic rule values,
`grandfather_with_siblings = "by_siblings_present"` and `distant_kin = "ranked_classes"`, `mushtaraka = true` (art. 10)
and the Obligatory bequest rules (arts. 76-79). Its checklist, `presets/eg/2017-12-31.checklist.toml`, records the
owner's checks of 2026-12-23, closes every blocker and has `registered = true`, so the version goes live, as Beta, with
the next deploy. The Egypt capacity test was not run on production before registering: every deploy runs it on the
candidate slot before that slot serves traffic. A grandchild heir left with nothing takes the bequest (`if_share`), and a
gift to the dead parent is not deducted (`credit_own_and_top_up`). The notice says a will to others is not included.
Recheck by 2027-06, or when the family law now before parliament passes. `presets/eg/1946-08-01.toml` is the superseded first
version (`mushtaraka = false`, which art. 10 contradicts, four wrong gap citations and the older bequest values)
and is never registered.

## Jordan

`presets/jo/2019-07-02.toml` is the Jordan version (Personal Status Law 15/2019, for Muslim families and deaths on or
after 2019-07-02, the day it took effect). Hanafi is the default School for gaps (art. 325), but no rule rests on it. It
uses `applies_from`, `spouse_radd = "included_before_distant_kin"` (art. 312), `distant_kin = "ranked_classes_equal"`
(art. 310), `grandfather_with_siblings = "by_siblings_present"` (art. 290), and a son's-line-only Obligatory bequest
(art. 279) by method B (`two_phase`, following the Iftaa Department's current text; no worked example was found), with
`if_share` and `credit_own_and_top_up`. Its checklist, `presets/jo/2019-07-02.checklist.toml`, records the owner's checks
of 2026-12-24, closes every blocker and has `registered = true`, so the version goes live, as Beta, with the next deploy.
The Jordan capacity test was not run on production before registering: every deploy runs it on the candidate slot before
that slot serves traffic. Never roll back past release `d05441f6` (#150): an older image cannot read a saved case that
holds the date answer. The owner accepted the Iftaa Department's copy as the official text for Beta:
confirm it against Official Gazette no. 5578. The app does not ask about a missing heir (arts. 246-253) or a relative who
inherits twice (art. 300), and does not handle non-Muslim families. Recheck by 2027-06.
`presets/jo/2019-06-02.toml` is the superseded first version (built from the 2010 text, so its shares are wrong under the
2019 law) and is never registered.

## UAE

`presets/ae/2024-10-14.toml` is the UAE version (Federal Decree-Law 41/2024, for deaths on or after 2025-04-15). It is
dated the law's publication. Art. 1 of the issuing decree names only "Islamic Sharia" and the most suitable solution for
gaps, so Maliki is the app's choice; only the Malikiyya refusal and the shares for which the app shows no specific article
rest on it. It uses `applies_from`, `religion`, `other_law`, `grandfather_with_siblings = "refused_except_akdariyya"`,
`father_blocks_his_mother = false` (art. 216), mushtaraka with equal shares (art. 240), `distant_kin = "tanzil_equal"`
(arts. 235-238) and a sons'-and-daughters'-line Obligatory bequest (art. 179) by `two_phase` with `if_share` and
`credit_own_and_top_up`. Under it the reasons for the grandfather, the mushtaraka and the father's mother name no School,
because the statute states them. Refusing a Shia estate is the app's own limit: the law does not require it.
Its checklist, `presets/ae/2024-10-14.checklist.toml`, records the owner's decisions and all 33 owner checks,
dated 2026-12-26, and has `registered = true`, so the version goes live, as Beta, with the next deploy. The owner read the
official gazette text on 2026-12-25 and confirmed its words, so no blocker is open. The UAE capacity test was not run on
production before registering: every deploy runs it on the candidate slot before that slot serves traffic. Native review of
the translations is still open. Never roll back past release `b2092ca5` (#157): an older image cannot read a saved case that
holds the `religion` and `other_law` answers.
The app does not ask about a missing heir (art. 242), wills to other people or divorce, and cannot enter every distant
relative. Recheck by 2027-06.
`presets/ae/2025-04-15.toml` is the superseded first version (several rules follow the repealed 2005 law) and is never
registered: its later date would win.

## Algeria

`presets/dz/2005-06-22.toml` is the Algeria version (Family Code, Law 84-11 as amended in 2005, for deaths on or after
1984-06-14). It is dated the publication of Law 05-09, which approved the 2005 Ordinance. Art. 222 names only "Islamic
Sharia" for gaps and no School, so Maliki is the app's choice (the owner's decision). What rests
on it: the refusal of the Malikiyya case, the counting of paternal siblings against the grandfather (review sheet item 4)
and the shares for which the app shows no specific article (item 24). It uses `applies_from`, `distant_kin = "first_class_equal"` (arts. 167, 168 and 180), `spouse_radd =
"last"` (art. 167), and a sons'-and-daughters'-line Obligatory bequest (arts. 169-172) with `refused_if_no_share`,
`credit_own_and_top_up` and `bequest_excluded_if_inherited = "at_least_share"`. Its checklist,
`presets/dz/2005-06-22.checklist.toml`, records the owner's decisions of 2026-12-24 and all 32 owner checks, dated
2026-12-30, and has `registered = true`, so the version goes live, as Beta, with the next deploy. The owner's reading of
arts. 126-183, 221 and 222 in Official Journal no. 24 of 1984 is recorded on their replies of 2026-12-30, "read the
gazet today" and "yes, wording is correct, register Algeria", so no blocker is open. Art. 224, cited for the start date,
was not in that list. The header of the version file predates that reading (it says the owner had not
confirmed it) and stays as it is, because version files are immutable; every `checked_on` in it is the date of the
research reading. The Algeria capacity test was not run on production before registering: every deploy runs it on the
candidate slot before that slot serves traffic. Native review of the translations is still open. Never roll back past
release `b2092ca5` (#157), the first release holding #153: an older release cannot read a saved case that holds the
art. 172 answer. The app does not ask about a missing heir (art. 133), divorce (arts. 131-132) or non-Muslim
families. Recheck by 2027-06.
`presets/dz/2005-02-27.toml` is the superseded first version (built from secondary sources; some shares and articles are
wrong) and is never registered.

## Morocco

`presets/ma/2021-07-29.toml` is the Morocco version (Family Code, Law 70-03, BO 5184, last amended by Law 65.21). Its
checklist, `presets/ma/2021-07-29.checklist.toml`, records the owner's checks of 2026-12-23, closes every blocker and has
`registered = true`, so the version goes live, as Beta, with the next deploy. The Morocco capacity test was not run on
production before registering: every deploy runs it on the candidate slot before that slot serves traffic. Maliki is the
default School for gaps (art. 400), but no rule rests on it. Recheck the Moudawana reform by 2027-01.

`presets/ma/2004-02-05.toml` is the superseded first version and is never registered. Its version date is an agent
choice that an open blocker confirms. Maliki is the default School for gaps (art. 400). It uses four generic rule
values: `grandfather_with_siblings = "shares_with_malikiyya"` (arts. 354-361 plus the codified cases of arts. 362-363),
`spouse_radd = "included"`, `distant_kin = "excluded"` and `bequest_offsets = "credit_and_top_up_with_approval"`, and the
two-phase Obligatory bequest (arts. 369-372). The two-phase method, the spouse in radd and the daughter's line at one
generation rest on the commentary, not on article text. Its checklist, `presets/ma/2004-02-05.checklist.toml`, keeps
its open blockers and `registered = false`. Every `checked_on` is a research date, not an owner check.

## Lebanon (Sunni)

`presets/lb/2025-05-01.toml` is the Lebanon Sunni version (Supreme Sunni Islamic Council Decision 13/2025, the family code
of the Sunni courts, arts. 391-448 on inheritance). It is dated the code's publication and entry into force. The code sets
every rule except the mushtaraka, which is a Hanafi gap through art. 452. It uses `distant_kin = "ranked_classes"`
(arts. 443-448); every other rule has the Hanafi value. It has no Obligatory bequest: the code's wills book has no such
article, though it does not say so in terms. A spouse alone is refused, because nothing returns to a spouse (arts. 392, 442).

It asks how the deceased was registered (`sect = "sunni_only"`), and whether the estate includes miri land or property
outside Lebanon or the deceased was not Lebanese (`other_law`). Miri land follows an Ottoman law of 1913 with different
shares. There is no `applies_from`: the code reaches pending cases whatever the date of death (art. 450).

Its checklist, `presets/lb/2025-05-01.checklist.toml`, records the owner's decisions and all 22 owner checks, dated
2026-12-26, and has `registered = true`, so the version goes live, as Beta, with the next deploy. The owner read the official
gazette text that day and confirmed its words, so no blocker is open. The Lebanon capacity test was not run on production
before registering: every deploy runs it on the candidate slot before that slot serves traffic. Native review of the texts is
still open. A qualified review blocks only the removal of Beta. Never roll back past release `b2092ca5` (#157): an older image
cannot read a saved case that holds the `other_law` answer.
The app does not ask about a missing heir (art. 436), wills or divorce, and cannot enter the third class of distant kin
(sisters' children, brothers' daughters), who come before aunts and uncles. Recheck by 2027-06.
`presets/lb/2011-08-29.toml` is the superseded first version (every rule rests on art. 242 of the 1962 law) and is never
registered.
