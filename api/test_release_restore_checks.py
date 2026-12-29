import io
import json
import re
import tempfile
from pathlib import Path
from unittest.mock import patch
from datetime import timedelta
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db.backends.base.base import BaseDatabaseWrapper
from django.db.migrations.loader import MigrationLoader
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone
from api.models import SavedCase, ShareLink, ShareInvite
from mawareeth import release_files
from public_api.models import PrefillToken

class ReleaseTests(SimpleTestCase):
    def test_database_free(self):
        with patch.object(BaseDatabaseWrapper, "ensure_connection", side_effect=AssertionError("database forbidden")), patch("mawareeth.release_gates.glyphs", return_value=None):
            call_command("release_check", stdout=io.StringIO())

    def test_failure_redacted(self):
        def fail():
            raise ValueError("secret")
        out = io.StringIO()
        with patch("api.management.commands.release_check.gates", return_value={"purity":fail}):
            with self.assertRaises(SystemExit) as error:
                call_command("release_check", stdout=out)
        self.assertEqual(error.exception.code, 1)
        self.assertEqual(out.getvalue(), "rollback reader check skipped: --rollback-reads not provided\nfailed: purity\n")

    def run_gates(self, *args):
        out = io.StringIO()
        with patch("api.management.commands.release_check.gates", return_value={}):
            call_command("release_check", *args, stdout=out)
        return out.getvalue()

    def test_rollback_reader_check_skipped_without_a_rollback_target(self):
        self.assertEqual(self.run_gates(), "rollback reader check skipped: --rollback-reads not provided\nrelease checks passed\n")

    @override_settings(SNAPSHOT_WRITE_VERSION=1)
    def test_schema_1_writer_passes_any_rollback_target(self):
        for reads in ("1", "1,2"):
            with self.subTest(reads=reads):
                self.assertEqual(self.run_gates("--rollback-reads", reads), "release checks passed\n")

    def test_schema_2_writer_needs_a_rollback_target_that_reads_it(self):
        with override_settings(SNAPSHOT_WRITE_VERSION=2):
            self.assertEqual(self.run_gates("--rollback-reads", "1,2"), "release checks passed\n")
            # The phase-1 image reads schema 1 only: a rollback to it could not open converted cases.
            with self.assertRaises(SystemExit) as error:
                self.run_gates("--rollback-reads", "1")
        self.assertEqual(error.exception.code, 1)

    def test_malformed_rollback_reads_fail(self):
        for reads in ("x", "", "1,,2", "1.5"):
            out = io.StringIO()
            with self.subTest(reads=reads), patch("api.management.commands.release_check.gates", return_value={}):
                with self.assertRaises(SystemExit) as error:
                    call_command("release_check", "--rollback-reads", reads, stdout=out)
                self.assertEqual(error.exception.code, 1)
                self.assertEqual(out.getvalue(), "failed: rollback\n")

    def fails(self, *args):
        with self.assertRaises(SystemExit) as error:
            self.run_gates(*args)
        self.assertEqual(error.exception.code, 1)

    def test_staged_writer_off_passes_a_baseline_rollback_target(self):
        # SNAPSHOT_WRITE_EXTENDED defaults off: the writer emits only what the pre-Epic-14 image reads.
        self.assertEqual(self.run_gates("--rollback-reads", "1,2"), "release checks passed\n")

    @override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=True)
    def test_extended_writer_over_a_baseline_target_fails(self):
        self.fails("--rollback-reads", "1,2")

    @override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=True)
    def test_a_baseline_reader_rejects_a_writer_that_can_emit_son_of_son_of_son(self):
        from api.snapshots import writer_content
        from mawareeth.release_gates import BASELINE_RELATIONSHIPS
        self.assertIn("son_of_son_of_son", writer_content()[0])
        self.assertNotIn("son_of_son_of_son", BASELINE_RELATIONSHIPS)
        self.fails("--rollback-reads", "1,2", "--rollback-relationships", ",".join(sorted(BASELINE_RELATIONSHIPS)))

    @override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=True)
    def test_extended_writer_over_an_image_that_advertises_the_full_content_passes(self):
        from engine.contracts.codes import RELATIONSHIPS
        args = ("--rollback-reads", "1,2", "--rollback-relationships", ",".join(RELATIONSHIPS))
        self.assertEqual(self.run_gates(*args, "--rollback-features", "answers,bequest_prompt_dismissal,country_basis,estate_currency,offsets"), "release checks passed\n")
        # Missing a feature, or one relationship code, is enough to refuse.
        self.fails(*args, "--rollback-features", "answers")
        self.fails(*args, "--rollback-features", "answers,country_basis")
        # The previous release's features, all relationships: only the dismissal feature is missing.
        self.fails(*args, "--rollback-features", "answers,country_basis,estate_currency,offsets")
        # A target from before the estate currency reader.
        self.fails(*args, "--rollback-features", "answers,bequest_prompt_dismissal,country_basis,offsets")
        self.fails("--rollback-reads", "1,2", "--rollback-relationships", ",".join(RELATIONSHIPS[:-1]),
                   "--rollback-features", "answers,bequest_prompt_dismissal,country_basis,estate_currency,offsets")

    @override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=True)
    def test_malformed_content_advertisements_assume_the_baseline(self):
        for relationships, features in (("x y", "answers,country_basis"), ("", ""), ("a,,b", "answers,country_basis")):
            with self.subTest(relationships=relationships):
                self.fails("--rollback-reads", "1,2", "--rollback-relationships", relationships,
                           "--rollback-features", features)

    @override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=False)
    def test_malformed_content_advertisements_pass_a_baseline_only_writer(self):
        # The baseline fallback is exactly what a baseline-only writer emits, so it passes.
        for relationships, features in (("x y", "answers,country_basis"), ("", ""), ("a,,b", "answers,country_basis")):
            with self.subTest(relationships=relationships):
                self.assertEqual(self.run_gates("--rollback-reads", "1,2", "--rollback-relationships", relationships,
                                                "--rollback-features", features), "release checks passed\n")

    @override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=False)
    def test_content_gate_never_runs_without_a_rollback_target(self):
        self.assertIn("skipped", self.run_gates())

    def test_failure_names_only_the_gate(self):
        with override_settings(SNAPSHOT_WRITE_VERSION=2, SNAPSHOT_WRITE_EXTENDED=True):
            out = io.StringIO()
            with patch("api.management.commands.release_check.gates", return_value={}):
                with self.assertRaises(SystemExit):
                    call_command("release_check", "--rollback-reads", "1,2", stdout=out)
        self.assertEqual(out.getvalue(), "failed: rollback\n")


class RestoreTests(TestCase):
    def setUp(self):
        owner = get_user_model().objects.create_user("restore")
        for version in (1,2):
            value = json.loads((Path(__file__).parent / f"fixtures/snapshots/v{version}-estate.json").read_text())
            self.row = SavedCase.objects.create(owner=owner, schema_version=version, snapshot=value, name="sentinel-name")
        for index, state in enumerate(("active", "revoked", "expired")):
            values = dict(saved_case=self.row, token_hash=str(index), expires_at=timezone.now()+timedelta(days=-1 if state == "expired" else 1), revoked_at=timezone.now() if state == "revoked" else None)
            ShareLink.objects.create(**values)
            ShareInvite.objects.create(**values, email="sentinel-email", accepted_at=timezone.now(), accepted_by=owner)

    def test_counts_and_read_only(self):
        before = list(SavedCase.objects.values())
        out = io.StringIO(); call_command("restore_check", stdout=out)
        self.assertEqual(list(SavedCase.objects.values()), before)
        self.assertIn("version=1 count=1", out.getvalue())
        self.assertIn("version=2 count=1", out.getvalue())
        self.assertIn("active=1 revoked=1 expired=1", out.getvalue())
        self.assertNotIn("sentinel", out.getvalue())

    def test_an_expired_prefill_link_fails_until_it_is_purged(self):
        now = timezone.now()
        for name, days in (("a", 1), ("b", -1)):
            PrefillToken.objects.create(token_hash=name, family_and_basis={"sentinel": 1}, locale="en", created_at=now,
                                        expires_at=now + timedelta(days=days))
        out = io.StringIO()
        with self.assertRaises(SystemExit):
            call_command("restore_check", stdout=out)
        self.assertIn("prefill tokens=2 expired=1", out.getvalue())
        self.assertNotIn("sentinel", out.getvalue())
        call_command("purge_prefill_tokens", stdout=io.StringIO())
        out = io.StringIO()
        call_command("restore_check", stdout=out)
        self.assertIn("prefill tokens=1 expired=0", out.getvalue())

    def test_a_long_name_within_100_graphemes_passes_and_one_beyond_fails(self):
        name = "\u0645\u064e" * 100
        self.assertGreater(len(name), 100)
        SavedCase.objects.filter(pk=self.row.pk).update(name=name)
        out = io.StringIO()
        call_command("restore_check", stdout=out)
        self.assertIn("failures=0", out.getvalue())
        SavedCase.objects.filter(pk=self.row.pk).update(name="x" * 101)
        with self.assertRaises(SystemExit):
            call_command("restore_check", stdout=io.StringIO())

    def test_bad_snapshot(self):
        self.row.snapshot = {}; self.row.save()
        out = io.StringIO()
        with self.assertRaises(SystemExit):
            call_command("restore_check", stdout=out)
        self.assertIn(f"failed_saved_pk={self.row.pk}", out.getvalue())
        self.assertNotIn("sentinel", out.getvalue())

    def test_unsupported_version_and_bad_revision(self):
        for changes in ({"schema_version":99}, {"schema_version":2, "revision":0}):
            SavedCase.objects.filter(pk=self.row.pk).update(**changes)
            with self.assertRaises(SystemExit):
                call_command("restore_check", stdout=io.StringIO())

    def test_migrations_and_catalogs(self):
        for name in ("_schema_ready", "catalogs"):
            with patch("api.management.commands.restore_check."+name, side_effect=RuntimeError("secret")):
                out = io.StringIO()
                with self.assertRaises(SystemExit):
                    call_command("restore_check", stdout=out)
                self.assertNotIn("secret", out.getvalue())

    def test_database_setup_failure_is_redacted(self):
        out = io.StringIO()
        with patch("api.management.commands.restore_check.SavedCase.objects.iterator", side_effect=RuntimeError("secret")):
            with self.assertRaises(SystemExit):
                call_command("restore_check", stdout=out)
        self.assertNotIn("secret", out.getvalue())

    def restore_check(self, code=0):
        out = io.StringIO()
        if code:
            with self.assertRaises(SystemExit) as error:
                call_command("restore_check", stdout=out)
            self.assertEqual(error.exception.code, code)
        else:
            call_command("restore_check", stdout=out)
        return out.getvalue()

    def test_it_names_the_release_files_and_counts_the_live_presets(self):
        shown = self.restore_check()
        self.assertIn(release_files.line() + "\n", shown)
        self.assertRegex(shown, r"presets live=[1-9]")
        self.assertNotIn("unresolved_preset", shown)

    def test_a_pinned_preset_version_the_image_lacks_fails_by_name(self):
        value = json.loads((Path(__file__).parent / "fixtures/snapshots/v2-country.json").read_text())
        value["basis"]["preset_version"] = "1900-01-01"
        now = timezone.now()
        token = PrefillToken.objects.create(token_hash="a", family_and_basis=value, locale="en", created_at=now,
                                            expires_at=now + timedelta(days=1))
        named = f"unresolved_preset={value['basis']['preset_id']}@1900-01-01"
        self.assertIn(named, self.restore_check(1))
        token.delete()
        SavedCase.objects.filter(pk=self.row.pk).update(schema_version=2, snapshot=value)
        self.assertIn(named, self.restore_check(1))
        older = json.loads((Path(__file__).parent / "fixtures/snapshots/v1-country.json").read_text())
        older["country"] = {"preset_id": "sentinel", "preset_version": "sentinel"}
        SavedCase.objects.filter(pk=self.row.pk).update(schema_version=1, snapshot=older)
        shown = self.restore_check(1)
        self.assertIn("unresolved_preset=invalid", shown)
        self.assertNotIn("sentinel", shown)

    def test_it_fails_without_a_live_preset(self):
        with patch("public_api.lists.live_presets", return_value=[]):
            self.assertIn("presets live=0", self.restore_check(1))


class RestoreRunbookTests(SimpleTestCase):
    """What an operator cannot see from the runbook, but would lose data or be refused by."""

    def setUp(self):
        text = (Path(__file__).parent.parent / "deploy/README.md").read_text(encoding="utf-8")
        text = text[text.index("### Manual restore runbook"):text.index("### Support data retention and deletion")]
        found = re.split(r"^([0-9]+)\. ", text, flags=re.MULTILINE)
        self.steps = dict(zip(map(int, found[1::2]), found[2::2]))
        self.assertEqual(sorted(self.steps), list(range(11)))

    def assert_order(self, step, *parts):
        places = [self.steps[step].index(part) for part in parts]
        self.assertEqual(places, sorted(places))

    def test_the_database_names_are_read_again_after_the_host_state_is_back(self):
        self.assert_order(4, "restic dump HOST_ID /host-state.tar | tar -x", 'PGU="$(sed', "deploy/runtime.sh status")

    def test_the_chosen_run_is_held_before_a_backup_whose_retention_would_delete_it(self):
        self.assert_order(5, "FROM public_api_apikey", "FROM support_ticketdeletion",
                          "--add restore-source --remove complete", "deploy/backup.sh backup", "stop postgres",
                          "remove `mawareeth-postgres-data`")
        script = (Path(__file__).parent.parent / "deploy/backup.sh").read_text(encoding="utf-8")
        self.assertIn('--tag complete "${retention[@]}" --prune', script)

    def test_a_bootstrap_on_an_empty_database_passes_the_contract_gate(self):
        with patch.object(BaseDatabaseWrapper, "ensure_connection", side_effect=AssertionError("database forbidden")):
            plan = MigrationLoader(None).disk_migrations.values()
        contract = [operation for migration in plan for operation in migration.operations
                    if operation.describe().startswith(("Remove field ", "Delete model ", "Rename field "))]
        self.assertTrue(contract)  # so a plain `release.sh deploy` is refused there
        self.assertIn("`release.sh deploy --allow-contract`", self.steps[6])

    def test_the_edge_opens_only_after_the_backup_the_gate_and_the_timers(self):
        command = re.search(r"```console\n(.*?)```", self.steps[10], re.DOTALL).group(1)
        parts = [" ".join(part.split()) for part in command.replace("\\\n", " ").split("&&")]
        self.assertEqual([part.split()[:2] for part in parts],
                         [["deploy/backup.sh", "backup"], ["deploy/backup.sh", "verify-restore"],
                          ["deploy/backup.sh", "gate"], ["systemctl", "start"], ["deploy/runtime.sh", "up"]])


class ReleaseFilesTests(SimpleTestCase):
    def test_one_digest_over_the_data_files_leaves_test_fixtures_out(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            written = {"presets/eg/2020-01-01.toml": "a", "presets/eg/2020-01-01.checklist.toml": "b",
                       "presets/zz_test/2020-01-01.toml": "c", "i18n/en/core.json": "d",
                       "locale/ar/LC_MESSAGES/django.mo": "e"}
            for name, text in written.items():
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_text(text)
            first = release_files.line(root)
            self.assertTrue(first.startswith("release_files presets=1 checklists=1 i18n=1 locale=1 sha256="), first)
            self.assertEqual(release_files.line(root), first)
            (root / "presets/zz_test/2020-01-01.toml").write_text("changed")
            self.assertEqual(release_files.line(root), first)
            for name in written:
                if "zz_test" not in name:
                    with self.subTest(name):
                        (root / name).write_text("changed")
                        self.assertNotEqual(release_files.line(root), first)
                        (root / name).write_text(written[name])
                        self.assertEqual(release_files.line(root), first)
