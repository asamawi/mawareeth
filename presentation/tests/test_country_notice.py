"""Story 16.3: the selected Country law's notice, in every Locale."""
import unittest

import i18n
import presentation as p
from engine import contracts as c
from engine import school_rule_set
from presentation.tests.test_present import LOCALES, family

IDS = ('sa', 'eg', 'ma', 'lb')
VERSION = '2026-01-01'


def present(basis, locale, fam=None):
    resolved = c.resolve_basis(basis, {(basis.get('preset_id'), VERSION): 'hanbali'})
    out = p.outcome(fam or family(['wife', 'son']), resolved, school_rule_set('hanbali') if basis['kind'] == 'country' else None) \
        if basis['kind'] == 'country' else p.outcome(fam or family(['wife', 'son']), resolved)
    country = None
    if basis['kind'] == 'country':
        country = {'name': 'X', 'version_label': 'Y', 'beta': True,
                   'citations': {key: {'gap_school': 'hanbali'} for key in c.codes.CITATION_KEYS}}
    return p.present(out, resolved, locale, None, country=country)


def country(preset_id):
    return {'kind': 'country', 'preset_id': preset_id, 'preset_version': VERSION}


class CountryNoticeTests(unittest.TestCase):
    def test_a_country_result_serves_that_locales_text_in_order(self):
        for preset_id in IDS:
            for locale in LOCALES:
                result = present(country(preset_id), locale)
                self.assertEqual([n['code'] for n in result.notices], ['disclaimer', 'country_notice', 'country_beta'])
                self.assertEqual(result.notices[1], {'code': 'country_notice',
                                                     'text': i18n.term(f'preset.{preset_id}.notice', locale)})

    def test_the_text_differs_by_locale_and_not_by_anything_else(self):
        texts = {locale: present(country('ma'), locale).notices[1]['text'] for locale in LOCALES}
        self.assertEqual(len(set(texts.values())), 3)

    def test_school_and_compare_have_no_country_notice(self):
        for basis in ({'kind': 'school', 'school': 'hanafi'}, {'kind': 'compare'}):
            for locale in LOCALES:
                self.assertNotIn('country_notice', [n['code'] for n in present(basis, locale).notices])

    def test_a_test_preset_without_copy_leaves_the_code_out(self):
        for locale in LOCALES:
            self.assertEqual([n['code'] for n in present(country('zz'), locale).notices], ['disclaimer', 'country_beta'])

    def test_a_refused_country_result_still_carries_the_notice(self):
        result = present(country('lb'), 'en', family(['father', 'father']))
        self.assertEqual(result.state, 'refused')
        self.assertEqual([n['code'] for n in result.notices][:2], ['disclaimer', 'country_notice'])

    def test_the_notice_text_without_a_basis_is_empty(self):
        from presentation.notices import notice_text
        self.assertEqual(notice_text('country_notice', 'en'), '')
