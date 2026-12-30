import copy
import json
from decimal import Decimal
from fractions import Fraction
from html.parser import HTMLParser
from pathlib import Path
import shutil
import subprocess
import tempfile
from unittest import mock

import i18n
from django.conf import settings
from django.core.cache import cache
from django.test import SimpleTestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone, translation
from rest_framework.test import APIClient

from api import anonymous_case
from reports import report
from reports.report import build_context, render_html, render_pdf
from reports.status import report_status


def pdf_text(path):
    """pdftotext output as UTF-8 on every platform (Windows otherwise writes the console code page)."""
    return subprocess.run(['pdftotext', '-enc', 'UTF-8', str(path), '-'], capture_output=True, check=True).stdout.decode('utf-8')

FIXTURES = json.loads((Path(settings.BASE_DIR) / 'api/contracts/preview-fixtures.json').read_text())['fixtures']
AVAILABLE = [f for f in FIXTURES if f['response']['status'] == 'available']


def served(fixture, language='en'):
    """The fixture's legacy body with the `presented` result the preview now serves beside it."""
    from api import preview
    with translation.override(language):
        return {**copy.deepcopy(fixture['response']), 'presented': preview.preview(fixture['case'])['presented']}


class RenderedReport(HTMLParser):
    """Inspect actual rendered cells, including omitted cells under rowspans."""
    def __init__(self, html):
        super().__init__()
        self.tables = []
        self.combinations = []
        self.cell = None
        self.definition = None
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        if tag == 'table':
            self.tables.append([])
        elif tag == 'tr':
            self.tables[-1].append([])
        elif tag in ('td', 'th'):
            self.cell = [dict(attrs), '']
            self.tables[-1][-1].append(self.cell)
        elif tag == 'dl':
            self.combinations.append([])
        elif tag in ('dt', 'dd'):
            self.definition = ['', '']
            self.definition[0] = tag
            self.combinations[-1].append(self.definition)

    def handle_data(self, data):
        if self.cell is not None:
            self.cell[1] += data
        if self.definition is not None:
            self.definition[1] += data

    def handle_endtag(self, tag):
        if tag in ('td', 'th'):
            self.cell = None
        if tag in ('dt', 'dd'):
            self.definition = None


def other_status(case):
    return 'other'


class ReportContentTests(SimpleTestCase):
    def test_status_extension(self):
        self.assertEqual(report_status({}), 'draft')
        with override_settings(REPORT_STATUS_PROVIDER='reports.tests.other_status'):
            self.assertEqual(report_status({}), 'other')

    def test_rounding_matches_integer_half_up_for_all_fixtures(self):
        for f in AVAILABLE:
            context = build_context(f['case'], served(f))
            for row, share in zip(context['shares'], f['response']['shares']):
                n, d = share['numerator'], share['denominator']
                tenths = int(Fraction(n * 1000, d) + Fraction(1, 2))
                hundredths = int(Fraction(n * 2400, d) + Fraction(1, 2))
                self.assertEqual(row['percent']['text'], f'{tenths // 10}.{tenths % 10}%')
                self.assertEqual(row['kirat']['text'], f'{hundredths // 100}.{hundredths % 100:02}')
                self.assertEqual(None if row['amount'] is None else f"{Decimal(row['amount']['amount_minor']).scaleb(-2):.2f}",
                                 share['amount'])
        self.assertFalse(hasattr(report, 'percent_of') or hasattr(report, 'kirat_of'))

    def test_sections_tables_and_proofs_for_every_available_fixture(self):
        with translation.override('en'):
            for fixture in AVAILABLE:
                with self.subTest(fixture['title']):
                    case, body = fixture['case'], served(fixture)
                    html = render_html(case, body)
                    self.assertIn('Heirs and shares', html)
                    self.assertIn('Proof summary', html)
                    self.assertIn('Draft / not certified', html)
                    self.assertIn('position: fixed', html)
                    self.assertIn('DRAFT', html)
                    for forbidden in ['<svg', '<img', 'signature', 'registry', 'seal']:
                        self.assertNotIn(forbidden, html)
                    context = build_context(case, body)
                    for layer in context['evidence']:
                        for heir in layer['heirs']:
                            for label in heir['labels'].values():
                                if label:
                                    from django.utils.html import escape
                                    self.assertIn(escape(label), html)
                    if body['table']:
                        self.assertIn("Scholars&#x27; table", html.replace("Scholars' table", "Scholars&#x27; table"))
                    if body['proof']['version'] == 2:
                        self.assertEqual(len(context['tables']), len(body['table']['layers']) if body['table'] else 0)
                        self.assertEqual(len(context['evidence']), len(body['proof']['layers']))
                    if body['unallocated']:
                        self.assertIn('Unallocated remainder', html)

    def test_rounding_row_is_separate_labelled_and_reconciles(self):
        by = {f['title']: f for f in AVAILABLE}
        labels = {'en': 'Rounding adjustment', 'fr': "Ajustement d'arrondi", 'ar': 'فرق التقريب'}

        def rounding_rows(html, label):
            return [row for row in RenderedReport(html).tables[0] if row and row[0][1].strip() == label]

        for title in ('Two wives and a son, rounded half up', 'Hanbali wife and three sons need correction'):
            for lang, label in labels.items():
                with self.subTest(title=title, lang=lang), translation.override(lang):
                    fixture = by[title]
                    body = served(fixture, lang)
                    presented = body['presented']
                    self.assertIsNotNone(presented['rounding'])
                    rows = rounding_rows(render_html(fixture['case'], body), label)
                    self.assertEqual(len(rows), 1)
                    self.assertEqual(rows[0][-1][1].strip(), presented['rounding']['text'])
                    self.assertEqual(len(rows[0]), 2)
        agree = by['Agree: wife, son and daughter in every school']
        for lang, label in labels.items():
            with self.subTest(lang=lang), translation.override(lang):
                body = served(agree, lang)
                self.assertIsNone(body['presented']['rounding'])
                self.assertNotIn(label, render_html(agree['case'], body))
        from api import preview as preview_module
        wife = by['Wife alone leaves an unallocated remainder']
        for estate, expect_rounding in (('0.06', True), (None, False)):
            with self.subTest(estate=estate), translation.override('en'):
                case = copy.deepcopy(wife['case'])
                case['deceased']['estate'] = estate
                presented = preview_module.preview(case)['presented']
                body = {**copy.deepcopy(wife['response']), 'presented': presented}
                html = render_html(case, body)
                if expect_rounding:
                    self.assertEqual(presented['unallocated']['amount']['amount_minor'], 5)
                    self.assertEqual(presented['rounding']['amount_minor'], -1)
                    self.assertEqual(len(rounding_rows(html, 'Unallocated remainder')), 1)
                    self.assertEqual(len(rounding_rows(html, 'Rounding adjustment')), 1)
                else:
                    self.assertIsNone(presented['rounding'])
                    self.assertNotIn('Rounding adjustment', html)

        from engine.contracts.family import Currency
        real = preview_module.family_from_session
        for code in ('KWD', 'JPY'):
            def wrapped(case, **kwargs):
                family, _currency = real(case, **kwargs)
                return family, Currency(code, True)
            for title in ('Two wives and a son, rounded half up', 'Hanbali wife and three sons need correction'):
                with self.subTest(code=code, title=title), translation.override('en'), \
                        mock.patch.object(preview_module, 'family_from_session', wrapped):
                    fixture = by[title]
                    presented = preview_module.preview(fixture['case'])['presented']
                    family, _ = real(fixture['case'], names=False)
                    total = (sum(r['amount']['amount_minor'] for r in presented['rows'] if r['amount'])
                             + (presented['unallocated']['amount']['amount_minor'] if presented['unallocated'] else 0)
                             + (presented['rounding']['amount_minor'] if presented['rounding'] else 0))
                    self.assertEqual(total, family.estate.amount_minor)
                    self.assertIsNotNone(presented['rounding'])
                    body = {**copy.deepcopy(fixture['response']), 'presented': presented}
                    rows = rounding_rows(render_html(fixture['case'], body), 'Rounding adjustment')
                    self.assertEqual(len(rows), 1)
                    self.assertEqual(rows[0][-1][1].strip(), presented['rounding']['text'])

    def test_shares_only_report_without_estate(self):
        fixtures = [f for f in AVAILABLE if f['response'].get('table') and f['response']['basis']['estate']
                    and any(s['blocked'] for s in f['response']['shares'])]
        self.assertTrue(fixtures)
        for fixture in fixtures:
            with self.subTest(fixture['title']), translation.override('en'):
                case, body = fixture['case'], served(fixture)
                with_estate = render_html(case, body)
                def deceased_line(html):
                    return html.split('</h2>', 2)[1].split('</p>')[0]
                self.assertIn('Estate:', deceased_line(with_estate))
                self.assertEqual(len(RenderedReport(with_estate).tables[0][0]), 6)
                body['basis']['estate'] = None
                for share in body['shares']:
                    share['amount'] = None
                html = render_html(case, body)
                self.assertNotIn('Estate', deceased_line(html))
                self.assertNotIn('—', deceased_line(html))
                parsed = RenderedReport(html)
                self.assertEqual([c[1] for c in parsed.tables[0][0]],
                                 ['Name', 'Relationship', 'Fraction', 'Percentage', 'Kirat'])
                for cells, share in zip(parsed.tables[0][1:], body['shares'], strict=True):
                    if share['blocked']:
                        self.assertEqual(cells[2:], [[{'colspan': '3'}, 'Blocked']])
                    else:
                        self.assertEqual(len(cells), 5)
                        self.assertNotIn('\u2014', cells[-1][1])

    def test_rendered_values_and_rowspans(self):
        # Include blocked, shared-row, corrected, and three-death fixtures.
        fixtures = [f for f in AVAILABLE if f['response'].get('table')]
        for fixture in fixtures:
            with self.subTest(fixture['title']), translation.override('en'):
                case, body = fixture['case'], served(fixture)
                parsed = RenderedReport(render_html(case, body))
                names = anonymous_case._rows({**case, 'deaths': case.get('deaths', [])})
                def name(key):
                    row = names[key]
                    import i18n
                    from django.utils.translation import get_language
                    return row.get('name') or i18n.term(f"relationship.{row['relationship']}", get_language())
                with_amount = body['basis']['estate'] is not None
                for cells, share in zip(parsed.tables[0][1:1 + len(body['shares'])], body['shares'], strict=True):
                    self.assertEqual(cells[0][1], name(share['heir_id']))
                    if share['blocked']:
                        self.assertEqual(cells[2:], [[{'colspan': '4' if with_amount else '3'}, 'Blocked']])
                    else:
                        n, d = share['numerator'], share['denominator']
                        percent = int(Fraction(n * 1000, d) + Fraction(1, 2))
                        kirat = int(Fraction(n * 2400, d) + Fraction(1, 2))
                        row = next(r for r in body['presented']['rows'] if r['person'] == share['heir_id'])
                        self.assertEqual([c[1] for c in cells[2:]], [
                            f'{n}/{d}', f'{percent // 10}.{percent % 10}%',
                            f'{kirat // 100}.{kirat % 100:02}',
                            *([row['amount']['text'] if row['amount'] else '\u2014'] if with_amount else [])])
                layered = 'layers' in body['table']
                layers = body['table']['layers'] if layered else [{'table': body['table']}]
                for index, layer in enumerate(layers):
                    rendered = parsed.tables[1 if index == 0 else index * 2]
                    source = layer['table']
                    shown = body['presented']['table']
                    shown = shown['layers'][index]['table'] if layered else shown
                    self.assertEqual([c[1].strip() for c in rendered[0][2:]],
                                     [f"{c['label']}{c['total']['text']}" for c in shown['columns']])
                    for actual, row in zip(rendered[1:1 + len(source['rows'])], source['rows'], strict=True):
                        expected = [[{}, name(row['heir'])]]
                        if row['group_span']:
                            value = ('Blocked' if row['blocked'] else
                                     f"{row['prescribed']['numerator']}/{row['prescribed']['denominator']}" if row['prescribed'] else '\u2014')
                            expected.append([{**({} if row['blocked'] else {'class': 'num'}), 'rowspan': str(row['group_span'])}, value])
                        expected.extend([{'class': 'num', 'rowspan': str(c['span'])}, '' if c['value'] is None else str(c['value'])] for c in row['cells'] if c['span'])
                        self.assertEqual(actual, expected)
                    if layered:
                        self.assertEqual(len(rendered), 1 + len(source['rows']) + bool(layer['unallocated']))
                    if layered and index > 0:
                        parts = parsed.tables[1 + index * 2]
                        self.assertEqual([[c[1] for c in r] for r in parts[1:1 + len(layer['parts'])]],
                                         [[name(p['heir']), str(p['value'])] for p in layer['parts']])
                if layered:
                    self.assertEqual(len(parsed.combinations), len(layers) - 1)
                    relations = {'tamathul': 'Equality', 'tawafuq': 'Common factor', 'tabayun': 'Coprime', 'no_share': 'No share'}
                    for actual, layer in zip(parsed.combinations, layers[1:], strict=True):
                        self.assertEqual(actual, [
                            ['dt', "Deceased's parts (p)"], ['dd', str(layer['p']) if layer['p'] else 'No share'],
                            ['dt', 'GCD'], ['dd', str(layer['gcd'])],
                            ['dt', 'Relation'], ['dd', relations[layer['relation']]],
                            ['dt', "Old jami'a multiplier"], ['dd', str(layer['old_multiplier'])],
                            ['dt', 'New problem multiplier'], ['dd', str(layer['new_multiplier'])],
                            ['dt', "New jami'a"], ['dd', str(layer['jamia'])]])

    def test_the_pdf_draws_the_presented_strings_and_its_stamp_comes_from_format_datetime(self):
        import datetime
        from presentation import format_datetime
        fixture = next(f for f in AVAILABLE if f['response']['basis']['estate'] and not f['case'].get('deaths'))
        for lang in ('en', 'fr', 'ar'):
            with self.subTest(lang=lang), translation.override(lang):
                body = served(fixture, lang)
                presented = body['presented']
                stamp = datetime.datetime(2026, 11, 17, 9, 5, tzinfo=datetime.timezone.utc)
                with mock.patch('reports.report.timezone.now', return_value=stamp):
                    context = build_context(fixture['case'], body)
                    html = render_html(fixture['case'], body)
                self.assertEqual(context['generated'], format_datetime(stamp, lang))
                self.assertIn(context['generated'], html)
                # The fixture is a chosen School that agrees with the other three: that School is named,
                # and the agreement line follows it.
                self.assertEqual(presented['school_line']['code'], 'same_in_all_schools')
                self.assertEqual(context['school'], i18n.term(f"school.{presented['basis']['school']}", lang))
                self.assertEqual(context['agreement'], presented['school_line']['text'])
                from django.utils.html import escape
                for row in presented['rows']:
                    for text in (row['share']['text'], row['percent']['text'], row['kirat']['text']):
                        self.assertIn(escape(text), html)
                    if row['amount']:
                        self.assertIn(escape(row['amount']['text']), html)
                    self.assertIn(escape(row['relationship']['translated']['text']), html)
                self.assertIn('dir="auto"', html)

    def test_screen_and_pdf_cells_are_identical_under_en_and_the_arabic_indic_fixture(self):
        import datetime
        from api import preview as preview_module
        from presentation import format_datetime, format_money, minor_units
        from presentation.tests.test_locale_formatting import ARAB, ARABIC_INDIC, ASCII, Patched, digits_of
        by = {f['title']: f for f in AVAILABLE}
        rounded = by['Two wives and a son, rounded half up']
        wife = by['Wife alone leaves an unallocated remainder']
        wife_case = copy.deepcopy(wife['case'])
        wife_case['deceased']['estate'] = '0.06'
        stamp = datetime.datetime(2026, 11, 17, 9, 5, tzinfo=datetime.timezone.utc)
        for lang, changes in (('en', {}), ('ar', ARAB)):
            for title, case, with_unallocated in (('rounded', rounded['case'], False),
                                                  ('unallocated', wife_case, True)):
                with self.subTest(lang=lang, title=title), Patched(**changes), translation.override(lang):
                    body = preview_module.preview(case)
                    presented = body['presented']
                    self.assertIsNotNone(presented['rounding'])
                    self.assertEqual(presented['unallocated'] is not None, with_unallocated)
                    with mock.patch('reports.report.timezone.now', return_value=stamp):
                        context = build_context(case, body)
                        html = render_html(case, body)
                    self.assertEqual(context['generated'], format_datetime(stamp, lang))
                    code = body['basis'].get('currency') or 'SAR'
                    self.assertEqual(context['estate'], format_money(
                        minor_units(case['deceased']['estate'], code), code, lang))
                    table = RenderedReport(html).tables[0]
                    rows = presented['rows']
                    texts = []
                    for cells, row in zip(table[1:1 + len(rows)], rows, strict=True):
                        if row['blocked']:
                            continue
                        expected = [row['share']['text'], row['percent']['text'], row['kirat']['text'], row['amount']['text']]
                        self.assertEqual([c[1].strip() for c in cells[2:]], expected)
                        texts += expected
                    tail = table[1 + len(rows):]
                    if with_unallocated:
                        un = presented['unallocated']
                        self.assertEqual([tail[0][1][1].strip(), tail[0][-1][1].strip()], [un['text'], un['amount']['text']])
                        texts += [un['text'], un['amount']['text']]
                        tail = tail[1:]
                    self.assertEqual(tail[0][-1][1].strip(), presented['rounding']['text'])
                    texts += [presented['rounding']['text'], context['generated'], context['estate']]
                    for text in texts:
                        self.assertTrue(digits_of(text), text)
                        if changes:
                            self.assertFalse(digits_of(text) & ASCII, text)
                            self.assertTrue(digits_of(text) <= ARABIC_INDIC, text)

    def test_the_urdu_fixture_page_is_rtl_with_extended_digits(self):
        from presentation.tests.test_locale_formatting import EXTENDED, URDU, Patched, digits_of
        fixture = next(f for f in AVAILABLE if f['response']['basis']['estate'] and not f['case'].get('deaths'))
        with Patched(**URDU), translation.override('ur'):
            body = served(fixture, 'ur')
            stamp = timezone.now()
            with mock.patch('reports.report.timezone.now', return_value=stamp):
                context = build_context(fixture['case'], body)
                html = render_html(fixture['case'], body)
        self.assertIn('lang="ur"', html)
        self.assertIn('dir="rtl"', html)
        for text in (context['generated'], context['estate']):
            self.assertTrue(digits_of(text))
            self.assertTrue(digits_of(text) <= EXTENDED)

    def test_the_css_no_longer_forces_auto_names_to_ltr(self):
        html = render_html(AVAILABLE[0]['case'], served(AVAILABLE[0]))
        self.assertIn('bdi[dir="ltr"] { direction: ltr; }', html)
        self.assertNotIn('bdi { direction: ltr; }', html)

    def test_the_pdf_gives_each_name_the_direction_of_its_first_strong_character(self):
        # WeasyPrint ignores dir="auto", so render_pdf must hand it an explicit direction. A stand-in for
        # WeasyPrint records the page, because its native libraries may be absent here.
        fixture = next(f for f in AVAILABLE if len(f['case']['heirs']) > 1 and not f['case'].get('deaths'))
        for lang in ('en', 'ar'):
            for typed, escaped, direction in (('أحمد (الابن)', 'أحمد (الابن)', 'rtl'), ('Ahmad S.', 'Ahmad S.', 'ltr'),
                                              ("'أحمد' & Co.", '&#x27;أحمد&#x27; &amp; Co.', 'rtl'), ('(12)', '(12)', 'ltr')):
                with self.subTest(lang=lang, typed=typed), translation.override(lang):
                    case = copy.deepcopy(fixture['case'])
                    case['heirs'][0]['name'] = typed
                    weasyprint = mock.Mock()
                    with mock.patch.dict('sys.modules', weasyprint=weasyprint):
                        render_pdf(case, served(fixture, lang))
                    page = weasyprint.HTML.call_args.kwargs['string']
                    self.assertIn(f'<td><bdi dir="{direction}">{escaped}</bdi>', page)
                    self.assertNotIn('dir="auto"', page)

    def test_the_proof_states_a_shared_group_for_two_wives_and_not_for_one(self):
        by = {f['title']: f for f in AVAILABLE}
        two, one = by['Two wives and a son, rounded half up'], by['Hanbali wife and son with an estate']
        for lang in ('en', 'ar'):
            with self.subTest(lang), translation.override(lang):
                body = served(two, lang)
                group = body['presented']['evidence'][0]['heirs'][0]['group']
                self.assertEqual((group['count'], group['share']['fraction']), (2, {'numerator': 1, 'denominator': 16}))
                context = build_context(two['case'], body)
                heirs = [h for layer in context['evidence'] for h in layer['heirs'] if h['labels']['group']]
                self.assertEqual([h['labels']['group'] for h in heirs], [group['text']] * 2)
                from django.utils.html import escape
                self.assertEqual(render_html(two['case'], body).count(escape(group['text'])), 2)
        with translation.override('en'):
            body = served(one)
            context = build_context(one['case'], body)
            self.assertEqual([h['labels']['group'] for layer in context['evidence'] for h in layer['heirs']], [None, None])

    def test_the_school_line_says_all_four_agree_when_the_case_has_no_school(self):
        fixture = next(f for f in AVAILABLE if f['response'].get('agreement') == 'all')
        self.assertIsNone(fixture['case']['madhab'])
        for lang, line in [('en', 'Same result in all four Sunni schools'),
                           ('fr', 'Même résultat dans les quatre écoles sunnites'),
                           ('ar', 'النتيجة نفسها في المذاهب السنية الأربعة')]:
            with translation.override(lang):
                self.assertEqual(build_context(fixture['case'], served(fixture, lang))['school'], line)
                self.assertIn(line, render_html(fixture['case'], served(fixture, lang)))
        with translation.override('en'):
            hanafi = next(f for f in AVAILABLE if f['case']['madhab'] == 'hanafi')
            self.assertEqual(build_context(hanafi['case'], served(hanafi))['school'], 'Hanafi')

    def test_a_chosen_school_that_agrees_with_the_other_three_is_still_named(self):
        # Epic 11 follow-up review: the PDF said "School: Same result in all four Sunni schools" and lost the madhab.
        from engine.contracts import dump_presented_result
        from engine.tests.test_core import family
        import presentation
        from i18n.tests import codes_resolve
        resolved = codes_resolve({'kind': 'school', 'school': 'maliki'})
        case = {'deceased': {'gender': 'male'}, 'heirs': [], 'madhab': 'maliki'}
        for lang in ('en', 'ar', 'fr'):
            with self.subTest(lang=lang), translation.override(lang):
                presented = dump_presented_result(presentation.present(presentation.outcome(family(['son']), resolved), resolved, lang, None))
                self.assertEqual(presented['school_line']['code'], 'same_in_all_schools')
                body = {'basis': {'estate': None}, 'presented': presented}
                context = build_context(case, body)
                self.assertEqual(context['school'], i18n.term('school.maliki', lang))
                self.assertEqual(context['agreement'], presented['school_line']['text'])
                html = render_html(case, body)
                from django.utils.html import escape
                self.assertIn(escape(context['school']), html)
                self.assertIn(escape(context['agreement']), html)
                self.assertLess(html.index(escape(context['school'])), html.index(escape(context['agreement'])))

    def test_the_notice_block_has_the_disclaimer_and_the_supplied_facts_text(self):
        fixture = next(f for f in AVAILABLE if f['response']['basis']['estate'] and not f['case'].get('deaths'))
        for lang in ('en', 'ar', 'fr'):
            for with_estate in (True, False):
                with self.subTest(lang=lang, with_estate=with_estate), translation.override(lang):
                    body = served(fixture, lang)
                    if not with_estate:
                        body['basis']['estate'] = None
                        for share in body['shares']:
                            share['amount'] = None
                    html = render_html(fixture['case'], body)
                    key = 'notice.supplied_facts' if with_estate else 'notice.supplied_facts_no_amount'
                    other = 'notice.supplied_facts_no_amount' if with_estate else 'notice.supplied_facts'
                    self.assertIn(i18n.term('notice.disclaimer', lang), html)
                    self.assertIn(i18n.term(key, lang).replace("'", '&#x27;'), html)
                    self.assertNotIn(i18n.term(other, lang).replace("'", '&#x27;'), html)
                    self.assertIn('DRAFT', html)
                    block = html.index('class="notice"')
                    disclaimer_at = html.index(i18n.term('notice.disclaimer', lang), block)
                    self.assertGreater(block, html.index(translation.gettext('Generation date')))
                    self.assertLess(disclaimer_at, html.index(translation.gettext('School') + ':'))
        with translation.override('en'):
            body = served(fixture)
            body['presented']['notices'] = [{'code': 'disclaimer', 'text': 'Served disclaimer wording'}]
            self.assertIn('Served disclaimer wording', render_html(fixture['case'], body))
            body['basis']['estate'] = None
            html = render_html(fixture['case'], body)
            self.assertNotIn('Amount</th>', html)

    def test_locales_rtl_and_escaping(self):
        f = copy.deepcopy(AVAILABLE[0])
        f['case']['heirs'][0]['name'] = '<script>secret</script>'
        for lang, disclaimer in [('ar', 'مسودة / غير معتمدة'), ('en', 'Draft / not certified'), ('fr', 'Brouillon / non certifié')]:
            with translation.override(lang):
                html = render_html(f['case'], served(f, lang))
                self.assertIn(f'dir="{"rtl" if lang == "ar" else "ltr"}"', html)
                stack = ', '.join([f'"{family}"' for family in i18n.locale_config(lang)['pdf_font_stack']] + ['sans-serif'])
                self.assertIn(f'font-family: {stack};', html)
                self.assertIn(disclaimer, html)
                self.assertIn('<bdi dir="auto">', html)
                self.assertIn('&lt;script&gt;', html)
                self.assertNotIn('<script>', html)
                self.assertNotIn('Report relationship:', html)
                self.assertNotIn('Report school:', html)

    def test_real_pdf_bytes_and_repeated_disclaimer(self):
        try:
            import weasyprint  # noqa: F401
        except (OSError, ImportError) as error:
            self.skipTest(type(error).__name__ + ': WeasyPrint native libraries unavailable')
        f = AVAILABLE[0]
        # A long name per row forces several pages without changing any numbers.
        case, body = copy.deepcopy(f['case']), served(f)
        case['heirs'][0]['name'] = 'Long heir name ' * 40
        body['presented']['rows'] = body['presented']['rows'] * 40
        with translation.override('en'):
            pdf = render_pdf(case, body)
        self.assertTrue(pdf.startswith(b'%PDF'))
        if not shutil.which('pdftotext'):
            self.skipTest('pdftotext unavailable for PDF text extraction')
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'draft.pdf'
            path.write_bytes(pdf)
            pages = [page for page in pdf_text(path).split('\f') if page.strip()]
        self.assertGreater(len(pages), 1)
        for page in pages:
            self.assertIn('Draft / not certified', page)
            # The watermark is rotated, so pdftotext may emit it one letter per
            # line and bottom-up depending on the Poppler version.
            letters = ''.join(page.split())
            self.assertTrue('DRAFT' in letters or 'TFARD' in letters, page)


    def test_real_pdf_text_keeps_arabic_indic_fraction_order_and_amounts(self):
        try:
            import weasyprint  # noqa: F401
        except (OSError, ImportError) as error:
            self.skipTest(type(error).__name__ + ': WeasyPrint native libraries unavailable')
        if not shutil.which('pdftotext'):
            self.skipTest('pdftotext unavailable for PDF text extraction')
        from presentation.tests.test_locale_formatting import ARAB, Patched
        f = next(f for f in AVAILABLE if f['response']['basis']['estate'] and not f['case'].get('deaths'))
        with Patched(**ARAB), translation.override('ar'):
            body = served(f, 'ar')
            pdf = render_pdf(f['case'], body)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'draft.pdf'
            path.write_bytes(pdf)
            text = pdf_text(path)
        marks = '\u200e\u200f\u202a\u202b\u202c\u2066\u2067\u2068\u2069'
        # pdftotext moves the no-break space before the currency symbol to the start of an RTL amount run
        # ("\u0661\u066c\u0660\u0660\u0660\u066b\u0660\u0660 \u0631.\u0633." renders correctly but extracts as " \u0661\u066c\u0660\u0660\u0660\u066b\u0660\u0660\u0631.\u0633."), so whitespace is compared
        # out of both sides: digits, their order, the separators and the symbol's adjacency are still checked.
        def flatten(value):
            return ''.join(char for char in value if char not in marks and not char.isspace())
        flat = flatten(text)
        for row in body['presented']['rows']:
            if row['blocked']:
                continue
            for shown in (row['share']['text'], row['amount']['text']):
                self.assertIn(flatten(shown), flat)

class CountryReportTests(SimpleTestCase):
    """Story 14.5: a pinned Country PDF names the law, its Beta status and each heir's sources."""
    PIN = {'preset_id': 'zz', 'preset_version': '2026-01-01'}

    def setUp(self):
        from presets import registry
        override = override_settings(PRESETS_ALLOW_UNCHECKED=True)
        override.enable()
        registry._build.cache_clear()
        self.addCleanup(registry._build.cache_clear)
        self.addCleanup(override.disable)
        self.fixture = next(f for f in AVAILABLE if f['title'] == 'Hanbali wife and son with an estate')

    def country_body(self, language):
        from api import preview
        answers = [{'question': q, 'person': None, 'value': False}
                   for q in ('pregnancy', 'killing', 'mixed_religion', 'unknown_death_order')]
        case = {**copy.deepcopy(self.fixture['case']), 'madhab': None, 'country': self.PIN, 'answers': answers}
        with translation.override(language):
            return case, {**copy.deepcopy(self.fixture['response']), 'presented': preview.preview(case)['presented']}

    def test_the_header_names_the_law_with_beta_and_each_heir_lists_its_sources(self):
        from django.utils.html import escape
        for language in ('en', 'ar', 'fr'):
            with self.subTest(language=language), translation.override(language):
                case, body = self.country_body(language)
                presented = body['presented']
                context = build_context(case, body)
                line = presented['school_line']['text']
                beta = next(n['text'] for n in presented['notices'] if n['code'] == 'country_beta')
                stamp = i18n.term('basis.country_stamp', language).format(**self.PIN)
                self.assertEqual(context['country'], {'line': line, 'beta': beta, 'beta_label': i18n.term('basis.beta', language),
                                                      'stamp': stamp, 'newer': None, 'notice': None})
                html = render_html(case, body)
                self.assertIn(escape(stamp), html)
                self.assertNotIn(escape(i18n.term('basis.country_newer', language).format(date='')[:8]), html)
                self.assertIn(escape(line), html)
                self.assertIn(escape(beta), html)
                self.assertIn(f'<strong class="beta">{i18n.term("basis.beta", language)}</strong>', html)
                self.assertIn(escape(i18n.term('citation.gap_school', language).format(school=i18n.term('school.hanbali', language))), html)
                self.assertIn(escape(context['disclaimer']), html)
                self.assertIn(escape(context['supplied_facts']), html)
                for layer in context['evidence']:
                    for heir in layer['heirs']:
                        self.assertTrue(heir['sources'])
                self.assertEqual(context['direction'], 'rtl' if language == 'ar' else 'ltr')

    def test_the_served_country_notice_is_a_bordered_block_and_a_school_body_has_none(self):
        from django.utils.html import escape
        for language in ('ar', 'fr'):
            with self.subTest(language=language), translation.override(language):
                case, body = self.country_body(language)
                text = i18n.term('preset.eg.notice', language)
                notices = body['presented']['notices']
                body['presented']['notices'] = [notices[0], {'code': 'country_notice', 'text': text}, *notices[1:]]
                html = render_html(case, body)
                self.assertEqual(html.count('data-notice="country_notice"'), 1)
                self.assertIn(f'<div class="notice" data-notice="country_notice"><p>{escape(text)}</p></div>', html)
                self.assertIn('border-radius: 6px', html)
                self.assertIn(escape(i18n.term('notice.disclaimer', language)), html)
                self.assertIn('class="notice-disclaimer"', html)
                school = served(self.fixture, language)
                self.assertNotIn('data-notice="country_notice"', render_html(self.fixture['case'], school))

    def test_a_country_body_has_no_civil_law_notice(self):
        for language in ('en', 'ar', 'fr'):
            with self.subTest(language=language), translation.override(language):
                case, body = self.country_body(language)
                self.assertNotIn('civil_law', [n['code'] for n in body['presented']['notices']])
                html = render_html(case, body)
                self.assertNotIn('data-notice="civil_law"', html)
                self.assertIn('class="notice-disclaimer"', html)

    def test_a_newer_version_adds_an_informational_line(self):
        from django.utils.html import escape
        case, body = self.country_body('en')
        body = {**body, 'country_update': {'pinned': {**self.PIN, 'version_label': 'January 1, 2026'},
                                           'newer': {'preset_id': 'zz', 'preset_version': '2026-06-01',
                                                     'version_label': 'June 1, 2026'}}}
        html = render_html(case, body)
        self.assertIn('A newer version exists: <bdi dir="ltr">June 1, 2026</bdi>. This draft uses the version shown above.', html)
        self.assertIn('Version: zz 2026-01-01', html)

    def test_the_newer_version_date_is_isolated_in_the_direction_of_its_script(self):
        case, body = self.country_body('ar')
        for label, direction in (('2026-06-01', 'ltr'), ('1 يونيو 2026', 'rtl')):
            with self.subTest(label=label), translation.override('ar'):
                update = {'pinned': {**self.PIN, 'version_label': '2026-01-01'},
                          'newer': {'preset_id': 'zz', 'preset_version': '2026-06-01', 'version_label': label}}
                html = render_html(case, {**body, 'country_update': update})
                self.assertIn(f'<bdi dir="{direction}">{label}</bdi>', html)

    def test_real_country_pdf_text_has_the_header_beta_and_sources(self):
        try:
            import weasyprint  # noqa: F401
        except (OSError, ImportError) as error:
            self.skipTest(type(error).__name__ + ': WeasyPrint native libraries unavailable')
        if not shutil.which('pdftotext'):
            self.skipTest('pdftotext unavailable for PDF text extraction')
        for language in ('en', 'ar'):
            with self.subTest(language=language), translation.override(language):
                case, body = self.country_body(language)
                statute = {'key': 'mushtaraka', 'kind': 'statute', 'text': 'Statute ZQ, art. 227', 'context': None}
                gap = {'key': None, 'kind': 'gap', 'text': 'Gap source QX', 'context': 'Context text QY art. 1'}
                heirs = body['presented']['evidence'][0]['heirs']
                heirs[0]['sources'], heirs[1]['sources'] = [statute], [gap]
                body = {**body, 'country_update': {'pinned': {**self.PIN, 'version_label': 'January 1, 2026'},
                                                   'newer': {'preset_id': 'zz', 'preset_version': '2026-06-01',
                                                             'version_label': '2026-06-01'}}}
                pdf = render_pdf(case, body)
                with tempfile.TemporaryDirectory() as directory:
                    path = Path(directory) / 'country.pdf'
                    path.write_bytes(pdf)
                    text = pdf_text(path)
                flat = ' '.join(text.split())
                # pdftotext writes the colon before an isolated LTR date on the far side of the date in RTL text
                # (as for the generation date), so the newer-version lead is compared without its punctuation.
                lead = i18n.term('basis.country_newer', language).split('{')[0].strip().rstrip(':').strip()
                for expected in ('Statute ZQ, art. 227', 'Gap source QX', 'Context text QY art. 1',
                                 i18n.term('basis.beta', language),
                                 'zz 2026-01-01', '2026-06-01', lead):
                    self.assertIn(expected, flat)
                line = body['presented']['school_line']['text']
                # The Country line holds the preset name and date; check its Latin and digit words.
                for word in line.split():
                    if word.isascii() and word.strip(',').isalnum():
                        self.assertIn(word.strip(','), flat)

    def test_real_bequest_pdf_text_has_the_group_fraction_amounts_and_remainder(self):
        try:
            import weasyprint  # noqa: F401
        except (OSError, ImportError) as error:
            self.skipTest(type(error).__name__ + ': WeasyPrint native libraries unavailable')
        if not shutil.which('pdftotext'):
            self.skipTest('pdftotext unavailable for PDF text extraction')
        case, body = BequestReportTests('test_a_school_report_has_none_of_it').case_and_body()
        block = body['presented']['bequest']
        with translation.override('en'):
            pdf = render_pdf(case, body)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'bequest.pdf'
            path.write_bytes(pdf)
            text = pdf_text(path)
        flat = ' '.join(text.split())
        amounts = {r['person']: r['amount']['text'] for r in body['presented']['rows']}
        for expected in (block['label'], block['share']['text'], amounts['G'], amounts['H'], block['amount']['text'],
                         block['remainder']['amount']['text'], block['remainder']['text'].split('.')[0]):
            self.assertIn(expected, flat)

    def test_bequest_html_keeps_numeric_cells_and_headers_unbreakable(self):
        case, body = BequestReportTests('test_a_school_report_has_none_of_it').case_and_body()
        with translation.override('en'):
            html = render_html(case, body)
        # Headers wrap only between words; numeric cells never wrap (retro D-1: "$200.0 0", "Amoun t").
        self.assertIn('th { overflow-wrap: normal; } td.num { white-space: nowrap; overflow-wrap: normal; }', html)
        for row in body['presented']['rows']:
            if row.get('amount'):
                self.assertIn(f'<td class="num"><bdi dir="{row["amount"]["dir"]}">{row["amount"]["text"]}</bdi></td>', html)

    def test_real_french_morocco_pdf_text_has_the_group_amount_citation_remainder_stamp_and_beta(self):
        try:
            import weasyprint  # noqa: F401
        except (OSError, ImportError) as error:
            self.skipTest(type(error).__name__ + ': WeasyPrint native libraries unavailable')
        if not shutil.which('pdftotext'):
            self.skipTest('pdftotext unavailable for PDF text extraction')
        presented = json.loads((Path(settings.BASE_DIR) / 'contracts/fixtures/presented_result/country-bequest-ma-fr.json').read_text('utf-8'))
        rows = (('W', 'wife', 'female'), ('S1', 'son', 'male'), ('S2', 'son', 'male'), ('S3', 'son', 'male'),
                ('S4', 'son', 'male'), ('T', 'daughter', 'female'), ('N1', 'son_of_daughter', 'male'),
                ('N2', 'son_of_daughter', 'male'), ('M', 'daughter_of_daughter', 'female'))
        heirs = [{'id': pid, 'relationship': relationship, 'gender': gender, 'name': None} for pid, relationship, gender in rows]
        case = {'id': 'c1', 'deceased': {'gender': 'male', 'estate': '345600'}, 'heirs': heirs, 'deaths': [],
                'country': {'preset_id': 'ma', 'preset_version': '2004-02-05'}}
        body = {'presented': presented, 'basis': {'estate': '345600'}}
        block = presented['bequest']
        with translation.override('fr'):
            pdf = render_pdf(case, body)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'morocco.pdf'
            path.write_bytes(pdf)
            text = pdf_text(path)
        flat = ' '.join(text.split())
        self.assertEqual((block['share']['fraction']['numerator'], block['share']['fraction']['denominator']), (49, 960))
        for expected in (block['label'], block['share']['text'], 'ma 2004-02-05', i18n.term('basis.beta', 'fr'),
                         '70-03', 'art. 369', 'art. 370'):
            self.assertIn(expected, flat)

    def test_real_arabic_egypt_pdf_text_has_the_group_amount_citation_remainder_stamp_and_beta(self):
        try:
            import weasyprint  # noqa: F401
        except (OSError, ImportError) as error:
            self.skipTest(type(error).__name__ + ': WeasyPrint native libraries unavailable')
        if not shutil.which('pdftotext'):
            self.skipTest('pdftotext unavailable for PDF text extraction')
        presented = json.loads((Path(settings.BASE_DIR) / 'contracts/fixtures/presented_result/country-bequest-eg-ar.json').read_text('utf-8'))
        heirs = [{'id': pid, 'relationship': relationship, 'gender': gender, 'name': None}
                 for pid, relationship, gender in (('W', 'wife', 'female'), ('HS', 'son', 'male'), ('MO', 'daughter', 'female'),
                                                   ('G', 'son_of_son', 'male'), ('H', 'daughter_of_son', 'female'))]
        case = {'id': 'c1', 'deceased': {'gender': 'male', 'estate': '36000'}, 'heirs': heirs, 'deaths': [],
                'country': {'preset_id': 'eg', 'preset_version': '1946-08-01'}}
        notice = i18n.term('preset.eg.notice', 'ar')
        presented['notices'].insert(1, {'code': 'country_notice', 'text': notice})
        body = {'presented': presented, 'basis': {'estate': '36000'}}
        block = presented['bequest']
        with translation.override('ar'):
            pdf = render_pdf(case, body)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'egypt.pdf'
            path.write_bytes(pdf)
            text = pdf_text(path)
        flat = ' '.join(text.split())
        digits = lambda value: value.replace('\u200f', '').replace('\xa0', ' ').split(' ')[0]  # noqa: E731
        for expected in (block['label'], block['share']['text'], digits(block['amount']['text']),
                         digits(block['remainder']['amount']['text']), 'eg 1946-08-01', i18n.term('basis.beta', 'ar'),
                         '71', '1946', '76'):
            self.assertIn(expected, flat)
        self.assertIn(block['remainder']['text'].split('.')[0].split()[0], flat)
        # pdftotext may break a whole Arabic sentence, so one distinctive undiacritised word of the notice stands for it.
        self.assertIn('لشريعتها', notice)
        self.assertEqual(flat.count('لشريعتها'), 1)

    def test_the_country_header_replaces_the_school_label(self):
        with translation.override('en'):
            case, body = self.country_body('en')
            html = render_html(case, body)
            self.assertNotIn('School: ', html)
            self.assertIn(body['presented']['school_line']['text'], html)

    def test_a_school_pdf_has_no_country_header_and_no_sources(self):
        with translation.override('en'):
            body = served(self.fixture)
            context = build_context(self.fixture['case'], body)
            self.assertIsNone(context['country'])
            for layer in context['evidence']:
                self.assertTrue(all(heir['sources'] == [] for heir in layer['heirs']))
            html = render_html(self.fixture['case'], body)
            self.assertIn('School: ', html)
            self.assertNotIn('class="beta"', html)


class DraftEndpointTests(TransactionTestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.url = reverse('api:report-draft')
        self.fixture = copy.deepcopy(AVAILABLE[0])
        self.case = self.fixture['case']
        session = self.client.session
        # The fixtures carry old dates; a guest case idle for a day is expired.
        self.case['changed_at'] = timezone.now().isoformat()
        session[anonymous_case.SESSION_KEY] = self.case
        session.save()

    def get(self, case_id='c1', **headers):
        return self.client.get(self.url, {'case_id': case_id} if case_id is not None else {}, secure=True, **headers)

    def test_missing_absent_and_stale(self):
        self.assertEqual(self.get(None).status_code, 400)
        stale = self.get('different')
        self.assertEqual(stale.status_code, 409)
        live = self.client.get('/api/v1/case/', secure=True).json()['case']
        live.pop('snapshot', None)
        self.assertEqual(stale.json()['case'], live)
        self.client = APIClient()
        self.assertEqual(self.get().status_code, 404)

    def test_available_pdf_headers_and_no_storage(self):
        from calc.models import Calculation
        session_before = dict(self.client.session)
        with mock.patch('reports.views.render_pdf', return_value=b'%PDF-test') as render:
            response = self.get(HTTP_ACCEPT_LANGUAGE='fr', HTTP_ACCEPT='application/pdf')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertIn('attachment; filename="mawareeth-draft-', response['Content-Disposition'])
        self.assertIn('no-store', response['Cache-Control'])
        self.assertEqual(render.call_args.args[1]['status'], 'available')
        self.assertEqual(dict(self.client.session), session_before)
        self.assertEqual(Calculation.objects.count(), 0)

    def test_a_successful_pdf_counts_and_a_failed_one_does_not(self):
        from metrics.models import DailyCount
        with mock.patch('reports.views.render_pdf', return_value=b'%PDF-test'):
            self.assertEqual(self.get(HTTP_ACCEPT_LANGUAGE='fr').status_code, 200)
        row = DailyCount.objects.get()
        self.assertEqual((row.event, row.locale, row.country, row.count), ('pdf_downloaded', 'fr', 'unknown', 1))
        with mock.patch('reports.views.preview.preview', return_value={'status': 'not_ready'}):
            self.assertEqual(self.get().status_code, 409)
        with mock.patch('reports.views.render_pdf', side_effect=RuntimeError):
            self.assertEqual(self.get().status_code, 503)
        self.assertEqual(DailyCount.objects.get().count, 1)

    def test_wildcard_and_absent_accept(self):
        with mock.patch('reports.views.render_pdf', return_value=b'%PDF-test'):
            for headers in ({}, {'HTTP_ACCEPT': '*/*'}):
                self.assertEqual(self.get(**headers).status_code, 200)

    def test_successive_deaths_use_final_shares_and_per_death_proof(self):
        for count in (1, 2):
            fixture = next(f for f in AVAILABLE if len(f['case'].get('deaths', [])) == count)
            case = {**fixture['case'], 'changed_at': timezone.now().isoformat()}
            session = self.client.session
            session[anonymous_case.SESSION_KEY] = case
            session.save()
            with mock.patch('reports.views.render_pdf', return_value=b'%PDF-test') as render:
                response = self.get(case['id'])
            self.assertEqual(response.status_code, 200)
            body = render.call_args.args[1]
            # the served body carries only `presented`: its rows are the final shares the report prints
            self.assertEqual({row['person'] for row in body['presented']['rows']},
                             {share['heir_id'] for share in fixture['response']['shares']})
            self.assertEqual(body['presented']['state'], 'answer')
            for legacy in ('shares', 'proof', 'table', 'unallocated'):
                self.assertNotIn(legacy, body)

    def test_unavailable_and_not_ready_never_render(self):
        for body in [{'status': 'not_ready'}, {'status': 'unavailable', 'reason': 'school_not_supported'}]:
            with mock.patch('reports.views.preview.preview', return_value=body), mock.patch('reports.views.render_pdf') as render:
                response = self.get(HTTP_ACCEPT='application/pdf')
            self.assertEqual(response['Content-Type'], 'application/json')
            self.assertEqual(response.status_code, 409)
            self.assertEqual(response.json(), {'status': body['status'], 'reason': body.get('reason')})
            render.assert_not_called()

    def plant_fixture(self, title):
        case = copy.deepcopy(next(f for f in FIXTURES if f['title'] == title)['case'])
        case['changed_at'] = timezone.now().isoformat()
        session = self.client.session
        session[anonymous_case.SESSION_KEY] = case
        session.save()
        return case

    def test_a_null_school_case_whose_schools_differ_never_renders(self):
        case = self.plant_fixture('Differ: grandfather and full brother')
        self.assertIsNone(case['madhab'])
        with mock.patch('reports.views.render_pdf') as render:
            response = self.get(case['id'], HTTP_ACCEPT='application/pdf')
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json(), {'status': 'choose_school', 'reason': None})
        render.assert_not_called()

    def test_a_null_school_case_all_schools_agree_on_renders_the_pdf(self):
        case = self.plant_fixture('Agree: wife, son and daughter in every school')
        with mock.patch('reports.views.render_pdf', return_value=b'%PDF-test') as render:
            response = self.get(case['id'], HTTP_ACCEPT='application/pdf')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        body = render.call_args.args[1]
        self.assertEqual((body['status'], body['madhab'], body['agreement']), ('available', None, 'all'))

    def test_non_draft_and_failures_fail_closed_with_private_safe_logs(self):
        patches = [mock.patch('reports.views.report_status', return_value='other'),
                   mock.patch('reports.views.preview.preview', side_effect=RuntimeError('SECRET CASE CONTENT')),
                   mock.patch('reports.views.render_pdf', side_effect=OSError('SECRET CASE CONTENT'))]
        for patch in patches:
            with patch, self.assertLogs('reports.views', level='ERROR') as logs:
                response = self.get(HTTP_ACCEPT='application/pdf')
            self.assertEqual(response['Content-Type'], 'application/json')
            self.assertEqual(response.status_code, 503)
            self.assertNotIn('SECRET CASE CONTENT', ''.join(logs.output))
            self.assertNotIn('SECRET CASE CONTENT', response.content.decode())

    def test_accept_language_overrides_cookie(self):
        self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = 'en'
        languages = []
        def render(case, body):
            languages.append(translation.get_language())
            return b'%PDF-test'
        with mock.patch('reports.views.render_pdf', side_effect=render):
            self.assertEqual(self.get(HTTP_ACCEPT_LANGUAGE='ar').status_code, 200)
        self.assertEqual(languages, ['ar'])

    def test_throttle_is_30_per_hour(self):
        with mock.patch('reports.views.render_pdf', return_value=b'%PDF-test'):
            for _ in range(30):
                self.assertEqual(self.get().status_code, 200)
            response = self.get()
        self.assertEqual(response.status_code, 429)
        self.assertIn('Retry-After', response)


class BequestReportTests(SimpleTestCase):
    """Story 15.3: the draft PDF of a Country answer with an Obligatory bequest shows the presented block, not its own numbers."""

    def case_and_body(self, mutate=None):
        presented = json.loads((Path(settings.BASE_DIR) / 'contracts/fixtures/presented_result/country-bequest.json').read_text('utf-8'))
        if mutate:
            mutate(presented)
        heirs = [{'id': pid, 'relationship': relationship, 'gender': gender, 'name': name}
                 for pid, relationship, gender, name in (('W', 'wife', 'female', None), ('X', 'son', 'male', None),
                                                         ('G', 'son_of_son', 'male', 'Ghada'), ('H', 'daughter_of_son', 'female', 'Hamza'))]
        case = {'id': 'c1', 'deceased': {'gender': 'male', 'estate': '900'}, 'heirs': heirs, 'deaths': [],
                'country': {'preset_id': 'zy', 'preset_version': '2026-01-01'}}
        return case, {'presented': presented, 'basis': {'estate': '900'}}

    def test_the_group_row_remainder_note_and_steps_carry_the_presented_texts(self):
        from django.utils.html import escape
        case, body = self.case_and_body()
        block = body['presented']['bequest']
        html = render_html(case, body)
        for text in (block['label'], block['share']['text'], block['amount']['text'], block['remainder']['text'],
                     block['remainder']['amount']['text'], block['sources'][0]['text'], i18n.term('bequest.beneficiary_note', 'en')):
            self.assertIn(escape(text), html)
        for step in block['steps']:
            self.assertIn(escape(step['text']), html)
            self.assertIn(escape(step['sources'][0]['text']), html)
        self.assertEqual(html.count('data-bequest-group'), 1)
        self.assertEqual(html.count('data-bequest-table-note') if body['presented']['table'] else 1, 1)
        self.assertEqual(html.count(i18n.term('bequest.beneficiary_note', 'en')), 2)
        # the group row's fraction and amount equal the presented ones, and every row amount is the presented amount
        for row in body['presented']['rows']:
            self.assertIn(escape(row['share']['text']), html)
            self.assertIn(escape(row['amount']['text']), html)

    def test_a_zero_bequest_has_no_group_row_but_keeps_its_steps(self):
        def zero(presented):
            presented['bequest']['share']['fraction'] = {'numerator': 0, 'denominator': 1}
        case, body = self.case_and_body(zero)
        html = render_html(case, body)
        self.assertNotIn('data-bequest-group', html)
        self.assertIn('data-bequest-steps', html)

    def test_a_voluntary_part_is_a_line_of_its_own(self):
        case, body = self.case_and_body()
        self.assertNotIn('data-bequest-voluntary', render_html(case, body))

        def voluntary(presented):
            block = presented['bequest']
            block['share']['fraction'] = {'numerator': 0, 'denominator': 1}
            block['voluntary'] = {'label': 'Voluntary part', 'amount': block['amount'],
                                  'share': {'fraction': {'numerator': 1, 'denominator': 10}, 'text': '1/10', 'dir': 'ltr'}}
        html = render_html(*self.case_and_body(voluntary))
        self.assertIn('data-bequest-group', html)
        self.assertIn('data-bequest-voluntary', html)
        self.assertIn('Voluntary part', html)

    def test_a_school_report_has_none_of_it(self):
        case, body = self.case_and_body()
        fixture = next(f for f in AVAILABLE if f['title'] == 'Hanbali wife and son with an estate')
        school_case, school_body = fixture['case'], served(fixture)
        html = render_html(school_case, school_body)
        self.assertNotIn('data-bequest', html)
        self.assertIsNone(build_context(school_case, school_body)['bequest'])

    def test_a_named_predeceased_parent_is_named_on_the_steps(self):
        case, body = self.case_and_body()
        case['died_before'] = [{'id': 'S', 'gender': 'male', 'name': 'Salim', 'relationship': 'son'}]
        context = build_context(case, body)
        steps = context['bequest']['steps']
        self.assertEqual([s['names'] for s in steps if s['key'] == 'hypothetical_share'], [['Salim']])
        self.assertIn('Salim', render_html(case, body))

    def test_a_zero_share_beneficiary_is_not_named_in_the_group_row(self):
        def credit_g(presented):
            rows = {r['person']: r for r in presented['rows']}
            rows['G']['share'] = {'fraction': {'numerator': 0, 'denominator': 1}, 'text': '0/1', 'dir': 'ltr'}
            rows['G']['blocked'] = True
        case, body = self.case_and_body(credit_g)
        self.assertEqual(build_context(case, body)['bequest']['beneficiaries'], ['Hamza'])


class CivilLawReportTests(SimpleTestCase):
    """Story 16.4: the draft PDF shows the served civil-law notice once, after the School line."""

    def test_a_school_body_has_the_served_notice_once_in_ar_and_fr(self):
        from django.utils.html import escape
        fixture = next(f for f in AVAILABLE if f['title'] == 'Hanbali wife and son with an estate')
        for language in ('ar', 'fr'):
            with self.subTest(language=language):
                body = served(fixture, language)
                text = i18n.term('notice.civil_law', language)
                self.assertIn({'code': 'civil_law', 'text': text}, body['presented']['notices'])
                html = render_html(fixture['case'], body)
                self.assertEqual(html.count('data-notice="civil_law"'), 1)
                self.assertIn(f'<div class="notice" data-notice="civil_law"><p>{escape(text)}</p></div>', html)
                self.assertIn('class="notice-disclaimer"', html)
                self.assertEqual(build_context(fixture['case'], body)['civil_law'], text)

    def test_a_compare_all_four_agreement_body_has_the_notice_once_and_keeps_the_agreement_line(self):
        from django.utils.html import escape
        fixture = next(f for f in AVAILABLE if f['title'] == 'Agree: wife, son and daughter in every school')
        body = served(fixture, 'fr')
        text = i18n.term('notice.civil_law', 'fr')
        html = render_html(fixture['case'], body)
        self.assertEqual(html.count('data-notice="civil_law"'), 1)
        self.assertIn(f'<div class="notice" data-notice="civil_law"><p>{escape(text)}</p></div>', html)
        self.assertIn(escape(body['presented']['school_line']['text']), html)

    def test_a_body_without_an_estate_still_has_it(self):
        fixture = next(f for f in AVAILABLE if not f['response']['basis']['estate'])
        body = served(fixture, 'fr')
        self.assertEqual(render_html(fixture['case'], body).count('data-notice="civil_law"'), 1)

    def test_the_urdu_fixture_carries_the_served_text(self):
        from django.utils.html import escape
        from presentation.tests.test_locale_formatting import URDU, Patched
        fixture = next(f for f in AVAILABLE if f['response']['basis']['estate'] and not f['case'].get('deaths'))
        with Patched(**URDU), translation.override('ur'):
            body = served(fixture, 'ur')
            html = render_html(fixture['case'], body)
        text = next(n['text'] for n in body['presented']['notices'] if n['code'] == 'civil_law')
        self.assertIn('lang="ur"', html)
        self.assertIn('dir="rtl"', html)
        self.assertIn(f'data-notice="civil_law"><p>{escape(text)}</p>', html)


class LocaleBetaReportTests(SimpleTestCase):
    """Story 18.1: an unreviewed Locale's draft PDF opens with the Beta pill and note, before the result table."""

    def test_a_pending_locale_has_the_note_before_the_table_and_a_reviewed_one_does_not(self):
        from django.utils.html import escape
        fixture = next(f for f in AVAILABLE if f['title'] == 'Hanbali wife and son with an estate')
        with translation.override('en'):
            reviewed = served(fixture, 'en')
            self.assertNotIn('locale_beta', render_html(fixture['case'], reviewed))
            self.assertIsNone(build_context(fixture['case'], reviewed)['locale_beta'])
            body = copy.deepcopy(reviewed)
            text = i18n.term('notice.locale_beta', 'en')
            body['presented']['notices'].append({'code': 'locale_beta', 'text': text})
            html = render_html(fixture['case'], body)
        self.assertEqual(html.count('data-notice="locale_beta"'), 1)
        self.assertIn(f'<strong class="beta">{i18n.term("basis.beta", "en")}</strong> {escape(text)}', html)
        self.assertLess(html.index('data-notice="locale_beta"'), html.index('<table'))

    def test_real_pdf_text_has_the_locale_beta_label_and_note_before_the_first_share_row(self):
        from django.utils.translation import gettext
        try:
            import weasyprint  # noqa: F401
        except (OSError, ImportError) as error:
            self.skipTest(type(error).__name__ + ': WeasyPrint native libraries unavailable')
        if not shutil.which('pdftotext'):
            self.skipTest('pdftotext unavailable for PDF text extraction')
        fixture = next(f for f in AVAILABLE if f['title'] == 'Hanbali wife and son with an estate')
        for language in ('en', 'fr'):
            with self.subTest(language=language), translation.override(language):
                body = copy.deepcopy(served(fixture, language))
                note = i18n.term('notice.locale_beta', language)
                body['presented']['notices'].append({'code': 'locale_beta', 'text': note})
                pdf = render_pdf(fixture['case'], body)
                with tempfile.TemporaryDirectory() as directory:
                    path = Path(directory) / 'beta.pdf'
                    path.write_bytes(pdf)
                    text = pdf_text(path)
                flat = ' '.join(text.split())
                label = i18n.term('basis.beta', language)
                self.assertIn(' '.join(note.split()), flat)
                self.assertIn(label, flat)
                self.assertLess(flat.index(' '.join(note.split())), flat.index(' '.join(gettext('Heirs and shares').split())))
                self.assertLess(flat.index(label), flat.index(' '.join(gettext('Heirs and shares').split())))


class UrduReportTests(SimpleTestCase):
    """Story 18.2: the UJ-4 family in Urdu, Compare basis with an estate amount, as a draft PDF."""

    @staticmethod
    def uj4():
        fixture = next(f for f in AVAILABLE if f['title'] == 'Agree: wife, son and daughter in every school')
        case = copy.deepcopy(fixture['case'])
        case['currency'] = None  # implicit: the Locale's default currency applies (PKR for ur)
        return fixture, case

    def test_the_urdu_draft_is_rtl_naskh_with_beta_before_the_table_and_the_urdu_texts(self):
        from django.utils.html import escape
        fixture, case = self.uj4()
        from api import preview
        with translation.override('ur'):
            body = preview.preview(case, offer_prompt=False)
            html = render_html(case, body)
            context = build_context(case, body)
        self.assertIn('lang="ur"', html)
        self.assertIn('dir="rtl"', html)
        self.assertEqual(i18n.locale_config('ur')['pdf_font_stack'][0], 'Noto Naskh Arabic')
        self.assertIn('font-family: "Noto Naskh Arabic", "Noto Sans", sans-serif;', html)
        self.assertNotIn('Nastaliq', html)
        note = i18n.term('notice.locale_beta', 'ur')
        self.assertEqual(html.count('data-notice="locale_beta"'), 1)
        self.assertIn(f'<strong class="beta">{i18n.term("basis.beta", "ur")}</strong> {escape(note)}', html)
        self.assertLess(html.index('data-notice="locale_beta"'), html.index('<table'))
        # Each row's relationship cell has its own Urdu term, then its own Arabic original.
        import re
        cells = re.findall(r'<td><bdi lang="(\w+)" dir="(\w+)">([^<]*)</bdi> <bdi lang="ar" dir="rtl">\(([^<]*)\)</bdi></td>', html)
        expected = [('ur', 'rtl', row['relationship']['translated']['text'], row['relationship']['original']['text'])
                    for row in body['presented']['rows']]
        self.assertEqual(cells, expected)
        self.assertEqual([c[2:] for c in cells], [('بیوی', 'زوجة'), ('بیٹا', 'ابن'), ('بیٹی', 'بنت')])
        self.assertIn('html[lang="ur"] body { line-height: 1.7; }', html)
        self.assertIn('body { font-synthesis: none;', html)
        self.assertIn(i18n.term('comparison.same_in_all_schools', 'ur'), html)
        self.assertIn(f'data-notice="civil_law"><p>{escape(i18n.term("notice.civil_law", "ur"))}</p>', html)
        self.assertNotIn('Calculated under', html)
        # The estate amount is in PKR with Latin digits, and nowhere are there Arabic-Indic or extended digits.
        self.assertEqual(body['presented']['rows'][0]['amount']['currency'], 'PKR')
        self.assertEqual(context['estate'], 'Rs9,000.00')
        self.assertIn('Rs9,000.00', html)
        self.assertIsNone(__import__('re').search('[\u0660-\u0669\u06f0-\u06f9]', html))

    def test_the_urdu_draft_pdf_bytes_are_generated(self):
        try:
            import weasyprint  # noqa: F401
        except (OSError, ImportError) as error:
            self.skipTest(type(error).__name__ + ': WeasyPrint native libraries unavailable')
        fixture, case = self.uj4()
        from api import preview
        with translation.override('ur'):
            pdf = render_pdf(case, preview.preview(case, offer_prompt=False))
        self.assertTrue(pdf.startswith(b'%PDF'))
        self.assertGreater(len(pdf), 1000)

    def test_a_relationship_term_missing_in_urdu_renders_english_marked_en_ltr(self):
        import re
        from api import preview
        fixture, case = self.uj4()
        real = {code: i18n.catalog(code) for code in i18n.published_codes()}
        gap = type('Gap', (), {'terms': {k: v for k, v in real['ur'].terms.items() if k != 'relationship.son'}})()
        i18n.term.cache_clear()
        try:
            with mock.patch.object(i18n, 'catalog', side_effect=lambda code: gap if code == 'ur' else real[code]), \
                    translation.override('ur'):
                body = preview.preview(case, offer_prompt=False)
                html = render_html(case, body)
        finally:
            i18n.term.cache_clear()
        self.assertIn(f'<td><bdi lang="en" dir="ltr">{i18n.term("relationship.son", "en")}</bdi> <bdi lang="ar" dir="rtl">(ابن)</bdi></td>', html)
        self.assertEqual(len(re.findall(r'<td><bdi lang="ur" dir="rtl">', html)), 2)

    def test_real_pdf_text_has_the_urdu_beta_note_before_the_first_share_row(self):
        from django.utils.translation import gettext
        from api import preview
        try:
            import weasyprint  # noqa: F401
        except (OSError, ImportError) as error:
            self.skipTest(type(error).__name__ + ': WeasyPrint native libraries unavailable')
        if not shutil.which('pdftotext'):
            self.skipTest('pdftotext unavailable for PDF text extraction')
        fixture, case = self.uj4()
        with translation.override('ur'):
            body = preview.preview(case, offer_prompt=False)
            pdf = render_pdf(case, body)
            heading = gettext('Heirs and shares')
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'ur.pdf'
            path.write_bytes(pdf)
            text = pdf_text(path)
        flat = ' '.join(text.split())
        note = ' '.join(i18n.term('notice.locale_beta', 'ur').split())
        self.assertIn(note, flat)
        self.assertLess(flat.index(note), flat.index(' '.join(heading.split())))
        for row in body['presented']['rows']:
            self.assertIn(row['relationship']['translated']['text'], flat)


class HindiReportTests(SimpleTestCase):
    """Story 18.3: the Agree family in Hindi, Compare basis with an estate amount, as a draft PDF."""

    @staticmethod
    def agree():
        fixture = next(f for f in AVAILABLE if f['title'] == 'Agree: wife, son and daughter in every school')
        case = copy.deepcopy(fixture['case'])
        case['currency'] = None  # implicit: the Locale's default currency applies (INR for hi)
        return fixture, case

    def test_the_hindi_draft_is_ltr_devanagari_with_beta_before_the_table_and_the_hindi_texts(self):
        import re
        from django.utils.html import escape
        from api import preview
        fixture, case = self.agree()
        with translation.override('hi'):
            body = preview.preview(case, offer_prompt=False)
            html = render_html(case, body)
            context = build_context(case, body)
        self.assertIn('<html lang="hi" dir="ltr">', html)
        self.assertEqual(i18n.locale_config('hi')['pdf_font_stack'][0], 'Noto Sans Devanagari')
        self.assertIn('font-family: "Noto Sans Devanagari", "Noto Sans", "Noto Naskh Arabic", sans-serif;', html)
        note = i18n.term('notice.locale_beta', 'hi')
        self.assertEqual(html.count('data-notice="locale_beta"'), 1)
        self.assertIn(f'<strong class="beta">{i18n.term("basis.beta", "hi")}</strong> {escape(note)}', html)
        self.assertLess(html.index('data-notice="locale_beta"'), html.index('<table'))
        # Each row's relationship cell has its own Hindi term, then its own Arabic original.
        cells = re.findall(r'<td><bdi lang="(\w+)" dir="(\w+)">([^<]*)</bdi> <bdi lang="ar" dir="rtl">\(([^<]*)\)</bdi></td>', html)
        expected = [('hi', 'ltr', row['relationship']['translated']['text'], row['relationship']['original']['text'])
                    for row in body['presented']['rows']]
        self.assertEqual(cells, expected)
        self.assertEqual([c[2:] for c in cells], [('पत्नी', 'زوجة'), ('बेटा', 'ابن'), ('बेटी', 'بنت')])
        self.assertIn('html[lang="hi"] body { line-height: 1.6; }', html)
        self.assertIn('body { font-synthesis: none;', html)
        self.assertIn(i18n.term('comparison.same_in_all_schools', 'hi'), html)
        self.assertIn(f'data-notice="civil_law"><p>{escape(i18n.term("notice.civil_law", "hi"))}</p>', html)
        self.assertNotIn('Calculated under', html)
        # The estate amount is in INR with Latin digits, and nowhere are there Devanagari or Arabic digits.
        self.assertEqual(body['presented']['rows'][0]['amount']['currency'], 'INR')
        self.assertIn('\u20b9', context['estate'])
        self.assertTrue(re.search(r'[0-9]', context['estate']))
        self.assertIn(context['estate'], html)
        self.assertIsNone(re.search('[\u0660-\u0669\u06f0-\u06f9\u0966-\u096f]', html))

    def test_the_hindi_draft_pdf_bytes_are_generated(self):
        try:
            import weasyprint  # noqa: F401
        except (OSError, ImportError) as error:
            self.skipTest(type(error).__name__ + ': WeasyPrint native libraries unavailable')
        from api import preview
        fixture, case = self.agree()
        with translation.override('hi'):
            pdf = render_pdf(case, preview.preview(case, offer_prompt=False))
        self.assertTrue(pdf.startswith(b'%PDF'))
        self.assertGreater(len(pdf), 1000)

    def test_a_relationship_term_missing_in_hindi_renders_english_marked_en_ltr(self):
        import re
        from api import preview
        fixture, case = self.agree()
        real = {code: i18n.catalog(code) for code in i18n.published_codes()}
        gap = type('Gap', (), {'terms': {k: v for k, v in real['hi'].terms.items() if k != 'relationship.son'}})()
        i18n.term.cache_clear()
        try:
            with mock.patch.object(i18n, 'catalog', side_effect=lambda code: gap if code == 'hi' else real[code]), \
                    translation.override('hi'):
                body = preview.preview(case, offer_prompt=False)
                html = render_html(case, body)
        finally:
            i18n.term.cache_clear()
        self.assertIn(f'<td><bdi lang="en" dir="ltr">{i18n.term("relationship.son", "en")}</bdi> <bdi lang="ar" dir="rtl">(ابن)</bdi></td>', html)
        self.assertEqual(len(re.findall(r'<td><bdi lang="hi" dir="ltr">', html)), 2)

    @staticmethod
    def noto_devanagari_installed():
        from i18n.glyphs import installed_fonts
        try:
            return 'Noto Sans Devanagari' in installed_fonts()
        except (FileNotFoundError, subprocess.CalledProcessError):
            return False

    def test_real_pdf_text_has_the_hindi_beta_note_before_the_first_share_row(self):
        from django.utils.translation import gettext
        from api import preview
        try:
            import weasyprint  # noqa: F401
        except (OSError, ImportError) as error:
            self.skipTest(type(error).__name__ + ': WeasyPrint native libraries unavailable')
        if not shutil.which('pdftotext'):
            self.skipTest('pdftotext unavailable for PDF text extraction')
        fixture, case = self.agree()
        with translation.override('hi'):
            body = preview.preview(case, offer_prompt=False)
            pdf = render_pdf(case, body)
            heading = gettext('Heirs and shares')
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'hi.pdf'
            path.write_bytes(pdf)
            text = pdf_text(path)
            fonts = subprocess.run(['pdffonts', str(path)], capture_output=True, check=True).stdout.decode() if shutil.which('pdffonts') else None
        def squash(value):
            # pdftotext mangles Devanagari: it drops, moves or duplicates the pre-base vowel sign U+093F and inserts
            # spaces inside words, so compare without whitespace and without that sign.
            return ''.join(value.split()).replace('\u093f', '')

        flat = squash(text)
        head = squash(heading)
        note = squash(i18n.term('notice.locale_beta', 'hi'))
        self.assertIn(note, flat)
        self.assertLess(flat.index(note), flat.index(head))
        pill = squash(i18n.term('basis.beta', 'hi'))
        self.assertIn(pill, flat)
        self.assertLess(flat.index(pill), flat.index(head))
        # The embedded-face check needs the registry face installed. CI installs fonts-noto-core, and there
        # `python -m i18n.glyphs` fails if it is missing; a machine without it substitutes a system face.
        if fonts is not None and self.noto_devanagari_installed():
            # pdffonts spells the face 'Noto-Sans-Devanagari' on Poppler in CI and 'NotoSansDevanagari' elsewhere.
            self.assertIn('NotoSansDevanagari', fonts.replace(' ', '').replace('-', ''))
        for row in body['presented']['rows']:
            self.assertIn(squash(row['relationship']['translated']['text']), flat)


class IndonesianReportTests(SimpleTestCase):
    """Story 18.4: the Agree family in Indonesian, Compare basis with an estate amount, as a draft PDF."""

    @staticmethod
    def agree():
        fixture = next(f for f in AVAILABLE if f['title'] == 'Agree: wife, son and daughter in every school')
        case = copy.deepcopy(fixture['case'])
        case['currency'] = None  # implicit: the Locale's default currency applies (IDR for id)
        return fixture, case

    def test_the_indonesian_draft_is_ltr_noto_sans_with_beta_before_the_table_and_the_indonesian_texts(self):
        import re
        from django.utils.html import escape
        from api import preview
        fixture, case = self.agree()
        with translation.override('id'):
            body = preview.preview(case, offer_prompt=False)
            html = render_html(case, body)
            context = build_context(case, body)
        self.assertIn('<html lang="id" dir="ltr">', html)
        self.assertEqual(i18n.locale_config('id')['pdf_font_stack'], ['Noto Sans', 'Noto Naskh Arabic'])
        self.assertIn('font-family: "Noto Sans", "Noto Naskh Arabic", sans-serif;', html)
        note = i18n.term('notice.locale_beta', 'id')
        self.assertEqual(html.count('data-notice="locale_beta"'), 1)
        self.assertIn(f'<strong class="beta">{i18n.term("basis.beta", "id")}</strong> {escape(note)}', html)
        self.assertLess(html.index('data-notice="locale_beta"'), html.index('<table'))
        cells = re.findall(r'<td><bdi lang="(\w+)" dir="(\w+)">([^<]*)</bdi> <bdi lang="ar" dir="rtl">\(([^<]*)\)</bdi></td>', html)
        expected = [('id', 'ltr', row['relationship']['translated']['text'], row['relationship']['original']['text'])
                    for row in body['presented']['rows']]
        self.assertEqual(cells, expected)
        self.assertEqual([c[2:] for c in cells], [('Istri', 'زوجة'), ('Anak laki-laki', 'ابن'), ('Anak perempuan', 'بنت')])
        self.assertIn(i18n.term('comparison.same_in_all_schools', 'id'), html)
        self.assertIn(f'data-notice="civil_law"><p>{escape(i18n.term("notice.civil_law", "id"))}</p>', html)
        self.assertNotIn('Calculated under', html)
        # The estate amount is in IDR with this Locale's separators.
        self.assertEqual(body['presented']['rows'][0]['amount']['currency'], 'IDR')
        self.assertTrue(re.fullmatch(r'Rp\d{1,3}(?:\.\d{3})+,\d{2}', context['estate']), context['estate'])
        self.assertIn(context['estate'], html)

    def test_the_indonesian_draft_pdf_bytes_are_generated(self):
        try:
            import weasyprint  # noqa: F401
        except (OSError, ImportError) as error:
            self.skipTest(type(error).__name__ + ': WeasyPrint native libraries unavailable')
        from api import preview
        fixture, case = self.agree()
        with translation.override('id'):
            pdf = render_pdf(case, preview.preview(case, offer_prompt=False))
        self.assertTrue(pdf.startswith(b'%PDF'))
        self.assertGreater(len(pdf), 1000)

    def test_real_pdf_text_has_the_indonesian_beta_note_before_the_first_share_row(self):
        from django.utils.translation import gettext
        from api import preview
        try:
            import weasyprint  # noqa: F401
        except (OSError, ImportError) as error:
            self.skipTest(type(error).__name__ + ': WeasyPrint native libraries unavailable')
        if not shutil.which('pdftotext'):
            self.skipTest('pdftotext unavailable for PDF text extraction')
        fixture, case = self.agree()
        with translation.override('id'):
            body = preview.preview(case, offer_prompt=False)
            pdf = render_pdf(case, body)
            heading = gettext('Heirs and shares')
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'id.pdf'
            path.write_bytes(pdf)
            text = pdf_text(path)
        flat = ' '.join(text.split())
        note = ' '.join(i18n.term('notice.locale_beta', 'id').split())
        self.assertIn(note, flat)
        self.assertLess(flat.index(note), flat.index(' '.join(heading.split())))
        pill = i18n.term('basis.beta', 'id')
        self.assertIn(pill, flat)
        self.assertLess(flat.index(pill), flat.index(' '.join(heading.split())))
        for row in body['presented']['rows']:
            self.assertIn(row['relationship']['translated']['text'], flat)


class MalayReportTests(SimpleTestCase):
    """Story 18.4: the Agree family in Malay, Compare basis with an estate amount, as a draft PDF."""

    @staticmethod
    def agree():
        fixture = next(f for f in AVAILABLE if f['title'] == 'Agree: wife, son and daughter in every school')
        case = copy.deepcopy(fixture['case'])
        case['currency'] = None  # implicit: the Locale's default currency applies (MYR for ms)
        return fixture, case

    def test_the_malay_draft_is_ltr_noto_sans_with_beta_before_the_table_and_the_malay_texts(self):
        import re
        from django.utils.html import escape
        from api import preview
        fixture, case = self.agree()
        with translation.override('ms'):
            body = preview.preview(case, offer_prompt=False)
            html = render_html(case, body)
            context = build_context(case, body)
        self.assertIn('<html lang="ms" dir="ltr">', html)
        self.assertEqual(i18n.locale_config('ms')['pdf_font_stack'], ['Noto Sans', 'Noto Naskh Arabic'])
        self.assertIn('font-family: "Noto Sans", "Noto Naskh Arabic", sans-serif;', html)
        note = i18n.term('notice.locale_beta', 'ms')
        self.assertEqual(html.count('data-notice="locale_beta"'), 1)
        self.assertIn(f'<strong class="beta">{i18n.term("basis.beta", "ms")}</strong> {escape(note)}', html)
        self.assertLess(html.index('data-notice="locale_beta"'), html.index('<table'))
        cells = re.findall(r'<td><bdi lang="(\w+)" dir="(\w+)">([^<]*)</bdi> <bdi lang="ar" dir="rtl">\(([^<]*)\)</bdi></td>', html)
        expected = [('ms', 'ltr', row['relationship']['translated']['text'], row['relationship']['original']['text'])
                    for row in body['presented']['rows']]
        self.assertEqual(cells, expected)
        self.assertEqual([c[2:] for c in cells], [('Isteri', 'زوجة'), ('Anak lelaki', 'ابن'), ('Anak perempuan', 'بنت')])
        self.assertIn(i18n.term('comparison.same_in_all_schools', 'ms'), html)
        self.assertIn(f'data-notice="civil_law"><p>{escape(i18n.term("notice.civil_law", "ms"))}</p>', html)
        self.assertNotIn('Calculated under', html)
        # The estate amount is in MYR with this Locale's separators.
        self.assertEqual(body['presented']['rows'][0]['amount']['currency'], 'MYR')
        self.assertTrue(re.fullmatch(r'RM\d{1,3}(?:,\d{3})+\.\d{2}', context['estate']), context['estate'])
        self.assertIn(context['estate'], html)

    def test_the_malay_draft_pdf_bytes_are_generated(self):
        try:
            import weasyprint  # noqa: F401
        except (OSError, ImportError) as error:
            self.skipTest(type(error).__name__ + ': WeasyPrint native libraries unavailable')
        from api import preview
        fixture, case = self.agree()
        with translation.override('ms'):
            pdf = render_pdf(case, preview.preview(case, offer_prompt=False))
        self.assertTrue(pdf.startswith(b'%PDF'))
        self.assertGreater(len(pdf), 1000)

    def test_real_pdf_text_has_the_malay_beta_note_before_the_first_share_row(self):
        from django.utils.translation import gettext
        from api import preview
        try:
            import weasyprint  # noqa: F401
        except (OSError, ImportError) as error:
            self.skipTest(type(error).__name__ + ': WeasyPrint native libraries unavailable')
        if not shutil.which('pdftotext'):
            self.skipTest('pdftotext unavailable for PDF text extraction')
        fixture, case = self.agree()
        with translation.override('ms'):
            body = preview.preview(case, offer_prompt=False)
            pdf = render_pdf(case, body)
            heading = gettext('Heirs and shares')
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'ms.pdf'
            path.write_bytes(pdf)
            text = pdf_text(path)
        flat = ' '.join(text.split())
        note = ' '.join(i18n.term('notice.locale_beta', 'ms').split())
        self.assertIn(note, flat)
        self.assertLess(flat.index(note), flat.index(' '.join(heading.split())))
        pill = i18n.term('basis.beta', 'ms')
        self.assertIn(pill, flat)
        self.assertLess(flat.index(pill), flat.index(' '.join(heading.split())))
        for row in body['presented']['rows']:
            self.assertIn(row['relationship']['translated']['text'], flat)


class TurkishReportTests(SimpleTestCase):
    """Story 18.5: the Agree family in Turkish, Compare basis with an estate amount, as a draft PDF."""

    # Every Turkish letter outside ASCII: dotted İ and dotless ı, ğ ş ö ü ç.
    NAME = 'İsmail Çağlar Şükrü Öğüt ığdır köşk seçim'

    @classmethod
    def agree(cls):
        fixture = next(f for f in AVAILABLE if f['title'] == 'Agree: wife, son and daughter in every school')
        case = copy.deepcopy(fixture['case'])
        case['currency'] = None  # implicit: the Locale's default currency applies (TRY for tr)
        return fixture, case

    @classmethod
    def named(cls):
        fixture, case = cls.agree()
        case['heirs'][0]['name'] = cls.NAME
        return fixture, case

    def test_the_turkish_draft_is_ltr_noto_sans_with_beta_before_the_table_and_the_turkish_texts(self):
        import re
        from django.utils.html import escape
        from api import preview
        fixture, case = self.agree()
        with translation.override('tr'):
            body = preview.preview(case, offer_prompt=False)
            html = render_html(case, body)
            context = build_context(case, body)
        self.assertIn('<html lang="tr" dir="ltr">', html)
        self.assertEqual(i18n.locale_config('tr')['pdf_font_stack'], ['Noto Sans', 'Noto Naskh Arabic'])
        self.assertIn('font-family: "Noto Sans", "Noto Naskh Arabic", sans-serif;', html)
        note = i18n.term('notice.locale_beta', 'tr')
        self.assertEqual(html.count('data-notice="locale_beta"'), 1)
        self.assertIn(f'<strong class="beta">{i18n.term("basis.beta", "tr")}</strong> {escape(note)}', html)
        self.assertLess(html.index('data-notice="locale_beta"'), html.index('<table'))
        cells = re.findall(r'<td><bdi lang="(\w+)" dir="(\w+)">([^<]*)</bdi> <bdi lang="ar" dir="rtl">\(([^<]*)\)</bdi></td>', html)
        expected = [('tr', 'ltr', row['relationship']['translated']['text'], row['relationship']['original']['text'])
                    for row in body['presented']['rows']]
        self.assertEqual(cells, expected)
        self.assertEqual([c[2:] for c in cells], [('Karı', 'زوجة'), ('Oğul', 'ابن'), ('Kız', 'بنت')])
        self.assertIn(i18n.term('comparison.same_in_all_schools', 'tr'), html)
        self.assertIn(f'data-notice="civil_law"><p>{escape(i18n.term("notice.civil_law", "tr"))}</p>', html)
        self.assertNotIn('Calculated under', html)
        self.assertNotIn('mezhebine göre hesaplandı', html)
        # The estate amount is in TRY with this Locale's separators: a dot for thousands and a comma for decimals.
        self.assertEqual(body['presented']['rows'][0]['amount']['currency'], 'TRY')
        self.assertTrue(re.fullmatch(r'\u20ba\d{1,3}(?:\.\d{3})+,\d{2}', context['estate']), context['estate'])
        self.assertIn(context['estate'], html)

    def test_the_turkish_draft_keeps_dotted_and_dotless_i_and_the_other_turkish_letters(self):
        from django.utils.html import escape
        from api import preview
        fixture, case = self.named()
        with translation.override('tr'):
            body = preview.preview(case, offer_prompt=False)
            html = render_html(case, body)
        for letter in 'İığşöüç':
            self.assertIn(letter, self.NAME)
        self.assertIn(escape(self.NAME), html)
        # Turkish labels with dotted and dotless i reach the HTML unchanged, and nothing in the report cases the text.
        self.assertIn('Miras bırakan', html)
        self.assertNotIn('text-transform', html)

    def test_the_turkish_draft_pdf_bytes_are_generated(self):
        try:
            import weasyprint  # noqa: F401
        except (OSError, ImportError) as error:
            self.skipTest(type(error).__name__ + ': WeasyPrint native libraries unavailable')
        from api import preview
        fixture, case = self.named()
        with translation.override('tr'):
            pdf = render_pdf(case, preview.preview(case, offer_prompt=False))
        self.assertTrue(pdf.startswith(b'%PDF'))
        self.assertGreater(len(pdf), 1000)

    def test_real_pdf_text_has_the_turkish_beta_note_before_the_first_share_row_and_the_turkish_letters(self):
        from django.utils.translation import gettext
        from api import preview
        try:
            import weasyprint  # noqa: F401
        except (OSError, ImportError) as error:
            self.skipTest(type(error).__name__ + ': WeasyPrint native libraries unavailable')
        if not shutil.which('pdftotext'):
            self.skipTest('pdftotext unavailable for PDF text extraction')
        fixture, case = self.named()
        with translation.override('tr'):
            body = preview.preview(case, offer_prompt=False)
            pdf = render_pdf(case, body)
            heading = gettext('Heirs and shares')
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'tr.pdf'
            path.write_bytes(pdf)
            text = pdf_text(path)
        flat = ' '.join(text.split())
        note = ' '.join(i18n.term('notice.locale_beta', 'tr').split())
        self.assertIn(note, flat)
        self.assertLess(flat.index(note), flat.index(' '.join(heading.split())))
        pill = i18n.term('basis.beta', 'tr')
        self.assertIn(pill, flat)
        self.assertLess(flat.index(pill), flat.index(' '.join(heading.split())))
        for row in body['presented']['rows']:
            self.assertIn(row['relationship']['translated']['text'], flat)
        # The dotted and dotless i and the other Turkish letters survive the PDF.
        self.assertIn(self.NAME, flat)


class GermanReportTests(SimpleTestCase):
    """Story 19.1: German drafts, from the Agree family and from a Country answer with the longest relationship label."""

    NAME = 'Jörg Jäger Ärger Übel Öztürk Straße'
    LONGEST = 'Sohn des väterlichen Halbbruders des Vaters'

    @staticmethod
    def agree(name=None):
        fixture = next(f for f in AVAILABLE if f['title'] == 'Agree: wife, son and daughter in every school')
        case = copy.deepcopy(fixture['case'])
        case['currency'] = None  # implicit: the Locale's default currency applies (EUR for de)
        case['deceased']['estate'] = '1234567.50'
        case['heirs'][0]['name'] = name
        return case

    def widest(self):
        """An Egyptian answer: a bequest beneficiary row and a son of the father's half-brother, with large amounts."""
        from api import preview
        from presets import registry
        override = override_settings(PRESETS_ALLOW_UNCHECKED=True)
        override.enable()
        registry._build.cache_clear()
        self.addCleanup(registry._build.cache_clear)
        self.addCleanup(override.disable)
        heirs = [{'id': pid, 'relationship': relationship, 'gender': gender, 'name': None}
                 for pid, relationship, gender in (('W', 'wife', 'female'), ('T', 'daughter', 'female'),
                                                   ('P', 'son_of_paternal_uncle', 'male'), ('N', 'son_of_daughter', 'male'))]
        case = {'id': 'c1', 'deceased': {'gender': 'male', 'estate': '1234567.50'}, 'heirs': heirs, 'deaths': [],
                'madhab': None, 'currency': {'code': 'EUR', 'explicit': True},
                'country': {'preset_id': 'eg', 'preset_version': '2017-12-31'},
                'died_before': [{'id': 'S', 'gender': 'female', 'name': None, 'relationship': 'daughter'}],
                'edges': [{'kind': 'parent_of', 'from': 'S', 'to': 'N'}],
                'offsets': [{'kind': kind, 'person': 'N', 'amount': '0'} for kind in ('gift', 'bequest')],
                'answers': [{'question': q, 'person': None, 'value': False}
                            for q in ('pregnancy', 'killing', 'mixed_religion', 'unknown_death_order')]}
        with translation.override('de'):
            body = preview.preview(case, offer_prompt=False)
        self.assertEqual(body['status'], 'available', body.get('reason'))
        return case, body

    def require_pdf(self):
        try:
            import weasyprint  # noqa: F401
        except (OSError, ImportError) as error:
            self.skipTest(type(error).__name__ + ': WeasyPrint native libraries unavailable')
        if not shutil.which('pdftotext'):
            self.skipTest('pdftotext unavailable for PDF text extraction')

    def pdf_flat(self, case, body):
        with translation.override('de'):
            pdf = render_pdf(case, body)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'de.pdf'
            path.write_bytes(pdf)
            return ' '.join(pdf_text(path).split())

    def test_the_german_draft_is_ltr_with_beta_before_the_table_and_german_formats(self):
        import re
        from django.utils.html import escape
        from api import preview
        case = self.agree()
        with translation.override('de'):
            body = preview.preview(case, offer_prompt=False)
            html = render_html(case, body)
            context = build_context(case, body)
        self.assertIn('<html lang="de" dir="ltr">', html)
        self.assertIn('font-family: "Noto Sans", "Noto Naskh Arabic", sans-serif;', html)
        note = i18n.term('notice.locale_beta', 'de')
        self.assertIn(f'<strong class="beta">{i18n.term("basis.beta", "de")}</strong> {escape(note)}', html)
        self.assertLess(html.index('data-notice="locale_beta"'), html.index('<table'))
        cells = re.findall(r'<td><bdi lang="(\w+)" dir="(\w+)">([^<]*)</bdi> <bdi lang="ar" dir="rtl">\(([^<]*)\)</bdi></td>', html)
        self.assertEqual(cells, [('de', 'ltr', 'Ehefrau', 'زوجة'), ('de', 'ltr', 'Sohn', 'ابن'), ('de', 'ltr', 'Tochter', 'بنت')])
        self.assertIn(i18n.term('comparison.same_in_all_schools', 'de'), html)
        self.assertIn(f'data-notice="civil_law"><p>{escape(i18n.term("notice.civil_law", "de"))}</p>', html)
        self.assertEqual(context['estate'], '1.234.567,50\xa0€')
        self.assertIn(context['estate'], html)
        # The generation stamp is the shared medium date and UTC time; long dates are checked on the Country line.
        self.assertRegex(context['generated'], r'^\d{2}\.\d{2}\.\d{4}, \d{2}:\d{2} UTC$')

    def test_the_german_draft_keeps_umlauts_and_sharp_s(self):
        from django.utils.html import escape
        from api import preview
        case = self.agree(self.NAME)
        with translation.override('de'):
            body = preview.preview(case, offer_prompt=False)
            html = render_html(case, body)
        for letter in 'äöüÄÖÜß':
            self.assertIn(letter, self.NAME)
        self.assertIn(escape(self.NAME), html)

    def test_a_german_country_law_draft_has_the_country_notices_and_no_civil_law_notice(self):
        from django.utils.html import escape
        case, body = self.widest()
        codes = [notice['code'] for notice in body['presented']['notices']]
        self.assertNotIn('civil_law', codes)
        with translation.override('de'):
            html = render_html(case, body)
        self.assertNotIn('data-notice="civil_law"', html)
        self.assertIn(escape(body['presented']['school_line']['text']), html)
        self.assertIn('Landesrecht: Ägypten, Version vom 31. Dezember 2017', html)
        notices = {notice['code']: notice['text'] for notice in body['presented']['notices']}
        self.assertIn('country_notice', notices)
        self.assertEqual(notices['country_notice'], i18n.term('preset.eg.notice', 'de'))
        self.assertIn(escape(notices['country_notice']), html)

    def test_the_widest_german_table_keeps_numeric_cells_and_headers_unbreakable(self):
        case, body = self.widest()
        with translation.override('de'):
            html = render_html(case, body)
        self.assertIn(self.LONGEST, html)
        self.assertIn(i18n.term('bequest.beneficiary_note', 'de'), html)
        self.assertIn('th { overflow-wrap: normal; } td.num { white-space: nowrap; overflow-wrap: normal; }', html)
        for row in body['presented']['rows']:
            self.assertIn(f'<td class="num"><bdi dir="{row["amount"]["dir"]}">{row["amount"]["text"]}</bdi></td>', html)

    def test_real_widest_german_pdf_text_keeps_amounts_fractions_and_headers_whole(self):
        from django.utils.translation import gettext
        self.require_pdf()
        case, body = self.widest()
        flat = self.pdf_flat(case, body)
        with translation.override('de'):
            headers = [gettext(word) for word in ('Name', 'Relationship', 'Fraction', 'Percentage', 'Kirat', 'Amount')]
        for row in body['presented']['rows']:
            for text in (row['amount']['text'], row['share']['text']):
                self.assertIn(' '.join(text.split()), flat)
        for header in headers:
            self.assertIn(header, flat)

    def test_real_german_pdf_text_has_the_beta_note_before_the_shares_and_the_german_letters(self):
        from django.utils.translation import gettext
        from api import preview
        self.require_pdf()
        case = self.agree(self.NAME)
        with translation.override('de'):
            body = preview.preview(case, offer_prompt=False)
            heading = gettext('Heirs and shares')
        flat = self.pdf_flat(case, body)
        note = ' '.join(i18n.term('notice.locale_beta', 'de').split())
        self.assertIn(note, flat)
        self.assertLess(flat.index(note), flat.index(' '.join(heading.split())))
        for row in body['presented']['rows']:
            self.assertIn(row['relationship']['translated']['text'], flat)
        self.assertIn(self.NAME, flat)
        self.assertIn('1.234.567,50 €', flat)


class SpanishReportTests(SimpleTestCase):
    """Story 19.2: Spanish drafts, from the Agree family and from a Country answer with the longest relationship label."""

    NAME = 'Íñigo Tomás Gómez Núñez Pingüino José María Raúl Ñandú ¿¡'
    LONGEST = 'Hijo del tío paterno consanguíneo'

    @staticmethod
    def agree(name=None):
        fixture = next(f for f in AVAILABLE if f['title'] == 'Agree: wife, son and daughter in every school')
        case = copy.deepcopy(fixture['case'])
        case['currency'] = None  # implicit: the Locale's default currency applies (EUR for es)
        case['deceased']['estate'] = '1234567.50'
        case['heirs'][0]['name'] = name
        return case

    def widest(self):
        """An Egyptian answer: a bequest beneficiary row and a son of the father's half-brother, with large amounts."""
        from api import preview
        from presets import registry
        override = override_settings(PRESETS_ALLOW_UNCHECKED=True)
        override.enable()
        registry._build.cache_clear()
        self.addCleanup(registry._build.cache_clear)
        self.addCleanup(override.disable)
        heirs = [{'id': pid, 'relationship': relationship, 'gender': gender, 'name': None}
                 for pid, relationship, gender in (('W', 'wife', 'female'), ('T', 'daughter', 'female'),
                                                   ('P', 'son_of_paternal_uncle', 'male'), ('N', 'son_of_daughter', 'male'))]
        case = {'id': 'c1', 'deceased': {'gender': 'male', 'estate': '1234567.50'}, 'heirs': heirs, 'deaths': [],
                'madhab': None, 'currency': {'code': 'EUR', 'explicit': True},
                'country': {'preset_id': 'eg', 'preset_version': '2017-12-31'},
                'died_before': [{'id': 'S', 'gender': 'female', 'name': None, 'relationship': 'daughter'}],
                'edges': [{'kind': 'parent_of', 'from': 'S', 'to': 'N'}],
                'offsets': [{'kind': kind, 'person': 'N', 'amount': '0'} for kind in ('gift', 'bequest')],
                'answers': [{'question': q, 'person': None, 'value': False}
                            for q in ('pregnancy', 'killing', 'mixed_religion', 'unknown_death_order')]}
        with translation.override('es'):
            body = preview.preview(case, offer_prompt=False)
        self.assertEqual(body['status'], 'available', body.get('reason'))
        return case, body

    def require_pdf(self):
        try:
            import weasyprint  # noqa: F401
        except (OSError, ImportError) as error:
            self.skipTest(type(error).__name__ + ': WeasyPrint native libraries unavailable')
        if not shutil.which('pdftotext'):
            self.skipTest('pdftotext unavailable for PDF text extraction')

    def pdf_flat(self, case, body):
        with translation.override('es'):
            pdf = render_pdf(case, body)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'es.pdf'
            path.write_bytes(pdf)
            return ' '.join(pdf_text(path).split())

    def test_the_spanish_draft_is_ltr_with_beta_before_the_table_and_spanish_formats(self):
        import re
        from django.utils.html import escape
        from api import preview
        case = self.agree()
        with translation.override('es'):
            body = preview.preview(case, offer_prompt=False)
            html = render_html(case, body)
            context = build_context(case, body)
        self.assertIn('<html lang="es" dir="ltr">', html)
        self.assertIn('font-family: "Noto Sans", "Noto Naskh Arabic", sans-serif;', html)
        note = i18n.term('notice.locale_beta', 'es')
        self.assertIn(f'<strong class="beta">{i18n.term("basis.beta", "es")}</strong> {escape(note)}', html)
        self.assertLess(html.index('data-notice="locale_beta"'), html.index('<table'))
        cells = re.findall(r'<td><bdi lang="(\w+)" dir="(\w+)">([^<]*)</bdi> <bdi lang="ar" dir="rtl">\(([^<]*)\)</bdi></td>', html)
        self.assertEqual(cells, [('es', 'ltr', 'Esposa', 'زوجة'), ('es', 'ltr', 'Hijo', 'ابن'), ('es', 'ltr', 'Hija', 'بنت')])
        self.assertIn(i18n.term('comparison.same_in_all_schools', 'es'), html)
        self.assertIn(f'data-notice="civil_law"><p>{escape(i18n.term("notice.civil_law", "es"))}</p>', html)
        self.assertEqual(context['estate'], '1.234.567,50\xa0€')
        self.assertIn(context['estate'], html)
        # The generation stamp is the shared medium date and UTC time; long dates are checked on the Country line.
        self.assertRegex(context['generated'], r'^\d{1,2} \w{3,4} \d{4}, \d{1,2}:\d{2} UTC$')

    def test_the_spanish_draft_keeps_accents_enye_and_inverted_marks(self):
        from django.utils.html import escape
        from api import preview
        case = self.agree(self.NAME)
        with translation.override('es'):
            body = preview.preview(case, offer_prompt=False)
            html = render_html(case, body)
        for letter in 'áéíóúüñÑ¿¡':
            self.assertIn(letter, self.NAME)
        self.assertIn(escape(self.NAME), html)

    def test_a_four_digit_amount_is_printed_as_babel_writes_it(self):
        from api import preview
        case = self.agree()
        case['deceased']['estate'] = '1234.50'
        with translation.override('es'):
            context = build_context(case, preview.preview(case, offer_prompt=False))
        # The actual Babel output for Spanish: this version groups four-digit amounts too.
        self.assertEqual(context['estate'], '1.234,50\xa0€')

    def test_a_spanish_country_law_draft_has_the_country_notices_and_no_civil_law_notice(self):
        from django.utils.html import escape
        case, body = self.widest()
        codes = [notice['code'] for notice in body['presented']['notices']]
        self.assertNotIn('civil_law', codes)
        with translation.override('es'):
            html = render_html(case, body)
        self.assertNotIn('data-notice="civil_law"', html)
        self.assertIn(escape(body['presented']['school_line']['text']), html)
        self.assertIn('Ley del país: Egipto, versión del 31 de diciembre de 2017', html)
        notices = {notice['code']: notice['text'] for notice in body['presented']['notices']}
        self.assertIn('country_notice', notices)
        self.assertEqual(notices['country_notice'], i18n.term('preset.eg.notice', 'es'))
        self.assertIn(escape(notices['country_notice']), html)

    def test_the_widest_spanish_table_keeps_numeric_cells_and_headers_unbreakable(self):
        case, body = self.widest()
        with translation.override('es'):
            html = render_html(case, body)
        self.assertIn(self.LONGEST, html)
        self.assertIn(i18n.term('bequest.beneficiary_note', 'es'), html)
        self.assertIn('th { overflow-wrap: normal; } td.num { white-space: nowrap; overflow-wrap: normal; }', html)
        for row in body['presented']['rows']:
            self.assertIn(f'<td class="num"><bdi dir="{row["amount"]["dir"]}">{row["amount"]["text"]}</bdi></td>', html)

    def test_real_widest_spanish_pdf_text_keeps_amounts_fractions_and_headers_whole(self):
        from django.utils.translation import gettext
        self.require_pdf()
        case, body = self.widest()
        flat = self.pdf_flat(case, body)
        with translation.override('es'):
            headers = [gettext(word) for word in ('Name', 'Relationship', 'Fraction', 'Percentage', 'Kirat', 'Amount')]
        for row in body['presented']['rows']:
            for text in (row['amount']['text'], row['share']['text']):
                self.assertIn(' '.join(text.split()), flat)
        for header in headers:
            self.assertIn(header, flat)

    def test_real_spanish_pdf_text_has_the_beta_note_before_the_shares_and_the_spanish_letters(self):
        from django.utils.translation import gettext
        from api import preview
        self.require_pdf()
        case = self.agree(self.NAME)
        with translation.override('es'):
            body = preview.preview(case, offer_prompt=False)
            heading = gettext('Heirs and shares')
        flat = self.pdf_flat(case, body)
        note = ' '.join(i18n.term('notice.locale_beta', 'es').split())
        self.assertIn(note, flat)
        self.assertLess(flat.index(note), flat.index(' '.join(heading.split())))
        for row in body['presented']['rows']:
            self.assertIn(row['relationship']['translated']['text'], flat)
        self.assertIn(self.NAME, flat)
        self.assertIn('1.234.567,50 €', flat)


class ItalianReportTests(SimpleTestCase):
    """Story 19.3: Italian drafts, from the Agree family and from a Country answer with the longest relationship label."""

    NAME = 'Niccolò Perché Così Più Caffè Lunedì Virtù Città Èlena'
    LONGEST = 'Figlio dello zio paterno consanguineo'

    @staticmethod
    def agree(name=None):
        fixture = next(f for f in AVAILABLE if f['title'] == 'Agree: wife, son and daughter in every school')
        case = copy.deepcopy(fixture['case'])
        case['currency'] = None  # implicit: the Locale's default currency applies (EUR for it)
        case['deceased']['estate'] = '1234567.50'
        case['heirs'][0]['name'] = name
        return case

    def widest(self):
        """An Egyptian answer: a bequest beneficiary row and a son of the father's half-brother, with large amounts."""
        from api import preview
        from presets import registry
        override = override_settings(PRESETS_ALLOW_UNCHECKED=True)
        override.enable()
        registry._build.cache_clear()
        self.addCleanup(registry._build.cache_clear)
        self.addCleanup(override.disable)
        heirs = [{'id': pid, 'relationship': relationship, 'gender': gender, 'name': None}
                 for pid, relationship, gender in (('W', 'wife', 'female'), ('T', 'daughter', 'female'),
                                                   ('P', 'son_of_paternal_uncle', 'male'), ('N', 'son_of_daughter', 'male'))]
        case = {'id': 'c1', 'deceased': {'gender': 'male', 'estate': '1234567.50'}, 'heirs': heirs, 'deaths': [],
                'madhab': None, 'currency': {'code': 'EUR', 'explicit': True},
                'country': {'preset_id': 'eg', 'preset_version': '2017-12-31'},
                'died_before': [{'id': 'S', 'gender': 'female', 'name': None, 'relationship': 'daughter'}],
                'edges': [{'kind': 'parent_of', 'from': 'S', 'to': 'N'}],
                'offsets': [{'kind': kind, 'person': 'N', 'amount': '0'} for kind in ('gift', 'bequest')],
                'answers': [{'question': q, 'person': None, 'value': False}
                            for q in ('pregnancy', 'killing', 'mixed_religion', 'unknown_death_order')]}
        with translation.override('it'):
            body = preview.preview(case, offer_prompt=False)
        self.assertEqual(body['status'], 'available', body.get('reason'))
        return case, body

    def require_pdf(self):
        try:
            import weasyprint  # noqa: F401
        except (OSError, ImportError) as error:
            self.skipTest(type(error).__name__ + ': WeasyPrint native libraries unavailable')
        if not shutil.which('pdftotext'):
            self.skipTest('pdftotext unavailable for PDF text extraction')

    def pdf_flat(self, case, body):
        with translation.override('it'):
            pdf = render_pdf(case, body)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'it.pdf'
            path.write_bytes(pdf)
            return ' '.join(pdf_text(path).split())

    def test_the_italian_draft_is_ltr_with_beta_before_the_table_and_italian_formats(self):
        import re
        from django.utils.html import escape
        from api import preview
        case = self.agree()
        with translation.override('it'):
            body = preview.preview(case, offer_prompt=False)
            html = render_html(case, body)
            context = build_context(case, body)
        self.assertIn('<html lang="it" dir="ltr">', html)
        self.assertIn('font-family: "Noto Sans", "Noto Naskh Arabic", sans-serif;', html)
        note = i18n.term('notice.locale_beta', 'it')
        self.assertIn(f'<strong class="beta">{i18n.term("basis.beta", "it")}</strong> {escape(note)}', html)
        self.assertLess(html.index('data-notice="locale_beta"'), html.index('<table'))
        cells = re.findall(r'<td><bdi lang="(\w+)" dir="(\w+)">([^<]*)</bdi> <bdi lang="ar" dir="rtl">\(([^<]*)\)</bdi></td>', html)
        self.assertEqual(cells, [('it', 'ltr', 'Moglie', 'زوجة'), ('it', 'ltr', 'Figlio', 'ابن'), ('it', 'ltr', 'Figlia', 'بنت')])
        self.assertIn(i18n.term('comparison.same_in_all_schools', 'it'), html)
        self.assertIn(f'data-notice="civil_law"><p>{escape(i18n.term("notice.civil_law", "it"))}</p>', html)
        self.assertEqual(context['estate'], '1.234.567,50\xa0€')
        self.assertIn(context['estate'], html)
        # The generation stamp is the shared medium date and UTC time; long dates are checked on the Country line.
        self.assertRegex(context['generated'], r'^\d{1,2} \w{3,4} \d{4}, \d{1,2}:\d{2} UTC$')

    def test_the_italian_draft_keeps_accented_vowels(self):
        from django.utils.html import escape
        from api import preview
        case = self.agree(self.NAME)
        with translation.override('it'):
            body = preview.preview(case, offer_prompt=False)
            html = render_html(case, body)
        for letter in 'àèéìòùÈ':
            self.assertIn(letter, self.NAME)
        self.assertIn(escape(self.NAME), html)

    def test_an_italian_country_law_draft_has_the_country_notices_and_no_civil_law_notice(self):
        from django.utils.html import escape
        case, body = self.widest()
        codes = [notice['code'] for notice in body['presented']['notices']]
        self.assertNotIn('civil_law', codes)
        with translation.override('it'):
            html = render_html(case, body)
        self.assertNotIn('data-notice="civil_law"', html)
        self.assertIn(escape(body['presented']['school_line']['text']), html)
        self.assertIn('Legge nazionale: Egitto, versione del 31 dicembre 2017', html)
        notices = {notice['code']: notice['text'] for notice in body['presented']['notices']}
        self.assertIn('country_notice', notices)
        self.assertEqual(notices['country_notice'], i18n.term('preset.eg.notice', 'it'))
        self.assertIn(escape(notices['country_notice']), html)

    def test_the_widest_italian_table_keeps_numeric_cells_and_headers_unbreakable(self):
        case, body = self.widest()
        with translation.override('it'):
            html = render_html(case, body)
        self.assertIn(self.LONGEST, html)
        from django.utils.html import escape
        self.assertIn(escape(i18n.term('bequest.beneficiary_note', 'it')), html)
        self.assertIn('th { overflow-wrap: normal; } td.num { white-space: nowrap; overflow-wrap: normal; }', html)
        for row in body['presented']['rows']:
            self.assertIn(f'<td class="num"><bdi dir="{row["amount"]["dir"]}">{row["amount"]["text"]}</bdi></td>', html)

    def test_real_widest_italian_pdf_text_keeps_amounts_fractions_and_headers_whole(self):
        from django.utils.translation import gettext
        self.require_pdf()
        case, body = self.widest()
        flat = self.pdf_flat(case, body)
        with translation.override('it'):
            headers = [gettext(word) for word in ('Name', 'Relationship', 'Fraction', 'Percentage', 'Kirat', 'Amount')]
        for row in body['presented']['rows']:
            for text in (row['amount']['text'], row['share']['text']):
                self.assertIn(' '.join(text.split()), flat)
        for header in headers:
            self.assertIn(header, flat)

    def test_real_italian_pdf_text_has_the_beta_note_before_the_shares_and_the_italian_letters(self):
        from django.utils.translation import gettext
        from api import preview
        self.require_pdf()
        case = self.agree(self.NAME)
        with translation.override('it'):
            body = preview.preview(case, offer_prompt=False)
            heading = gettext('Heirs and shares')
        flat = self.pdf_flat(case, body)
        note = ' '.join(i18n.term('notice.locale_beta', 'it').split())
        self.assertIn(note, flat)
        self.assertLess(flat.index(note), flat.index(' '.join(heading.split())))
        for row in body['presented']['rows']:
            self.assertIn(row['relationship']['translated']['text'], flat)
        self.assertIn(self.NAME, flat)
        self.assertIn('1.234.567,50 €', flat)


class ChineseReportTests(SimpleTestCase):
    """Story 19.4: Simplified Chinese drafts, from the Agree family and from a Country answer with the widest table."""

    NAME = '遗赠嘱裔斐仪'
    LONGEST = '父亲的同父异母兄弟之子'
    agree = staticmethod(GermanReportTests.agree)
    require_pdf = GermanReportTests.require_pdf

    def widest(self):
        from api import preview
        case, _german = GermanReportTests.widest(self)
        with translation.override('zh'):
            body = preview.preview(case, offer_prompt=False)
        self.assertEqual(body['status'], 'available', body.get('reason'))
        return case, body

    def drawn(self, case, body):
        with translation.override('zh'):
            return render_html(case, body), build_context(case, body)

    def pdf_flat(self, case, body):
        with translation.override('zh'):
            pdf = render_pdf(case, body)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'zh.pdf'
            path.write_bytes(pdf)
            # Chinese has no word spaces: a line break inside a sentence must not read as one.
            return ''.join(pdf_text(path).split())

    def chinese(self, name=None):
        from api import preview
        case = self.agree(name)
        with translation.override('zh'):
            return case, preview.preview(case, offer_prompt=False)

    def test_the_chinese_draft_is_zh_hans_with_beta_before_the_table_and_the_arabic_in_full_width_brackets(self):
        import re
        from django.utils.html import escape
        case, body = self.chinese()
        html, context = self.drawn(case, body)
        self.assertIn('<html lang="zh-Hans" dir="ltr">', html)
        self.assertIn('font-family: "Noto Sans CJK SC", "Noto Sans", "Noto Naskh Arabic", sans-serif;', html)
        note = i18n.term('notice.locale_beta', 'zh')
        self.assertIn(f'<strong class="beta">{i18n.term("basis.beta", "zh")}</strong> {escape(note)}', html)
        self.assertLess(html.index('data-notice="locale_beta"'), html.index('<table'))
        cells = re.findall(r'<td><bdi lang="([\w-]+)" dir="(\w+)">([^<]*)</bdi>（<bdi lang="ar" dir="rtl">([^<]*)</bdi>）</td>', html)
        self.assertEqual(cells, [('zh-Hans', 'ltr', '妻子', 'زوجة'), ('zh-Hans', 'ltr', '儿子', 'ابن'), ('zh-Hans', 'ltr', '女儿', 'بنت')])
        self.assertIn(i18n.term('comparison.same_in_all_schools', 'zh'), html)
        self.assertIn(f'data-notice="civil_law"><p>{escape(i18n.term("notice.civil_law", "zh"))}</p>', html)
        self.assertEqual(body['presented']['rows'][0]['amount']['currency'], 'CNY')
        self.assertEqual(context['estate'], '¥1,234,567.50')
        self.assertIn(context['estate'], html)
        self.assertRegex(context['generated'], r'^\d{4}年\d{1,2}月\d{1,2}日 .*UTC$')

    def test_the_chinese_draft_keeps_the_rarer_han_characters(self):
        case, body = self.chinese(self.NAME)
        html, _context = self.drawn(case, body)
        self.assertIn(self.NAME, html)

    def test_a_chinese_country_law_draft_has_the_country_notice_and_no_civil_law_notice(self):
        from django.utils.html import escape
        case, body = self.widest()
        html, _context = self.drawn(case, body)
        self.assertNotIn('data-notice="civil_law"', html)
        self.assertIn('国家法律：埃及，2017年12月31日版', html)
        notices = {notice['code']: notice['text'] for notice in body['presented']['notices']}
        self.assertNotIn('civil_law', notices)
        self.assertEqual(notices['country_notice'], i18n.term('preset.eg.notice', 'zh'))
        self.assertIn(escape(notices['country_notice']), html)

    def test_the_widest_chinese_table_keeps_numeric_cells_and_headers_unbreakable(self):
        case, body = self.widest()
        html, _context = self.drawn(case, body)
        self.assertIn(self.LONGEST, html)
        self.assertIn(i18n.term('bequest.beneficiary_note', 'zh'), html)
        self.assertIn('th { overflow-wrap: normal; } td.num { white-space: nowrap; overflow-wrap: normal; }', html)
        # Chinese may break between any two characters, so its headers are told not to.
        self.assertIn('html:lang(zh) th { white-space: nowrap; }', html)
        for row in body['presented']['rows']:
            self.assertIn(f'<td class="num"><bdi dir="{row["amount"]["dir"]}">{row["amount"]["text"]}</bdi></td>', html)

    def test_real_widest_chinese_pdf_text_keeps_amounts_fractions_and_headers_whole(self):
        from django.utils.translation import gettext
        self.require_pdf()
        case, body = self.widest()
        with translation.override('zh'):
            pdf = render_pdf(case, body)
            headers = [gettext(word) for word in ('Name', 'Relationship', 'Fraction', 'Percentage', 'Kirat', 'Amount')]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'zh.pdf'
            path.write_bytes(pdf)
            # Line breaks are kept: a wrapped header or amount would not be found.
            text = pdf_text(path)
        for row in body['presented']['rows']:
            for value in (row['amount']['text'], row['share']['text']):
                self.assertIn(value, text)
        for header in headers:
            self.assertIn(header, text)

    def test_real_chinese_pdf_text_has_the_beta_note_before_the_shares_and_the_han_characters(self):
        from django.utils.translation import gettext
        self.require_pdf()
        case, body = self.chinese(self.NAME)
        with translation.override('zh'):
            heading = ''.join(gettext('Heirs and shares').split())
        flat = self.pdf_flat(case, body)
        note = ''.join(i18n.term('notice.locale_beta', 'zh').split())
        self.assertIn(note, flat)
        self.assertLess(flat.index(note), flat.index(heading))
        for row in body['presented']['rows']:
            self.assertIn(row['relationship']['translated']['text'], flat)
        self.assertIn(self.NAME, flat)
        self.assertIn('¥1,234,567.50', flat)
