"""The one Case command service.

Every input mutation of the session Case goes through `execute`. The caller has already taken the
session row lock (CaseWriteLockMiddleware), so the checks and the write below see one Case. A
command checks the Case id and `expected_revision`, runs on a copy-protected session, and on
success bumps the revision by exactly one. On any failure the stored Case, its revision and its
`changed_at` are put back byte for byte. This module is the only place that bumps a revision.

Names and amounts are never logged here.
"""
import copy
import json

from django.conf import settings
from django.db import connection, transaction
from django.utils import timezone, translation

from api import anonymous_case
from api.models import SavedCase
from api.snapshots import SnapshotError, decode
from engine.queries import delete_impact
from calc.adapters import family_from_session, session_currency
from metrics.record import record
from public_api import prefill


class Conflict(Exception):
    """The Case is no longer the one the caller meant (another id or another revision)."""

    def __init__(self, case):
        super().__init__('That case is no longer the current one.')
        # The case was read without the browser-only extras; the reply carries the full one.
        self.case = anonymous_case.decorate_case(case)


class InvalidRevision(Exception):
    """expected_revision is missing or is not an integer."""


class CascadeUnconfirmed(Exception):
    """The command would drop other people or estates and the caller has not confirmed it."""

    def __init__(self, impact, case):
        super().__init__('The change needs confirmation.')
        self.impact = impact
        self.case = anonymous_case.decorate_case(case)


class OverCapacity(Exception):
    """The command would put more than MAX_HEIRS Heirs into a layer."""


class InvalidInput(Exception):
    """A bulk item broke a rule. `errors` maps the item index (a string) to its field errors."""

    def __init__(self, errors):
        super().__init__('Invalid input.')
        self.errors = errors


class InvalidSnapshot(Exception):
    """A restore snapshot is not exactly what the Case would export."""


class CaseExists(Exception):
    """A live Case that is not fully saved would be replaced and the visitor has not agreed to lose this one.
    `case_id` and `revision` are None when the stored Case cannot be read."""

    def __init__(self, case_id, revision):
        super().__init__('A case already exists.')
        self.case_id = case_id
        self.revision = revision


def valid_revision(value):
    return type(value) is int and value >= 1


def _restore(request, backup):
    if request.session.get(anonymous_case.SESSION_KEY) != backup:
        request.session[anonymous_case.SESSION_KEY] = backup


def execute(request, command, *, case_id, expected_revision, run, impact=None, confirm=False):
    """Run one command against the live Case and return the whole Case at its new revision.

    Returns None when there is no live Case (none, or an expired guest Case). `run()` mutates the
    session through `anonymous_case`; `impact(case)` returns {'persons': [...], 'estates': [...]}
    or None, and a non-empty impact needs `confirm`. Raises Conflict, InvalidRevision,
    CascadeUnconfirmed, or whatever `run` raises, after the stored Case has been restored.
    """
    # Read once without the browser-only extras: a refusal decorates the case it carries, and a write
    # decorates once, on the way out.
    current = anonymous_case.get(request, decorate=False)
    if current is None:
        return None
    if case_id is not None and case_id != current['id']:
        raise Conflict(current)
    if not valid_revision(expected_revision):
        raise InvalidRevision()
    if expected_revision != current['revision']:
        raise Conflict(current)
    backup = copy.deepcopy(request.session.get(anonymous_case.SESSION_KEY))
    request._in_command = True
    request._command_case = current
    try:
        if impact is not None and not confirm:
            found = impact(current)
            if found and (found['persons'] or found['estates']):
                raise CascadeUnconfirmed(found, current)
        run()
        stored = dict(request.session[anonymous_case.SESSION_KEY])
        stored['revision'] = current['revision'] + 1
        stored['changed_at'] = timezone.now().isoformat()
        request.session[anonymous_case.SESSION_KEY] = stored
        request._in_command = False
        return anonymous_case.get(request)
    except BaseException:
        _restore(request, backup)
        raise
    finally:
        request._in_command = False
        request.__dict__.pop('_command_case', None)


# Impact

def _layer_order(case, row_id):
    for key, _, rows in anonymous_case._layers(case):
        if any(row['id'] == row_id for row in rows):
            return 1 if key is None else next(d['order'] for d in case['deaths'] if d['heir_id'] == key)
    return None


def remove_impact(case, heir_id):
    """What removing this row would drop besides the row's own person, from the engine."""
    rows = anonymous_case._rows(case)
    row = rows.get(heir_id)
    if case['deceased'] is None or (row is None and not any(
            p['id'] == heir_id for p in case.get('died_before', []))):
        return None
    person = anonymous_case._person(row) if row else heir_id
    # Removing a row drops its edges and nothing linked through them, so the impact ignores edges.
    family, _ = family_from_session({**case, 'edges': []})
    found = delete_impact(family, person, estate=_layer_order(case, heir_id))
    return {'persons': [p for p in found.persons if p != person], 'estates': list(found.estates)}


def unmark_impact(case, heir_id):
    """The people and later estates that un-marking a death would drop, by a before/after diff."""
    rows = anonymous_case._rows(case)
    person = anonymous_case._person(rows[heir_id]) if heir_id in rows else heir_id
    death = next((d for d in case['deaths'] if d['heir_id'] == person), None)
    if death is None:
        return None
    owner = {row_id: anonymous_case._person(row) for row_id, row in rows.items()}
    work = copy.deepcopy(case)
    target = next(d for d in work['deaths'] if d['heir_id'] == person)
    removed = {r['id'] for r in target['heirs']}
    old = anonymous_case._rows(work)
    work['deaths'].remove(target)
    anonymous_case._remove_rows(work, removed, old)
    surviving = {owner[row_id] for row_id in anonymous_case._rows(work)}
    persons = sorted(set(owner.values()) - surviving)
    kept = {d['heir_id'] for d in case['deaths'] if d['heir_id'] in surviving}
    estates = sorted(d['order'] for d in case['deaths'] if d['heir_id'] != person and d['heir_id'] not in kept)
    return {'persons': persons, 'estates': estates}


# Bulk add and restore

def bulk_add(request, items, case_id, layer=None):
    """Add 1 to MAX_HEIRS rows to one layer, all or nothing. Raises OverCapacity or InvalidInput."""
    case = anonymous_case._live(request, case_id)
    if case is None:
        return None
    if not isinstance(items, list) or not items:
        raise InvalidInput({'heirs': {'heirs': 'invalid'}})
    if len(items) > anonymous_case.MAX_HEIRS:
        raise OverCapacity()
    if layer is not None and not isinstance(layer, str):
        raise anonymous_case.HeirNotFound(case)
    selected = next((entry for entry in anonymous_case._layers(case) if entry[0] == layer), None)
    if selected is None:
        raise anonymous_case.HeirNotFound(case)
    if len(selected[2]) + len(items) > anonymous_case.MAX_HEIRS:
        raise OverCapacity()
    errors = {}
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            errors[str(index)] = {'item': 'invalid'}
            continue
        try:
            anonymous_case._add_heir(
                case, {'relationship': item.get('relationship'), 'name': item.get('name')}, layer)
        except anonymous_case.FieldErrors as invalid:
            errors[str(index)] = invalid.errors
    if errors:
        raise InvalidInput(errors)
    return anonymous_case._store_case(request, case)


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True)


def restore(request, snapshot, case_id):
    """Replace the inputs with an exported snapshot, keeping the Case id, started_at and heir ids."""
    case = anonymous_case._live(request, case_id)
    if case is None:
        return None
    if not isinstance(snapshot, dict):
        raise InvalidSnapshot()
    try:
        value = anonymous_case.read_snapshot(snapshot, case['id'], case['started_at'], decorate=False,
                                             backfill=False)
        same = _canonical(anonymous_case.export_snapshot(value)) == _canonical(snapshot)
    except (TypeError, ValueError, KeyError):
        raise InvalidSnapshot()
    if not same:
        raise InvalidSnapshot()
    # Amounts finer than the snapshot's own currency would make the preview raise: refuse, writing nothing.
    errors = anonymous_case._precision_errors(value)
    if errors:
        raise anonymous_case.FieldErrors(errors)
    # An absent key means no lineage: replace, never merge with what the case holds.
    value.setdefault('died_before', [])
    try:
        return anonymous_case._store_case(request, value)
    except SnapshotError:
        # Lineage the snapshot writer in use cannot store: nothing was written.
        raise InvalidSnapshot()


# Prefilled links

def _fully_saved(request, current):
    """Whether My cases holds this working Case as it is now."""
    saved_id = anonymous_case.get_saved_link(request, current['id'])
    return (saved_id is not None and current['saved']['revision'] == current['revision']
            and request.user.is_authenticated
            # Another device may have saved over it since: then this working Case is the only copy of itself.
            and SavedCase.objects.filter(
                pk=saved_id, owner=request.user,
                revision=anonymous_case.get_saved_base_revision(request, current['id'])).exists())


def _ask_before_replacing(request, replace, case_id, revision):
    """Raise CaseExists unless there is no live Case, it is fully saved, or the visitor agreed to lose this one."""
    if anonymous_case.is_expired(request):
        return
    try:
        current = anonymous_case.get(request, decorate=False)
    except SnapshotError:
        current = {'id': None, 'revision': None}  # unreadable is not "no Case"
    else:
        if current is None or _fully_saved(request, current):
            return
    # The type too: JSON `true` equals 1.
    if not (replace and case_id == current['id'] and revision == current['revision']
            and type(revision) is type(current['revision'])):
        raise CaseExists(current['id'], current['revision'])


def _load_prefill(request, snapshot, locale):
    """Write the stored family as a new session Case, computed in `locale` with the currency of the answer."""
    stored = snapshot['family']['estate']['currency']
    with translation.override(locale):
        case = decode(2, snapshot, 'prefill', timezone.now().isoformat(), decorate=False)
        # An implicit currency re-defaults on read: keep the answer's code when the default no longer gives it.
        if stored and not stored['explicit'] and session_currency(case, locale)['code'] != stored['code']:
            case['currency'] = {'code': stored['code'], 'explicit': True}
        anonymous_case.load_snapshot(request, anonymous_case.export_snapshot(case))
    value = dict(request.session[anonymous_case.SESSION_KEY])
    value['revision'] = anonymous_case.revision_of(value) + 1
    value['changed_at'] = timezone.now().isoformat()
    request.session[anonymous_case.SESSION_KEY] = value


def redeem(request, token, answer, replace=False, case_id=None, revision=None):
    """Spend a prefill token on a new session Case and return `answer(case, locale)`, made in the stored Locale.

    One transaction, with or without a session cookie: claim the token, write and save the Case, delete the
    payload, build the answer. Raises prefill.Unusable or CaseExists; on any failure the previous Case, its saved link and the token
    are as they were. A lock waited for too long raises OperationalError.
    """
    session = request.session
    backup, modified = None, session.modified
    try:
        with transaction.atomic():
            if connection.vendor == 'postgresql':
                with connection.cursor() as cursor:
                    cursor.execute(f"SET LOCAL lock_timeout = '{int(settings.CASE_LOCK_TIMEOUT_MS)}ms'")
            row = prefill.claim(token)
            _ask_before_replacing(request, replace, case_id, revision)
            backup = copy.deepcopy(dict(session.items()))
            _load_prefill(request, row.family_and_basis, row.locale)
            first_open = row.opened_at is None
            prefill.consume(row)
            if first_open:
                record('prefill_opened', locale=row.locale, request=request)
            with translation.override(row.locale):
                shown = answer(anonymous_case.get(request), row.locale)
            # Last: the session row commits with the token, and nothing after it can fail short of the commit.
            session.save()
    except BaseException:
        if backup is not None:
            # SessionMiddleware would otherwise still save the Case that was not opened.
            session.clear()
            session.update(backup)
            session.modified = modified
        raise
    return shown
