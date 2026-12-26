"""Facts a Country's law needs asked, per estate, and the refusal each answer can bring.

Coverage is declared in a RuleSet's `settings`; a School declares none, so it asks nothing. The engine
holds the vocabulary (which questions, which options); the shell stores and renders the answers.
"""
from dataclasses import dataclass
from typing import Optional, Tuple

from .contracts.codes import FACT_QUESTIONS, RELIGION_ANSWERS, SECT_ANSWERS

YES_NO = (True, False)
# The questions that are not yes or no. The first option of each is the one that lets the solve go on.
CHOICES = {'sect': SECT_ANSWERS, 'religion': RELIGION_ANSWERS}

# The refusal reason an answer brings, by (question, value). Every other valid answer lets the solve go on.
ANSWER_REFUSALS = {
    ('died_before_law', True): 'death_before_law_unsupported',
    ('sect', 'shia'): 'sect_shia_unsupported',
    ('sect', 'other_religion'): 'sect_other_religion',
    ('sect', 'unknown'): 'sect_unknown',
    ('religion', 'shia'): 'religion_shia_unsupported',
    ('religion', 'not_muslim'): 'religion_not_muslim',
    ('religion', 'unknown'): 'religion_unknown',
    ('other_law', True): 'other_law_unsupported',
    ('pregnancy', True): 'pregnancy_unsupported',
    ('killing', True): 'killing_unsupported',
    ('mixed_religion', True): 'mixed_religion_unsupported',
    ('unknown_death_order', True): 'unknown_death_order_unsupported',
    ('child_other_parent', True): 'bequest_family_unsupported',
    ('child_parent_alive', True): 'bequest_family_unsupported',
    ('child_half_siblings', True): 'bequest_family_unsupported',
}
# Asked about a child who died before or with the Deceased, never about an estate (`bequest.child_facts`).
CHILD_QUESTIONS = ('child_spouse_alive', 'child_other_parent', 'child_parent_alive', 'child_half_siblings',
                   'child_already_inherited')


@dataclass(frozen=True)
class Fact:
    """One question the law asks about one estate. `person` is None for the first estate and the later
    estate's deceased id for a later one; a `CHILD_QUESTIONS` question names the dead child."""
    question: str
    person: Optional[str]
    options: Tuple[object, ...]


def options_of(question):
    return CHOICES.get(question, YES_NO)


def passing_answer(question):
    """The answer that refuses nothing."""
    return CHOICES[question][0] if question in CHOICES else False


def asked_questions(rule_set):
    """The questions this rule set asks of every estate, in order."""
    settings = rule_set.settings
    asked = []
    for question in FACT_QUESTIONS:
        mode = settings.get(question)
        if question == 'died_before_law':
            if 'applies_from' in settings:
                asked.append(question)
        elif mode not in (None, 'not_asked'):
            asked.append(question)
    return tuple(asked)


def asked_facts(family, rule_set):
    """Every Fact asked of the family, estate by estate."""
    questions = asked_questions(rule_set)
    return tuple(Fact(question, None if estate.order == 1 else estate.deceased, options_of(question))
                 for estate in family.estates for question in questions
                 # a later death comes after the first one, so the first estate's answer covers it
                 if estate.order == 1 or question != 'died_before_law')


def _same(value, option):
    # `True == 1`: only a real bool answers a yes/no question.
    return type(value) is type(option) and value == option


def valid_answer(family, fact):
    """The stored answer for a Fact, or None when there is none or it is outside the options."""
    for answer in family.answers:
        if answer.question == fact.question and answer.person == fact.person:
            for option in fact.options:
                if _same(answer.value, option):
                    return option
    return None


def answered(family, fact):
    """Whether a valid answer exists (a `False` answer counts)."""
    for answer in family.answers:
        if answer.question == fact.question and answer.person == fact.person:
            if any(_same(answer.value, option) for option in fact.options):
                return True
    return False


def facts_refusal(family, rule_set):
    """The refusal reason of the estates' facts, or None (`refusal_of`)."""
    return refusal_of(family, asked_facts(family, rule_set))


def refusal_of(family, facts):
    """The refusal reason of these facts, or None. The first answer that refuses decides; otherwise a
    missing answer gives `facts_required`."""
    missing = False
    for fact in facts:
        if not answered(family, fact):
            missing = True
            continue
        reason = ANSWER_REFUSALS.get((fact.question, valid_answer(family, fact)))
        if reason is not None:
            return reason
    return 'facts_required' if missing else None
