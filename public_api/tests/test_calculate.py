"""Every row of the endpoint's input and outcome matrix, the bounds, and what it keeps to itself."""
import io
import json
import logging
import re
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from django.conf import settings
from django.test import Client

import i18n
from engine.contracts.codes import RELATIONSHIPS
from engine.facts import ANSWER_REFUSALS
from presentation.money import PresentationError
from presets import registry
from public_api import calculate as calculate_module, codes
from public_api.request import RequestError
from public_api.refusal_texts import TEXTS
from public_api.tests.base import COMPARE, HANBALI, URL, PublicApiTestCase, body, heirs
from public_api.views import MAX_BODY_BYTES, _read

NAME = 'Qadir Hiddenname'
AMOUNT = '987654.32'


def egypt(version=None):
    basis = {'kind': 'country', 'preset_id': 'eg'}
    return basis if version is None else {**basis, 'preset_version': version}


def links(*pairs):
    return [{'kind': 'parent_of', 'from': start, 'to': end} for start, end in pairs]


class AnswerTests(PublicApiTestCase):
    def test_a_school_answer_has_one_entry_per_heir(self):
        shown = self.answer(body(heirs('wife', 'son', 'daughter'), amount='2400', currency='SAR'))
        self.assertEqual((shown['status'], shown['basis']['school'], len(shown['heirs'])), ('calculated', 'hanbali', 3))
        self.assertEqual([h['share']['fraction'] for h in shown['heirs']],
                         [{'numerator': 1, 'denominator': 8}, {'numerator': 7, 'denominator': 12},
                          {'numerator': 7, 'denominator': 24}])
        self.assertEqual(shown['heirs'][0]['amount']['amount_minor'], 30000)
        self.assertEqual(shown['heirs'][0]['relationship']['code'], 'wife')
        self.assertTrue(shown['proof'][0]['steps'])
        self.assertEqual(shown['disclaimer'], i18n.term('notice.disclaimer', 'en'))

    def test_compare_states_the_agreement(self):
        shown = self.answer(body(heirs('son', 'daughter'), basis=COMPARE))
        self.assertEqual((shown['status'], shown['comparison_outcome'], shown['school_line']['code']),
                         ('calculated', 'agreement', 'same_in_all_schools'))

    def test_compare_shows_each_school_when_they_differ(self):
        shown = self.answer(body(heirs('grandfather', 'brother'), basis=COMPARE))
        self.assertEqual(shown['status'], 'schools_differ')
        self.assertNotIn('heirs', shown)
        self.assertEqual([s['school'] for s in shown['schools']], ['hanafi', 'maliki', 'shafii', 'hanbali'])
        first = shown['schools'][0]['shares'][0]
        self.assertEqual((first['person'], first['relationship']['code'], first['share']['fraction']),
                         ('h0', 'grandfather', {'numerator': 1, 'denominator': 1}))

    def test_refusals_carry_a_reason_and_no_shares(self):
        malikiyya = heirs('husband', 'mother', 'grandfather', 'maternal_brother', 'maternal_brother',
                          'paternal_brother')
        cases = [
            ('school_not_supported', body(heirs('son'), basis={'kind': 'school', 'school': 'jafari'})),
            ('malikiyya_disputed', body(malikiyya, basis={'kind': 'school', 'school': 'maliki'}, gender='female')),
            ('invalid_family', body(heirs('father', 'father'))),
            ('invalid_family', body(heirs('husband'))),
            ('preset_unavailable', body(heirs('son'), basis=egypt('1900-01-01'))),
            ('preset_unavailable', body(heirs('son'), basis={'kind': 'country', 'preset_id': 'qq'})),
        ]
        for reason, request in cases:
            with self.subTest(reason=reason, request=request['basis']):
                shown = self.answer(request)
                self.assertEqual((shown['status'], shown['reason']), ('refused', reason))
                self.assertTrue(shown['text'])
                self.assertTrue(shown['disclaimer'])
                self.assertNotIn('heirs', shown)
                self.assertNotIn('numerator', json.dumps(shown))

    def test_an_uncited_rule_is_a_refusal(self):
        with patch('public_api.calculate.present', side_effect=PresentationError('citation_missing', 'key')):
            shown = self.answer(body(heirs('son'), basis=egypt()))
        self.assertEqual((shown['status'], shown['reason'], shown['basis']['preset_id']),
                         ('refused', 'citation_missing', 'eg'))

    def test_an_omitted_preset_version_is_the_current_one_and_is_named(self):
        current = next(item for item in registry.choices() if item.id == 'eg')
        shown = self.answer(body(heirs('son'), basis=egypt()))
        self.assertEqual(shown['basis']['preset_version'], current.version)
        self.assertIn('beta', shown['basis'])

    def test_missing_country_facts_are_listed(self):
        first = self.answer(body(heirs('son'), basis=egypt()))
        self.assertEqual((first['status'], first['reason']), ('refused', 'facts_required'))
        self.assertTrue(first['questions'])
        answers = [{'question': q['question'], 'person': q['person'], 'value': q['options'][0]
                    if q['question'] in ('sect', 'religion') else False} for q in first['questions']]
        self.assertEqual(self.answer(body(heirs('son'), basis=egypt(), answers=answers))['status'], 'calculated')

    def test_public_uncle_codes(self):
        shown = self.answer(body(heirs('full_paternal_uncle', 'son_of_full_paternal_uncle', 'paternal_uncle')))
        self.assertEqual([h['relationship']['code'] for h in shown['heirs']],
                         ['full_paternal_uncle', 'son_of_full_paternal_uncle', 'paternal_uncle'])
        self.assertEqual(len(codes.PUBLIC_RELATIONSHIPS), len(set(codes.PUBLIC_RELATIONSHIPS)))
        for engine, public in zip(RELATIONSHIPS, codes.PUBLIC_RELATIONSHIPS):
            self.assertEqual((codes.engine_code(public), codes.public_code(engine)), (engine, public))

    def test_names_label_their_own_response_and_ids_are_made_up_when_left_out(self):
        rows = [{'relationship': 'son', 'name': NAME}, {'id': 'p1', 'relationship': 'daughter'}]
        shown = self.answer(body(rows))
        self.assertEqual([(h['person'], h['name'] and h['name']['text']) for h in shown['heirs']],
                         [('p2', NAME), ('p1', None)])

    def test_later_deaths_link_the_same_person_by_id(self):
        shown = self.answer(body(
            [{'id': 'w', 'relationship': 'wife'}, {'id': 's1', 'relationship': 'son'},
             {'id': 's2', 'relationship': 'son'}],
            deaths=[{'person': 's1', 'heirs': [{'id': 'w', 'relationship': 'mother'},
                                               {'id': 's2', 'relationship': 'brother'}]}]))
        self.assertEqual({h['person']: h['share']['text'] for h in shown['heirs']}, {'w': '13/48', 's2': '35/48'})


class InputErrorTests(PublicApiTestCase):
    def test_unknown_and_ambiguous_codes_list_candidates(self):
        for term, error, candidate in (('cousin', 'ambiguous_relationship', 'son_of_paternal_uncle'),
                                       ('uncle', 'ambiguous_relationship', 'full_paternal_uncle'),
                                       ('son_of_uncle', 'ambiguous_relationship', 'son_of_full_paternal_uncle'),
                                       ('doughter', 'unknown_relationship', 'daughter'),
                                       ('zzz', 'unknown_relationship', 'son')):
            with self.subTest(term=term):
                shown = self.refused(body(heirs(term)), error)
                self.assertIn(candidate, shown['candidates'])

    def test_malformed_requests_have_specific_codes(self):
        son = heirs('son')
        wife_and_son = heirs('wife', 'son')
        cases = [
            ('malformed_json', '{'),
            ('malformed_json', '{"family": NaN}'),
            ('malformed_json', b'\xff'),
            ('malformed_json', '[' * 30000 + ']' * 30000),
            ('duplicate_key', '{"basis": 1, "basis": 2}'),
            ('invalid_request', []),
            ('invalid_request', {'family': {'deceased': {'gender': 'male'}, 'heirs': son}}),
            ('unknown_key', {**body(son), 'extra': 1}),
            ('unknown_key', body([{'relationship': 'son', 'age': 3}])),
            ('unknown_key', body(son, gift=[])),
            ('invalid_request', body(son, gender='other')),
            ('invalid_basis', body(son, basis={'kind': 'school', 'school': 'none'})),
            ('invalid_basis', body(son, basis={'kind': 'compare', 'school': 'hanafi'})),
            ('unsupported_locale', body(son, locale='nl')),
            ('invalid_amount', body(son, amount='-1')),
            ('invalid_amount', body(son, amount='')),
            ('invalid_amount', body(son, amount=5)),
            ('invalid_amount', body(son, amount='1.001', currency='SAR')),
            ('invalid_amount', body(son, amount='999999999999999', currency='SAR')),
            ('unsupported_currency', body(son, currency='XXX')),
            ('no_heirs', body([])),
            ('no_heirs', body(son, deaths=[{'person': 'h0', 'heirs': []}])),
            ('invalid_id', body([{'id': 'root', 'relationship': 'son'}])),
            ('duplicate_id', body([{'id': 'a', 'relationship': 'son'}, {'id': 'a', 'relationship': 'son'}])),
            ('invalid_name', body([{'relationship': 'son', 'name': 'a\nb'}])),
            ('unknown_person', body(son, deaths=[{'person': 'nobody', 'heirs': heirs('son', prefix='x')}])),
            ('person_not_alive', body(son, deaths=[{'person': 'h0', 'heirs': [{'id': 'h0', 'relationship': 'son'}]}])),
            ('gender_mismatch', body(wife_and_son, deaths=[
                {'person': 'h1', 'heirs': [{'id': 'h0', 'relationship': 'brother'}]}])),
            ('unknown_person', body(son, links=links(('root', 'nobody')))),
            ('invalid_link', body(son, links=links(('h0', 'root')))),
            ('invalid_link', body(wife_and_son, links=links(('h0', 'h1')))),
            ('invalid_link', body(son, links=[{'kind': 'sibling_of', 'from': 'root', 'to': 'h0'}])),
            ('invalid_link', body(son, links=links(('root', 'h0'), ('root', 'h0')))),
            ('invalid_answer', body(son, answers=[{'question': 'age', 'value': True}])),
            ('invalid_answer', body(son, answers=[{'question': 'pregnancy', 'person': 'h0', 'value': False}])),
            ('invalid_answer', body(son, answers=[{'question': 'child_spouse_alive', 'person': 'h0', 'value': False}])),
            ('invalid_answer', body(son, answers=[{'question': 'pregnancy', 'value': 'no'}])),
            ('unknown_person', body(son, answers=[{'question': 'pregnancy', 'person': 'x', 'value': False}])),
            ('duplicate_answer', body(son, answers=[{'question': 'pregnancy', 'value': False}] * 2)),
            ('unknown_person', body(son, gifts=[{'person': 'x', 'amount': '1'}])),
            ('invalid_amount', body(son, gifts=[{'person': 'h0', 'amount': 'x'}])),
            ('invalid_offset', body(son, gifts=[{'person': 'h0', 'amount': '1'}] * 2)),
        ]
        with patch('public_api.calculate.evaluate_outcome') as engine_call:
            for error, request in cases:
                with self.subTest(error=error, request=str(request)[:200]):
                    self.refused(request, error)
        engine_call.assert_not_called()


class BoundTests(PublicApiTestCase):
    def family(self, sons):
        rows = heirs('wife', *['son'] * sons)
        deaths = [{'person': 'h1', 'heirs': [{'id': 'h0', 'relationship': 'mother'},
                                             {'id': 'h2', 'relationship': 'brother'}]},
                  {'person': 'h2', 'heirs': [{'id': 'h0', 'relationship': 'mother'}]}]
        return body(rows, deaths=deaths)

    def test_fifty_heirs_and_two_later_deaths_succeed(self):
        self.assertEqual(self.answer(self.family(46))['status'], 'calculated')

    def test_over_the_bounds_calls_no_engine(self):
        three = self.family(3)
        three['family']['deaths'].append({'person': 'h3', 'heirs': heirs('son', prefix='z')})
        chain = [{'relationship': 'son', 'id': f'c{i}'} for i in range(7)]
        deep = body(chain, links=links(('root', 'c0'), *[(f'c{i}', f'c{i + 1}') for i in range(6)]))
        cycle = body(heirs('son', 'son'), links=links(('h0', 'h1'), ('h1', 'h0')))
        with patch('public_api.calculate.family_from_session') as build:
            self.refused(self.family(47), 'too_many_heirs')
            self.refused(body(heirs('son'), died_before=heirs(*['son'] * 51, prefix='d')), 'too_many_heirs')
            self.refused(three, 'too_many_deaths')
            self.refused(deep, 'graph_too_deep')
            self.refused(cycle, 'graph_cycle')
        build.assert_not_called()

    def test_a_large_body_is_not_parsed(self):
        text = json.dumps(body(heirs('son')))
        self.assertEqual(self.post(text + ' ' * (MAX_BODY_BYTES - len(text))).status_code, 200)
        with patch('public_api.views.json.loads') as loads:
            response = self.post(text + ' ' * (MAX_BODY_BYTES - len(text) + 1))
        self.assertEqual((response.status_code, response.json()['error']), (413, 'too_large'))
        loads.assert_not_called()

    def test_a_passed_budget_or_a_failure_gives_no_partial_result(self):
        for target, value in (('public_api.calculate.BUDGET_SECONDS', -1),
                              ('public_api.calculate.present', None)):
            with self.subTest(target=target), patch(target, value), self.assertLogs('mawareeth.public_api'):
                shown = self.refused(body(heirs('son')), 'unavailable', 503)
                self.assertEqual(set(shown), {'error', 'detail'})

    def test_the_budget_is_ten_seconds(self):
        self.assertEqual(calculate_module.BUDGET_SECONDS, 10)


class Records(logging.Handler):
    def __init__(self):
        super().__init__(logging.DEBUG)
        self.lines = []

    def emit(self, record):
        self.lines.append(self.format(record))


class PrivacyTests(PublicApiTestCase):
    def capture(self):
        handler = Records()
        for name in ('', 'django.request', 'django.security'):
            logger = logging.getLogger(name)
            logger.addHandler(handler)
            self.addCleanup(logger.removeHandler, handler)
        return handler

    def test_logs_hold_no_name_relationship_or_amount(self):
        handler = self.capture()
        rows = [{'id': 'secretid', 'relationship': 'daughter', 'name': NAME}]
        request = body(rows, amount=AMOUNT, currency='SAR')
        self.answer(request)
        self.answer({**request, 'basis': {'kind': 'school', 'school': 'jafari'}})
        self.refused({**request, NAME: 1}, 'unknown_key')
        self.refused(body([{'relationship': 'maternal_cousin', 'name': NAME}]), 'unknown_relationship')
        with patch('public_api.calculate.evaluate_outcome',
                   side_effect=RuntimeError(f'{NAME} daughter {AMOUNT}')):
            self.refused(request, 'unavailable', 503)
        logged = '\n'.join(handler.lines)
        for secret in (NAME, 'Hiddenname', 'daughter', 'cousin', 'secretid', '987654', '98765432'):
            self.assertNotIn(secret, logged)
        outcomes = re.findall(r'public_api endpoint=calculate outcome=(\w+) status=(\d+) latency_ms=\d+ heirs=(\w+)', logged)
        self.assertEqual(outcomes, [('calculated', '200', '1'), ('refused', '200', '1'),
                                    ('unknown_key', '400', 'None'), ('unknown_relationship', '400', 'None'),
                                    ('unavailable', '503', '1')])
        self.assertIn('type=RuntimeError', logged)

    def test_a_session_cookie_is_neither_read_nor_set(self):
        requests = [(200, body(heirs('son'))),
                    (200, body(heirs('son'), basis={'kind': 'school', 'school': 'jafari'})),
                    (400, body(heirs('cousin')))]
        for cookie in (None, '', 'short', 'a-session-of-somebody'):
            for status, data in requests:
                with self.subTest(cookie=cookie, status=status, basis=data['basis']):
                    client = Client(enforce_csrf_checks=True)
                    if cookie is not None:
                        client.cookies[settings.SESSION_COOKIE_NAME] = cookie
                    with patch('django.contrib.sessions.backends.db.SessionStore.load') as load:
                        response = client.post(URL, json.dumps(data), content_type='application/json', secure=True)
                    self.assertEqual(response.status_code, status, response.content)
                    self.assertFalse(response.cookies)
                    self.assertNotIn('Set-Cookie', response.headers)
                    self.assertNotIn('Cookie', response.headers.get('Vary', ''))
                    self.assertIn('no-store', response.headers['Cache-Control'])
                    self.assertFalse(response.wsgi_request.session.accessed)
                    load.assert_not_called()


class LocaleTests(PublicApiTestCase):
    def test_every_live_locale_answers_in_its_own_words(self):
        for locale in i18n.published_codes():
            with self.subTest(locale=locale):
                shown = self.answer(body(heirs('son'), locale=locale))
                self.assertEqual((shown['locale'], shown['disclaimer']),
                                 (locale, i18n.term('notice.disclaimer', locale)))
                self.assertEqual(self.post(body(heirs('son'), locale=locale))['Content-Language'], locale)
                self.assertEqual(shown['heirs'][0]['relationship']['translated']['text'],
                                 i18n.term('relationship.son', locale))
                refused = self.answer(body(heirs('son'), locale=locale, basis=egypt('1900-01-01')))
                self.assertEqual(refused['text'], TEXTS['preset_unavailable'][locale])

    def test_an_omitted_locale_is_english(self):
        self.assertEqual(self.answer(body(heirs('son')))['locale'], 'en')

    def test_the_preset_refusals_use_the_web_apps_words(self):
        folder = Path(settings.BASE_DIR) / 'web/src/i18n/locales'
        sources = {locale: (folder / f'{locale}.messages.ts').read_text(encoding='utf-8')
                   for locale in i18n.published_codes()}
        for reason, key in (('preset_unavailable', 'countryLawGone'), ('citation_missing', 'countryLawUncited')):
            self.assertEqual(set(TEXTS[reason]), set(i18n.published_codes()))
            web = {locale: re.search(rf'^\s+{key}: "(.*)",$', source, re.M).group(1)
                   for locale, source in sources.items()}
            self.assertEqual(web, TEXTS[reason])


class DrfErrorTests(PublicApiTestCase):
    def test_errors_raised_before_post_have_a_code_and_english_words(self):
        for status, error, response in (
                (405, 'method_not_allowed', self.client.get(URL, secure=True, HTTP_ACCEPT_LANGUAGE='ar')),
                (406, 'not_acceptable', self.client.post(URL, '{}', content_type='application/json', secure=True,
                                                         HTTP_ACCEPT='text/csv', HTTP_ACCEPT_LANGUAGE='ar')),
                (404, 'not_found', self.client.post(URL + '?format=xml', '{}', content_type='application/json',
                                                    secure=True, HTTP_ACCEPT_LANGUAGE='ar'))):
            with self.subTest(status=status):
                self.assertEqual((response.status_code, response.json()['error'], response['Content-Language']),
                                 (status, error, 'en'), response.content)
                self.assertTrue(response.json()['detail'].isascii())
                if status == 405:
                    self.assertIn('POST', response['Allow'])


class MoreInputTests(PublicApiTestCase):
    def test_an_unknown_key_that_cannot_be_encoded_is_still_reported(self):
        shown = self.refused('{"\\ud800": 1}', 'unknown_key')
        self.assertIn('\\ud800', shown['detail'])

    def test_a_second_parent_of_one_gender_and_a_marriage_sent_twice_are_bad_links(self):
        two_mothers = body(heirs('son_of_daughter'), died_before=heirs('daughter', 'daughter', prefix='d'),
                           links=links(('d0', 'h0'), ('d1', 'h0')))
        father_and_root = body(heirs('son', 'son_of_son'), links=links(('root', 'h0'), ('root', 'h1'), ('h0', 'h1')))
        married_twice = body(heirs('wife'), links=[{'kind': 'spouse_of', 'from': 'root', 'to': 'h0'},
                                                   {'kind': 'spouse_of', 'from': 'h0', 'to': 'root'}])
        for request in (two_mothers, father_and_root, married_twice):
            with self.subTest(links=request['family']['links']):
                self.refused(request, 'invalid_link')

    def test_six_parent_links_in_one_line_are_allowed(self):
        rows = [{'id': r, 'relationship': r} for r in
                ('grandfather', 'father', 'son', 'son_of_son', 'son_of_son_of_son')]
        line = links(('grandfather', 'father'), ('father', 'root'), ('root', 'son'), ('son', 'son_of_son'),
                     ('son_of_son', 'son_of_son_of_son'), ('son_of_son_of_son', 'x'))
        shown = self.answer(body(rows, links=line, deaths=[
            {'person': 'son_of_son_of_son', 'heirs': [{'id': 'x', 'relationship': 'son'}]}]))
        self.assertEqual(shown['status'], 'calculated')

    def test_a_repeated_persons_name_may_come_later_and_may_not_differ(self):
        def request(first, later):
            rows = [{'id': 'w', 'relationship': 'wife', **first}, {'id': 's', 'relationship': 'son'}]
            return body(rows, deaths=[{'person': 's', 'heirs': [{'id': 'w', 'relationship': 'mother', **later}]}])

        shown = self.answer(request({}, {'name': NAME}))
        self.assertEqual({h['person']: h['name'] for h in shown['heirs']}['w'], {'text': NAME, 'dir': 'auto'})
        self.refused(request({'name': 'Other'}, {'name': NAME}), 'conflicting_name')

    def test_the_body_is_bounded_when_its_length_is_absent_or_understated(self):
        for meta in ({}, {'CONTENT_LENGTH': '10'}):
            with self.subTest(meta=meta), self.assertRaises(RequestError) as raised:
                _read(SimpleNamespace(META=meta, read=io.BytesIO(b' ' * (MAX_BODY_BYTES + 100)).read))
            self.assertEqual((raised.exception.error, raised.exception.status), ('too_large', 413))


class SchoolShareTests(PublicApiTestCase):
    def test_every_share_is_shaped_as_a_calculated_heir(self):
        rows = [{'id': 'g', 'relationship': 'grandfather', 'name': 'G'},
                {'id': 'b', 'relationship': 'brother', 'name': NAME},
                {'id': 'u', 'relationship': 'full_paternal_uncle', 'name': 'U'}]
        heirs_shown = {h['person']: h for h in self.answer(body(rows, locale='fr'))['heirs']}
        shown = self.answer(body(rows, basis=COMPARE, locale='fr'))
        self.assertEqual(shown['status'], 'schools_differ')
        for school in shown['schools']:
            self.assertEqual({s['person'] for s in school['shares']}, set(heirs_shown))
            for share in school['shares']:
                with self.subTest(school=school['school'], person=share['person']):
                    heir = heirs_shown[share['person']]
                    self.assertEqual((share['name'], share['relationship']), (heir['name'], heir['relationship']))
        self.assertEqual(heirs_shown['u']['relationship']['code'], 'full_paternal_uncle')

    def test_a_school_share_marks_its_language_with_the_language_tag(self):
        rows = [{'id': 'g', 'relationship': 'grandfather', 'name': 'G'},
                {'id': 'b', 'relationship': 'brother', 'name': NAME}]
        shown = self.answer(body(rows, basis=COMPARE, locale='zh'))
        self.assertEqual((shown['status'], shown['locale']), ('schools_differ', 'zh'))
        marks = {(s['relationship']['translated']['lang'], s['relationship']['original']['lang'])
                 for school in shown['schools'] for s in school['shares']}
        self.assertEqual(marks, {('zh-Hans', 'ar')})


class CountryInputTests(PublicApiTestCase):
    def family(self, **extra):
        """Wife, son, and the son and daughter of a son who died before the Deceased."""
        rows = heirs('wife', 'son', 'son_of_son', 'daughter_of_son')
        return dict(rows=rows, basis=egypt(), died_before=[{'id': 'k', 'relationship': 'son'}],
                    links=links(('k', 'h2'), ('k', 'h3')), **extra)

    def answers(self):
        questions = self.answer(body(**self.family()))['questions']
        return [{'question': q['question'], 'person': q['person'],
                 'value': q['options'][0] if q['question'] in ('sect', 'religion') else False} for q in questions]

    def test_missing_gifts_and_bequests_are_listed(self):
        answers = self.answers()
        shown = self.answer(body(**self.family(answers=answers)))
        self.assertEqual(shown['reason'], 'facts_required')
        self.assertIn({'kind': 'gift', 'person': 'h2', 'amount': None}, shown['offsets']['items'])
        self.assertFalse(shown['offsets']['estate_required'])
        given = {(o['kind'], o['person']): '0' for o in shown['offsets']['items']}
        given['gift', 'h2'] = '50'
        gifts, bequests = ([{'person': p, 'amount': a} for (k, p), a in given.items() if k == kind]
                           for kind in ('gift', 'bequest'))
        shown = self.answer(body(**self.family(answers=answers, gifts=gifts, bequests=bequests)))
        self.assertEqual((shown['reason'], shown['offsets']['estate_required']), ('facts_required', True))

    def test_a_dead_childs_descendants_who_already_inherited_take_no_bequest(self):
        """Algeria art. 172, sent by a public client: "yes" gives the branch nothing, "no" gives it the bequest."""
        family = dict(rows=heirs('wife', 'son', 'son_of_son'), basis={'kind': 'country', 'preset_id': 'dz'},
                      died_before=[{'id': 'k', 'relationship': 'son'}], links=links(('k', 'h2')))
        questions = self.answer(body(**family))['questions']
        self.assertIn(('child_already_inherited', 'k'), [(q['question'], q['person']) for q in questions])

        def shares(inherited):
            answers = [{'question': q['question'], 'person': q['person'],
                        'value': inherited and q['question'] == 'child_already_inherited'} for q in questions]
            given = {} if inherited else {'gifts': [{'person': 'h2', 'amount': '0'}],
                                          'bequests': [{'person': 'h2', 'amount': '0'}]}
            shown = self.answer(body(**family, answers=answers, **given))
            self.assertEqual(shown['status'], 'calculated', shown)
            return shown.get('bequest'), {h['person']: h['share']['text'] for h in shown['heirs']}

        bequest, heirs_shares = shares(False)
        self.assertEqual(bequest['share']['text'], '1/3')
        self.assertEqual((heirs_shares['h0'], heirs_shares['h1']), ('1/12', '7/12'))
        bequest, heirs_shares = shares(True)
        self.assertEqual((bequest['share']['text'], bequest['beneficiaries']), ('0/1', []))
        self.assertIn('already_inherited', [step['key'] for step in bequest['steps']])
        self.assertEqual((heirs_shares['h0'], heirs_shares['h1']), ('1/8', '7/8'))

    def test_a_disqualifying_answer_refuses(self):
        answers = self.answers()
        answer = next(a for a in answers if (a['question'], True) in ANSWER_REFUSALS)
        answer['value'] = True
        shown = self.answer(body(**self.family(answers=answers)))
        self.assertEqual((shown['status'], shown['reason']), ('refused', ANSWER_REFUSALS[answer['question'], True]))
        self.assertNotIn('questions', shown)

    def test_the_currency_is_the_named_one_else_the_countrys_else_the_locales(self):
        def currency(**request):
            shown = self.answer(body(heirs('son'), amount='1.234' if request.get('currency') == 'JOD' else '10',
                                     **request))
            if shown['status'] != 'calculated':
                answers = [{'question': q['question'], 'person': q['person'],
                            'value': q['options'][0] if q['question'] in ('sect', 'religion') else False}
                           for q in shown['questions']]
                shown = self.answer(body(heirs('son'), amount='10', answers=answers, **request))
            amount = shown['heirs'][0]['amount']
            return amount['currency'], amount['amount_minor']

        self.assertEqual(currency(), ('USD', 1000))
        self.assertEqual(currency(locale='ar'), ('SAR', 1000))
        self.assertEqual(currency(basis=egypt(), locale='ar'), ('EGP', 1000))
        self.assertEqual(currency(basis=egypt(), locale='ar', currency='USD'), ('USD', 1000))
        self.assertEqual(currency(currency='JOD'), ('JOD', 1234))


class Clock:
    def __init__(self):
        self.now = 0.0

    def monotonic(self):
        return self.now


class BudgetStageTests(PublicApiTestCase):
    def slow(self, target, data):
        """The answer when the clock passes the budget while `target` runs."""
        clock = Clock()
        module, _dot, name = target.rpartition('.')
        real = getattr(calculate_module.preview if module.endswith('preview') else calculate_module, name)

        def run(*args, **kwargs):
            try:
                return real(*args, **kwargs)
            finally:
                clock.now += calculate_module.BUDGET_SECONDS + 1

        with patch('public_api.calculate.time', clock), patch(target, run), self.assertLogs('mawareeth.public_api'):
            self.refused(data, 'unavailable', 503)

    def test_time_passing_in_any_stage_gives_no_result(self):
        plain = body(heirs('son'))
        for stage, data in (('_resolve', plain), ('_resolve', body(heirs('son'), basis=egypt('1900-01-01'))),
                            ('family_from_session', plain), ('evaluate_outcome', plain),
                            ('preview.offered_bequest_choices', plain), ('present', plain)):
            with self.subTest(stage=stage, basis=data['basis']):
                self.slow(f'public_api.calculate.{stage}', data)

    def test_time_passing_before_an_uncited_refusal_gives_no_refusal(self):
        clock = Clock()

        def uncited(*args, **kwargs):
            clock.now += calculate_module.BUDGET_SECONDS + 1
            raise PresentationError('citation_missing', 'key')

        with patch('public_api.calculate.time', clock), patch('public_api.calculate.present', uncited), \
                self.assertLogs('mawareeth.public_api'):
            self.refused(body(heirs('son'), basis=egypt()), 'unavailable', 503)
