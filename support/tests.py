import ast
import itertools
import json
import re
import threading
import time
import uuid
from datetime import timedelta
from io import StringIO
from pathlib import Path
from smtplib import SMTPException
from unittest import mock

from django.conf import settings
from django.core import mail
from django.core.management import CommandError, call_command
from django.db import OperationalError, connection
from django.test import SimpleTestCase, TransactionTestCase, override_settings
from django.utils import timezone
from rest_framework.parsers import JSONParser
from rest_framework.test import APIClient

from metrics.admission import subject_hash
from metrics.models import RateWindow
from support import forms, outbox, topics
from support.models import Outbox, Ticket, TicketMessage

CONTACT_URL = '/api/v1/support/contact/'
TICKETS_URL = '/api/v1/support/tickets/'
IP = '203.0.113.7'
MESSAGE = 'My sister inherits less than I expected, please explain zebra-quartz.'
EMAIL = 'visitor.private@example.org'
CASE_LINK = 'https://mawareeth.com/en/shared/secret-case-link-123'


class SupportCase(TransactionTestCase):
    def setUp(self):
        self.client = APIClient(enforce_csrf_checks=True)

    def csrf(self):
        if 'csrftoken' not in self.client.cookies:
            self.client.get(CONTACT_URL, REMOTE_ADDR=IP)
        return self.client.cookies['csrftoken'].value

    def token(self, locale='en'):
        response = self.client.get(CONTACT_URL, {'locale': locale}, REMOTE_ADDR=IP)
        self.assertEqual(response.status_code, 200)
        return response.json()['form_token']

    def payload(self, **changes):
        data = {'topic': 'question_about_result', 'message': MESSAGE, 'email': EMAIL, 'locale': 'en',
                'case_link': CASE_LINK, 'idempotency_key': str(uuid.uuid4()), 'website': '',
                'form_token': self.token()}
        data.update(changes)
        return {key: value for key, value in data.items() if value is not None}

    def post(self, data=None, ip=IP, csrf=True, **changes):
        data = self.payload(**changes) if data is None else data
        headers = {'HTTP_X_CSRFTOKEN': self.csrf()} if csrf else {}
        return self.client.post(TICKETS_URL, data, format='json', REMOTE_ADDR=ip, **headers)

    def assertNothingCreated(self):
        self.assertEqual(Ticket.objects.count(), 0)
        self.assertEqual(TicketMessage.objects.count(), 0)
        self.assertEqual(Outbox.objects.count(), 0)


@override_settings(SUPPORT_CONTACT_MIN_SECONDS=0)
class SubmissionTests(SupportCase):
    def test_happy_path_commits_everything_and_sends_after_commit(self):
        sent_in_transaction = []
        real_send = mail.EmailMessage.send

        def spy(message, *args, **kwargs):
            sent_in_transaction.append(connection.in_atomic_block)
            return real_send(message, *args, **kwargs)

        with mock.patch.object(mail.EmailMessage, 'send', spy):
            response = self.post()
        self.assertEqual(response.status_code, 201)
        ticket = Ticket.objects.get()
        self.assertEqual(response.json(), {'ticket': {'number': ticket.number}, 'email': 'sent'})
        self.assertEqual(sent_in_transaction, [False])
        self.assertEqual(Ticket.objects.get().state, 'open')
        self.assertEqual(re.fullmatch(r'[0-9a-f]{32}', ticket.reply_token) is not None, True)
        kinds = list(TicketMessage.objects.order_by('pk').values_list('kind', flat=True))
        self.assertEqual(kinds, ['visitor', 'acknowledgement'])
        self.assertEqual(TicketMessage.objects.get(kind='visitor').body, MESSAGE)
        row = Outbox.objects.get()
        self.assertEqual((row.status, row.attempts), ('sent', 1))
        self.assertIsNotNone(row.sent_at)
        self.assertIsNone(ticket.first_reply_at)
        sent = mail.outbox[0]
        self.assertEqual(sent.to, [EMAIL])
        self.assertEqual(sent.from_email, settings.DEFAULT_FROM_EMAIL)
        self.assertEqual(sent.reply_to, [f't-{ticket.reply_token}@{settings.SUPPORT_REPLY_DOMAIN}'])
        self.assertEqual(sent.extra_headers['Message-ID'], row.message_id)
        self.assertTrue(row.message_id.endswith(f'@{settings.SUPPORT_REPLY_DOMAIN}>'))
        self.assertIn(str(ticket.number), sent.body)
        self.assertNotIn('zebra-quartz', sent.body + sent.subject)

    def test_ticket_stores_only_what_the_visitor_typed(self):
        self.post()
        names = {field.name for field in Ticket._meta.get_fields()}
        self.assertEqual(names, {
            'number', 'topic', 'email', 'locale', 'case_link', 'state', 'closed_at', 'first_reply_at',
            'reply_token', 'idempotency_key', 'created_at', 'messages'})
        ticket = Ticket.objects.get()
        self.assertEqual((ticket.email, ticket.case_link, ticket.locale), (EMAIL, CASE_LINK, 'en'))

    def test_the_acknowledgement_is_rendered_in_the_submission_locale(self):
        self.post(locale='fr')
        self.assertIn('Assistance Mawareeth', mail.outbox[0].subject)
        self.assertIn('Merci', mail.outbox[0].body)

    def test_smtp_down_commits_the_ticket_and_retries_with_the_same_message_id(self):
        seen = []

        def failing(message, *args, **kwargs):
            seen.append(message.extra_headers['Message-ID'])
            raise SMTPException('relay down')

        with mock.patch.object(mail.EmailMessage, 'send', failing):
            response = self.post()
        ticket = Ticket.objects.get()
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json(), {'ticket': {'number': ticket.number}, 'email': 'pending'})
        row = Outbox.objects.get()
        self.assertEqual((row.status, row.attempts, row.last_error), ('pending', 1, 'SMTPException'))
        self.assertGreater(row.next_attempt_at, timezone.now() + timedelta(seconds=30))
        self.assertLess(row.next_attempt_at, timezone.now() + timedelta(seconds=90))
        self.assertEqual(outbox.process(), {'sent': 0, 'retry': 0, 'failed': 0, 'skipped': 0})
        Outbox.objects.update(next_attempt_at=timezone.now() - timedelta(seconds=1))
        self.assertEqual(outbox.process()['sent'], 1)
        row.refresh_from_db()
        self.assertEqual((row.status, row.attempts), ('sent', 2))
        self.assertEqual(mail.outbox[0].extra_headers['Message-ID'], seen[0])
        self.assertIsNone(Ticket.objects.get().first_reply_at)

    def test_a_rollback_sends_nothing(self):
        with mock.patch('support.views.Outbox.objects.create', side_effect=RuntimeError('boom')):
            with self.assertRaises(RuntimeError):
                self.post()
        self.assertNothingCreated()
        self.assertEqual(mail.outbox, [])

    def test_replay_returns_the_ticket_and_consumes_no_admission(self):
        data = self.payload()
        first = self.post(data)
        second = self.post(data)
        self.assertEqual((first.status_code, second.status_code), (201, 200))
        self.assertEqual(first.json()['ticket'], second.json()['ticket'])
        self.assertEqual(Ticket.objects.count(), 1)
        self.assertEqual(Outbox.objects.count(), 1)
        self.assertEqual(RateWindow.objects.get().count, 1)

    def test_the_replay_envelope_matches_the_first_answer(self):
        data = self.payload()
        first = self.post(data)
        number = Ticket.objects.get().number
        self.assertEqual(first.json(), {'ticket': {'number': number}, 'email': 'sent'})
        replay = self.post(data)
        self.assertEqual((replay.status_code, replay.json()), (200, {'ticket': {'number': number}, 'email': 'sent'}))

    def test_the_replay_envelope_says_pending_when_the_acknowledgement_failed(self):
        data = self.payload()
        with mock.patch.object(mail.EmailMessage, 'send', side_effect=SMTPException):
            first = self.post(data)
        number = Ticket.objects.get().number
        self.assertEqual((first.status_code, first.json()), (201, {'ticket': {'number': number}, 'email': 'pending'}))
        replay = self.post(data)
        self.assertEqual((replay.status_code, replay.json()),
                         (200, {'ticket': {'number': number}, 'email': 'pending'}))

    @override_settings(SUPPORT_CONTACT_PER_IP_PER_HOUR=1)
    def test_replay_is_answered_even_over_the_limit(self):
        data = self.payload()
        self.assertEqual(self.post(data).status_code, 201)
        self.assertEqual(self.post(self.payload()).status_code, 429)
        self.assertEqual(self.post(data).status_code, 200)

    def test_a_concurrent_duplicate_returns_the_winner(self):
        data = self.payload()
        self.assertEqual(self.post(data).status_code, 201)
        real = Ticket.objects.filter
        calls = []

        def blind_first(*args, **kwargs):
            queryset = real(*args, **kwargs)
            if not calls:
                calls.append(1)
                return queryset.none()
            return queryset

        with mock.patch.object(Ticket.objects, 'filter', blind_first):
            response = self.post(data)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Ticket.objects.count(), 1)
        self.assertEqual(Outbox.objects.count(), 1)

    def test_a_failing_replay_lookup_fails_closed(self):
        data = self.payload()
        with mock.patch.object(Ticket.objects, 'filter', side_effect=OperationalError('down')):
            response = self.post(data)
        self.assertEqual((response.status_code, response.json()), (503, {'error': 'unavailable'}))
        self.assertTrue(int(response['Retry-After']) > 0)
        self.assertNothingCreated()

    def test_a_new_topic_needs_only_a_definition_entry(self):
        extra = topics.TOPICS + ({'code': 'press_enquiry', 'label': 'Press enquiry'},)
        with mock.patch.object(topics, 'TOPICS', extra):
            listing = self.client.get(CONTACT_URL).json()['topics']
            self.assertEqual(listing[-1], {'code': 'press_enquiry', 'label': 'Press enquiry'})
            self.assertEqual(self.post(topic='press_enquiry').status_code, 201)
        self.assertEqual(self.post(topic='press_enquiry').status_code, 400)

    def test_api_access_makes_an_ordinary_ticket(self):
        self.assertEqual(self.post(topic='api_access').status_code, 201)
        self.assertEqual(Ticket.objects.get().topic, 'api_access')

    def test_optional_fields_may_be_omitted_or_null(self):
        omitted = self.payload()
        del omitted['case_link'], omitted['website']
        nulls = self.payload()
        nulls['case_link'] = None
        nulls['website'] = None
        for data in (omitted, nulls):
            self.assertEqual(self.post(data).status_code, 201)
        self.assertEqual(Ticket.objects.filter(case_link='').count(), 2)

    def test_unknown_topic_or_locale_is_invalid_and_creates_nothing(self):
        response = self.post(topic='x', locale='de')
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json(), {'error': 'invalid', 'fields': {'topic': 'invalid', 'locale': 'invalid'}})
        self.assertNothingCreated()

    def test_bad_fields_report_a_code_per_field(self):
        cases = [
            ({'email': 'not-an-email'}, {'email': 'invalid'}),
            ({'email': 'a@b.co\r\nBcc: x@y.z'}, {'email': 'invalid'}),
            ({'message': '   '}, {'message': 'required'}),
            ({'message': 'x' * 5001}, {'message': 'too_long'}),
            ({'case_link': 'ftp://example.com/x'}, {'case_link': 'invalid'}),
            ({'case_link': 'javascript:alert(1)'}, {'case_link': 'invalid'}),
            ({'case_link': 'https://example.com/' + 'a' * 500}, {'case_link': 'too_long'}),
            ({'idempotency_key': 'nope'}, {'idempotency_key': 'invalid'}),
            ({'idempotency_key': None}, {'idempotency_key': 'required'}),
            ({'topic': 7}, {'topic': 'invalid'}),
        ]
        for changes, fields in cases:
            with self.subTest(changes=list(changes)):
                response = self.post(**changes)
                self.assertEqual((response.status_code, response.json()), (400, {'error': 'invalid', 'fields': fields}))
        self.assertNothingCreated()
        self.assertEqual(self.post(message='x' * 5000, case_link='').status_code, 201)

    def test_a_whitespace_only_email_is_required(self):
        response = self.post(email='   ')
        self.assertEqual((response.status_code, response.json()),
                         (400, {'error': 'invalid', 'fields': {'email': 'required'}}))
        self.assertNothingCreated()

    def test_text_the_database_cannot_store_is_invalid(self):
        for message in ('a\u0000b', 'a\ud800b'):
            with self.subTest(message=ascii(message)):
                data = self.payload(message=message)
                # The test client cannot render a lone surrogate, so send its ASCII-escaped JSON.
                response = self.client.post(TICKETS_URL, json.dumps(data), content_type='application/json',
                                            HTTP_X_CSRFTOKEN=self.csrf(), REMOTE_ADDR=IP)
                self.assertEqual((response.status_code, response.json()),
                                 (400, {'error': 'invalid', 'fields': {'message': 'invalid'}}))
        self.assertEqual(self.post(case_link='https://example.com/a\u0000').status_code, 400)
        self.assertNothingCreated()

    def test_a_body_that_is_not_an_object_is_invalid(self):
        response = self.post(data=['x'])
        self.assertEqual((response.status_code, response.json()['error']), (400, 'invalid'))
        self.assertNothingCreated()

    def test_malformed_json_with_a_csrf_token_is_invalid(self):
        response = self.client.post(
            TICKETS_URL, '{"topic": ', content_type='application/json',
            HTTP_X_CSRFTOKEN=self.csrf(), REMOTE_ADDR=IP)
        self.assertEqual((response.status_code, response.json()), (400, {'error': 'invalid', 'fields': {}}))
        self.assertNothingCreated()

    def test_honeypot_rejects_without_rows_or_admission(self):
        response = self.post(website='http://spam.example')
        self.assertEqual((response.status_code, response.json()), (400, {'error': 'rejected'}))
        self.assertNothingCreated()
        self.assertEqual(RateWindow.objects.count(), 0)

    def test_forged_or_missing_form_token_is_rejected(self):
        for token in ('forged', self.token() + 'x', None, ''):
            with self.subTest(token=token):
                response = self.post(form_token=token)
                self.assertEqual((response.status_code, response.json()), (400, {'error': 'rejected'}))
        self.assertNothingCreated()
        self.assertEqual(RateWindow.objects.count(), 0)

    def test_an_expired_form_token_is_rejected(self):
        with mock.patch('time.time', return_value=time.time() - 25 * 3600):
            old = forms.issue_form_token()
        response = self.post(form_token=old)
        self.assertEqual((response.status_code, response.json()), (400, {'error': 'rejected'}))
        self.assertNothingCreated()

    def test_a_token_still_valid_after_23_hours(self):
        with mock.patch('time.time', return_value=time.time() - 23 * 3600):
            old = forms.issue_form_token()
        self.assertEqual(self.post(form_token=old).status_code, 201)

    @override_settings(SUPPORT_CONTACT_MIN_SECONDS=3)
    def test_a_form_submitted_too_fast_is_rejected(self):
        response = self.post()
        self.assertEqual((response.status_code, response.json()), (400, {'error': 'rejected'}))
        self.assertNothingCreated()
        with mock.patch('time.time', return_value=time.time() - 10):
            token = forms.issue_form_token()
        self.assertEqual(self.post(form_token=token).status_code, 201)

    def test_an_oversized_body_is_refused_before_any_parsing(self):
        token = self.csrf()
        for size in (70 * 1024, 3 * 1024 * 1024):
            with self.subTest(size=size), mock.patch.object(JSONParser, 'parse') as parse, \
                    mock.patch('support.views.json') as patched_json:
                response = self.client.post(
                    TICKETS_URL, json.dumps({'message': 'x' * size}), content_type='application/json',
                    HTTP_X_CSRFTOKEN=token, REMOTE_ADDR=IP)
                self.assertEqual((response.status_code, response.json()), (413, {'error': 'too_large'}))
                parse.assert_not_called()
                patched_json.loads.assert_not_called()
        self.assertNothingCreated()

    @override_settings(SUPPORT_CONTACT_PER_IP_PER_HOUR=2)
    def test_over_the_limit_answers_429_with_the_retry_time(self):
        self.assertEqual(self.post().status_code, 201)
        self.assertEqual(self.post().status_code, 201)
        response = self.post()
        self.assertEqual(response.status_code, 429)
        body = response.json()
        self.assertEqual(body['error'], 'rate_limited')
        self.assertTrue(1 <= body['retry_after'] <= 3600)
        self.assertEqual(response['Retry-After'], str(body['retry_after']))
        self.assertRegex(body['retry_at'], r'^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$')
        self.assertEqual(Ticket.objects.count(), 2)
        self.assertEqual(self.post(ip='203.0.113.99').status_code, 201)

    def test_the_default_limit_is_five_per_hour(self):
        statuses = [self.post().status_code for _ in range(6)]
        self.assertEqual(statuses, [201] * 5 + [429])

    def test_store_failure_fails_closed(self):
        with mock.patch('metrics.admission.connection') as patched:
            patched.cursor.side_effect = OperationalError('down')
            response = self.post()
        self.assertEqual((response.status_code, response.json()), (503, {'error': 'unavailable'}))
        self.assertTrue(int(response['Retry-After']) > 0)
        self.assertNothingCreated()

    def test_the_admission_store_holds_no_raw_ip(self):
        self.post()
        row = RateWindow.objects.get()
        self.assertEqual((row.scope, row.subject), ('contact', subject_hash(IP)))
        self.assertNotIn(IP, ' '.join(str(v) for v in RateWindow.objects.values_list('scope', 'subject')))

    def test_post_without_csrf_is_forbidden(self):
        data = self.payload()
        response = self.post(data, csrf=False)
        self.assertEqual(response.status_code, 403)
        self.assertNothingCreated()

    def test_logs_carry_no_visitor_data(self):
        import logging
        data = self.payload()
        with self.assertLogs('mawareeth.support', level='INFO') as captured, \
                self.assertLogs('mawareeth.metrics', level='INFO') as metrics_logs:
            with mock.patch.object(mail.EmailMessage, 'send', side_effect=SMTPException(EMAIL)):
                self.assertEqual(self.post(data).status_code, 201)
            self.post(self.payload(website='x'))
            logging.getLogger('mawareeth.metrics').info('probe')
        ticket = Ticket.objects.get()
        text = '\n'.join(captured.output + metrics_logs.output)
        for secret in (MESSAGE, 'zebra-quartz', EMAIL, IP, ticket.reply_token, data['idempotency_key'],
                       data['form_token'], CASE_LINK, 'secret-case-link'):
            self.assertNotIn(secret, text)
        self.assertIn(f'ticket={ticket.number}', text)
        self.assertIn('SMTPException', text)


class ContactFormTests(SupportCase):
    def test_returns_localized_topics_a_token_and_limits(self):
        response = self.client.get(CONTACT_URL, {'locale': 'fr'})
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual([t['code'] for t in body['topics']], ['question_about_result', 'api_access', 'something_else'])
        self.assertEqual(body['topics'][0]['label'], 'Question sur mon résultat')
        self.assertEqual(body['limits'], {'message_max': 5000})
        self.assertTrue(body['form_token'])
        self.assertIn('csrftoken', response.cookies)
        self.assertIn('no-store', response['Cache-Control'])

    def test_an_unpublished_locale_falls_back(self):
        from i18n import fallback_locale
        fallback = self.client.get(CONTACT_URL, {'locale': fallback_locale()}).json()['topics']
        self.assertEqual(self.client.get(CONTACT_URL, {'locale': 'de'}).json()['topics'], fallback)
        self.assertEqual(self.client.get(CONTACT_URL).json()['topics'], fallback)

    def test_the_form_token_age_is_exact_to_the_millisecond(self):
        with mock.patch('support.forms.time') as clock:
            clock.time.return_value = 1000.5
            token = forms.issue_form_token()
            clock.time.return_value = 1000.5 + 2.99
            self.assertFalse(forms.form_token_ok(token))
            clock.time.return_value = 1000.5 + 3.0
            self.assertTrue(forms.form_token_ok(token))

    def test_arabic_labels(self):
        self.assertEqual(self.client.get(CONTACT_URL, {'locale': 'ar'}).json()['topics'][2]['label'], 'شيء آخر')


class OutboxTests(SupportCase):
    def make(self, **changes):
        ticket = Ticket.objects.create(topic='something_else', email=EMAIL, locale='en', idempotency_key=uuid.uuid4())
        message = TicketMessage.objects.create(ticket=ticket, kind='acknowledgement', body='Body')
        fields = {'ticket_message': message, 'to': EMAIL, 'reply_to': 't-x@reply.localhost', 'subject': 'S',
                  'body': 'Body', 'message_id': f'<{uuid.uuid4().hex}@reply.localhost>',
                  'next_attempt_at': timezone.now() - timedelta(seconds=5)}
        fields.update(changes)
        return Outbox.objects.create(**fields)

    def test_claim_sets_a_lease_and_counts_the_attempt(self):
        row = self.make()
        claimed = outbox.claim()
        self.assertEqual(claimed.pk, row.pk)
        row.refresh_from_db()
        self.assertEqual((row.status, row.attempts), ('sending', 1))
        self.assertTrue(row.claim_token)
        self.assertAlmostEqual((row.claimed_until - timezone.now()).total_seconds(), 120, delta=5)
        self.assertIsNone(outbox.claim())

    def test_a_locked_row_is_skipped_by_a_competing_claim(self):
        row = self.make()
        locked, release = threading.Event(), threading.Event()

        def hold():
            from django.db import transaction
            try:
                with transaction.atomic():
                    Outbox.objects.select_for_update().get(pk=row.pk)
                    locked.set()
                    release.wait(10)
            finally:
                connection.close()

        thread = threading.Thread(target=hold)
        thread.start()
        try:
            self.assertTrue(locked.wait(10))
            self.assertIsNone(outbox.claim())
        finally:
            release.set()
            thread.join()
        self.assertEqual(outbox.claim().pk, row.pk)

    def test_an_expired_lease_can_be_claimed_again_but_a_live_one_cannot(self):
        row = self.make(status='sending', claimed_until=timezone.now() + timedelta(seconds=60), attempts=1)
        self.assertIsNone(outbox.claim())
        Outbox.objects.update(claimed_until=timezone.now() - timedelta(seconds=1))
        claimed = outbox.claim()
        self.assertEqual((claimed.pk, claimed.attempts), (row.pk, 2))

    def test_a_sent_row_is_never_claimed_or_resent(self):
        self.make(status='sent', sent_at=timezone.now())
        self.assertIsNone(outbox.claim())
        self.assertEqual(outbox.process()['sent'], 0)
        self.assertEqual(mail.outbox, [])

    def test_a_late_finish_does_not_mark_a_row_another_run_holds(self):
        row = self.make()
        first = outbox.claim()
        Outbox.objects.update(claimed_until=timezone.now() - timedelta(seconds=1))
        second = outbox.claim()
        self.assertNotEqual(first.claim_token, second.claim_token)
        self.assertEqual(outbox._finish(first), outbox.SKIPPED)
        self.assertEqual(Outbox.objects.get(pk=row.pk).status, 'sending')
        self.assertEqual(outbox._finish(second), outbox.SENT)

    def test_backoff_schedule(self):
        minutes = [outbox.backoff(n).total_seconds() / 60 for n in range(1, 7)]
        self.assertEqual(minutes, [1, 5, 15, 60, 180, 180])

    def test_rows_older_than_24_hours_fail(self):
        row = self.make(created_at=timezone.now() - timedelta(hours=25))
        sent = self.make()
        counts = outbox.process()
        self.assertEqual(counts['failed'], 1)
        self.assertEqual(counts['sent'], 1)
        self.assertEqual(Outbox.objects.get(pk=row.pk).status, 'failed')
        self.assertEqual(Outbox.objects.get(pk=sent.pk).status, 'sent')
        self.assertEqual(len(mail.outbox), 1)

    def test_a_send_failing_after_24_hours_marks_the_row_failed(self):
        row = self.make(created_at=timezone.now() - timedelta(hours=23, minutes=59, seconds=59))
        claimed = outbox.claim()
        Outbox.objects.filter(pk=row.pk).update(created_at=timezone.now() - timedelta(hours=24, seconds=1))
        claimed.created_at = timezone.now() - timedelta(hours=24, seconds=1)
        self.assertEqual(outbox._finish(claimed, 'SMTPException'), outbox.FAILED)
        self.assertEqual(Outbox.objects.get(pk=row.pk).status, 'failed')

    def test_command_prints_counts_and_failed_total(self):
        self.make()
        self.make(created_at=timezone.now() - timedelta(hours=30))
        out = StringIO()
        call_command('send_support_outbox', stdout=out)
        self.assertEqual(out.getvalue().strip(), 'support_outbox sent=1 retried=0 failed_total=1')
        out = StringIO()
        with mock.patch.object(mail.EmailMessage, 'send', side_effect=SMTPException):
            self.make()
            call_command('send_support_outbox', '--limit', '5', '--max-seconds', '30', stdout=out)
        self.assertEqual(out.getvalue().strip(), 'support_outbox sent=0 retried=1 failed_total=1')

    def test_command_limit_leaves_the_rest_pending(self):
        for _ in range(4):
            self.make()
        out = StringIO()
        call_command('send_support_outbox', '--limit', '2', stdout=out)
        self.assertIn('sent=2', out.getvalue())
        self.assertEqual(Outbox.objects.filter(status='pending').count(), 2)
        self.assertEqual(len(mail.outbox), 2)

    def test_command_claims_nothing_once_the_deadline_has_passed(self):
        for _ in range(2):
            self.make()
        out = StringIO()
        with mock.patch('time.monotonic', side_effect=itertools.chain([0], itertools.repeat(1000))):
            call_command('send_support_outbox', '--max-seconds', '10', stdout=out)
        self.assertIn('sent=0', out.getvalue())
        self.assertEqual(Outbox.objects.filter(status='pending').count(), 2)
        self.assertEqual(mail.outbox, [])

    def test_command_exits_nonzero_when_the_database_is_unreachable(self):
        with mock.patch('support.outbox.process', side_effect=OperationalError('down')):
            with self.assertRaises(CommandError):
                call_command('send_support_outbox', stdout=StringIO())

    def test_an_acknowledgement_never_sets_first_reply(self):
        row = self.make()
        outbox.process()
        self.assertIsNone(row.ticket_message.ticket.first_reply_at)


class TicketAdminTests(SupportCase):
    def setUp(self):
        super().setUp()
        from django.contrib.auth import get_user_model
        from django.contrib.auth.models import Permission
        from django.urls import reverse
        from django.utils import translation
        User = get_user_model()
        self.owner = User.objects.create_superuser('owner', 'o@example.com', 'pw')
        self.staff = User.objects.create_user('staff', 's@example.com', 'pw', is_staff=True)
        self.staff.user_permissions.add(*Permission.objects.filter(content_type__app_label='support'))
        self.http = self.client_class()
        self.ticket = self.make_ticket(message='hello <script>alert(1)</script>')
        with translation.override('en'):
            self.list_url = reverse('admin:support_ticket_changelist')
            self.change_url = reverse('admin:support_ticket_change', args=[self.ticket.pk])
            self.history_url = reverse('admin:support_ticket_history', args=[self.ticket.pk])
            self.add_url = reverse('admin:support_ticket_add')
            self.delete_url = reverse('admin:support_ticket_delete', args=[self.ticket.pk])

    def make_ticket(self, message=MESSAGE, **changes):
        fields = {'topic': 'something_else', 'email': EMAIL, 'locale': 'en', 'idempotency_key': uuid.uuid4()}
        fields.update(changes)
        ticket = Ticket.objects.create(**fields)
        TicketMessage.objects.create(ticket=ticket, kind='visitor', body=message)
        ack = TicketMessage.objects.create(ticket=ticket, kind='acknowledgement', body='Ack')
        Outbox.objects.create(ticket_message=ack, to=EMAIL, reply_to='t-x@reply.localhost',
                              subject=f'Ack subject {ticket.number}', body='Ack', status='sent',
                              sent_at=timezone.now(), message_id=f'<ack{uuid.uuid4().hex}@reply.localhost>')
        return ticket

    def save(self, state='open', reply=''):
        return self.http.post(self.change_url, {
            'state': state, 'reply': reply,
            'messages-TOTAL_FORMS': '0', 'messages-INITIAL_FORMS': '0',
            'messages-MIN_NUM_FORMS': '0', 'messages-MAX_NUM_FORMS': '1000'}, secure=True)

    def test_list_shows_open_and_closed(self):
        closed = self.make_ticket(topic='api_access', locale='fr', state='closed', closed_at=timezone.now(),
                                  first_reply_at=timezone.now())
        self.http.force_login(self.owner)
        response = self.http.get(self.list_url, secure=True)
        self.assertEqual(response.status_code, 200)
        for name in ('number', 'topic', 'locale', 'state', 'first_reply_at', 'closed_at'):
            self.assertContains(response, f'column-{name}')
        self.assertContains(response, f'>{self.ticket.number}<')
        self.assertContains(response, f'>{closed.number}<')
        self.assertContains(response, 'field-topic">api_access')
        response = self.http.get(self.list_url, {'state': 'closed'}, secure=True)
        self.assertNotContains(response, 'field-topic">something_else')

    def test_search_by_number_only(self):
        self.http.force_login(self.owner)
        self.assertContains(self.http.get(self.list_url, {'q': str(self.ticket.number)}, secure=True),
                            f'>{self.ticket.number}<')
        response = self.http.get(self.list_url, {'q': 'visitor.private'}, secure=True)
        self.assertNotContains(response, 'field-topic">something_else')

    def test_change_page_escapes_the_body_and_shows_delivery(self):
        self.http.force_login(self.owner)
        response = self.http.get(self.change_url, secure=True)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '&lt;script&gt;')
        self.assertNotContains(response, '<script>alert(1)</script>')
        self.assertContains(response, 'sent')
        self.assertNotContains(response, 'name="messages-0-body"')

    def test_owner_reply_sends_one_threaded_email_and_sets_first_reply(self):
        ack = Outbox.objects.get()
        self.http.force_login(self.owner)
        response = self.save(reply='  We can help.  ')
        self.assertEqual(response.status_code, 302)
        self.assertEqual(len(mail.outbox), 1)
        sent = mail.outbox[0]
        self.assertEqual(sent.subject, f'Re: {ack.subject}')
        self.assertEqual(sent.body, 'We can help.')
        self.assertEqual(sent.to, [EMAIL])
        self.assertEqual(sent.reply_to, [f't-{self.ticket.reply_token}@reply.localhost'])
        self.assertEqual(sent.extra_headers['In-Reply-To'], ack.message_id)
        self.assertEqual(sent.extra_headers['References'], ack.message_id)
        self.assertEqual(sent.extra_headers['Message-ID'],
                         Outbox.objects.get(ticket_message__kind='reply').message_id)
        self.ticket.refresh_from_db()
        self.assertIsNotNone(self.ticket.first_reply_at)
        self.assertEqual(self.ticket.messages.filter(kind='reply').count(), 1)

    def test_second_reply_threads_and_keeps_first_reply_at(self):
        ack = Outbox.objects.get()
        self.http.force_login(self.owner)
        self.save(reply='one')
        first = Ticket.objects.get(pk=self.ticket.pk).first_reply_at
        self.save(reply='two')
        first_row = Outbox.objects.get(ticket_message__body='one')
        second = mail.outbox[1]
        self.assertEqual(second.extra_headers['In-Reply-To'], first_row.message_id)
        self.assertEqual(second.extra_headers['References'], f'{ack.message_id} {first_row.message_id}')
        self.assertEqual(Ticket.objects.get(pk=self.ticket.pk).first_reply_at, first)

    def test_smtp_down_keeps_reply_pending_then_retry_sets_first_reply_once(self):
        self.http.force_login(self.owner)
        with mock.patch.object(mail.EmailMessage, 'send', side_effect=SMTPException):
            self.save(reply='later')
        row = Outbox.objects.get(ticket_message__kind='reply')
        self.assertEqual((row.status, row.last_error), ('pending', 'SMTPException'))
        self.assertIsNone(Ticket.objects.get(pk=self.ticket.pk).first_reply_at)
        self.assertContains(self.http.get(self.change_url, secure=True), 'pending')
        Outbox.objects.update(next_attempt_at=timezone.now() - timedelta(seconds=1))
        outbox.process()
        stamped = Ticket.objects.get(pk=self.ticket.pk).first_reply_at
        self.assertIsNotNone(stamped)
        self.assertEqual(len(mail.outbox), 1)
        ack = Outbox.objects.get(ticket_message__kind='acknowledgement')
        self.assertEqual(mail.outbox[0].extra_headers['Message-ID'], row.message_id)
        self.assertEqual(mail.outbox[0].extra_headers['In-Reply-To'], ack.message_id)
        self.assertEqual(mail.outbox[0].extra_headers['References'], ack.message_id)
        outbox.process()
        self.assertEqual(Ticket.objects.get(pk=self.ticket.pk).first_reply_at, stamped)

    def test_admin_save_on_a_stale_ticket_keeps_first_reply_at(self):
        from django.contrib import admin
        from django.test import RequestFactory
        from support.admin import TicketAdmin, TicketAdminForm
        stale = Ticket.objects.get(pk=self.ticket.pk)
        stamp = timezone.now() - timedelta(hours=1)
        Ticket.objects.filter(pk=stale.pk).update(first_reply_at=stamp)
        form = TicketAdminForm({'state': 'closed', 'reply': ''}, instance=stale)
        self.assertTrue(form.is_valid())
        request = RequestFactory().post('/')
        request.user = self.owner
        TicketAdmin(Ticket, admin.site).save_model(request, form.save(commit=False), form, change=True)
        fresh = Ticket.objects.get(pk=stale.pk)
        self.assertEqual(fresh.first_reply_at, stamp)
        self.assertEqual(fresh.state, 'closed')
        self.assertIsNotNone(fresh.closed_at)

    def test_history_rows_are_oldest_first_with_their_own_delivery_cells(self):
        now = timezone.now()
        base = Outbox.objects.get().ticket_message
        TicketMessage.objects.filter(pk=base.pk).update(created_at=now - timedelta(minutes=30))
        TicketMessage.objects.filter(ticket=self.ticket, kind='visitor').update(created_at=now - timedelta(minutes=40))
        sent_at = now - timedelta(minutes=29)
        Outbox.objects.update(sent_at=sent_at)
        for i, (status, body) in enumerate((('pending', 'reply-pending'), ('failed', 'reply-failed'))):
            message = TicketMessage.objects.create(ticket=self.ticket, kind='reply', body=body,
                                                   created_at=now - timedelta(minutes=20 - i))
            Outbox.objects.create(ticket_message=message, to=EMAIL, reply_to='t-x@reply.localhost', subject='S',
                                  body=body, status=status, message_id=f'<{uuid.uuid4().hex}@reply.localhost>')
        self.http.force_login(self.owner)
        html = self.http.get(self.change_url, secure=True).content.decode()
        rows = re.findall(r'<tr class="form-row[^"]*"[^>]*>(.*?)</tr>', html, re.S)
        rows = [r for r in rows if 'field-delivery' in r]
        self.assertEqual(len(rows), 4)

        def cells(row):
            delivery = re.search(r'field-delivery">\s*<p>(.*?)</p>|field-delivery">(.*?)</td>', row, re.S)
            sent = re.search(r'field-sent_at">(.*?)</td>', row, re.S)
            clean = lambda m: re.sub(r'<[^>]+>', '', next(g for g in m.groups() if g is not None)).strip()
            return clean(delivery), clean(sent)

        self.assertIn('hello', rows[0])
        self.assertIn('Ack', rows[1])
        self.assertIn('reply-pending', rows[2])
        self.assertIn('reply-failed', rows[3])
        self.assertEqual(cells(rows[0]), ('-', '-'))
        self.assertEqual(cells(rows[1])[0], 'sent')
        self.assertNotEqual(cells(rows[1])[1], '-')
        self.assertEqual(cells(rows[2]), ('pending', '-'))
        self.assertEqual(cells(rows[3]), ('failed', '-'))

    def test_rollback_leaves_nothing(self):
        from django.db import transaction
        from support.replies import queue_reply
        with self.assertRaises(RuntimeError):
            with transaction.atomic():
                queue_reply(self.ticket, 'x')
                raise RuntimeError
        self.assertEqual(TicketMessage.objects.filter(kind='reply').count(), 0)
        self.assertEqual(Outbox.objects.count(), 1)
        self.assertEqual(mail.outbox, [])

    def test_blank_reply_creates_nothing(self):
        self.http.force_login(self.owner)
        self.save(reply='   \n ')
        self.assertEqual(TicketMessage.objects.filter(kind='reply').count(), 0)
        self.assertEqual(mail.outbox, [])

    def test_close_and_reopen(self):
        self.http.force_login(self.owner)
        self.save(state='closed')
        ticket = Ticket.objects.get(pk=self.ticket.pk)
        self.assertEqual(ticket.state, 'closed')
        closed_at = ticket.closed_at
        self.assertIsNotNone(closed_at)
        self.save(state='closed')
        self.assertEqual(Ticket.objects.get(pk=self.ticket.pk).closed_at, closed_at)
        self.save(state='open')
        self.assertIsNone(Ticket.objects.get(pk=self.ticket.pk).closed_at)

    def test_non_owner_and_anonymous_are_refused(self):
        urls = (self.list_url, self.change_url, self.history_url)
        for url in urls:
            self.assertEqual(self.http.get(url, secure=True).status_code, 302)
        self.http.force_login(self.staff)
        for url in urls:
            self.assertEqual(self.http.get(url, secure=True).status_code, 403, url)
        self.assertEqual(self.save(state='closed', reply='x').status_code, 403)
        ticket = Ticket.objects.get(pk=self.ticket.pk)
        self.assertEqual(ticket.state, 'open')
        self.assertEqual(TicketMessage.objects.filter(kind='reply').count(), 0)

    def test_add_and_delete_are_forbidden_even_for_the_owner(self):
        self.http.force_login(self.owner)
        self.assertEqual(self.http.get(self.add_url, secure=True).status_code, 403)
        self.assertEqual(self.http.post(self.add_url, {}, secure=True).status_code, 403)
        self.assertEqual(self.http.get(self.delete_url, secure=True).status_code, 403)
        self.assertEqual(self.http.post(self.delete_url, {'post': 'yes'}, secure=True).status_code, 403)
        self.assertEqual(Ticket.objects.count(), 1)

    def test_acknowledgement_has_no_threading_headers_and_no_first_reply(self):
        row = Outbox.objects.get()
        row.status, row.next_attempt_at = 'pending', timezone.now() - timedelta(seconds=1)
        row.save()
        outbox.process()
        self.assertNotIn('In-Reply-To', mail.outbox[0].extra_headers)
        self.assertNotIn('References', mail.outbox[0].extra_headers)
        self.assertIsNone(Ticket.objects.get(pk=self.ticket.pk).first_reply_at)


class BoundaryTests(SimpleTestCase):
    def test_support_imports_nothing_from_the_engine_or_presentation(self):
        forbidden = ('engine', 'calc', 'presentation', 'api.case_commands')
        for path in Path(__file__).resolve().parent.rglob('*.py'):
            if path.name == 'tests.py' or 'migrations' in path.parts:
                continue
            for node in ast.walk(ast.parse(path.read_text(encoding='utf-8'))):
                names = []
                if isinstance(node, ast.Import):
                    names = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module:
                    names = [node.module] + [f'{node.module}.{alias.name}' for alias in node.names]
                for name in names:
                    for bad in forbidden:
                        self.assertFalse(name == bad or name.startswith(bad + '.'), f'{path.name} imports {name}')
