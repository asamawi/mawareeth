import json
import unicodedata
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.test import SimpleTestCase
from django.utils import translation

import i18n
from calc import proof, schools
from engine.contracts import codes
from i18n import glyphs
from mawareeth import web_headers
from reports.report import build_context

ROOT = Path(__file__).resolve().parent.parent


def presented_hanafi(lang):
    """A presented answer with no heirs' rows to speak of: only the School line, which the report shows."""
    from engine.contracts import dump_presented_result
    from engine.tests.test_core import family
    import presentation
    resolved = codes_resolve({'kind': 'school', 'school': 'hanafi'})
    return dump_presented_result(presentation.present(
        presentation.outcome(family(['son']), resolved), resolved, lang, None))


def codes_resolve(basis):
    from engine.contracts import resolve_basis
    return resolve_basis(basis, {})


def required_keys():
    keys = [f'relationship.{c}' for c in codes.RELATIONSHIPS]
    keys += [f'school.{c}' for c in codes.SCHOOLS] + [f'school.{c}.description' for c in codes.SCHOOLS]
    keys += [f'basis.{c}' for c in codes.BASIS_KINDS] + [f'refusal.{c}' for c in codes.REFUSAL_REASONS]
    for kind, vocabulary in (('rule', codes.PROOF_RULES), ('condition', codes.PROOF_CONDITIONS),
                             ('blocked_by', codes.BLOCKED_BY), ('school_rule', codes.SCHOOL_RULES),
                             ('option', codes.PROOF_OPTIONS), ('step', codes.PROOF_STEPS)):
        keys += [f'proof.{kind}.{c}' for c in vocabulary]
    keys += ['proof.verse.quran_4_11', 'proof.verse.quran_4_12', 'proof.verse.quran_4_176']
    keys += [f'table.column.{c}' for c in ('base', 'awl', 'radd', 'remainder', 'radd_calc', 'radd_union', 'correction')]
    return keys + ['notice.disclaimer', 'notice.country_beta', 'notice.civil_law', 'notice.locale_beta', 'basis.country_line', 'notice.supplied_facts', 'notice.supplied_facts_no_amount', 'notice.obligatory_bequest_prompt', 'comparison.same_in_all_schools', 'proof.group.shared',
            'basis.beta', 'basis.country_stamp', 'basis.country_newer', 'citation.statute', 'citation.gap_school', 'citation.gap_provision', 'citation.gap_provision_no_school', 'citation.gap_provision_sharia', 'citation.gap_provision_sharia_suitable', 'proof.school_rule_statute.grandfather_shares_with_siblings', 'proof.school_rule_statute.mushtaraka', 'proof.school_rule_statute.no_mushtaraka', 'proof.school_rule_statute.father_blocks_his_mother', 'proof.school_rule_statute.grandfather_blocks_siblings', 'proof.school_rule_statute.grandfather_shares_with_all_siblings', 'proof.school_rule_statute.grandmother_inherits_with_her_son', 'statute.sa_psl_m73', 'statute.lb_sharia_courts_1962', 'statute.lb_family_code_13_2025', 'refusal.other_law_unsupported_lb',
            'statute.eg_inheritance_77_1943', 'statute.eg_wills_71_1946', 'statute.eg_law_1_2000', 'statute.jo_personal_status_15_2019', 'statute.ae_personal_status_41_2024', 'statute.dz_family_code_84_11', 'statute.ma_family_code_70_03',
            'bequest.label', 'bequest.method.two_pass', 'bequest.method.two_phase', 'bequest.step.eligibility', 'bequest.step.excluded_heirs', 'bequest.step.already_inherited',
            'bequest.step.hypothetical_share', 'bequest.step.hypothetical_share_factor', 'bequest.step.cap_within', 'bequest.step.cap_reduced',
            'bequest.step.offset_root', 'bequest.voluntary_label', 'bequest.step.offset_gift', 'bequest.step.offset_voluntary', 'bequest.step.offset_top_up',
            'bequest.step.reduced_obligatory_first', 'bequest.step.reduced_proportional', 'bequest.step.reduced_person', 'bequest.step.offset_none', 'bequest.step.offsets_rounded', 'bequest.step.split_male_double',
            'bequest.step.split_equal', 'bequest.step.split_male_double_own_gifts', 'bequest.step.split_equal_own_gifts', 'bequest.remainder', 'bequest.step.eligibility_none',
            'bequest.beneficiary_note', 'bequest.beneficiaries', 'bequest.steps_heading', 'bequest.steps_toggle', 'bequest.source'] + [
            f'preset.{c}.notice' for c in ('sa', 'eg', 'jo', 'ma', 'lb', 'ae', 'dz')]


class PresetNoticeCoverageTests(SimpleTestCase):
    def test_every_preset_directory_has_a_notice_in_every_published_catalog(self):
        presets = Path(settings.BASE_DIR) / 'presets'
        ids = sorted(d.name for d in presets.iterdir() if d.is_dir() and d.name not in ('testing', '__pycache__'))
        self.assertTrue(ids)
        for code in i18n.published_codes():
            for preset_id in ids:
                with self.subTest(locale=code, preset=preset_id):
                    entry = i18n.catalog(code).terms.get(f'preset.{preset_id}.notice')
                    self.assertTrue(entry and entry.text.strip(), f'preset.{preset_id}.notice')


class LookupTests(SimpleTestCase):
    def test_term_resolves_regional_tags_unknown_locales_and_keys(self):
        self.assertEqual(i18n.term('relationship.father', 'fr-ca'), i18n.term('relationship.father', 'fr'))
        self.assertNotEqual(i18n.term('relationship.father', 'fr'), i18n.term('relationship.father', 'en'))
        self.assertEqual(i18n.term('relationship.father', 'nl'), i18n.term('relationship.father', i18n.fallback_locale()))
        with self.assertRaises(KeyError):
            i18n.term('relationship.nobody', 'en')

    def test_term_falls_back_to_the_fallback_locale_for_an_absent_or_empty_key(self):
        from types import SimpleNamespace
        english = i18n.catalog('en')
        fr = i18n.catalog('fr')
        terms = {key: entry for key, entry in fr.terms.items() if key != 'relationship.son'}
        terms['relationship.father'] = SimpleNamespace(text='  ')
        patched = SimpleNamespace(terms=terms)
        real = i18n.catalog
        i18n.term.cache_clear()
        self.addCleanup(i18n.term.cache_clear)
        with mock.patch.object(i18n, 'catalog', side_effect=lambda code: patched if code == 'fr' else real(code)):
            self.assertEqual(i18n.term('relationship.son', 'fr'), english.terms['relationship.son'].text)
            self.assertEqual(i18n.term('relationship.father', 'fr'), english.terms['relationship.father'].text)
            self.assertEqual(i18n.term('relationship.mother', 'fr'), fr.terms['relationship.mother'].text)
            with self.assertRaises(KeyError):
                i18n.term('relationship.nobody', 'fr')

    def test_django_languages_and_published_codes_follow_the_published_flag(self):
        real = i18n.registry()
        fixture = {**real, 'locales': [*real['locales'],
                                       {**real['locales'][1], 'code': 'qaa', 'own_name': 'Testish', 'published': False, 'review': 'pending'},
                                       {**real['locales'][0], 'code': 'qab', 'own_name': 'اختبار', 'published': True, 'review': 'pending'}]}
        with mock.patch.object(i18n, 'registry', return_value=fixture):
            self.assertNotIn('qaa', [code for code, _ in i18n.django_languages()])
            self.assertNotIn('qaa', i18n.published_codes())
            self.assertIn(('qab', 'اختبار'), i18n.django_languages())
            self.assertEqual(i18n.resolve_locale('qaa'), 'en')

    def test_registry_values(self):
        self.assertEqual(i18n.published_codes(), ['ar', 'en', 'fr', 'ur', 'hi', 'id', 'ms', 'tr', 'de', 'es', 'it', 'zh'])
        self.assertEqual((i18n.default_locale(), i18n.fallback_locale()), ('ar', 'en'))
        self.assertEqual(i18n.locale_config('ar')['direction'], 'rtl')
        self.assertEqual((i18n.locale_config('ur')['direction'], i18n.locale_config('ur')['review']), ('rtl', 'pending'))
        hindi = i18n.locale_config('hi')
        self.assertEqual((hindi['direction'], hindi['review'], hindi['numbering_system'], hindi['babel_locale'], hindi['own_name']),
                         ('ltr', 'pending', 'latn', 'hi', 'हिन्दी'))
        self.assertEqual(hindi['pdf_font_stack'], ['Noto Sans Devanagari', 'Noto Sans', 'Noto Naskh Arabic'])
        for code, own_name in (('id', 'Bahasa Indonesia'), ('ms', 'Bahasa Melayu'), ('tr', 'Türkçe'), ('de', 'Deutsch'), ('es', 'Español'), ('it', 'Italiano')):
            config = i18n.locale_config(code)
            self.assertEqual((config['direction'], config['review'], config['numbering_system'], config['babel_locale'], config['own_name']),
                             ('ltr', 'pending', 'latn', code, own_name))
            self.assertEqual(config['pdf_font_stack'], ['Noto Sans', 'Noto Naskh Arabic'])
        self.assertEqual({c: i18n.locale_config(c)['default_currency'] for c in i18n.published_codes()},
                         {'ar': 'SAR', 'en': 'USD', 'fr': 'EUR', 'ur': 'PKR', 'hi': 'INR', 'id': 'IDR', 'ms': 'MYR', 'tr': 'TRY', 'de': 'EUR', 'es': 'EUR', 'it': 'EUR', 'zh': 'CNY'})
        chinese = i18n.locale_config('zh')
        self.assertEqual((chinese['direction'], chinese['review'], chinese['numbering_system'], chinese['babel_locale'], chinese['own_name']),
                         ('ltr', 'pending', 'latn', 'zh', '简体中文'))
        self.assertEqual(chinese['pdf_font_stack'], ['Noto Sans CJK SC', 'Noto Sans', 'Noto Naskh Arabic'])
        from babel import numbers
        for code in i18n.published_codes():
            self.assertIn(i18n.locale_config(code)['default_currency'], numbers.list_currencies())
        self.assertEqual(i18n.resolve_locale('AR_sa'), 'ar')
        self.assertEqual(i18n.resolve_locale(None), 'en')
        with self.assertRaises(KeyError):
            i18n.locale_config('qaa')


class MalayServerTextTests(SimpleTestCase):
    """Story 18.4: Malay is its own wording; the Indonesian word for the deceased is a false friend in Malay."""

    @staticmethod
    def msgstrs(code):
        from babel.messages import pofile
        path = Path(settings.BASE_DIR) / 'locale' / code / 'LC_MESSAGES' / 'django.po'
        with path.open('rb') as handle:
            return {message.id: message.string for message in pofile.read_po(handle) if message.id}

    def test_no_malay_server_text_says_pewaris(self):
        for msgid, msgstr in self.msgstrs('ms').items():
            self.assertNotIn('pewaris', str(msgstr).lower(), msgid)

    def test_indonesian_and_malay_server_text_is_complete_and_distinct(self):
        indonesian, malay = self.msgstrs('id'), self.msgstrs('ms')
        self.assertEqual(set(indonesian), set(malay))
        for code, strings in (('id', indonesian), ('ms', malay)):
            self.assertTrue(all(str(value).strip() for value in strings.values()), code)
        self.assertEqual(indonesian['Heir'], 'Ahli waris')
        self.assertEqual(malay['Heir'], 'Waris')
        self.assertEqual((indonesian['School'], malay['School']), ('Mazhab', 'Mazhab'))
        self.assertNotEqual(indonesian, malay)

    def test_no_malay_term_says_pewaris_and_the_confirmed_terms_differ(self):
        for key in i18n.catalog('ms').terms:
            self.assertNotIn('pewaris', i18n.term(key, 'ms').lower(), key)
        self.assertEqual((i18n.term('relationship.son', 'id'), i18n.term('relationship.son', 'ms')), ('Anak laki-laki', 'Anak lelaki'))
        self.assertEqual(i18n.term('comparison.same_in_all_schools', 'ms'), 'Keputusan yang sama dalam keempat-empat mazhab Sunni')


class TurkishServerTextTests(SimpleTestCase):
    """Story 18.5: the Turkish server text uses the owner-confirmed terms and never the forbidden words."""

    @staticmethod
    def msgstrs():
        from babel.messages import pofile
        path = Path(settings.BASE_DIR) / 'locale' / 'tr' / 'LC_MESSAGES' / 'django.po'
        with path.open('rb') as handle:
            catalog = pofile.read_po(handle)
        return catalog, {message.id: str(message.string) for message in catalog if message.id}

    def test_the_turkish_catalog_is_complete_with_the_registry_header(self):
        from babel.messages import pofile
        catalog, turkish = self.msgstrs()
        with (Path(settings.BASE_DIR) / 'locale' / 'fr' / 'LC_MESSAGES' / 'django.po').open('rb') as handle:
            french = {message.id for message in pofile.read_po(handle) if message.id}
        self.assertEqual(set(turkish), french)
        self.assertTrue(all(value.strip() for value in turkish.values()))
        self.assertEqual(str(catalog.locale), 'tr')
        self.assertEqual(catalog.plural_expr, '(n != 1)')
        self.assertEqual(catalog.num_plurals, 2)

    def test_the_confirmed_terms_are_used_for_the_legacy_relationship_labels_and_radd(self):
        _, turkish = self.msgstrs()
        self.assertEqual(turkish['Shortage'], 'Redd')
        self.assertEqual(turkish['Shortage calc'], 'Redd hesabı')
        self.assertEqual(turkish['School'], 'Mezhep')
        self.assertEqual(turkish['Heir'], 'Mirasçı')
        self.assertEqual(turkish['Deceased'], 'Miras bırakan')
        for msgid, key in (('Brother', 'brother'), ('Sister', 'sister'), ('GrandFather', 'grandfather'),
                           ('GrandMother', 'paternal_grandmother'), ('SonOfSon', 'son_of_son'),
                           ('DaughterOfSon', 'daughter_of_son'), ('PaternalSister', 'paternal_sister'),
                           ('PaternalBrother', 'paternal_brother'), ('MaternalSister', 'maternal_sister'),
                           ('MaternalBrother', 'maternal_brother'), ('SonOfBrother', 'son_of_brother'),
                           ('SonOfPaternalBrother', 'son_of_paternal_brother'), ('Uncle', 'uncle'),
                           ('PaternalUncle', 'paternal_uncle'), ('SonOfUncle', 'son_of_uncle'),
                           ('SonOfPaternalUncle', 'son_of_paternal_uncle'), ('Wife', 'wife'), ('Husband', 'husband'),
                           ('Mother', 'mother'), ('Father', 'father'), ('Son', 'son'), ('Daughter', 'daughter')):
            self.assertEqual(turkish[msgid].strip(), i18n.term(f'relationship.{key}', 'tr'), msgid)

    def test_no_turkish_text_says_uvey_and_radd_is_never_the_everyday_word_red(self):
        import re
        _, turkish = self.msgstrs()
        for msgid, msgstr in turkish.items():
            self.assertNotIn('üvey', msgstr.lower(), msgid)
            self.assertIsNone(re.search(r'(?<![^\W\d_])red(?![^\W\d_])', msgstr.lower()), msgid)
        for key in i18n.catalog('tr').terms:
            self.assertNotIn('üvey', i18n.term(key, 'tr').lower(), key)


class GermanServerTextTests(SimpleTestCase):
    """Story 19.1: the German server text uses the owner-confirmed terms and never the forbidden words."""

    @staticmethod
    def msgstrs(code='de'):
        return MalayServerTextTests.msgstrs(code)

    def test_the_german_catalog_is_complete(self):
        german = self.msgstrs()
        self.assertEqual(set(german), set(self.msgstrs('fr')))
        self.assertTrue(all(str(value).strip() for value in german.values()))

    def test_the_confirmed_terms_are_used_for_the_legacy_relationship_labels_and_radd(self):
        german = self.msgstrs()
        self.assertEqual((german['Shortage'], german['Shortage calc'], german['Excess']), ('Radd', 'Radd-Rechnung', 'Awl'))
        self.assertEqual((german['School'], german['Heir'], german['Deceased'], german['Estate']),
                         ('Rechtsschule', 'Erbe', 'Verstorbene Person', 'Nachlass'))
        for msgid, key in (('Brother', 'brother'), ('Sister', 'sister'), ('GrandFather', 'grandfather'),
                           ('GrandMother', 'paternal_grandmother'), ('Uncle', 'uncle'), ('Wife', 'wife'),
                           ('Husband', 'husband'), ('Mother', 'mother'), ('Father', 'father'), ('Son', 'son'),
                           ('Daughter', 'daughter')):
            self.assertEqual(str(german[msgid]).strip(), i18n.term(f'relationship.{key}', 'de'), msgid)

    def test_no_german_text_says_stepsibling_and_pflichtteil_is_only_denied(self):
        import re
        texts = {**{f'po:{k}': str(v) for k, v in self.msgstrs().items()},
                 **{k: i18n.term(k, 'de') for k in i18n.catalog('de').terms}}
        for key, text in texts.items():
            self.assertNotRegex(text.lower(), 'stiefbruder|stiefschwester', key)
            self.assertNotRegex(text, '[\u0600-\u06ff]', key)
            # The one permitted use denies it; anything left over, in any case, affirms it.
            self.assertNotIn('pflichtteil', text.replace('nicht der Pflichtteil', '').lower(), key)

    def test_the_maliki_texts_name_both_grandmothers(self):
        for key in ('proof.rule.grandfather_malikiyya', 'refusal.malikiyya_disputed'):
            text = i18n.term(key, 'de')
            for side in ('väterlicherseits', 'mütterlicherseits'):
                self.assertIn(f'Großmutter {side}', text, key)


class SpanishServerTextTests(SimpleTestCase):
    """Story 19.2: the Spanish server text uses the owner-confirmed terms and never the forbidden words."""

    @staticmethod
    def msgstrs(code='es'):
        return MalayServerTextTests.msgstrs(code)

    def test_the_spanish_catalog_is_complete(self):
        spanish = self.msgstrs()
        self.assertEqual(set(spanish), set(self.msgstrs('fr')))
        self.assertTrue(all(str(value).strip() for value in spanish.values()))

    def test_the_confirmed_terms_are_used_for_the_legacy_relationship_labels_and_radd(self):
        spanish = self.msgstrs()
        self.assertEqual((spanish['Shortage'], spanish['Shortage calc'], spanish['Excess']), ('Radd', 'Cálculo del radd', 'Awl'))
        self.assertEqual((spanish['School'], spanish['Heir'], spanish['Deceased'], spanish['Estate']),
                         ('Escuela', 'Heredero', 'Persona fallecida', 'Herencia'))
        for msgid, key in (('Brother', 'brother'), ('Sister', 'sister'), ('GrandFather', 'grandfather'),
                           ('GrandMother', 'paternal_grandmother'), ('Uncle', 'uncle'), ('Wife', 'wife'),
                           ('Husband', 'husband'), ('Mother', 'mother'), ('Father', 'father'), ('Son', 'son'),
                           ('Daughter', 'daughter')):
            self.assertEqual(str(spanish[msgid]).strip(), i18n.term(f'relationship.{key}', 'es'), msgid)

    def test_the_arithmetic_relation_of_two_deaths_is_not_called_kinship(self):
        for code, relation, kinship in (('de', 'Zahlenverhältnis', 'Verwandtschaft'), ('es', 'Relación numérica', 'Parentesco')):
            texts = self.msgstrs(code)
            self.assertEqual((texts['Relation'], texts['Relationship']), (relation, kinship))

    def test_no_spanish_text_says_stepsibling_and_legitima_is_only_denied(self):
        import unicodedata
        texts = {**{f'po:{k}': str(v) for k, v in self.msgstrs().items()},
                 **{k: i18n.term(k, 'es') for k in i18n.catalog('es').terms}}
        for key, text in texts.items():
            self.assertNotRegex(text.lower(), 'hermanastr', key)
            self.assertNotRegex(text, '[\u0600-\u06ff]', key)
            # The one permitted use denies it; anything left over, in any case, affirms it.
            self.assertNotRegex(unicodedata.normalize('NFC', text).replace('no es la legítima', '').lower(), 'leg[ií]tima', key)

    def test_the_maliki_texts_name_both_grandmothers(self):
        for key in ('proof.rule.grandfather_malikiyya', 'refusal.malikiyya_disputed'):
            self.assertRegex(i18n.term(key, 'es'), r'abuela \(paterna o materna\)|abuela paterna o materna', key)


class ItalianServerTextTests(SimpleTestCase):
    """Story 19.3: the Italian server text uses the owner-confirmed terms and never the forbidden words."""

    @staticmethod
    def msgstrs(code='it'):
        return MalayServerTextTests.msgstrs(code)

    def test_the_italian_catalog_is_complete(self):
        italian = self.msgstrs()
        self.assertEqual(set(italian), set(self.msgstrs('fr')))
        self.assertTrue(all(str(value).strip() for value in italian.values()))

    def test_the_confirmed_terms_are_used_for_the_legacy_relationship_labels_and_radd(self):
        italian = self.msgstrs()
        self.assertEqual((italian['Shortage'], italian['Shortage calc'], italian['Excess']), ('Radd', 'Calcolo del radd', 'Awl'))
        self.assertEqual((italian['School'], italian['Heir'], italian['Deceased'], italian['Estate']),
                         ('Scuola', 'Erede', 'Persona defunta', 'Eredità'))
        for msgid, key in (('Brother', 'brother'), ('Sister', 'sister'), ('GrandFather', 'grandfather'),
                           ('GrandMother', 'paternal_grandmother'), ('Uncle', 'uncle'), ('Wife', 'wife'),
                           ('Husband', 'husband'), ('Mother', 'mother'), ('Father', 'father'), ('Son', 'son'),
                           ('Daughter', 'daughter')):
            self.assertEqual(str(italian[msgid]).strip(), i18n.term(f'relationship.{key}', 'it'), msgid)

    def test_the_arithmetic_relation_of_two_deaths_is_not_called_kinship(self):
        texts = self.msgstrs()
        self.assertEqual((texts['Relation'], texts['Relationship']), ('Relazione numerica', 'Parentela'))

    def test_no_italian_text_says_stepsibling_and_legittima_is_only_denied(self):
        import unicodedata
        texts = {**{f'po:{k}': str(v) for k, v in self.msgstrs().items()},
                 **{k: i18n.term(k, 'it') for k in i18n.catalog('it').terms}}
        for key, text in texts.items():
            self.assertNotRegex(text.lower(), 'fratellastr|sorellastr', key)
            self.assertNotRegex(text, '[\u0600-\u06ff]', key)
            # The one permitted use denies it; anything left over, in any case, affirms it.
            self.assertNotRegex(unicodedata.normalize('NFC', text).replace('non è la legittima', '').lower(), 'legittima', key)

    def test_the_maliki_texts_name_both_grandmothers(self):
        for key in ('proof.rule.grandfather_malikiyya', 'refusal.malikiyya_disputed'):
            self.assertRegex(i18n.term(key, 'it'), r'nonna \(paterna o materna\)|nonna paterna o materna', key)


class ChineseServerTextTests(SimpleTestCase):
    """Story 19.4: the Chinese server text uses the owner-confirmed terms and never the forbidden words."""

    @staticmethod
    def msgstrs(code='zh'):
        return MalayServerTextTests.msgstrs(code)

    def test_the_chinese_catalog_is_complete(self):
        chinese = self.msgstrs()
        self.assertEqual(set(chinese), set(self.msgstrs('fr')))
        self.assertTrue(all(str(value).strip() for value in chinese.values()))

    def test_the_confirmed_terms_are_used_for_the_legacy_relationship_labels(self):
        chinese = self.msgstrs()
        for msgid, key in (('Brother', 'brother'), ('Sister', 'sister'), ('GrandFather', 'grandfather'),
                           ('GrandMother', 'paternal_grandmother'), ('Uncle', 'uncle'), ('Wife', 'wife'),
                           ('Husband', 'husband'), ('Mother', 'mother'), ('Father', 'father'), ('Son', 'son'),
                           ('Daughter', 'daughter')):
            self.assertEqual(str(chinese[msgid]).strip(), i18n.term(f'relationship.{key}', 'zh'), msgid)

    def test_no_chinese_text_says_step_sibling_and_the_reserved_share_is_only_denied(self):
        texts = {**{f'po:{k}': str(v) for k, v in self.msgstrs().items()},
                 **{k: i18n.term(k, 'zh') for k in i18n.catalog('zh').terms}}
        for key, text in texts.items():
            self.assertNotRegex(text, '继兄|继姐|继弟|继妹', key)
            self.assertNotRegex(text, '[\u0600-\u06ff]', key)
            self.assertNotIn('必留份', text.replace('不是必留份', '').replace('并非必留份', ''), key)

    def test_the_maliki_texts_name_both_grandmothers(self):
        for key in ('proof.rule.grandfather_malikiyya', 'refusal.malikiyya_disputed'):
            self.assertIn('母亲（或者祖母或外祖母）', i18n.term(key, 'zh'), key)

    def test_djangos_own_messages_are_served_in_chinese(self):
        from django.contrib.auth.password_validation import validate_password
        from django.core.exceptions import ValidationError
        from django.forms import CharField
        with translation.override('zh'):
            with self.assertRaises(ValidationError) as password:
                validate_password('123')
            with self.assertRaises(ValidationError) as field:
                CharField().clean('')
            # Read here: Django's messages are lazy and take the language active when they are read.
            # The first is missing from Django's own catalog (locale/zh_Hans supplies it); the others are Django's.
            self.assertEqual(password.exception.messages,
                             ['密码长度太短。密码必须包含至少 8 个字符。', '这个密码太常见了。', '密码只包含数字。'])
            self.assertEqual(field.exception.messages, ['该字段是必填项。'])

    def test_the_project_corrects_djangos_own_chinese_wording(self):
        from django.contrib.auth.forms import PasswordChangeForm
        from django.contrib.auth.validators import UnicodeUsernameValidator
        with translation.override('zh'):
            # Any letter is allowed, not only English ones, and so is "+".
            self.assertEqual(str(translation.gettext(UnicodeUsernameValidator.message)),
                             '请输入有效的用户名。用户名只能包含文字、字母、数字以及 @、.、+、-、_ 字符。')
            self.assertEqual(str(PasswordChangeForm.error_messages['password_incorrect']), '您的当前密码不正确。请重新输入。')
            # The project's own catalog still answers first.
            self.assertEqual(translation.gettext('Son').strip(), i18n.term('relationship.son', 'zh'))


class RegistryOptionalFieldTests(SimpleTestCase):
    """Story 19.4: `language_tag` and `term_parentheses`, with and without a value."""

    def test_the_language_tag_is_the_code_unless_the_registry_sets_one(self):
        self.assertEqual((i18n.language_tag('zh'), i18n.language_tag('de')), ('zh-Hans', 'de'))
        self.assertEqual(i18n.language_tag('qaa'), 'qaa')

    def test_the_parentheses_are_ascii_unless_the_registry_sets_a_pair(self):
        self.assertEqual(i18n.term_parentheses('zh'), ('（', '）'))
        self.assertEqual(i18n.term_parentheses('de'), ('(', ')'))

    def test_the_error_pages_carry_the_language_tag(self):
        from django.template.loader import render_to_string
        for code, tag in (('zh', 'zh-Hans'), ('de', 'de')):
            with translation.override(code):
                for name in ('404.html', '500.html'):
                    page = render_to_string(name)
                    self.assertIn(f'<html lang="{tag}" dir="ltr">', page, name)
                    self.assertIn(f'href="/{code}/"' if name == '404.html' else 'href="/"', page)


class AssembledTextTests(SimpleTestCase):
    """Sentences the server puts together from several translated pieces read correctly as a whole (Story 19.3)."""

    def test_the_default_name_of_a_saved_case(self):
        from datetime import datetime, timezone
        from api.snapshots import default_name
        at = datetime(2026, 12, 29, 12, tzinfo=timezone.utc)
        for code, name in (('de', 'Nachlass der verstorbenen Person, 29. Dezember 2026'),
                           ('es', 'Herencia de la persona fallecida, 29 de diciembre de 2026'),
                           ('it', 'Eredità della persona defunta, 29 dicembre 2026'),
                           ('zh', '被继承人的遗产，2026年12月29日')):
            self.assertEqual(default_name(at, code), name)

    def test_the_password_reset_email_reads_as_one_sentence_round_the_username(self):
        from types import SimpleNamespace
        from django.template.loader import render_to_string
        from django.utils import translation
        user = SimpleNamespace(get_username=lambda: 'mario')
        for code, sentence in (
                ('de', 'Um das Passwort zum Benutzernamen mario bei Mawareeth zurückzusetzen, klicken Sie auf den folgenden Link:'),
                ('es', 'Para restablecer la contraseña del nombre de usuario mario en Mawareeth, haga clic en el enlace siguiente:'),
                ('it', 'Per reimpostare la password del nome utente mario su Mawareeth, faccia clic sul link qui sotto:'),
                # The template puts each piece on its own line; the spaces round the username come from it.
                ('zh', '要开始为您的以下账户重置密码： mario （Mawareeth账户）， 请点击下面的链接：')):
            with translation.override(code):
                text = render_to_string('api/password_reset_email.txt', {'user': user, 'domain': 'x', 'locale': code, 'uid': 'u', 'token': 't'})
            self.assertIn(sentence, ' '.join(text.split()))


class ConsumerTests(SimpleTestCase):
    def test_settings_derive_from_the_registry(self):
        self.assertEqual(settings.LANGUAGES, i18n.django_languages())
        self.assertEqual(settings.LANGUAGE_CODE, i18n.default_locale())
        self.assertEqual(web_headers.LANGUAGES, tuple(i18n.published_codes()))

    def test_every_catalog_has_every_required_key_and_no_empty_text(self):
        for code in i18n.published_codes():
            terms = i18n.catalog(code).terms
            with self.subTest(code):
                self.assertEqual(sorted(set(required_keys()) - set(terms)), [])
                self.assertTrue(all(t.text.strip() for t in terms.values()))

    def test_the_maliki_grandmother_texts_never_name_only_one_grandmother(self):
        """Retro A-3: these texts mean either grandmother. Naming one side's confirmed term without the
        other excludes the other (Hindi said only दादी, the paternal one). A generic word (fr aïeule,
        id/ms nenek) names neither side and is correct."""
        for code in i18n.published_codes():
            paternal, maternal = (i18n.term(f'relationship.{side}_grandmother', code).casefold()
                                  for side in ('paternal', 'maternal'))
            for key in ('proof.rule.grandfather_malikiyya', 'refusal.malikiyya_disputed'):
                text = i18n.term(key, code).casefold()
                with self.subTest(locale=code, key=key):
                    self.assertEqual(paternal in text, maternal in text,
                                     f'{code} {key} names only one grandmother: '
                                     f'"{paternal}" {paternal in text}, "{maternal}" {maternal in text}')

    def test_the_civil_law_notice_is_a_required_key_in_every_catalog(self):
        self.assertIn('notice.civil_law', required_keys())
        for code in i18n.published_codes():
            with self.subTest(code):
                missing = sorted(set(required_keys()) - (set(i18n.catalog(code).terms) - {'notice.civil_law'}))
                self.assertEqual(missing, ['notice.civil_law'])

    def test_proof_labels_equal_the_catalog(self):
        for lang in i18n.published_codes():
            with translation.override(lang):
                for kind, vocabulary in proof.VOCABULARY.items():
                    for code in vocabulary:
                        segment = 'quran_' + code.replace(':', '_') if kind == 'verse' else code
                        self.assertEqual(proof.label(kind, code), i18n.term(f'proof.{kind}.{segment}', lang))

    def test_refusal_reasons_equal_the_catalog(self):
        for lang in i18n.published_codes():
            with translation.override(lang):
                for reason, message in {**schools.REASONS, **schools.LAYERED_REASONS}.items():
                    self.assertEqual(str(message), i18n.term(f'refusal.{reason}', lang))
                self.assertEqual(schools.UnsupportedCase(schools.MALIKIYYA_DISPUTED).message,
                                 i18n.term('refusal.malikiyya_disputed', lang))

    def test_report_direction_and_font_come_from_the_registry(self):
        case = {'deceased': {'gender': 'male'}, 'heirs': [], 'madhab': 'hanafi'}
        body = {'basis': {'estate': None}}
        for lang in i18n.published_codes():
            with translation.override(lang):
                body['presented'] = presented_hanafi(lang)
                context = build_context(case, body)
            config = i18n.locale_config(lang)
            self.assertEqual(context['direction'], config['direction'])
            for family in config['pdf_font_stack']:
                self.assertIn(f'"{family}"', context['font_family'])
            # A son alone: all four Schools agree, so the chosen School is named and the agreement follows it.
            self.assertEqual(body['presented']['school_line']['code'], 'same_in_all_schools')
            self.assertEqual(context['school'], i18n.term('school.hanafi', lang))
            self.assertEqual(context['agreement'], body['presented']['school_line']['text'])

    def test_ltr_catalogs_have_no_arabic_script(self):
        for code in i18n.published_codes():
            if i18n.locale_config(code)['direction'] == 'rtl':
                continue
            for key, term in i18n.catalog(code).terms.items():
                self.assertFalse(any('ARABIC' in unicodedata.name(c, '') for c in term.text), (code, key))

    def test_catalog_files_are_valid_json_with_the_catalog_shape(self):
        for code in i18n.published_codes():
            data = json.loads((ROOT / 'i18n' / 'terms' / f'{code}.json').read_text(encoding='utf-8'))
            self.assertEqual(data['locale'], code)
            self.assertEqual({t['review'] for t in data['terms'].values()} - {'pending', 'reviewed'}, set())


class GlyphCheckTests(SimpleTestCase):
    FONTS = {'A': {ord('a'), ord('b')}, 'B': {ord('c')}}

    def run_check(self, stack, texts):
        return glyphs.check({'en': stack}, {'en': texts}, self.FONTS.get)

    def test_covered_text_passes_and_skips_whitespace_and_format_characters(self):
        self.assertEqual(self.run_check(['A', 'B'], {'k': 'ab c‏\n'}), [])

    def test_a_missing_character_names_locale_key_and_code_point(self):
        errors = self.run_check(['A'], {'proof.step.base': 'abz'})
        self.assertEqual(len(errors), 1)
        for part in ('en', 'proof.step.base', 'U+007A'):
            self.assertIn(part, errors[0])

    def test_the_typed_spanish_letters_are_sampled(self):
        sample = glyphs.texts_of('es')['typed:characters']
        for character in 'áéíóúüñÑ¿¡':
            self.assertIn(character, sample)
        missing = {ord('ü'), ord('Ñ'), ord('¡')}
        covered = {ord(char) for char in sample} - missing
        errors = glyphs.check({'es': ['A']}, {'es': {'typed:characters': sample}}, {'A': covered}.get)
        for point in missing:
            self.assertTrue(any(f'U+{point:04X}' in error for error in errors), point)

    def test_the_typed_italian_accented_vowels_are_sampled_and_a_missing_one_is_named(self):
        sample = glyphs.texts_of('it')['typed:characters']
        for character in 'àèéìòùÈ':
            self.assertIn(character, sample)
        missing = {ord('ò'), ord('È')}
        covered = {ord(char) for char in sample} - missing
        errors = glyphs.check({'it': ['A']}, {'it': {'typed:characters': sample}}, {'A': covered}.get)
        for point in missing:
            self.assertTrue(any(f'U+{point:04X}' in error for error in errors), point)

    def test_the_rarer_han_characters_are_sampled_and_a_missing_one_is_named(self):
        sample = glyphs.texts_of('zh')['typed:characters']
        self.assertEqual(sample, '遗赠嘱裔斐仪')
        covered = {ord(char) for char in sample} - {ord('裔')}
        errors = glyphs.check({'zh': ['A']}, {'zh': {'typed:characters': sample}}, {'A': covered}.get)
        self.assertEqual(errors, ['zh: typed:characters: U+88D4 is in no font of A'])

    def test_format_samples_cover_every_offered_currency_and_the_date_kinds(self):
        from presentation.formatting import DIGITS
        for code in i18n.published_codes():
            texts = glyphs.texts_of(code)
            for currency in i18n.currencies():
                self.assertIn(f'format:money:{currency}', texts)
            for key in ('format:fraction', 'format:percent', 'format:kirat', 'format:date', 'format:datetime'):
                self.assertIn(key, texts)
            self.assertIn(i18n.locale_config(code)['numbering_system'], DIGITS)

    def test_every_registry_numbering_system_has_a_digit_set(self):
        from presentation.formatting import DIGITS
        for entry in i18n.registry()['locales']:
            self.assertIn(entry['numbering_system'], DIGITS, entry['code'])

    def test_a_missing_digit_code_point_is_named_under_its_format_key(self):
        samples = {'ar': {'format:money:SAR': '\u0661\u0662'}}
        fonts = {'A': {ord('\u0661')}}
        errors = glyphs.check({'ar': ['A']}, samples, fonts.get)
        self.assertEqual(len(errors), 1)
        for part in ('ar', 'format:money:SAR', 'U+0662'):
            self.assertIn(part, errors[0])

    def test_the_real_format_samples_report_uncovered_digits_separators_and_currency_signs(self):
        from presentation.tests.test_locale_formatting import ARAB, Patched
        with Patched(**ARAB):
            samples = {k: v for k, v in glyphs.texts_of('ar').items() if k.startswith('format:')}
        covered = {ord(char) for text in samples.values() for char in text}
        sar = next(char for char in samples['format:money:SAR'] if not char.isdigit() and not char.isspace()
                   and char not in '\u066b\u066c\u200f\u200e')
        missing = {'\u0663', '\u066b', sar}
        errors = glyphs.check({'ar': ['A']}, {'ar': samples}, {'A': covered - {ord(char) for char in missing}}.get)
        for char in missing:
            self.assertTrue(any(f'U+{ord(char):04X}' in error and 'format:' in error for error in errors), (char, errors))

    def test_an_absent_family_is_an_error(self):
        errors = self.run_check(['A', 'Missing'], {'k': 'a'})
        self.assertEqual(len(errors), 1)
        self.assertIn('Missing', errors[0])
