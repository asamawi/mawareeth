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
from urllib.parse import urlparse

from django.conf import settings
from django.core import mail
from django.core.management import CommandError, call_command
from django.db import OperationalError, connection, transaction
from django.test import SimpleTestCase, TransactionTestCase, override_settings
from django.utils import timezone
from rest_framework.parsers import JSONParser
from rest_framework.test import APIClient

from metrics.admission import subject_hash
from metrics.models import RateWindow
from support import forms, outbox, signals, topics
from support.models import Outbox, SupportSignal, Ticket, TicketDeletion, TicketMessage


class HttpsAPIClient(APIClient):
    """Sends every request over HTTPS with a same-origin Referer, as a browser on the site does. With
    DJANGO_ENV=production (CI) SECURE_SSL_REDIRECT is on, so a plain-HTTP request would get a 301, and CSRF
    checks the Referer on secure writes."""

    def __init__(self, *args, **defaults):
        defaults.setdefault('HTTP_REFERER', 'https://testserver/en/contact/')
        super().__init__(*args, **defaults)

    def generic(self, method, path, *args, **kwargs):
        kwargs['secure'] = True
        return super().generic(method, path, *args, **kwargs)

CONTACT_URL = '/api/v1/support/contact/'
TICKETS_URL = '/api/v1/support/tickets/'
IP = '203.0.113.7'
MESSAGE = 'My sister inherits less than I expected, please explain zebra-quartz.'
EMAIL = 'visitor.private@example.org'
CASE_LINK = 'https://mawareeth.com/en/shared/secret-case-link-123'


class SupportCase(TransactionTestCase):
    def setUp(self):
        self.client = HttpsAPIClient(enforce_csrf_checks=True)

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
        self.assertEqual(sent_in_transaction, [False])  # the staff notice waits for the timer
        self.assertEqual(Ticket.objects.get().state, 'open')
        self.assertEqual(re.fullmatch(r'[0-9a-f]{32}', ticket.reply_token) is not None, True)
        kinds = list(TicketMessage.objects.order_by('pk').values_list('kind', flat=True))
        self.assertEqual(kinds, ['visitor', 'acknowledgement', 'staff_notice'])
        self.assertEqual(TicketMessage.objects.get(kind='visitor').body, MESSAGE)
        row = Outbox.objects.get(ticket_message__kind='acknowledgement')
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
            'reply_token', 'idempotency_key', 'created_at', 'messages', 'deletion_request',
            'deletion_requested_at', 'deletion_token_hash', 'deletion_link_expires_at', 'api_key'})
        ticket = Ticket.objects.get()
        self.assertIsNone(ticket.api_key)  # only the owner sets it, by issuing a key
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
        self.assertEqual(Outbox.objects.count(), 2)
        staff = Outbox.objects.get(ticket_message__kind='staff_notice')
        self.assertEqual((staff.status, staff.attempts), ('pending', 0))
        row = Outbox.objects.exclude(ticket_message__kind='staff_notice').get()
        self.assertEqual((row.status, row.attempts, row.last_error), ('pending', 1, 'SMTPException'))
        self.assertGreater(row.next_attempt_at, timezone.now() + timedelta(seconds=30))
        self.assertLess(row.next_attempt_at, timezone.now() + timedelta(seconds=90))
        self.assertEqual(outbox.process(), {'sent': 1, 'retry': 0, 'failed': 0, 'skipped': 0})  # the staff notice
        Outbox.objects.update(next_attempt_at=timezone.now() - timedelta(seconds=1))
        self.assertEqual(outbox.process()['sent'], 1)
        row.refresh_from_db()
        self.assertEqual((row.status, row.attempts), ('sent', 2))
        self.assertEqual(mail.outbox[-1].extra_headers['Message-ID'], seen[0])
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
        self.assertEqual(Outbox.objects.count(), 2)  # acknowledgement and one staff notice, none for the replay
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
        self.assertEqual(Outbox.objects.count(), 2)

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
        response = self.post(topic='x', locale='nl')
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
        self.assertEqual(self.client.get(CONTACT_URL, {'locale': 'nl'}).json()['topics'], fallback)
        self.assertEqual(self.client.get(CONTACT_URL).json()['topics'], fallback)

    def test_spanish_labels(self):
        from i18n import fallback_locale
        labels = [t['label'] for t in self.client.get(CONTACT_URL, {'locale': 'es'}).json()['topics']]
        self.assertEqual(labels, ['Pregunta sobre mi resultado', 'Acceso a la API', 'Otro asunto'])
        fallback = self.client.get(CONTACT_URL, {'locale': fallback_locale()}).json()['topics']
        self.assertNotEqual(labels, [t['label'] for t in fallback])

    def test_chinese_labels(self):
        from i18n import fallback_locale
        labels = [t['label'] for t in self.client.get(CONTACT_URL, {'locale': 'zh'}).json()['topics']]
        self.assertEqual(labels, ['关于我的结果的问题', 'API访问', '其他事项'])
        fallback = self.client.get(CONTACT_URL, {'locale': fallback_locale()}).json()['topics']
        self.assertNotEqual(labels, [t['label'] for t in fallback])

    def test_italian_labels(self):
        from i18n import fallback_locale
        labels = [t['label'] for t in self.client.get(CONTACT_URL, {'locale': 'it'}).json()['topics']]
        self.assertEqual(labels, ['Domanda sul mio risultato', "Accesso all'API", 'Altro'])
        fallback = self.client.get(CONTACT_URL, {'locale': fallback_locale()}).json()['topics']
        self.assertNotEqual(labels, [t['label'] for t in fallback])

    def test_german_labels(self):
        from i18n import fallback_locale
        labels = [t['label'] for t in self.client.get(CONTACT_URL, {'locale': 'de'}).json()['topics']]
        self.assertEqual(labels, ['Frage zu meinem Ergebnis', 'API-Zugang', 'Etwas anderes'])
        fallback = self.client.get(CONTACT_URL, {'locale': fallback_locale()}).json()['topics']
        self.assertNotEqual(labels, [t['label'] for t in fallback])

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
        self.assertEqual(sent.reply_to, [f't-{self.ticket.reply_token}@{settings.SUPPORT_REPLY_DOMAIN}'])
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


INBOUND_SECRET = 'Ab3_-' * 8
OLD_INBOUND_SECRET = 'Zz9-_' * 8


def inbound_url(secret=INBOUND_SECRET):
    return f'/api/v1/support/inbound/{secret}/'


@override_settings(SUPPORT_INBOUND_SECRETS=(INBOUND_SECRET,), SUPPORT_CONTACT_MIN_SECONDS=0)
class InboundTests(SupportCase):
    def setUp(self):
        super().setUp()
        self.ticket = self.make_ticket()

    def make_ticket(self, locale='en', **changes):
        fields = {'topic': 'something_else', 'email': EMAIL, 'locale': locale, 'idempotency_key': uuid.uuid4()}
        fields.update(changes)
        ticket = Ticket.objects.create(**fields)
        TicketMessage.objects.create(ticket=ticket, kind='visitor', body=MESSAGE)
        ack = TicketMessage.objects.create(ticket=ticket, kind='acknowledgement', body='Ack')
        Outbox.objects.create(ticket_message=ack, to=EMAIL, reply_to='t-x@reply.localhost',
                              subject=f'Ack subject {ticket.number}', body='Ack', status='sent',
                              sent_at=timezone.now(), message_id=f'<ack{uuid.uuid4().hex}@reply.localhost>')
        return ticket

    def address(self, ticket=None):
        return f't-{(ticket or self.ticket).reply_token}@{settings.SUPPORT_REPLY_DOMAIN}'

    def item(self, ticket=None, **changes):
        data = {'MessageId': f'<{uuid.uuid4().hex}@mail.example.org>',
                'Recipients': [self.address(ticket)], 'ExtractedMarkdownMessage': 'Thanks, this helps.',
                'RawTextBody': 'raw text', 'Subject': 'Re: something',
                'From': {'Address': 'someone@example.net'}, 'Attachments': []}
        data.update(changes)
        return {key: value for key, value in data.items() if value is not None}

    def send(self, *items, secret=INBOUND_SECRET, raw=None, method='post'):
        if raw is not None:
            return getattr(self.client, method)(inbound_url(secret), raw, content_type='application/json')
        return getattr(self.client, method)(inbound_url(secret), {'items': list(items)}, format='json')

    def stored(self):
        return TicketMessage.objects.filter(kind='visitor_email')

    def test_reply_is_stored_with_the_extracted_body(self):
        response = self.send(self.item())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {})
        message = self.stored().get()
        self.assertEqual((message.ticket_id, message.body), (self.ticket.pk, 'Thanks, this helps.'))
        self.assertEqual(len(message.inbound_key), 64)
        self.assertEqual(len(mail.outbox), 0)  # the staff notice waits for the timer

    def test_body_falls_back_to_text_then_html_and_is_truncated(self):
        self.send(self.item(ExtractedMarkdownMessage='  ', RawTextBody='plain words'))
        self.send(self.item(ExtractedMarkdownMessage=None, RawTextBody=None, RawHtmlBody='<p>html <b>words</b></p>'))
        self.send(self.item(ExtractedMarkdownMessage='x' * 25000))
        self.send(self.item(ExtractedMarkdownMessage='a\x00b'))
        self.send(self.item(ExtractedMarkdownMessage=None, RawTextBody=None))
        bodies = sorted(self.stored().values_list('body', flat=True))
        self.assertEqual(bodies, sorted(['plain words', 'html words', 'x' * 20000, 'ab', '']))

    def test_duplicate_message_id_is_stored_once_and_acknowledged(self):
        item = self.item(MessageId='<same@mail.example.org>')
        self.assertEqual(self.send(item).status_code, 200)
        self.assertEqual(self.send(dict(item, MessageId='  same@mail.example.org ')).status_code, 200)
        self.assertEqual(self.stored().count(), 1)

    def test_concurrent_duplicates_store_one_message(self):
        item = self.item(MessageId='<race@mail.example.org>')
        results = []

        def run():
            try:
                client = HttpsAPIClient()
                results.append(client.post(inbound_url(), {'items': [item]}, format='json').status_code)
            finally:
                connection.close()

        threads = [threading.Thread(target=run) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(results, [200, 200])
        self.assertEqual(self.stored().count(), 1)

    def test_closed_ticket_reopens(self):
        Ticket.objects.filter(pk=self.ticket.pk).update(state='closed', closed_at=timezone.now())
        self.send(self.item())
        self.ticket.refresh_from_db()
        self.assertEqual((self.ticket.state, self.ticket.closed_at), ('open', None))

    def test_attachments_queue_one_localized_threaded_notice_that_never_sets_first_reply(self):
        ticket = self.make_ticket(locale='fr')
        ack = Outbox.objects.get(ticket_message__ticket=ticket)
        self.send(self.item(ticket, Attachments=[{'Name': 'a.pdf', 'DownloadToken': 'tok'}]))
        row = Outbox.objects.get(ticket_message__kind='notice')
        self.assertEqual(row.ticket_message.ticket_id, ticket.pk)
        self.assertEqual(row.subject, f'Re: {ack.subject}')
        self.assertIn('pièces jointes', row.body)
        self.assertIn(str(ticket.number), row.body)
        self.assertEqual((row.in_reply_to, row.references), (ack.message_id, ack.message_id))
        self.assertEqual(len(mail.outbox), 1)
        row.refresh_from_db()
        ticket.refresh_from_db()
        self.assertEqual(row.status, 'sent')
        self.assertIsNone(ticket.first_reply_at)
        self.assertEqual(self.stored().count(), 1)

    def test_no_attachments_means_no_notice(self):
        self.send(self.item(Attachments=[]))
        self.assertEqual(TicketMessage.objects.filter(kind='notice').count(), 0)

    def test_wrong_absent_or_disabled_secret_is_404_for_every_method_touching_only_the_signal_table(self):
        from django.test.utils import CaptureQueriesContext
        sent = 0
        for secret in ('x' * 40, 'short', INBOUND_SECRET + 'x'):
            for method in ('post', 'get', 'put', 'delete', 'options'):
                with self.assertNoLogs('django.request'), CaptureQueriesContext(connection) as queries:
                    response = self.send(self.item(), secret=secret, method=method)
                sent += 1
                self.assertEqual(signal_counts().get(('inbound', 'not_found'), 0), sent)
                self.assertEqual((response.status_code, response.json()), (404, {'error': 'not_found'}))
                for query in queries.captured_queries:
                    self.assertTrue(
                        query['sql'] in ('BEGIN', 'COMMIT') or 'support_supportsignal' in query['sql']
                        or 'set_config' in query['sql'] or 'current_setting' in query['sql'], query['sql'])
        with override_settings(SUPPORT_INBOUND_SECRETS=()):
            self.assertEqual(self.send(self.item()).status_code, 404)
        self.assertEqual(signal_counts()[('inbound', 'not_found')], sent + 1)
        self.assertEqual(self.stored().count(), 0)

    def test_other_methods_with_a_valid_secret_are_405(self):
        for method in ('get', 'put', 'delete', 'options'):
            response = self.send(self.item(), method=method)
            self.assertEqual(response.status_code, 405)
            self.assertEqual(response['Allow'], 'POST')

    def test_rotation_accepts_either_secret(self):
        with override_settings(SUPPORT_INBOUND_SECRETS=(INBOUND_SECRET, OLD_INBOUND_SECRET)):
            self.assertEqual(self.send(self.item(), secret=OLD_INBOUND_SECRET).status_code, 200)
            self.assertEqual(self.send(self.item(), secret=INBOUND_SECRET).status_code, 200)
        self.assertEqual(self.stored().count(), 2)

    def test_unknown_deleted_and_ambiguous_recipients_are_dropped_with_200(self):
        other = self.make_ticket()
        gone = self.make_ticket()
        gone_address = self.address(gone)
        gone.delete()
        domain = settings.SUPPORT_REPLY_DOMAIN
        with self.assertLogs('mawareeth.support', 'INFO') as logs:
            response = self.send(
                self.item(Recipients=[f't-{"0" * 32}@{domain}']),
                self.item(Recipients=[gone_address]),
                self.item(Recipients=[self.address(), f'Other <{self.address(other).upper()}>']),
                self.item(Recipients=['someone@example.com', f't-{self.ticket.reply_token}@elsewhere.test']),
                self.item(Recipients='nope'), self.item(Recipients=[self.address()] * 51))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.stored().count(), 0)
        text = '\n'.join(logs.output)
        for reason in ('unknown_recipient', 'ambiguous_recipient', 'invalid_recipients'):
            self.assertIn(f'reason={reason}', text)

    def test_the_same_token_in_two_spellings_is_not_ambiguous(self):
        self.send(self.item(Recipients=[self.address(), f'Support <{self.address().upper()}>']))
        self.assertEqual(self.stored().count(), 1)

    def test_the_ticket_comes_from_the_token_never_from_subject_or_headers(self):
        other = self.make_ticket()
        self.send(self.item(Subject=f'Ticket {other.number}', InReplyTo=f'<ack-{other.number}@x>',
                            References=f'<{other.number}@x>', Headers={'X-Ticket': str(other.number)}))
        message = self.stored().get()
        self.assertEqual(message.ticket_id, self.ticket.pk)
        self.assertEqual(other.messages.filter(kind='visitor_email').count(), 0)

    def test_a_missing_or_blank_message_id_is_dropped_in_a_batch_that_still_stores_the_rest(self):
        with self.assertLogs('mawareeth.support', 'INFO') as logs:
            response = self.send(self.item(MessageId=None), self.item(MessageId=' <> '), self.item(MessageId=7),
                                 self.item(MessageId='m' * 999), self.item())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.stored().count(), 1)
        self.assertEqual(sum('reason=missing_message_id' in line for line in logs.output), 4)

    def test_malformed_bodies_are_400_and_store_nothing(self):
        for raw in ('not json', '{}', '{"items": []}', '{"items": "x"}', '[]', '{"items": {"a": 1}}',
                    '{"items": [null]}', '{"items": ["x", {}]}', '[' * 100000 + ']' * 100000,
                    '{"items": ' + '[' * 100000 + ']' * 100000 + '}'):
            with self.assertNoLogs('django.request'):
                response = self.send(raw=raw)
            self.assertEqual((response.status_code, response.json()), (400, {'error': 'invalid'}), raw)
        response = self.client.post(inbound_url(), b'\xff\xfe', content_type='application/json')
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.stored().count(), 0)

    def test_an_oversized_body_is_413(self):
        padding = 'x' * (2 * 1024 * 1024 + 10)
        with self.assertNoLogs('django.request'):
            response = self.send(raw=json.dumps({'items': [self.item(ExtractedMarkdownMessage=padding)]}))
        self.assertEqual((response.status_code, response.json()), (413, {'error': 'too_large'}))
        self.assertEqual(self.stored().count(), 0)

    def test_a_database_failure_is_503_with_retry_after_and_a_retry_stores_it_once(self):
        item = self.item(MessageId='<retry@mail.example.org>')
        with mock.patch('support.inbound.TicketMessage.objects') as manager, self.assertNoLogs('django.request'):
            manager.create.side_effect = OperationalError('boom')
            response = self.send(item)
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {'error': 'unavailable'})
        self.assertEqual(response['Retry-After'], '30')
        self.assertEqual(self.stored().count(), 0)
        self.assertEqual(self.send(item).status_code, 200)
        self.assertEqual(self.stored().count(), 1)

    def test_an_unexpected_error_is_503_not_an_acknowledgement(self):
        with mock.patch('support.inbound.store_item', side_effect=RuntimeError('boom')):
            response = self.send(self.item())
        self.assertEqual(response.status_code, 503)

    def test_responses_set_no_cookie_and_touch_no_session(self):
        for secret in (INBOUND_SECRET, 'x' * 40):
            for method in ('post', 'get'):
                response = self.send(self.item(), secret=secret, method=method)
                self.assertNotIn('Set-Cookie', response)
                self.assertEqual(len(response.cookies), 0)
        self.assertNotIn('sessionid', self.client.cookies)

    def test_logs_carry_only_fixed_codes(self):
        body = 'private-body-zebra'
        item = self.item(MessageId='<private-id-quartz@mail.example.org>', ExtractedMarkdownMessage=body)
        with self.assertLogs('mawareeth.support', 'INFO') as logs:
            self.send(item)
            self.send(item)
            self.send(self.item(Recipients=[f't-{"1" * 32}@{settings.SUPPORT_REPLY_DOMAIN}']))
        text = '\n'.join(logs.output)
        self.assertIn(f'support inbound outcome=stored reason=ok ticket={self.ticket.number}', text)
        self.assertIn('outcome=duplicate reason=duplicate', text)
        self.assertIn('outcome=rejected reason=unknown_recipient ticket=-', text)
        for private in (body, 'private-id-quartz', self.ticket.reply_token, INBOUND_SECRET, EMAIL, 'example.org'):
            self.assertNotIn(private, text)

    def test_stale_admin_form_does_not_close_an_inbound_reopened_ticket(self):
        import re as _re
        from django.contrib.auth import get_user_model
        from django.urls import reverse
        from django.utils import translation
        Ticket.objects.filter(pk=self.ticket.pk).update(state='closed', closed_at=timezone.now())
        owner = get_user_model().objects.create_superuser('owner', 'o@example.com', 'pw')
        http = self.client_class()
        http.force_login(owner)
        with translation.override('en'):
            url = reverse('admin:support_ticket_change', args=[self.ticket.pk])
        page = http.get(url, secure=True).content.decode()
        self.assertIn('name="opened_state"', page)
        self.assertEqual(_re.search(r'name="opened_state"[^>]*value="(\w+)"', page).group(1), 'closed')
        self.send(self.item())
        response = http.post(url, {
            'state': 'closed', 'opened_state': 'closed', 'reply': 'Following up.',
            'messages-TOTAL_FORMS': '0', 'messages-INITIAL_FORMS': '0',
            'messages-MIN_NUM_FORMS': '0', 'messages-MAX_NUM_FORMS': '1000'}, secure=True)
        self.assertEqual(response.status_code, 302)
        fresh = Ticket.objects.get(pk=self.ticket.pk)
        self.assertEqual((fresh.state, fresh.closed_at), ('open', None))
        self.assertEqual(TicketMessage.objects.filter(kind='reply').count(), 1)

    def test_nested_json_is_400_not_a_retry(self):
        response = self.send(raw='{"items": [' * 5000)
        self.assertEqual(response.status_code, 400)

    def test_a_nul_only_markdown_falls_back_to_the_text_body(self):
        self.send(self.item(ExtractedMarkdownMessage='\x00\x00', RawTextBody='usable text'))
        self.assertEqual(self.stored().get().body, 'usable text')

    def test_deeply_nested_html_is_an_empty_candidate_not_a_503(self):
        html = '<' * 3000
        response = self.send(self.item(ExtractedMarkdownMessage=None, RawTextBody=None, RawHtmlBody=html * 2))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.stored().count(), 1)

    def test_message_ids_differing_only_in_lone_surrogates_are_distinct(self):
        from support.inbound import inbound_key
        self.assertNotEqual(inbound_key('id-\ud800'), inbound_key('id-\udc00'))

    def test_a_later_item_failing_is_503_and_the_replay_stores_each_once(self):
        from support.replies import queue_attachment_notice as real
        batch = [self.item(MessageId=f'<batch{n}@mail.example.org>', Attachments=[{'Name': 'a'}]) for n in (1, 2)]
        calls = []

        def flaky(ticket):
            calls.append(1)
            if len(calls) == 2:
                raise OperationalError('boom')
            return real(ticket)

        with mock.patch('support.inbound.queue_attachment_notice', side_effect=flaky):
            response = self.send(*batch)
        self.assertEqual(response.status_code, 503)
        self.assertEqual(self.stored().count(), 1)
        self.assertEqual(TicketMessage.objects.filter(kind='notice').count(), 1)
        self.assertEqual(self.send(*batch).status_code, 200)
        self.assertEqual(self.stored().count(), 2)
        self.assertEqual(TicketMessage.objects.filter(kind='notice').count(), 2)

    def test_the_bounded_read_rejects_an_understated_content_length(self):
        raw = json.dumps({'items': [self.item(ExtractedMarkdownMessage='x' * 200)]})
        with mock.patch('support.inbound.MAX_BODY_BYTES', 100):
            from django.test import RequestFactory
            from support.inbound import InboundEmailView
            request = RequestFactory().post(inbound_url(), raw, content_type='application/json')
            request.META['CONTENT_LENGTH'] = '5'
            response = InboundEmailView.as_view()(request, secret=INBOUND_SECRET)
        self.assertEqual(response.status_code, 413)
        self.assertEqual(self.stored().count(), 0)


@override_settings(SUPPORT_INBOUND_SECRETS=(INBOUND_SECRET,), SUPPORT_CONTACT_MIN_SECONDS=0)
class InboundThreadTests(SupportCase):
    def test_contact_reply_visitor_email_and_second_reply_share_one_thread(self):
        from django.contrib.auth import get_user_model
        owner = get_user_model().objects.create_superuser('owner', 'o@example.com', 'pw')
        self.assertEqual(self.post().status_code, 201)
        ticket = Ticket.objects.get()
        ack = Outbox.objects.get(ticket_message__kind='acknowledgement')
        http = self.client_class()
        http.force_login(owner)
        from django.urls import reverse
        from django.utils import translation
        with translation.override('en'):
            change_url = reverse('admin:support_ticket_change', args=[ticket.pk])

        def reply(text):
            return http.post(change_url, {
                'state': 'open', 'reply': text, 'messages-TOTAL_FORMS': '0', 'messages-INITIAL_FORMS': '0',
                'messages-MIN_NUM_FORMS': '0', 'messages-MAX_NUM_FORMS': '1000'}, secure=True)

        self.assertEqual(reply('First answer.').status_code, 302)
        first = Outbox.objects.get(ticket_message__body='First answer.')
        item = {'MessageId': '<visitor-1@mail.example.org>', 'ExtractedMarkdownMessage': 'My follow-up.',
                'Recipients': [f't-{ticket.reply_token}@{settings.SUPPORT_REPLY_DOMAIN}']}
        for _ in range(2):
            response = self.client.post(inbound_url(), {'items': [item]}, format='json')
            self.assertEqual(response.status_code, 200)
        page = http.get(change_url, secure=True).content.decode()
        self.assertIn('My follow-up.', page)
        self.assertIn('visitor_email', page)
        self.assertEqual(reply('Second answer.').status_code, 302)
        self.assertEqual(list(ticket.messages.order_by('pk').values_list('kind', flat=True)),
                         ['visitor', 'acknowledgement', 'staff_notice', 'reply', 'visitor_email', 'staff_notice', 'reply'])
        self.assertEqual(ticket.messages.filter(kind='visitor_email').get().body, 'My follow-up.')
        self.assertEqual(len(mail.outbox), 3)
        second = mail.outbox[2]
        self.assertTrue(second.subject.startswith('Re: '))
        self.assertEqual(second.extra_headers['In-Reply-To'], first.message_id)
        self.assertEqual(second.extra_headers['References'], f'{ack.message_id} {first.message_id}')


@override_settings(SUPPORT_INBOUND_SECRETS=(INBOUND_SECRET,), SUPPORT_CONTACT_MIN_SECONDS=0)
class StaffNoticeTests(SupportCase):
    """Epic 13 follow-up: one content-free staff email per new Ticket and stored visitor reply."""

    def setUp(self):
        super().setUp()
        self.ticket = self.make_ticket()

    make_ticket = InboundTests.make_ticket
    address = InboundTests.address
    item = InboundTests.item
    send = InboundTests.send

    def staff_rows(self):
        return Outbox.objects.filter(ticket_message__kind='staff_notice')

    def admin_url(self, row):
        match = re.search(r'^Admin: (\S+)$', row.body, re.M)
        self.assertIsNotNone(match)
        return match.group(1)

    def assertContentFree(self, row, ticket):
        text = row.subject + row.body
        for secret in (MESSAGE, EMAIL, CASE_LINK, ticket.reply_token, 'Thanks, this helps.', 'zebra'):
            self.assertNotIn(secret, text)
        self.assertEqual(row.ticket_message.body, row.body)
        self.assertEqual((row.to, row.reply_to), (settings.SUPPORT_STAFF_EMAIL, settings.DEFAULT_FROM_EMAIL))
        self.assertEqual((row.in_reply_to, row.references), ('', ''))
        self.assertRegex(self.admin_url(row), rf'^https://testserver/([a-z-]+/)?admin/support/ticket/{ticket.number}/change/$')

    def assertStaffMail(self, message, ticket, subject, first_line):
        """The delivered staff email, exactly."""
        url = re.search(r'^Admin: (\S+)$', message.body, re.M).group(1)
        self.assertEqual(message.to, [settings.SUPPORT_STAFF_EMAIL])
        self.assertEqual(message.reply_to, [settings.DEFAULT_FROM_EMAIL])
        self.assertEqual(message.subject, subject)
        self.assertEqual(message.body, f'{first_line}\nTopic: {ticket.topic}\nAdmin: {url}\n\n'
                                       'Do not reply; answer in the admin.')
        self.assertEqual(message.from_email, settings.DEFAULT_FROM_EMAIL)
        self.assertNotIn('In-Reply-To', message.extra_headers)
        self.assertNotIn('References', message.extra_headers)
        self.assertIn('Message-ID', message.extra_headers)

    def contact(self, data=None):
        return self.post(data)

    def test_new_ticket_queues_one_pending_content_free_staff_row_and_sends_nothing_itself(self):
        Ticket.objects.all().delete()
        response = self.contact()
        self.assertEqual(response.status_code, 201)
        ticket = Ticket.objects.get()
        self.assertEqual(response.json(), {'ticket': {'number': ticket.number}, 'email': 'sent'})
        row = self.staff_rows().get()
        self.assertContentFree(row, ticket)
        self.assertEqual((row.status, row.attempts), ('pending', 0))
        self.assertEqual([m.to for m in mail.outbox], [[EMAIL]])  # the request sent only the acknowledgement
        self.assertEqual(outbox.process()['sent'], 1)
        self.assertEqual(len(mail.outbox), 2)
        self.assertStaffMail(mail.outbox[1], ticket, f'Mawareeth support: new Ticket {ticket.number}',
                             f'New Ticket: Ticket {ticket.number}')
        self.assertNotIn('t-', mail.outbox[1].reply_to[0])

    def test_contact_replay_queues_no_staff_row(self):
        Ticket.objects.all().delete()
        data = self.payload()
        self.post(data)
        self.assertEqual(self.post(data).status_code, 200)
        self.assertEqual(self.staff_rows().count(), 1)

    def test_smtp_down_leaves_both_rows_pending_and_the_answer_unchanged(self):
        Ticket.objects.all().delete()
        with mock.patch.object(mail.EmailMessage, 'send', side_effect=SMTPException):
            response = self.contact()
        ticket = Ticket.objects.get()
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json(), {'ticket': {'number': ticket.number}, 'email': 'pending'})
        self.assertEqual(list(Outbox.objects.values_list('status', flat=True)), ['pending', 'pending'])
        self.assertEqual(self.staff_rows().count(), 1)
        self.assertEqual(self.staff_rows().get().attempts, 0)

    def test_stored_visitor_reply_queues_one_pending_staff_row_and_sends_nothing_itself(self):
        self.assertEqual(self.send(self.item()).status_code, 200)
        self.assertEqual(len(mail.outbox), 0)
        row = self.staff_rows().get()
        self.assertEqual((row.status, row.attempts), ('pending', 0))
        self.assertContentFree(row, self.ticket)
        self.assertEqual(outbox.process()['sent'], 1)
        self.assertStaffMail(mail.outbox[0], self.ticket, f'Mawareeth support: visitor reply on Ticket {self.ticket.number}',
                             f'Visitor reply: Ticket {self.ticket.number}')

    def test_reply_that_reopens_says_so(self):
        Ticket.objects.filter(pk=self.ticket.pk).update(state='closed', closed_at=timezone.now())
        self.send(self.item())
        self.assertEqual(Ticket.objects.get(pk=self.ticket.pk).state, 'open')
        self.assertEqual(len(mail.outbox), 0)
        self.assertEqual(outbox.process()['sent'], 1)
        self.assertStaffMail(mail.outbox[0], self.ticket, f'Mawareeth support: visitor reply on Ticket {self.ticket.number}',
                             f'Visitor reply (Ticket reopened): Ticket {self.ticket.number}')
        from urllib.parse import urlsplit
        from django.urls import resolve
        url = self.admin_url(self.staff_rows().get())
        path = urlsplit(url).path
        match = resolve(path)
        self.assertEqual(match.url_name, 'support_ticket_change')
        self.assertEqual(match.kwargs['object_id'], str(self.ticket.number))

    def test_duplicate_and_rejected_items_queue_nothing(self):
        item = self.item()
        self.send(item)
        self.send(item, self.item(Recipients=['nobody@example.org']))
        self.assertEqual(self.staff_rows().count(), 1)

    def test_attachments_queue_the_visitor_notice_and_one_staff_row(self):
        self.send(self.item(Attachments=[{'Name': 'a.pdf', 'DownloadToken': 'tok'}]))
        self.assertEqual(TicketMessage.objects.filter(kind='notice').count(), 1)
        self.assertEqual(self.staff_rows().count(), 1)
        self.assertEqual([m.to for m in mail.outbox], [[EMAIL]])

    def test_owner_reply_after_a_staff_row_threads_only_onto_the_visitor_conversation(self):
        from support.replies import queue_reply
        ack = Outbox.objects.get(ticket_message__kind='acknowledgement')
        self.send(self.item())
        staff = self.staff_rows().get()
        self.assertEqual(outbox.process()['sent'], 1)
        self.assertIsNone(Ticket.objects.get(pk=self.ticket.pk).first_reply_at)
        with transaction.atomic():
            row = queue_reply(self.ticket, 'Our answer.')
        self.assertEqual((row.in_reply_to, row.references), (ack.message_id, ack.message_id))
        self.assertNotIn(staff.message_id, row.references)
        self.assertEqual(row.subject, f'Re: {ack.subject}')
        row.refresh_from_db()
        self.assertEqual(row.status, 'sent')
        self.assertIsNotNone(Ticket.objects.get(pk=self.ticket.pk).first_reply_at)

    def test_staff_rows_go_with_the_ticket(self):
        self.send(self.item())
        self.ticket.delete()
        self.assertEqual(self.staff_rows().count(), 0)

    def failing_staff_insert(self):
        real = Outbox.objects.create

        def create(**fields):
            if fields.get('to') == settings.SUPPORT_STAFF_EMAIL:
                raise RuntimeError('staff insert failed')
            return real(**fields)

        return mock.patch.object(Outbox.objects, 'create', create)

    def test_a_failing_staff_insert_rolls_contact_back_and_a_retry_stores_one_row(self):
        Ticket.objects.all().delete()
        data = self.payload()
        with self.failing_staff_insert():
            with self.assertRaises(RuntimeError):
                self.post(data)
        self.assertNothingCreated()
        self.assertEqual(mail.outbox, [])
        self.assertEqual(self.post(data).status_code, 201)
        self.assertEqual(self.staff_rows().count(), 1)
        self.assertEqual(Ticket.objects.count(), 1)

    def test_a_failing_staff_insert_rolls_the_inbound_item_back_and_a_retry_stores_one_row(self):
        Ticket.objects.filter(pk=self.ticket.pk).update(state='closed', closed_at=timezone.now())
        item = self.item()
        with self.failing_staff_insert():
            self.assertEqual(self.send(item).status_code, 503)
        self.assertEqual(TicketMessage.objects.filter(kind='visitor_email').count(), 0)
        self.assertEqual(self.staff_rows().count(), 0)
        self.assertEqual(Ticket.objects.get(pk=self.ticket.pk).state, 'closed')
        self.assertEqual(self.send(item).status_code, 200)
        self.assertEqual(TicketMessage.objects.filter(kind='visitor_email').count(), 1)
        self.assertEqual(self.staff_rows().count(), 1)
        self.assertEqual(Ticket.objects.get(pk=self.ticket.pk).state, 'open')

    def test_a_failing_staff_send_does_not_change_the_contact_email_status(self):
        Ticket.objects.all().delete()
        data = self.payload()
        first = self.post(data)
        real_send = mail.EmailMessage.send

        def staff_down(message, *args, **kwargs):
            if message.to == [settings.SUPPORT_STAFF_EMAIL]:
                raise SMTPException('staff mailbox down')
            return real_send(message, *args, **kwargs)

        with mock.patch.object(mail.EmailMessage, 'send', staff_down):
            self.assertEqual(outbox.process()['retry'], 1)
        self.assertEqual(self.staff_rows().get().status, 'pending')
        replay = self.post(data)
        self.assertEqual((first.status_code, replay.status_code), (201, 200))
        self.assertEqual((first.json()['email'], replay.json()['email']), ('sent', 'sent'))

    def test_the_emailed_admin_link_opens_that_tickets_change_page(self):
        from django.contrib.auth import get_user_model
        from urllib.parse import urlparse
        owner = get_user_model().objects.create_superuser('owner', 'o@example.com', 'pw')
        self.send(self.item())
        url = self.admin_url(self.staff_rows().get())
        self.assertTrue(url.startswith('https://testserver/'))
        http = self.client_class()
        http.force_login(owner)
        response = http.get(urlparse(url).path, secure=True, follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['original'].pk, self.ticket.pk)

    def test_the_timer_command_sends_the_staff_notice(self):
        import io
        from django.core.management import call_command
        Ticket.objects.all().delete()
        self.contact()
        ticket = Ticket.objects.get()
        self.assertEqual(len(mail.outbox), 1)  # only the visitor acknowledgement sent in-request
        call_command('send_support_outbox', stdout=io.StringIO())
        staff_emails = [m for m in mail.outbox if m.to == [settings.SUPPORT_STAFF_EMAIL]]
        self.assertEqual(len(staff_emails), 1)
        row = Outbox.objects.get(ticket_message__kind=TicketMessage.STAFF_NOTICE)
        self.assertEqual(row.status, Outbox.SENT)


DELETION_CONFIRM_URL = '/api/v1/support/deletion/confirm/'


class DeletionBase(SupportCase):
    def make_ticket(self, locale='en', closed_ago=None, state=None, **changes):
        fields = {'topic': 'something_else', 'email': EMAIL, 'locale': locale, 'idempotency_key': uuid.uuid4()}
        if closed_ago is not None:
            fields.update(state='closed', closed_at=timezone.now() - closed_ago)
        fields.update(changes)
        ticket = Ticket.objects.create(**fields)
        TicketMessage.objects.create(ticket=ticket, kind='visitor', body=MESSAGE)
        ack = TicketMessage.objects.create(ticket=ticket, kind='acknowledgement', body='Ack')
        Outbox.objects.create(ticket_message=ack, to=EMAIL, reply_to='t-x@reply.localhost',
                              subject=f'Ack {ticket.number}', body='Ack', status='sent',
                              sent_at=timezone.now(), message_id=f'<ack{uuid.uuid4().hex}@reply.localhost>')
        return ticket

    def add_pending(self, ticket):
        message = TicketMessage.objects.create(ticket=ticket, kind='reply', body='Pending reply')
        return Outbox.objects.create(ticket_message=message, to=EMAIL, reply_to='t-x@reply.localhost', subject='S',
                                     body='Pending reply', message_id=f'<p{uuid.uuid4().hex}@reply.localhost>')

    def assert_no_leak(self, logs, *secrets_):
        text = '\n'.join(logs.output)
        for secret in (EMAIL, MESSAGE, 'Pending reply', *secrets_):
            self.assertNotIn(secret, text)


class DeletionTests(DeletionBase):
    def test_delete_ticket_removes_everything_and_writes_an_opaque_ledger_row(self):
        from support import deletion
        ticket = self.make_ticket()
        self.add_pending(ticket)
        with self.assertLogs('mawareeth.support', 'INFO') as logs:
            self.assertTrue(deletion.delete_ticket(ticket.pk, 'request', timezone.now()))
        self.assertEqual(logs.output, [f'INFO:mawareeth.support:support deletion outcome=deleted reason=request '
                                       f'ticket={ticket.number}'])
        self.assertEqual((Ticket.objects.count(), TicketMessage.objects.count(), Outbox.objects.count()), (0, 0, 0))
        row = TicketDeletion.objects.get()
        self.assertEqual((row.token_hash, row.number, row.reason),
                         (deletion.sha256_hex(ticket.reply_token), ticket.number, 'request'))
        self.assertIsNotNone(row.requested_at)
        self.assertFalse(deletion.delete_ticket(ticket.pk, 'request'))
        self.assertEqual(TicketDeletion.objects.count(), 1)

    def test_months_before_clamps_the_day(self):
        from datetime import datetime, timezone as tz
        from support.deletion import months_before
        self.assertEqual(months_before(datetime(2025, 2, 28, 5, tzinfo=tz.utc), 12), datetime(2024, 2, 28, 5, tzinfo=tz.utc))
        self.assertEqual(months_before(datetime(2025, 3, 29, tzinfo=tz.utc), 1), datetime(2025, 2, 28, tzinfo=tz.utc))
        self.assertEqual(months_before(datetime(2024, 2, 29, tzinfo=tz.utc), 12), datetime(2023, 2, 28, tzinfo=tz.utc))
        self.assertEqual(months_before(datetime(2026, 1, 15, tzinfo=tz.utc), 12), datetime(2025, 1, 15, tzinfo=tz.utc))

    def test_inbound_after_deletion_is_unknown_and_recreates_nothing(self):
        from support import deletion
        ticket = self.make_ticket()
        token = ticket.reply_token
        deletion.delete_ticket(ticket.pk, 'request')
        from support.inbound import store_item
        self.assertEqual(store_item(token, 'k' * 64, 'hello', False, lambda number: ''), ('rejected', 'unknown_recipient', None))
        self.assertEqual(Ticket.objects.count(), 0)

    def test_in_flight_send_of_a_deleted_ticket_is_skipped(self):
        from support import deletion
        ticket = self.make_ticket(first_reply_at=None)
        row = self.add_pending(ticket)
        message = row.ticket_message
        claimed = outbox.claim(row.pk)
        self.assertIsNotNone(claimed)
        deletion.delete_ticket(ticket.pk, 'request')
        self.assertEqual(outbox.send_claimed(claimed), outbox.SKIPPED)
        self.assertEqual(len(mail.outbox), 0)
        self.assertEqual(outbox._finish(claimed), outbox.SKIPPED)
        self.assertEqual(Outbox.objects.count(), 0)
        self.assertEqual(TicketMessage.objects.filter(pk=message.pk).count(), 0)

    def test_pending_delivery_after_commit_of_a_deleted_ticket_claims_nothing(self):
        from support import deletion
        ticket = self.make_ticket()
        row = self.add_pending(ticket)
        deletion.delete_ticket(ticket.pk, 'request')
        self.assertEqual(outbox.deliver(row.pk), outbox.SKIPPED)
        self.assertEqual(len(mail.outbox), 0)


class PurgeTests(DeletionBase):
    def run_purge(self, *args):
        out = StringIO()
        call_command('purge_support_data', *args, stdout=out)
        return out.getvalue().strip()

    def test_fixed_clock_cutoff(self):
        from datetime import datetime, timezone as tz
        from support import deletion
        due = self.make_ticket()
        kept = self.make_ticket()
        Ticket.objects.filter(pk=due.pk).update(
            state='closed', closed_at=datetime(2025, 6, 15, 11, 59, 59, tzinfo=tz.utc))
        Ticket.objects.filter(pk=kept.pk).update(
            state='closed', closed_at=datetime(2025, 6, 15, 12, 0, 1, tzinfo=tz.utc))
        counts = deletion.purge(now=datetime(2026, 6, 15, 12, 0, tzinfo=tz.utc))
        self.assertEqual(counts['tickets'], 1)
        self.assertEqual(list(Ticket.objects.values_list('pk', flat=True)), [kept.pk])

    def test_only_due_closed_tickets_are_purged(self):
        from support.deletion import months_before
        now = timezone.now()
        edge = (now - months_before(now, 12)) + timedelta(seconds=1)
        due = self.make_ticket(closed_ago=edge)
        pending = self.add_pending(due)
        young = self.make_ticket(closed_ago=timedelta(days=330))
        opened = self.make_ticket()
        reopened = self.make_ticket(closed_ago=timedelta(days=400))
        Ticket.objects.filter(pk=reopened.pk).update(state='open', closed_at=None)
        line = self.run_purge()
        self.assertTrue(line.startswith('support_purge tickets=1 payloads=0 '), line)
        self.assertEqual(set(Ticket.objects.values_list('pk', flat=True)), {young.pk, opened.pk, reopened.pk})
        self.assertFalse(Outbox.objects.filter(pk=pending.pk).exists())
        self.assertEqual(TicketDeletion.objects.get().reason, 'retention')
        self.assertTrue(self.run_purge().startswith('support_purge tickets=0 '))

    def test_reopened_ticket_is_kept_by_the_recheck_under_lock(self):
        from support import deletion
        ticket = self.make_ticket(closed_ago=timedelta(days=400))
        stale = Ticket.objects.get(pk=ticket.pk)
        Ticket.objects.filter(pk=ticket.pk).update(state='open', closed_at=None)
        cutoff = timezone.now()
        self.assertFalse(deletion.delete_ticket(stale.pk, 'retention', recheck=lambda t: deletion._due(t, cutoff)))
        self.assertTrue(Ticket.objects.filter(pk=ticket.pk).exists())

    def test_limit_bounds_tickets_per_run(self):
        for _ in range(3):
            self.make_ticket(closed_ago=timedelta(days=500))
        self.assertTrue(self.run_purge('--limit', '2').startswith('support_purge tickets=2 '))
        self.assertEqual(Ticket.objects.count(), 1)

    def test_payloads_windows_ledger_and_links(self):
        now = timezone.now()
        ticket = self.make_ticket()

        def row(status, sent_ago):
            message = TicketMessage.objects.create(ticket=ticket, kind='reply', body='x')
            return Outbox.objects.create(
                ticket_message=message, to=EMAIL, reply_to='r', subject='S', body='Secret payload', status=status,
                sent_at=now - sent_ago if sent_ago else None, message_id=f'<{uuid.uuid4().hex}@reply.localhost>')
        old, recent, failed, pending = (row('sent', timedelta(days=31)), row('sent', timedelta(days=29)),
                                        row('failed', None), row('pending', None))
        Outbox.objects.filter(pk=failed.pk).update(sent_at=now - timedelta(days=40))
        RateWindow.objects.create(scope='contact', subject='a' * 64, window_start=now - timedelta(hours=3), count=1)
        RateWindow.objects.create(scope='contact', subject='b' * 64, window_start=now - timedelta(minutes=30), count=1)
        RateWindow.objects.create(scope='other', subject='c' * 64, window_start=now - timedelta(hours=3), count=1)
        RateWindow.objects.create(scope='public_api', subject='d' * 64, window_start=now - timedelta(hours=3), count=1)
        RateWindow.objects.create(scope='public_api', subject='e' * 64, window_start=now - timedelta(minutes=30), count=1)
        TicketDeletion.objects.create(token_hash='1' * 64, number=1, reason='request',
                                      deleted_at=now - timedelta(days=401))
        TicketDeletion.objects.create(token_hash='2' * 64, number=2, reason='request',
                                      deleted_at=now - timedelta(days=399))
        Ticket.objects.filter(pk=ticket.pk).update(
            deletion_request='link_sent', deletion_requested_at=now, deletion_token_hash='f' * 64,
            deletion_link_expires_at=now - timedelta(seconds=1))
        line = self.run_purge()
        self.assertEqual(line, 'support_purge tickets=0 payloads=1 windows=2 ledger=1 links=1 signals=0')
        old.refresh_from_db()
        self.assertEqual((old.body, old.status, bool(old.message_id)), ('', 'sent', True))
        for kept in (recent, failed, pending):
            kept.refresh_from_db()
            self.assertEqual(kept.body, 'Secret payload')
        self.assertEqual(sorted(RateWindow.objects.values_list('subject', flat=True)),
                         [c * 64 for c in 'bce'])
        self.assertEqual(TicketDeletion.objects.get().number, 2)
        ticket.refresh_from_db()
        self.assertEqual((ticket.deletion_request, ticket.deletion_token_hash), ('unverified', None))

    def test_database_failure_names_only_the_class(self):
        with mock.patch('support.deletion.purge', side_effect=OperationalError('password=hunter2 host')):
            with self.assertRaises(CommandError) as raised:
                self.run_purge()
        self.assertEqual(str(raised.exception), 'database unreachable: OperationalError')


@override_settings(SUPPORT_INBOUND_SECRETS=(INBOUND_SECRET,))
class DeletionAdminTests(DeletionBase):
    def setUp(self):
        super().setUp()
        from django.contrib.auth import get_user_model
        from django.urls import reverse
        from django.utils import translation
        self.owner = get_user_model().objects.create_superuser('owner', 'o@example.com', 'pw')
        self.http = self.client_class(enforce_csrf_checks=False)
        self.http.force_login(self.owner)
        self.ticket = self.make_ticket(locale='fr')
        with translation.override('en'):
            self.change_url = reverse('admin:support_ticket_change', args=[self.ticket.pk])
            self.list_url = reverse('admin:support_ticket_changelist')
            self.ledger_url = reverse('admin:support_ticketdeletion_changelist')
            self.ledger_add_url = reverse('admin:support_ticketdeletion_add')

    def save(self, deletion='', reply='', state='open'):
        return self.http.post(self.change_url, {
            'state': state, 'reply': reply, 'deletion': deletion,
            'messages-TOTAL_FORMS': '0', 'messages-INITIAL_FORMS': '0',
            'messages-MIN_NUM_FORMS': '0', 'messages-MAX_NUM_FORMS': '1000'}, secure=True)

    def test_verified_delete_redirects_to_the_list_and_writes_the_ledger(self):
        response = self.save('delete_verified')
        self.assertRedirects(response, self.list_url, fetch_redirect_response=False)
        self.assertFalse(Ticket.objects.exists())
        row = TicketDeletion.objects.get()
        self.assertEqual(row.reason, 'request')
        self.assertIsNotNone(row.requested_at)
        self.assertNotContains(self.http.get(self.list_url, secure=True), f'>{self.ticket.number}<')

    def test_unverified_records_and_keeps_the_first_time(self):
        self.assertEqual(self.save('record_unverified').status_code, 302)
        self.ticket.refresh_from_db()
        first = self.ticket.deletion_requested_at
        self.assertEqual(self.ticket.deletion_request, 'unverified')
        self.assertIsNotNone(first)
        self.save('record_unverified')
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.deletion_requested_at, first)
        self.assertEqual(TicketDeletion.objects.count(), 0)

    def test_send_link_queues_the_email_and_stores_only_the_hash(self):
        from support import deletion
        self.assertEqual(self.save('send_link').status_code, 302)
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.deletion_request, 'link_sent')
        sent = mail.outbox[-1]
        match = re.search(r'https?://testserver/fr/support/delete/#([A-Za-z0-9_-]+)', sent.body)
        self.assertIsNotNone(match, sent.body)
        self.assertIn('/fr/support/delete/#', sent.body)
        token = match.group(1)
        self.assertEqual(self.ticket.deletion_token_hash, deletion.sha256_hex(token))
        stored = self.ticket.messages.get(kind='notice')
        self.assertIn('[link]', stored.body)
        self.assertNotIn(token, stored.body)
        self.assertIn(f'ticket {self.ticket.number}'.lower(), sent.body.lower())
        self.assertAlmostEqual((self.ticket.deletion_link_expires_at - timezone.now()).days, 6, delta=1)
        # the token is nowhere in the database except the outbox body
        self.assertNotIn(token, ''.join(TicketMessage.objects.values_list('body', flat=True)))
        # the emailed token confirms through the public endpoint and deletes the Ticket
        visitor = HttpsAPIClient(enforce_csrf_checks=True)
        visitor.get(CONTACT_URL, REMOTE_ADDR=IP)
        confirmed = visitor.post(DELETION_CONFIRM_URL, {'token': token}, format='json', REMOTE_ADDR=IP,
                                 HTTP_X_CSRFTOKEN=visitor.cookies['csrftoken'].value)
        self.assertEqual(confirmed.status_code, 200)
        self.assertFalse(Ticket.objects.filter(pk=self.ticket.pk).exists())

    def test_reply_with_a_deletion_action_is_a_form_error(self):
        response = self.save('delete_verified', reply='Hi')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'either a reply or a deletion action')
        self.assertTrue(Ticket.objects.exists())
        self.assertEqual(len(mail.outbox), 0)
        self.assertEqual(Outbox.objects.filter(ticket_message__kind='reply').count(), 0)

    def test_list_shows_the_request_columns_and_ledger_is_read_only(self):
        self.save('record_unverified')
        response = self.http.get(self.list_url, secure=True)
        self.assertContains(response, 'column-deletion_request')
        self.assertContains(response, 'column-deletion_requested_at')
        self.assertEqual(self.http.get(self.list_url, {'deletion_request': 'unverified'}, secure=True).status_code, 200)
        TicketDeletion.objects.create(token_hash='a' * 64, number=9, reason='retention', deleted_at=timezone.now())
        response = self.http.get(self.ledger_url, secure=True)
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'a' * 64)
        self.assertEqual(self.http.get(self.ledger_add_url, secure=True).status_code, 403)

    def test_ledger_admin_is_owner_only(self):
        from django.contrib.auth import get_user_model
        staff = get_user_model().objects.create_user('staff', 's@example.com', 'pw', is_staff=True)
        http = self.client_class()
        http.force_login(staff)
        self.assertEqual(http.get(self.ledger_url, secure=True).status_code, 403)


class DeletionConfirmTests(DeletionBase):
    def setUp(self):
        super().setUp()
        from django.core.cache import cache
        cache.clear()

    def link(self, ticket, **changes):
        from support import deletion
        token = 'tok-' + uuid.uuid4().hex
        fields = {'deletion_request': 'link_sent', 'deletion_requested_at': timezone.now(),
                  'deletion_token_hash': deletion.sha256_hex(token),
                  'deletion_link_expires_at': timezone.now() + timedelta(days=7)}
        fields.update(changes)
        Ticket.objects.filter(pk=ticket.pk).update(**fields)
        return token

    def confirm(self, token, csrf=True, **extra):
        headers = {'HTTP_X_CSRFTOKEN': self.csrf()} if csrf else {}
        return self.client.post(DELETION_CONFIRM_URL, {'token': token}, format='json', REMOTE_ADDR=IP,
                                **headers, **extra)

    def test_valid_token_deletes_once_and_leaks_nothing(self):
        ticket = self.make_ticket()
        self.add_pending(ticket)
        token = self.link(ticket)
        with self.assertLogs('mawareeth.support', 'INFO') as logs:
            response = self.confirm(token)
        self.assertEqual((response.status_code, response.json()), (200, {'deleted': True}))
        self.assert_no_leak(logs, token)
        cookies = [name for name in response.cookies if name != 'csrftoken']
        self.assertEqual(cookies, [])
        self.assertFalse(Ticket.objects.exists())
        self.assertEqual(Outbox.objects.count(), 0)
        row = TicketDeletion.objects.get()
        self.assertEqual((row.reason, row.number), ('request', ticket.number))
        again = self.confirm(token)
        self.assertEqual((again.status_code, again.json()), (404, {'error': 'invalid'}))

    def test_every_invalid_case_is_the_same_404(self):
        ticket = self.make_ticket()
        expired = self.link(ticket, deletion_link_expires_at=timezone.now() - timedelta(seconds=1))
        other = self.make_ticket()
        unverified = self.link(other, deletion_request='unverified')
        for value in (expired, unverified, 'nope', '', 'x' * 201, None, 5, ['a'], 'a b', 'tok/../x'):
            response = self.confirm(value)
            self.assertEqual((response.status_code, response.json()), (404, {'error': 'invalid'}), value)
        # a JSON token holding a lone surrogate must not reach the hash (it cannot be encoded)
        response = self.client.post(DELETION_CONFIRM_URL, b'{"token": "\\ud800"}', content_type='application/json',
                                    REMOTE_ADDR=IP, HTTP_X_CSRFTOKEN=self.csrf())
        self.assertEqual((response.status_code, response.json()), (404, {'error': 'invalid'}))
        for raw in (b'not json', b'[]', b'{"token":"' + b'a' * 2000 + b'"}'):
            response = self.client.post(DELETION_CONFIRM_URL, raw, content_type='application/json', REMOTE_ADDR=IP,
                                        HTTP_X_CSRFTOKEN=self.csrf())
            self.assertEqual(response.status_code, 404)
        self.assertEqual(Ticket.objects.count(), 2)

    def test_csrf_is_required(self):
        ticket = self.make_ticket()
        token = self.link(ticket)
        self.assertEqual(self.confirm(token, csrf=False).status_code, 403)
        self.assertTrue(Ticket.objects.exists())

    def test_get_never_deletes(self):
        ticket = self.make_ticket()
        self.link(ticket)
        self.assertEqual(self.client.get(DELETION_CONFIRM_URL, REMOTE_ADDR=IP).status_code, 405)
        self.assertTrue(Ticket.objects.exists())

    def test_database_error_is_503_with_retry_after(self):
        with mock.patch('support.deletion.confirm_link', side_effect=OperationalError('boom')):
            response = self.confirm('abc')
        self.assertEqual((response.status_code, response.json(), response['Retry-After']),
                         (503, {'error': 'unavailable'}, '30'))

    def test_throttled_per_client(self):
        for _ in range(20):
            self.assertEqual(self.confirm('nope').status_code, 404)
        self.assertEqual(self.confirm('nope').status_code, 429)


class ReplayTests(DeletionBase):
    def export(self):
        out = StringIO()
        call_command('export_support_deletions', stdout=out)
        return out.getvalue()

    def replay(self, text):
        out = StringIO()
        with mock.patch('sys.stdin', StringIO(text)):
            call_command('replay_support_deletions', stdout=out)
        return out.getvalue().strip()

    def test_export_format_and_replay_after_restore(self):
        from support import deletion
        ticket = self.make_ticket()
        survivor = self.make_ticket()
        deletion.delete_ticket(ticket.pk, 'request')
        exported = self.export()
        row = TicketDeletion.objects.get()
        self.assertEqual(exported.strip(), '\t'.join([row.token_hash, str(ticket.number), 'request',
                                                      row.deleted_at.strftime('%Y-%m-%dT%H:%M:%SZ')]))
        # a restore: the ledger row and the Ticket (with a pending outbox) are back as at backup time
        TicketDeletion.objects.all().delete()
        restored = Ticket.objects.create(
            number=ticket.number, topic='x', email=EMAIL, locale='en', idempotency_key=uuid.uuid4(),
            reply_token=ticket.reply_token)
        pending = self.add_pending(restored)
        self.assertEqual(self.replay(exported), 'support_replay entries=1 deleted=1')
        self.assertFalse(Ticket.objects.filter(pk=restored.pk).exists())
        self.assertFalse(Outbox.objects.filter(pk=pending.pk).exists())
        self.assertTrue(Ticket.objects.filter(pk=survivor.pk).exists())
        self.assertEqual(TicketDeletion.objects.get().token_hash, row.token_hash)
        self.assertEqual(self.replay(exported), 'support_replay entries=1 deleted=0')

    def test_replay_matches_the_token_not_a_reused_number(self):
        from support import deletion
        ticket = self.make_ticket()
        deletion.delete_ticket(ticket.pk, 'retention')
        exported = self.export()
        newcomer = Ticket.objects.create(number=ticket.number, topic='x', email=EMAIL, locale='en',
                                         idempotency_key=uuid.uuid4())
        self.assertEqual(self.replay(exported), 'support_replay entries=1 deleted=0')
        self.assertTrue(Ticket.objects.filter(pk=newcomer.pk).exists())

    def test_a_malformed_line_changes_nothing(self):
        ticket = self.make_ticket()
        from support import deletion
        good = f'{deletion.sha256_hex(ticket.reply_token)}\t5\trequest\t2026-01-02T03:04:05Z'
        for bad in ('garbage', f'{"A" * 64}\t5\trequest\t2026-01-02T03:04:05Z', good.replace('request', 'other'),
                    good.replace('\t5\t', '\t0\t'), good.replace('05Z', '05'), good.replace('2026-01-02', '2026-13-02'),
                    good.replace('\t5\t', '\t99999999999999999999\t'), ''):
            with self.assertRaises(CommandError, msg=bad):
                self.replay(good + '\n' + bad + '\n')
        self.assertTrue(Ticket.objects.filter(pk=ticket.pk).exists())
        self.assertEqual(TicketDeletion.objects.count(), 0)
        self.assertEqual(self.replay(''), 'support_replay entries=0 deleted=0')


def restart_ticket_numbers():
    """Flushing tables keeps the sequence: put it back so later tests see small Ticket numbers."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT setval(pg_get_serial_sequence('support_ticket', 'number'), 1, false)")


def signal_counts():
    counts = {}
    for row in SupportSignal.objects.all():
        counts[(row.source, row.outcome)] = counts.get((row.source, row.outcome), 0) + row.count
    return counts


@override_settings(SUPPORT_CONTACT_MIN_SECONDS=0, SUPPORT_INBOUND_SECRETS=(INBOUND_SECRET,))
class SignalTests(SupportCase):
    """Story 13.6: redacted operational signals, the metrics command and their retention."""

    def make_row(self, **changes):
        ticket = Ticket.objects.create(topic='something_else', email=EMAIL, locale='en', idempotency_key=uuid.uuid4())
        message = TicketMessage.objects.create(ticket=ticket, kind='acknowledgement', body='Body')
        fields = {'ticket_message': message, 'to': EMAIL, 'reply_to': 't-x@reply.localhost', 'subject': 'S',
                  'body': 'Body', 'message_id': f'<{uuid.uuid4().hex}@reply.localhost>',
                  'next_attempt_at': timezone.now() - timedelta(seconds=5)}
        fields.update(changes)
        return Outbox.objects.create(**fields)

    def inbound_item(self, ticket, **changes):
        data = {'MessageId': f'<{uuid.uuid4().hex}@mail.example.org>',
                'Recipients': [f't-{ticket.reply_token}@{settings.SUPPORT_REPLY_DOMAIN}'],
                'ExtractedMarkdownMessage': 'Thanks, this helps.', 'Attachments': []}
        data.update(changes)
        return data

    def deliver(self, *items, secret=INBOUND_SECRET, raw=None):
        if raw is not None:
            return self.client.post(inbound_url(secret), raw, content_type='application/json')
        return self.client.post(inbound_url(secret), {'items': list(items)}, format='json')

    def test_vocabulary_is_fixed(self):
        for source, outcome in (('nope', 'created'), ('contact', 'a@b.c'), ('contact', 'x' * 17)):
            with self.assertRaises(ValueError):
                signals.record(source, outcome)
        self.assertTrue(all(len(code) <= 16 for code in signals.SOURCES + signals.OUTCOMES))

    def test_every_contact_outcome_is_counted_once_with_a_duration(self):
        self.assertEqual(self.post().status_code, 201)
        key = str(uuid.uuid4())
        self.post(idempotency_key=key)
        self.assertEqual(self.post(idempotency_key=key).status_code, 200)
        self.assertEqual(self.post(email='not-an-email').status_code, 400)
        self.assertEqual(self.post(website='bot').status_code, 400)
        with override_settings(SUPPORT_CONTACT_PER_IP_PER_HOUR=0):
            self.assertEqual(self.post(ip='198.51.100.9').status_code, 429)
        with mock.patch('metrics.admission.connection') as broken:
            broken.cursor.side_effect = OperationalError('down')
            self.assertEqual(self.post().status_code, 503)
        big = self.client.post(TICKETS_URL, b'{"message": "' + b'x' * 70000 + b'"}', content_type='application/json',
                               HTTP_X_CSRFTOKEN=self.csrf(), REMOTE_ADDR=IP)
        self.assertEqual(big.status_code, 413)
        counts = signal_counts()
        self.assertEqual({key_: value for key_, value in counts.items() if key_[0] == 'contact'}, {
            ('contact', 'created'): 2, ('contact', 'replayed'): 1, ('contact', 'invalid'): 1,
            ('contact', 'rejected'): 1, ('contact', 'rate_limited'): 1, ('contact', 'unavailable'): 1,
            ('contact', 'too_large'): 1})
        created = SupportSignal.objects.get(source='contact', outcome='created')
        self.assertGreaterEqual(created.duration_ms_total, created.duration_ms_max)

    def test_inbound_outcomes(self):
        ticket = self.make_ticket_row()
        self.assertEqual(self.deliver(self.inbound_item(ticket), secret='x' * 40).status_code, 404)
        item = self.inbound_item(ticket)
        self.assertEqual(self.deliver(item, self.inbound_item(ticket, Recipients=['nobody@example.org'])).status_code, 200)
        self.assertEqual(self.deliver(item).status_code, 200)
        self.assertEqual(self.deliver(raw=b'garbage').status_code, 400)
        self.assertEqual(self.deliver(raw=b'x' * (2 * 1024 * 1024 + 1)).status_code, 413)
        with mock.patch('support.inbound.store_item', side_effect=OperationalError('down')):
            self.assertEqual(self.deliver(self.inbound_item(ticket)).status_code, 503)
        self.assertEqual(signal_counts(), {
            ('inbound', 'not_found'): 1, ('inbound', 'accepted'): 2, ('inbound', 'invalid'): 1,
            ('inbound', 'too_large'): 1, ('inbound', 'unavailable'): 1, ('inbound_item', 'stored'): 1,
            ('inbound_item', 'dropped'): 1, ('inbound_item', 'duplicate'): 1})

    def make_ticket_row(self, **changes):
        fields = {'topic': 'something_else', 'email': EMAIL, 'locale': 'en', 'idempotency_key': uuid.uuid4()}
        fields.update(changes)
        ticket = Ticket.objects.create(**fields)
        TicketMessage.objects.create(ticket=ticket, kind='visitor', body=MESSAGE)
        return ticket

    def test_outbox_outcomes_carry_the_smtp_duration(self):
        self.make_row()
        self.assertEqual(outbox.process()['sent'], 1)
        self.make_row()
        with mock.patch.object(mail.EmailMessage, 'send', side_effect=SMTPException):
            self.assertEqual(outbox.process()['retry'], 1)
        self.make_row(created_at=timezone.now() - timedelta(hours=23, minutes=59, seconds=59))
        claimed = outbox.claim()
        Outbox.objects.filter(pk=claimed.pk).update(created_at=timezone.now() - timedelta(hours=25))
        claimed.created_at = timezone.now() - timedelta(hours=25)
        with mock.patch.object(mail.EmailMessage, 'send', side_effect=SMTPException):
            self.assertEqual(outbox.send_claimed(claimed), outbox.FAILED)
        self.make_row()
        held = outbox.claim()
        Outbox.objects.filter(pk=held.pk).update(claim_token='other')
        self.assertEqual(outbox.send_claimed(held), outbox.SKIPPED)
        counts = signal_counts()
        for outcome in ('sent', 'retry', 'failed', 'skipped'):
            self.assertEqual(counts[('outbox', outcome)], 1, outcome)

    def test_admin_reply_and_deletion_outcomes(self):
        from django.contrib.auth import get_user_model
        from django.core.cache import cache
        from django.urls import reverse
        from support import deletion
        cache.clear()
        owner = get_user_model().objects.create_superuser('owner', 'o@example.com', 'pw')
        ticket = self.make_ticket_row()
        http = self.client_class()
        http.force_login(owner)
        url = reverse('admin:support_ticket_change', args=[ticket.pk])
        response = http.post(url, {'state': 'open', 'reply': 'We can help.', 'messages-TOTAL_FORMS': '0',
                                   'messages-INITIAL_FORMS': '0', 'messages-MIN_NUM_FORMS': '0',
                                   'messages-MAX_NUM_FORMS': '1000'}, secure=True)
        self.assertEqual(response.status_code, 302)
        token = 'tok-' + uuid.uuid4().hex
        Ticket.objects.filter(pk=ticket.pk).update(
            deletion_request='link_sent', deletion_requested_at=timezone.now(),
            deletion_token_hash=deletion.sha256_hex(token), deletion_link_expires_at=timezone.now() + timedelta(days=7))

        def confirm(value):
            return self.client.post(DELETION_CONFIRM_URL, {'token': value}, format='json', REMOTE_ADDR=IP,
                                    HTTP_X_CSRFTOKEN=self.csrf())

        self.assertEqual(confirm('nope').status_code, 404)
        with mock.patch('support.deletion.confirm_link', side_effect=OperationalError('down')):
            self.assertEqual(confirm(token).status_code, 503)
        self.assertEqual(confirm(token).status_code, 200)
        counts = signal_counts()
        self.assertEqual(counts[('admin_reply', 'queued')], 1)
        self.assertEqual([counts[('deletion', outcome)] for outcome in ('invalid', 'unavailable', 'deleted')], [1, 1, 1])

    def test_signals_and_metrics_hold_no_content(self):
        secret_token = 'f' * 32
        ticket = self.make_ticket_row(number=987654321, reply_token=secret_token)
        self.post(email='someone.else@example.org')
        self.deliver(self.inbound_item(ticket, MessageId='<unique-message-id-77@mail.example.org>'))
        self.deliver(self.inbound_item(ticket), secret='wrong-secret-value')
        out = StringIO()
        call_command('support_metrics', stdout=out)
        dump = out.getvalue() + json.dumps(list(SupportSignal.objects.values()), default=str)
        for text in (EMAIL, 'someone.else', MESSAGE, 'zebra-quartz', CASE_LINK, str(ticket.number), secret_token,
                     INBOUND_SECRET, 'wrong-secret-value', 'unique-message-id-77', IP):
            self.assertNotIn(text, dump)
        with self.assertNoLogs('mawareeth.support', 'INFO'):
            self.deliver(self.inbound_item(ticket), secret='wrong-secret-value')

    def test_a_signal_error_never_changes_the_answer_and_is_logged_by_class(self):
        with mock.patch('support.signals.connection') as broken, self.assertLogs('mawareeth.support', 'WARNING') as logs:
            broken.cursor.side_effect = OperationalError('relation secret_table does not exist')
            response = self.post()
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()['ticket']['number'], Ticket.objects.get().number)
        text = '\n'.join(logs.output)
        self.assertIn('support signal outcome=unrecorded error=OperationalError', text)
        self.assertNotIn('secret_table', text)
        self.assertEqual(SupportSignal.objects.count(), 0)

    def test_a_locked_signal_row_gives_up_after_the_lock_timeout(self):
        pinned = timezone.now()
        signals.record('contact', 'created', now=pinned)
        row = SupportSignal.objects.get()
        locked, release = threading.Event(), threading.Event()

        def hold():
            from django.db import transaction
            try:
                with transaction.atomic():
                    SupportSignal.objects.select_for_update().get(pk=row.pk)
                    locked.set()
                    release.wait(10)
            finally:
                connection.close()

        thread = threading.Thread(target=hold)
        thread.start()
        try:
            self.assertTrue(locked.wait(10))
            started = time.monotonic()
            with self.assertLogs('mawareeth.support', 'WARNING'):
                signals.record('contact', 'created', now=pinned)
            self.assertLess(time.monotonic() - started, 5)
        finally:
            release.set()
            thread.join()
        self.assertEqual(SupportSignal.objects.get().count, 1)

    def test_record_restores_the_callers_lock_timeout_inside_an_outer_transaction(self):
        from django.db import transaction

        def show():
            with connection.cursor() as cursor:
                cursor.execute('SHOW lock_timeout')
                return cursor.fetchone()[0]

        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute("SET LOCAL lock_timeout = '7s'")
            signals.record('contact', 'created')
            self.assertEqual(show(), '7s')
        self.assertEqual(SupportSignal.objects.get().count, 1)

    def test_an_exception_in_the_contact_submission_is_counted_as_unavailable_and_re_raised(self):
        self.client.raise_request_exception = False
        with mock.patch('support.views.TicketCreateView._submit', side_effect=OperationalError('down')):
            response = self.post()
        self.assertEqual(response.status_code, 500)
        self.assertEqual(signal_counts(), {('contact', 'unavailable'): 1})

    def metrics(self):
        out = StringIO()
        call_command('support_metrics', stdout=out)
        return out.getvalue().splitlines()

    def test_metrics_with_no_signals_and_an_empty_outbox(self):
        lines = self.metrics()
        self.assertIn('mawareeth_support_outbox_pending 0', lines)
        self.assertIn('mawareeth_support_outbox_oldest_pending_age_seconds 0', lines)
        self.assertIn('# TYPE mawareeth_support_events_last_hour gauge', lines)
        self.assertEqual([line for line in lines if line.startswith('mawareeth_') and '{' in line], [])

    def test_metrics_series_backlog_and_the_one_hour_window(self):
        signals.record('contact', 'created', 0.25)
        signals.record('contact', 'rate_limited', 0.75)
        signals.record('inbound', 'not_found')
        signals.record('inbound', 'not_found')
        signals.record('contact', 'created', 5, now=timezone.now() - timedelta(minutes=90))
        self.make_row(created_at=timezone.now() - timedelta(hours=3))
        self.make_row(status='sending', claimed_until=timezone.now())
        self.make_row(status='sent', sent_at=timezone.now())
        lines = self.metrics()
        self.assertIn('mawareeth_support_outbox_pending 2', lines)
        age = [line for line in lines if line.startswith('mawareeth_support_outbox_oldest_pending_age_seconds ')][0]
        self.assertTrue(10800 <= int(age.split()[1]) < 10900, age)
        self.assertIn('mawareeth_support_events_last_hour{source="contact",outcome="created"} 1', lines)
        self.assertIn('mawareeth_support_events_last_hour{source="inbound",outcome="not_found"} 2', lines)
        self.assertIn('mawareeth_support_duration_seconds_last_hour_sum{source="contact"} 1.000', lines)
        self.assertIn('mawareeth_support_duration_seconds_last_hour_count{source="contact"} 2', lines)
        self.assertIn('mawareeth_support_duration_seconds_last_hour_max{source="contact"} 0.750', lines)
        self.assertFalse([line for line in lines if 'source="inbound"' in line and 'duration' in line])

    def test_metrics_command_fails_cleanly_when_the_database_is_unreachable(self):
        with mock.patch('support.signals.snapshot', side_effect=OperationalError('password=hunter2')):
            with self.assertRaises(CommandError) as raised:
                call_command('support_metrics', stdout=StringIO())
        self.assertEqual(str(raised.exception), 'database unreachable: OperationalError')

    def test_purge_deletes_signals_older_than_two_days(self):
        signals.record('contact', 'created')
        signals.record('contact', 'created', now=timezone.now() - timedelta(days=3))
        out = StringIO()
        call_command('purge_support_data', stdout=out)
        self.assertTrue(out.getvalue().strip().endswith('signals=1'), out.getvalue())
        self.assertEqual(SupportSignal.objects.count(), 1)


@override_settings(SUPPORT_CONTACT_MIN_SECONDS=0, SUPPORT_INBOUND_SECRETS=(INBOUND_SECRET,))
class SupportAcceptanceTests(SupportCase):
    """Story 13.6: delivery, failure and recovery behaviours checked together."""

    def pending_rows(self, count):
        rows = []
        for _ in range(count):
            ticket = Ticket.objects.create(topic='x', email=EMAIL, locale='en', idempotency_key=uuid.uuid4())
            message = TicketMessage.objects.create(ticket=ticket, kind='acknowledgement', body='Body')
            rows.append(Outbox.objects.create(
                ticket_message=message, to=EMAIL, reply_to='t-x@reply.localhost', subject='S', body='Body',
                message_id=f'<{uuid.uuid4().hex}@reply.localhost>',
                next_attempt_at=timezone.now() - timedelta(seconds=5)))
        return rows

    def test_concurrent_runners_and_a_contact_commit_send_each_row_exactly_once(self):
        rows = self.pending_rows(6)
        start = threading.Barrier(3)
        errors = []

        def run():
            try:
                start.wait(10)
                outbox.process()
            except Exception as error:  # surfaced below
                errors.append(error)
            finally:
                connection.close()

        threads = [threading.Thread(target=run) for _ in range(2)]
        for thread in threads:
            thread.start()
        start.wait(10)
        response = self.post()
        for thread in threads:
            thread.join(30)
        self.assertEqual(errors, [])
        self.assertEqual(response.status_code, 201)
        # A runner may or may not have picked up the Contact's staff notice by now: count visitor mail only.
        ids = [m.extra_headers['Message-ID'] for m in mail.outbox if m.to == [EMAIL]]
        self.assertEqual(len(ids), 7)
        self.assertEqual(len(set(ids)), 7)
        visitor_rows = Outbox.objects.exclude(ticket_message__kind='staff_notice')
        self.assertEqual(visitor_rows.filter(status='sent', attempts=1).count(), 7)
        self.assertEqual({row.message_id for row in rows} | {r.message_id for r in visitor_rows.exclude(pk__in=[r.pk for r in rows])},
                         set(ids))
        all_ids = [m.extra_headers['Message-ID'] for m in mail.outbox]
        self.assertEqual(len(all_ids), len(set(all_ids)))

    def test_an_admission_store_failure_is_a_503_and_creates_nothing(self):
        with mock.patch('metrics.admission.connection') as broken:
            broken.cursor.side_effect = OperationalError('down')
            response = self.post()
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response['Retry-After'], '30')
        self.assertNothingCreated()
        self.assertEqual(mail.outbox, [])

    def test_the_smtp_timeout_is_ten_seconds_on_the_real_backend(self):
        self.assertEqual(settings.EMAIL_TIMEOUT, 10)
        from django.core.mail import get_connection
        with override_settings(EMAIL_BACKEND='django.core.mail.backends.smtp.EmailBackend'):
            self.assertEqual(get_connection().timeout, 10)

    def test_smtp_down_then_up_retries_one_message_id_and_first_reply_is_set_once_by_the_reply(self):
        from django.db import transaction
        from support.replies import queue_reply
        self.assertEqual(self.post().status_code, 201)
        self.assertEqual(outbox.process()['sent'], 1)  # the staff notice, sent by the timer
        ticket = Ticket.objects.get()
        self.assertIsNone(ticket.first_reply_at)
        with mock.patch.object(mail.EmailMessage, 'send', side_effect=SMTPException):
            with transaction.atomic():
                row = queue_reply(ticket, 'We can help.')
        row = Outbox.objects.get(pk=row.pk)
        self.assertEqual((row.status, row.attempts), ('pending', 1))
        self.assertIsNone(Ticket.objects.get(pk=ticket.pk).first_reply_at)
        Outbox.objects.filter(pk=row.pk).update(next_attempt_at=timezone.now() - timedelta(seconds=1))
        before = len(mail.outbox)
        self.assertEqual(outbox.process()['sent'], 1)
        self.assertEqual(len(mail.outbox), before + 1)
        self.assertEqual(mail.outbox[-1].extra_headers['Message-ID'], row.message_id)
        first = Ticket.objects.get(pk=ticket.pk).first_reply_at
        self.assertIsNotNone(first)
        self.assertEqual(outbox.process()['sent'], 0)
        self.assertEqual(Ticket.objects.get(pk=ticket.pk).first_reply_at, first)
        self.assertEqual(len(mail.outbox), before + 1)

    def test_a_duplicate_inbound_delivery_after_replay_stores_nothing_new(self):
        from support import deletion
        ticket = Ticket.objects.create(topic='x', email=EMAIL, locale='en', idempotency_key=uuid.uuid4())
        item = {'MessageId': '<dup-1@mail.example.org>', 'Recipients': [f't-{ticket.reply_token}@{settings.SUPPORT_REPLY_DOMAIN}'],
                'ExtractedMarkdownMessage': 'Hello again.'}
        post = lambda: self.client.post(inbound_url(), {'items': [item]}, format='json')  # noqa: E731
        self.assertEqual(post().status_code, 200)
        deletion.replay([f'{"a" * 64}\t5\trequest\t2026-01-02T03:04:05Z'])
        self.assertEqual(post().status_code, 200)
        self.assertEqual(TicketMessage.objects.filter(kind='visitor_email').count(), 1)
        self.assertEqual(signal_counts()[('inbound_item', 'duplicate')], 1)

    def test_replay_moves_the_ticket_number_sequence_past_the_ledger(self):
        from support import deletion
        self.addCleanup(restart_ticket_numbers)
        with connection.cursor() as cursor:
            cursor.execute("SELECT setval(pg_get_serial_sequence('support_ticket', 'number'), 3, false)")
        TicketDeletion.objects.create(token_hash='c' * 64, number=5000, reason='request', deleted_at=timezone.now())
        deletion.replay([f'{"d" * 64}\t7000\tretention\t2026-01-02T03:04:05Z'])
        fresh = Ticket.objects.create(topic='x', email=EMAIL, locale='en', idempotency_key=uuid.uuid4())
        self.assertGreater(fresh.number, 7000)

    def test_replay_never_lowers_a_sequence_already_past_every_row(self):
        from support import deletion
        self.addCleanup(restart_ticket_numbers)
        with connection.cursor() as cursor:
            cursor.execute("SELECT setval(pg_get_serial_sequence('support_ticket', 'number'), 9000)")
        Ticket.objects.create(number=7000, topic='x', email=EMAIL, locale='en', idempotency_key=uuid.uuid4())
        TicketDeletion.objects.create(token_hash='b' * 64, number=6000, reason='request', deleted_at=timezone.now())
        deletion.replay([])
        fresh = Ticket.objects.create(topic='x', email=EMAIL, locale='en', idempotency_key=uuid.uuid4())
        self.assertGreater(fresh.number, 9000)

    def test_replay_with_no_ledger_never_moves_the_sequence_backwards(self):
        from support import deletion
        first = Ticket.objects.create(topic='x', email=EMAIL, locale='en', idempotency_key=uuid.uuid4())
        deletion.replay([])
        second = Ticket.objects.create(topic='x', email=EMAIL, locale='en', idempotency_key=uuid.uuid4())
        self.assertGreater(second.number, first.number)


class RestoreCheckSupportTests(DeletionBase):
    def run_check(self):
        out = StringIO()
        try:
            call_command('restore_check', stdout=out)
            code = 0
        except SystemExit as stop:
            code = stop.code
        return code, out.getvalue()

    def test_support_line_after_a_clean_restore(self):
        ticket = self.make_ticket()
        self.add_pending(ticket)
        self.make_ticket(state='open')
        Outbox.objects.filter(status='pending').update(status='failed')
        self.add_pending(ticket)
        code, text = self.run_check()
        self.assertEqual(code, 0, text)
        self.assertIn('support tickets=2 pending=1 failed=1 ledger=0 unreplayed=0 sequence_ok=1', text)
        self.assertIn('failures=0', text)

    def test_a_restored_ticket_whose_deletion_was_not_replayed_fails(self):
        from support import deletion
        ticket = self.make_ticket()
        TicketDeletion.objects.create(token_hash=deletion.sha256_hex(ticket.reply_token), number=ticket.number,
                                      reason='request', deleted_at=timezone.now())
        code, text = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn('unreplayed=1', text)
        self.assertIn('failures=1', text)

    def test_a_sequence_behind_the_ledger_fails_until_replay(self):
        from support import deletion
        self.addCleanup(restart_ticket_numbers)
        self.make_ticket()
        TicketDeletion.objects.create(token_hash='e' * 64, number=10 ** 9, reason='retention', deleted_at=timezone.now())
        code, text = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn('sequence_ok=0', text)
        deletion.replay([])
        code, text = self.run_check()
        self.assertEqual(code, 0, text)
        self.assertIn('ledger=1 unreplayed=0 sequence_ok=1', text)
