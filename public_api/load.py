"""The load run that proves the public surface under concurrency: `manage.py public_api_load`.

It drives two or more running slots over HTTP, past Caddy, and judges six gates: latency, admission, usage, lock
wait, a stalled store and a scan of the database. It shares the targets' database and secret key.

Everything it makes is its own: synthetic client addresses from 198.18.0.0/15, two API keys marked as its own,
counts under the country of an uninhabited territory, and the prefill tokens whose hashes it writes down. All of it
is removed when the run ends, and by the next run when this one was killed. It locks only rows it made.
"""
import hashlib
import http.client
import json
import os
import re
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone as dt_timezone
from urllib.parse import urlsplit

from django.conf import settings
from django.db import connection, connections, transaction
from django.db.models import Sum
from rest_framework.utils.encoders import JSONEncoder

from api.capacity import SetupError, stats
from engine.facts import passing_answer
from metrics.admission import subject_hash
from metrics.models import DailyCount, RateWindow
from presets import registry
from public_api import admission, keys
from public_api.calculate import calculate
from public_api.models import ApiKey, PrefillToken, UsageCounter
from public_api.request import parse_request

SENTINEL = 'zzloadsentinel'
# The name and contact reference of the run's own keys: how the next run finds what a killed one left.
MARK = 'public_api_load synthetic'
# Bouvet Island has no inhabitants, so its counts are never a visitor's.
COUNTRY = 'BV'
EVENTS = ('api_call', 'mcp_call')
ADDRESSES = 4096  # of 198.18.0.0/15, which is reserved for benchmarking
LATENCY_LIMIT_MS = 1000
STALL_LIMIT_MS = 1000
OVER_LIMIT = 20
SMALL_QUOTA = 10
LARGE_QUOTA = 1_000_000
CALCULATE_PATH = '/api/public/v1/calculate/'
MCP_PATH = '/api/public/v1/mcp/'
BASES_PATH = '/api/public/v1/bases/'
MCP_VERSION = '2026-07-28'
_LINK = {'url': '', 'expires_at': ''}  # stands for the Case link of an expected answer


def address(index):
    return f'198.18.{index // 256}.{index % 256}'


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


# ---- families and their expected answers -----------------------------------------------------------------------------

def _people(relationships, start):
    return [{'id': f'{SENTINEL}-{number}', 'relationship': relationship, 'name': f'{SENTINEL} {number}'}
            for number, relationship in enumerate(relationships, start)]


def _fifty():
    return {'deceased': {'gender': 'male'}, 'heirs': _people(['wife'] + ['son'] * 25 + ['daughter'] * 24, 0)}


def _later_deaths():
    """50 Heirs over three estates: two sons die after the Deceased, each leaving a wife and four children."""
    first = _people(['wife'] + ['son'] * 20 + ['daughter'] * 19, 0)
    theirs = ['wife', 'son', 'son', 'daughter', 'daughter']
    return {'deceased': {'gender': 'male'}, 'heirs': first,
            'deaths': [{'person': first[1]['id'], 'heirs': _people(theirs, 40)},
                       {'person': first[2]['id'], 'heirs': _people(theirs, 45)}]}


def _small():
    return {'family': {'deceased': {'gender': 'male'}, 'heirs': _people(['son'], 0)},
            'basis': {'kind': 'school', 'school': 'hanbali'}, 'include_case_link': False}


def _calculated(body):
    """What the endpoint must answer, calculated here."""
    result = calculate(parse_request(body), lambda: None, lambda case: _LINK)
    return json.loads(json.dumps(result, cls=JSONEncoder))


def _answered(family, basis):
    """`(body, expected answer)`, with every fact and offset a Country asks answered so that it calculates."""
    family = json.loads(json.dumps(family))
    body = {'family': family, 'basis': basis, 'estate': {'amount': '120000'}, 'locale': 'en'}
    for _ in range(5):
        expected = _calculated(body)
        if expected['status'] != 'refused':
            return body, expected
        if expected['reason'] != 'facts_required':
            raise SetupError(f'a load family is refused under {basis}: {expected["reason"]}')
        answers = family.setdefault('answers', [])
        for row in expected.get('questions', ()):
            if row['value'] is None:
                person = {} if row['person'] is None else {'person': row['person']}
                answers.append({'question': row['question'], 'value': passing_answer(row['question']), **person})
        for row in (expected.get('offsets') or {}).get('items', ()):
            if row['amount'] is None:
                family.setdefault({'gift': 'gifts', 'bequest': 'bequests'}[row['kind']], []).append(
                    {'person': row['person'], 'amount': '0'})
    raise SetupError(f'a load family stays refused under {basis}')


def _live():
    return [item for item in registry.choices() if not item.fixture]


def _country(item):
    return {'kind': 'country', 'preset_id': item.id, 'preset_version': item.version}


def groups():
    """`[(name, channel, keyed, body, expected)]`. The largest preset is the one with the most preset data."""
    live = _live()
    if not live:
        raise SetupError('there is no live preset')
    largest = max(live, key=lambda item: len(json.dumps(item.preset, default=str)))
    bases = (('compare', {'kind': 'compare'}), ('school', {'kind': 'school', 'school': 'hanbali'}),
             (f'preset_{largest.id}', _country(largest)))
    families = (('heirs50', _fifty()), ('later_deaths', _later_deaths()))
    calculations = {(family, basis): _answered(people, value)
                    for family, people in families for basis, value in bases}
    found = [(f'{kind}/{family}/{basis}', channel, keyed, *calculation)
             for kind, channel, keyed in (('keyless_api', 'api', False), ('keyed_api', 'api', True),
                                          ('keyless_mcp', 'mcp', False))
             for (family, basis), calculation in calculations.items()]
    found += [(f'keyless_api/heirs50/preset_{item.id}', 'api', False, *_answered(_fifty(), _country(item)))
              for item in live if item.id != largest.id]
    return found


# ---- requests --------------------------------------------------------------------------------------------------------

@dataclass
class Call:
    target: str
    channel: str  # 'api' or 'mcp'
    body: dict
    address: str
    key: object = None  # `(row, secret)` of one of the run's keys
    expected: object = None
    group: str = ''

    @property
    def ident(self):
        """What admission counts this call under."""
        return self.address if self.key is None else self.key[0].key_hash


@dataclass
class Answer:
    status: int
    data: bytes
    ms: float


def _host(target):
    """The site's own name, which a slot reached by its container name must still be sent."""
    named = [host for host in settings.ALLOWED_HOSTS if host and host[0] not in '.*']
    return named[0] if named else urlsplit(target).netloc


def _request(target, method, path, headers, body=None):
    parts = urlsplit(target)
    connector = http.client.HTTPSConnection if parts.scheme == 'https' else http.client.HTTPConnection
    started = time.perf_counter()
    sender = connector(parts.hostname, parts.port, timeout=30)
    try:
        sender.request(method, path, body, {'Host': _host(target), 'X-Forwarded-Proto': 'https', **headers})
        response = sender.getresponse()
        data = response.read()
    except (OSError, http.client.HTTPException) as error:
        raise SetupError(f'{target} did not answer: {type(error).__name__}') from None
    finally:
        sender.close()
    return Answer(response.status, data, (time.perf_counter() - started) * 1000)


def _client_headers(client):
    # The second entry stands for the edge: the app reads the client one before it.
    return {'X-Forwarded-For': f'{client}, 192.0.2.1', 'X-Mawareeth-Country': COUNTRY}


def _send(call):
    headers = {**_client_headers(call.address), 'Content-Type': 'application/json'}
    if call.key is not None:
        headers['Authorization'] = f'Bearer {call.key[1]}'
    if call.channel == 'api':
        return _request(call.target, 'POST', CALCULATE_PATH, headers, json.dumps(call.body))
    headers.update({'MCP-Protocol-Version': MCP_VERSION, 'Mcp-Method': 'tools/call',
                    'Mcp-Name': 'calculate_inheritance', 'Accept': 'application/json, text/event-stream'})
    meta = {'io.modelcontextprotocol/protocolVersion': MCP_VERSION,
            'io.modelcontextprotocol/clientCapabilities': {}}
    message = {'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call',
               'params': {'name': 'calculate_inheritance', 'arguments': call.body, '_meta': meta}}
    return _request(call.target, 'POST', MCP_PATH, headers, json.dumps(message))


def _wait_for_window(seconds=60):
    """Return with at least `seconds` left in the hourly admission window, so a part cannot straddle two."""
    left = admission.WINDOW_SECONDS - time.time() % admission.WINDOW_SECONDS
    if left < seconds:
        time.sleep(left + 1)


class Run:
    def __init__(self, targets, samples, concurrency, hashes):
        self.targets = targets
        self.samples = samples
        self.concurrency = concurrency
        self.hashes = hashes  # the file that names, by hash only, every token and key this run used
        self.lock = threading.Lock()
        self.first_day = datetime.now(dt_timezone.utc).date()
        self.tokens = set()
        self.keys = {}
        self.used_addresses = 0
        self.windows = Counter()  # ident -> calls its window must hold
        self.events = Counter()
        self.billed = Counter()  # key id -> calculations answered for it

    # ---- what the run makes

    def new_address(self):
        if self.used_addresses >= ADDRESSES:
            raise SetupError('too many samples: the run has no synthetic address left')
        self.used_addresses += 1
        return address(self.used_addresses - 1)

    def remember(self, value):
        with self.lock:
            with open(self.hashes, 'a', encoding='ascii') as handle:
                handle.write(digest(value) + '\n')

    def make_key(self, name, quota):
        self.keys[name] = keys.issue(MARK, MARK, quota)  # first, so that it is removed whatever fails next
        self.remember(self.keys[name][1])

    def send(self, call):
        """Send one call and keep the token its answer holds, before anything about the answer is judged."""
        answer = _send(call)
        found = re.findall(rb'/open/#([A-Za-z0-9_-]{43})', answer.data)
        for token in {token.decode() for token in found}:
            with self.lock:
                self.tokens.add(token)
            self.remember(token)
        return answer

    def checked(self, call, answer):
        """The status of an answer that can be trusted: 200 with the expected body, 429 or 503."""
        where = f'{call.target} ({call.group or call.channel})'
        if answer.status in (429, 503):
            return answer.status
        if answer.status != 200:
            raise SetupError(f'{where} answered {answer.status}')
        try:
            shown = json.loads(answer.data)
            if call.channel == 'mcp':
                result = shown['result']
                shown = None if result.get('isError') else result['structuredContent']
            expected = dict(call.expected)
            if 'case_link' in expected:
                del expected['case_link']
                if not re.search(r'/open/#[A-Za-z0-9_-]{43}$', shown.pop('case_link')['url']):
                    shown = None
        except (ValueError, KeyError, TypeError, AttributeError):
            shown = None
        if shown is None or shown != expected:
            raise SetupError(f'{where} did not answer what this release calculates')
        return 200

    def count(self, call, status):
        """Add an answered or over-limit call to what the database must now hold."""
        if status in (200, 429):
            self.windows[call.ident] += 1
        if status == 200:
            self.events['api_call' if call.channel == 'api' else 'mcp_call'] += 1
            if call.key is not None:
                self.billed[call.key[0].pk] += 1

    def together(self, calls, workers):
        """`[(call, status, ms)]` of calls sent concurrently."""
        pool = ThreadPoolExecutor(max_workers=workers)
        try:
            futures = [pool.submit(self.send, call) for call in calls]
            found = []
            for call, future in zip(calls, futures):
                answer = future.result()
                status = self.checked(call, answer)
                self.count(call, status)
                found.append((call, status, answer.ms))
            return found
        finally:
            # Nothing may still be writing when the rows are removed.
            pool.shutdown(wait=True, cancel_futures=True)

    # ---- before the run

    def releases(self):
        """What each target says it is; they and this command must be one release."""
        own = {'version': settings.APP_VERSION, 'release': settings.RELEASE_VERSION,
               'commit': settings.RELEASE_COMMIT_SHA or None}
        found = []
        for target in self.targets:
            answer = _request(target, 'GET', '/health/release/', {})
            try:
                shown = json.loads(answer.data)
                named = {'version': shown['version'], 'release': shown['release'], 'commit': shown.get('commit')}
            except (ValueError, KeyError, TypeError):
                raise SetupError(f'{target} did not say which release it runs') from None
            if named != own:
                raise SetupError(f'{target} runs another release than this command: {named} is not {own}')
            found.append({'url': target, **named})
        return found

    def reach(self):
        """One listing from each target, which its counter must show in this database."""
        client = self.new_address()
        for target in self.targets:
            answer = _request(target, 'GET', BASES_PATH, _client_headers(client))
            if answer.status == 404:
                raise SetupError(f'the public API is off on {target}')
            if answer.status != 200:
                raise SetupError(f'{target} answered {answer.status} to a list')
            self.windows[client] += 1
            self.events['api_call'] += 1
        if _window_count(client) != len(self.targets):
            raise SetupError('the targets do not use the database and secret key of this command')

    # ---- the phases

    def timed(self, chosen):
        """Every group, `samples` times, interleaved, each request of a group alternating between the targets."""
        calls, client, left = [], None, 0
        each = min(settings.PUBLIC_API_FREE_PER_IP_PER_HOUR, 30)
        for sample in range(self.samples):
            for index, (name, channel, keyed, body, expected) in enumerate(chosen):
                if not keyed and not left:
                    client, left = self.new_address(), each
                left -= 0 if keyed else 1
                calls.append(Call(self.targets[(sample + index) % len(self.targets)], channel, body,
                                  client or address(0), self.keys['timed'] if keyed else None, expected, name))
        return self.together(calls, self.concurrency)

    def check_links(self):
        """Every Case link that was answered must have its row, or the run timed answers without the token write."""
        hashes = [digest(token) for token in self.tokens]
        if not hashes or PrefillToken.objects.filter(token_hash__in=hashes).count() != len(hashes):
            raise SetupError('an answered Case link has no stored token')

    def burst(self):
        """One address and one small-quota key, each `OVER_LIMIT` past its limit at once, API and MCP mixed."""
        body = _small()
        expected = _calculated(body)
        _wait_for_window()
        calls = []
        for name, client, key, limit in (
                ('address', self.new_address(), None, settings.PUBLIC_API_FREE_PER_IP_PER_HOUR),
                ('key', address(0), self.keys['small'], SMALL_QUOTA)):
            calls += [Call(self.targets[number % len(self.targets)], ('api', 'mcp')[number // len(self.targets) % 2],
                           body, client, key, expected, name)
                      for number in range(limit + OVER_LIMIT)]
        found = self.together(calls, max(self.concurrency, 8))
        result = {}
        for name, limit in (('address', settings.PUBLIC_API_FREE_PER_IP_PER_HOUR), ('key', SMALL_QUOTA)):
            statuses = Counter(status for call, status, _ms in found if call.group == name)
            result[name] = {'limit': limit, 'admitted': statuses[200], 'over_limit': statuses[429],
                            'unavailable': statuses[503]}
        return result

    def stall(self):
        """With the run's own window row, then its own usage row, locked, each target must say 503 quickly."""
        body = _small()
        expected = _calculated(body)
        probes = []

        def probe(call, rows, what):
            with transaction.atomic():
                held = len(rows.select_for_update())
                during = self.send(call)
            after = self.send(call)
            statuses = [self.checked(call, during), self.checked(call, after)]
            probes.append({'target': call.target, 'channel': call.channel, 'locked': what,
                           'status': statuses[0], 'ms': round(during.ms), 'after': statuses[1],
                           'passed': bool(held) and statuses == [503, 200] and during.ms < STALL_LIMIT_MS})

        for target in self.targets:
            for channel in ('api', 'mcp'):
                _wait_for_window()
                call = Call(target, channel, body, self.new_address(), expected=expected)
                self.checked(call, self.send(call))  # which makes the row
                probe(call, RateWindow.objects.filter(scope=admission.SCOPE, subject=subject_hash(call.address)),
                      'window')
                call = Call(target, channel, body, address(0), self.keys['timed'], expected)
                probe(call, UsageCounter.objects.filter(api_key=self.keys['timed'][0]), 'usage')
        return probes

    # ---- what the database must hold

    def admission_gate(self, burst, baseline):
        wrong_windows = sum(1 for ident, expected in self.windows.items() if _window_count(ident) != expected)
        events = _event_counts(self.first_day) - baseline
        limits = all(part['admitted'] == part['limit'] and part['over_limit'] == OVER_LIMIT for part in burst.values())
        return {'passed': not wrong_windows and events == self.events and limits, 'wrong_windows': wrong_windows,
                'events': {name: events[name] for name in EVENTS},
                'admitted': {name: self.events[name] for name in EVENTS}, 'over_limit': burst}

    def usage_gate(self):
        found = {}
        for name, (row, _secret) in self.keys.items():
            used = UsageCounter.objects.filter(api_key=row).aggregate(total=Sum('count'))['total'] or 0
            found[name] = {'usage': used, 'answered': self.billed[row.pk]}
        return {'passed': all(value['usage'] == value['answered'] for value in found.values()), 'keys': found}

    def database_scan(self):
        """No table may hold the sentinel, a raw key or token, or a synthetic address of this run."""
        secrets = {secret for _row, secret in self.keys.values()}
        addresses = {address(number) for number in range(self.used_addresses)}
        hits = scan_database(self.tokens, secrets, addresses)
        return {'passed': not hits, 'hits': hits}


def _window_count(ident):
    rows = RateWindow.objects.filter(scope=admission.SCOPE, subject=subject_hash(ident))
    return rows.aggregate(total=Sum('count'))['total'] or 0


def _events(first_day):
    return DailyCount.objects.filter(country=COUNTRY, event__in=EVENTS, day__gte=first_day,
                                     day__lte=datetime.now(dt_timezone.utc).date())


def _event_counts(first_day):
    found = Counter()
    for event, total in _events(first_day).values_list('event').annotate(total=Sum('count')):
        found[event] = total
    return found


def scan_database(tokens, secrets, addresses):
    """`{table: rows}` that hold the sentinel or one of the given values, over every table."""
    prefilter = rf'{SENTINEL}|198\.1[89]\.|mwr_|[A-Za-z0-9_-]{{43}}'

    def holds(text):
        if SENTINEL in text:
            return True
        if any(found in addresses for found in re.findall(r'198\.1[89]\.[0-9]{1,3}\.[0-9]{1,3}', text)):
            return True
        if any(found in secrets for found in re.findall(r'mwr_[A-Za-z0-9_-]{43}', text)):
            return True
        return any(run[start:start + 43] in tokens for run in re.findall(r'[A-Za-z0-9_-]{43,}', text)
                   for start in range(len(run) - 42))

    hits = {}
    quote = connection.ops.quote_name
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute("SELECT schemaname, tablename FROM pg_tables "
                           "WHERE schemaname NOT IN ('pg_catalog', 'information_schema') "
                           "AND schemaname !~ '^pg_(toast_)?temp_' ORDER BY 1, 2")
            tables = cursor.fetchall()
        for schema, table in tables:
            with connection.chunked_cursor() as rows:
                rows.execute(f'SELECT r::text FROM {quote(schema)}.{quote(table)} AS r WHERE r::text ~ %s',
                             [prefilter])
                number = sum(1 for (text,) in rows if holds(text))
            if number:
                hits[table] = number
    return hits


@contextmanager
def sampled_lock_waits():
    """While the block runs, sample the longest wait for a lock of a statement on the public surface's tables."""
    tables = '|'.join(model._meta.db_table for model in (RateWindow, DailyCount, ApiKey, UsageCounter, PrefillToken))
    seen = {'longest_ms': 0.0, 'samples': 0, 'failure': None}
    stop = threading.Event()

    def sample():
        try:
            with connections['default'].cursor() as cursor:
                while not stop.is_set():
                    cursor.execute(
                        'SELECT coalesce(max(extract(epoch FROM clock_timestamp() - query_start)), 0) '
                        'FROM pg_stat_activity WHERE datname = current_database() AND pid <> pg_backend_pid() '
                        "AND state = 'active' AND wait_event_type = 'Lock' AND query ~* %s", [tables])
                    seen['longest_ms'] = max(seen['longest_ms'], float(cursor.fetchone()[0]) * 1000)
                    seen['samples'] += 1
                    stop.wait(0.01)
        except Exception as error:
            seen['failure'] = type(error).__name__
        finally:
            connections['default'].close()

    thread = threading.Thread(target=sample, daemon=True)
    thread.start()
    try:
        yield seen
    finally:
        stop.set()
        thread.join()


# ---- removal ---------------------------------------------------------------------------------------------------------

def remove(token_hashes, idents, key_ids, first_day):
    """Delete the rows of one run; `first_day` is None when it cannot have counted anything."""
    with transaction.atomic():
        PrefillToken.objects.filter(token_hash__in=token_hashes).delete()
        RateWindow.objects.filter(scope=admission.SCOPE,
                                  subject__in=[subject_hash(ident) for ident in idents]).delete()
        UsageCounter.objects.filter(api_key_id__in=key_ids).delete()
        ApiKey.objects.filter(pk__in=key_ids).delete()
        if first_day is not None:
            _events(first_day).delete()


def remove_leftovers(hashes):
    """What a killed run left: its marked keys, its synthetic windows, its counts and the tokens it wrote down."""
    written = []
    if os.path.exists(hashes):
        with open(hashes, encoding='ascii', errors='replace') as handle:
            written = [line for line in handle.read().split() if re.fullmatch('[0-9a-f]{64}', line)]
    found = list(ApiKey.objects.filter(name=MARK, contact_reference=MARK))
    remove(written, [address(number) for number in range(ADDRESSES)] + [row.key_hash for row in found],
           [row.pk for row in found],
           min(row.created_at.astimezone(dt_timezone.utc).date() for row in found) if found else None)


@contextmanager
def _only_one():
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_try_advisory_lock(hashtext('public_api_load'))")
        if not cursor.fetchone()[0]:
            raise SetupError('another load run is going on this database')
    try:
        yield
    finally:
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_unlock(hashtext('public_api_load'))")


# ---- the run ---------------------------------------------------------------------------------------------------------

def run(targets, label, samples, concurrency, hashes):
    """The result of a whole run, or SetupError when nothing it measured can be trusted. Its rows are removed."""
    if connection.vendor != 'postgresql':
        raise SetupError('the load run needs PostgreSQL')
    if not settings.PUBLIC_API_ENABLED:
        raise SetupError('the public API is off')
    targets = [target.rstrip('/') for target in targets]
    for target in targets:
        if not re.fullmatch(r'https?://[A-Za-z0-9.-]+(:[0-9]{1,5})?', target):
            raise SetupError('a --target must be only a scheme, a host and a port')
    if len(set(targets)) < 2:
        raise SetupError('give at least two different --target URLs')
    if samples < 1 or concurrency < 1:
        raise SetupError('--samples and --concurrency must be at least 1')
    started = datetime.now(dt_timezone.utc)
    with _only_one():
        remove_leftovers(hashes)
        os.close(os.open(hashes, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600))
        state = Run(targets, samples, concurrency, hashes)
        try:
            gates, releases = _gates(state)
        finally:
            remove([digest(token) for token in state.tokens],
                   [address(number) for number in range(state.used_addresses)]
                   + [row.key_hash for row, _secret in state.keys.values()],
                   [row.pk for row, _secret in state.keys.values()], state.first_day)
    return {'label': label, 'started_at': started.strftime('%Y-%m-%dT%H:%M:%SZ'),
            'finished_at': datetime.now(dt_timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'targets': releases,
            'samples': samples, 'concurrency': concurrency, 'gates': gates,
            'passed': all(gate['passed'] for gate in gates.values())}


def _gates(state):
    releases = state.releases()
    chosen = groups()
    state.make_key('timed', LARGE_QUOTA)
    state.make_key('small', SMALL_QUOTA)
    baseline = _event_counts(state.first_day)
    state.reach()

    with sampled_lock_waits() as waits:
        found = state.timed(chosen)
        state.check_links()
        burst = state.burst()
    if waits['failure'] or not waits['samples']:
        raise SetupError(f'lock waits could not be sampled: {waits["failure"]}')

    latency = {}
    for name, *_rest in chosen:
        measured = stats([ms for call, _status, ms in found if call.group == name], budget=LATENCY_LIMIT_MS)
        # A 429 or 503 is quick and calculates nothing, so one of them fails its group.
        answered = sum(1 for call, status, _ms in found if call.group == name and status == 200)
        latency[name] = {'n': measured['n'], 'answered': answered,
                         **{key: round(measured[key], 1) for key in ('p50', 'p95', 'max')},
                         'passed': measured['passed'] and answered == measured['n']}
    unavailable = sum(1 for _call, status, _ms in found if status == 503)
    gates = {
        'latency': {'passed': all(group['passed'] for group in latency.values()), 'groups': latency},
        'admission': state.admission_gate(burst, baseline),
        'usage': state.usage_gate(),
        'lock_wait': {'passed': unavailable == 0 and waits['longest_ms'] < settings.PUBLIC_API_STORE_TIMEOUT_MS,
                      'longest_ms': round(waits['longest_ms'], 1), 'samples': waits['samples'],
                      'unavailable': unavailable},
    }
    probes = state.stall()
    gates['stall'] = {'passed': all(probe['passed'] for probe in probes), 'probes': probes}
    gates['database_scan'] = state.database_scan()
    return gates, releases
