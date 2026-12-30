"""A Saudi-shaped answer for distant kin presents in every locale with no table (story 14.3)."""
import unittest

import i18n
import presentation as p
from engine import contracts as c, evaluate, school_rule_set
from engine.tests.test_core import answer_all
from engine.tests.test_distant_kin import SA, linked_document
from presentation.compare import Outcome


class DistantKinPresentationTests(unittest.TestCase):
    def test_the_rule_and_condition_have_text_in_every_locale(self):
        family = c.parse_family(linked_document(['wife', 'son_of_daughter', 'daughter_of_daughter'], {1: 'd1', 2: 'd2'}))
        resolved = c.resolve_basis({'kind': 'school', 'school': 'hanbali'}, {})
        evaluations = (('hanbali', evaluate(answer_all(family, SA), SA)),) + tuple(
            (school, evaluate(family, school_rule_set(school))) for school in ('hanafi', 'maliki', 'shafii'))
        for locale in i18n.published_codes():
            with self.subTest(locale=locale):
                shown = p.present(Outcome(family, evaluations), resolved, locale, None)
                self.assertEqual(c.parse_presented_result(c.dump_presented_result(shown)), shown)
                self.assertEqual(shown.state, 'answer')
                self.assertIsNone(shown.table)
                heirs = shown.evidence[0]['heirs']
                self.assertEqual([h['rule']['code'] for h in heirs], ['fixed', 'distant_kin', 'distant_kin'])
                self.assertEqual(heirs[1]['condition']['code'], 'in_place_of_daughter')
                self.assertTrue(all(h['rule']['text'].strip() for h in heirs))

    def test_a_country_basis_round_trips_with_a_null_table(self):
        family = c.parse_family(linked_document(['wife', 'son_of_daughter'], {1: 'd1'}))
        country = {'kind': 'country', 'preset_id': 'zz', 'preset_version': '2026-01-01'}
        resolved = c.resolve_basis(country, {('zz', '2026-01-01'): 'hanbali'})
        for locale in i18n.published_codes():
            with self.subTest(locale=locale):
                shown = p.present(Outcome(family, (('hanbali', evaluate(answer_all(family, SA), SA)),)), resolved, locale, None,
                                  country={'name': 'Zedland', 'version_label': '2026-01-01', 'beta': True,
                                           'citations': {k: {'gap_school': 'hanbali'} for k in c.codes.CITATION_KEYS}})
                self.assertEqual(c.parse_presented_result(c.dump_presented_result(shown)), shown)
                self.assertEqual(shown.state, 'answer')
                self.assertIsNone(shown.table)
                heirs = shown.evidence[0]['heirs']
                self.assertEqual([h['rule']['code'] for h in heirs], ['fixed', 'distant_kin'])

    def test_a_school_refusal_has_text(self):
        family = c.parse_family(linked_document(['wife', 'son_of_daughter'], {}))
        resolved = c.resolve_basis({'kind': 'compare'}, {})
        shown = p.present(p.outcome(family, resolved), resolved, 'en', None)
        self.assertEqual(shown.state, 'refused')
        self.assertEqual({r['reason'] for r in shown.refusals}, {'distant_kin_unsupported'})
        self.assertTrue(all(r['text'].strip() for r in shown.refusals))


if __name__ == '__main__':
    unittest.main()
