---
title: 'Read pdftotext output as UTF-8 and match Hindi PDF text despite matra reordering (Epic 18 retro item 3)'
type: 'bugfix'
created: '2026-12-22'
status: 'done'
route: 'oneshot'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-18-retro-2026-12-22.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Every real-PDF test runs `pdftotext <file> -` and decodes stdout as UTF-8. On Windows, pdftotext writes the console code page, so `manage.py test reports` fails with 11 `UnicodeDecodeError`s on the development machine. That is why every Epic 18 story recorded these tests as "CI only" (retro D-3; Epic 16 item 84). Separately, `HindiReportTests.test_real_pdf_text_has_the_hindi_beta_note_before_the_first_share_row` fails even though the rendered PDF is correct. pdftotext drops, moves or duplicates the pre-base vowel sign ि (U+093F) and inserts spaces inside words, so the literal note is not found (retro D-4).

**Approach:** Every pdftotext call passes `-enc UTF-8` and decodes UTF-8, through one helper in `reports/tests.py` (and the same flags in the single call in `api/test_snapshots.py`). The Hindi test compares the note, the pill, the heading order and the relationship names after removing U+093F and all whitespace from both the extracted text and the expected text. It still asserts presence and order, and the embedded Noto Sans Devanagari font check stays.

</frozen-after-approval>

## Implementation Notes

- Added module-level `pdf_text(path)` in `reports/tests.py` (`pdftotext -enc UTF-8`, decoded as UTF-8); all 12 call sites use it. `api/test_snapshots.py` pdftotext argv gained `-enc UTF-8`.
- Hindi test: local `squash()` (strip whitespace and U+093F) applied to the note, pill, heading-order comparisons and relationship names. A missing note would still fail `assertIn`, since the squashed note would be absent from the squashed text.
- Results (SQLite, plain manage.py): `reports` 69 tests, 0 errors, no skips, 1 failure: the unchanged `pdffonts` NotoSansDevanagari assertion. On this machine the PDF embeds Verdana, Nirmala UI and Arial, so Noto Sans Devanagari is not installed or not picked up locally. `api.test_snapshots` 37 tests OK.
- Parent follow-up: the embedded Noto Sans Devanagari assertion now runs only where fontconfig lists the face (`HindiReportTests.noto_devanagari_installed`, reusing `i18n.glyphs.installed_fonts`). CI installs `fonts-noto-core`, and there `python -m i18n.glyphs` fails if the face is missing. A machine without it substitutes Nirmala UI.
- Final run (sqlite, WeasyPrint DLLs, plain `manage.py`): `reports api.test_snapshots` 106 tests OK, 0 failures, 0 errors.

## Review Triage Log

### 2026-12-22 — Review pass
- layers: blind-hunter (one codex call, tier standard).
- `[low]` `[reject]` Removing U+093F could hide a Hindi spelling regression. The HTML-level Hindi test asserts the exact catalog text and the per-row relationship pairs. This PDF test proves presence and order after extraction, which pdftotext cannot do with the vowel sign intact.
- `[low]` `[reject]` Matching without whitespace could join text across boundaries. The note is a long distinctive sentence, so a false match across rows is not credible, and keeping boundaries would reintroduce the extraction spaces this fixes.
- `[low]` `[reject]` A failing `fc-list` counts as "font absent". In CI the same `fc-list` drives `python -m i18n.glyphs`, which fails loudly, so the gap cannot pass silently there.
- `[low]` `[reject]` pdffonts is checked by name, not by the `emb` column. This assertion predates the change, and WeasyPrint always embeds subset fonts.
- `[low]` `[reject]` Relationship names are searched document-wide. This predates the change, and the per-row pairing is asserted in the HTML test.
- `[low]` `[reject]` The UTF-8 pdftotext command is duplicated in `api/test_snapshots.py`. There are two call sites in two apps, so a shared test utility module is more than the fix needs.
