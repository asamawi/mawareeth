"""Each heir keeps its number when another heir of the same relationship is removed."""
import json
from copy import deepcopy

from django.test import TransactionTestCase, override_settings

from api import anonymous_case
from api.snapshots import decode, encode_v2
from api.tests import HEIRS_URL, InterviewDeathsHelpers, InterviewHelpers

BULK_URL = '/api/v1/case/heirs/bulk/'
RESTORE_URL = '/api/v1/case/restore/'


def numbers(rows, relationship=None):
    return [row.get('number') for row in rows if relationship in (None, row['relationship'])]


@override_settings(SNAPSHOT_WRITE_VERSION=2)
class HeirNumberTests(InterviewDeathsHelpers, InterviewHelpers, TransactionTestCase):
    def wives(self, count=3):
        case = self.ready()
        self.case_id = case['id']
        for _ in range(count):
            self.assertEqual(self.heir(case, 'wife').status_code, 201)
        return self.live()

    def remove(self, row):
        return self.send('delete', f'{HEIRS_URL}{row}/', {'case_id': self.case_id})

    def exported(self):
        return anonymous_case.export_snapshot(anonymous_case.read_snapshot(dict(self.stored()), 'x', 'y'))

    def test_removing_the_first_of_three_keeps_the_others_numbers(self):
        case = self.wives()
        self.assertEqual(numbers(case['heirs']), [1, 2, 3])
        self.assertEqual(self.remove(case['heirs'][0]['id']).status_code, 200)
        self.assertEqual(numbers(self.live()['heirs']), [2, 3])

    def test_removing_down_to_one_keeps_its_number(self):
        case = self.wives(2)
        self.remove(case['heirs'][0]['id'])
        self.assertEqual(numbers(self.live()['heirs']), [2])

    def test_an_add_after_a_removal_takes_the_next_number(self):
        case = self.wives()
        self.remove(case['heirs'][0]['id'])
        self.assertEqual(self.heir(case, 'wife').status_code, 201)
        self.assertEqual(numbers(self.live()['heirs']), [2, 3, 4])

    def test_each_relationship_counts_on_its_own(self):
        case = self.wives(2)
        self.heir(case, 'son')
        self.heir(case, 'son')
        self.assertEqual([(r['relationship'], r['number']) for r in self.live()['heirs']],
                         [('wife', 1), ('wife', 2), ('son', 1), ('son', 2)])

    def test_a_group_add_numbers_in_order(self):
        case = self.ready()
        self.case_id = case['id']
        response = self.send('post', BULK_URL, {'case_id': case['id'], 'heirs': [{'relationship': 'son'}] * 3})
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(numbers(self.live()['heirs']), [1, 2, 3])

    def test_undo_restores_the_numbers_that_were_removed(self):
        case = self.wives()
        before = self.live()
        self.remove(case['heirs'][0]['id'])
        response = self.send('post', RESTORE_URL, {'case_id': self.case_id, 'snapshot': before['snapshot']})
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(numbers(self.live()['heirs']), [1, 2, 3])

    def test_a_saved_case_reopens_with_its_numbers(self):
        case = self.wives()
        self.remove(case['heirs'][0]['id'])
        encoded = encode_v2(self.exported())
        self.assertEqual([h.get('number') for h in encoded['family']['estates'][0]['heirs']], [2, 3])
        self.assertEqual(numbers(decode(2, encoded, 'id', 'time')['heirs']), [2, 3])

    def test_an_old_saved_case_without_numbers_opens_backfilled_and_still_round_trips(self):
        self.wives()
        stored = self.exported()
        for row in stored['heirs']:
            del row['number']
        old = encode_v2(stored)
        self.assertNotIn('number', json.dumps(old))
        self.assertEqual(numbers(decode(2, old, 'id', 'time')['heirs']), [1, 2, 3])
        self.assertEqual(numbers(decode(2, old, 'id', 'time', backfill=False)['heirs']), [None] * 3)
        again = encode_v2(anonymous_case.export_snapshot(decode(2, old, 'id', 'time', backfill=False)))
        self.assertEqual(again, old)

    def test_a_repeated_number_loses_the_repeat_and_is_numbered_afresh(self):
        self.wives(2)
        stored = self.exported()
        stored['heirs'][1]['number'] = 1
        read = anonymous_case.read_snapshot(deepcopy(stored), 'x', 'y')
        self.assertEqual(numbers(read['heirs']), [1, 2])

    def test_a_later_layer_numbers_within_itself(self):
        self.setup_family()
        self.assertEqual(self.mark(self.s1).status_code, 201)
        self.assertEqual(self.add_layer(self.s1, 'daughter').status_code, 201)
        self.assertEqual(self.add_layer(self.s1, 'daughter').status_code, 201)
        live = self.live()
        self.assertEqual(numbers(live['deaths'][0]['heirs'], 'daughter'), [1, 2])
        self.assertEqual(numbers(live['heirs'], 'son'), [1, 2])
        reopened = decode(2, encode_v2(self.exported()), 'id', 'time')
        self.assertEqual(numbers(reopened['deaths'][0]['heirs'], 'daughter'), [1, 2])

    def test_a_row_keeps_its_number_when_renamed_or_moved_to_died_before_and_back(self):
        case = self.wives()
        second = case['heirs'][1]['id']
        self.send('put', f'{HEIRS_URL}{second}/', {'case_id': self.case_id, 'relationship': 'wife', 'name': 'Huda'})
        self.assertEqual(numbers(self.live()['heirs']), [1, 2, 3])
        moved = self.send('put', f'{HEIRS_URL}{second}/', {
            'case_id': self.case_id, 'relationship': 'wife', 'name': 'Huda', 'status': 'died_before_or_with'})
        self.assertEqual(moved.status_code, 200, moved.content)
        self.assertEqual(numbers(self.live()['heirs']), [1, 3])
        back = self.send('put', f'{HEIRS_URL}{second}/', {
            'case_id': self.case_id, 'relationship': 'wife', 'name': 'Huda', 'status': 'alive'})
        self.assertEqual(back.status_code, 200, back.content)
        self.assertEqual(sorted(numbers(self.live()['heirs'])), [1, 2, 3])

    def test_changing_the_relationship_takes_the_next_number_of_the_new_group(self):
        case = self.ready()
        self.case_id = case['id']
        self.heir(case, 'son')
        self.heir(case, 'son')
        self.heir(case, 'daughter')
        daughter = self.live()['heirs'][2]['id']
        self.send('put', f'{HEIRS_URL}{daughter}/', {'case_id': self.case_id, 'relationship': 'son'})
        self.assertEqual([(r['relationship'], r['number']) for r in self.live()['heirs']],
                         [('son', 1), ('son', 2), ('son', 3)])

    def test_removing_the_highest_number_frees_it_for_the_next_add(self):
        case = self.wives()
        self.remove(case['heirs'][2]['id'])
        self.assertEqual(self.heir(case, 'wife').status_code, 201)
        self.assertEqual(numbers(self.live()['heirs']), [1, 2, 3])
        case = self.live()
        self.remove(case['heirs'][0]['id'])
        self.assertEqual(numbers(self.live()['heirs']), [2, 3], 'a lower number never renumbers anyone')

    def sons_with_one_died_before(self):
        case = self.ready()
        self.case_id = case['id']
        for _ in range(3):
            self.assertEqual(self.heir(case, 'son').status_code, 201)
        second = self.live()['heirs'][1]['id']
        moved = self.send('put', f'{HEIRS_URL}{second}/', {
            'case_id': self.case_id, 'relationship': 'son', 'status': 'died_before_or_with'})
        self.assertEqual(moved.status_code, 200, moved.content)
        return second

    def test_a_died_before_person_keeps_its_number_in_the_group(self):
        second = self.sons_with_one_died_before()
        live = self.live()
        self.assertEqual(numbers(live['heirs']), [1, 3])
        self.assertEqual(numbers(live['died_before']), [2])
        self.remove(live['heirs'][0]['id'])
        live = self.live()
        self.assertEqual(numbers(live['heirs']), [3])
        self.assertEqual([p['number'] for p in live['persons'] if p['id'] == second], [2])

    def test_a_died_before_number_survives_saving_and_reopening(self):
        self.sons_with_one_died_before()
        live = self.live()
        self.remove(live['heirs'][0]['id'])
        encoded = encode_v2(self.exported())
        self.assertEqual([p.get('number') for p in encoded['family']['persons']
                          if p['status'] == 'died_before_or_with'], [2])
        reopened = decode(2, encoded, 'id', 'time')
        self.assertEqual(numbers(reopened['heirs']), [3])
        self.assertEqual(numbers(reopened['died_before']), [2])

    def test_an_add_beside_a_died_before_person_takes_the_next_number(self):
        self.sons_with_one_died_before()
        self.heir({'id': self.case_id}, 'son')
        self.assertEqual(numbers(self.live()['heirs']), [1, 3, 4])

    def test_a_died_before_person_returning_alive_keeps_its_number(self):
        second = self.sons_with_one_died_before()
        back = self.send('put', f'{HEIRS_URL}{second}/', {
            'case_id': self.case_id, 'relationship': 'son', 'status': 'alive'})
        self.assertEqual(back.status_code, 200, back.content)
        live = self.live()
        self.assertEqual(sorted(numbers(live['heirs'])), [1, 2, 3])
        self.assertFalse(live.get('died_before'))

    def test_an_old_case_with_a_died_before_person_is_backfilled_across_the_group(self):
        self.sons_with_one_died_before()
        stored = self.exported()
        for row in [*stored['heirs'], *stored['died_before']]:
            del row['number']
        read = anonymous_case.read_snapshot(stored, 'x', 'y')
        self.assertEqual(numbers(read['heirs']), [1, 2])
        self.assertEqual(numbers(read['died_before']), [3])

    def test_a_died_before_person_changing_relationship_takes_the_next_number_of_the_new_group(self):
        case = self.ready()
        self.case_id = case['id']
        self.heir(case, 'daughter')
        self.heir(case, 'daughter')
        self.heir(case, 'son')
        second = self.live()['heirs'][1]['id']
        self.send('put', f'{HEIRS_URL}{second}/', {
            'case_id': self.case_id, 'relationship': 'daughter', 'status': 'died_before_or_with'})
        self.assertEqual(numbers(self.live()['died_before']), [2])
        changed = self.send('put', f'{HEIRS_URL}{second}/', {
            'case_id': self.case_id, 'relationship': 'son', 'status': 'died_before_or_with'})
        self.assertEqual(changed.status_code, 200, changed.content)
        live = self.live()
        self.assertEqual([(p['relationship'], p['number']) for p in live['died_before']], [('son', 2)])
        self.assertEqual([(r['relationship'], r['number']) for r in live['heirs']], [('daughter', 1), ('son', 1)])

    def test_a_later_layer_row_changing_relationship_takes_the_next_number_within_that_layer(self):
        self.setup_family()
        self.assertEqual(self.mark(self.s1).status_code, 201)
        self.assertEqual(self.add_layer(self.s1, 'daughter').status_code, 201)
        self.assertEqual(self.add_layer(self.s1, 'daughter').status_code, 201)
        self.assertEqual(self.add_layer(self.s1, 'son').status_code, 201)
        rows = [r for r in self.live()['deaths'][0]['heirs'] if r['relationship'] in ('daughter', 'son')]
        self.assertEqual([(r['relationship'], r['number']) for r in rows], [('daughter', 1), ('daughter', 2), ('son', 1)])
        changed = self.send('put', f'{HEIRS_URL}{rows[0]["id"]}/', {'case_id': self.case_id, 'relationship': 'son'})
        self.assertEqual(changed.status_code, 200, changed.content)
        rows = [r for r in self.live()['deaths'][0]['heirs'] if r['relationship'] in ('daughter', 'son')]
        self.assertEqual(sorted((r['relationship'], r['number']) for r in rows),
                         [('daughter', 2), ('son', 1), ('son', 2)])
