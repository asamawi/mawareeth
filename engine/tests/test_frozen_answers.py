"""Every answer of the corpus under every School, held to frozen_answers.json.

The answers were frozen in December 2026, when the engine and the database calculation it replaced gave the same
shares, proof and table for every one of these families. That calculation is gone; this file keeps its answers.

A difference means an answer changed. If the change is intended and reviewed, freeze again and review the diff:

    uv run python -m engine.tests.test_frozen_answers --write
"""
import hashlib
import json
import sys
import unittest
from pathlib import Path

from engine import evaluate, final_shares, thaw, contracts
from engine.tests.corpus import RULES, build_family, core_families, families, fixture_families
from engine.tests.test_layered import layered_cases

FILE = Path(__file__).with_name('frozen_answers.json')


def answer(family, school):
    """'refused: reason', or each person's share of the first estate and a digest of the proof and the table."""
    evaluation = evaluate(family, RULES[school])
    if evaluation.result.status == 'refused':
        return f'refused: {evaluation.result.refusal}'
    return describe(final_shares(evaluation.result), thaw(evaluation.proof), thaw(evaluation.table))


def describe(final, proof, table):
    evidence = json.dumps([proof, table], sort_keys=True, separators=(',', ':'))
    shares = ' '.join(f'{person}={share}' for person, share in sorted(final.items()))
    return f'{shares} | {hashlib.sha256(evidence.encode()).hexdigest()[:16]}'


def corpus():
    """{name: Family}: the single estates by their relationships in order of entry, then the later deaths."""
    found = {', '.join(types) or 'no heirs': build_family(sex, types)
             for sex, types in (*fixture_families(), *families(), *core_families())}
    found.update({f'later deaths: {name}': contracts.parse_family(document)
                  for name, document in layered_cases().items()})
    return found


def answers():
    return {name: {school: answer(family, school) for school in RULES} for name, family in corpus().items()}


class FrozenAnswerTests(unittest.TestCase):
    def test_every_family_under_every_school(self):
        frozen = json.loads(FILE.read_text(encoding='utf-8'))
        found = answers()
        self.assertEqual(set(found), set(frozen))
        self.assertEqual(len(found), 797)
        for name, by_school in found.items():
            for school, got in by_school.items():
                with self.subTest(family=name, school=school):
                    self.assertEqual(got, frozen[name][school])


if __name__ == '__main__':
    if sys.argv[1:] != ['--write']:
        sys.exit('Use --write to freeze the answers again.')
    lines = ',\n'.join(f'{json.dumps(name)}: {json.dumps(by_school)}' for name, by_school in sorted(answers().items()))
    FILE.write_text('{\n' + lines + '\n}\n', encoding='utf-8', newline='\n')
