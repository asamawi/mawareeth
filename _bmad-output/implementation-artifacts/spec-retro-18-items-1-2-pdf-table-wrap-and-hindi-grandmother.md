---
title: 'Keep PDF table numbers whole and name both grandmothers in the Hindi Maliki texts (Epic 18 retro items 1 and 2)'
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

**Problem:** Story 18.2 (`abe07141`) put "{term} ({Arabic})" in the PDF relationship cell for every Locale. On wide tables, `th, td { overflow-wrap: anywhere }` now lets amounts, fractions and headers break inside a word: the English bequest PDF reads `$200.0 0` and `Amoun t`, and `reports.tests.CountryReportTests.test_real_bequest_pdf_text_has_the_group_fraction_amounts_and_remainder` fails (retro D-1). Separately, the Hindi `proof.rule.grandfather_malikiyya` and `refusal.malikiyya_disputed` say माता या दादी: दादी is the confirmed paternal-grandmother term only, so the Hindi texts exclude the maternal grandmother. This is the meaning error that review fixed in Urdu (18.2) and Turkish (18.5) (retro A-3).

**Approach:** In `reports/templates/reports/draft.html`, keep numeric cells and column headers whole (no wrap, no break inside a word). Name and relationship cells keep wrapping. Reword the two Hindi entries to माता या दादी/नानी, mirroring the confirmed Urdu wording. Add a cross-Locale test: in every published Locale, these two keys must cover both grandmothers, either by each side's confirmed term or by a word that both grandmother terms share (generic grandmother).

</frozen-after-approval>

## Implementation Notes

- Decisions: added `th, td.num { white-space: nowrap; overflow-wrap: normal; }` and `class="num"` on numeric cells (shares table fraction/percent/kirat/amount, unallocated and rounding value cells; scholars' table fraction/rowspan value/unallocated cells; combined-parts value cells). Colspan "Blocked" cell and label/name cells untouched. In the scholars' table the fraction cell that can read "Blocked" also carries `num` (it is the same cell).
- Hindi: `proof.rule.grandfather_malikiyya` and `refusal.malikiyya_disputed` now say माता या दादी/नानी (review stays pending). `npm run i18n:write` regenerated `web/src/i18n/catalog.generated.ts` (2 lines); `npm run i18n` then reports `i18n ok: ar, en, fr, ur, hi, id, ms, tr`.
- Files changed: reports/templates/reports/draft.html, i18n/terms/hi.json, web/src/i18n/catalog.generated.ts, i18n/tests.py (new ConsumerTests test), reports/tests.py (new HTML test; `test_rendered_values_and_rowspans` expectations now include `class: num` on scholars' rowspan cells).
- Verification: real-PDF run of `reports` passes the bequest PDF test; only the known Hindi matra-order test fails. Page-1 PNGs of all 8 Locales are in scratchpad `pdfs-fix/`; en, ms, tr, fr, ar viewed: no overflow, amounts whole.
- Resolved: the first cross-Locale test failed on fr "l'aïeule", which is a correct generic word. The test now fails only when a text names one side's confirmed grandmother term without the other (it fails on the old Hindi text and passes for all 8 Locales). French copy is unchanged.
- After review: headers wrap only between words (`th { overflow-wrap: normal; }`); only `td.num` is `nowrap`. The scholars'-table rowspan cell takes `num` only when not blocked.
- Final run (sqlite; WeasyPrint DLLs; pdftotext `-enc UTF-8` shim): `reports i18n presentation` 231 tests, 1 failure, which is the known Hindi matra-extraction test (retro item 3, out of scope). `npm run i18n` ok for 8 Locales; web i18n unit tests 90/90.

## Review Triage Log

### 2026-12-22 — Review pass
- layers: blind-hunter (one codex call, tier standard). Other layers are not part of the one-shot route.
- `[medium]` `[patch]` `nowrap` on every `th` stops multi-word translated headers from wrapping at spaces, so tables can widen past A4. Headers now take `overflow-wrap: normal` only.
- `[low]` `[patch]` The scholars'-table rowspan cell carries `num` (nowrap) when it shows the translated "Blocked". The class is now conditional, and the `test_rendered_values_and_rowspans` expectation is updated.
- `[low]` `[reject]` The HTML test checks strings, not rendered layout. The real-PDF bequest test covers the rendered amounts, and a layout harness is more than a simple fix.
- `[low]` `[reject]` The HTML test covers amount cells only. Fraction, percentage and kirat share the same `num` class on the same row, and `test_rendered_values_and_rowspans` asserts the scholars' cell classes.
- `[low]` `[reject]` The grandmother test passes when a text names no grandmother at all. This is by design (fr aïeule and id/ms nenek are generic). Requiring both terms per Locale would fail correct generic wording.
- `[false]` `[reject]` `दादी/नानी` is called ambiguous for the both-grandmothers case. It mirrors the source "mother or grandmother" and the owner-confirmed Urdu wording دادی/نانی.
- `[false]` `[reject]` The Hindi refusal's "एक भाई" against one or more paternal brothers. It mirrors the English source ("a paternal brother") in every Locale, so it is not a Hindi defect and is outside this change.
