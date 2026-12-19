"""Story 16.4: the civil-law notice under every School Basis and compare, in every Locale."""
import unittest

import i18n
import presentation as p
from engine import contracts as c
from presentation.tests.test_present import LOCALES, family
from presentation.tests.test_country_notice import country, present

SCHOOL = {'kind': 'school', 'school': 'hanafi'}
COMPARE = {'kind': 'compare'}


def codes(result):
    return [n['code'] for n in result.notices]


class CivilLawNoticeTests(unittest.TestCase):
    def test_a_school_serves_that_locales_text_after_the_disclaimer(self):
        for locale in LOCALES:
            result = present(SCHOOL, locale)
            self.assertEqual(codes(result), ['disclaimer', 'civil_law'])
            self.assertEqual(result.notices[1], {'code': 'civil_law', 'text': i18n.term('notice.civil_law', locale)})
        self.assertEqual(len({present(SCHOOL, locale).notices[1]['text'] for locale in LOCALES}), 3)

    def test_compare_differing_and_agreeing_both_carry_it(self):
        for locale in LOCALES:
            for fam in (family(['wife', 'son']), family(['son']), family(['husband', 'sister', 'mother'])):
                result = present(COMPARE, locale, fam)
                self.assertIn('civil_law', codes(result))
                self.assertEqual(codes(result)[:2], ['disclaimer', 'civil_law'])
            differ = present(COMPARE, locale, family(['grandfather', 'brother']))
            self.assertEqual(differ.state, 'selection_required')
            self.assertEqual(codes(differ)[:2], ['disclaimer', 'civil_law'])
            self.assertEqual(differ.notices[1]['text'], i18n.term('notice.civil_law', locale))

    def test_a_refused_result_carries_it(self):
        for basis in (SCHOOL, COMPARE):
            for locale in LOCALES:
                result = present(basis, locale, family(['father', 'father']))
                self.assertEqual(result.state, 'refused')
                self.assertEqual(codes(result), ['disclaimer', 'civil_law'])
                self.assertEqual(result.notices[1]['text'], i18n.term('notice.civil_law', locale))

    def test_it_goes_before_the_bequest_prompt(self):
        resolved = c.resolve_basis(SCHOOL, {})
        out = p.Outcome(family(['son']), ())
        self.assertEqual(p.select_notices(resolved, 'en', out, bequest_prompt=True),
                         ('disclaimer', 'civil_law', 'obligatory_bequest_prompt'))

    def test_a_country_basis_never_has_it(self):
        for preset_id in ('eg', 'zz'):
            for locale in LOCALES:
                self.assertNotIn('civil_law', codes(present(country(preset_id), locale)))

    def test_switching_the_basis_shows_and_removes_it(self):
        seen = [('civil_law' in codes(present(basis, 'en'))) for basis in (country('eg'), SCHOOL, country('eg'))]
        self.assertEqual(seen, [False, True, False])

    def test_the_text_comes_from_the_catalog_term(self):
        from presentation.notices import notice_text
        for locale in LOCALES:
            self.assertEqual(notice_text('civil_law', locale), i18n.term('notice.civil_law', locale))
