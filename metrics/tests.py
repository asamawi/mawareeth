import ast
import re
import threading
import uuid
from datetime import date, datetime, timedelta, timezone as dt_timezone
from io import StringIO
from pathlib import Path
from unittest import mock, skipUnless

from django.conf import settings
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.management import CommandError, call_command
from django.db import OperationalError, connection
from django.test import RequestFactory, SimpleTestCase, TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import translation

from metrics.admin import DailyCountAdmin
from metrics import events, record as record_module
from metrics.countries import ISO_COUNTRIES
from metrics.models import CaseMarker, DailyCount
from metrics.record import country_of, record

METRICS_DIR = Path(__file__).resolve().parent
WIRED = ['case_started', 'first_preview_with_shares', 'full_results_opened', 'pdf_downloaded', 'case_saved',
         'basis_chosen', 'locale_used', 'api_call', 'mcp_call',
         'prefill_opened']
PLANNED = {'ticket_opened': 13, 'ticket_first_reply': 13}


def request_with(country=None):
    extra = {'HTTP_X_MAWAREETH_COUNTRY': country} if country is not None else {}
    return RequestFactory().get('/', **extra)


class RegistryTests(SimpleTestCase):
    def test_every_event_is_registered_with_its_status(self):
        self.assertEqual(set(events.EVENTS), set(WIRED) | set(PLANNED))
        for code in WIRED:
            self.assertEqual(events.EVENTS[code]['status'], events.WIRED, code)
        for code, epic in PLANNED.items():
            self.assertEqual(events.EVENTS[code]['status'], events.PLANNED, code)
            self.assertEqual(events.EVENTS[code]['owner_epic'], epic, code)

    def test_every_entry_has_a_trigger_dimensions_and_dedup(self):
        for code, entry in events.EVENTS.items():
            with self.subTest(code=code):
                self.assertTrue(entry['trigger'].strip())
                self.assertTrue(set(entry['dimensions']) >= {'day', 'locale', 'country'})
                self.assertIn(entry['dedup'], (events.DEDUP_NONE, events.DEDUP_CASE, events.DEDUP_CASE_LOCALE))
        self.assertEqual({c for c, e in events.EVENTS.items() if 'basis_kind' in e['dimensions']}, {'basis_chosen'})

    def test_planned_events_have_no_producer(self):
        for code in PLANNED:
            with self.assertRaises(ValueError):
                record(code, locale='en', request=request_with())

    def test_basis_kinds_match_the_engine_contract_without_importing_it(self):
        source = (Path(settings.BASE_DIR) / 'engine/contracts/codes.py').read_text(encoding='utf-8')
        literal = re.search(r'^BASIS_KINDS = (\(.*\))$', source, re.MULTILINE).group(1)
        self.assertEqual(events.BASIS_KINDS, ast.literal_eval(literal))

    def test_daily_count_holds_only_the_allowed_fields(self):
        names = {field.name for field in DailyCount._meta.get_fields()}
        self.assertEqual(names, {'id', 'day', 'event', 'locale', 'country', 'basis_kind', 'basis_id', 'count'})
        unique = [c for c in DailyCount._meta.constraints if getattr(c, 'fields', None)]
        self.assertEqual(set(unique[0].fields), {'day', 'event', 'locale', 'country', 'basis_kind', 'basis_id'})

    def test_case_marker_holds_only_its_fields(self):
        names = {field.name for field in CaseMarker._meta.get_fields()}
        self.assertEqual(names, {'id', 'case_id', 'marker', 'created_on'})

    def test_metrics_imports_nothing_from_engine_calc_presentation_or_api(self):
        banned = {'engine', 'calc', 'presentation', 'api'}
        for path in METRICS_DIR.rglob('*.py'):
            if path.name == 'tests.py':
                continue
            for node in ast.walk(ast.parse(path.read_text(encoding='utf-8'))):
                names = []
                if isinstance(node, ast.Import):
                    names = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom) and node.level == 0:
                    names = [node.module or '']
                for name in names:
                    self.assertNotIn(name.split('.')[0], banned, f'{path.name} imports {name}')


class CountryTests(SimpleTestCase):
    def test_only_upper_case_iso_codes_are_accepted(self):
        self.assertEqual(country_of(request_with('LB')), 'LB')
        for value in ('XX', 'T1', 'lb', 'ZZZ', '', 'L', 'Lb', 'LB ', None):
            self.assertEqual(country_of(request_with(value)), 'unknown', repr(value))

    def test_client_sent_cf_header_alone_is_never_read(self):
        request = RequestFactory().get('/', HTTP_CF_IPCOUNTRY='LB')
        self.assertEqual(country_of(request), 'unknown')

    def test_the_list_is_complete_and_excludes_special_codes(self):
        self.assertEqual(len(ISO_COUNTRIES), 249)
        self.assertFalse({'XX', 'T1', 'ZZ', 'XK'} & ISO_COUNTRIES)


class RecordTests(TransactionTestCase):
    def counts(self):
        return {(r.event, r.locale, r.country, r.basis_kind, r.basis_id): r.count for r in DailyCount.objects.all()}

    def test_a_count_increments_one_row_per_dimension_set(self):
        record('pdf_downloaded', locale='ar', request=request_with('LB'))
        record('pdf_downloaded', locale='ar', request=request_with('LB'))
        record('pdf_downloaded', locale='en', request=request_with())
        self.assertEqual(self.counts(), {('pdf_downloaded', 'ar', 'LB', '', ''): 2,
                                         ('pdf_downloaded', 'en', 'unknown', '', ''): 1})
        today = datetime.now(dt_timezone.utc).date()
        self.assertEqual({row.day for row in DailyCount.objects.all()}, {today})
        tomorrow = today + timedelta(days=1)
        with mock.patch.object(record_module, '_today', return_value=tomorrow):
            record('pdf_downloaded', locale='ar', request=request_with('LB'))
        self.assertEqual(DailyCount.objects.filter(event='pdf_downloaded', locale='ar', country='LB').count(), 2)
        self.assertEqual(DailyCount.objects.get(day=tomorrow).count, 1)

    def test_unknown_locale_becomes_unknown(self):
        record('pdf_downloaded', locale='xx', request=request_with())
        self.assertIn(('pdf_downloaded', 'unknown', 'unknown', '', ''), self.counts())
        self.assertIn('en', dict(settings.LANGUAGES))

    def test_basis_dimensions_belong_to_basis_chosen_only(self):
        record('basis_chosen', locale='en', request=request_with(), basis_kind='school', basis_id='hanbali')
        self.assertEqual(self.counts(), {('basis_chosen', 'en', 'unknown', 'school', 'hanbali'): 1})
        with self.assertRaises(ValueError):
            record('pdf_downloaded', locale='en', request=request_with(), basis_kind='school', basis_id='hanbali')
        with self.assertRaises(ValueError):
            record('basis_chosen', locale='en', request=request_with(), basis_kind='bogus', basis_id='x')
        with self.assertRaises(ValueError):
            record('basis_chosen', locale='en', request=request_with(), basis_kind='school', basis_id='Han Bali')
        for kind, ident in (('compare', 'hanbali'), ('school', 'hanbali\n'), ('school', None), ('school', 5),
                            ('school', '')):
            with self.assertRaises(ValueError, msg=(kind, ident)):
                record('basis_chosen', locale='en', request=request_with(), basis_kind=kind, basis_id=ident)
        record('basis_chosen', locale='en', request=request_with(), basis_kind='compare')
        self.assertIn(('basis_chosen', 'en', 'unknown', 'compare', ''), self.counts())

    def test_a_rolled_back_action_never_counts(self):
        from django.db import transaction
        try:
            with transaction.atomic():
                record('pdf_downloaded', locale='en', request=request_with())
                raise RuntimeError
        except RuntimeError:
            pass
        self.assertEqual(DailyCount.objects.count(), 0)

    def test_first_preview_needs_the_started_marker_and_counts_once(self):
        case = uuid.uuid4().hex
        record('first_preview_with_shares', locale='en', request=request_with(), case_id=case)
        self.assertEqual(DailyCount.objects.count(), 0)
        record('case_started', locale='en', request=request_with(), case_id=case)
        for _ in range(3):
            record('first_preview_with_shares', locale='en', request=request_with(), case_id=case)
        self.assertEqual(self.counts(), {('case_started', 'en', 'unknown', '', ''): 1,
                                         ('first_preview_with_shares', 'en', 'unknown', '', ''): 1})

    def test_locale_used_counts_once_per_case_per_locale(self):
        case = uuid.uuid4().hex
        record('case_started', locale='en', request=request_with(), case_id=case)
        for locale in ('en', 'en', 'fr'):
            record('locale_used', locale=locale, request=request_with(), case_id=case)
        counts = self.counts()
        self.assertEqual(counts[('locale_used', 'en', 'unknown', '', '')], 1)
        self.assertEqual(counts[('locale_used', 'fr', 'unknown', '', '')], 1)

    def test_concurrent_first_previews_count_once(self):
        case = uuid.uuid4().hex
        record('case_started', locale='en', request=request_with(), case_id=case)
        barrier = threading.Barrier(2, timeout=30)
        errors = []

        def run():
            try:
                barrier.wait()
                record('first_preview_with_shares', locale='en', request=request_with(), case_id=case)
            except Exception as error:  # pragma: no cover - reported below
                errors.append(error)
            finally:
                connection.close()

        threads = [threading.Thread(target=run) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)
        self.assertFalse(any(thread.is_alive() for thread in threads))
        self.assertEqual(errors, [])
        self.assertEqual(DailyCount.objects.get(event='first_preview_with_shares').count, 1)

    @skipUnless(connection.vendor == 'postgresql', 'SQLite serialises writers by failing, not waiting')
    def test_concurrent_increments_from_different_cases_add_up(self):
        cases = [uuid.uuid4().hex, uuid.uuid4().hex]
        for case in cases:
            record('case_started', locale='en', request=request_with(), case_id=case)
        before = DailyCount.objects.get(event='case_started').count
        barrier = threading.Barrier(2, timeout=30)
        errors = []

        def run(case):
            try:
                barrier.wait()
                record('first_preview_with_shares', locale='en', request=request_with(), case_id=case)
            except Exception as error:  # pragma: no cover - reported below
                errors.append(error)
            finally:
                connection.close()

        threads = [threading.Thread(target=run, args=(case,)) for case in cases]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)
        self.assertFalse(any(thread.is_alive() for thread in threads))
        self.assertEqual(errors, [])
        self.assertEqual(before, 2)
        self.assertEqual(DailyCount.objects.get(event='first_preview_with_shares').count, 2)

    def test_a_failed_write_is_logged_without_ids_and_never_raises(self):
        case = uuid.uuid4().hex
        with mock.patch.object(record_module, '_upsert', side_effect=OperationalError('secret detail')):
            with self.assertLogs('mawareeth.metrics', level='WARNING') as logs:
                record('case_started', locale='en', request=request_with(), case_id=case)
        self.assertEqual(logs.output, ['WARNING:mawareeth.metrics:metrics write failed event=case_started error=OperationalError'])
        self.assertNotIn(case, logs.output[0])
        self.assertEqual(DailyCount.objects.count(), 0)
        # the marker was rolled back with the savepoint, so a later success still counts
        record('case_started', locale='en', request=request_with(), case_id=case)
        self.assertEqual(DailyCount.objects.count(), 1)


class PurgeMarkersTests(TransactionTestCase):
    def test_markers_older_than_thirty_days_are_deleted_and_counts_kept(self):
        today = date.today()
        old, fresh = uuid.uuid4(), uuid.uuid4()
        CaseMarker.objects.create(case_id=old, marker='started', created_on=today - timedelta(days=45))
        CaseMarker.objects.create(case_id=fresh, marker='started', created_on=today - timedelta(days=5))
        DailyCount.objects.create(day=today - timedelta(days=45), event='case_started', locale='en',
                                  country='unknown', count=3)
        out = StringIO()
        call_command('purge_metric_markers', stdout=out)
        self.assertEqual(list(CaseMarker.objects.values_list('case_id', flat=True)), [fresh])
        self.assertEqual(DailyCount.objects.count(), 1)
        self.assertNotIn(str(old), out.getvalue())


class MeasurementAdminTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.owner = User.objects.create_superuser('owner', 'o@example.com', 'pw')
        cls.staff = User.objects.create_user('staff', 's@example.com', 'pw', is_staff=True)
        cls.staff.user_permissions.add(Permission.objects.get(codename='view_dailycount'))
        cls.day = date(2026, 12, 1)
        DailyCount.objects.create(day=cls.day, event='case_started', locale='ar', country='unknown', count=4)
        DailyCount.objects.create(day=cls.day, event='case_started', locale='en', country='unknown', count=3)
        DailyCount.objects.create(day=cls.day, event='pdf_downloaded', locale='ar', country='unknown', count=2)
        with translation.override('en'):
            cls.url = reverse('admin:metrics_dailycount_changelist')

    def test_owner_sees_rows_and_total(self):
        self.client.force_login(self.owner)
        response = self.client.get(self.url, secure=True)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Total events in this selection: 9')
        self.assertContains(response, 'column-event')
        self.assertContains(response, 'column-count')
        self.assertContains(response, 'case_started')
        self.assertContains(response, 'field-event">pdf_downloaded')
        self.assertNotContains(response, 'No recorded events')

    def test_owner_sees_translated_total_and_empty_text(self):
        self.client.force_login(self.owner)
        cases = {
            'ar': ('إجمالي الأحداث في هذا الاختيار: 9', 'لا توجد أحداث مسجلة لهذا الاختيار.'),
            'fr': ('Total des événements dans cette sélection : 9', 'Aucun événement enregistré pour cette sélection.'),
        }
        for lang, (total, empty) in cases.items():
            with translation.override(lang):
                url = reverse('admin:metrics_dailycount_changelist')
            response = self.client.get(url, secure=True)
            self.assertEqual(response.status_code, 200, lang)
            self.assertContains(response, total)
            self.assertNotContains(response, 'Total events in this selection')
            response = self.client.get(url, {'day__gte': '2020-01-01', 'day__lt': '2020-01-02'}, secure=True)
            self.assertContains(response, empty)

    def test_filter_limits_rows_and_total(self):
        self.client.force_login(self.owner)
        response = self.client.get(self.url, {'event': 'case_started', 'locale': 'ar'}, secure=True)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Total events in this selection: 4')
        self.assertContains(response, 'column-event')
        self.assertContains(response, 'case_started')
        self.assertNotContains(response, 'field-event">pdf_downloaded')

    def test_empty_selection_has_no_total(self):
        self.client.force_login(self.owner)
        response = self.client.get(self.url, {'day__gte': '2020-01-01', 'day__lt': '2020-01-02'}, secure=True)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'No recorded events for this selection.')
        self.assertNotContains(response, 'Total events')

    def test_anonymous_goes_to_login(self):
        response = self.client.get(self.url, secure=True)
        self.assertEqual(response.status_code, 302)
        self.assertIn('login/?next=', response['Location'])

    def test_staff_without_superuser_is_denied_and_has_no_index_link(self):
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(self.url, secure=True).status_code, 403)
        with translation.override('en'):
            index_url = reverse('admin:index')
        index = self.client.get(index_url, secure=True)
        self.assertNotContains(index, 'dailycount')

    def test_owner_index_links_to_daily_counts(self):
        self.client.force_login(self.owner)
        with translation.override('en'):
            index_url = reverse('admin:index')
        self.assertContains(self.client.get(index_url, secure=True), self.url)

    def test_no_write_endpoint_succeeds_and_rows_do_not_link(self):
        self.client.force_login(self.owner)
        row = DailyCount.objects.first()
        self.assertEqual(self.client.post(reverse('admin:metrics_dailycount_add'), {'count': 1}, secure=True).status_code, 403)
        change = reverse('admin:metrics_dailycount_change', args=[row.pk])
        self.assertEqual(self.client.get(change, secure=True).status_code, 403)
        self.assertEqual(self.client.post(change, {'count': 99}, secure=True).status_code, 403)
        self.assertEqual(self.client.get(reverse('admin:metrics_dailycount_history', args=[row.pk]), secure=True).status_code, 403)
        self.assertEqual(self.client.get(reverse('admin:metrics_dailycount_delete', args=[row.pk]), secure=True).status_code, 403)
        self.assertEqual(self.client.post(self.url, {'action': 'delete_selected', '_selected_action': [row.pk]}, secure=True).status_code, 200)
        self.assertEqual(DailyCount.objects.count(), 3)
        self.assertNotContains(self.client.get(self.url, secure=True), f'/{row.pk}/change/')

    def test_case_marker_is_not_registered(self):
        self.assertNotIn(CaseMarker, admin.site._registry)

    def test_sidebar_filters_select_only_matching_rows(self):
        DailyCount.objects.create(day=self.day, event='case_saved', locale='en', country='LB', count=5)
        DailyCount.objects.create(day=date(2026, 11, 30), event='basis_chosen', locale='en', country='unknown',
                                  basis_kind='school', basis_id='hanbali', count=7)
        self.client.force_login(self.owner)
        page = self.client.get(self.url, secure=True)
        for link in ('country=LB', 'basis_kind=school', 'basis_id=hanbali'):
            self.assertContains(page, link)
        lb = self.client.get(self.url, {'country': 'LB'}, secure=True)
        self.assertContains(lb, 'Total events in this selection: 5')
        self.assertContains(lb, 'field-event">case_saved')
        self.assertNotContains(lb, 'field-event">pdf_downloaded')
        school = self.client.get(self.url, {'basis_kind': 'school'}, secure=True)
        self.assertContains(school, 'Total events in this selection: 7')
        self.assertContains(school, 'field-event">basis_chosen')
        self.assertNotContains(school, 'field-event">case_saved')

    def test_total_covers_the_whole_selection_on_every_page(self):
        self.client.force_login(self.owner)
        with mock.patch.object(DailyCountAdmin, 'list_per_page', 2):
            for page in (1, 2):
                response = self.client.get(self.url, {'p': page}, secure=True)
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, 'Total events in this selection: 9')

    def test_day_filter_uses_utc_dates(self):
        self.client.force_login(self.owner)
        now = datetime(2026, 12, 1, 22, 30, tzinfo=dt_timezone.utc)  # 01:30 on 2 December in Riyadh
        with mock.patch('django.utils.timezone.now', return_value=now):
            page = self.client.get(self.url, secure=True)
            self.assertContains(page, 'day__gte=2026-12-01')
            today = self.client.get(self.url, {'day__gte': '2026-12-01', 'day__lt': '2026-12-02'}, secure=True)
        self.assertContains(today, 'Total events in this selection: 9')


class DictionaryTests(SimpleTestCase):
    def setUp(self):
        self.text = (METRICS_DIR / 'DICTIONARY.md').read_text(encoding='utf-8')

    def test_every_event_and_trigger_is_documented(self):
        for code, entry in events.EVENTS.items():
            with self.subTest(code=code):
                self.assertIn(f'`{code}`', self.text)
                self.assertIn(f"| `{code}` | {entry['trigger']} |", self.text)

    def test_required_phrases_are_present(self):
        for phrase in ('baseline unavailable', 'not unique people', 'open, not yet recorded'):
            self.assertIn(phrase, self.text)


USABILITY_DIR = METRICS_DIR / 'usability'
SHEET_COLUMNS = ('pack_version,release,session_date,participant_code,script_language,device,input_method,'
                 'attempt_status,assisted,assistance_count,action_count,elapsed_seconds,undo_count,'
                 'refused_or_error_count,deviations,notes')
REQUIRED_LABELS = {
    'en': ['Male', 'Save and continue', 'Add relatives', 'Start over', 'Yes, start over', 'Share preview',
           'Same result in all four Sunni schools', 'Undo', 'Wife', 'Mother', 'Father', 'Son', 'Daughter'],
    'ar': ['ذكر', 'حفظ ومتابعة', 'إضافة أقارب', 'البدء من جديد', 'نعم، ابدأ من جديد', 'معاينة الأنصبة',
           'النتيجة نفسها في المذاهب السنية الأربعة', 'تراجع', 'زوجة', 'أم', 'أب', 'ابن', 'بنت'],
}


class UsabilityPackTests(SimpleTestCase):
    def protocol(self, lang):
        return (USABILITY_DIR / f'protocol.{lang}.md').read_text(encoding='utf-8')

    def test_protocols_have_identical_ordered_ids_and_pack_version(self):
        ids = {lang: re.findall(r'^## (\[U\d\])', self.protocol(lang), re.MULTILINE) for lang in ('en', 'ar')}
        self.assertEqual(ids['en'], [f'[U{n}]' for n in range(1, 10)])
        self.assertEqual(ids['ar'], ids['en'])
        for lang in ('en', 'ar'):
            self.assertIn('Pack version: 1', self.protocol(lang))
        for name in ('README.md',):
            self.assertIn('Pack version: 1', (USABILITY_DIR / name).read_text(encoding='utf-8'))

    def test_ui_labels_exist_in_the_app_catalogues(self):
        source = ''
        for name in (f'locales/{lang}.{kind}' for lang in ('en', 'ar') for kind in ('messages.ts', 'terms.generated.ts')):
            source += (Path(settings.BASE_DIR) / 'web/src/i18n' / name).read_text(encoding='utf-8')
        for lang in ('en', 'ar'):
            text = self.protocol(lang)
            labels = re.findall(r'`([^`]+)`', text.split('## UI labels', 1)[1])
            for label in labels:
                with self.subTest(lang=lang, label=label):
                    self.assertIn(f'"{label}"', source)
            for label in REQUIRED_LABELS[lang]:
                with self.subTest(lang=lang, required=label):
                    self.assertIn(label, labels)

    def test_sheet_header_matches_and_has_no_rows(self):
        lines = (USABILITY_DIR / 'recording-sheet.csv').read_text(encoding='utf-8').splitlines()
        self.assertEqual(lines, [SHEET_COLUMNS])

    def test_readme_states_the_honest_status(self):
        text = (USABILITY_DIR / 'README.md').read_text(encoding='utf-8')
        self.assertTrue(text.split('\n', 4)[2:4] and 'Status: draft — awaiting owner review' in text)
        self.assertIn('awaiting owner review', text)
        self.assertIn('open, not yet recorded', text)
        self.assertNotIn('owner-reviewed', text)


class UsabilitySummaryTests(SimpleTestCase):
    def run_summary(self, rows, header=SHEET_COLUMNS):
        import os
        import tempfile
        with tempfile.NamedTemporaryFile('w', suffix='.csv', delete=False, encoding='utf-8', newline='') as handle:
            handle.write(header + '\n' + ''.join(row + '\n' for row in rows))
        try:
            out = StringIO()
            call_command('usability_summary', handle.name, stdout=out)
            return out.getvalue()
        finally:
            os.unlink(handle.name)

    @staticmethod
    def row(code, status='completed', assisted='no', actions=5, seconds=100, version='1', lang='en', count=None):
        if count is None:
            count = 1 if assisted == 'yes' else 0
        return f'{version},r1,2026-12-02,{code},{lang},phone,touch,{status},{assisted},{count},{actions},{seconds},0,0,,'

    def test_mixed_sheet_keeps_every_attempt_in_order(self):
        out = self.run_summary([
            self.row('P01', seconds=100, actions=5), self.row('P02', seconds=120, actions=5),
            self.row('P03', seconds=140, actions=6), self.row('P04', seconds=160, actions=5),
            self.row('P05', assisted='yes', seconds=400, actions=9),
            self.row('P06', status='unfinished', seconds=600, actions=12)])
        positions = [out.index(f'P0{n}') for n in range(1, 7)]
        self.assertEqual(positions, sorted(positions))
        self.assertIn('  n: 6', out)
        self.assertIn('  completed: 5', out)
        self.assertIn('  completed unassisted: 4', out)
        self.assertIn('  unfinished: 1', out)
        self.assertIn('completed median elapsed_seconds: 140', out)
        self.assertIn('completed median action_count: 5', out)
        self.assertIn('unassisted median elapsed_seconds: 130', out)
        self.assertIn('completed with 5 or fewer actions: 3', out)
        self.assertIn('completed median under 180 s: yes', out)
        self.assertNotIn('Fewer than 5', out)
        self.assertTrue(out.rstrip().endswith(
            'Small moderated sample: not a statistical result and not a production baseline.'))

    def test_fewer_than_five_completed_warns(self):
        out = self.run_summary([self.row('P01'), self.row('P02'), self.row('P03')])
        self.assertIn('Fewer than 5 participants completed: SM-1 cannot be assessed.', out)

    def test_empty_sheet_says_so_without_a_verdict(self):
        out = self.run_summary([])
        self.assertIn('No attempts recorded.', out)
        self.assertNotIn('median', out)
        self.assertNotIn('under 180', out)

    def test_bad_rows_name_row_and_column(self):
        with self.assertRaisesMessage(CommandError, 'Row 2, column elapsed_seconds'):
            self.run_summary([self.row('P01', seconds='abc')])
        with self.assertRaisesMessage(CommandError, 'Row 3, column attempt_status'):
            self.run_summary([self.row('P01'), self.row('P02', status='done')])

    def test_wrong_header_lists_expected_columns(self):
        with self.assertRaisesMessage(CommandError, SHEET_COLUMNS):
            self.run_summary([], header=SHEET_COLUMNS.replace('notes', 'comments'))

    def test_versions_are_summarised_separately(self):
        out = self.run_summary([self.row('P01', seconds=100), self.row('P02', seconds=300, version='2')])
        self.assertIn('Pack version 1', out)
        self.assertIn('Pack version 2', out)
        self.assertEqual(out.count('  n: 1'), 2)
        self.assertIn('completed median elapsed_seconds: 100', out)
        self.assertIn('completed median elapsed_seconds: 300', out)

    def test_median_of_exactly_180_is_not_under(self):
        out = self.run_summary([self.row('P01', seconds=180)])
        self.assertIn('completed median under 180 s: no', out)

    def test_unfinished_only_sheet_lists_attempts_and_prints_na(self):
        out = self.run_summary([self.row('P01', status='unfinished', seconds=600),
                                '1,r1,2026-12-02,P02,en,phone,touch,unfinished,no,0,,,0,0,,'])
        self.assertIn('P01', out)
        self.assertIn('P02', out)
        self.assertIn('  unfinished: 2', out)
        self.assertIn('completed median elapsed_seconds: n/a', out)
        self.assertIn('completed median under 180 s: n/a', out)

    def test_shipped_sheet_runs_straight_through(self):
        out = StringIO()
        call_command('usability_summary', str(USABILITY_DIR / 'recording-sheet.csv'), stdout=out)
        self.assertIn('No attempts recorded.', out.getvalue())

    def test_arabic_row_is_accepted_and_listed(self):
        out = self.run_summary([self.row('P09', lang='ar')])
        self.assertIn('P09 ar completed', out)

    def test_unclosed_quote_is_an_error(self):
        with self.assertRaisesMessage(CommandError, 'Line'):
            self.run_summary([self.row('P01').replace(',,', ',"open,', 1), self.row('P02')])

    def test_assisted_must_match_assistance_count(self):
        with self.assertRaisesMessage(CommandError, 'Row 2, column assisted'):
            self.run_summary([self.row('P01', assisted='no', count=2)])
        with self.assertRaisesMessage(CommandError, 'Row 2, column assisted'):
            self.run_summary([self.row('P01', assisted='yes', count=0)])

    def test_blank_participant_code_is_an_error(self):
        with self.assertRaisesMessage(CommandError, 'Row 2, column participant_code'):
            self.run_summary([self.row('')])

    def test_completed_over_ten_minutes_is_an_error(self):
        with self.assertRaisesMessage(CommandError, 'Row 2, column elapsed_seconds'):
            self.run_summary([self.row('P01', seconds=601)])

    def test_repeat_attempts_by_one_participant_still_warn(self):
        out = self.run_summary([self.row('P01') for _ in range(5)])
        self.assertIn('  completed: 5', out)
        self.assertIn('Fewer than 5 participants completed: SM-1 cannot be assessed.', out)


class AdmissionTests(TransactionTestCase):
    NOW = datetime(2026, 12, 2, 10, 20, 0, tzinfo=dt_timezone.utc)

    def admit(self, ident='203.0.113.9', limit=3, now=None, scope='contact'):
        from metrics.admission import admit
        return admit(scope, ident, limit, 3600, now=now or self.NOW)

    def test_admits_up_to_the_limit_then_refuses_with_the_time_left_in_the_window(self):
        results = [self.admit() for _ in range(4)]
        self.assertEqual([r.allowed for r in results], [True, True, True, False])
        self.assertEqual(results[3].retry_after_seconds, 40 * 60)

    def test_counts_are_per_identifier_scope_and_window(self):
        for _ in range(3):
            self.admit()
        self.assertTrue(self.admit(ident='203.0.113.10').allowed)
        self.assertTrue(self.admit(scope='other').allowed)
        self.assertTrue(self.admit(now=self.NOW + timedelta(minutes=41)).allowed)
        self.assertFalse(self.admit(now=self.NOW + timedelta(minutes=39)).allowed)

    def test_stores_only_a_keyed_hash_of_the_identifier(self):
        from metrics.admission import subject_hash
        from metrics.models import RateWindow
        self.admit(ident='203.0.113.9')
        row = RateWindow.objects.get()
        self.assertEqual(row.subject, subject_hash('203.0.113.9'))
        self.assertEqual(len(row.subject), 64)
        self.assertNotIn('203.0.113', row.subject)
        self.assertEqual(row.window_start, datetime(2026, 12, 2, 10, 0, 0, tzinfo=dt_timezone.utc))

    def test_a_store_error_raises_unavailable(self):
        from metrics.admission import AdmissionUnavailable
        with mock.patch('metrics.admission.connection') as patched:
            patched.cursor.side_effect = OperationalError('down')
            with self.assertRaises(AdmissionUnavailable):
                self.admit()

    def test_concurrent_callers_never_exceed_the_limit(self):
        from django.db import connection as thread_connection
        outcomes = []

        def run():
            try:
                outcomes.append(self.admit(limit=3).allowed)
            finally:
                thread_connection.close()

        threads = [threading.Thread(target=run) for _ in range(8)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(outcomes.count(True), 3)
        self.assertEqual(len(outcomes), 8)
