"""The one ordered list of Contact topics. Append a topic here (code and gettext label) and validation and the
topics endpoint accept it; no model, migration or view changes. Codes are stable snake_case and never reused."""
from django.utils.translation import gettext_lazy as _

TOPICS = (
    {'code': 'question_about_result', 'label': _('Question about my result')},
    {'code': 'api_access', 'label': _('API access')},
    {'code': 'something_else', 'label': _('Something else')},
)


def codes():
    return [topic['code'] for topic in TOPICS]


def listing():
    """The topics as the endpoint sends them, labelled in the active language."""
    return [{'code': topic['code'], 'label': str(topic['label'])} for topic in TOPICS]
