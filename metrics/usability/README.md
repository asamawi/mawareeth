# Five-Heir usability test pack (FR-45 / SM-1)

Pack version: 1

Status: draft — awaiting owner review

## Owner confirmations

These are **open, not yet recorded**. Nothing here has been reviewed by the owner.

1. The fixture family.
2. The start and stop boundaries and the counting rules.
3. The median scoring method.
4. Native review of the Arabic protocol.

No participant has been tested yet. SM-1 has not been measured. This pack alone cannot show SM-1 is achieved.

## What the pack contains

- `protocol.en.md` and `protocol.ar.md`: the same moderator protocol in English and Arabic, sections `[U1]` to `[U9]`.
- `recording-sheet.csv`: an empty sheet, one row per attempt.
- `python manage.py usability_summary <csv>`: scores a filled sheet.

The fixture family is synthetic: a male deceased leaves a wife, a mother, a father, one son and one daughter. There is no estate amount, and no real names or estate data. The expected Share preview is Wife 1/8, Mother 1/6, Father 1/6, Son 13/36, Daughter 13/72. All four Sunni Schools agree on this family.

## Privacy rules

Record only an anonymous participant code such as P01. Never record names, contact details, account ids, Case links, screenshots or recordings. The test uses no sign-in and no account.

## Rerun checklist

1. Copy `recording-sheet.csv` to a new working file outside the pack, one working sheet per release run, so releases are never pooled. Do not edit the shipped sheet.
2. Confirm the pack version is unchanged. Use the same family, script, counting rules and scoring.
3. Note the release shown in the footer and the session date.
4. Follow the protocol in the participant's language, step `[U1]` to `[U9]`.
5. Add one row per attempt, including unfinished and assisted attempts. Record deviations.
6. Run `python manage.py usability_summary <your-file.csv>`.
7. Keep the filled sheet and the summary together with the release and date.

## Reading the result

SM-1 asks for five Heirs in 5 or fewer actions and a typical Case under 3 minutes, judged by the median. The summary prints the completed and unassisted medians, how many completed attempts used 5 or fewer actions, and whether the completed median is under 180 s. Elapsed time is whole seconds, rounded down as a stopwatch shows them. It warns when fewer than 5 distinct participants completed an attempt; repeat attempts by one participant do not count toward that minimum.

This is a small moderated sample. It is not a statistical result and not a production baseline. Page views and daily counts are never used to infer SM-1.

## Versioning

Any change to the family, script, counting rules or scoring needs a new pack version. Results from different pack versions are not compared.
