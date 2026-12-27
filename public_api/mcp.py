"""The MCP server: one stateless Streamable-HTTP endpoint of protocol revision 2026-07-28, in plain JSON.

Its three tools call the functions the public endpoints call, behind the same admission buckets and billing, so their
results are the API's. Nothing is kept between requests: there is no session, no stream and no Case. The whole envelope (Origin,
body, message shapes, headers, `_meta`, method and tool) is checked before any work; each tool call is then validated,
admitted and answered on its own.

A batch (a JSON array) is wider than the revision, which sends one message a POST: it holds at most `MAX_BATCH`
messages and every call in it pays. A response never echoes a request's method or header values, apart from the
version `-32022` has to name. A log line holds the tool's fixed name, a fixed outcome code, the status, the latency
and the Heir count: never the body, a header, a client name, an address or an exception message.
"""
import base64
import binascii
import json
import logging
import re
import time
from functools import cache

from django.http import HttpResponse
from rest_framework.negotiation import DefaultContentNegotiation
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response
from rest_framework.utils.encoders import JSONEncoder

from public_api import admission, lists, prefill, views
from public_api.calculate import calculate
from public_api.request import DEFAULT_LOCALE, RequestError, parse_request

logger = logging.getLogger('mawareeth.public_api')

PROTOCOL_VERSION = '2026-07-28'
MAX_BATCH = 5
# Hosted assistants that may call from a page of their own; the server's own origin is allowed as well.
ALLOWED_ORIGINS = ('https://claude.ai', 'https://claude.com', 'https://chatgpt.com')
CACHE_TTL_MS = 60 * 60 * 1000
SERVER_INFO = {'name': 'mawareeth', 'title': 'Mawareeth', 'version': '1'}

PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
INTERNAL_ERROR = -32603
HEADER_MISMATCH = -32020
UNSUPPORTED_VERSION = -32022
# Our own codes, outside the range JSON-RPC reserves.
RATE_LIMITED = 429
UNAUTHORIZED = 401

_VERSION_KEY = 'io.modelcontextprotocol/protocolVersion'
_CAPABILITIES_KEY = 'io.modelcontextprotocol/clientCapabilities'
_SERVER_INFO_KEY = 'io.modelcontextprotocol/serverInfo'
_SERVED = f'Only MCP {PROTOCOL_VERSION} is served.'
_BASE64 = re.compile(r'=\?base64\?(.*)\?=', re.DOTALL)

INSTRUCTIONS = (
    'Exact Islamic inheritance shares from the Mawareeth engine. Before calculating, look up the codes with '
    'list_relationships and list_bases; never invent one. When a relative is ambiguous (an "uncle", or a "brother" '
    'who may be full, paternal or maternal), ask the user which one is meant; never guess. Show the user the '
    'disclaimer of every result. Give shares exactly as returned: do not round them and do not restate them as '
    'religious or legal rulings. When a result has a Case link (case_link.url), give it to the user: it opens the '
    'family in Mawareeth, works once and expires after 7 days. Some results have none; never make one up. A result '
    'with status "refused" has no shares: tell the user the reason and do not work any out yourself. When it has '
    '"questions", ask the user each of them, never answer one yourself, and calculate again with the answers in '
    'family.answers.')

_TOOL_TEXTS = {
    'list_relationships': (
        'List relationship codes',
        'Every relationship code calculate_inheritance accepts, with its gender and names. Look codes up here first. '
        'When the user\'s word fits more than one code, ask them which relative they mean; never guess.'),
    'list_bases': (
        'List bases',
        'Every Basis calculate_inheritance accepts: compare all Schools, one School, or a Country preset, each with a '
        '`basis` to send unchanged. Look codes up here first, and ask the user which one applies; never guess.'),
    'calculate_inheritance': (
        'Calculate inheritance shares',
        'The exact shares of a family. Look up codes with list_relationships and list_bases first. If a relative is '
        'ambiguous, ask the user; never guess. Always show the user the disclaimer. Do not round shares and do not '
        'restate them as rulings. Give the user the Case link (case_link.url) when there is one; never make one up. '
        'A refused result has no shares: give its reason. When it has "questions", ask the user and call again with '
        'the answers in family.answers.'),
}
TOOLS = tuple(_TOOL_TEXTS)


@cache
def _tools():
    """The tool definitions. The input of a calculation is the OpenAPI document's request, except that a relationship
    is any string: a client must not reject an ambiguous word before `calculate_inheritance` can name the codes."""
    schemas = json.loads(views.DOCUMENT.read_bytes())['components']['schemas']
    schemas['RelationshipCode'] = {'type': 'string', 'description': 'A code from list_relationships.'}
    used = {}

    def local(node):
        """`node` with its references pointed at `$defs`, collecting what they refer to."""
        if isinstance(node, list):
            return [local(item) for item in node]
        if not isinstance(node, dict):
            return node
        found = {key: local(value) for key, value in node.items() if key != '$ref'}
        if '$ref' in node:
            name = node['$ref'].rsplit('/', 1)[1]
            found['$ref'] = f'#/$defs/{name}'
            if name not in used:
                used[name] = None
                used[name] = local(schemas[name])
        return found

    calculation = local(schemas['CalculationRequest'])
    calculation['$defs'] = dict(used)
    used.clear()
    listing = {'type': 'object', 'additionalProperties': False,
               'properties': {'locale': local(schemas['ListLocale'])
                              | {'description': f'A live Locale, or "{lists.ALL}". Left out, English.'}}}
    listing['$defs'] = dict(used)

    found = []
    for name, (title, description) in _TOOL_TEXTS.items():
        calculates = name == 'calculate_inheritance'
        # A calculation stores the name-free family behind its link, so it is not read-only.
        found.append({'name': name, 'title': title, 'description': description,
                      'inputSchema': calculation if calculates else listing,
                      'annotations': {'openWorldHint': False}
                      | ({'destructiveHint': False} if calculates else {'readOnlyHint': True})})
    return found


class _Rejected(Exception):
    """The envelope is refused as a whole, before any work."""

    def __init__(self, code, outcome, message, request_id=None, data=None, status=400):
        super().__init__(outcome)
        self.code, self.outcome, self.message = code, outcome, message
        self.request_id, self.data, self.status = request_id, data, status


def _error(request_id, code, message, data=None):
    body = {'jsonrpc': '2.0', 'error': {'code': code, 'message': message}}
    if request_id is not None:
        body['id'] = request_id
    if data is not None:
        body['error']['data'] = data
    return body


def _result(request_id, result):
    return {'jsonrpc': '2.0', 'id': request_id,
            'result': {'resultType': 'complete', **result, '_meta': {_SERVER_INFO_KEY: SERVER_INFO}}}


def _valid_id(value):
    """A string or a whole number. A lone surrogate could not be written back."""
    if isinstance(value, str):
        return not any('\ud800' <= char <= '\udfff' for char in value)
    return isinstance(value, int) and not isinstance(value, bool)


def _header_value(value):
    """A header as the client meant it: plain, or `=?base64?...?=`. None when it is absent or cannot be decoded."""
    found = None if value is None else _BASE64.fullmatch(value)
    if found is None:
        return value
    try:
        return base64.b64decode(found[1], validate=True).decode('utf-8')
    except (binascii.Error, ValueError):
        return None


def _checked(message, headers):
    """`(id, method, params)` of a request, or None for a notification; `_Rejected` for anything else."""
    invalid = _Rejected(INVALID_REQUEST, 'invalid_request', 'not a JSON-RPC 2.0 request or notification')
    if not isinstance(message, dict) or message.get('jsonrpc') != '2.0' or not isinstance(message.get('method'), str):
        raise invalid
    method = message['method']
    if 'id' not in message:
        if method.startswith('notifications/'):
            return None
        raise invalid
    request_id = message['id']
    if not _valid_id(request_id):
        raise invalid

    def rejected(code, outcome, text, **extra):
        return _Rejected(code, outcome, text, request_id, **extra)

    params = message.get('params')
    meta = params.get('_meta') if isinstance(params, dict) else None
    if not isinstance(meta, dict) or _VERSION_KEY not in meta or not isinstance(meta.get(_CAPABILITIES_KEY), dict):
        raise rejected(INVALID_PARAMS, 'invalid_params',
                       f'params._meta must hold {_VERSION_KEY} and {_CAPABILITIES_KEY}. {_SERVED}')

    version = headers.get('MCP-Protocol-Version')
    mismatch = None
    if version is None or version != meta[_VERSION_KEY]:
        mismatch = 'MCP-Protocol-Version'
    elif headers.get('Mcp-Method') != method:
        mismatch = 'Mcp-Method'
    elif method == 'tools/call':
        named = headers.get('Mcp-Name')
        if named is None or (isinstance(params.get('name'), str) and _header_value(named) != params['name']):
            mismatch = 'Mcp-Name'
    if mismatch:
        raise rejected(HEADER_MISMATCH, 'header_mismatch',
                       f'the {mismatch} header is missing or does not match the body. {_SERVED}')
    if version != PROTOCOL_VERSION:
        raise rejected(UNSUPPORTED_VERSION, 'unsupported_version', f'unsupported protocol version. {_SERVED}',
                       data={'supported': [PROTOCOL_VERSION], 'requested': version})

    if method not in ('server/discover', 'tools/list', 'tools/call'):
        raise rejected(METHOD_NOT_FOUND, 'unknown_method', 'method not found', status=404)
    if method == 'tools/call':
        if params.get('name') not in TOOLS:
            raise rejected(INVALID_PARAMS, 'unknown_tool', 'unknown tool')
        if not isinstance(params.get('arguments', {}), dict):
            raise rejected(INVALID_PARAMS, 'invalid_params', 'arguments must be an object')
    return request_id, method, params


def _envelope(data, headers):
    """The requests of a decoded body, in order; notifications are left out, as nothing is done for them."""
    messages = data if isinstance(data, list) else [data]
    if not 1 <= len(messages) <= MAX_BATCH:
        raise _Rejected(INVALID_REQUEST, 'invalid_request', f'a batch holds 1 to {MAX_BATCH} messages')
    requests, ids = [], set()
    for message in messages:
        checked = _checked(message, headers)
        if checked is None:
            continue
        key = (type(checked[0]), checked[0])
        if key in ids:
            raise _Rejected(INVALID_REQUEST, 'invalid_request', 'a batch repeats an id')
        ids.add(key)
        requests.append(checked)
    return requests


def _listed(request, name, arguments):
    extra = sorted(set(arguments) - {'locale'})
    if extra:
        # A lone surrogate cannot be encoded into the response.
        key = extra[0][:64].encode('utf-8', 'backslashreplace').decode('utf-8')
        raise RequestError('unknown_key', f'arguments has an unknown key: {key}')
    locale = arguments.get('locale')
    lists.requested_locales(locale)  # an unknown Locale is refused before it could count
    admission.admit(request, locale or DEFAULT_LOCALE, event='mcp_call')
    return (lists.relationships if name == 'list_relationships' else lists.bases)(locale)


def _tool_result(body, is_error):
    result = {'content': [{'type': 'text', 'text': json.dumps(body, cls=JSONEncoder, ensure_ascii=False)}],
              'structuredContent': body}
    if is_error:
        result['isError'] = True
    return result


def _call(request, request_id, params):
    """`(HTTP status, outcome, message, headers, Heir count)` of one tool call."""
    name, arguments = params['name'], params.get('arguments', {})
    heirs = None
    admitted = []
    try:
        if name == 'calculate_inheritance':
            parsed = parse_request(arguments)
            heirs = parsed.heir_count
            body = calculate(
                parsed, lambda: admitted.append(admission.admit(request, parsed.locale, event='mcp_call')),
                lambda case: prefill.link(case, parsed.locale, request.build_absolute_uri(f'/{parsed.locale}/open/')))
            outcome = body['status']
        else:
            body, outcome = _listed(request, name, arguments), 'listed'
        answer = _result(request_id, _tool_result(body, False))
        admission.bill(*admitted)  # only a calculation leaves its key here
        return 200, outcome, answer, {}, heirs
    except admission.NOT_ADMITTED as error:
        status, outcome, body, headers = views._not_admitted(error, request)
        code = {401: UNAUTHORIZED, 429: RATE_LIMITED}.get(status, INTERNAL_ERROR)
        return status, outcome, _error(request_id, code, body['detail'], body), headers, heirs
    except RequestError as error:
        body = views._error_body(error)
        return 200, error.error, _result(request_id, _tool_result(body, True)), {}, heirs
    except Exception as error:
        status, outcome, body = views._unavailable(error)
        return status, outcome, _error(request_id, INTERNAL_ERROR, body['detail'], body), {}, heirs


def _answer(request, request_id, method, params):
    """As `_call`, for any request of a checked envelope."""
    if method == 'tools/call':
        return _call(request, request_id, params)
    cached = {'ttlMs': CACHE_TTL_MS, 'cacheScope': 'public'}
    if method == 'tools/list':
        return 200, 'tools_listed', _result(request_id, {'tools': _tools(), **cached}), {}, None
    result = {'supportedVersions': [PROTOCOL_VERSION], 'capabilities': {'tools': {}}, 'instructions': INSTRUCTIONS,
              **cached}
    return 200, 'discovered', _result(request_id, result), {}, None


def _log(tool, outcome, status, started, heirs=None):
    logger.info('public_api mcp tool=%s outcome=%s status=%d latency_ms=%d heirs=%s', tool, outcome, status,
                int((time.monotonic() - started) * 1000), heirs)


def _allowed_origin(request):
    origin = request.headers.get('Origin')
    return origin is None or origin in (*ALLOWED_ORIGINS, f'{request.scheme}://{request.get_host()}')


class _JSONOnly(DefaultContentNegotiation):
    """JSON whatever is accepted: a client also accepts `text/event-stream`, and a GET for one is a 405, not a 406."""

    def select_renderer(self, request, renderers, format_suffix=None):
        return renderers[0], renderers[0].media_type


class MCPView(views.PublicView):
    method = 'POST'
    http_method_names = ['post']
    renderer_classes = [JSONRenderer]
    content_negotiation_class = _JSONOnly

    def post(self, request):
        started = time.monotonic()
        request = request._request
        try:
            if not _allowed_origin(request):
                raise _Rejected(INVALID_REQUEST, 'bad_origin', 'this Origin is not allowed', status=403)
            try:
                data = views._read(request)
            except RequestError as error:
                code = INVALID_REQUEST if error.status == 413 else PARSE_ERROR
                raise _Rejected(code, error.error, error.detail, status=error.status) from None
            requests = _envelope(data, request.headers)
            if not requests:
                _log('-', 'notification', 202, started)
                return HttpResponse(status=202)

            messages, statuses, headers, languages = [], [], {}, set()
            for request_id, method, params in requests:
                began = time.monotonic()
                try:
                    status, outcome, message, extra, heirs = _answer(request, request_id, method, params)
                except Exception as error:  # the other requests keep their answers, which they have paid for
                    status, outcome, body = views._unavailable(error)
                    message, extra, heirs = _error(request_id, INTERNAL_ERROR, body['detail'], body), {}, None
                _log(params['name'] if method == 'tools/call' else '-', outcome, status, began, heirs)
                messages.append(message)
                statuses.append(status)
                languages.add(extra.pop('Content-Language', 'en'))
                headers.update(extra)
        except _Rejected as error:
            _log('-', error.outcome, error.status, started)
            return self._respond(_error(error.request_id, error.code, error.message, error.data), error.status)
        except Exception as error:
            status, outcome, body = views._unavailable(error)
            _log('-', outcome, status, started)
            return self._respond(_error(None, INTERNAL_ERROR, body['detail'], body), status)

        # Answers that all failed alike say so in the status; otherwise each message speaks for itself.
        status = statuses[0] if statuses[0] >= 400 and len(set(statuses)) == 1 else 200
        language = ', '.join(sorted(languages))
        return self._respond(messages if isinstance(data, list) else messages[0], status, headers, language)

    def _respond(self, body, status, headers=None, language='en'):
        # Protocol messages and errors are in English, apart from a revoked key's; a result says its own Locale.
        return Response(body, status=status, headers={**(headers or {}), 'Content-Language': language})
