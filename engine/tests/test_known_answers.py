"""Hand-checked answers of the classical cases, and the properties every answer must have, without Django."""
import json
import unittest
from collections import Counter, namedtuple

from engine import contracts, evaluate, final_shares, school_rule_set, thaw
from engine.contracts import codes
from engine.core import KINDS, is_impossible
from engine.proof import CITATION_KEYS
from engine.tests.corpus import *
from engine.tests.corpus import (ALL_SCHOOLS, RULES, build_family, core_families, core_family_reference, families,
                                 fixture_families)

Row = namedtuple('Row', 'id relationship')
RADD_CODES = {HANAFI: 'radd', HANBALI: 'radd', MALIKI: 'radd_later_scholars', SHAFII: 'radd_later_scholars'}
MALES = {relationship for relationship, sex in HEIR_SEX.items() if sex == 'M'}
SIBLINGS = {Brother, Sister, PaternalBrother, PaternalSister}


def run(sex, types, school):
    """(shares by person id or the refusal's reason code, the Evaluation, the heirs)."""
    evaluation = evaluate(build_family(sex, types), RULES[school])
    heirs = [Row(f'h{index}', relationship) for index, relationship in enumerate(types)]
    refusal = evaluation.result.refusal
    return final_shares(evaluation.result) if refusal is None else refusal, evaluation, heirs


def proof_run(sex, types, school):
    outcome, evaluation, heirs = run(sex, types, school)
    assert not isinstance(outcome, str), outcome
    return thaw(evaluation.proof), heirs, outcome


def table_run(sex, types, school=HANBALI):
    _outcome, evaluation, heirs = run(sex, types, school)
    return thaw(evaluation.table), heirs


def possible_families():
    """The families that can exist, each with its shares, Evaluation and heirs under every Sunni School."""
    for sex, types in families():
        if run(sex, types, HANBALI)[0] == 'invalid_family':
            continue
        for school in SUNNI_SCHOOLS:
            yield sex, types, school


def entry_of(proof, heir):
    return next(e for e in proof['heirs'] if e['heir'] == heir.id)


def fraction(value):
    return F(value['numerator'], value['denominator'])


def summary(entry):
    """rule / condition / blocked_by / verse / school_rule."""
    return (entry['rule'], entry['condition'], entry['blocked_by'], entry['verse'], entry['school_rule'])


def step_names(proof):
    return [s['step'] for s in proof['steps']]


def step_value(proof, name):
    return next(s['value'] for s in proof['steps'] if s['step'] == name)


def label(school, sex, types):
    return f'{school} {sex}: {types}'


class SchoolFixtureTests(unittest.TestCase):
    """The matrix of School differences, one family per row, worked out by hand."""

    def test_school_fixture_table(self):
        for title, schools, sex, types, expected in SCHOOL_FIXTURES:
            for school in schools:
                with self.subTest(f'{school}: {title}'):
                    outcome, evaluation, heirs = run(sex, types, school)
                    if isinstance(expected, str):
                        self.assertEqual(outcome, expected)
                        self.assertEqual((evaluation.proof, evaluation.table), (None, None))
                        continue
                    self.assertEqual([outcome[h.id] for h in heirs], expected)

    def test_paternal_siblings_counted_against_the_grandfather_get_nothing(self):
        for school in (MALIKI, SHAFII, HANBALI):
            for title, types, expected in MUADDA_FIXTURES:
                with self.subTest(f'{school}: {title}'):
                    proof, heirs, outcome = proof_run('M', types, school)
                    self.assertEqual([outcome[h.id] for h in heirs], expected)
                    entry = entry_of(proof, heirs[-1])
                    self.assertEqual((entry['rule'], entry['condition']), ('residuary', 'excluded_by_full_siblings'))

    def test_ashariyya_leaves_the_paternal_brother_a_share(self):
        for school in (MALIKI, SHAFII, HANBALI):
            with self.subTest(school):
                proof, heirs, outcome = proof_run('M', [GrandFather, Sister, PaternalBrother], school)
                self.assertEqual([outcome[h.id] for h in heirs], [F(2, 5), F(1, 2), F(1, 10)])
                self.assertNotEqual(entry_of(proof, heirs[-1])['condition'], 'excluded_by_full_siblings')


class ProofMatrixTests(unittest.TestCase):
    """One test per row of the proof matrix."""

    def test_hanbali_wife_and_son(self):
        proof, (wife, son), _outcome = proof_run('M', [Wife, Son], HANBALI)
        self.assertEqual(proof['version'], 1)
        self.assertEqual(proof['madhab'], HANBALI)
        self.assertEqual(summary(entry_of(proof, wife)), ('fixed', 'descendant', None, '4:12', None))
        self.assertEqual(entry_of(proof, wife)['fraction'], {'numerator': 1, 'denominator': 8})
        self.assertEqual(entry_of(proof, wife)['share'], {'numerator': 1, 'denominator': 8})
        self.assertEqual(summary(entry_of(proof, son)), ('residuary', None, None, '4:11', None))
        self.assertEqual(entry_of(proof, son)['fraction'], None)
        self.assertEqual(entry_of(proof, son)['share'], {'numerator': 7, 'denominator': 8})
        self.assertEqual(proof['steps'], [{'step': 'base', 'value': 8}])
        self.assertEqual(proof['school_rules'], [])

    def test_hanafi_grandfather_blocks_the_brother(self):
        proof, (grandfather, brother), _outcome = proof_run('M', [GrandFather, Brother], HANAFI)
        self.assertEqual(summary(entry_of(proof, brother)),
                         ('blocked', None, 'grandfather', None, 'grandfather_blocks_siblings'))
        self.assertEqual(entry_of(proof, brother)['share'], {'numerator': 0, 'denominator': 1})
        self.assertEqual(entry_of(proof, grandfather)['school_rule'], 'grandfather_blocks_siblings')
        self.assertEqual(proof['school_rules'], ['grandfather_blocks_siblings'])
        self.assertEqual(proof['steps'], [{'step': 'base', 'value': 1}])

    def test_the_other_schools_share_between_grandfather_and_brother(self):
        for madhab in (HANBALI, MALIKI, SHAFII):
            with self.subTest(madhab):
                proof, (grandfather, brother), _outcome = proof_run('M', [GrandFather, Brother], madhab)
                entry = entry_of(proof, grandfather)
                self.assertEqual((entry['rule'], entry['option']), ('grandfather_best_option', 'muqasama'))
                self.assertEqual(entry['school_rule'], 'grandfather_shares_with_siblings')
                self.assertEqual(entry_of(proof, brother)['school_rule'], 'grandfather_shares_with_siblings')
                self.assertEqual(entry_of(proof, brother)['rule'], 'residuary')
                self.assertEqual(proof['school_rules'], ['grandfather_shares_with_siblings'])

    def test_each_grandfather_option_is_named(self):
        # (family, option, the grandfather share), each worked out by hand
        cases = [
            # the whole estate is left: sharing as one more brother gives 2/4 against 1/3 and 1/6
            ('M', [GrandFather, Brother], 'muqasama', F(1, 2)),
            # four brothers: sharing gives 2/10 = 1/5, a third of the remainder gives 1/3, a sixth is smaller
            ('M', [GrandFather] + [Brother] * 4, 'third_of_remainder', F(1, 3)),
            # husband 1/2 and mother 1/6 leave 1/3: sharing with three brothers gives 1/3 * 2/8 = 1/12,
            # a third of the remainder gives 1/9, and a sixth of the estate gives 1/6
            ('F', [Husband, Mother, GrandFather, Brother, Brother, Brother], 'sixth_of_estate', F(1, 6)),
        ]
        for sex, types, option, share in cases:
            with self.subTest(option):
                proof, heirs, _outcome = proof_run(sex, types, HANBALI)
                grandfather = next(h for h in heirs if h.relationship == GrandFather)
                entry = entry_of(proof, grandfather)
                self.assertEqual(entry['rule'], 'grandfather_best_option')
                self.assertEqual(entry['option'], option)
                self.assertEqual(entry['share'], {'numerator': share.numerator, 'denominator': share.denominator})

    def test_maliki_and_shafii_mushtaraka(self):
        types = [Husband, Mother, MaternalBrother, MaternalBrother, Brother]
        for madhab in (MALIKI, SHAFII):
            with self.subTest(madhab):
                proof, heirs, _outcome = proof_run('F', types, madhab)
                for heir in heirs[2:]:
                    self.assertEqual(entry_of(proof, heir)['rule'], 'mushtaraka')
                    self.assertEqual(entry_of(proof, heir)['school_rule'], 'mushtaraka')
                    self.assertIsNone(entry_of(proof, heir)['verse'])
                self.assertEqual(proof['school_rules'], ['mushtaraka'])

    def test_the_father_rule_for_his_mother_is_named_by_school(self):
        for madhab, rule in ((HANBALI, 'grandmother_inherits_with_her_son'), (HANAFI, 'father_blocks_his_mother'),
                             (MALIKI, 'father_blocks_his_mother'), (SHAFII, 'father_blocks_his_mother')):
            with self.subTest(madhab):
                proof, (father, paternal, maternal), _outcome = proof_run(
                    'M', [Father, GrandMother, MaternalGrandMother], madhab)
                self.assertEqual(proof['school_rules'], [rule])
                self.assertEqual(entry_of(proof, paternal)['school_rule'], rule)
                self.assertEqual(entry_of(proof, maternal)['school_rule'], rule)
                self.assertEqual(entry_of(proof, paternal)['relationship'], 'paternal_grandmother')
                self.assertEqual(entry_of(proof, maternal)['relationship'], 'maternal_grandmother')
                blocked = madhab != HANBALI
                self.assertEqual(entry_of(proof, paternal)['blocked_by'], 'father' if blocked else None)
                self.assertEqual(entry_of(proof, paternal)['rule'], 'blocked' if blocked else 'fixed')

    def test_no_grandmother_rule_is_named_when_the_mother_or_no_father_decides(self):
        for madhab in SUNNI_SCHOOLS:
            for types in ([Mother, GrandMother, MaternalGrandMother, Son], [Father, MaternalGrandMother],
                          [GrandMother, MaternalGrandMother, Son], [Father, Mother, GrandMother]):
                with self.subTest(f'{madhab} {[t for t in types]}'):
                    proof, _heirs, _outcome = proof_run('M', types, madhab)
                    self.assertFalse({'father_blocks_his_mother', 'grandmother_inherits_with_her_son'}
                                     & set(proof['school_rules']))

    def test_hanafi_and_hanbali_keep_the_brother_residuary(self):
        types = [Husband, Mother, MaternalBrother, MaternalBrother, Brother]
        for madhab in (HANAFI, HANBALI):
            with self.subTest(madhab):
                proof, (_husband, _mother, first, second, brother), _outcome = proof_run('F', types, madhab)
                self.assertEqual(summary(entry_of(proof, brother)),
                                 ('residuary', 'estate_exhausted', None, '4:176', 'no_mushtaraka'))
                self.assertEqual(entry_of(proof, brother)['share'], {'numerator': 0, 'denominator': 1})
                for heir in (first, second):
                    self.assertEqual(summary(entry_of(proof, heir)), ('fixed', 'several', None, '4:12', 'no_mushtaraka'))
                    self.assertEqual(entry_of(proof, heir)['fraction'], {'numerator': 1, 'denominator': 3})
                self.assertEqual(proof['school_rules'], ['no_mushtaraka'])

    def test_awl(self):
        for madhab in SUNNI_SCHOOLS:
            with self.subTest(madhab):
                proof, _heirs, _outcome = proof_run('F', [Husband, Sister, Sister], madhab)
                self.assertEqual(step_value(proof, 'base'), 6)
                self.assertEqual(step_value(proof, 'awl'), 7)
                self.assertEqual(step_names(proof), ['base', 'awl'])

    def test_radd(self):
        for madhab, code in RADD_CODES.items():
            with self.subTest(madhab):
                proof, heirs, _outcome = proof_run('M', [Mother, Daughter], madhab)
                self.assertIn('radd', step_names(proof))
                self.assertEqual(proof['school_rules'], [code])
                for heir in heirs:
                    self.assertEqual(entry_of(proof, heir)['school_rule'], code)

    def test_later_scholars_radd_proof_is_hanbalis_but_for_the_code(self):
        for sex, types in (('M', [Wife, Mother, Daughter, Daughter, Daughter]), ('M', [Wife, GrandMother])):
            hanbali, _heirs, _outcome = proof_run(sex, types, HANBALI)
            for madhab in (MALIKI, SHAFII):
                with self.subTest(f'{madhab}: {[t for t in types]}'):
                    proof, heirs, _outcome = proof_run(sex, types, madhab)
                    self.assertEqual(proof['steps'], hanbali['steps'])
                    self.assertEqual(proof['school_rules'], ['radd_later_scholars'])
                    for mine, theirs in zip(proof['heirs'], hanbali['heirs']):
                        self.assertEqual(mine['share'], theirs['share'])
                    for heir in heirs:
                        expected = None if heir.relationship == Wife else 'radd_later_scholars'
                        self.assertEqual(entry_of(proof, heir)['school_rule'], expected)

    def test_a_spouse_alone_leaves_an_unallocated_part(self):
        for madhab in SUNNI_SCHOOLS:
            with self.subTest(madhab):
                proof, _heirs, _outcome = proof_run('M', [Wife], madhab)
                self.assertEqual(step_value(proof, 'unallocated'), {'numerator': 3, 'denominator': 4})
                self.assertEqual(step_names(proof), ['base', 'unallocated'])

    def test_correction_step(self):
        # two wives get 1/16 each and three sons 7/24 each: the base 8 is multiplied up to 48
        proof, _heirs, _outcome = proof_run('M', [Wife, Wife, Son, Son, Son], HANBALI)
        self.assertEqual(proof['steps'], [{'step': 'base', 'value': 8}, {'step': 'correction', 'value': 48}])

    def test_a_father_with_a_daughter_takes_a_sixth_and_the_remainder(self):
        proof, (father, daughter), _outcome = proof_run('M', [Father, Daughter], HANBALI)
        entry = entry_of(proof, father)
        self.assertEqual((entry['rule'], entry['condition']), ('fixed_and_residuary', 'female_descendant'))
        self.assertEqual(entry['fraction'], {'numerator': 1, 'denominator': 6})
        self.assertEqual(entry['share'], {'numerator': 1, 'denominator': 2})
        self.assertEqual(entry_of(proof, daughter)['share'], {'numerator': 1, 'denominator': 2})

    def test_a_father_left_no_remainder_does_not_claim_one(self):
        # husband 1/4, daughters 2/3, father 1/6 and mother 1/6 exceed the estate, so awl applies
        proof, heirs, _outcome = proof_run('F', [Husband, Daughter, Daughter, Father, Mother], HANBALI)
        entry = entry_of(proof, heirs[3])
        self.assertEqual((entry['rule'], entry['condition']), ('fixed_and_residuary', 'estate_exhausted'))
        self.assertEqual(entry['fraction'], {'numerator': 1, 'denominator': 6})
        self.assertEqual(entry['share'], {'numerator': 2, 'denominator': 15})
        self.assertIn('awl', step_names(proof))

    def test_paternal_siblings_beside_full_siblings_get_nothing(self):
        proof, (_grandfather, brother, paternal), _outcome = proof_run(
            'M', [GrandFather, Brother, PaternalBrother], HANBALI)
        entry = entry_of(proof, paternal)
        self.assertEqual((entry['rule'], entry['condition']), ('residuary', 'excluded_by_full_siblings'))
        self.assertEqual(entry['share'], {'numerator': 0, 'denominator': 1})
        self.assertEqual(entry_of(proof, brother)['condition'], 'with_grandfather')

    def test_radd_with_a_spouse_reports_the_base_the_shares_end_in(self):
        for madhab, code in RADD_CODES.items():
            with self.subTest(f'{madhab}: one radd group'):
                # wife 1/8, daughter 7/8: the base is the wife denominator, 8
                proof, (wife, daughter), _outcome = proof_run('M', [Wife, Daughter], madhab)
                self.assertEqual(proof['steps'], [{'step': 'base', 'value': 8}, {'step': 'radd', 'value': 8}])
                self.assertIsNone(entry_of(proof, wife)['school_rule'])
                self.assertEqual(entry_of(proof, daughter)['school_rule'], code)
            with self.subTest(f'{madhab}: two radd groups'):
                # wife 1/8, mother 7/32, daughter 21/32: the shares end in thirty-seconds
                proof, (wife, mother, daughter), _outcome = proof_run('M', [Wife, Mother, Daughter], madhab)
                self.assertEqual(proof['steps'], [{'step': 'base', 'value': 24}, {'step': 'radd', 'value': 32}])
                self.assertIsNone(entry_of(proof, wife)['school_rule'])
                for heir in (mother, daughter):
                    self.assertEqual(entry_of(proof, heir)['school_rule'], code)
                self.assertEqual(entry_of(proof, mother)['share'], {'numerator': 7, 'denominator': 32})
                self.assertEqual(entry_of(proof, daughter)['share'], {'numerator': 21, 'denominator': 32})
                self.assertEqual(proof['school_rules'], [code])

    def test_akdariyya(self):
        proof, (_husband, _mother, grandfather, sister), _outcome = proof_run(
            'F', [Husband, Mother, GrandFather, Sister], HANBALI)
        for heir in (grandfather, sister):
            self.assertEqual(entry_of(proof, heir)['rule'], 'akdariyya')
        self.assertEqual(entry_of(proof, grandfather)['school_rule'], 'grandfather_shares_with_siblings')

    def test_hanafi_has_no_akdariyya(self):
        proof, (_husband, _mother, grandfather, sister), _outcome = proof_run(
            'F', [Husband, Mother, GrandFather, Sister], HANAFI)
        self.assertEqual(entry_of(proof, sister)['rule'], 'blocked')
        self.assertEqual(entry_of(proof, grandfather)['rule'], 'residuary')

    def test_two_schools_name_their_own_rule(self):
        hanafi, _heirs, _outcome = proof_run('M', [GrandFather, Brother], HANAFI)
        hanbali, _heirs, _outcome = proof_run('M', [GrandFather, Brother], HANBALI)
        self.assertNotEqual(hanafi['school_rules'], hanbali['school_rules'])

    def test_fractions_are_exact_plain_data(self):
        import json
        proof, _heirs, _outcome = proof_run('M', [Wife, Wife, Son], HANBALI)
        self.assertEqual(json.loads(json.dumps(proof)), proof)


class ScholarsTableTests(unittest.TestCase):
    """The scholars' table: its columns, totals and merged cells."""

    def codes(self, table):
        return [c['code'] for c in table['columns']]

    def test_plain_has_the_base_only(self):
        table, heirs = table_run('M', [Wife, Son])
        self.assertEqual(self.codes(table), ['base'])
        by = {r['heir']: r for r in table['rows']}
        self.assertEqual(by[heirs[0].id]['prescribed'], {'numerator': 1, 'denominator': 8})
        self.assertIsNone(by[heirs[1].id]['prescribed'])

    def test_prescribed_group_spans(self):
        table, heirs = table_run('M', [Wife, Wife, Son])
        wives = [r for r in table['rows'] if r['heir'] in {h.id for h in heirs[:2]}]
        self.assertEqual([r['group_span'] for r in wives], [2, 0])
        table, _heirs = table_run('M', [Son])
        self.assertEqual(table['rows'][0]['group_span'], 1)

    def test_mushtaraka_shows_the_shared_third_once(self):
        table, heirs = table_run('F', [Husband, Mother, MaternalBrother, MaternalSister, Brother], 'maliki')
        pool = {h.id for h in heirs[2:]}
        rows = [r for r in table['rows'] if r['heir'] in pool]
        self.assertEqual([r['prescribed'] for r in rows], [{'numerator': 1, 'denominator': 3}] * 3)
        self.assertEqual([r['group_span'] for r in rows], [3, 0, 0])

    def test_akdariyya_keeps_each_ones_own_share(self):
        table, heirs = table_run('F', [Husband, Mother, GrandFather, Sister])
        by = {r['heir']: r for r in table['rows']}
        grandfather, sister = by[heirs[2].id], by[heirs[3].id]
        self.assertEqual(grandfather['prescribed'], {'numerator': 1, 'denominator': 6})
        self.assertEqual(sister['prescribed'], {'numerator': 1, 'denominator': 2})
        self.assertEqual((grandfather['group_span'], sister['group_span']), (1, 1))

    def test_awl(self):
        table, _heirs = table_run('F', [Husband, Sister, Sister])
        self.assertEqual(self.codes(table), ['base', 'awl'])
        self.assertEqual([c['total'] for c in table['columns']], [6, 7])

    def test_radd_and_remainder_code(self):
        table, _heirs = table_run('F', [Mother, Daughter], 'hanafi')
        self.assertEqual(self.codes(table), ['base', 'radd'])
        table, _heirs = table_run('F', [Father, Daughter])
        self.assertEqual(self.codes(table), ['base', 'remainder'])

    def test_radd_with_a_spouse_and_several_groups(self):
        table, _heirs = table_run('M', [Wife, Mother, Daughter], 'hanafi')
        self.assertEqual(self.codes(table)[:4], ['base', 'radd', 'radd_calc', 'radd_union'])

    def test_correction_merges_the_group_cell(self):
        table, heirs = table_run('M', [Wife, Son, Son, Son])
        self.assertEqual(self.codes(table), ['base', 'correction'])
        sons = [r for r in table['rows'] if r['heir'] in {h.id for h in heirs[1:]}]
        self.assertEqual([r['cells'][0]['span'] for r in sons], [3, 0, 0])
        self.assertEqual([r['cells'][1]['span'] for r in sons], [1, 1, 1])
        self.assertEqual(table['rows'][0]['cells'][0]['span'], 1)

    def test_blocked_heirs_come_last_with_empty_cells(self):
        table, heirs = table_run('M', [Father, Son, Brother])
        last = table['rows'][-1]
        self.assertEqual(last['heir'], heirs[2].id)
        self.assertTrue(last['blocked'])
        self.assertEqual(last['group_span'], 1)
        self.assertTrue(all(c == {'value': None, 'span': 1} for c in last['cells']))

    def test_the_numbers_of_an_awl_with_a_correction(self):
        table, heirs = table_run('M', [Wife, Wife, Mother, Father, Daughter, Daughter])
        self.assertEqual([(c['code'], c['total']) for c in table['columns']], [('base', 24), ('awl', 27), ('correction', 54)])
        by = {r['heir']: [cell['value'] for cell in r['cells']] for r in table['rows']}
        wife, _wife, mother, father, daughter, _daughter = (by[h.id] for h in heirs)
        self.assertEqual((wife[1], mother[1], father[1], daughter[1]), (3, 4, 4, 8))
        self.assertEqual((wife[2], daughter[2]), (3, 16))

    def test_the_numbers_of_a_radd_with_and_without_a_spouse(self):
        table, heirs = table_run('M', [Wife, Mother, Daughter, Daughter, Daughter])
        totals = {c['code']: c['total'] for c in table['columns']}
        self.assertEqual((totals['radd'], totals['radd_union']), (8, 40))
        at = {c['code']: index for index, c in enumerate(table['columns'])}
        by = {r['heir']: r['cells'] for r in table['rows']}
        wife, mother = by[heirs[0].id], by[heirs[1].id]
        self.assertEqual((wife[at['radd']]['value'], mother[at['radd']]['value']), (1, 7))
        self.assertEqual((wife[at['radd_union']]['value'], mother[at['radd_union']]['value']), (5, 7))
        table, heirs = table_run('M', [Mother, Daughter])
        self.assertEqual([(c['code'], c['total']) for c in table['columns']], [('base', 6), ('radd', 4)])
        self.assertEqual({r['heir']: r['cells'][1]['value'] for r in table['rows']}, {'h0': 1, 'h1': 3})

    def test_the_last_column_gives_every_share(self):
        for sex, types, school in possible_families():
            with self.subTest(label(school, sex, types)):
                outcome, evaluation, heirs = run(sex, types, school)
                if isinstance(outcome, str):
                    continue
                table = thaw(evaluation.table)
                codes_ = set(self.codes(table))
                self.assertFalse('awl' in codes_ and codes_ & {'radd', 'remainder'})
                self.assertFalse('radd' in codes_ and 'remainder' in codes_)
                self.assertEqual('radd_calc' in codes_, 'radd_union' in codes_)
                if 'radd_calc' in codes_:
                    self.assertIn('radd', codes_)
                self.assertEqual(table['columns'][0]['code'], 'base')
                self.assertTrue(all(column['total'] > 0 for column in table['columns']))
                self.assertEqual({r['heir'] for r in table['rows']}, {h.id for h in heirs})
                rows, last = table['rows'], len(table['columns']) - 1
                for index, row in enumerate(rows):
                    if row['blocked']:
                        self.assertTrue(all(cell['value'] is None for cell in row['cells']))
                        continue
                    cell = row['cells'][last]
                    if cell['span']:
                        # a merged cell is the sum of the rows it covers
                        self.assertEqual(F(cell['value'], table['columns'][last]['total']),
                                         sum(outcome[r['heir']] for r in rows[index:index + cell['span']]))
                    if row['group_span'] > 0:
                        covered = rows[index:index + row['group_span']]
                        self.assertEqual([r['group_span'] for r in covered[1:]], [0] * (len(covered) - 1))
                        self.assertEqual({str(r['prescribed']) for r in covered}, {str(row['prescribed'])})


class InvariantTests(unittest.TestCase):
    """What must hold for every family under every Sunni School."""

    def test_every_answer_adds_up_and_is_fair(self):
        checked = 0
        for sex, types, school in possible_families():
            with self.subTest(label(school, sex, types)):
                outcome, evaluation, heirs = run(sex, types, school)
                self.assertNotIsInstance(outcome, str)  # the sample holds no family a Sunni School refuses
                checked += 1
                kinds = {a.person: a for a in evaluation.result.allocations}
                live = [h for h in heirs if kinds[h.id].kind != 'blocked']
                total = sum(outcome.values())
                self.assertEqual(total + evaluation.result.unallocated, 1)
                if all(h.relationship in (Husband, Wife) for h in live):
                    self.assertLessEqual(total, 1)
                else:
                    self.assertEqual(total, 1)
                for h in heirs:
                    self.assertGreaterEqual(outcome[h.id], 0)
                    if kinds[h.id].kind == 'blocked':
                        self.assertEqual(outcome[h.id], 0)
                # the same relationship gets the same share
                for relationship in set(types):
                    self.assertLessEqual(len({outcome[h.id] for h in live if h.relationship == relationship}), 1)
                # a male residuary gets twice the share of a female one, among full and among paternal siblings
                # apart when the grandfather shares with them
                if any('grandfather_shares_with_siblings' == kinds[h.id].school_rule for h in live):
                    groups = [[h for h in live if h.relationship in pair]
                              for pair in ((Brother, Sister), (PaternalBrother, PaternalSister))]
                else:
                    groups = [[h for h in live if kinds[h.id].rule == 'residuary' and h.relationship not in (Father, GrandFather)]]
                for group in groups:
                    males = {outcome[h.id] for h in group if h.relationship in MALES and outcome[h.id]}
                    females = {outcome[h.id] for h in group if h.relationship not in MALES and outcome[h.id]}
                    if males and females:
                        self.assertEqual(males.pop(), 2 * females.pop())
        self.assertGreater(checked, 500)

    def test_entry_order_changes_nothing(self):
        def seen(sex, types, school):
            outcome, evaluation, heirs = run(sex, types, school)
            if isinstance(outcome, str):
                return outcome
            proof = thaw(evaluation.proof)
            return (Counter((h.relationship, outcome[h.id]) for h in heirs), proof['steps'], proof['school_rules'],
                    Counter(json.dumps({k: v for k, v in e.items() if k != 'heir'}, sort_keys=True) for e in proof['heirs']))

        for sex, types in families():
            for school in SUNNI_SCHOOLS:
                with self.subTest(label(school, sex, types)):
                    self.assertEqual(seen(sex, types, school), seen(sex, list(reversed(types)), school))

    def test_core_families_match_the_reference_under_every_school(self):
        checked = 0
        for sex, types in core_families():
            count = Counter(types)
            expected = core_family_reference(*(count[r] for r in (Wife, Husband, Father, Mother, Son, Daughter)))
            for school in SUNNI_SCHOOLS:
                with self.subTest(label(school, sex, types)):
                    outcome, _evaluation, heirs = run(sex, types, school)
                    self.assertNotIsInstance(outcome, str)
                    groups = {}
                    for h in heirs:
                        groups[h.relationship] = groups.get(h.relationship, F(0)) + outcome[h.id]
                    self.assertEqual(groups, expected)
                    checked += 1
        self.assertEqual(checked, 446 * 4)

    def test_schools_differ_from_hanbali_only_where_a_rule_says_so(self):
        for sex, types in families():
            hanbali, evaluation, heirs = run(sex, types, HANBALI)
            if isinstance(hanbali, str):
                continue
            blocked = {a.person for a in evaluation.result.allocations if a.kind == 'blocked'}
            live = Counter(h.relationship for h in heirs if h.id not in blocked)
            father_and_his_mother = live[Father] and live[GrandMother] and not live[Mother]
            grandfather = any(a.school_rule == 'grandfather_shares_with_siblings' for a in evaluation.result.allocations)
            mushtaraka = (live[Husband] and (live[Mother] or live[GrandMother] or live[MaternalGrandMother])
                          and live[MaternalBrother] + live[MaternalSister] >= 2 and live[Brother])
            for school in (HANAFI, MALIKI, SHAFII):
                if father_and_his_mother or (grandfather if school == HANAFI else mushtaraka):
                    continue
                with self.subTest(label(school, sex, types)):
                    self.assertEqual(run(sex, types, school)[0], hanbali)

    def test_every_proof_is_complete(self):
        for sex, types, school in possible_families():
            with self.subTest(label(school, sex, types)):
                proof, heirs, outcome = proof_run(sex, types, school)
                self.assertEqual((proof['version'], proof['madhab']), (1, school))
                self.assertEqual(sorted(e['heir'] for e in proof['heirs']), sorted(h.id for h in heirs))
                for h in heirs:
                    entry = entry_of(proof, h)
                    self.assertEqual(fraction(entry['share']), outcome[h.id])
                    self.assertEqual(entry['relationship'], h.relationship)
                    self.assertIn(entry['rule'], codes.PROOF_RULES)
                    self.assertEqual(entry['rule'] == 'blocked', entry['blocked_by'] is not None)
                    if entry['rule'] == 'blocked':
                        self.assertEqual(entry['share']['numerator'], 0)
                        self.assertIsNone(entry['verse'])
                    self.assertTrue(entry['verse'] is None or entry['verse'] in CITATION_KEYS)
                    self.assertEqual(entry['fraction'] is not None, entry['rule'] in ('fixed', 'fixed_and_residuary'))
                    self.assertEqual(entry['option'] is not None, entry['rule'] == 'grandfather_best_option')
                self.assertEqual(proof['steps'][0]['step'], 'base')
                self.assertEqual(proof['school_rules'],
                                 sorted({e['school_rule'] for e in proof['heirs'] if e['school_rule']}))

    def test_the_grandfather_gets_the_best_of_his_options_and_his_rule_is_named(self):
        seen = set()
        both = {'grandfather_blocks_siblings', 'grandfather_shares_with_siblings'}
        for sex, types, school in possible_families():
            with self.subTest(label(school, sex, types)):
                proof, _heirs, _outcome = proof_run(sex, types, school)
                entries, kinds = proof['heirs'], set(types)
                if GrandFather in kinds and not kinds & {Father, Son, SonOfSon} and kinds & SIBLINGS:
                    expected = 'grandfather_blocks_siblings' if school == HANAFI else 'grandfather_shares_with_siblings'
                    self.assertEqual(set(proof['school_rules']) & both, {expected})
                    for entry in entries:
                        if entry['relationship'] in SIBLINGS | {GrandFather}:
                            self.assertEqual(entry['school_rule'], expected)
                else:
                    self.assertFalse(set(proof['school_rules']) & both)
                for grandfather in (e for e in entries if e['rule'] == 'grandfather_best_option'):
                    if 'awl' in step_names(proof):
                        continue
                    fixed = {(e['relationship'], fraction(e['fraction'])) for e in entries if e['rule'] == 'fixed'}
                    left = 1 - sum((share for _relationship, share in fixed), F(0))
                    units = sum(2 if e['relationship'] in MALES else 1 for e in entries if e['relationship'] in SIBLINGS)
                    formula = {'muqasama': left * 2 / (2 + units), 'third_of_remainder': left / 3,
                               'sixth_of_estate': F(1, 6)}
                    share = fraction(grandfather['share'])
                    self.assertEqual(share, formula[grandfather['option']])
                    self.assertEqual(share, max(formula.values()))
                    seen.add(grandfather['option'])
        self.assertEqual(seen, {'muqasama', 'third_of_remainder', 'sixth_of_estate'})


class RuleSetTests(unittest.TestCase):
    """The decisions each School's rule set holds, written out by hand."""

    def test_every_school_holds_its_own_decisions(self):
        #           grandfather  mushtaraka  father blocks his mother  malikiyya disputed  radd position
        expected = {
            HANAFI: ('blocks', False, True, False, 'radd'),
            MALIKI: ('shares', True, True, True, 'radd_later_scholars'),
            SHAFII: ('shares', True, True, False, 'radd_later_scholars'),
            HANBALI: ('shares', False, False, False, 'radd'),
        }
        self.assertEqual(set(expected), set(SUNNI_SCHOOLS))
        for school, decisions in expected.items():
            with self.subTest(school):
                rule_set = school_rule_set(school)
                self.assertEqual(rule_set.school, school)
                self.assertEqual(tuple(rule_set.rules[key] for key in (
                    'grandfather_with_siblings', 'mushtaraka', 'father_blocks_his_mother', 'malikiyya_disputed',
                    'radd_position')), decisions)
                self.assertEqual(dict(rule_set.settings), {})

    def test_jafari_rules_equal_the_hanbali_defaults(self):
        self.assertEqual(school_rule_set(JAFARI).rules, school_rule_set(HANBALI).rules)


class ResultTests(unittest.TestCase):
    """The Result and its proof tell the same story, for every family under every School."""

    def check(self, types, school):
        evaluation = evaluate(build_family(None, types), RULES[school])
        result = evaluation.result
        # the engine never emits a Result that its own contract rejects
        self.assertEqual(contracts.parse_result(contracts.dump_result(result)), result)
        if is_impossible(types):
            self.assertEqual((result.status, result.refusal), ('refused', 'invalid_family'))
        if result.status == 'refused':
            self.assertEqual((result.allocations, result.steps, result.unallocated), ((), (), None))
            self.assertEqual((evaluation.proof, evaluation.table), (None, None))
            return
        self.assertEqual(result.school, school)
        self.assertEqual([a.person for a in result.allocations], [f'h{i}' for i in range(len(types))])
        proof = thaw(evaluation.proof)
        empty = proof['steps'][0]['value'] == 0
        self.assertEqual(
            [(s.step, s.params['rest'].value if s.step == 'unallocated' else s.params['base'].value) for s in result.steps],
            [(s['step'], fraction(s['value']) if s['step'] == 'unallocated' else s['value'])
             for s in (proof['steps'][:1] if empty else proof['steps'])])
        entries = {e['heir']: e for e in proof['heirs']}
        last = [s for s in proof['steps'] if s['step'] != 'unallocated'][-1]
        for a in result.allocations:
            entry = entries[a.person]
            self.assertEqual((a.share, a.rule, a.condition, a.blocked_by, a.school_rule, a.option),
                             (fraction(entry['share']), entry['rule'], entry['condition'], entry['blocked_by'],
                              entry['school_rule'], entry['option']))
            self.assertEqual(a.kind, KINDS[a.rule])
            self.assertEqual(a.citations, () if entry['verse'] is None else (CITATION_KEYS[entry['verse']],))
            if a.kind == 'blocked' or empty:
                self.assertIsNone(a.stage)
            else:
                self.assertEqual((a.stage.step, a.stage.base), (last['step'], last['value']))

    def test_every_result_agrees_with_its_proof(self):
        for sex, types in fixture_families() + families() + core_families():
            for school in ALL_SCHOOLS:
                with self.subTest(label(school, sex, types)):
                    self.check(types, school)


if __name__ == '__main__':
    unittest.main()
