"""Field validation for a Contact submission, and the signed form token."""
import re
import secrets
import time
import uuid
from urllib.parse import urlsplit

from django.conf import settings
from django.core import signing
from django.core.exceptions import ValidationError
from django.core.validators import validate_email

from i18n import published_codes
from support import topics

TOKEN_SALT = 'support.contact'
TOKEN_MAX_AGE = 24 * 3600
EMAIL_MAX = 254
CASE_LINK_MAX = 500
_CONTROL_RE = re.compile(r'[\x00-\x1f\x7f]')


def issue_form_token():
    # The issue time is carried with sub-second precision: the signer's own timestamp is whole seconds.
    return signing.TimestampSigner(salt=TOKEN_SALT).sign(f'{int(time.time() * 1000) / 1000:.3f}:{secrets.token_hex(8)}')


def form_token_ok(token):
    """True for a genuine token between SUPPORT_CONTACT_MIN_SECONDS and 24 hours old."""
    if not isinstance(token, str) or len(token) > 200:
        return False
    signer = signing.TimestampSigner(salt=TOKEN_SALT)
    try:
        value = signer.unsign(token, max_age=TOKEN_MAX_AGE)
        issued = float(value.split(':', 1)[0])
    except (signing.BadSignature, ValueError):
        return False
    return time.time() - issued >= settings.SUPPORT_CONTACT_MIN_SECONDS


def _storable(value):
    """False for text PostgreSQL cannot store: a NUL character or a lone surrogate."""
    if '\x00' in value:
        return False
    try:
        value.encode('utf-8')
    except UnicodeEncodeError:
        return False
    return True


def _text(data, name, errors, required=True):
    value = data.get(name)
    if value is None or value == '':
        if required:
            errors[name] = 'required'
        return ''
    if not isinstance(value, str) or not _storable(value):
        errors[name] = 'invalid'
        return ''
    return value


def validate(data):
    """Returns (cleaned, errors). `errors` maps a field to a code: required, invalid or too_long."""
    errors = {}
    topic = _text(data, 'topic', errors)
    if topic and topic not in topics.codes():
        errors['topic'] = 'invalid'
    message = _text(data, 'message', errors).strip()
    if 'message' not in errors:
        if not message:
            errors['message'] = 'required'
        elif len(message) > settings.SUPPORT_MESSAGE_MAX_CHARS:
            errors['message'] = 'too_long'
    email = _text(data, 'email', errors).strip()
    if not email and 'email' not in errors:
        errors['email'] = 'required'
    if email and 'email' not in errors:
        try:
            if len(email) > EMAIL_MAX or _CONTROL_RE.search(email):
                raise ValidationError('invalid')
            validate_email(email)
        except ValidationError:
            errors['email'] = 'invalid'
    locale = _text(data, 'locale', errors)
    if locale and locale not in published_codes():
        errors['locale'] = 'invalid'
    case_link = _text(data, 'case_link', errors, required=False).strip()
    if case_link and 'case_link' not in errors:
        if len(case_link) > CASE_LINK_MAX:
            errors['case_link'] = 'too_long'
        else:
            try:
                parts = urlsplit(case_link)
                valid = parts.scheme in ('http', 'https') and bool(parts.hostname) and not re.search(r'\s', case_link) \
                    and not _CONTROL_RE.search(case_link)
            except ValueError:
                valid = False
            if not valid:
                errors['case_link'] = 'invalid'
    key = None
    raw_key = _text(data, 'idempotency_key', errors)
    if raw_key and 'idempotency_key' not in errors:
        try:
            key = uuid.UUID(raw_key)
        except ValueError:
            errors['idempotency_key'] = 'invalid'
    cleaned = {'topic': topic, 'message': message, 'email': email, 'locale': locale, 'case_link': case_link,
               'idempotency_key': key}
    return cleaned, errors
