import io
import json
import os
import tempfile
import threading
from pathlib import Path
from unittest import skipUnless
from unittest.mock import patch
from django.contrib.sessions.models import Session
from django.core.management import call_command
from django.db import connection
from django.test import TransactionTestCase, override_settings
from api.capacity import (BEQUEST_WORKLOAD, CONTENTION_PAUSE_S, COUNTRY_WORKLOADS, PROMPT_WORKLOADS, Harness, SetupError,
                          WORKLOADS, contention_rest, stats)
from api.models import SavedCase
from engine.contracts import ContractError
from presets import registry


# Schema 2, as in production: a live Country version with an Obligatory bequest (Egypt, Jordan, Morocco) has bequest workloads, which need it.
@skipUnless(connection.vendor == "postgresql", "requires PostgreSQL")
@override_settings(SNAPSHOT_WRITE_VERSION=2)
class CapacityBase(TransactionTestCase):
    """What the capacity test classes share. They are split because the parallel runner gives a whole class to one
    worker, and the whole run waits for the longest class."""

    SA = "sa@2022-06-17"

    # Written out, so dropping a workload or an action from the harness fails here.
    REQUIRED = {
        "school": ("add", "bulk_add", "edit", "delete", "drop", "undo"),
        "compare": ("add", "bulk_add", "edit", "delete", "drop", "undo"),
        "two_later_deaths": ("add", "bulk_add", "edit", "delete", "drop", "undo"),
    }

    def run_command(self, **options):
        out = io.StringIO()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "capacity.json"
            code = 0
            try:
                call_command("capacity_check", samples=1, no_contention=True, json_path=str(path), stdout=out, **options)
            except SystemExit as exit_:
                code = exit_.code
            return code, json.loads(path.read_text(encoding="utf-8")), out.getvalue().splitlines()


@skipUnless(connection.vendor == "postgresql", "requires PostgreSQL")
@override_settings(SNAPSHOT_WRITE_VERSION=2)
class CapacityTests(CapacityBase):
    """Every workload together: evidence, cleanup and metrics."""

    def test_workloads_cleanup_and_evidence(self):
        before = set(Session.objects.values_list("pk", flat=True))
        saved = SavedCase.objects.count()
        harness = Harness()
        with patch("api.capacity.TOTAL_BUDGET_MS", 100000):
            result = harness.run(2)
        live = {f"country_{item.id}_{item.version}_{name}" for item in registry.choices() for name in COUNTRY_WORKLOADS}
        bequest = {f"country_{item.id}_{item.version}_{BEQUEST_WORKLOAD}" for item in registry.choices() if item.rule_set.bequest}
        self.assertTrue(bequest)
        self.assertEqual(set(result["workloads"]), set(WORKLOADS) | live | bequest | set(PROMPT_WORKLOADS))
        self.assertTrue(result["passed"])
        self.assertEqual(set(Session.objects.values_list("pk", flat=True)), before)
        self.assertEqual(SavedCase.objects.count(), saved)
        for key in harness.keys:
            self.assertNotIn(key, json.dumps(result))
        for workload in result["workloads"].values():
            for phase in workload.values():
                self.assertEqual(phase["n"], 2)
                self.assertIn("conflicts", phase)
                self.assertIn("busy", phase)

    def test_harness_cases_never_count_in_metrics(self):
        from metrics import record as metrics_record
        from metrics.models import CaseMarker, DailyCount
        with patch("api.capacity.TOTAL_BUDGET_MS", 100000):
            result = Harness().run(1, False, True)
        # The run started Cases, chose a School and previewed shares: none of it counts.
        self.assertIn("interview", result)
        self.assertFalse(DailyCount.objects.exists())
        self.assertFalse(CaseMarker.objects.exists())
        # The patch is gone afterwards, and a real visitor's Case counts again.
        self.assertTrue(metrics_record.counted(None))
        response = self.client.post("/api/v1/case/", "{}", content_type="application/json", secure=True)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(list(DailyCount.objects.values_list("event", "count")), [("case_started", 1)])


@skipUnless(connection.vendor == "postgresql", "requires PostgreSQL")
@override_settings(SNAPSHOT_WRITE_VERSION=2)
class CapacityContentionTests(CapacityBase):
    """The contention writer, and the School workloads one at a time."""

    def test_a_failing_contention_writer_fails_the_run_and_leaves_no_sessions(self):
        before = set(Session.objects.values_list("pk", flat=True))
        original = Harness.sample

        def sample(harness, client, case, value, *args, **kwargs):
            if value == 120002:  # only the contention writer writes this amount
                raise RuntimeError("writer sentinel")
            return original(harness, client, case, value, *args, **kwargs)

        with patch.object(Harness, "sample", sample), patch("api.capacity.WORKLOADS", ("standard_school",)), \
                patch("api.capacity.TOTAL_BUDGET_MS", 100000), patch("sys.stderr", io.StringIO()):
            with self.assertRaisesRegex(SetupError, "the contention writer failed"):
                Harness().run(2, True)
        self.assertEqual(set(Session.objects.values_list("pk", flat=True)), before)

    def test_the_contention_writer_rests_longer_on_a_slow_host(self):
        # A fixed rest let it win every race on a slow CI runner: one save was refused 200 times in a row.
        for took, low, high in ((0.01, 0.1, 0.2), (0.6, 0.6, 1.2), (60, 3, 3)):
            with self.subTest(took=took):
                rests = [contention_rest(took) for _ in range(200)]
                self.assertGreaterEqual(min(rests), low)
                self.assertLessEqual(max(rests), high)

    def test_the_contention_writer_edits_the_case_being_measured(self):
        with patch("api.capacity.WORKLOADS", ("standard_school",)), patch("api.capacity.TOTAL_BUDGET_MS", 100000), \
                patch("api.capacity.COUNTRY_WORKLOADS", ()):
            result = Harness().run(11)
        # One before each of samples 1, 6 and 11, however fast the host is; and the samples do meet them.
        phase = result["workloads"]["standard_school"]["end_to_end"]
        self.assertGreaterEqual(phase["contending_edits"], 3)
        self.assertGreaterEqual(phase["conflicts"], 3)

    def test_a_contention_writer_that_lands_no_edit_is_a_setup_error(self):
        harness = Harness(); harness.contending = True
        with self.assertRaisesRegex(SetupError, "landed no edit"):
            harness.await_edit(timeout=.01)
        # A writer that ended is reported by `contention` itself, and without a writer there is nothing to await.
        harness.writer_ended.set(); harness.await_edit(timeout=0)
        harness.writer_ended.clear(); harness.contending = False; harness.await_edit(timeout=0)

    def test_the_contention_writer_rests_after_each_edit(self):
        harness = Harness(); edits = []; pauses = []
        done = threading.Event()

        def sample(client, case, value, *args):
            edits.append(value)
            if len(edits) == 4:
                done.set()
            return case, 0, {}

        def rest(took):
            pauses.append(took)
            return 0
        with patch("api.capacity.FORK", None), patch.object(harness, "sample", sample), \
                patch("api.capacity.contention_rest", rest):
            with harness.contention(harness.client(), {}, "available"):
                self.assertTrue(done.wait(10))
        # One rest after each edit, told how long that edit took.
        self.assertEqual(len(pauses), len(edits))
        self.assertGreaterEqual(min(pauses), 0)
        self.assertLess(max(pauses), 10)
        low, high = CONTENTION_PAUSE_S
        self.assertGreaterEqual(low, .1)
        self.assertGreater(high, low)

    def test_unusable_preview_fails(self):
        faults = (
            {"status": "choose_school"},
            {"presented": None},
            {"presented": {}},
            {"revision": None},
            {"revision": 1},
            {"revision": 0},
            {"revision": True},
            {"revision": "1"},
        )
        original = Harness.request
        before = Session.objects.count()
        for fault in faults:
            with self.subTest(field=next(iter(fault)), value_type=type(next(iter(fault.values()))).__name__):
                def request(harness, client, method, path, data=None):
                    response, sent, received = original(harness, client, method, path, data)
                    if method == "GET" and path.startswith("/api/v1/case/preview/"):
                        self.assertEqual(response.status_code, 200)
                        body = response.json()
                        body.update(fault)
                        # None exercises an absent field, rather than just JSON null.
                        for key, value in fault.items():
                            if value is None:
                                body.pop(key)
                        response.content = json.dumps(body).encode()
                        response.json = lambda: body
                    return response, sent, received
                with patch.object(Harness, "request", request):
                    with self.assertRaises(SetupError):
                        Harness().run(1, False)
                self.assertEqual(Session.objects.count(), before)

    def test_disagree_workload(self):
        self.assertIn("disagree_compare", WORKLOADS)
        original = Harness.request
        statuses = []

        def request(harness, client, method, path, data=None):
            response, sent, received = original(harness, client, method, path, data)
            if method == "GET" and path.startswith("/api/v1/case/preview/"):
                self.assertEqual(response.status_code, 200)
                statuses.append(response.json()["status"])
            return response, sent, received

        # Only the School workload: live Country versions would add their own previews.
        with patch.object(registry.Registry, "choices", return_value=[]), \
                patch("api.capacity.WORKLOADS", ("disagree_compare",)), patch.object(
                Harness, "request", request), patch("api.capacity.TOTAL_BUDGET_MS", 100000):
            result = Harness().run(1, False)
        self.assertEqual(statuses, ["choose_school"])
        self.assertTrue(result["passed"])
        self.assertEqual(result["workloads"]["disagree_compare"]["end_to_end"]["n"], 1)

    def test_failure_cleanup(self):
        before = Session.objects.count()
        with patch("api.capacity.evaluate_outcome", side_effect=RuntimeError("sentinel")):
            with self.assertRaises(RuntimeError):
                Harness().run(1, False)
        self.assertEqual(Session.objects.count(), before)

    def test_failure_after_session_creation_is_cleaned(self):
        before = Session.objects.count()
        with patch("django.test.Client.generic", side_effect=RuntimeError("sentinel")):
            with self.assertRaises(RuntimeError):
                Harness().run(1, False)
        self.assertEqual(Session.objects.count(), before)

    def test_placement_fits_the_engine_budget_for_fifty_heirs(self):
        with patch("api.capacity.WORKLOADS", ("fifty_compare",)), patch("api.capacity.TOTAL_BUDGET_MS", 100000):
            result = Harness().run(3, False)
        placement = result["workloads"]["fifty_compare"]["placement"]
        self.assertEqual(placement["n"], 3)
        self.assertTrue(placement["passed"], placement)


@skipUnless(connection.vendor == "postgresql", "requires PostgreSQL")
@override_settings(SNAPSHOT_WRITE_VERSION=2)
class CapacityCountryTests(CapacityBase):
    """The Country workloads."""

    def test_the_country_workload_measures_an_unregistered_version_without_making_it_available(self):
        original = Harness.request
        bodies = []

        def request(harness, client, method, path, data=None):
            response, sent, received = original(harness, client, method, path, data)
            if path.startswith("/api/v1/case/preview/"):
                bodies.append(response.json())
            return response, sent, received

        before = set(Session.objects.values_list("pk", flat=True))
        # Not live here, whatever the repository's checklist says.
        with patch.object(registry.Registry, "choices", return_value=[]), patch("api.capacity.WORKLOADS", ()), \
                patch.object(Harness, "request", request), patch("api.capacity.TOTAL_BUDGET_MS", 100000):
            result = Harness().run(2, False, countries=[self.SA])
        self.assertEqual(result["countries"], [dict(preset_id="sa", preset_version="2022-06-17", live=False)])
        self.assertEqual(set(result["workloads"]), {f"country_sa_2022-06-17_{name}" for name in ("standard", "fifty")})
        self.assertTrue(result["passed"])
        for workload in result["workloads"].values():
            self.assertEqual({phase: workload[phase]["n"] for phase in workload},
                             {"engine": 2, "placement": 2, "end_to_end": 2})
        # Real Saudi answers were timed, up to 50 Heirs, not refusals or a School's.
        self.assertEqual([body["status"] for body in bodies], ["available"] * 4)
        self.assertEqual({(body["presented"]["basis"]["preset_id"], body["presented"]["basis"]["preset_version"])
                          for body in bodies}, {("sa", "2022-06-17")})
        self.assertEqual([len(body["presented"]["rows"]) for body in bodies], [5, 5, 50, 50])
        self.assertEqual(set(Session.objects.values_list("pk", flat=True)), before)

    def test_a_country_that_asks_the_date_of_death_sets_up_and_measures(self):
        original = Harness.request
        bodies = []

        def request(harness, client, method, path, data=None):
            response, sent, received = original(harness, client, method, path, data)
            if path.startswith("/api/v1/case/preview/"):
                bodies.append(response.json())
            return response, sent, received

        with patch.object(registry.Registry, "_status", return_value=({}, ())), patch("api.capacity.WORKLOADS", ()), \
                patch("api.capacity.COUNTRY_WORKLOADS", ("standard",)), patch.object(Harness, "request", request), \
                patch("api.capacity.TOTAL_BUDGET_MS", 100000):
            result = Harness().run(1, False, countries=["jo@2019-07-02"])
        self.assertIn("country_jo_2019-07-02_standard", result["workloads"])
        self.assertEqual(bodies[0]["status"], "available", bodies[0])
        self.assertEqual(bodies[0]["country_facts"][0]["question"], "died_before_law")

    def test_the_country_scope_ends_with_the_run(self):
        built = registry.default_registry()
        empty = patch.object(registry.Registry, "_status", return_value=({}, ()))
        with empty, patch("api.capacity.WORKLOADS", ()), patch("api.capacity.TOTAL_BUDGET_MS", 100000):
            Harness().run(1, False, countries=[self.SA])
            self.assertIs(registry.default_registry(), built)
            with self.assertRaises(ContractError):
                registry.resolve("sa", "2022-06-17")

    def test_the_country_workload_runs_beside_the_contention_writer(self):
        with patch("api.capacity.WORKLOADS", ()), patch("api.capacity.TOTAL_BUDGET_MS", 100000):
            result = Harness().run(2, True, countries=[self.SA])
        self.assertTrue(result["passed"])


@skipUnless(connection.vendor == "postgresql", "requires PostgreSQL")
@override_settings(SNAPSHOT_WRITE_VERSION=2)
class CapacityBequestTests(CapacityBase):
    """The Obligatory bequest workloads."""

    @override_settings(SNAPSHOT_WRITE_VERSION=1)
    def test_the_bequest_workload_says_which_setting_it_needs(self):
        with patch("api.capacity.WORKLOADS", ()), patch("api.capacity.COUNTRY_WORKLOADS", ()), \
                self.assertRaisesRegex(SetupError, "SNAPSHOT_WRITE_VERSION=2"):
            Harness().run(1, False, countries=["eg@2017-12-31"])

    @override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=True)
    def test_a_bequest_country_measures_its_bequest_and_the_prompt(self):
        original = Harness.request
        bodies = []

        def request(harness, client, method, path, data=None):
            response, sent, received = original(harness, client, method, path, data)
            if path.startswith("/api/v1/case/preview/"):
                bodies.append(response.json())
            return response, sent, received

        with patch.object(registry.Registry, "_status", return_value=({}, ())), patch("api.capacity.WORKLOADS", ()), \
                patch("api.capacity.COUNTRY_WORKLOADS", ()), patch.object(Harness, "request", request), \
                patch("api.capacity.TOTAL_BUDGET_MS", 100000):
            result = Harness().run(1, False, countries=["eg@2017-12-31"])
        self.assertEqual(list(result["workloads"]), ["country_eg_2017-12-31_bequest", "bequest_prompt_school",
                                                     "bequest_prompt_compare"])
        self.assertTrue(result["passed"])
        bequest, school, compare = bodies
        self.assertGreater(bequest["presented"]["bequest"]["share"]["fraction"]["numerator"], 0)
        self.assertEqual([body["presented"]["basis"]["kind"] for body in (school, compare)], ["school", "compare"])
        for body in (school, compare):
            self.assertEqual([c["preset_id"] for c in body["bequest_prompt"]["choices"]], ["eg"])

    @override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=True)
    def test_a_bequest_country_that_asks_the_date_and_art_172_calculates(self):
        original = Harness.request
        bodies = []

        def request(harness, client, method, path, data=None):
            response, sent, received = original(harness, client, method, path, data)
            if path.startswith("/api/v1/case/preview/"):
                bodies.append(response.json())
            return response, sent, received

        with patch.object(registry.Registry, "_status", return_value=({}, ())), patch("api.capacity.WORKLOADS", ()), \
                patch("api.capacity.COUNTRY_WORKLOADS", ()), patch.object(Harness, "request", request), \
                patch("api.capacity.TOTAL_BUDGET_MS", 100000):
            result = Harness().run(1, False, countries=["dz@2005-06-22"])
        self.assertIn("country_dz_2005-06-22_bequest", result["workloads"])
        self.assertTrue(result["passed"])
        body = bodies[0]
        self.assertEqual(body["status"], "available", body)
        self.assertGreater(body["presented"]["bequest"]["share"]["fraction"]["numerator"], 0)
        answered = {fact["question"]: fact["value"] for fact in body["country_facts"]}
        self.assertIs(answered["died_before_law"], False)
        self.assertIs(answered["child_already_inherited"], False)

    @override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=True)
    def test_the_uae_bequest_workload_answers_its_own_questions(self):
        original = Harness.request
        bodies = []

        def request(harness, client, method, path, data=None):
            response, sent, received = original(harness, client, method, path, data)
            if path.startswith("/api/v1/case/preview/"):
                bodies.append(response.json())
            return response, sent, received

        with patch.object(registry.Registry, "_status", return_value=({}, ())), patch("api.capacity.WORKLOADS", ()), \
                patch("api.capacity.COUNTRY_WORKLOADS", ()), patch.object(Harness, "request", request), \
                patch("api.capacity.TOTAL_BUDGET_MS", 100000):
            result = Harness().run(1, False, countries=["ae@2024-10-14"])
        self.assertIn("country_ae_2024-10-14_bequest", result["workloads"])
        self.assertTrue(result["passed"])
        body = bodies[0]
        self.assertEqual(body["status"], "available", body)
        self.assertGreater(body["presented"]["bequest"]["share"]["fraction"]["numerator"], 0)
        answered = {fact["question"]: fact["value"] for fact in body["country_facts"]}
        self.assertEqual(answered["religion"], "sunni")
        self.assertIs(answered["other_law"], False)

    @override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=True)
    def test_every_live_bequest_country_workload_calculates(self):
        # Live, so every deploy measures them: a workload one of them refused would stop the deploy.
        with patch("api.capacity.WORKLOADS", ()), patch("api.capacity.TOTAL_BUDGET_MS", 100000):
            result = Harness().run(1, False)
        for preset_id, version in (("ae", "2024-10-14"), ("dz", "2005-06-22"), ("eg", "2017-12-31"), ("jo", "2019-07-02"),
                                   ("ma", "2021-07-29")):
            with self.subTest(preset_id=preset_id):
                self.assertIn(dict(preset_id=preset_id, preset_version=version, live=True), result["countries"])
                self.assertLessEqual({f"country_{preset_id}_{version}_{name}" for name in ("standard", "fifty", "bequest")},
                                     set(result["workloads"]))
        self.assertTrue(result["passed"])

    def test_an_unknown_country_version_is_a_setup_error(self):
        for text in ("sa", "sa@2020-01-01", "../sa@2022-06-17"):
            with self.subTest(text=text), patch("api.capacity.WORKLOADS", ()), \
                    self.assertRaisesRegex(SetupError, "no Country version file"):
                Harness().run(1, False, countries=[text])


@skipUnless(connection.vendor == "postgresql", "requires PostgreSQL")
@override_settings(SNAPSHOT_WRITE_VERSION=2)
class CapacityCommandTests(CapacityBase):
    """The `capacity_check` command: budgets, exit codes and evidence."""

    def test_a_country_budget_miss_fails_the_command(self):
        out = io.StringIO()
        with patch("api.capacity.WORKLOADS", ()), patch("api.capacity.TOTAL_BUDGET_MS", 0), \
                self.assertRaises(SystemExit) as error:
            call_command("capacity_check", "--country", self.SA, "--samples", "1", "--no-contention",
                         "--no-interview", stdout=out)
        self.assertEqual(error.exception.code, 1)
        self.assertIn("budget missed: country_sa_2022-06-17_fifty end_to_end", out.getvalue().splitlines())

    def test_budget_miss(self):
        out = io.StringIO()
        with patch("api.capacity.ENGINE_BUDGET_MS", 0):
            with self.assertRaises(SystemExit) as error:
                call_command("capacity_check", samples=1, no_contention=True, stdout=out)
        self.assertEqual(error.exception.code, 1)
        lines = out.getvalue().splitlines()
        self.assertFalse(json.loads(lines[0])["passed"])
        self.assertIn("budget missed: standard_school engine", lines)
        self.assertIn("budget missed: standard_compare engine", lines)
        self.assertIn("budget missed: fifty_compare placement", lines)
        self.assertFalse(json.loads(lines[0])["workloads"]["fifty_compare"]["placement"]["passed"])

    def test_end_to_end_budget_miss(self):
        out = io.StringIO()
        with patch("api.capacity.TOTAL_BUDGET_MS", 0):
            with self.assertRaises(SystemExit) as error:
                call_command("capacity_check", samples=1, no_contention=True, stdout=out)
        self.assertEqual(error.exception.code, 1)
        lines = out.getvalue().splitlines()
        evidence = json.loads(lines[0])
        for name in WORKLOADS:
            self.assertFalse(evidence["workloads"][name]["end_to_end"]["passed"])
            self.assertTrue(evidence["workloads"][name]["engine"]["passed"])
            self.assertIn(f"budget missed: {name} end_to_end", lines)

    def test_setup_error(self):
        with self.assertRaises(SystemExit) as error:
            call_command("capacity_check", samples=0, stdout=io.StringIO())
        self.assertEqual(error.exception.code, 2)

    def test_percentile(self):
        self.assertEqual(stats(list(range(1,21)))["p95"], 19)

    def test_a_setup_failure_says_where_it_failed(self):
        stderr = io.StringIO()
        with patch("api.capacity.Harness.run", side_effect=SetupError("no autosave landed")),                 patch("sys.stderr", stderr), self.assertRaises(SystemExit) as error:
            call_command("capacity_check", stdout=io.StringIO())
        self.assertEqual(error.exception.code, 2)
        self.assertIn("SetupError: no autosave landed", stderr.getvalue())

    def test_json_file_passes_without_the_interview_mix(self):
        with patch("api.capacity.WORKLOADS", ("standard_school",)):
            code, evidence, _ = self.run_command(no_interview=True)
        self.assertEqual(code, 0)
        self.assertIs(evidence["passed"], True)
        self.assertNotIn("interview", evidence)
        self.assertNotIn("workload", evidence)
        self.assertNotIn("interview_passed", evidence)

    def test_json_file_fails_without_the_interview_mix(self):
        with patch("api.capacity.WORKLOADS", ("standard_school",)), patch("api.capacity.TOTAL_BUDGET_MS", 0):
            code, evidence, _ = self.run_command(no_interview=True)
        self.assertEqual(code, 1)
        self.assertIs(evidence["passed"], False)
        self.assertNotIn("interview", evidence)
        self.assertNotIn("workload", evidence)


@skipUnless(connection.vendor == "postgresql", "requires PostgreSQL")
@override_settings(SNAPSHOT_WRITE_VERSION=2)
class CapacityInterviewTests(CapacityBase):
    """The Interview mix's autosave."""

    def test_autosave_lands_after_the_writers_stop_when_its_window_saved_nothing(self):
        # The first production run of this check (2026-11-28) failed with "capacity setup failed": on a slow
        # host the worker's window passed with every attempt stale. A zero window stands in for that host.
        harness = Harness()
        with patch("api.capacity.WORKLOADS", ()), patch("api.capacity.INTERVIEW_WORKLOADS", ("school",)),                 patch("api.capacity.TOTAL_BUDGET_MS", 100000), patch("api.capacity.AUTOSAVE_WINDOW_S", 0):
            result = harness.run(1, True, True)
        self.assertTrue(result["interview_passed"])
        self.assertEqual(result["autosave"]["school"]["saved"], 1)
        self.assertFalse(SavedCase.objects.exists())

    @override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=False)
    def test_a_refused_setup_save_on_a_baseline_only_case_still_fails_the_check(self):
        # The staged-writer skip applies only when the Case holds content the writer holds back.
        original = Harness.request
        def request(harness, client, method, path, data=None):
            response, sent, received = original(harness, client, method, path, data)
            if method == "POST" and path == "/api/v1/saved-cases/":
                response.status_code = 400
                response.json = lambda: {"code": "unsupported_content"}
            return response, sent, received
        with patch("api.capacity.WORKLOADS", ()), patch("api.capacity.INTERVIEW_WORKLOADS", ("school",)), \
                patch("api.capacity.TOTAL_BUDGET_MS", 100000), patch.object(Harness, "request", request):
            with self.assertRaises(SetupError):
                Harness().run(1, True, True)


@skipUnless(connection.vendor == "postgresql", "requires PostgreSQL")
@override_settings(SNAPSHOT_WRITE_VERSION=2)
class CapacityInterviewMixTests(CapacityBase):
    """The Interview mix: its actions and evidence."""

    @override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=True)
    def test_the_writer_holds_off_while_a_cascade_confirmation_is_read(self):
        # Every two-later-deaths delete asks for confirmation first. The wait for the contention writer's
        # write in flight is reading time: it is recorded on the probe and left out of the sample.
        harness = Harness()
        with patch("api.capacity.WORKLOADS", ()), patch("api.capacity.INTERVIEW_WORKLOADS", ("two_later_deaths",)),                 patch("api.capacity.TOTAL_BUDGET_MS", 100000):
            result = harness.run(2, True, True)
        probes = [a for sample in result["interview"]["two_later_deaths"]["delete"]["attempts"] for a in sample
                  if a["outcome"] == "cascade_probe"]
        self.assertEqual(len(probes), 2)
        self.assertTrue(all(a["paused_ms"] >= 0 for a in probes))
        self.assertFalse(harness.hold.is_set())
        self.assertFalse(harness.contending)
        # After the rollout turns the writer on, the later-death family's autosave is measured again.
        self.assertNotIn("skipped", result["autosave"]["two_later_deaths"])
        self.assertGreaterEqual(result["autosave"]["two_later_deaths"]["saved"], 1)

    def test_interview_mix_reports_every_action_without_payloads(self):
        before = set(Session.objects.values_list("pk", flat=True))
        harness = Harness()
        with patch("api.capacity.WORKLOADS", ()), patch("api.capacity.TOTAL_BUDGET_MS", 100000):
            result = harness.run(2, True, True, device="phone", network="4g")
        self.assertTrue(result["passed"])
        self.assertTrue(result["interview_passed"])
        # Where the release image runs (Linux), the other slot's writer is its own process, as a slot is.
        self.assertEqual(result["contention_writer"], "process" if hasattr(os, "fork") else "thread")
        self.assertEqual(set(Session.objects.values_list("pk", flat=True)), before)
        self.assertEqual((result["device"], result["network"]["label"]), ("phone", "4g"))
        self.assertEqual(set(result["interview"]), set(self.REQUIRED))
        self.assertEqual(set(result["workload"]), set(self.REQUIRED))
        # The autosave worker ran beside the contention writer and wrote the linked Saved case. While
        # SNAPSHOT_WRITE_EXTENDED is off (the default), the later-death family derives a paternal_aunt the
        # staged writer refuses, so only that workload's autosave is skipped, with its reason.
        self.assertEqual(set(result["autosave"]), set(self.REQUIRED))
        for name in self.REQUIRED:
            if name == "two_later_deaths":
                self.assertEqual(result["autosave"][name]["skipped"], "unsupported_content")
                continue
            self.assertNotIn("skipped", result["autosave"][name])
            self.assertGreaterEqual(result["autosave"][name]["saved"], 1)
            self.assertGreaterEqual(result["autosave"][name]["attempts"], result["autosave"][name]["saved"])
        self.assertFalse(SavedCase.objects.exists())
        for name, actions in self.REQUIRED.items():
            self.assertEqual(set(result["interview"][name]), set(actions))
            for action in actions:
                phase = result["interview"][name][action]
                self.assertEqual(phase["n"], 2)
                self.assertEqual(len(phase["samples_ms"]), 2)
                self.assertTrue(all(isinstance(v, float) for v in phase["samples_ms"]))
                # One list of attempt records per sample: the write (with any retry or cascade probe), then the preview.
                self.assertEqual(len(phase["attempts"]), 2)
                for attempts in phase["attempts"]:
                    self.assertEqual(attempts[0]["kind"], "write")
                    self.assertEqual(attempts[-1]["kind"], "preview")
                    for attempt in attempts:
                        self.assertTrue({"status", "lock_wait_ms", "request_bytes", "response_bytes"} <= set(attempt))
                        self.assertGreater(attempt["request_bytes"], 0)
                        self.assertGreater(attempt["response_bytes"], 0)
                    self.assertTrue(all(isinstance(a["write_ms"], float) for a in attempts if a["kind"] == "write"))
                    self.assertTrue(all(isinstance(a["preview_ms"], float) and isinstance(a["validation_ms"], float)
                                        for a in attempts if a["kind"] == "preview"))
                    # The write ran under the case lock, so its wait is reported.
                    self.assertTrue(all(isinstance(a["lock_wait_ms"], int) for a in attempts if a["kind"] == "write"))
        # A delete that drops a later estate meets the cascade probe, then succeeds, then previews.
        for attempts in result["interview"]["two_later_deaths"]["delete"]["attempts"]:
            outcomes = [(a["kind"], a["outcome"]) for a in attempts]
            probe = outcomes.index(("write", "cascade_probe"))
            self.assertEqual(attempts[probe]["status"], 409)
            done = outcomes.index(("write", "ok"))
            self.assertLess(probe, done)
            self.assertEqual(outcomes[-1], ("preview", "ok"))
            self.assertLess(done, len(outcomes) - 1)
            for attempt in attempts:
                if attempt["outcome"] == "ok":
                    self.assertGreater(attempt.get("write_ms", attempt.get("preview_ms")), 0)
            preview = attempts[-1]
            self.assertNotEqual(preview["request_bytes"], preview["response_bytes"])
            self.assertLess(preview["request_bytes"], preview["response_bytes"])
        text = json.dumps(result)
        for key in harness.keys:
            self.assertNotIn(key, text)
        for word in ("Edited", "heir_id", "case_id", "snapshot", "name"):
            self.assertNotIn(f'"{word}"', text)
        self.assertEqual(set(Session.objects.values_list("pk", flat=True)), before)


@skipUnless(connection.vendor == "postgresql", "requires PostgreSQL")
@override_settings(SNAPSHOT_WRITE_VERSION=2)
class CapacityInterviewResultTests(CapacityBase):
    """What the Interview mix does to the command's result."""

    def test_json_file_with_the_interview_mix_passes(self):
        # Keep the network model and budget checks while controlling elapsed server time.
        with patch("api.capacity.WORKLOADS", ("standard_school",)), patch("api.capacity.time") as clock:
            clock.perf_counter.return_value = 0
            code, evidence, _ = self.run_command()
        self.assertEqual(code, 0)
        self.assertIs(evidence["passed"], True)
        self.assertIs(evidence["interview_passed"], True)
        self.assertEqual(set(evidence["interview"]), set(self.REQUIRED))
        self.assertEqual(set(evidence["workload"]), set(self.REQUIRED))

    def test_interview_miss_is_report_only_unless_enforced(self):
        # No live Country version, so the zero budget is missed by the Interview mix alone.
        with patch.object(registry.Registry, "choices", return_value=[]), patch("api.capacity.WORKLOADS", ()), \
                patch("api.capacity.TOTAL_BUDGET_MS", 0):
            code, evidence, lines = self.run_command()
            self.assertEqual(code, 0)
            self.assertIs(evidence["passed"], True)
            self.assertIs(evidence["interview_passed"], False)
            self.assertIn("budget missed: interview school add", lines)
            code, evidence, _ = self.run_command(enforce_interview=True)
            self.assertEqual(code, 1)
            self.assertIs(evidence["passed"], True)
            self.assertIs(evidence["interview_passed"], False)

    def test_edit_step_changes_the_relationship(self):
        case = {"heirs": [{"id": "d", "relationship": "daughter"}, {"id": "s", "relationship": "son"}],
                "deaths": [], "snapshot": {}, "placement": {"x": [{"relationship": "son_of_son", "blocked": False}], "root": [{"relationship": "son", "blocked": False}]}}
        steps, _ = Harness().interview_steps("school", case)
        method, path, body = steps["edit"](case)
        self.assertEqual((method, body["relationship"]), ("PUT", "sister"))
        self.assertTrue(path.endswith("/d/"))
