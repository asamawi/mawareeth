"""The OpenAPI 3.1 description of the public API, built from the codes and bounds the endpoints themselves use.

`openapi.json` beside this file is its committed output, which `GET openapi.json` serves; after a change, run
`manage.py public_api_openapi`. Request objects are closed, as the endpoint refuses unknown keys. Response objects
are open: clients must ignore keys they do not know.
"""
import json

import i18n
from api import anonymous_case
from engine.contracts import codes as engine_codes
from engine.contracts.family import EDGE_KINDS
from engine.contracts.presented import BEQUEST_METHODS, BEQUEST_STEPS
from engine.contracts.values import ID_RE
from presentation.notices import NOTICE_CODES
from public_api import codes, lists, request, views
from public_api.refusal_texts import TEXTS

# Every `error` code `public_api` answers with; a test reads them from its source.
ERROR_CODES = (
    'ambiguous_relationship', 'conflicting_name', 'duplicate_answer', 'duplicate_id', 'duplicate_key',
    'gender_mismatch', 'graph_cycle', 'graph_too_deep', 'invalid_amount', 'invalid_answer', 'invalid_basis',
    'invalid_id', 'invalid_link', 'invalid_name', 'invalid_offset', 'invalid_request', 'key_revoked', 'malformed_json',
    'method_not_allowed', 'no_heirs', 'not_acceptable', 'not_found', 'person_not_alive', 'rate_limited',
    'too_large', 'too_many_deaths', 'too_many_heirs', 'unavailable', 'unknown_key', 'unknown_person',
    'unknown_relationship', 'unsupported_currency', 'unsupported_locale',
)
_DATE = r'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
_VERSES = ('quran_4_11', 'quran_4_12', 'quran_4_176')
# A key is optional everywhere.
_SECURITY = [{}, {'apiKey': []}]

DESCRIPTION = """\
Exact Islamic inheritance shares from the Mawareeth engine.

Look up codes with `relationships/` and `bases/` first. Show the disclaimer of every result. Errors are in English \
and carry a stable `error` code, except that the `detail` of the 401 for a revoked key is in the request's Locale; \
refusals are results (`status: refused`) with a reason and no shares.

Without a key, each IP address has one free hourly limit, which every call that is answered uses, the lists and this \
document included; keep them instead of fetching them again. A request that is not valid does not count. Over the \
limit, the answer is 429 with the time to retry and how to ask for an API key.

An API key is asked for with a Ticket of the topic "API access" and sent as `Authorization: Bearer <key>`. It has its \
own quota of requests an hour, shared by every endpoint and the MCP server, in place of the free limit of the \
address. Each calculation answered for a key with a result or a refusal is one billable request; the lists and this \
document use the quota but are not billed, and an error is not billed. A revoked key is answered 401 and is not moved \
to the free limit. A credential that is not a known key is ignored: the free limit applies.

Each result carries `case_link`, a link that opens the family in the Mawareeth web app without any name; it works \
once and expires after 7 days. Send `include_case_link: false` when it is not wanted.

Clients must ignore response keys they do not know: keys can be added within `/v1/`. They must also accept codes \
they do not know in responses: countries, refusal reasons, error codes and relationships can be added too."""


def _ref(name):
    return {'$ref': f'#/components/schemas/{name}'}


def _string(**extra):
    return {'type': 'string', **extra}


def _enum(values):
    return {'type': 'string', 'enum': list(values)}


def _const(value):
    return {'type': 'string', 'const': value}


_BOOLEAN = {'type': 'boolean'}
_INTEGER = {'type': 'integer'}
_NULL = {'type': 'null'}


def _nullable(schema):
    return {'anyOf': [schema, _NULL]}


def _array(items, **extra):
    return {'type': 'array', 'items': items, **extra}


def _object(properties, optional=(), **extra):
    """An object schema whose properties are required unless named in `optional`."""
    return {'type': 'object', 'properties': properties,
            'required': [key for key in properties if key not in optional], **extra}


def _closed(properties, optional=()):
    return _object(properties, optional, additionalProperties=False)


def _limits():
    return {'max_body_bytes': views.MAX_BODY_BYTES, 'max_heirs': request.MAX_HEIRS,
            'max_died_before': request.MAX_HEIRS, 'max_deaths': request.MAX_DEATHS,
            'max_parent_links_in_one_line': request.MAX_CHAIN, 'max_amount_decimals': request.MAX_DECIMALS,
            'max_name_length': anonymous_case.MAX_NAME_LENGTH}


def _vocabularies(presets):
    locales = i18n.published_codes()
    return {
        'RelationshipCode': _enum(codes.PUBLIC_RELATIONSHIPS),
        'School': _enum(engine_codes.SCHOOLS),
        'PresetId': _enum(presets),
        'Locale': _enum(locales),
        'ListLocale': _enum([*locales, lists.ALL]),
        'Currency': _enum(i18n.currencies()),
        'Gender': _enum(engine_codes.GENDERS),
        'LinkKind': _enum(EDGE_KINDS),
        'FactQuestion': _enum(engine_codes.FACT_QUESTIONS),
        'RefusalReason': _enum([*engine_codes.REFUSAL_REASONS, *TEXTS]),
        'ErrorCode': _enum(ERROR_CODES),
    }


def _request_schemas(presets):
    identifier = {**_string(pattern=ID_RE.pattern), 'not': {'const': request.ROOT}}
    name = {'type': ['string', 'null'],
            'description': f'Optional, at most {anonymous_case.MAX_NAME_LENGTH} characters after trimming, with no '
                           'control characters. Labels this response only and is never stored.'}
    amount = _string(description='A decimal amount as a string, never a number, with at most '
                                 f'{request.MAX_DECIMALS} decimals and no more than the currency allows.')
    person = _closed({'id': identifier, 'relationship': _ref('RelationshipCode'), 'name': name},
                     optional=('id', 'name'))
    heirs = _array(_ref('Person'), minItems=1, maxItems=request.MAX_HEIRS)
    offset = _closed({'person': _string(description='The id of an heir of the first estate or of one who died '
                                                    'before.'), 'amount': amount})
    live = [{'preset_id': preset_id, 'preset_version': items[-1].version,
             'versions': [item.version for item in items]} for preset_id, items in presets.items()]
    family = _closed({
        'deceased': _closed({'gender': _ref('Gender')}),
        'heirs': heirs,
        'deaths': _array(_closed({'person': _string(description='The id of an heir of an earlier estate.'),
                                  'heirs': heirs}), maxItems=request.MAX_DEATHS),
        'died_before': _array(_ref('Person'), maxItems=request.MAX_HEIRS),
        'links': _array(_closed({'kind': _ref('LinkKind'),
                                 'from': _string(description=f'A person id, or "{request.ROOT}" for the deceased.'),
                                 'to': _string(description=f'A person id, or "{request.ROOT}" for the deceased.')})),
        'answers': _array(_closed({'question': _ref('FactQuestion'),
                                   'value': {'anyOf': [_BOOLEAN, _enum(dict.fromkeys(
                                       (*engine_codes.SECT_ANSWERS, *engine_codes.RELIGION_ANSWERS)))]},
                                   'person': {'type': ['string', 'null']}}, optional=('person',))),
        'gifts': _array(offset),
        'bequests': _array(offset),
    }, optional=('deaths', 'died_before', 'links', 'answers', 'gifts', 'bequests'))
    family['description'] = (
        f'At most {request.MAX_HEIRS} heirs over every estate and {request.MAX_HEIRS} people in died_before; at most '
        f'{request.MAX_DEATHS} later deaths; at most {request.MAX_CHAIN} parent links in one line.')
    return {
        'Person': person,
        'CompareBasis': _closed({'kind': _const('compare')}),
        'SchoolBasis': _closed({'kind': _const('school'), 'school': _ref('School')}),
        'CountryBasis': {**_closed({
            'kind': _const('country'), 'preset_id': _ref('PresetId'),
            'preset_version': _string(pattern=_DATE, description='Left out, the current version is used.')},
            optional=('preset_version',)), 'x-live-presets': live},
        'CalculationRequest': _closed({
            'family': family,
            'basis': {'oneOf': [_ref('CompareBasis'), _ref('SchoolBasis'), _ref('CountryBasis')]},
            'estate': _closed({'amount': amount, 'currency': _ref('Currency')}, optional=('amount', 'currency')),
            'locale': {**_ref('Locale'), 'default': request.DEFAULT_LOCALE},
            'include_case_link': {**_BOOLEAN, 'default': True,
                                  'description': 'False leaves `case_link` out and stores nothing.'},
        }, optional=('estate', 'locale', 'include_case_link')),
    }


def _proof_schemas():
    def label(vocabulary):
        return _object({'code': _enum(vocabulary), 'text': _string()})

    group = _object({'count': _INTEGER, 'fraction': _ref('FractionText'), 'share': _ref('FractionText'),
                     'text': _string()})
    source = _object({'key': _nullable(_enum(engine_codes.CITATION_KEYS)), 'kind': _enum(('statute', 'gap')),
                      'text': _string(), 'context': {'type': ['string', 'null']}})
    step = _object({'step': _enum(engine_codes.PROOF_STEPS), 'text': _string(), 'params': {
        'type': 'object', 'additionalProperties': _object({
            'type': _enum(engine_codes.PARAM_TYPES),
            'value': {'anyOf': [_INTEGER, _string(), _ref('Fraction')]}})}})
    heir = _object({
        'person': _string(),
        'stage': _nullable(_object({'step': _enum(engine_codes.PROOF_STEPS), 'base': _INTEGER})),
        'rule': label(engine_codes.PROOF_RULES),
        'condition': _nullable(label(engine_codes.PROOF_CONDITIONS)),
        'blocked_by': _nullable(label(engine_codes.BLOCKED_BY)),
        'school_rule': _nullable(label(engine_codes.SCHOOL_RULES)),
        'option': _nullable(label(engine_codes.PROOF_OPTIONS)),
        'verses': _array(label(_VERSES)),
        'group': _nullable(group),
        'sources': _nullable(_array(_ref('Source'))),
    })
    bequest = _object({
        'voluntary': _object({'label': _string(), 'share': _ref('FractionText'), 'amount': _nullable(_ref('Money'))}),
        'label': _string(), 'share': _ref('FractionText'), 'amount': _nullable(_ref('Money')),
        'beneficiaries': _array(_string()), 'method': label(BEQUEST_METHODS), 'sources': _array(_ref('Source')),
        'remainder': _object({'share': _ref('FractionText'), 'amount': _nullable(_ref('Money')), 'text': _string()}),
        'steps': _array(_object({'key': _enum(BEQUEST_STEPS), 'text': _string(), 'persons': _array(_string()),
                                 'sources': _array(_ref('Source'))})),
    }, optional=('voluntary',))
    evidence = _object({
        'order': _INTEGER, 'deceased': {'type': ['string', 'null']}, 'inherited': _nullable(_ref('FractionText')),
        'heirs': _array(heir), 'school_rules': _array(label(engine_codes.SCHOOL_RULES)), 'steps': _array(step),
        'unallocated': _nullable(_ref('FractionText')),
    })
    return {'Source': source, 'Evidence': evidence, 'Bequest': bequest}


def _result_schemas():
    fraction = _object({'numerator': _INTEGER, 'denominator': _INTEGER})
    direction = _enum(('ltr', 'rtl'))
    text = _object({'text': _string(), 'dir': _enum(('ltr', 'rtl', 'auto'))})
    fraction_text = _object({'fraction': _ref('Fraction'), 'text': _string(), 'dir': direction})
    money = _object({'amount_minor': _INTEGER, 'currency': _string(), 'text': _string(), 'dir': _const('auto')})
    segment = _object({'text': _string(), 'lang': _string(), 'dir': direction})
    relationship = _object({'code': _ref('RelationshipCode'), 'translated': segment, 'original': segment})
    preset_id = _string(pattern='^[a-z]{2}$')
    version = _string(pattern=_DATE)
    country = {'preset_id': preset_id, 'preset_version': version, 'name': _string(), 'version_label': _string(),
               'beta': _BOOLEAN}
    basis = {'anyOf': [
        _object({'kind': _const('compare')}),
        _object({'kind': _const('school'), 'school': _ref('School'), 'label': _string()}),
        _object({'kind': _const('country'), **country}),
        # A preset that is not available is echoed as it was asked.
        _object({'kind': _const('country'), 'preset_id': preset_id, 'preset_version': _nullable(version)}),
    ]}

    def refusal(school=False):
        extra = {'school': _nullable(_ref('School'))} if school else {}
        return _object({**extra, 'reason': _ref('RefusalReason'), 'text': _string()})

    share = _object({'person': _string(), 'blocked': _BOOLEAN, 'share': _ref('FractionText'),
                     'relationship': _ref('Relationship'), 'name': _nullable(text)})
    school = _object({'school': _ref('School'), 'label': _string(), 'status': _enum(('calculated', 'refused')),
                      'refusal': _nullable(refusal()), 'shares': _array(share)})
    row = _object({
        'person': _string(), 'name': _nullable(text), 'relationship': _ref('Relationship'),
        'kind': _enum(engine_codes.ALLOCATION_KINDS), 'blocked': _BOOLEAN, 'share': _ref('FractionText'),
        'percent': text, 'kirat': text, 'amount': _nullable(_ref('Money')),
    })
    prompt = _object({'choices': _array(_object(country))})
    question = _object({
        'question': _ref('FactQuestion'), 'person': {'type': ['string', 'null']},
        'options': _array({'anyOf': [_BOOLEAN, _string()]}),
        'value': {'anyOf': [_BOOLEAN, _string(), _NULL]}, 'date': version, 'share': _ref('Fraction'),
    }, optional=('date', 'share'))
    offsets = _object({'items': _array(_object({'kind': _enum(('gift', 'bequest')), 'person': _string(),
                                                'amount': {'type': ['string', 'null']}})),
                       'estate_required': _BOOLEAN})
    notices = _array(_object({'code': _enum(NOTICE_CODES), 'text': {'type': ['string', 'null']}}))

    def head(status):
        return {'status': _const(status), 'locale': _ref('Locale'), 'direction': direction, 'basis': _ref('ResultBasis'),
                'disclaimer': _string(), 'case_link': _nullable(_ref('CaseLink'))}

    calculated = _object({
        **head('calculated'), 'notices': notices,
        'comparison_outcome': _nullable(_enum(engine_codes.COMPARISON_OUTCOMES)),
        'school_line': _object({'code': _enum(('same_in_all_schools', 'school', 'country')), 'text': _string()}),
        'heirs': _array(row),
        'unallocated': _nullable(_object({'fraction': _ref('Fraction'), 'text': _string(), 'dir': direction,
                                          'amount': _nullable(_ref('Money'))})),
        'rounding': _nullable(_ref('Money')),
        'proof': _array(_ref('Evidence')),
        'bequest': _nullable(_ref('Bequest')),
        'bequest_prompt': prompt,
    }, optional=('bequest_prompt', 'case_link'))
    differ = _object({
        **head('schools_differ'), 'notices': notices,
        'comparison_outcome': _enum(engine_codes.COMPARISON_OUTCOMES),
        'schools': _array(school), 'differing_persons': _array(_string()), 'refusals': _array(refusal(True)),
        'bequest_prompt': prompt,
    }, optional=('bequest_prompt', 'case_link'))
    refused = _object({
        **head('refused'), 'reason': _ref('RefusalReason'), 'text': _string(), 'notices': notices,
        'refusals': _array(refusal(True)), 'questions': _array(question), 'offsets': offsets,
    }, optional=('notices', 'refusals', 'questions', 'offsets', 'case_link'))
    case_link = _object({
        'url': _string(format='uri', description='Opens a confirm page for this family; its button works once.'),
        'expires_at': _string(format='date-time'),
    }, description='Null when there is no Case to open or the link could not be made.')
    return {
        'CaseLink': case_link,
        'Fraction': fraction, 'FractionText': fraction_text, 'Money': money, 'Relationship': relationship,
        'ResultBasis': basis, 'CalculatedResult': calculated, 'SchoolsDifferResult': differ, 'RefusedResult': refused,
        'CalculationResult': {'oneOf': [_ref('CalculatedResult'), _ref('SchoolsDifferResult'), _ref('RefusedResult')]},
    }


def _list_schemas():
    locales = _array(_ref('Locale'), minItems=1)
    names = {'type': 'object', 'propertyNames': _ref('Locale'), 'additionalProperties': _string(), 'minProperties': 1,
             'description': 'Text by Locale, one entry for each of `locales`.'}

    def basis(kind, **extra):
        return _object({'kind': _const(kind), **extra})

    version = _string(pattern=_DATE)
    return {
        'Names': names,
        'RelationshipList': _object({'locales': locales, 'relationships': _array(_object(
            {'code': _ref('RelationshipCode'), 'gender': _ref('Gender'), 'names': _ref('Names')}))}),
        'BasisList': _object({
            'locales': locales,
            'compare': _object({'basis': basis('compare'), 'names': _ref('Names')}),
            'schools': _array(_object({'code': _ref('School'), 'supported': _BOOLEAN,
                                       'basis': basis('school', school=_ref('School')), 'names': _ref('Names')})),
            'countries': _array(_object({
                'code': _ref('PresetId'), 'preset_version': version, 'beta': _BOOLEAN, 'names': _ref('Names'),
                'basis': basis('country', preset_id=_ref('PresetId'), preset_version=version),
                'versions': _array(_object({'preset_version': version, 'current': _BOOLEAN, 'beta': _BOOLEAN,
                                            'labels': _ref('Names')}))})),
        }),
    }


def _response(description, schema, **headers):
    response = {'description': description, 'content': {'application/json': {'schema': schema}}}
    if headers:
        response['headers'] = {name.replace('_', '-'): value for name, value in headers.items()}
    return response


def _errors(*statuses):
    described = {
        '400': _response('The request is not valid.', _ref('Error')),
        '401': _response('The API key was revoked; `detail` is in the request\'s Locale.', _ref('AdmissionError'),
                         WWW_Authenticate={'description': 'Always `Bearer error="invalid_token"`.',
                                           'schema': _string()}),
        '404': _response('The `format` query parameter names a format other than JSON.', _ref('Error')),
        '405': _response('Another method was used.', _ref('Error'),
                         Allow={'description': 'The allowed methods.', 'schema': _string()}),
        '406': _response('Only JSON can be returned.', _ref('Error')),
        '413': _response(f'The body is over {views.MAX_BODY_BYTES} bytes.', _ref('Error')),
        '429': _response('The free limit for the client address, or the quota of the API key, is used up.',
                         _ref('RateLimited'),
                         Retry_After={'description': 'Seconds to wait before retrying.',
                                      'schema': {'type': 'integer', 'minimum': 1}}),
        '503': _response('The service cannot answer now; try again later.', _ref('Error')),
    }
    return {status: described[status] for status in statuses}


def _list_operation(operation, summary, schema):
    return {'get': {
        'operationId': operation, 'summary': summary, 'security': _SECURITY,
        'parameters': [{'name': 'locale', 'in': 'query', 'required': False,
                        'description': f'A live Locale, or "{lists.ALL}" for every one. Left out, English. No other '
                                       'parameter is accepted.',
                        'schema': _ref('ListLocale')}],
        'responses': {'200': _response('The list.', _ref(schema)), **_errors('400', '401', '405', '406', '429', '503')},
    }}


def build():
    """The document, from what is live now. Unchecked fixtures are never in it."""
    presets = lists.live_presets()
    error = {'error': _ref('ErrorCode'), 'detail': _string(),
             'candidates': _array(_string(), description='The values that would be accepted.')}
    return {
        'openapi': '3.1.0',
        'info': {'title': 'Mawareeth public API', 'version': '1', 'description': DESCRIPTION},
        'servers': [{'url': '/api/public/v1'}],
        'paths': {
            '/calculate/': {'post': {
                'operationId': 'calculate', 'summary': 'Calculate the shares of a family.',
                'security': _SECURITY,
                'requestBody': {'required': True, 'description': f'At most {views.MAX_BODY_BYTES} bytes of UTF-8 JSON.',
                                'content': {'application/json': {'schema': _ref('CalculationRequest')}}},
                'responses': {'200': _response('A result or a refusal.', _ref('CalculationResult')),
                              **_errors('400', '401', '404', '405', '406', '413', '429', '503')},
            }},
            '/relationships/': _list_operation('listRelationships', 'The relationship codes.', 'RelationshipList'),
            '/bases/': _list_operation('listBases', 'The Bases: compare, the Schools and the Country presets.',
                                       'BasisList'),
            '/openapi.json': {'get': {
                'operationId': 'describe', 'summary': 'This document.', 'security': _SECURITY,
                'responses': {'200': _response('The OpenAPI document.', {'type': 'object'}),
                              **_errors('401', '405', '406', '429', '503')},
            }},
        },
        'components': {
            'securitySchemes': {'apiKey': {'type': 'http', 'scheme': 'bearer',
                                           'description': 'Optional: `Authorization: Bearer <key>`.'}},
            'schemas': {
                **_vocabularies(presets), **_request_schemas(presets), **_result_schemas(), **_proof_schemas(),
                **_list_schemas(),
                'Error': _object(error, optional=('candidates',)),
                'AdmissionError': _object({'error': _string(), 'detail': _string()}),
                'RateLimited': _object({
                    'error': _const('rate_limited'), 'detail': _string(),
                    'retry_after': {'type': 'integer', 'minimum': 1},
                    'retry_at': _string(format='date-time'),
                    'key_request_url': _string(format='uri', description='Where to ask for an API key.'),
                    'api_page_url': _string(format='uri', description='The page that explains the API, its free limit '
                                                                      'and its terms.')}),
            },
        },
        'x-limits': _limits(),
    }


def render(document):
    """The committed text: stable key order, UTF-8 and LF."""
    return json.dumps(document, indent=2, sort_keys=True, ensure_ascii=False) + '\n'


def _enum_codes(node):
    """Every code of the enums in a schema, however deep they are."""
    if isinstance(node, list):
        return {code for item in node for code in _enum_codes(item)}
    if not isinstance(node, dict):
        return set()
    return {*node.get('enum', ()), *_enum_codes(list(node.values()))}


def _code_lists(document):
    """{schema name: the codes its enums hold}, and the live preset versions."""
    schemas = document.get('components', {}).get('schemas', {})
    found = {name: _enum_codes(schema) for name, schema in schemas.items()}
    live = schemas.get('CountryBasis', {}).get('x-live-presets', [])
    found['preset versions'] = {f'{preset["preset_id"]}@{version}' for preset in live
                                for version in preset['versions']}
    return found


def differences(document):
    """How `document` is out of date: a line for each code list naming the codes added and removed since it was
    built, or one line when only something else differs. Empty when it is current."""
    current = build()
    if render(document) == render(current):
        return []
    old, new = _code_lists(document), _code_lists(current)
    lines = []
    for name in sorted({*old, *new}):
        added = sorted(new.get(name, set()) - old.get(name, set()))
        removed = sorted(old.get(name, set()) - new.get(name, set()))
        if added or removed:
            lines.append(f'{name}: added {", ".join(added) or "none"}; removed {", ".join(removed) or "none"}')
    return lines or ['the document differs outside its code lists']
