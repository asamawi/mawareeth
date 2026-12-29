"""Counts of the public endpoints, read from their redacted log lines.

No request writes a row for a metric (AD-22), and a request that the store failed still leaves its line. A line counts
only when the whole of it is one the logger of `public_api` wrote, so text that only quotes one, such as an access-log
line, is left out. Nothing of a line reaches the output but fixed names and numbers.
"""
import re

ENDPOINTS = ('calculate', 'relationships', 'bases', 'openapi', 'mcp')
OUTCOMES = ('ok', 'refused', 'invalid', 'limited', 'revoked', 'unavailable')
BUCKETS = (('le_100', 100), ('le_250', 250), ('le_500', 500), ('le_1000', 1000), ('gt_1000', None))
# The outcome codes of an answered request (`public_api.views`, `public_api.mcp`).
_ANSWERED = frozenset(('calculated', 'schools_differ', 'listed', 'described', 'discovered', 'tools_listed',
                       'initialized', 'pong', 'notification'))
_REQUESTS = 'mawareeth_public_api_requests_last_15m'
_LATENCY = 'mawareeth_public_api_latency_last_15m'
REQUESTS_HELP = 'Public API and MCP requests in the last 15 minutes.'
LATENCY_HELP = 'Public API and MCP requests in the last 15 minutes by latency bucket.'

# The "verbose" format of settings.LOGGING.
_LINE = re.compile(
    r'\[INFO\] [0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2},[0-9]{3} mawareeth\.public_api: public_api '
    r'(?:endpoint=(?P<endpoint>calculate|relationships|bases|openapi)'
    r'|mcp tool=(?:calculate_inheritance|list_relationships|list_bases|-)) '
    r'outcome=(?P<outcome>[a-z_]{1,40}) status=(?P<status>[1-5][0-9]{2}) latency_ms=(?P<latency>[0-9]{1,9})'
    r'(?: heirs=(?:None|[0-9]{1,9}))?')


def _outcome(code, status):
    if status >= 500:
        return 'unavailable'
    if status == 429:
        return 'limited'
    if status == 401:
        return 'revoked'
    if status < 300 and code == 'refused':
        return 'refused'
    if status < 300 and code in _ANSWERED:
        return 'ok'
    return 'invalid'


def _bucket(latency):
    return next(name for name, upper in BUCKETS if upper is None or latency <= upper)


def count(lines):
    """`({(endpoint, outcome): n}, {(endpoint, bucket): n})`, every combination present."""
    requests = {(endpoint, outcome): 0 for endpoint in ENDPOINTS for outcome in OUTCOMES}
    latency = {(endpoint, bucket): 0 for endpoint in ENDPOINTS for bucket, _ in BUCKETS}
    for line in lines:
        found = _LINE.fullmatch(line.rstrip('\r\n'))
        if found is None:
            continue
        endpoint = found['endpoint'] or 'mcp'
        requests[endpoint, _outcome(found['outcome'], int(found['status']))] += 1
        latency[endpoint, _bucket(int(found['latency']))] += 1
    return requests, latency


def render(lines):
    """The counts of `lines` as Prometheus text."""
    requests, latency = count(lines)
    out = []
    for name, help_text, label, values in ((_REQUESTS, REQUESTS_HELP, 'outcome', requests),
                                           (_LATENCY, LATENCY_HELP, 'bucket', latency)):
        out += [f'# HELP {name} {help_text}', f'# TYPE {name} gauge']
        out += [f'{name}{{endpoint="{endpoint}",{label}="{value}"}} {number}'
                for (endpoint, value), number in values.items()]
    return '\n'.join(out)
