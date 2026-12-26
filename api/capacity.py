"""Repeatable release-image capacity workloads; the only saved-case writes are the autosave worker's."""
import base64
import copy
import gzip
import json
import math
import multiprocessing
import os
import random
import secrets
import select
import signal
import sys
import traceback
import threading
import time
from contextlib import ExitStack, contextmanager
from unittest.mock import patch
from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.sessions.models import Session
from django.db import connection, connections
from django.test import Client

from api import snapshots
from api.preview import bequest_choices
from api.throttling import CaseWriteThrottle, CasePreviewThrottle
from metrics import record as metrics_record
from calc.adapters import family_from_session, basis_from_madhab
from presentation import outcome as evaluate_outcome
from engine.contracts.basis import CountryBasis, ResolvedBasis
from engine.contracts.errors import ContractError
from engine import fact_questions, offset_questions
from engine.facts import passing_answer
from engine.queries import placement_options
from engine.rule_set import school_rule_set
from engine.contracts.presented import parse_presented_result
from presets import registry

NETWORK = dict(rtt_ms=150, down_kbps=1600, up_kbps=750, render_ms=100)
ENGINE_BUDGET_MS = 200
TOTAL_BUDGET_MS = 1000
WORKLOADS = ("standard_school", "standard_compare", "fifty_compare", "later_deaths_compare", "disagree_compare")
# Measured for every live Country version, and for any version named with `--country`.
COUNTRY_WORKLOADS = ("standard", "fifty")
# Beside those, for every measured version with Obligatory-bequest rules; and, when there is one, the School and
# compare answers that offer it in the bequest prompt.
BEQUEST_WORKLOAD = "bequest"
PROMPT_WORKLOADS = ("bequest_prompt_school", "bequest_prompt_compare")
INTERVIEW_WORKLOADS = ("school", "compare", "two_later_deaths")
INTERVIEW_ACTIONS = ("add", "bulk_add", "edit", "delete", "drop", "undo")
INTERVIEW_BASE_HEIRS = 47
# Only the harness's Clients can bypass throttles while the patch is installed.
marker = secrets.token_hex(24)


# The autosave worker runs beside the writers for this long, then gets this long after they stop to land a save.
AUTOSAVE_WINDOW_S = 30
AUTOSAVE_SETTLE_S = 15
# One autosave a second, as an Interview tab sends at most (web/src/interview/autosave.ts DEBOUNCE_MS = 1000).
# At 20 ms the worker held the case lock and the harness's one Python process about 20 times a second,
# which no browser does, and the production gate of 2026-11-28 measured that load, not the release.
AUTOSAVE_PACE_S = 1.0

# The contention writer stands for the other deployment slot: another process, on another core. As a
# thread here it shared this process's GIL with the timed sampler, so a sample waited for the writer's
# Python work as well as for its locks, and the gate measured the harness, not the release (Dec 2026:
# two_later_deaths sat at 930-1040 ms p95 on a host whose CPU explained about 60% of it, and failed
# four of seven deploys). Where fork is available (Linux: the release image and CI) the writer gets
# its own process; elsewhere it stays a thread, which only overstates the time.
# A plain os.fork, not multiprocessing.Process: the test runner's --parallel workers are daemonic, and
# a daemonic process may not start a multiprocessing child. The context only supplies shared Events.
FORK = multiprocessing.get_context("fork") if hasattr(os, "fork") else None

# How long the contention writer rests between its edits: a random time in this range, so still several edits
# a second, faster than a person. It used to rest 2 ms. A sample that lost the race then retried in step
# with the writer and could lose again for seconds (Dec 2026: 109 conflicts in 20 samples and one of 16.7 s
# failed the Saudi Arabia deploy, whose engine took 3 ms). The shortest rest leaves
# time for a retry, and the random part keeps the two out of step.
CONTENTION_PAUSE_S = (0.1, 0.2)
# On a slow host one refused save and its retry outlast that rest, and the writer is back in the queue for the case
# lock before each retry (Dec 2026: 200 refusals in a row on a slow CI runner). So it also rests at least as long
# as its own last edit took, up to twice that, within this limit: `await_edit` gives an edit 10 seconds to land.
CONTENTION_REST_MAX_S = 3.0
# Before every fifth sample the sampler waits, outside the timer, until the writer has landed another edit.
# Samples follow each other without a person's pause, so on the production host the writer's edits kept
# meeting a newer revision and it often landed none: the workload then passed without any contention.
CONTENTION_EVERY = 5


class SetupError(Exception):
    pass


def country_versions(named=()):
    """The Country versions to measure and a registry that resolves them: every live one, plus `named`
    ("sa@2022-06-17"), which may be unregistered. The registry is a copy for this process only, so measuring a
    version before its go-live never offers it to a visitor: the app's own processes keep their registry."""
    today = registry._today()
    built = registry.default_registry()
    live = built.choices(today)
    extra = {}
    for text in named:
        preset_id, _, version = text.partition("@")
        candidate = built._candidates.get((preset_id, version))
        if candidate is None:
            raise SetupError(f"no Country version file {text!r}")
        if version > today.isoformat():
            raise SetupError(f"Country version {text!r} is not in force yet")
        extra[(preset_id, version)] = candidate.version
    measured = {(item.id, item.version): item for item in live} | extra
    scoped = copy.copy(built)
    def status(day):
        eligible, problems = built._status(day)
        return {**eligible, **extra}, problems
    scoped._status = status
    return [measured[key] for key in sorted(measured)], {(item.id, item.version) for item in live}, scoped


def contention_rest(took):
    """How long the contention writer rests after an edit that took `took` seconds."""
    return max(random.uniform(*CONTENTION_PAUSE_S), min(random.uniform(1, 2) * took, CONTENTION_REST_MAX_S))


def stats(values, busy=0, conflicts=0, budget=None):
    ordered = sorted(values)
    percentile = lambda q: ordered[max(0, math.ceil(len(ordered)*q)-1)]
    return dict(n=len(values), p50=percentile(.5), p95=percentile(.95), max=max(values),
                busy=busy, conflicts=conflicts, passed=budget is None or percentile(.95) < budget)


class Harness:
    def __init__(self):
        self.keys = set()
        # The last request's timings, per thread: the contention writer shares this Harness.
        self.seen = threading.local()
        # While a person reads the cascade confirmation, the contention writer holds off (`hold`), and
        # says so once its write in flight has finished (`held`). Only set while a writer runs. They
        # cross into the writer's process when it has one, so they are made before it forks.
        self.hold = (FORK or threading).Event()
        self.held = (FORK or threading).Event()
        self.contending = False
        # The edits the contention writer has landed, and whether it has ended. Shared with its process too.
        self.edits = (FORK or multiprocessing).Value("i", 0)
        self.writer_ended = (FORK or threading).Event()
        hosts = [h for h in settings.ALLOWED_HOSTS if h != "*"]
        self.host = hosts[0].lstrip(".") if hosts else "localhost"

    def client(self):
        client = Client(HTTP_HOST=self.host, HTTP_X_CAPACITY_CHECK=marker)
        # Register the key before any view runs, including views that raise after saving.
        self.keys.add(client.session.session_key)
        return client

    def request(self, client, method, path, data=None):
        # Measure actual application bytes (JSON body, query and request/response headers).
        payload = json.dumps(data, separators=(",", ":")) if data is not None else ""
        started = time.perf_counter()
        try:
            response = client.generic(method, path, payload, content_type="application/json", secure=True)
        finally:
            self.seen.request_ms = (time.perf_counter() - started) * 1000
            morsel = client.cookies.get(settings.SESSION_COOKIE_NAME)
            if morsel:
                self.keys.add(morsel.value)
        request = response.wsgi_request
        self.seen.lock_wait_ms = getattr(request, "case_lock_wait_ms", None)
        request_bytes = len(payload.encode()) + len((method + " " + path + " HTTP/1.1\r\n").encode())
        request_bytes += sum(len(str(k).encode()) + len(str(v).encode()) + 4 for k, v in request.headers.items()) + 2
        response_bytes = len(f"HTTP/1.1 {response.status_code} {response.reason_phrase}\r\n".encode())
        # The edge compresses responses (Caddyfile `encode zstd gzip`): count the body as gzip, the
        # more conservative of the two, at Caddy's default level 5.
        response_bytes += len(gzip.compress(response.content, 5)) + sum(len(k.encode())+len(v.encode())+4 for k,v in response.items()) + 2
        response_bytes += sum(len(m.OutputString().encode()) + 14 for m in response.cookies.values())
        return response, request_bytes, response_bytes

    def write(self, client, case, method, suffix, body):
        data = {**body, **({"case_id": case["id"], "expected_revision": case["revision"]} if case else {})}
        response, _, _ = self.request(client, method, "/api/v1/case/" + suffix, data)
        if response.status_code not in (200, 201):
            raise SetupError()
        return response.json()["case"]

    def build(self, name):
        client = self.client()
        case = self.write(client, None, "POST", "", {})
        case = self.write(client, case, "PUT", "deceased/", dict(gender="male", estate="120000"))
        if name in ("standard_school", "bequest_prompt_school"):
            case = self.write(client, case, "PATCH", "", dict(madhab="hanbali"))
        relationships = (["wife"] + ["son"]*25 + ["daughter"]*24 if name in ("fifty_compare", "fifty") else
                         ["wife", "son"] if name == "later_deaths_compare" else
                         ["grandfather", "brother"] if name == "disagree_compare" else
                         ["wife", "son", "daughter", "son"] if name in (BEQUEST_WORKLOAD, *PROMPT_WORKLOADS) else
                         ["wife", "father", "mother", "son", "daughter"])
        for relationship in relationships:
            case = self.write(client, case, "POST", "heirs/", dict(relationship=relationship))
        if name in (BEQUEST_WORKLOAD, *PROMPT_WORKLOADS):
            if settings.SNAPSHOT_WRITE_VERSION == 1:
                raise SetupError("the bequest workloads need SNAPSHOT_WRITE_VERSION=2: schema 1 has no lineage")
            # The second son died before the deceased and left a son and a daughter.
            parent = [r["id"] for r in case["heirs"] if r["relationship"] == "son"][-1]
            case = self.write(client, case, "PUT", f"heirs/{parent}/", dict(relationship="son", status="died_before_or_with"))
            for relationship in ("son_of_son", "daughter_of_son"):
                case = self.write(client, case, "POST", "heirs/", dict(relationship=relationship, anchor=parent))
        if name == "later_deaths_compare":
            son = next(r["id"] for r in case["heirs"] if r["relationship"] == "son")
            case = self.write(client, case, "POST", "deaths/", dict(heir_id=son))
            case = self.write(client, case, "POST", "heirs/", dict(relationship="son", layer=son))
            grandson = next(r["id"] for r in case["deaths"][0]["heirs"] if r["relationship"] == "son")
            case = self.write(client, case, "POST", "deaths/", dict(heir_id=grandson, first=son))
            case = self.write(client, case, "POST", "heirs/", dict(relationship="son", layer=grandson))
        return client, case

    def build_country(self, name, item):
        """A Case pinned to the Country version `item`, with every fact it asks answered so that it calculates."""
        client, case = self.build(name)
        case = self.write(client, case, "PATCH", "", dict(basis=dict(
            kind="country", preset_id=item.id, preset_version=item.version)))
        family, _ = family_from_session(case, names=False)
        for fact in fact_questions(family, item.rule_set):
            answer = dict(question=fact.question, person=fact.person, value=passing_answer(fact.question))
            if fact.question == "died_before_law":
                answer["date"] = item.rule_set.settings["applies_from"]
            case = self.write(client, case, "PATCH", "", dict(answer=answer))
        family, _ = family_from_session(case, names=False)
        for fact in offset_questions(family, item.rule_set):
            case = self.write(client, case, "PATCH", "", dict(offset=dict(kind=fact.kind, person=fact.person, amount="0")))
        return client, case

    def measure(self, client, case, samples, contention, resolved, rule_set=None, expected_status="available",
                engine_budget=None):
        """The engine, placement and end-to-end phases of one workload."""
        family, _ = family_from_session(case, names=False, offsets=bool(case.get("offsets")))
        durations = []
        for _ in range(samples):
            start = time.perf_counter(); evaluate_outcome(family, resolved, rule_set)
            durations.append((time.perf_counter()-start)*1000)
        engine = stats(durations, budget=engine_budget)
        # The Interview's per-person placement query, on the same family and under the same budget.
        rules = rule_set or school_rule_set(case["madhab"] or "hanbali")
        durations = []
        for _ in range(samples):
            start = time.perf_counter()
            placement_options(family, rules, estate=1, deceased_gender=case["deceased"]["gender"])
            durations.append((time.perf_counter()-start)*1000)
        placement = stats(durations, budget=ENGINE_BUDGET_MS)
        values = []; busy = conflicts = 0
        first = case["revision"]
        with self.contention(client, case, expected_status, contention):
            for index in range(samples):
                if index % CONTENTION_EVERY == 0:
                    self.await_edit()
                case, duration, counts = self.sample(client, case, 120000 + index%2, expected_status)
                values.append(duration); busy += counts["busy"]; conflicts += counts["conflicts"]
        # Each sample writes one revision; the rest are the contention writer's, and show that it ran.
        return dict(engine=engine, placement=placement, end_to_end=dict(
            stats(values, busy, conflicts, TOTAL_BUDGET_MS), contending_edits=case["revision"] - first - samples))

    def sample(self, client, case, value, expected_status="available", step=None):
        """Time one write plus the validated preview. `step(case)` is (method, path, body) for an
        Interview action; without it the write is the 8.11 estate-amount change."""
        started = time.perf_counter()
        counts = dict(busy=0, conflicts=0)
        # One record per attempt (retries and the cascade probe included): where the time went.
        attempts = counts["attempts"] = []
        up = down = 0
        confirm = False
        paused_ms = 0.0
        holding = False
        for attempt in range(200):
            method, path, data = step(case) if step else (
                "PUT", "/api/v1/case/deceased/", dict(gender="male", estate=str(value)))
            data = {**data, "case_id": case["id"], "expected_revision": case["revision"],
                    **({"confirm_cascade": True} if confirm else {})}
            if method == "DELETE":
                # A DELETE carries its input in the query string.
                path += "?" + urlencode({k: str(v).lower() if isinstance(v, bool) else v for k, v in data.items()})
                data = None
            response, sent, received = self.request(client, method, path, data)
            up += sent; down += received
            attempt = dict(kind="write", outcome="ok", status=response.status_code, write_ms=round(self.seen.request_ms, 2),
                                 lock_wait_ms=self.seen.lock_wait_ms, request_bytes=sent, response_bytes=received)
            attempts.append(attempt)
            if response.status_code == 409:
                body = response.json()
                attempt["outcome"] = "conflict"
                if method == "DELETE" and body.get("error") == "cascade_unconfirmed":
                    attempt["outcome"] = "cascade_probe"
                    # The cascade probe: confirm the exact impact, as the Interview's dialog does. A person
                    # takes seconds to read it, and the contention writer would otherwise take the case
                    # lock in that gap, so a sample paid a conflict no browser sees. The writer
                    # holds off from here until the confirmed write is done; the wait for its write in
                    # flight is reading time, not server time, so it is left out of the sample.
                    if self.contending and not confirm:
                        paused = time.perf_counter()
                        self.held.clear(); self.hold.set(); holding = True
                        if not self.held.wait(10):
                            raise SetupError("the contention writer did not hold off")
                        paused_ms += (time.perf_counter() - paused) * 1000
                        attempt["paused_ms"] = round((time.perf_counter() - paused) * 1000, 2)
                    confirm = True
                    continue
                counts["conflicts"] += 1
                case = body["case"]
            elif response.status_code == 503 and response.json().get("error") == "busy":
                attempt["outcome"] = "busy"
                counts["busy"] += 1
            elif response.status_code in (200, 201):
                case = response.json()["case"]
                break
            else:
                raise SetupError()
        else:
            raise SetupError()
        if holding:
            # Only the sampler that asked the writer to hold off lets it go (the writer samples too).
            self.hold.clear()
        for attempt in range(200):
            response, sent, received = self.request(client, "GET", "/api/v1/case/preview/?case_id=" + case["id"])
            up += sent; down += received
            attempt = dict(kind="preview", outcome="ok", status=response.status_code, preview_ms=round(self.seen.request_ms, 2),
                           validation_ms=0.0, lock_wait_ms=self.seen.lock_wait_ms,
                           request_bytes=sent, response_bytes=received)
            attempts.append(attempt)
            if response.status_code == 200:
                checked = time.perf_counter()
                try:
                    body = response.json()
                    if not isinstance(body, dict) or body.get("status") != expected_status:
                        raise SetupError()
                    revision = body.get("revision")
                    # The contention writer edits the same case, so a newer revision is a real
                    # answer; an older one would be stale numbers.
                    if type(revision) is not int or revision < max(1, case["revision"]):
                        raise SetupError()
                    parse_presented_result(body.get("presented"))
                except (ValueError, ContractError):
                    raise SetupError() from None
                finally:
                    attempt["validation_ms"] = round((time.perf_counter() - checked) * 1000, 2)
                break
            if response.status_code == 409:
                attempt["outcome"] = "conflict"
                counts["conflicts"] += 1
            elif response.status_code == 503 and response.json().get("error") == "busy":
                attempt["outcome"] = "busy"
                counts["busy"] += 1
            else:
                raise SetupError()
        else:
            raise SetupError()
        server = (time.perf_counter()-started)*1000 - paused_ms
        model = 2*NETWORK["rtt_ms"] + up*8/NETWORK["up_kbps"] + down*8/NETWORK["down_kbps"] + NETWORK["render_ms"]
        return case, server + model, counts

    def await_edit(self, timeout=10):
        """Wait until the contention writer, if one runs, has landed another edit. The next sample then starts
        from a revision that is no longer current, as a tab does when the Case was edited elsewhere."""
        before = self.edits.value
        deadline = time.monotonic() + timeout
        while self.contending and self.edits.value == before:
            if self.writer_ended.is_set():
                return  # It failed: `contention` reports that when it closes.
            if time.monotonic() > deadline:
                raise SetupError("the contention writer landed no edit")
            time.sleep(.002)

    @contextmanager
    def contention(self, client, case, expected_status, enabled=True):
        """Run a second writer on the same Case, as the other deployment slot does during a handover.

        It runs in its own process where fork is available (see FORK), so start it before any other
        thread of this process: a fork copies only the calling thread."""
        if not enabled:
            yield
            return
        stop = (FORK or threading).Event()
        self.writer_ended.clear()
        errors = []
        writer = self.client(); writer.cookies = client.cookies.copy()
        def compete():
            current = case
            try:
                while not stop.is_set():
                    if self.hold.is_set():
                        self.held.set(); stop.wait(.002); continue
                    began = time.perf_counter()
                    current, _, _ = self.sample(writer, current, 120002, expected_status)
                    with self.edits.get_lock():
                        self.edits.value += 1
                    stop.wait(contention_rest(time.perf_counter() - began))
            finally:
                self.writer_ended.set()
        if FORK:
            # The writer's process opens its own database connection; it must not share this one.
            connections.close_all()
            read_end, write_end = os.pipe()
            sys.stdout.flush(); sys.stderr.flush()
            pid = os.fork()
            if pid == 0:
                os.close(read_end)
                self._compete_process(compete, write_end)
            os.close(write_end)
        else:
            def run():
                try:
                    compete()
                except Exception:
                    errors.append(True)
                finally:
                    connections.close_all()
            thread = threading.Thread(target=run, daemon=True)
            thread.start()
        self.contending = True
        try:
            yield
        finally:
            self.contending = False
            self.hold.clear()
            stop.set()
            if FORK:
                if not self._reap(pid, read_end):
                    errors.append(True)
            else:
                thread.join(30)
                if thread.is_alive():
                    raise SetupError("the contention writer did not stop")
        if errors:
            raise SetupError("the contention writer failed")

    def _compete_process(self, compete, write_end):
        """The contention writer's forked process: write, then report its session keys and exit, never
        returning into the caller's stack (it holds the test runner's and the command's frames)."""
        code = 1
        try:
            try:
                compete()
                code = 0
            except Exception:
                traceback.print_exc()
            # Its sessions, including any it rotated, are the parent's to delete.
            data = memoryview(json.dumps(sorted(self.keys)).encode())
            while data:
                data = data[os.write(write_end, data):]
            connections.close_all()
        except BaseException:
            traceback.print_exc()
            code = 1
        finally:
            sys.stdout.flush(); sys.stderr.flush()
            os._exit(code)

    def _reap(self, pid, read_end, timeout=30):
        """Wait for the writer's process, take its session keys; False when it failed or had to be killed."""
        deadline = time.monotonic() + timeout
        chunks = []
        try:
            # Read as it writes (a long list would fill the pipe), until it exits and the pipe closes.
            while (left := deadline - time.monotonic()) > 0:
                if select.select([read_end], [], [], min(left, .1))[0]:
                    chunk = os.read(read_end, 65536)
                    if not chunk:
                        break
                    chunks.append(chunk)
            else:
                os.kill(pid, signal.SIGKILL)
                os.waitpid(pid, 0)
                raise SetupError("the contention writer did not stop")
        finally:
            os.close(read_end)
        _, status = os.waitpid(pid, 0)
        try:
            self.keys.update(json.loads(b"".join(chunks) or b"[]"))
        except ValueError:
            return False
        return os.waitstatus_to_exitcode(status) == 0

    def refused_by_staged_writer(self, client, response):
        """Whether a refused setup save is the staged writer's `unsupported_content` refusal of content it holds
        back: SNAPSHOT_WRITE_EXTENDED is off and the live Case has a relationship outside the writer's set, a
        Country pin or answers. Any other refusal is a setup failure."""
        if snapshots.write_extended():
            return False
        try:
            if response.json().get("code") != "unsupported_content":
                return False
            current, _, _ = self.request(client, "GET", "/api/v1/case/")
            case = current.json()["case"]
            allowed = set(snapshots.writer_content()[0])
            rows = [*(case.get("heirs") or ()), *(case.get("died_before") or ()),
                    *(heir for death in case.get("deaths") or () for heir in death.get("heirs") or ())]
            return bool(case.get("country") or case.get("answers") or case.get("offsets")
                        or any(row.get("relationship") not in allowed for row in rows))
        except (ValueError, KeyError, TypeError, AttributeError):
            return False

    @contextmanager
    def autosaving(self, client, case, enabled=True):
        """Link the Case to a Saved case of a throwaway account, then run an autosave worker on it.

        It posts autosave for the latest working revision, as the Interview does after accepted changes,
        beside the contention writer. Yields the counts it reached and `start`, which starts the worker:
        the caller starts the contention writer first, which forks. The account and its row are removed."""
        result = dict(attempts=0, saved=0, stale=0, conflicts=0, other=0)
        if not enabled:
            yield result, lambda: None
            return
        user = get_user_model().objects.create_user(username="capacity-" + secrets.token_hex(6))
        stop = threading.Event()
        errors = []
        thread = None
        try:
            client.force_login(user)
            self.keys.add(client.cookies[settings.SESSION_COOKIE_NAME].value)
            response, _, _ = self.request(client, "POST", "/api/v1/saved-cases/", dict(case_id=case["id"]))
            if response.status_code == 400 and self.refused_by_staged_writer(client, response):
                # While SNAPSHOT_WRITE_EXTENDED is off the writer refuses content a pre-Epic-14 rollback image
                # cannot read, and later deaths derive such codes (a daughter is the grandson's paternal_aunt).
                # This workload's autosave cannot be measured until the rollout turns the writer on.
                result["skipped"] = "unsupported_content"
                yield result, lambda: None
                return
            if response.status_code != 201:
                raise SetupError()
            worker = self.client(); worker.cookies = client.cookies.copy()
            def attempt():
                current, _, _ = self.request(worker, "GET", "/api/v1/case/")
                working = current.json()["case"]
                answer, _, _ = self.request(worker, "POST", "/api/v1/saved-cases/autosave/",
                                            dict(case_id=working["id"], case_revision=working["revision"]))
                result["attempts"] += 1
                code = answer.status_code
                if code == 200:
                    result["saved"] += 1
                elif code == 409 and answer.json().get("code") == "case_revision_stale":
                    result["stale"] += 1
                elif code == 409:
                    result["conflicts"] += 1
                elif code == 503 or code == 400:
                    # Busy, or a state that cannot be saved right now: nothing was written.
                    result["other"] += 1
                else:
                    raise SetupError(f"autosave answered {code}")
            def run():
                deadline = time.monotonic() + AUTOSAVE_WINDOW_S
                try:
                    # Beside the writers for the window, or until asked to stop once a save landed.
                    while time.monotonic() < deadline and not (stop.is_set() and result["saved"]):
                        attempt()
                        stop.wait(AUTOSAVE_PACE_S)
                    # On a slow host every attempt in the window can read a revision the writers have
                    # already replaced. Once they stop, one save still proves the write path (the first
                    # production run of this check, 2026-11-28, failed here with no save).
                    if not result["saved"]:
                        stop.wait()
                        settle = time.monotonic() + AUTOSAVE_SETTLE_S
                        while not result["saved"] and time.monotonic() < settle:
                            attempt()
                            time.sleep(.02)
                except Exception as error:
                    errors.append(error)
                finally:
                    connections.close_all()
            thread = threading.Thread(target=run, daemon=True)
            try:
                yield result, thread.start
            finally:
                stop.set()
                if thread.ident is not None:
                    thread.join(AUTOSAVE_SETTLE_S + 25)
                    if thread.is_alive():
                        raise SetupError("the autosave worker did not stop")
            if thread.ident is None:
                raise SetupError("the autosave worker was never started")
            if errors:
                raise SetupError(f"the autosave worker failed: {errors[0]!r}") from errors[0]
            if not result["saved"]:
                raise SetupError(f"no autosave landed: {result}")
        finally:
            user.delete()

    def command(self, client, case, method, suffix, body):
        """An untimed write that retries a conflict or busy answer; resets and seeding use it."""
        for _ in range(200):
            data = {**body, "case_id": case["id"], "expected_revision": case["revision"]}
            response, _, _ = self.request(client, method, "/api/v1/case/" + suffix, data)
            if response.status_code in (200, 201):
                return response.json()["case"]
            if response.status_code == 409:
                case = response.json()["case"]
            elif not (response.status_code == 503 and response.json().get("error") == "busy"):
                raise SetupError()
        raise SetupError()

    def build_interview(self, name):
        """A Case that the Interview actions take to at most 50 Heirs in the first estate."""
        client = self.client()
        case = self.write(client, None, "POST", "", {})
        case = self.write(client, case, "PUT", "deceased/", dict(gender="male", estate="120000"))
        if name == "school":
            case = self.write(client, case, "PATCH", "", dict(madhab="hanbali"))
            relationships = ["wife", "father", "mother", "son", "daughter"]
        else:
            relationships = ["wife"]
        rest = INTERVIEW_BASE_HEIRS - len(relationships)
        relationships += ["son"] * math.ceil(rest/2) + ["daughter"] * (rest//2)
        case = self.write(client, case, "POST", "heirs/bulk/", dict(heirs=[dict(relationship=r) for r in relationships]))
        if name == "two_later_deaths":
            son = next(r["id"] for r in case["heirs"] if r["relationship"] == "son")
            case = self.write(client, case, "POST", "deaths/", dict(heir_id=son))
            case = self.write(client, case, "POST", "heirs/", dict(relationship="son", layer=son))
            grandson = next(r["id"] for r in case["deaths"][0]["heirs"] if r["relationship"] == "son")
            case = self.write(client, case, "POST", "deaths/", dict(heir_id=grandson, first=son))
            case = self.write(client, case, "POST", "heirs/", dict(relationship="son", layer=grandson))
        if len(case["heirs"]) != INTERVIEW_BASE_HEIRS:
            raise SetupError()
        return client, case

    def interview_steps(self, name, case):
        """The timed write of each action, from the seeded Case; also its snapshot for resets and Undo."""
        snapshot = case["snapshot"]
        daughter = next(r["id"] for r in reversed(case["heirs"]) if r["relationship"] == "daughter")
        # The cascade probe needs someone whose removal drops a later estate.
        target = case["deaths"][0]["heir_id"] if name == "two_later_deaths" else daughter
        # Blocked-but-valid relatives stay addable, so a blocked place is a fair drop target. The
        # schema 1 writer refuses edges, so it only takes a drop onto the deceased.
        # The drop must also be a relative the persisting writer accepts, or the autosave beside it is refused
        # (while SNAPSHOT_WRITE_EXTENDED is off, only the pre-Epic-14 relationship codes).
        savable = set(snapshots.writer_content()[0])
        places = [(anchor, entry) for anchor, entries in case["placement"].items()
                  if (anchor == "root") == (settings.SNAPSHOT_WRITE_VERSION == 1) for entry in entries
                  if entry["relationship"] in savable]
        drop = next(((a, e["relationship"]) for a, e in sorted(places, key=lambda p: p[1]["blocked"])), None)
        if drop is None:
            raise SetupError()
        base = "/api/v1/case/"
        # Undo uploads its snapshot gzipped+base64 (`snapshot_gz`), as the browser does, so the
        # harness measures the smaller request the Interview actually sends.
        snapshot_gz = base64.b64encode(
            gzip.compress(json.dumps(snapshot, separators=(",", ":")).encode(), 5)).decode()
        return dict(
            add=lambda c: ("POST", base + "heirs/", dict(relationship="son")),
            bulk_add=lambda c: ("POST", base + "heirs/bulk/", dict(heirs=[dict(relationship="daughter")]*3)),
            # Same gender: a person linked into a later estate keeps their gender, and the relationship still changes.
            edit=lambda c: ("PUT", base + "heirs/" + daughter + "/", dict(relationship="sister", name="Edited")),
            delete=lambda c: ("DELETE", base + "heirs/" + target + "/", {}),
            drop=lambda c: ("POST", base + "heirs/", dict(relationship=drop[1], anchor=drop[0])),
            undo=lambda c: ("POST", base + "restore/", dict(snapshot_gz=snapshot_gz)),
        ), snapshot

    def run_interview(self, samples, contention):
        """Time the six family actions through to a validated current-revision preview."""
        evidence = {}
        meta = {}
        autosave = {}
        for name in INTERVIEW_WORKLOADS:
            client, case = self.build_interview(name)
            steps, snapshot = self.interview_steps(name, case)
            meta[name] = dict(base_heirs=INTERVIEW_BASE_HEIRS, actions=list(INTERVIEW_ACTIONS),
                              later_deaths=len(case["deaths"]), school="hanbali" if name == "school" else "compare")
            evidence[name] = {}
            # The login comes first: the contention writer copies the session cookie the login issued.
            # The contention writer forks, so it starts before the autosave worker's thread does.
            with self.autosaving(client, case, contention) as (saves, start_autosave), \
                    self.contention(client, case, "available", contention):
                start_autosave()
                autosave[name] = saves
                for action in INTERVIEW_ACTIONS:
                    values = []; busy = conflicts = 0; phases = []; edits = self.edits.value
                    for _ in range(samples):
                        # Resetting, and the change an Undo reverses, happen outside the timer.
                        case = self.command(client, case, "POST", "restore/", dict(snapshot=snapshot))
                        if action == "undo":
                            case = self.command(client, case, "POST", "heirs/", dict(relationship="son"))
                        case, duration, counts = self.sample(client, case, None, "available", steps[action])
                        values.append(duration); busy += counts["busy"]; conflicts += counts["conflicts"]
                        phases.append(counts["attempts"])
                    evidence[name][action] = dict(
                        stats(values, busy, conflicts, TOTAL_BUDGET_MS), samples_ms=[round(v, 2) for v in values],
                        attempts=phases, contending_edits=self.edits.value - edits)
        return evidence, meta, autosave

    def run(self, samples=20, contention=True, interview=False, device="model", network="model",
            countries=()):
        if connection.vendor != "postgresql" or samples < 1:
            raise SetupError()
        result = dict(commit=settings.RELEASE_COMMIT_SHA, model=NETWORK.copy(), device=device,
                      network=dict(label=network, **NETWORK), workloads={},
                      contention_writer=("process" if FORK else "thread") if contention else None)
        try:
            with ExitStack() as stack:
                # Only these Clients bypass throttles; concurrent real requests keep their limits.
                for cls in (CaseWriteThrottle, CasePreviewThrottle):
                    original = cls.allow_request
                    stack.enter_context(patch.object(cls, "allow_request", lambda throttle, request, view, original=original:
                        True if request.META.get("HTTP_X_CAPACITY_CHECK") == marker else original(throttle, request, view)))
                # Nor do they count in the product metrics: the first deploys after Epic 12 each added
                # 8 started Cases and their previews and saves to the production DailyCounts.
                original_counted = metrics_record.counted
                stack.enter_context(patch.object(metrics_record, "counted", lambda request, original=original_counted:
                    request.META.get("HTTP_X_CAPACITY_CHECK") != marker and original(request)))
                for name in WORKLOADS:
                    client, case = self.build(name)
                    expected_status = "choose_school" if name == "disagree_compare" else "available"
                    result["workloads"][name] = self.measure(
                        client, case, samples, contention, basis_from_madhab(case["madhab"]),
                        expected_status=expected_status,
                        engine_budget=ENGINE_BUDGET_MS if name.startswith("standard_") else None)
                versions, live, scoped = country_versions(countries)
                result["countries"] = [dict(preset_id=item.id, preset_version=item.version,
                                            live=(item.id, item.version) in live) for item in versions]
                with patch.object(registry, "default_registry", lambda: scoped):
                    for item in versions:
                        resolved = ResolvedBasis(CountryBasis(item.id, item.version), item.rule_set.school)
                        for name in (*COUNTRY_WORKLOADS, *((BEQUEST_WORKLOAD,) if item.rule_set.bequest else ())):
                            client, case = self.build_country(name, item)
                            result["workloads"][f"country_{item.id}_{item.version}_{name}"] = self.measure(
                                client, case, samples, contention, resolved, item.rule_set,
                                engine_budget=ENGINE_BUDGET_MS if name in ("standard", BEQUEST_WORKLOAD) else None)
                    for name in PROMPT_WORKLOADS if any(item.rule_set.bequest for item in versions) else ():
                        client, case = self.build(name)
                        if not bequest_choices(case):
                            raise SetupError("the bequest prompt is not offered, so it cannot be measured")
                        result["workloads"][name] = self.measure(
                            client, case, samples, contention, basis_from_madhab(case["madhab"]))
                if interview:
                    result["interview"], result["workload"], autosave = self.run_interview(samples, contention)
                    if contention:
                        result["autosave"] = autosave
            # The 8.11 and Country workloads decide `passed`; the Interview mix is reported beside it.
            result["passed"] = all(phase["passed"] for workload in result["workloads"].values() for phase in workload.values())
            if "interview" in result:
                result["interview_passed"] = all(
                    phase["passed"] for workload in result["interview"].values() for phase in workload.values())
            return result
        finally:
            Session.objects.filter(session_key__in=self.keys).delete()
