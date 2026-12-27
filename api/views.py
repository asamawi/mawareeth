import base64
import binascii
import gzip
import io
import json
import logging
import traceback
import unicodedata
import uuid
import zlib

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, OperationalError, connection, transaction
from django.db.models import F
from django.contrib.auth.decorators import login_not_required
from django.shortcuts import get_object_or_404
from django.utils import timezone, translation
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

import engine
from calc.adapters import family_from_session, session_currency
from api import anonymous_case, case_commands, invites, preview, sharing
from api.snapshots import (NAME_LIMIT, READ_VERSIONS, SnapshotError, currency_active, decode, default_name, encode_v2,
                           ensure_writable, grapheme_count, write_version, writer_content)
from engine.contracts import ContractError
from engine.contracts.basis import CompareBasis, CountryBasis, SchoolBasis, parse_basis
from presentation.countries import country_label
from presentation import format_date, format_datetime, format_money, minor_units
from presentation.money import PresentationError, currency_options
from presets import registry
from api.models import SavedCase, SavedCaseCreateRequest, ShareInvite, ShareLink
from api.permissions import CsrfProtectedWrites
from api.throttling import CasePreviewThrottle, CaseWriteThrottle, ShareInviteThrottle, ShareViewThrottle
from mawareeth.middleware import busy_response, is_lock_timeout
from metrics.record import record
from public_api import prefill
from reports.status import report_status

logger = logging.getLogger(__name__)

# The largest decompressed restore snapshot accepted: a 50-Heir Case is about 42 KB raw, so this is
# a generous ceiling that still stops a small `snapshot_gz` body from expanding without bound.
MAX_SNAPSHOT_BYTES = 2 * 1024 * 1024


class AskedLanguageMixin:
    """Activate the language the web app asks for (Accept-Language, ahead of a legacy language cookie).

    Only the case surface uses it: the Locale default of an implicit estate currency follows the page's
    Locale. Every other API view keeps the language the middleware chose."""

    def initial(self, request, *args, **kwargs):
        translation.activate(_asked_language(request))
        super().initial(request, *args, **kwargs)


@method_decorator(login_not_required, name='dispatch')
class ApiView(APIView):
    """Base for every API view: DRF permissions answer in JSON.

    LoginRequiredMiddleware runs first and would otherwise send anonymous API
    clients a redirect to the HTML login page. This opts out of it only; access
    is still decided by permission_classes, which default to IsAuthenticated.
    """

    def handle_exception(self, exc):
        if isinstance(exc, SnapshotError):
            return Response({'detail': 'This case version is unsupported.', 'code': exc.code}, status=422)
        return super().handle_exception(exc)


@method_decorator([ensure_csrf_cookie, never_cache], name='dispatch')
class SessionView(ApiView):
    """Tell the frontend whether this browser is logged in, and issue its CSRF cookie."""

    permission_classes = [AllowAny]

    def get(self, request):
        return Response({'authenticated': request.user.is_authenticated})


@method_decorator(never_cache, name='dispatch')
class CaseView(AskedLanguageMixin, ApiView):
    """Read or start the visitor's case, held in the session (no database case rows)."""

    permission_classes = [CsrfProtectedWrites]
    throttle_classes = [CaseWriteThrottle]

    def get(self, request):
        case = anonymous_case.get(request)
        if case is None and anonymous_case.is_expired(request):
            return Response({'case': None, 'code': 'expired'})
        return Response({'case': _with_snapshot(case)})

    def post(self, request):
        data = request.data if isinstance(request.data, dict) else {}
        replace = data.get('replace') is True
        try:
            existing = anonymous_case.get(request)
        except SnapshotError as error:
            if not replace:
                raise
            stored = request.session.get(anonymous_case.SESSION_KEY, {})
            stored_id = stored.get('id') if isinstance(stored, dict) else None
            meant = data.get('case_id')
            if isinstance(meant, str) and meant != stored_id:
                return Response(
                    {'detail': 'That case is no longer the current one.', 'code': error.code},
                    status=status.HTTP_409_CONFLICT)
            existing = None
        # A tab confirming "start over" names the case it showed; replacing a newer one is refused.
        meant = data.get('case_id')
        if existing and replace and isinstance(meant, str) and meant != existing['id']:
            return conflict_response(existing)
        # A tab that names the revision it showed must still be looking at that revision.
        if 'expected_revision' in data and not case_commands.valid_revision(data['expected_revision']):
            return Response(
                {'error': 'invalid_revision', 'detail': 'expected_revision must be an integer.'},
                status=status.HTTP_400_BAD_REQUEST)
        if existing and 'expected_revision' in data and data['expected_revision'] != existing['revision']:
            return conflict_response(existing)
        if existing and not replace:
            return Response(
                {'detail': 'A case already exists.', 'case': _with_snapshot(existing)},
                status=status.HTTP_409_CONFLICT)
        started = anonymous_case.start(request)
        response = Response({'case': _with_snapshot(started)}, status=status.HTTP_201_CREATED)
        record('case_started', locale=_asked_language(request), request=request, case_id=started['id'])
        return response

    def patch(self, request):
        data = request.data
        if not isinstance(data, dict):
            return Response({'detail': 'Expected a JSON object.'}, status=status.HTTP_400_BAD_REQUEST)
        case_id = data.get('case_id')
        if case_id is not None and not isinstance(case_id, str):
            return Response({'detail': 'case_id must be a string.'}, status=status.HTTP_400_BAD_REQUEST)
        if 'dismiss_bequest_prompt' in data:
            if any(key in data for key in ('answer', 'basis', 'madhab', 'offset')) or data['dismiss_bequest_prompt'] is not True:
                return Response({'detail': 'Send the dismissal on its own, as true.'}, status=status.HTTP_400_BAD_REQUEST)
            return self._dismiss_bequest_prompt(request, data, case_id)
        if 'offset' in data:
            if any(key in data for key in ('answer', 'basis', 'madhab')):
                return Response({'detail': 'Send an offset on its own.'}, status=status.HTTP_400_BAD_REQUEST)
            return self._set_offset(request, data, case_id)
        if 'answer' in data and 'basis' in data:
            return Response({'detail': 'Send a basis or an answer, not both.', 'code': 'invalid_basis'},
                            status=status.HTTP_400_BAD_REQUEST)
        if 'basis' in data:
            if 'madhab' in data:
                return Response({'detail': 'Send a madhab or a basis, not both.', 'code': 'invalid_basis'},
                                status=status.HTTP_400_BAD_REQUEST)
            return self._set_basis(request, data, case_id)
        if 'answer' in data:
            if 'madhab' in data:
                return Response({'detail': 'Send a madhab or an answer, not both.'}, status=status.HTTP_400_BAD_REQUEST)
            return self._set_answer(request, data, case_id)
        madhab = data.get('madhab')
        if not isinstance(madhab, str) or madhab not in anonymous_case.MADHABS:
            return Response({'detail': 'Unknown madhab.'}, status=status.HTTP_400_BAD_REQUEST)
        response = respond_to_command(
            request, 'set_basis', data, case_id,
            lambda: anonymous_case.set_madhab(request, madhab, case_id))
        if response.status_code == status.HTTP_200_OK:
            record('basis_chosen', locale=_asked_language(request), request=request,
                   basis_kind='school', basis_id=madhab)
        return response

    def _set_answer(self, request, data, case_id):
        """The `set_answer` command: one Country fact answer, stored or cleared. The value is never logged."""
        body = data['answer']

        def run():
            keys = {'question', 'person', 'value'}
            if not isinstance(body, dict):
                raise anonymous_case.FieldErrors({'answer': 'invalid'})
            # The date of death question alone says which date it named; a missing one is refused as `date`.
            if body.get('question') == 'died_before_law':
                keys |= {'date'} & set(body)
            if set(body) != keys:
                raise anonymous_case.FieldErrors({'answer': 'invalid'})
            return anonymous_case.set_answer(request, body['question'], body['person'], body['value'], case_id,
                                             date=body.get('date'))

        return respond_to_command(request, 'set_answer', data, case_id, run)

    def _dismiss_bequest_prompt(self, request, data, case_id):
        """The `dismiss_bequest_prompt` command: store the set of laws the prompt lists now. Logs no family data."""
        def offered(case):
            return [{'preset_id': c['preset_id'], 'preset_version': c['preset_version']}
                    for c in preview.served_bequest_choices(case)]

        return respond_to_command(
            request, 'dismiss_bequest_prompt', data, case_id,
            lambda: anonymous_case.dismiss_bequest_prompt(request, offered, case_id))

    def _set_offset(self, request, data, case_id):
        """The `set_offset` command: one gift or voluntary-bequest amount, stored or cleared (null). The amount
        is never logged."""
        body = data['offset']

        def asked_of(case):
            item = preview._resolved(case)
            if item is None:
                return set()
            family, _currency = family_from_session(case, names=False)
            return {(fact.kind, fact.person) for fact in engine.offset_questions(family, item.rule_set)}

        def run():
            if not isinstance(body, dict) or set(body) != {'kind', 'person', 'amount'}:
                raise anonymous_case.FieldErrors({'offset': 'invalid'})
            return anonymous_case.set_offset(request, body['kind'], body['person'], body['amount'], asked_of, case_id)

        return respond_to_command(request, 'set_offset', data, case_id, run)

    def _set_basis(self, request, data, case_id):
        """The `set_basis` command with a Basis body: compare, a School, or a live Country version."""
        try:
            basis = parse_basis(data['basis'])
        except ContractError:
            return Response({'detail': 'Unknown basis.', 'code': 'invalid_basis'}, status=status.HTTP_400_BAD_REQUEST)
        if isinstance(basis, SchoolBasis) and basis.school not in anonymous_case.MADHABS:
            return Response({'detail': 'Unknown madhab.'}, status=status.HTTP_400_BAD_REQUEST)
        if isinstance(basis, CountryBasis):
            try:
                registry.resolve(basis.preset_id, basis.preset_version)
            except ContractError:
                return Response({'detail': 'That country law is not available.', 'code': 'preset_unavailable'},
                                status=status.HTTP_400_BAD_REQUEST)
        response = respond_to_command(
            request, 'set_basis', data, case_id, lambda: anonymous_case.set_basis(request, basis, case_id))
        if response.status_code == status.HTTP_200_OK:
            kind, ident = ((basis.kind, '') if isinstance(basis, CompareBasis) else
                           (basis.kind, basis.school if isinstance(basis, SchoolBasis) else basis.preset_id))
            record('basis_chosen', locale=_asked_language(request), request=request, basis_kind=kind, basis_id=ident)
        return response


@method_decorator(never_cache, name='dispatch')
class PresetsView(ApiView):
    """The live Country choices from the registry, named in the asked Locale. Reads and writes nothing else."""

    permission_classes = [AllowAny]

    def get(self, request):
        locale = _asked_language(request)
        try:
            choices = []
            for item in registry.choices():
                name, version_label = country_label(item.id, item.version, locale)
                choices.append({'preset_id': item.id, 'preset_version': item.version, 'name': name,
                                'version_label': version_label, 'beta': item.beta})
        except Exception as error:
            logger.error('Country choices failed: %s\n%s', type(error).__name__,
                         ''.join(traceback.format_tb(error.__traceback__)))
            return Response({'detail': 'The country laws are unavailable.'}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        return Response({'choices': choices})


@method_decorator(never_cache, name='dispatch')
class PublicApiSettingsView(ApiView):
    """The public API's free limit, for the page that explains it (`/{locale}/api/`).

    The web export is built before this setting exists, so the page reads it when viewed. Configuration only: no
    session, database query, admission or event count, so reading it never spends the visitor's free limit."""

    sessionless = True  # see public_api.middleware
    http_method_names = ['get']
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({'free_per_ip_per_hour': settings.PUBLIC_API_FREE_PER_IP_PER_HOUR})


@method_decorator(never_cache, name='dispatch')
class CaseWriteView(AskedLanguageMixin, ApiView):
    """Base for the interview writes: each needs the case_id and answers with the whole case."""

    permission_classes = [CsrfProtectedWrites]
    throttle_classes = [CaseWriteThrottle]

    def write(self, request, command, action, success=status.HTTP_200_OK, data=None, impact=None):
        """Run `action(data, case_id)` as the command `command` and answer with the whole case.

        `data` replaces the request body for a write that carries its input elsewhere. `impact`
        is `impact(case, data)` for a command that can drop other people.
        """
        data = request.data if data is None else data
        if not isinstance(data, dict):
            return Response({'detail': 'Expected a JSON object.'}, status=status.HTTP_400_BAD_REQUEST)
        case_id = data.get('case_id')
        if not isinstance(case_id, str) or not case_id:
            return Response({'detail': 'case_id is required.'}, status=status.HTTP_400_BAD_REQUEST)
        return respond_to_command(
            request, command, data, case_id, lambda: action(data, case_id), success=success,
            impact=None if impact is None else (lambda case: impact(case, data)))


def _with_snapshot(case):
    """The live case for a response, with the server's own export as `snapshot` (never stored)."""
    if case is None:
        return None
    return {**case, 'snapshot': anonymous_case.export_snapshot(case), **_currency_fields(case)}


def _currency_fields(case):
    """The effective estate currency of a case ({'code', 'explicit'}), whether the chooser is on, and the options."""
    locale = translation.get_language() or 'en'
    currency = session_currency(case, locale)
    fields = {'currency': currency, 'currency_choice': currency_active()}
    if fields['currency_choice']:
        fields['currency_options'] = currency_options(locale)
    estate = (case.get('deceased') or {}).get('estate')
    if estate is not None:
        try:
            fields['estate_text'] = format_money(minor_units(str(estate), currency['code']), currency['code'], locale)
        except PresentationError:
            pass
    return fields


def conflict_response(case):
    return Response(
        {'error': 'conflict', 'detail': 'That case is no longer the current one.', 'case': _with_snapshot(case)},
        status=status.HTTP_409_CONFLICT)


def respond_to_command(request, command, data, case_id, run, success=status.HTTP_200_OK, impact=None):
    """Run one case command through the service and map its outcomes to responses."""
    try:
        case = case_commands.execute(
            request, command, case_id=case_id, expected_revision=data.get('expected_revision'),
            run=run, impact=impact, confirm=data.get('confirm_cascade') is True)
    except anonymous_case.FieldErrors as invalid:
        return Response(
            {'detail': 'Invalid input.', 'errors': invalid.errors,
             **({'questions': invalid.questions} if invalid.questions is not None else {})},
            status=status.HTTP_400_BAD_REQUEST)
    except anonymous_case.StaleCase as stale:
        return conflict_response(stale.case)
    except case_commands.Conflict as conflict:
        return conflict_response(conflict.case)
    except case_commands.InvalidRevision:
        return Response(
            {'error': 'invalid_revision', 'detail': 'expected_revision must be an integer.'},
            status=status.HTTP_400_BAD_REQUEST)
    except case_commands.CascadeUnconfirmed as unconfirmed:
        # Raised only at the id and revision the browser sent, so it already holds this case and its
        # Undo snapshot: the snapshot is left out (about 5.5 KB gzipped on a two-later-death case, the
        # one write the capacity gate's delete action still missed its budget on).
        return Response(
            {'error': 'cascade_unconfirmed', 'detail': 'This change needs confirmation.',
             'impact': unconfirmed.impact, 'case': {**unconfirmed.case, **_currency_fields(unconfirmed.case)}},
            status=status.HTTP_409_CONFLICT)
    except case_commands.OverCapacity:
        return Response(
            {'error': 'over_capacity',
             'detail': f'A layer holds at most {anonymous_case.MAX_HEIRS} heirs.'},
            status=status.HTTP_400_BAD_REQUEST)
    except case_commands.InvalidInput as invalid:
        return Response(
            {'error': 'invalid_input', 'detail': 'Invalid input.', 'errors': invalid.errors},
            status=status.HTTP_400_BAD_REQUEST)
    except case_commands.InvalidSnapshot:
        return Response(
            {'error': 'invalid_snapshot', 'detail': 'That snapshot cannot be restored.'},
            status=status.HTTP_400_BAD_REQUEST)
    except anonymous_case.PromptNotShown:
        return Response({'detail': 'There is no prompt to dismiss.', 'code': 'prompt_not_shown'},
                        status=status.HTTP_400_BAD_REQUEST)
    except anonymous_case.HeirNotFound as missing:
        return Response(
            {'detail': 'That heir no longer exists.', 'case': _with_snapshot(missing.case)},
            status=status.HTTP_404_NOT_FOUND)
    if case is None:
        return no_case_response(request)
    return Response({'case': _with_snapshot(case)}, status=success)


def no_case_response(request):
    body = {'detail': 'There is no current case.', 'case': None}
    if anonymous_case.is_expired(request):
        body['code'] = 'expired'
    return Response(body, status=status.HTTP_404_NOT_FOUND)


def _query_data(request):
    """The body of a DELETE, which carries its input in the query string."""
    params = request.query_params
    revision = params.get('expected_revision')
    if revision is not None and revision.isascii() and revision.isdigit():
        revision = int(revision)
    return {
        'case_id': params.get('case_id'),
        'expected_revision': revision,
        'confirm_cascade': params.get('confirm_cascade') == 'true',
    }


class DeceasedView(CaseWriteView):
    """Store the deceased on the visitor's case."""

    def put(self, request):
        return self.write(
            request, 'set_deceased', lambda data, case_id: anonymous_case.set_deceased(request, data, case_id))


class HeirsView(CaseWriteView):
    """Add an heir to the visitor's case."""

    def post(self, request):
        return self.write(
            request, 'add_heir', lambda data, case_id: anonymous_case.add_heir(request, data, case_id),
            success=status.HTTP_201_CREATED)


class BulkHeirsView(CaseWriteView):
    """Add many heirs to one layer, all or nothing."""

    def post(self, request):
        return self.write(
            request, 'bulk_add', lambda data, case_id: case_commands.bulk_add(
                request, data.get('heirs'), case_id, data.get('layer')),
            success=status.HTTP_201_CREATED)


class RestoreView(CaseWriteView):
    """Replace the inputs with a snapshot the case exported."""

    def post(self, request):
        return self.write(
            request, 'restore', lambda data, case_id: case_commands.restore(
                request, _restore_snapshot(data), case_id))


def _restore_snapshot(data):
    """The snapshot to restore: the gzipped+base64 `snapshot_gz` when sent (a smaller Undo
    request), else the plain `snapshot`. A malformed `snapshot_gz` reads as no snapshot, so the
    command refuses it as an invalid snapshot rather than restoring the wrong Case. The decompressed
    size is capped at MAX_SNAPSHOT_BYTES so a small compressed body cannot expand to exhaust memory."""
    if 'snapshot_gz' in data:
        try:
            packed = base64.b64decode(data['snapshot_gz'], validate=True)
            with gzip.GzipFile(fileobj=io.BytesIO(packed)) as stream:
                raw = stream.read(MAX_SNAPSHOT_BYTES + 1)
            if len(raw) > MAX_SNAPSHOT_BYTES:
                return None
            value = json.loads(raw)
        except (ValueError, TypeError, binascii.Error, gzip.BadGzipFile, EOFError, zlib.error,
                json.JSONDecodeError):
            return None
        return value if isinstance(value, dict) else None
    return data.get('snapshot')


class HeirView(CaseWriteView):
    """Edit or remove one heir."""

    def put(self, request, heir_id):
        return self.write(
            request, 'edit_heir', lambda data, case_id: anonymous_case.update_heir(request, heir_id, data, case_id))

    def delete(self, request, heir_id):
        # Intermediaries may drop a DELETE body, so the case id travels in the query string.
        return self.write(
            request, 'remove_heir', lambda data, case_id: anonymous_case.remove_heir(request, heir_id, case_id),
            data=_query_data(request), impact=lambda case, data: case_commands.remove_impact(case, heir_id))


class NotFoundView(ApiView):
    """Answer unknown /api/v1/ paths in JSON instead of Django's HTML 404 page."""

    permission_classes = [AllowAny]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        raise NotFound()


def _date_texts(request, **values):
    """`<field>_text` for each given instant: `updated_at` as a datetime, every other field as a date,
    both formatted once here in the asked Locale (UTC, the Locale's own digits)."""
    locale = _asked_language(request)
    return {f'{name}_text': (format_datetime if name == 'updated_at' else format_date)(value, locale)
            for name, value in values.items()}


def _asked_language(request):
    """The language the client asks for in Accept-Language, ahead of a language cookie.

    The web app sends its page's locale here, and a cookie left by the legacy pages must not
    override it. Falls back to the language the middleware chose."""
    for code, _quality in translation.trans_real.parse_accept_lang_header(
            request.headers.get('Accept-Language', '')):
        try:
            return translation.get_supported_language_variant(code)
        except LookupError:
            continue
    return translation.get_language()


@method_decorator(never_cache, name='dispatch')
class PreviewView(AskedLanguageMixin, ApiView):
    """The shares of the visitor's case under its school, from the engine. Writes nothing.

    It reads the session and never touches it, so it does not refresh the expiry.
    """

    permission_classes = [AllowAny]
    throttle_classes = [CasePreviewThrottle]

    def get(self, request):
        case_id = request.query_params.get('case_id')
        if not case_id:
            return Response({'detail': 'case_id is required.'}, status=status.HTTP_400_BAD_REQUEST)
        # The shares need only the inputs: no options, candidates or placement.
        case = anonymous_case.get(request, decorate=False)
        if case is None:
            return no_case_response(request)
        if case['id'] != case_id:
            return Response(
                {'detail': 'That case is no longer the current one.',
                 'case': _with_snapshot(anonymous_case.decorate_case(case))},
                status=status.HTTP_409_CONFLICT)
        try:
            with translation.override(_asked_language(request)):
                body = {**preview.preview(case), 'revision': case['revision']}
        except Exception as error:
            # The kind of error and where it came from, never its message or locals: the case
            # holds names and amounts.
            logger.error(
                'Share preview failed: %s\n%s', type(error).__name__,
                ''.join(traceback.format_tb(error.__traceback__)))
            return Response({'detail': 'The preview is unavailable.'}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        response = Response(body)
        if body.get('status') == 'available':
            locale = _asked_language(request)
            record('first_preview_with_shares', locale=locale, request=request, case_id=case['id'])
            record('locale_used', locale=locale, request=request, case_id=case['id'])
            if request.query_params.get('view') == 'results':
                record('full_results_opened', locale=locale, request=request)
        return response


class DeathsView(CaseWriteView):
    def post(self, request):
        return self.write(request, 'mark_death', lambda data, case_id: anonymous_case.mark_deceased(
            request, data.get('heir_id'), data.get('first'), case_id,
            relatives=data.get('relatives'), shared_father=data.get('shared_father'),
            empty=data.get('empty', anonymous_case._UNSET),
            companions_given='relatives' in data or 'shared_father' in data), success=status.HTTP_201_CREATED)


class DeathView(CaseWriteView):
    def delete(self, request, heir_id):
        return self.write(request, 'unmark_death', lambda data, case_id: anonymous_case.unmark_deceased(
            request, heir_id, case_id), data=_query_data(request),
            impact=lambda case, data: case_commands.unmark_impact(case, heir_id))


@method_decorator(never_cache, name='dispatch')
class SavedCasesView(AskedLanguageMixin, ApiView):
    def get(self, request):
        # Only rows this version can open are listed, so one malformed row cannot break the list.
        rows = SavedCase.objects.filter(owner=request.user, schema_version__in=READ_VERSIONS).order_by('-updated_at', '-pk')
        cases = []
        locale = _asked_language(request)
        for row in rows:
            try:
                case = decode(row.schema_version, row.snapshot, str(row.pk), row.updated_at.isoformat())
            except SnapshotError:
                continue
            pin = case.get('country')
            country = None
            if pin:
                version_label = country_label(pin['preset_id'], pin['preset_version'], locale)[1]
                country = {'preset_id': pin['preset_id'], 'preset_version': pin['preset_version'], 'version_label': version_label}
            cases.append({'id': row.pk, 'name': row.name, 'updated_at': row.updated_at, **_date_texts(request, updated_at=row.updated_at), 'revision': row.revision, 'madhab': case['madhab'],
                          'country': country, 'heir_count': len(case['heirs']), 'status': report_status(case)})
        return Response({'cases': cases})

    def post(self, request):
        data = request.data
        if not isinstance(data, dict) or not isinstance(data.get('case_id'), str) or not data['case_id']:
            return Response({'detail': 'case_id is required.'}, status=400)
        name, refused = _parse_name(data)
        if refused is not None:
            return refused
        case = anonymous_case.get(request)
        if case is not None and case['id'] != data['case_id']:
            return Response({'detail': 'That case is no longer the current one.'}, status=409)
        if case is None and anonymous_case.is_expired(request):
            return no_case_response(request)
        snapshot, version, refused = _prepare_save(case)
        if refused is not None:
            return refused
        try:
            # A savepoint: a lock timeout must not leave the request's transaction aborted.
            with transaction.atomic():
                row = (SavedCase.objects.select_for_update()
                       .filter(owner=request.user, pk=anonymous_case.get_saved_link(request, case['id'])).first())
                created = row is None
                if created:
                    row = SavedCase(owner=request.user)
                elif row.revision != anonymous_case.get_saved_base_revision(request, case['id']):
                    return Response(_conflict_body(case, row), status=409)
                row.snapshot = snapshot
                row.schema_version = version
                if not created:
                    # Atomic under the row lock, in the same save.
                    row.revision = F('revision') + 1
                row.save()
                if created:
                    # A first Save that sent a name speaks the visitor's Locale; one that sent none (Share) keeps the site language.
                    row.name = name or default_name(row.created_at, _asked_language(request) if name is not None else None)
                    SavedCase.objects.filter(pk=row.pk).update(name=row.name)
                if not created:
                    row.refresh_from_db(fields=['revision'])
        except OperationalError as error:
            if is_lock_timeout(error):
                return busy_response()
            raise
        anonymous_case.set_saved_link(request, case['id'], row.pk, row.revision, case['revision'])
        record('case_saved', locale=_asked_language(request), request=request)
        return Response({'id': row.pk, 'name': row.name, 'updated_at': row.updated_at, **_date_texts(request, updated_at=row.updated_at), 'revision': row.revision},
                        status=201 if created else 200)


def _parse_name(data):
    """The trimmed name from a save body (None when absent) and a 400 Response when it is refused."""
    if 'name' not in data:
        return None, None
    value = data['name']
    if not isinstance(value, str) or '\x00' in value or any(unicodedata.category(char) == 'Cs' for char in value):
        return None, Response({'detail': 'Invalid input.', 'errors': {'name': 'invalid'}}, status=400)
    name = value.strip()
    if grapheme_count(name) > NAME_LIMIT:
        return None, Response({'detail': 'Invalid input.', 'errors': {'name': 'too_long'}}, status=400)
    return name, None


def _prepare_save(case):
    """What both save routes check before writing: (snapshot to store, schema version, None), or a refusal.

    The case is exported once and encoded once; never pass an encoded snapshot back to encode_v2."""
    if case is None or not case['deceased'] or not case['heirs']:
        return None, None, Response({'detail': 'Complete the case before saving.', 'code': 'case_incomplete'}, status=400)
    version = write_version()
    snapshot = anonymous_case.export_snapshot(case)
    if 'bequest_prompt_dismissal' not in writer_content()[1]:
        # A writer the rollback image may not read for it drops the dismissal: the prompt simply shows again.
        snapshot.pop('bequest_prompt_dismissed', None)
    try:
        ensure_writable(snapshot, persist=True)
        if version == 2:
            snapshot = encode_v2(snapshot)
            decode(2, snapshot, 'snapshot', '')
    except (PresentationError, ContractError, SnapshotError, ValueError, KeyError):
        return None, None, Response({'detail': 'The case cannot be saved.', 'code': 'unsupported_content'}, status=400)
    if not case['madhab'] and not case.get('country'):
        # No school is saveable only while all four Sunni schools give the same result.
        try:
            needs_school = preview.preview(case, offer_prompt=False)['status'] == 'choose_school'
        except Exception as error:
            logger.error('Save comparison failed: %s\n%s', type(error).__name__,
                         ''.join(traceback.format_tb(error.__traceback__)))
            return None, None, Response({'detail': 'The case cannot be saved right now.'}, status=503)
        if needs_school:
            return None, None, Response(
                {'detail': 'Choose a school of law before saving.', 'code': 'school_required'}, status=400)
    return snapshot, version, None


def _conflict_body(case, row):
    """The save conflict answer: the stored row (the owner's own) and the working copy it was shown against."""
    return {'error': 'conflict', 'code': 'saved_case_conflict',
            'detail': 'This saved case changed since it was opened.', 'revision': row.revision,
            'saved_id': row.pk, 'saved_name': row.name,
            'working_case_id': case['id'], 'working_revision': case['revision']}


def _stored_pin(row):
    """The Country pin of a stored row as the session case holds it, None for no pin or an unreadable row."""
    try:
        return decode(row.schema_version, row.snapshot, str(row.pk), '', decorate=False, backfill=False).get('country')
    except SnapshotError:
        return None


def _autosave_unavailable():
    return Response({'code': 'saved_case_unavailable', 'detail': 'This saved case is no longer available.'}, status=404)


@method_decorator(never_cache, name='dispatch')
class SavedCaseAutosaveView(AskedLanguageMixin, ApiView):
    """Update the linked, owned Saved case from the working copy. Update-only: it never creates a row.

    Runs inside the request's session lock (CaseWriteLockMiddleware holds it for saved-cases writes)."""

    def post(self, request):
        data = request.data
        if not isinstance(data, dict):
            return Response({'detail': 'Expected a JSON object.'}, status=400)
        case_id, revision = data.get('case_id'), data.get('case_revision')
        if not isinstance(case_id, str) or not case_id or not case_commands.valid_revision(revision):
            return Response({'detail': 'case_id and case_revision are required.'}, status=400)
        try:
            case = anonymous_case.get(request)
        except SnapshotError as error:
            return Response({'detail': 'The current case cannot be read.', 'code': error.code}, status=422)
        saved_id = anonymous_case.get_saved_link(request, case_id) if case is not None and case['id'] == case_id else None
        if saved_id is None:
            return _autosave_unavailable()
        if case['revision'] != revision:
            return Response({'code': 'case_revision_stale', 'detail': 'The case changed.',
                             'case_revision': case['revision']}, status=409)
        snapshot, version, refused = _prepare_save(case)
        if refused is not None:
            return refused
        try:
            with transaction.atomic():
                row = SavedCase.objects.select_for_update().filter(owner=request.user, pk=saved_id).first()
                if row is None:
                    return _autosave_unavailable()
                if row.revision != anonymous_case.get_saved_base_revision(request, case['id']):
                    return Response(_conflict_body(case, row), status=409)
                if _stored_pin(row) != case.get('country'):
                    # Only an explicit Save moves a pin (AD-20): the whole autosave waits for it.
                    return Response({'code': 'pin_changed', 'detail': 'The country law version changed. Save to keep it.'},
                                    status=409)
                row.snapshot = snapshot
                row.schema_version = version
                row.revision = F('revision') + 1
                row.save()
                row.refresh_from_db(fields=['revision'])
        except OperationalError as error:
            if is_lock_timeout(error):
                return busy_response()
            raise
        anonymous_case.set_saved_link(request, case['id'], row.pk, row.revision, case['revision'])
        return Response({'id': row.pk, 'name': row.name, 'updated_at': row.updated_at, **_date_texts(request, updated_at=row.updated_at), 'revision': row.revision,
                         'case_revision': case['revision']})


@method_decorator(never_cache, name='dispatch')
class SavedCaseCreateView(AskedLanguageMixin, ApiView):
    """Save the working copy as a new Saved case after a save conflict. Create-only: it never updates a row.

    Runs inside the request's session lock (CaseWriteLockMiddleware holds it for saved-cases writes)."""

    def post(self, request):
        data = request.data
        if not isinstance(data, dict):
            return Response({'detail': 'Expected a JSON object.'}, status=400)
        case_id, expected, saved_id, saved_revision = (
            data.get('case_id'), data.get('expected_revision'), data.get('saved_id'), data.get('saved_revision'))
        try:
            if not isinstance(data.get('request_key'), str):
                raise ValueError
            key = uuid.UUID(data['request_key'])
        except ValueError:
            return Response({'detail': 'request_key must be a UUID.'}, status=400)
        if (not isinstance(case_id, str) or not case_id or not case_commands.valid_revision(expected)
                or type(saved_id) is not int or not case_commands.valid_revision(saved_revision)):
            return Response({'detail': 'case_id, expected_revision, saved_id and saved_revision are required.'},
                            status=400)
        try:
            with transaction.atomic():
                return self._create(request, data, key, case_id, expected, saved_id, saved_revision)
        except OperationalError as error:
            if is_lock_timeout(error):
                return busy_response()
            raise

    def _replay(self, request, key, case_id):
        """None without a record; False when the key was used for another working Case; else the recorded answer."""
        recorded = (SavedCaseCreateRequest.objects.select_related('saved_case')
                    .filter(owner=request.user, request_key=key).first())
        if recorded is None:
            return None
        if recorded.case_id != case_id:
            return False
        row = recorded.saved_case
        current = anonymous_case.get(request)
        if current is not None and current['id'] == case_id:
            # The revisions the create recorded, not the row's current one: later edits stay unseen.
            anonymous_case.set_saved_link(request, case_id, row.pk, recorded.saved_revision, recorded.case_revision)
        return Response({'id': row.pk, 'name': row.name, 'updated_at': row.updated_at, **_date_texts(request, updated_at=row.updated_at),
                         'revision': recorded.saved_revision})

    def _create(self, request, data, key, case_id, expected, saved_id, saved_revision):
        replay = self._replay(request, key, case_id)
        if replay:
            return replay
        case = anonymous_case.get(request)
        linked = SavedCase.objects.select_for_update().filter(owner=request.user, pk=saved_id).first()
        linked_id = anonymous_case.get_saved_link(request, case['id']) if case is not None else None
        if (replay is False or case is None or case['id'] != case_id or case['revision'] != expected
                or linked_id != saved_id or linked is None or linked.revision != saved_revision):
            conflict = None
            if (case is not None and linked is not None and linked_id == linked.pk
                    and linked.revision != anonymous_case.get_saved_base_revision(request, case['id'])):
                conflict = _conflict_body(case, linked)
            return Response({'error': 'resolve_stale', 'code': 'resolve_stale',
                             'detail': 'The case changed. Choose again.', 'conflict': conflict,
                             'case': _with_snapshot(case)}, status=409)
        name, refused = _parse_name(data)
        if refused is not None:
            return refused
        snapshot, version, refused = _prepare_save(case)
        if refused is not None:
            return refused
        try:
            with transaction.atomic():
                row = SavedCase.objects.create(owner=request.user, snapshot=snapshot, schema_version=version)
                row.name = name or default_name(row.created_at, _asked_language(request))
                SavedCase.objects.filter(pk=row.pk).update(name=row.name)
                SavedCaseCreateRequest.objects.create(
                    owner=request.user, request_key=key, saved_case=row, case_id=case['id'],
                    case_revision=case['revision'], saved_revision=row.revision)
        except IntegrityError:
            # Another request of this owner recorded the same key first: answer with its row.
            replay = self._replay(request, key, case_id)
            if not replay:
                raise
            return replay
        anonymous_case.set_saved_link(request, case['id'], row.pk, row.revision, case['revision'])
        record('case_saved', locale=_asked_language(request), request=request)
        return Response({'id': row.pk, 'name': row.name, 'updated_at': row.updated_at, **_date_texts(request, updated_at=row.updated_at), 'revision': row.revision},
                        status=201)


@method_decorator(never_cache, name='dispatch')
class SavedCaseRenameView(ApiView):
    """Rename a Saved case: only name, revision and updated_at change, guarded by the revision."""

    def post(self, request, id):
        data = request.data
        if not isinstance(data, dict):
            return Response({'detail': 'Expected a JSON object.'}, status=400)
        name, refused = _parse_name(data)
        if refused is not None:
            return refused
        if name is None:
            return Response({'detail': 'Invalid input.', 'errors': {'name': 'invalid'}}, status=400)
        expected = data.get('expected_revision')
        if not case_commands.valid_revision(expected):
            return Response({'detail': 'Invalid input.', 'errors': {'expected_revision': 'invalid'}}, status=400)
        try:
            with transaction.atomic():
                row = get_object_or_404(SavedCase.objects.select_for_update(), owner=request.user, pk=id)
                if row.revision != expected:
                    return Response({'error': 'conflict', 'code': 'rename_conflict',
                                     'detail': 'This saved case changed since it was listed.',
                                     'revision': row.revision, 'name': row.name}, status=409)
                row.name = name or default_name(row.created_at, _asked_language(request))
                row.revision = expected + 1
                row.updated_at = timezone.now()
                row.save(update_fields=['name', 'revision', 'updated_at'])
        except OperationalError as error:
            if is_lock_timeout(error):
                return busy_response()
            raise
        link = request.session.get(anonymous_case.SAVED_LINK_KEY)
        if (isinstance(link, dict) and link.get('saved_id') == row.pk and link.get('base_revision', 1) == expected
                and isinstance(link.get('case_id'), str)):
            anonymous_case.set_saved_link(request, link['case_id'], row.pk, row.revision, link.get('case_revision'))
        return Response({'id': row.pk, 'name': row.name, 'updated_at': row.updated_at, **_date_texts(request, updated_at=row.updated_at), 'revision': row.revision})


@method_decorator(never_cache, name='dispatch')
class SavedCaseView(ApiView):
    """One Saved case. DELETE is permanent and owner-only; shares, invites and create-requests cascade."""

    def delete(self, request, id):
        try:
            with transaction.atomic():
                row = get_object_or_404(SavedCase.objects.select_for_update(), owner=request.user, pk=id)
                row.delete()
        except OperationalError as error:
            if is_lock_timeout(error):
                return busy_response()
            raise
        link = request.session.get(anonymous_case.SAVED_LINK_KEY)
        if isinstance(link, dict) and link.get('saved_id') == id:
            anonymous_case.clear_saved_link(request)
        return Response(status=status.HTTP_204_NO_CONTENT)


@method_decorator(never_cache, name='dispatch')
class SavedCaseNameSuggestionView(ApiView):
    """The suggested name for a first save, in the visitor's Locale. Reads nothing of the case."""

    def get(self, request):
        return Response({'name': default_name(timezone.now(), _asked_language(request))})


@method_decorator(never_cache, name='dispatch')
class OpenSavedCaseView(AskedLanguageMixin, ApiView):
    def post(self, request, id):
        row = get_object_or_404(SavedCase, owner=request.user, pk=id)
        data = request.data if isinstance(request.data, dict) else {}
        if 'case_id' in data or 'expected_revision' in data:
            meant, revision = data.get('case_id'), data.get('expected_revision')
            if (meant is not None and not isinstance(meant, str)) or (
                    revision is not None and not case_commands.valid_revision(revision)):
                return Response({'detail': 'Invalid case_id or expected_revision.'},
                                status=status.HTTP_400_BAD_REQUEST)
            try:
                current = anonymous_case.get(request)
            except SnapshotError as error:
                # An unreadable working copy is not "no case": nothing is replaced.
                return Response({'detail': 'The current case cannot be read.', 'code': error.code},
                                status=422)
            live_id = current['id'] if current else None
            # A revision names a case that exists, so with no live case it is stale too.
            if meant != live_id or (revision is not None and (current is None or revision != current['revision'])):
                return conflict_response(current)
        try:
            decoded = decode(row.schema_version, row.snapshot, str(row.pk), row.updated_at.isoformat())
        except SnapshotError as error:
            return Response({'detail': 'This saved case version is unsupported.', 'code': error.code}, status=400)
        try:
            case = anonymous_case.load_snapshot(request, anonymous_case.export_snapshot(decoded))
        except SnapshotError as error:
            return Response({'detail': 'This saved case version is unsupported.', 'code': error.code}, status=400)
        except anonymous_case.FieldErrors as invalid:
            # An implicit currency re-defaulted to one that cannot hold a saved amount: nothing is opened.
            return Response({'detail': 'Invalid input.', 'errors': invalid.errors}, status=400)
        anonymous_case.set_saved_link(request, case['id'], row.pk, row.revision, case['revision'])
        # Read again: the answer carries the link's state.
        return Response({'case': _with_snapshot(anonymous_case.get(request))})


PREFILL_STATUS = {'unknown': status.HTTP_404_NOT_FOUND, 'expired': status.HTTP_410_GONE,
                  'used': status.HTTP_410_GONE}


def _prefill_answer(run):
    """The answer of a prefilled-link endpoint. A failure is logged without its message or locals: either can
    hold the token or family data."""
    try:
        return run()
    except prefill.Unusable as unusable:
        return Response({'error': unusable.code}, status=PREFILL_STATUS[unusable.code])
    except case_commands.CaseExists as exists:
        return Response({'error': 'case_exists', 'case_id': exists.case_id, 'revision': exists.revision},
                        status=status.HTTP_409_CONFLICT)
    except SnapshotError:
        raise
    except Exception as error:
        if isinstance(error, OperationalError) and is_lock_timeout(error):
            return busy_response()
        frames = [f'{frame.filename}:{frame.lineno}:{frame.name}' for frame in traceback.extract_tb(error.__traceback__)]
        logger.error('prefill failure type=%s frames=%s', type(error).__name__, ' '.join(frames))
        return Response({'error': 'unavailable'}, status=status.HTTP_503_SERVICE_UNAVAILABLE)


@method_decorator(never_cache, name='dispatch')
class PrefillCheckView(ApiView):
    """Whether a prefilled link can still be opened. Nothing is consumed; the first check of a link counts it."""

    permission_classes = [CsrfProtectedWrites]
    throttle_classes = [CaseWriteThrottle]

    def post(self, request):
        data = request.data if isinstance(request.data, dict) else {}

        def run():
            with transaction.atomic():
                if connection.vendor == 'postgresql':
                    with connection.cursor() as cursor:
                        cursor.execute(f"SET LOCAL lock_timeout = '{int(settings.CASE_LOCK_TIMEOUT_MS)}ms'")
                row = prefill.claim(data.get('token'))
                if prefill.mark_opened(row):
                    record('prefill_opened', locale=row.locale, request=request)
            return Response({'status': 'ready', 'locale': row.locale, 'expires_at': prefill.stamp(row.expires_at)})

        return _prefill_answer(run)


@method_decorator(never_cache, name='dispatch')
class PrefillRedeemView(AskedLanguageMixin, ApiView):
    """Open a prefilled link as a new Case."""

    permission_classes = [CsrfProtectedWrites]
    throttle_classes = [CaseWriteThrottle]

    def post(self, request):
        data = request.data if isinstance(request.data, dict) else {}

        def run():
            return case_commands.redeem(
                request, data.get('token'),
                lambda case, locale: Response({'case': _with_snapshot(case), 'locale': locale}),
                replace=data.get('replace') is True, case_id=data.get('case_id'), revision=data.get('revision'))

        return _prefill_answer(run)


def _visibility(data, creating):
    """The validated visibility from a share body, or a 400 Response. Public needs the warning accepted."""
    if not isinstance(data, dict):
        return None, Response({'detail': 'Expected a JSON object.'}, status=400)
    visibility = data.get('visibility', ShareLink.PRIVATE if creating else None)
    if visibility not in (ShareLink.PRIVATE, ShareLink.PUBLIC):
        return None, Response({'detail': 'visibility must be private or public.'}, status=400)
    if visibility == ShareLink.PUBLIC and data.get('accept_public_warning') is not True:
        return None, Response({'detail': 'Accept the public link warning first.'}, status=400)
    return visibility, None


def _share_body(request, share):
    return {'id': share.pk, 'visibility': share.visibility, 'created_at': share.created_at,
            'expires_at': share.expires_at, **_date_texts(request, created_at=share.created_at, expires_at=share.expires_at), 'expired': share.expires_at <= timezone.now()}


@method_decorator(never_cache, name='dispatch')
class SavedCaseSharesView(ApiView):
    def get(self, request, id):
        row = get_object_or_404(SavedCase, owner=request.user, pk=id)
        shares = row.shares.filter(revoked_at__isnull=True).order_by('-created_at', '-pk')
        return Response({'shares': [_share_body(request, share) for share in shares]})

    def post(self, request, id):
        row = get_object_or_404(SavedCase, owner=request.user, pk=id)
        visibility, error = _visibility(request.data, creating=True)
        if error:
            return error
        share, token = sharing.issue(row, visibility, request.user)
        return Response({**_share_body(request, share), 'token': token}, status=status.HTTP_201_CREATED)


@method_decorator(never_cache, name='dispatch')
class ShareView(ApiView):
    def _share(self, request, id):
        return get_object_or_404(
            ShareLink, pk=id, saved_case__owner=request.user, revoked_at__isnull=True,
            expires_at__gt=timezone.now())

    def patch(self, request, id):
        share = self._share(request, id)
        visibility, error = _visibility(request.data, creating=False)
        if error:
            return error
        if share.visibility != visibility:
            sharing.change_visibility(share, visibility, request.user)
        return Response(_share_body(request, share))

    def delete(self, request, id):
        share = self._share(request, id)
        sharing.revoke(share, request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class SharedCaseMixin:
    """Resolve a posted token to (share, case). Unknown, revoked and expired tokens share one 404."""

    permission_classes = [CsrfProtectedWrites]

    def unavailable(self):
        return Response({'detail': 'This link is unavailable.'}, status=status.HTTP_404_NOT_FOUND)

    def shared(self, request):
        """Returns (share, case, None) or (None, None, error Response). Never touches the session."""
        data = request.data
        share = sharing.resolve(data.get('token') if isinstance(data, dict) else None)
        if share is None:
            return None, None, self.unavailable()
        row = share.saved_case
        if share.visibility == ShareLink.PRIVATE and not request.user.is_authenticated:
            return None, None, Response(
                {'detail': 'Sign in to view this link.', 'code': 'sign_in_required'}, status=status.HTTP_403_FORBIDDEN)
        try:
            case = decode(row.schema_version, row.snapshot, f'share-{share.pk}', row.updated_at.isoformat(),
                          frozen=True)
        except SnapshotError as error:
            return None, None, Response({'detail': 'This link is unavailable.', 'code': error.code}, status=404)
        return share, case, None


def _without_dismissal(case):
    """A shared or received Case never carries the owner's prompt dismissal."""
    return {key: value for key, value in case.items() if key != 'bequest_prompt_dismissed'}


def _read_only_case(case, locale):
    """A shared or received Case body: without the owner's dismissal, and with the estate formatted by the server
    in the viewer's Locale and the currency the SavedCase stored (never re-defaulted)."""
    body = _without_dismissal(case)
    estate = (case.get('deceased') or {}).get('estate')
    if estate is not None:
        code = session_currency(case, locale)['code']
        try:
            body['estate_text'] = format_money(minor_units(str(estate), code), code, locale)
        except PresentationError:
            pass
    return body


@method_decorator(never_cache, name='dispatch')
class SharedViewView(SharedCaseMixin, ApiView):
    throttle_classes = [ShareViewThrottle]

    def post(self, request):
        share, case, error = self.shared(request)
        if error:
            return error
        try:
            with translation.override(_asked_language(request)):
                body = preview.preview(case, offer_prompt=False)
        except Exception as failure:
            logger.error(
                'Shared preview failed: %s\n%s', type(failure).__name__,
                ''.join(traceback.format_tb(failure.__traceback__)))
            return Response({'detail': 'The preview is unavailable.'}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        sharing.audit(share, request.user, 'viewed')
        return Response({'status': report_status(case), 'visibility': share.visibility,
                         'case': _read_only_case(case, _asked_language(request)), 'preview': body})



def _invite_body(request, invite):
    state = 'expired' if invite.expires_at <= timezone.now() else ('accepted' if invite.accepted_at else 'pending')
    return {'id': invite.pk, 'email': invite.email, 'status': state,
            'accepted_by': invite.accepted_by.get_username() if invite.accepted_by else None,
            'created_at': invite.created_at, 'expires_at': invite.expires_at,
            **_date_texts(request, created_at=invite.created_at, expires_at=invite.expires_at)}


@method_decorator(never_cache, name='dispatch')
class SavedCaseInvitesView(ApiView):
    def get_throttles(self):
        return [ShareInviteThrottle()] if self.request.method == 'POST' else []

    def get(self, request, id):
        row = get_object_or_404(SavedCase, owner=request.user, pk=id)
        rows = row.invites.filter(revoked_at__isnull=True).select_related('accepted_by').order_by('-created_at', '-pk')
        return Response({'invites': [_invite_body(request, invite) for invite in rows]})

    def post(self, request, id):
        row = get_object_or_404(SavedCase, owner=request.user, pk=id)
        email = request.data.get('email') if isinstance(request.data, dict) else None
        try:
            if not isinstance(email, str) or len(email.strip()) > 254:
                raise ValidationError('Invalid email')
            validate_email(email.strip())
        except ValidationError:
            return Response({'detail': 'A valid email address is required.'}, status=400)
        try:
            invite = invites.issue(row, email, request.user, request, _asked_language(request))
        except invites.DeliveryError:
            return Response({'detail': 'The invitation could not be sent.'}, status=503)
        return Response({'id': invite.pk, 'email': invite.email, 'status': 'pending',
                         'created_at': invite.created_at, 'expires_at': invite.expires_at,
                         **_date_texts(request, created_at=invite.created_at, expires_at=invite.expires_at)}, status=201)


@method_decorator(never_cache, name='dispatch')
class InviteView(ApiView):
    def delete(self, request, id):
        invite = get_object_or_404(ShareInvite, pk=id, saved_case__owner=request.user, revoked_at__isnull=True)
        invites.revoke(invite, request.user)
        return Response(status=204)


@method_decorator(never_cache, name='dispatch')
class AcceptInviteView(SharedCaseMixin, ApiView):
    throttle_classes = [ShareViewThrottle]

    def post(self, request):
        token = request.data.get('token') if isinstance(request.data, dict) else None
        invite = invites.resolve(token)
        if invite is None:
            return self.unavailable()
        if not request.user.is_authenticated:
            return Response({'code': 'sign_in_required'}, status=403)
        invite = invites.accept(token, request.user)
        return Response({'id': invite.pk}) if invite else self.unavailable()


@method_decorator(never_cache, name='dispatch')
class ReceivedListView(ApiView):
    def get(self, request):
        rows = invites.live().filter(accepted_by=request.user).select_related('saved_case__owner').order_by('-created_at', '-pk')
        return Response({'received': [{'id': row.pk, 'owner': row.saved_case.owner.get_username(),
                         'updated_at': row.saved_case.updated_at, 'expires_at': row.expires_at,
                         **_date_texts(request, updated_at=row.saved_case.updated_at, expires_at=row.expires_at)} for row in rows]})


class ReceivedCaseMixin:
    permission_classes = [CsrfProtectedWrites]

    def received(self, request, id):
        if not request.user.is_authenticated:
            return None, None, Response({'code': 'sign_in_required'}, status=403)
        invite = invites.live().select_related('saved_case__owner').filter(pk=id, accepted_by=request.user).first()
        if invite is None:
            return None, None, Response({'detail': 'This link is unavailable.'}, status=404)
        row = invite.saved_case
        try:
            case = decode(row.schema_version, row.snapshot, f'invite-{id}', row.updated_at.isoformat(), frozen=True)
        except SnapshotError as error:
            return None, None, Response({'detail': 'This link is unavailable.', 'code': error.code}, status=404)
        return invite, case, None


@method_decorator(never_cache, name='dispatch')
class ReceivedViewView(ReceivedCaseMixin, ApiView):
    throttle_classes = [ShareViewThrottle]

    def post(self, request, id):
        invite, case, error = self.received(request, id)
        if error:
            return error
        try:
            with translation.override(_asked_language(request)):
                body = preview.preview(case, offer_prompt=False)
        except Exception as failure:
            logger.error('Received preview failed: %s\n%s', type(failure).__name__,
                         ''.join(traceback.format_tb(failure.__traceback__)))
            return Response({'detail': 'The preview is unavailable.'}, status=503)
        sharing.audit(invite, request.user, 'viewed', subject='invite')
        return Response({'status': report_status(case), 'owner': invite.saved_case.owner.get_username(),
                         'case': _read_only_case(case, _asked_language(request)), 'preview': body})
