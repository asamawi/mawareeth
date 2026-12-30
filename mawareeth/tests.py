import importlib.util
import json
import os
import re
import subprocess
import time
import unittest
from argparse import ArgumentTypeError
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch
from uuid import uuid4
from wsgiref.headers import Headers

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.management.commands import migrate
from django.db import OperationalError, connection, connections, migrations, models, transaction
from django.db.migrations.recorder import MigrationRecorder
from django.test import SimpleTestCase, TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from mawareeth import sharding
from mawareeth.web_headers import add_web_headers


PROJECT_ROOT = Path(__file__).resolve().parent.parent
SETTINGS_PATH = PROJECT_ROOT / "mawareeth" / "settings.py"


def load_settings_module(extra_env):
    module_name = f"mawareeth_settings_test_{uuid4().hex}"
    spec = importlib.util.spec_from_file_location(module_name, SETTINGS_PATH)
    module = importlib.util.module_from_spec(spec)
    env = {
        "DJANGO_ENV": "production",
        "DJANGO_KEY": "test-production-validation-key-with-sufficient-length-0123456789",
        "DJANGO_ALLOWED_HOSTS": "testserver,localhost,127.0.0.1,ci.example.com",
        "DJANGO_CSRF_TRUSTED_ORIGINS": "https://testserver,https://localhost,https://ci.example.com",
        "DATABASE_URL": "postgres://postgres:postgres@localhost:5432/mawareeth",
        "DATABASE_SSL_MODE": "disable",
        "BREVO_SMTP_KEY": "dummy",
        "BREVO_SMTP_LOGIN": "dummy",
        "SUPPORT_REPLY_DOMAIN": "reply.example.com",
    }
    env.update(extra_env)

    with patch.dict(os.environ, env, clear=True):
        assert spec.loader is not None
        spec.loader.exec_module(module)
    return module


class ProductionSettingsTests(SimpleTestCase):
    def test_snapshot_write_version_defaults_to_one(self):
        self.assertEqual(load_settings_module({}).SNAPSHOT_WRITE_VERSION, 1)

    def test_snapshot_write_extended_defaults_off_and_is_validated(self):
        self.assertIs(load_settings_module({}).SNAPSHOT_WRITE_EXTENDED, False)
        self.assertIs(load_settings_module({"SNAPSHOT_WRITE_EXTENDED": "1"}).SNAPSHOT_WRITE_EXTENDED, True)
        for value in ("2", "true", ""):
            with self.subTest(value=value), self.assertRaises(ImproperlyConfigured):
                load_settings_module({"SNAPSHOT_WRITE_EXTENDED": value})

    def test_invalid_snapshot_write_version_raises(self):
        for value in ("3", "0", "abc"):
            with self.subTest(value=value), self.assertRaises(ImproperlyConfigured):
                load_settings_module({"SNAPSHOT_WRITE_VERSION": value})

    def test_next_dev_origins_are_trusted_outside_production_only(self):
        dev_origins = {"http://localhost:3000", "http://127.0.0.1:3000"}
        production = load_settings_module({})
        self.assertTrue(dev_origins.isdisjoint(production.CSRF_TRUSTED_ORIGINS))
        for mode in ("development", "test"):
            with self.subTest(mode=mode):
                module = load_settings_module({"DJANGO_ENV": mode})
                self.assertTrue(dev_origins <= set(module.CSRF_TRUSTED_ORIGINS))

    def test_app_version_comes_from_the_environment(self):
        settings_module = load_settings_module({"APP_VERSION": "3.0.7", "RELEASE_VERSION": "a" * 40})
        self.assertEqual(settings_module.APP_VERSION, "3.0.7")
        self.assertEqual(settings_module.RELEASE_VERSION, "a" * 40)

    def test_app_version_falls_back_to_the_version_file(self):
        base = (PROJECT_ROOT / "VERSION").read_text(encoding="utf-8").strip()
        self.assertRegex(base, r"^\d+\.\d+$")
        for extra_env in ({}, {"APP_VERSION": ""}):
            with self.subTest(extra_env=extra_env), patch("subprocess.run", side_effect=FileNotFoundError):
                settings_module = load_settings_module(extra_env)
                self.assertEqual(settings_module.APP_VERSION, f"{base}.0-dev")
                self.assertEqual(settings_module.RELEASE_VERSION, f"{base}.0-dev")

    def test_dev_version_continues_after_the_latest_release_tag(self):
        base = (PROJECT_ROOT / "VERSION").read_text(encoding="utf-8").strip()
        tags = "".join(f"v{base}.{patch}\n" for patch in ("9", "15", "14", "16-rc1", "x"))
        with patch("subprocess.run", return_value=Mock(stdout=tags)) as run:
            settings_module = load_settings_module({})
        self.assertEqual(settings_module.APP_VERSION, f"{base}.16-dev")
        self.assertEqual(run.call_args.args[0], ["git", "tag", "--merged", "HEAD", "--list", f"v{base}.*"])
        for failure in (FileNotFoundError(), subprocess.CalledProcessError(128, "git"), subprocess.TimeoutExpired("git", 5)):
            with self.subTest(failure=failure), patch("subprocess.run", side_effect=failure):
                self.assertEqual(load_settings_module({}).APP_VERSION, f"{base}.0-dev")
        with patch("subprocess.run", return_value=Mock(stdout="")):
            self.assertEqual(load_settings_module({}).APP_VERSION, f"{base}.0-dev")

    def test_blank_app_version_counts_as_unset(self):
        settings_module = load_settings_module({"APP_VERSION": "   "})
        self.assertRegex(settings_module.APP_VERSION, r"^\d+\.\d+\.\d+-dev$")

    def test_committed_version_file_is_exactly_what_publishing_accepts(self):
        # Matches deploy/version.sh, so a bad edit fails before it reaches master.
        raw = (PROJECT_ROOT / "VERSION").read_bytes().decode("utf-8")
        self.assertRegex(raw, r"\A(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\n?\Z")

    def test_unusable_version_file_is_a_configuration_error(self):
        for name, read_text in (
            ("missing", Mock(side_effect=FileNotFoundError)),
            ("malformed", Mock(return_value="3.x\n")),
            ("empty", Mock(return_value="")),
        ):
            with self.subTest(name), patch("pathlib.Path.read_text", read_text):
                with self.assertRaises(ImproperlyConfigured):
                    load_settings_module({})

    def test_missing_production_secret_raises(self):
        with self.assertRaises(ImproperlyConfigured):
            load_settings_module({"DJANGO_KEY": ""})

    def test_missing_allowed_hosts_raise(self):
        with self.assertRaises(ImproperlyConfigured):
            load_settings_module({"DJANGO_ALLOWED_HOSTS": ""})

    def test_missing_csrf_trusted_origins_raise(self):
        with self.assertRaises(ImproperlyConfigured):
            load_settings_module({"DJANGO_CSRF_TRUSTED_ORIGINS": ""})

    def test_missing_database_ssl_mode_raises(self):
        with self.assertRaises(ImproperlyConfigured):
            load_settings_module({"DATABASE_SSL_MODE": ""})

    def test_missing_database_url_raises(self):
        with self.assertRaises(ImproperlyConfigured):
            load_settings_module({"DATABASE_URL": ""})

    def test_wildcard_host_raises(self):
        with self.assertRaises(ImproperlyConfigured):
            load_settings_module({"DJANGO_ALLOWED_HOSTS": "*"})

    def test_url_like_allowed_host_raises(self):
        with self.assertRaises(ImproperlyConfigured):
            load_settings_module({"DJANGO_ALLOWED_HOSTS": "https://ci.example.com"})

    def test_non_https_csrf_origin_raises(self):
        with self.assertRaises(ImproperlyConfigured):
            load_settings_module({"DJANGO_CSRF_TRUSTED_ORIGINS": "http://ci.example.com"})

    def test_csrf_origin_with_path_raises(self):
        with self.assertRaises(ImproperlyConfigured):
            load_settings_module({"DJANGO_CSRF_TRUSTED_ORIGINS": "https://ci.example.com/path"})

    def test_invalid_database_ssl_mode_raises(self):
        with self.assertRaises(ImproperlyConfigured):
            load_settings_module({"DATABASE_SSL_MODE": "sometimes"})

    def test_invalid_django_environment_raises(self):
        with self.assertRaises(ImproperlyConfigured):
            load_settings_module({"DJANGO_ENV": "preview"})

    def test_nonpositive_database_connect_timeout_raises(self):
        with self.assertRaises(ImproperlyConfigured):
            load_settings_module({"DATABASE_CONNECT_TIMEOUT": "0"})

    def test_explicit_database_ssl_mode_is_applied(self):
        module = load_settings_module({"DATABASE_SSL_MODE": "disable"})
        self.assertEqual(module.DATABASES["default"]["OPTIONS"]["sslmode"], "disable")
        self.assertFalse(module.DEBUG)

    def test_unverified_database_ssl_mode_raises(self):
        with self.assertRaisesRegex(ImproperlyConfigured, "DATABASE_SSL_MODE"):
            load_settings_module({"DATABASE_SSL_MODE": "require"})

    def test_opportunistic_database_ssl_mode_raises(self):
        with self.assertRaisesRegex(ImproperlyConfigured, "DATABASE_SSL_MODE"):
            load_settings_module({"DATABASE_SSL_MODE": "prefer"})

    def test_opportunistic_database_ssl_mode_allowed_outside_production(self):
        module = load_settings_module({"DJANGO_ENV": "development", "DATABASE_SSL_MODE": "prefer"})
        self.assertEqual(module.DATABASES["default"]["OPTIONS"]["sslmode"], "prefer")

    def test_verified_database_ssl_mode_without_root_cert_raises(self):
        for mode in ("verify-ca", "verify-full"):
            with self.subTest(mode=mode), self.assertRaisesRegex(ImproperlyConfigured, "DATABASE_SSL_ROOT_CERT"):
                load_settings_module({"DATABASE_SSL_MODE": mode})

    def test_verified_database_ssl_mode_with_missing_root_cert_file_raises(self):
        with self.assertRaisesRegex(ImproperlyConfigured, "DATABASE_SSL_ROOT_CERT"):
            load_settings_module(
                {"DATABASE_SSL_MODE": "verify-full", "DATABASE_SSL_ROOT_CERT": str(PROJECT_ROOT / "missing-ca.pem")}
            )

    def test_verified_database_ssl_mode_without_root_cert_allowed_outside_production(self):
        module = load_settings_module({"DJANGO_ENV": "development", "DATABASE_SSL_MODE": "verify-full"})
        self.assertNotIn("sslrootcert", module.DATABASES["default"]["OPTIONS"])

    def test_verified_database_ssl_mode_applies_root_cert(self):
        with TemporaryDirectory() as directory:
            root_cert = Path(directory) / "db-ca.pem"
            root_cert.write_text("test CA", encoding="utf-8")
            module = load_settings_module(
                {"DATABASE_SSL_MODE": "verify-full", "DATABASE_SSL_ROOT_CERT": str(root_cert)}
            )
        options = module.DATABASES["default"]["OPTIONS"]
        self.assertEqual(options["sslmode"], "verify-full")
        self.assertEqual(options["sslrootcert"], str(root_cert))

    def test_missing_brevo_credentials_raise(self):
        for name in ("BREVO_SMTP_KEY", "BREVO_SMTP_LOGIN"):
            with self.subTest(name=name), self.assertRaisesRegex(ImproperlyConfigured, name):
                load_settings_module({name: ""})

    def test_support_reply_domain_is_required_in_production(self):
        with self.assertRaisesRegex(ImproperlyConfigured, "SUPPORT_REPLY_DOMAIN"):
            load_settings_module({"SUPPORT_REPLY_DOMAIN": ""})

    def test_support_reply_domain_must_be_a_hostname(self):
        long_host = ".".join(["a" * 50] * 4) + ".com"
        for value in ("not a host", "reply@example.com", "-bad.example.com", "a..b", long_host):
            with self.subTest(value=value), self.assertRaisesRegex(ImproperlyConfigured, "SUPPORT_REPLY_DOMAIN"):
                load_settings_module({"SUPPORT_REPLY_DOMAIN": value})

    def test_support_settings_reach_settings(self):
        module = load_settings_module({"SUPPORT_REPLY_DOMAIN": "Reply.Example.com"})
        self.assertEqual(module.SUPPORT_REPLY_DOMAIN, "reply.example.com")
        self.assertEqual(module.SUPPORT_CONTACT_PER_IP_PER_HOUR, 5)
        self.assertEqual(module.SUPPORT_CONTACT_MIN_SECONDS, 3)
        self.assertEqual(module.SUPPORT_MESSAGE_MAX_CHARS, 5000)

    def test_production_sends_through_brevo_over_tls(self):
        module = load_settings_module({"BREVO_SMTP_LOGIN": "login@smtp-brevo.com", "BREVO_SMTP_KEY": "secret"})
        self.assertEqual(module.EMAIL_BACKEND, "django.core.mail.backends.smtp.EmailBackend")
        self.assertEqual((module.EMAIL_HOST, module.EMAIL_PORT), ("smtp-relay.brevo.com", 587))
        self.assertTrue(module.EMAIL_USE_TLS)
        self.assertEqual(module.EMAIL_HOST_USER, "login@smtp-brevo.com")
        self.assertEqual(module.EMAIL_HOST_PASSWORD, "secret")
        self.assertEqual(module.EMAIL_TIMEOUT, 10)
        self.assertEqual(module.DEFAULT_FROM_EMAIL, "noreply@mawareeth.com")

    def test_development_never_sends_real_mail(self):
        module = load_settings_module({"DJANGO_ENV": "development"})
        self.assertEqual(module.EMAIL_BACKEND, "django.core.mail.backends.console.EmailBackend")

    def test_runtime_snapshot_optional_keys_reach_settings(self):
        # deploy/runtime.sh emits these exact names into the app snapshot.
        module = load_settings_module(
            {
                "SITE_ID": "2",
                "FACEBOOK_KEY": "123456789012345",
                "FACEBOOK_SECRET": "facebook-secret",
                "LINKEDIN_KEY": "linkedin-key",
                "LINKEDIN_SECRET": "linkedin-secret",
            }
        )
        self.assertEqual(module.SITE_ID, 2)
        self.assertEqual(module.SOCIAL_AUTH_FACEBOOK_KEY, 123456789012345)
        self.assertEqual(module.SOCIAL_AUTH_FACEBOOK_SECRET, "facebook-secret")
        self.assertEqual(module.SOCIAL_AUTH_LINKEDIN_OPENIDCONNECT_KEY, "linkedin-key")
        self.assertEqual(module.SOCIAL_AUTH_LINKEDIN_OPENIDCONNECT_SECRET, "linkedin-secret")

    def test_health_middleware_runs_before_host_and_https_enforcement(self):
        module = load_settings_module({})
        self.assertEqual(module.MIDDLEWARE[0], "mawareeth.middleware.HealthCheckMiddleware")


class OpsEndpointTests(TestCase):
    def test_liveness_endpoint_returns_ok(self):
        response = self.client.get(reverse("ops-live"), secure=True)
        self.assertEqual(response.status_code, 200)
        self.assertJSONEqual(response.content, {"status": "ok", "service": "mawareeth"})

    def test_readiness_endpoint_returns_ok(self):
        response = self.client.get(reverse("ops-ready"), secure=True)
        self.assertEqual(response.status_code, 200)
        self.assertJSONEqual(response.content, {"status": "ok", "database": "ok", "schema": "ok", "foundation": "ok", "support": "ok"})

    def test_readiness_endpoint_returns_503_without_diagnostics(self):
        with patch("mawareeth.ops_views._database_ready", return_value=False):
            response = self.client.get(reverse("ops-ready"), secure=True)
        self.assertEqual(response.status_code, 503)
        self.assertJSONEqual(response.content, {"status": "error"})

    def test_readiness_endpoint_hides_database_exception(self):
        with (
            patch("mawareeth.ops_views._database_ready", side_effect=RuntimeError("password leaked")),
            self.assertLogs("mawareeth.ops_views", level="ERROR") as logs,
        ):
            response = self.client.get(reverse("ops-ready"), secure=True)
        self.assertEqual(response.status_code, 503)
        self.assertJSONEqual(response.content, {"status": "error"})
        self.assertIn("password leaked", "\n".join(logs.output))

    def test_readiness_endpoint_returns_503_with_unapplied_migrations(self):
        with (
            patch(
                "mawareeth.ops_views.MigrationExecutor.migration_plan",
                return_value=[("pending-migration", False)],
            ),
            self.assertLogs("mawareeth.ops_views", level="WARNING") as logs,
        ):
            response = self.client.get(reverse("ops-ready"), secure=True)
        self.assertEqual(response.status_code, 503)
        self.assertJSONEqual(response.content, {"status": "error"})
        self.assertIn("unapplied migrations", "\n".join(logs.output))

    def test_readiness_reports_support_ok_without_an_smtp_dependency(self):
        with patch("django.core.mail.EmailMessage.send", side_effect=AssertionError("SMTP must not be touched")):
            response = self.client.get(reverse("ops-ready"), secure=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["support"], "ok")

    def test_readiness_returns_503_without_detail_when_a_support_table_query_fails(self):
        from django.db import OperationalError

        for model in ("Ticket", "TicketMessage", "Outbox", "TicketDeletion", "SupportSignal"):
            with self.subTest(model=model):
                broken = Mock()
                broken.exists.side_effect = OperationalError("relation support_secret_name does not exist")
                with (
                    patch(f"support.models.{model}.objects", broken),
                    self.assertLogs("mawareeth.ops_views", level="ERROR"),
                ):
                    response = self.client.get(reverse("ops-ready"), secure=True)
                self.assertEqual(response.status_code, 503)
                self.assertJSONEqual(response.content, {"status": "error"})
                self.assertNotIn(b"support_secret_name", response.content)

    def test_readiness_ignores_migrations_applied_by_a_newer_release(self):
        # During expand/migrate the new release records migrations this
        # release's graph does not contain; the old slot must stay ready.
        MigrationRecorder(connection).record_applied("calc", "9999_applied_by_newer_release")
        response = self.client.get(reverse("ops-ready"), secure=True)
        self.assertEqual(response.status_code, 200)
        self.assertJSONEqual(response.content, {"status": "ok", "database": "ok", "schema": "ok", "foundation": "ok", "support": "ok"})

    @override_settings(APP_VERSION="3.0.7", RELEASE_VERSION="build-2026-09-02", RELEASE_COMMIT_SHA="abc1234")
    def test_release_identity_endpoint_returns_expected_markers(self):
        response = self.client.get(reverse("ops-release"), secure=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")
        self.assertEqual(response.json()["version"], "3.0.7")
        self.assertEqual(response.json()["release"], "build-2026-09-02")
        self.assertEqual(response.json()["commit"], "abc1234")

    @override_settings(SNAPSHOT_WRITE_VERSION=1)
    def test_release_identity_reports_the_snapshot_versions_this_image_reads_and_writes(self):
        # release.sh reads these from the active slot to decide whether the candidate's writer is safe.
        body = self.client.get(reverse("ops-release"), secure=True).json()
        self.assertEqual(body["snapshot_reads"], [1, 2])
        self.assertEqual(body["snapshot_writes"], 1)

    @override_settings(SNAPSHOT_WRITE_VERSION=2)
    def test_release_identity_advertises_the_content_readers_accept_and_the_writer_emits(self):
        from engine.contracts.codes import RELATIONSHIPS
        from mawareeth.release_gates import BASELINE_RELATIONSHIPS
        body = self.client.get(reverse("ops-release"), secure=True).json()
        self.assertEqual(body["snapshot_relationships"], sorted(RELATIONSHIPS))
        self.assertEqual(body["snapshot_features"], ["answers", "bequest_prompt_dismissal", "country_basis", "estate_currency", "offsets"])
        # Staged writer off (the default): only baseline content can be persisted.
        self.assertEqual(body["snapshot_writes_relationships"], sorted(BASELINE_RELATIONSHIPS))
        self.assertEqual(body["snapshot_writes_features"], [])
        with override_settings(SNAPSHOT_WRITE_EXTENDED=True):
            body = self.client.get(reverse("ops-release"), secure=True).json()
        self.assertEqual(body["snapshot_writes_relationships"], sorted(RELATIONSHIPS))
        self.assertEqual(body["snapshot_writes_features"], ["answers", "bequest_prompt_dismissal", "country_basis", "estate_currency", "offsets"])

    def test_health_responses_are_not_cacheable(self):
        for name in ("ops-live", "ops-ready", "ops-release"):
            with self.subTest(name=name):
                response = self.client.get(reverse(name), secure=True)
                self.assertIn("no-store", response["Cache-Control"])


def _is_postgresql():
    return connection.vendor == "postgresql"


@unittest.skipUnless(_is_postgresql(), "readiness timeouts apply to PostgreSQL only")
class ReadinessTimeoutTests(SimpleTestCase):
    # SimpleTestCase keeps the connection in autocommit, as in production, so
    # the probe's atomic block is a real transaction rather than a savepoint
    # inside a test transaction (where SET LOCAL would outlive the block).
    databases = {"default"}

    def _show(self, name):
        with connections["default"].cursor() as cursor:
            cursor.execute(f"SHOW {name}")
            return cursor.fetchone()[0]

    def test_readiness_sets_local_timeouts_without_leaking_them(self):
        before = {name: self._show(name) for name in ("statement_timeout", "lock_timeout")}
        seen = {}

        def schema_ready_spy():
            for name in before:
                seen[name] = self._show(name)
            return True

        with patch("mawareeth.ops_views._schema_ready", side_effect=schema_ready_spy):
            response = self.client.get(reverse("ops-ready"), secure=True)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(seen, {"statement_timeout": "2s", "lock_timeout": "2s"})
        after = {name: self._show(name) for name in before}
        self.assertEqual(after, before)

    def test_timed_out_query_yields_diagnostic_free_503(self):
        def stalled_database():
            with connections["default"].cursor() as cursor:
                cursor.execute("SELECT pg_sleep(10)")
            return True

        started = time.monotonic()
        with (
            patch("mawareeth.ops_views._database_ready", side_effect=stalled_database),
            self.assertLogs("mawareeth.ops_views", level="ERROR") as logs,
        ):
            response = self.client.get(reverse("ops-ready"), secure=True)
        elapsed = time.monotonic() - started

        self.assertEqual(response.status_code, 503)
        self.assertJSONEqual(response.content, {"status": "error"})
        self.assertLess(elapsed, 5)
        output = "\n".join(logs.output)
        self.assertIn("statement timeout", output)
        self.assertIn(OperationalError.__name__, output)

    def test_inside_outer_atomic_block_no_set_local_is_issued(self):
        # A savepoint would not scope SET LOCAL, so the probe leaves the
        # caller's transaction settings alone.
        before = self._show("statement_timeout")
        with transaction.atomic(using="default"):
            with CaptureQueriesContext(connections["default"]) as queries:
                response = self.client.get(reverse("ops-ready"), secure=True)
            during = self._show("statement_timeout")

        self.assertEqual(response.status_code, 200)
        self.assertFalse([q["sql"] for q in queries.captured_queries if "SET LOCAL" in q["sql"].upper()])
        self.assertEqual(during, before)


class ContractGatePatternTests(SimpleTestCase):
    """release.sh matches Django's own `migrate --plan` wording."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        script = (PROJECT_ROOT / "deploy" / "release.sh").read_text(encoding="utf-8")
        match = re.search(r"^contract_pattern='([^']+)'$", script, re.MULTILINE)
        if match is None:
            raise AssertionError("contract_pattern not found in deploy/release.sh")
        cls.pattern = re.compile(match.group(1))

    def _plan_line(self, operation):
        # migrate --plan prints each operation as four spaces plus this text.
        text, _ = migrate.Command.describe_operation(operation, False)
        return "    " + text

    def test_contract_operations_match(self):
        operations = [
            migrations.RemoveField("heir", "share"),
            migrations.DeleteModel("Heir"),
            migrations.RenameField("heir", "name", "full_name"),
            migrations.RenameModel("Heir", "Inheritor"),
            migrations.AlterModelTable("heir", "calc_heir"),
            migrations.RunSQL("DROP TABLE calc_heir"),
            migrations.SeparateDatabaseAndState(state_operations=[migrations.DeleteModel("Heir")]),
        ]
        for operation in operations:
            line = self._plan_line(operation)
            with self.subTest(operation=type(operation).__name__, line=line):
                self.assertRegex(line, self.pattern)

    def test_additive_operations_do_not_match(self):
        operations = [
            migrations.AddField("heir", "note", models.TextField(default="")),
            migrations.CreateModel("Heir", [("id", models.AutoField(primary_key=True))]),
        ]
        for operation in operations:
            line = self._plan_line(operation)
            with self.subTest(operation=type(operation).__name__, line=line):
                self.assertNotRegex(line, self.pattern)


@override_settings(ALLOWED_HOSTS=["mawareeth.example"], SECURE_SSL_REDIRECT=True)
class PrivateHealthProbeTests(TestCase):
    """Probes from inside the Compose network use plain HTTP and slot hostnames."""

    def test_private_probes_bypass_host_validation_and_https_redirect(self):
        for host in ("app-blue:8000", "localhost:8000", "mawareeth.example"):
            for name in ("ops-live", "ops-ready", "ops-release"):
                with self.subTest(host=host, name=name):
                    response = self.client.get(reverse(name), HTTP_HOST=host)
                    self.assertEqual(response.status_code, 200)

    def test_head_probe_is_answered(self):
        response = self.client.head(reverse("ops-live"), HTTP_HOST="app-green:8000")
        self.assertEqual(response.status_code, 200)

    def test_probes_without_trailing_slash_are_answered(self):
        for path in ("/health/live", "/health/ready", "/health/release"):
            with self.subTest(path=path):
                response = self.client.get(path, HTTP_HOST="app-blue:8000")
                self.assertEqual(response.status_code, 200)

    def test_probe_responses_keep_security_headers(self):
        response = self.client.get(reverse("ops-live"), HTTP_HOST="app-blue:8000")
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")
        self.assertEqual(response["Referrer-Policy"], "same-origin")

    @override_settings(SECURE_HSTS_SECONDS=31536000)
    def test_public_https_probe_responses_carry_hsts(self):
        response = self.client.get(reverse("ops-live"), HTTP_HOST="mawareeth.example", secure=True)
        self.assertIn("max-age=31536000", response["Strict-Transport-Security"])

    def test_other_paths_still_enforce_allowed_hosts(self):
        response = self.client.get("/health/live/extra", HTTP_HOST="app-blue:8000")
        self.assertEqual(response.status_code, 400)

    def test_non_read_methods_on_health_paths_are_not_bypassed(self):
        response = self.client.post(reverse("ops-live"), HTTP_HOST="app-blue:8000")
        self.assertEqual(response.status_code, 400)

    def test_public_requests_still_redirect_to_https(self):
        response = self.client.get("/", HTTP_HOST="mawareeth.example")
        self.assertEqual(response.status_code, 301)
        self.assertTrue(response["Location"].startswith("https://mawareeth.example/"))


class WebExportTests(TestCase):
    """The export is a build artifact, so these use a stand-in for it."""

    ASSET = "/_next/static/chunks/abc123.js"
    PUBLIC = ("", "about/", "terms/", "privacy/")
    SCRIPT_A = "self.__next_f.push([1,\"a\"])"
    SCRIPT_B = "window.title = 'مواريث';"
    SCRIPT_C = "window.c = 1;"
    SCRIPT_D = "window.d = 1;"
    SCRIPT_CRLF = "window.e = 1;\r\nwindow.f = 2;\rwindow.g = 3;"
    CSP_TAIL = (
        "; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self'; "
        "connect-src 'self' https://cloudflareinsights.com; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; "
        "form-action 'self' https://www.facebook.com https://www.linkedin.com"
    )

    @staticmethod
    def sha(text):
        import base64
        import hashlib

        return "'sha256-" + base64.b64encode(hashlib.sha256(text.encode("utf-8")).digest()).decode() + "'"

    def csp(self, *hashes):
        return ("default-src 'self'; script-src "
                + " ".join(["'self'", "https://static.cloudflareinsights.com", *hashes]) + self.CSP_TAIL)

    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        for locale, direction in (("ar", "rtl"), ("en", "ltr"), ("fr", "ltr")):
            for page in (*self.PUBLIC, "interview/"):
                path = root / locale / page / "index.html"
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(f'<!DOCTYPE html><html lang="{locale}" dir="{direction}"></html>', encoding="utf-8")
        scripted = root / "en" / "scripted" / "index.html"
        scripted.parent.mkdir(parents=True)
        scripted.write_text(
            "<!DOCTYPE html><html><head>"
            f"<script>{self.SCRIPT_A}</script>"
            '<script src="/_next/static/chunks/abc123.js"></script>'
            '<script type="application/ld+json">{"@type":"WebSite"}</script>'
            f'<script type="">{self.SCRIPT_A}</script>'
            f'<script id="_R_" type="module">{self.SCRIPT_B}</script>'
            f'<script type="text/javascript">{self.SCRIPT_C}</script>'
            f'<script type=" Module ">{self.SCRIPT_D}</script>'
            "</head></html>",
            encoding="utf-8",
        )
        crlf = root / "en" / "crlf" / "index.html"
        crlf.parent.mkdir(parents=True)
        crlf.write_bytes(f"<!DOCTYPE html>\r\n<html><head><script>{self.SCRIPT_CRLF}</script></head></html>".encode("utf-8"))
        undecodable = root / "en" / "undecodable" / "index.html"
        undecodable.parent.mkdir(parents=True)
        undecodable.write_bytes(b"<html><script>\xff\xfe</script></html>")
        for name in ("robots.txt", "sitemap.xml", "llms.txt"):
            (root / name).write_text("x", encoding="utf-8")
        asset = root / self.ASSET.lstrip("/")
        asset.parent.mkdir(parents=True)
        asset.write_text("console.log(1)", encoding="utf-8")
        overridden = override_settings(WHITENOISE_ROOT=root)
        overridden.enable()
        self.addCleanup(overridden.disable)

    def test_shell_page_has_language_direction_and_headers(self):
        for locale, direction in (("ar", "rtl"), ("en", "ltr"), ("fr", "ltr")):
            with self.subTest(locale=locale):
                response = self.client.get(f"/{locale}/interview/", secure=True)
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response["Content-Type"].startswith("text/html"))
                self.assertEqual(response["X-Frame-Options"], "DENY")
                self.assertEqual(response["X-Robots-Tag"], "noindex")
                self.assertEqual(response["Cache-Control"], "no-cache")
                self.assertIn("ETag", response)
                content = b"".join(response.streaming_content).decode()
                self.assertIn(f'lang="{locale}"', content)
                self.assertIn(f'dir="{direction}"', content)

    def test_public_pages_are_indexable_but_still_framed_and_revalidated(self):
        urls = [f"/{locale}/{page}" for locale in ("ar", "en", "fr") for page in self.PUBLIC]
        urls += ["/robots.txt", "/sitemap.xml", "/llms.txt"]
        for url in urls:
            with self.subTest(url=url):
                response = self.client.get(url, secure=True)
                self.assertEqual(response.status_code, 200)
                self.assertNotIn("X-Robots-Tag", response)
                self.assertEqual(response["X-Frame-Options"], "DENY")
                self.assertEqual(response["Cache-Control"], "no-cache")
                response.close()

    def test_html_gets_csp_with_hashes_of_inline_executable_scripts_only(self):
        expected = self.csp(*(self.sha(script) for script in (self.SCRIPT_A, self.SCRIPT_B, self.SCRIPT_C, self.SCRIPT_D)))
        response = self.client.get("/en/scripted/", secure=True)
        self.assertEqual(response["Content-Security-Policy"], expected)
        response.close()
        # WhiteNoise redirects the /index.html form, but indexes it with the same path.
        from mawareeth.web_headers import add_web_headers

        for url in ("/en/scripted/", "/en/scripted/index.html"):
            with self.subTest(url=url):
                headers = {}
                add_web_headers(headers, str(settings.WHITENOISE_ROOT / "en/scripted/index.html"), url)
                self.assertEqual(headers["Content-Security-Policy"], expected)

    def test_page_without_inline_scripts_allows_only_self(self):
        response = self.client.get("/en/about/", secure=True)
        self.assertEqual(response["Content-Security-Policy"], self.csp())
        response.close()

    def test_non_html_and_assets_get_no_csp(self):
        for url in ("/robots.txt", "/sitemap.xml", self.ASSET):
            with self.subTest(url=url):
                response = self.client.get(url, secure=True)
                self.assertEqual(response.status_code, 200)
                self.assertNotIn("Content-Security-Policy", response)
                response.close()

    def test_crlf_and_lone_cr_are_hashed_as_lf_like_browsers(self):
        response = self.client.get("/en/crlf/", secure=True)
        normalized = self.SCRIPT_CRLF.replace("\r\n", "\n").replace("\r", "\n")
        self.assertEqual(response["Content-Security-Policy"], self.csp(self.sha(normalized)))
        # Consume rather than close(): a direct close() fires request_finished, which
        # closes the test transaction's DB connection for the tests that follow.
        b"".join(response.streaming_content)

    def test_unreadable_path_fails_closed(self):
        from mawareeth.web_headers import add_web_headers

        undecodable = str(settings.WHITENOISE_ROOT / "en/undecodable/index.html")
        for path in ("does-not-exist.html", undecodable):
            with self.subTest(path=path):
                headers = {}
                with self.assertLogs("mawareeth.web_headers", level="WARNING"):
                    add_web_headers(headers, path, "/en/about/")
                self.assertEqual(headers["Content-Security-Policy"], self.csp())

    def test_private_pages_stay_noindex(self):
        response = self.client.get("/en/interview/", secure=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["X-Robots-Tag"], "noindex")
        response.close()

    def test_header_rules_handle_both_url_forms_and_leave_static_alone(self):
        from mawareeth.web_headers import add_web_headers

        def headers_for(url):
            headers = {}
            add_web_headers(headers, "unused", url)
            return headers

        for url in ("/en/about/", "/en/about/index.html", "/robots.txt"):
            with self.subTest(url=url):
                expected = {"X-Frame-Options": "DENY", "Cache-Control": "no-cache"}
                if url != "/robots.txt":
                    expected["Content-Security-Policy"] = self.csp()
                self.assertEqual(headers_for(url), expected)
        for url in ("/en/interview/", "/en/interview/index.html", "/en/cases/", "/ar/index.html.bak"):
            with self.subTest(url=url):
                self.assertEqual(headers_for(url)["X-Robots-Tag"], "noindex")
        self.assertEqual(headers_for("/static/admin/css/base.css"), {})

    def test_unknown_locale_is_404(self):
        self.assertEqual(self.client.get("/nl/", secure=True).status_code, 404)

    def test_hashed_asset_is_immutable_for_one_year(self):
        response = self.client.get(self.ASSET, secure=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Cache-Control"], "public, max-age=31536000, immutable")
        self.assertEqual(response["X-Frame-Options"], "DENY")
        response.close()

    def test_missing_asset_is_404(self):
        response = self.client.get("/_next/static/chunks/missing.js", secure=True)
        self.assertEqual(response.status_code, 404)

    def test_root_is_not_served_by_the_export(self):
        self.assertEqual(self.client.get("/", secure=True).status_code, 302)

    def test_existing_routes_still_respond(self):
        self.assertEqual(self.client.get("/health/ready/", secure=True).status_code, 200)
        self.assertEqual(self.client.get("/api/v1/session/", secure=True).status_code, 200)


class WebRootRedirectTests(TestCase):
    def assertRedirectsTo(self, response, location):
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], location)

    def test_defaults_to_arabic(self):
        self.assertRedirectsTo(self.client.get("/", secure=True), "/ar/")

    def test_unsupported_language_falls_back_to_arabic(self):
        response = self.client.get("/", secure=True, headers={"accept-language": "nl"})
        self.assertRedirectsTo(response, "/ar/")

    def test_first_visit_uses_the_browser_language(self):
        cases = {
            "fr-FR,fr;q=0.9": "/fr/",
            "en-US,en;q=0.9": "/en/",
            "ms-MY": "/ms/",
            "de-DE,de;q=0.9": "/de/",
            "es-MX,es;q=0.9": "/es/",
            "es-MX": "/es/",
            "de-AT": "/de/",
            "it-IT,it;q=0.9": "/it/",
            "it-CH": "/it/",
            "zh-CN": "/zh/",
            "zh-CN,zh;q=0.9": "/zh/",
            "zh-Hans": "/zh/",
            "zh": "/zh/",
            "nl-NL,nl;q=0.9,tr;q=0.8,en;q=0.7": "/tr/",
            "en;q=0.5,ur;q=0.9": "/ur/",
            "*": "/ar/",
            "not a header;;q=x": "/ar/",
        }
        for header, location in cases.items():
            with self.subTest(header=header):
                response = self.client.get("/", secure=True, headers={"accept-language": header})
                self.assertRedirectsTo(response, location)

    def test_language_cookie_wins(self):
        self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = "en"
        response = self.client.get("/", secure=True, headers={"accept-language": "fr"})
        self.assertRedirectsTo(response, "/en/")

    def test_chinese_language_cookie(self):
        self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = "zh"
        self.assertRedirectsTo(self.client.get("/", secure=True), "/zh/")

    def test_italian_language_cookie(self):
        self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = "it"
        self.assertRedirectsTo(self.client.get("/", secure=True), "/it/")

    def test_spanish_language_cookie(self):
        self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = "es"
        self.assertRedirectsTo(self.client.get("/", secure=True), "/es/")

    def test_german_language_cookie(self):
        self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = "de"
        self.assertRedirectsTo(self.client.get("/", secure=True), "/de/")

    def test_unsupported_language_cookie_falls_back_to_arabic(self):
        self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = "nl"
        self.assertRedirectsTo(self.client.get("/", secure=True), "/ar/")

    def test_unsupported_language_cookie_falls_back_to_the_browser_language(self):
        self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = "nl"
        response = self.client.get("/", secure=True, headers={"accept-language": "fr"})
        self.assertRedirectsTo(response, "/fr/")

    def test_the_web_app_writes_the_cookie_django_reads(self):
        source = (settings.BASE_DIR / "web/src/i18n/remember.ts").read_text(encoding="utf-8")
        self.assertIn(f'"{settings.LANGUAGE_COOKIE_NAME}"', source)

    def test_keeps_the_query_string(self):
        response = self.client.get('/?utm=x&a=1', secure=True, headers={'Accept-Language': 'fr'})
        self.assertEqual(response['Location'], '/fr/?utm=x&a=1')

    def test_redirect_is_not_cached_or_indexed(self):
        response = self.client.get("/", secure=True)
        self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(response["X-Robots-Tag"], "noindex")
        self.assertIn("Cookie", response["Vary"])
        self.assertIn("Accept-Language", response["Vary"])

    def test_post_is_rejected(self):
        self.assertEqual(self.client.post("/", secure=True).status_code, 405)


class LegacyAppRedirectTests(TestCase):
    def test_deep_link_keeps_path_and_query(self):
        response = self.client.get("/app/en/password-reset/confirm/?uid=a&token=b", secure=True)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/en/password-reset/confirm/?uid=a&token=b")
        self.assertEqual(response["X-Robots-Tag"], "noindex")

    def test_bare_prefix_uses_the_language_redirect(self):
        self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = "en"
        response = self.client.get("/app/", secure=True)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/en/")
        self.assertIn("Cookie", response["Vary"])

    def test_bare_prefix_keeps_the_query_string(self):
        response = self.client.get("/app/?utm=x", secure=True, headers={"accept-language": "fr"})
        self.assertEqual(response["Location"], "/fr/?utm=x")

    def test_double_slash_never_becomes_a_protocol_relative_location(self):
        for path in ("/app//evil.com/", "/app///evil.com/", "/app//evil.com"):
            with self.subTest(path=path):
                response = self.client.get(path, secure=True)
                self.assertEqual(response.status_code, 302)
                self.assertEqual(response["Location"], "/evil.com/" if path.endswith("/") else "/evil.com")
                self.assertFalse(response["Location"].startswith("//"))

    def test_backslash_and_control_characters_never_start_an_external_location(self):
        for path in ("/app/%5Cevil.com", "/app//%5Cevil.com", "/app/%5C%5Cevil.com", "/app/%09/evil.com", "/app/%0D%0A/evil.com"):
            with self.subTest(path=path):
                response = self.client.get(path, secure=True)
                if path.endswith("%0D%0A/evil.com"):
                    # `.*` does not match a newline, so the route does not match at all.
                    self.assertEqual(response.status_code, 404)
                    continue
                self.assertEqual(response.status_code, 302)
                location = response["Location"]
                self.assertTrue(location.startswith("/"))
                self.assertNotIn(location[1:2], ("/", "\\"))
                self.assertFalse(location.startswith("//"))
                self.assertFalse(location.startswith("/\\"))

    def test_post_is_rejected(self):
        self.assertEqual(self.client.post("/app/en/login/", secure=True).status_code, 405)


class WebExportAbsentTests(TestCase):
    @override_settings(WHITENOISE_ROOT=None)
    def test_shell_page_404s_while_redirect_and_api_work(self):
        self.assertEqual(self.client.get("/ar/", secure=True).status_code, 404)
        self.assertEqual(self.client.get("/en/signup/", secure=True).status_code, 404)
        self.assertEqual(self.client.get("/", secure=True).status_code, 302)
        self.assertEqual(self.client.get("/app/ar/", secure=True).status_code, 302)
        self.assertEqual(self.client.get("/api/v1/session/", secure=True).status_code, 200)

    def test_settings_only_set_whitenoise_root_when_the_export_exists(self):
        with patch("pathlib.Path.is_dir", return_value=False):
            self.assertFalse(hasattr(load_settings_module({}), "WHITENOISE_ROOT"))
        with patch("pathlib.Path.is_dir", return_value=True):
            module = load_settings_module({})
        self.assertEqual(module.WHITENOISE_ROOT, module.BASE_DIR / "web-dist")


class WebHeadersTests(SimpleTestCase):
    def test_static_files_keep_their_immutable_headers(self):
        immutable = "max-age=315360000, public, immutable"
        headers = Headers([("Cache-Control", immutable)])
        add_web_headers(headers, "/srv/staticfiles/site.abc123.css", "/static/site.abc123.css")
        self.assertEqual(headers.items(), [("Cache-Control", immutable)])


class WorkflowContractTests(SimpleTestCase):
    def test_validation_workflow_contains_required_release_gates(self):
        workflow = (PROJECT_ROOT / ".github" / "workflows" / "django.yml").read_text(encoding="utf-8")
        required_commands = [
            "python manage.py makemigrations --check --dry-run",
            "python manage.py migrate --noinput",
            "python manage.py collectstatic --noinput",
            "python manage.py check --deploy --fail-level WARNING",
            "python manage.py test --testrunner mawareeth.sharding.ShardRunner --shard ${{ matrix.shard }}/4 "
            "--parallel auto --durations 20",
        ]
        # A test step may run under `timeout` so a hung worker dumps its stack.
        timeout = r"(?:timeout [^\n]*?20m )?"
        for command in required_commands:
            with self.subTest(command=command):
                # Each step line starts with spaces and then a non-space, so a
                # failed search cannot backtrack exponentially over the file.
                executable_step = (rf"- name: [^\n]+\n(?: +[^ \n][^\n]*\n)*? +run: "
                                   rf"{timeout}{re.escape(command)}(?:\n|$)")
                match = re.search(executable_step, workflow)
                self.assertIsNotNone(match)
                self.assertNotRegex(match.group(0), r"(?m)^ +if: false$")

    @unittest.skipUnless((PROJECT_ROOT / "Dockerfile").is_file(), "the release image has no Dockerfile")
    def test_dockerfile_copies_the_registry_for_the_export_check(self):
        dockerfile = (PROJECT_ROOT / "Dockerfile").read_text(encoding="utf-8")
        self.assertRegex(dockerfile, r"(?m)^COPY i18n/locales\.json /i18n/locales\.json$")

    @unittest.skipUnless((PROJECT_ROOT / "web").is_dir(), "the release image has no frontend sources")
    def test_export_locales_match_django_languages(self):
        codes = sorted(code for code, _name in settings.LANGUAGES)
        web = PROJECT_ROOT / "web"
        registry = json.loads((PROJECT_ROOT / "i18n" / "locales.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted(l["code"] for l in registry["locales"] if l["published"]), codes)
        generated = (web / "src" / "i18n" / "catalog.generated.ts").read_text(encoding="utf-8")
        locales = re.search(r"export const locales = \[([^\]]*)\]", generated).group(1)
        self.assertEqual(sorted(re.findall(r'"([a-z-]+)"', locales)), codes)
        check = (web / "scripts" / "check-export.mjs").read_text(encoding="utf-8")
        # The export check reads the published Locales from the registry itself: no second list.
        self.assertIn('"i18n", "locales.json"', check)
        self.assertRegex(check, r"const expected = Object\.fromEntries\(registry\.locales\.filter\(\(entry\) => entry\.published\)")
        self.assertIsNone(re.search(r"expected = \{[^}]*\b(ar|en|fr):", check))

    @unittest.skipUnless((PROJECT_ROOT / "web").is_dir(), "the release image has no frontend sources")
    def test_node_version_is_the_same_everywhere(self):
        web = PROJECT_ROOT / "web"
        nvmrc = (web / ".nvmrc").read_text(encoding="utf-8").strip()
        engines = json.loads((web / "package.json").read_text(encoding="utf-8"))["engines"]["node"]
        dockerfile = (PROJECT_ROOT / "Dockerfile").read_text(encoding="utf-8")
        image = re.search(r"FROM node:([0-9.]+)-slim@sha256:", dockerfile).group(1)
        self.assertEqual({nvmrc, engines, image}, {nvmrc})

    def test_image_build_fails_on_static_or_deploy_check_errors(self):
        dockerfile = (PROJECT_ROOT / "Dockerfile").read_text(encoding="utf-8")
        self.assertRegex(
            dockerfile,
            r"python manage\.py collectstatic --noinput && \\\n(?:.*\\\n)*?"
            r" +python manage\.py check --deploy --fail-level WARNING\n",
        )

    def test_publish_workflow_gates_untrusted_runs(self):
        workflow = (PROJECT_ROOT / ".github" / "workflows" / "deploy.yml").read_text(encoding="utf-8")
        required_snippets = (
            "github.event.workflow_run.conclusion == 'success'",
            "github.event.workflow_run.event == 'push'",
            "github.event.workflow_run.head_branch == 'master'",
            "branches: [master]",
            "ref: ${{ github.event.workflow_run.head_sha }}",
        )
        for snippet in required_snippets:
            with self.subTest(snippet=snippet):
                self.assertIn(snippet, workflow)

    def test_publish_workflow_builds_smokes_pushes_and_manifests_in_order(self):
        workflow = (PROJECT_ROOT / ".github" / "workflows" / "deploy.yml").read_text(encoding="utf-8")
        ordered_steps = (
            "- name: Build release image once",
            "- name: Smoke-test release image",
            "- name: Preflight release manifest inputs",
            "- name: Push smoke-tested image",
            "- name: Build and validate release manifest",
            "- name: Upload release manifest",
        )
        positions = [workflow.index(step) for step in ordered_steps]

        self.assertEqual(positions, sorted(positions))
        self.assertEqual(workflow.count("docker/build-push-action@"), 1)
        self.assertIn("load: true", workflow)
        self.assertIn("push: false", workflow)
        self.assertIn("/health/live/", workflow)
        self.assertIn("/health/release/", workflow)
        self.assertIn('data["release"] == expected and data["commit"] == expected', workflow)
        self.assertIn('docker push "$IMAGE_TAG"', workflow)
        self.assertIn("steps.push.outputs.digest", workflow)
        self.assertIn("release_manifest.py validate --input release-manifest.json", workflow)
        self.assertEqual(workflow.count('--expected-repository "${{ steps.image.outputs.repository }}"'), 3)
        self.assertNotIn("release-metadata.json", workflow)

    def test_publish_workflow_numbers_the_image_and_tags_only_after_publishing(self):
        workflow = (PROJECT_ROOT / ".github" / "workflows" / "deploy.yml").read_text(encoding="utf-8")
        ordered_steps = (
            "fetch-depth: 0",
            "- name: Derive release version",
            "- name: Build release image once",
            "- name: Push smoke-tested image",
            "- name: Upload release manifest",
            "tag-release:",
        )
        positions = [workflow.index(step) for step in ordered_steps]
        self.assertEqual(positions, sorted(positions))

        self.assertIn("APP_VERSION=${{ steps.version.outputs.version }}", workflow)
        self.assertIn("RELEASE_VERSION=${{ github.event.workflow_run.head_sha }}", workflow)
        self.assertIn("RELEASE_COMMIT_SHA=${{ github.event.workflow_run.head_sha }}", workflow)
        self.assertIn('data["version"] == os.environ["EXPECTED_VERSION"]', workflow)
        self.assertIn('deploy/version.sh check-tag "$version"', workflow)

        # Only the job that runs after a complete publish can write to the repository.
        self.assertRegex(workflow, r"(?m)^permissions:\n  contents: read\n  packages: write$")
        self.assertEqual(workflow.count("contents: write"), 1)
        tag_job = workflow[workflow.index("  tag-release:") :]
        self.assertRegex(tag_job, r"(?m)^    needs: publish$")
        self.assertRegex(tag_job, r"(?m)^    permissions:\n      contents: write$")
        self.assertNotRegex(tag_job, r"(?m)^ +(if|continue-on-error):")
        self.assertIn('deploy/version.sh tag "$VERSION" "$COMMIT_SHA"', tag_job)

    def test_image_build_passes_app_version_in_every_stage(self):
        dockerfile = (PROJECT_ROOT / "Dockerfile").read_text(encoding="utf-8")
        stages = {
            match.group(1): body
            for match, body in zip(
                re.finditer(r"(?m)^FROM \S+ AS (\w+)$", dockerfile),
                re.split(r"(?m)^FROM .*$", dockerfile)[1:],
            )
        }
        self.assertEqual(set(stages), {"web", "builder", "runtime"})
        for name, body in stages.items():
            self.assertEqual(len(re.findall(r"(?m)^ARG APP_VERSION=$", body)), 1, name)
        self.assertEqual(stages["builder"].count('APP_VERSION="$APP_VERSION"'), 2)
        self.assertEqual(stages["runtime"].count('APP_VERSION="$APP_VERSION"'), 1)
        # The export bakes the version into the footer; the ARG comes after npm ci so a new
        # number keeps the dependency layer cached.
        web = stages["web"]
        self.assertLess(web.index("RUN npm ci"), web.index("ARG APP_VERSION="))
        self.assertLess(web.index("ARG APP_VERSION="), web.index('RUN APP_VERSION="$APP_VERSION" WHATSAPP_NUMBER='))
        self.assertLess(web.index("RUN npm ci"), web.index("ARG WHATSAPP_NUMBER="))
        self.assertIn("COPY VERSION /VERSION", web)
        ignored = (PROJECT_ROOT / ".dockerignore").read_text(encoding="utf-8").split()
        self.assertNotIn("VERSION", ignored)

    def test_validation_workflow_builds_image_and_validates_caddyfile_before_merge(self):
        workflow = (PROJECT_ROOT / ".github" / "workflows" / "django.yml").read_text(encoding="utf-8")
        jobs = {}
        jobs_section = workflow[workflow.index("\njobs:\n") :]
        for match in re.finditer(r"(?m)^  ([a-z][a-z0-9-]*):\n((?:(?: {4}[^\n]*| *)\n)*)", jobs_section):
            self.assertNotIn(match.group(1), jobs)
            jobs[match.group(1)] = match.group(2)

        self.assertIn("image-build", jobs)
        image_build = jobs["image-build"]
        self.assertIn("docker/build-push-action@", image_build)
        self.assertIn("context: .", image_build)
        self.assertRegex(image_build, r"(?m)^ +push: false$")
        self.assertNotIn("load: true", image_build)
        self.assertNotIn("push: true", workflow)
        self.assertNotIn("docker push", workflow)
        self.assertNotIn("docker/login-action", workflow)

        self.assertIn("caddy-config", jobs)
        caddy = jobs["caddy-config"]
        self.assertIn("deploy/runtime-images.lock", caddy)
        self.assertIn("@sha256:[0-9a-f]{64}$", caddy)
        validate = "caddy adapt --config /etc/caddy/Caddyfile --adapter caddyfile --validate"
        # Blue and green routes in the default acme mode, then the cloudflare
        # and cloudflare-aop edge modes, then the broken-copy self-test.
        self.assertEqual(caddy.count(validate), 4)
        self.assertEqual(caddy.count('-v "$PWD/deploy/caddy/edge:/etc/caddy/edge:ro"'), 4)
        self.assertIn("-e EDGE_MODE=cloudflare -e REDIRECT_DOMAIN=ci.example.com", caddy)
        self.assertIn("-e EDGE_MODE=cloudflare-aop -e REDIRECT_DOMAIN=ci.example.com", caddy)
        # The cloudflare and cloudflare-aop steps each mount the Origin directory.
        self.assertEqual(caddy.count('-v "$origin:/etc/caddy/origin-tls:ro"'), 2)
        self.assertIn("extendedKeyUsage=clientAuth", caddy)
        self.assertIn('client.get("mode") == "require_and_verify"', caddy)
        self.assertIn("the client-auth policy for", caddy)
        self.assertIn("a catch-all TLS policy lacks client authentication while strict_sni_host is off", caddy)
        self.assertIn('server.get("strict_sni_host") is not True', caddy)
        self.assertIn('-v "$origin:/etc/caddy/origin-tls:ro"', caddy)
        self.assertIn("openssl req -x509", caddy)
        self.assertIn('"{http.request.uri}"', caddy)
        self.assertIn('as_dict(server.get("trusted_proxies"))', caddy)
        self.assertIn('.get("disable_certificates") is not True', caddy)
        self.assertIn('handler.get("handler") == "reverse_proxy"', caddy)
        self.assertIn('server.get("tls_connection_policies")', caddy)
        self.assertIn('as_dict(issuer).get("module") in ("acme", "zerossl")', caddy)
        self.assertEqual(caddy.count("docker run --rm --network none"), caddy.count("docker run"))
        self.assertIn("for slot in blue green; do", caddy)
        self.assertIn('"\\"dial\\":\\"app-$slot:8000\\""', caddy)
        self.assertIn("accepts invalid config", caddy)
        self.assertNotRegex(caddy, r"caddy:\d|sha256:[0-9a-f]{64}")

        for name in ("image-build", "caddy-config"):
            with self.subTest(job=name):
                self.assertRegex(jobs[name], r"(?m)^    timeout-minutes: \d+$")
                self.assertRegex(jobs[name], r"(?m)^    permissions:\n      contents: read$")
                self.assertNotRegex(jobs[name], r"(?m)^ +if:")

    def _validation_job(self, name):
        workflow = (PROJECT_ROOT / ".github" / "workflows" / "django.yml").read_text(encoding="utf-8")
        jobs_section = workflow[workflow.index("\njobs:\n") :]
        match = re.search(rf"(?m)^  {re.escape(name)}:\n((?:(?: {{4}}[^\n]*| *)\n)*)", jobs_section)
        self.assertIsNotNone(match)
        return match.group(1)

    def _assert_runs_every_web_gate(self, job, commands):
        self.assertIn("node-version-file: web/.nvmrc", job)
        for command in commands:
            with self.subTest(command=command):
                self.assertRegex(job, rf"(?m)^ +run: {re.escape(command)}$")
        self.assertNotRegex(job, r"(?m)^ +continue-on-error:")
        # No job-level condition either: a skipped job leaves the run successful.
        self.assertNotRegex(job, r"(?m)^    if:")

    def test_validation_workflow_gates_on_the_web_job(self):
        job = self._validation_job("web")
        self._assert_runs_every_web_gate(
            job,
            (
                "npm ci",
                "npm run i18n",
                "npm run lint",
                "npm run typecheck",
                "npm test",
                "npm run build",
                "node scripts/check-export.mjs",
            ),
        )
        # Every gate always runs.
        self.assertNotRegex(job, r"(?m)^ +(?:- )?if:")

    def test_validation_workflow_gates_on_every_browser_test_shard(self):
        job = self._validation_job("web-e2e")
        shards = re.search(r"(?m)^        shard: \[([\d, ]+)\]$", job)
        self.assertIsNotNone(shards)
        numbers = [int(number) for number in shards.group(1).split(",")]
        # A missing shard would silently drop its share of the browser tests.
        self.assertEqual(numbers, list(range(1, len(numbers) + 1)))
        self.assertNotRegex(job, r"(?m)^ +exclude:")
        self._assert_runs_every_web_gate(
            job,
            (
                "npm ci",
                "npm run build",
                "npx playwright install --with-deps chromium",
                f"npm run test:e2e -- --shard=${{{{ matrix.shard }}}}/{len(numbers)}",
            ),
        )
        # Every gate always runs. The only conditional step is the failure-report upload,
        # which runs after the gates and cannot turn a failed job green.
        steps = re.split(r"(?m)^      - ", job)[1:]
        conditional = [step for step in steps if re.search(r"(?m)^ +if:", step)]
        self.assertEqual(len(conditional), 1)
        self.assertIn("uses: actions/upload-artifact@", conditional[0])
        self.assertIs(steps[-1], conditional[0])

    def test_validation_workflow_gates_on_every_django_test_shard(self):
        job = self._validation_job("django-tests")
        shards = re.search(r"(?m)^        shard: \[([\d, ]+)\]$", job)
        self.assertIsNotNone(shards)
        numbers = [int(number) for number in shards.group(1).split(",")]
        # A missing shard would silently drop its share of the tests.
        self.assertEqual(numbers, list(range(1, len(numbers) + 1)))
        self.assertIn(f"--shard ${{{{ matrix.shard }}}}/{len(numbers)} ", job)
        self.assertNotRegex(job, r"(?m)^ +(?:- )?(?:if|exclude|continue-on-error):")
        self.assertIn("needs: [django-tests]", self._validation_job("validate"))

    def test_validation_workflow_runs_every_deploy_suite(self):
        job = self._validation_job("deploy-shell")
        self.assertRegex(job, r"(?m)^        suites: \[release, monitor, others\]$")
        # "others" is everything the named runners do not take.
        self.assertIn("selected=(deploy/tests/test_!(release|monitor).sh)", job)
        self.assertEqual(job.count("for suite in $DEPLOY_SUITES; do"), 2)
        self.assertNotRegex(job, r"(?m)^ +(?:- )?(?:exclude|continue-on-error):")
        # Only ShellCheck is limited to one runner, and that runner is in the matrix.
        self.assertEqual(re.findall(r"(?m)^        if: (.*)$", job), ["matrix.suites == 'monitor'"])

    def test_publish_smoke_test_covers_the_frontend_and_api(self):
        workflow = (PROJECT_ROOT / ".github" / "workflows" / "deploy.yml").read_text(encoding="utf-8")
        start = workflow.index("- name: Smoke-test release image")
        smoke = workflow[start : workflow.index("- name: Preflight release manifest inputs")]
        for snippet in ("X-Forwarded-Proto: https", "/ar/", 'dir="rtl"', "/_next/static/", "/api/v1/session/"):
            with self.subTest(snippet=snippet):
                self.assertIn(snippet, smoke)

    def _production_deploy_workflow(self):
        return (PROJECT_ROOT / ".github" / "workflows" / "deploy-production.yml").read_text(encoding="utf-8")

    def test_production_deploy_runs_after_publish_or_by_dispatch_only(self):
        workflow = self._production_deploy_workflow()
        on_section = re.search(r"(?m)^on:\n((?:(?: +[^\n]*)?\n)*?)(?=^\S)", workflow)
        self.assertIsNotNone(on_section)
        triggers = re.findall(r"(?m)^  ([a-z_]+):", on_section.group(1))
        self.assertEqual(triggers, ["workflow_run", "workflow_dispatch"])
        self.assertIn(
            '  workflow_run:\n    workflows: ["Publish Release Image"]\n    types:\n      - completed\n'
            "    branches: [master]\n",
            on_section.group(1),
        )
        inputs = re.findall(r"(?m)^      ([a-z_-]+):$", on_section.group(1))
        self.assertEqual(inputs, ["sha"])
        for trigger in ("push:", "pull_request", "schedule:", "repository_dispatch"):
            with self.subTest(trigger=trigger):
                self.assertNotIn(trigger, workflow)

    def test_production_deploy_is_gated_and_serialized(self):
        workflow = self._production_deploy_workflow()
        self.assertRegex(workflow, r"(?m)^    environment: production$")
        self.assertRegex(workflow, r"(?m)^concurrency:\n  group: deploy-production\n  cancel-in-progress: false$")
        self.assertNotIn("cancel-in-progress: true", workflow)
        self.assertRegex(workflow, r"(?m)^permissions:\n  contents: read$")

    def test_production_deploy_resolves_and_validates_sha_before_anything_else(self):
        workflow = self._production_deploy_workflow()
        jobs_section = workflow[workflow.index("\njobs:\n") :]
        first_job = re.search(r"(?m)^  ([a-z][a-z0-9-]*):\n", jobs_section)
        self.assertIsNotNone(first_job)
        self.assertEqual(first_job.group(1), "resolve-sha")
        resolve = jobs_section[first_job.end() : jobs_section.index("\n  deploy:\n")]
        # An automatic run starts only from a successful master publish run of this repository.
        for condition in (
            "github.ref == 'refs/heads/master' &&",
            "github.event_name == 'workflow_dispatch' ||",
            "github.event.workflow_run.conclusion == 'success' &&",
            "github.event.workflow_run.head_branch == 'master' &&",
            "github.event.workflow_run.repository.full_name == github.repository",
        ):
            with self.subTest(condition=condition):
                self.assertIn(condition, resolve)
        self.assertRegex(resolve, r"(?m)^    permissions:\n      actions: read\n    outputs:\n")
        self.assertIn("INPUT_SHA: ${{ inputs.sha }}", resolve)
        self.assertIn("PUBLISH_RUN_ID: ${{ github.event.workflow_run.id }}", resolve)
        # The SHA comes from the publish run's own manifest artifact, not the event's head_sha.
        self.assertIn('capture("^release-manifest-(?<sha>[0-9a-f]{40})$")', resolve)
        self.assertNotIn("head_sha", workflow)
        self.assertIn('[[ "$sha" =~ ^[0-9a-f]{40}$ ]]', resolve)
        self.assertNotIn("uses:", resolve)
        self.assertNotIn("environment:", resolve)
        self.assertIn("    needs: resolve-sha\n", workflow)
        # The SHA reaches scripts only through the environment, never inlined;
        # the run name only displays the dispatch input.
        self.assertEqual(workflow.count("inputs.sha"), 2)
        self.assertIn("format('Deploy {0}', inputs.sha)", workflow)
        self.assertEqual(
            workflow.count("needs.resolve-sha.outputs.sha"),
            workflow.count("SHA: ${{ needs.resolve-sha.outputs.sha }}"),
        )
        deploy = jobs_section[jobs_section.index("\n  deploy:\n") :]
        self.assertEqual(deploy.count("SHA: ${{ needs.resolve-sha.outputs.sha }}"), 2)
        self.assertLess(deploy.index('[[ "$SHA" =~ ^[0-9a-f]{40}$ ]]'), deploy.index("uses: tailscale/github-action@"))

    def test_production_deploy_reaches_the_host_only_over_tailscale_with_a_pinned_key(self):
        workflow = self._production_deploy_workflow()
        self.assertLess(workflow.index("uses: tailscale/github-action@"), workflow.index("ssh -T"))
        self.assertIn("tags: tag:ci-deploy", workflow)
        self.assertIn("-o StrictHostKeyChecking=yes", workflow)
        self.assertIn('-o UserKnownHostsFile="$dir/known_hosts"', workflow)
        self.assertIn("-o GlobalKnownHostsFile=/dev/null", workflow)
        self.assertIn("-o BatchMode=yes", workflow)
        self.assertNotRegex(workflow, r"StrictHostKeyChecking=(?!yes)")
        self.assertNotIn("ssh-keyscan", workflow)
        self.assertEqual(workflow.count("ssh -T"), 1)
        # The SHA is the only payload sent to the host.
        self.assertRegex(workflow, r'(?m)^ +"mawareeth-deploy@\$DEPLOY_HOST" "\$SHA" 2>&1 \| tee "\$dir/output" \|\| status=\$\?$')

    def test_production_deploy_secrets_appear_only_in_env_or_with_mappings(self):
        workflow = self._production_deploy_workflow()
        lines = workflow.splitlines()
        references = [index for index, line in enumerate(lines) if "${{ secrets." in line]
        self.assertEqual(len(references), 3)
        for index in references:
            line = lines[index]
            with self.subTest(line=line.strip()):
                self.assertRegex(line, r"^ +[A-Za-z_-]+: \$\{\{ secrets\.[A-Z_]+ \}\}$")
                indent = len(line) - len(line.lstrip())
                parent = next(
                    lines[earlier]
                    for earlier in range(index - 1, -1, -1)
                    if lines[earlier].strip() and len(lines[earlier]) - len(lines[earlier].lstrip()) < indent
                )
                self.assertIn(parent.strip(), ("env:", "with:"))
        # No run block body contains an expression at all.
        run_blocks = re.findall(r"(?m)^( +)run: \|\n((?:\1 +[^\n]*\n|\n)*)", workflow)
        self.assertTrue(run_blocks)
        for _, body in run_blocks:
            self.assertNotIn("${{", body)

    def test_production_deploy_runs_from_master_with_no_token_and_reports(self):
        workflow = self._production_deploy_workflow()
        self.assertEqual(workflow.count("\n    if: github.ref == 'refs/heads/master'\n"), 1)
        self.assertIn("\n    if: >-\n      github.ref == 'refs/heads/master' &&\n", workflow)
        deploy = workflow[workflow.index("\n  deploy:\n") :]
        self.assertRegex(deploy, r"(?m)^    permissions: \{\}$")
        self.assertIn('>> "$GITHUB_STEP_SUMMARY"', deploy)
        self.assertIn("s/^ci-deploy: result=//p", deploy)
        self.assertIn('if [ -z "$DEPLOY_SSH_KEY" ]; then', deploy)
        self.assertIn("printf '%s\\n' \"$DEPLOY_SSH_KEY\" | tr -d '\\r'", deploy)

    def test_production_deploy_never_allows_contract_or_recover(self):
        workflow = self._production_deploy_workflow()
        for forbidden in ("--allow-contract", "recover", "release.sh", "runtime.sh", "docker", "manifest.json"):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, workflow)

    def test_publish_workflow_requires_the_whatsapp_number_variable(self):
        # The web export has no built-in support number (Epic 13 retro F-6), so the release image takes it from
        # the repository variable, and publishing refuses before the build when the variable is unset or malformed.
        workflow = (PROJECT_ROOT / ".github" / "workflows" / "deploy.yml").read_text(encoding="utf-8")
        check = workflow.index("- name: Check the WhatsApp number")
        self.assertLess(check, workflow.index("- name: Build release image once"))
        self.assertIn("WHATSAPP_NUMBER: ${{ vars.WHATSAPP_NUMBER }}", workflow[check:])
        self.assertIn("WHATSAPP_NUMBER=${{ vars.WHATSAPP_NUMBER }}", workflow)
        dockerfile = (PROJECT_ROOT / "Dockerfile").read_text(encoding="utf-8")
        self.assertIn('WHATSAPP_NUMBER="$WHATSAPP_NUMBER" npm run build', dockerfile)
        next_config = (PROJECT_ROOT / "web" / "next.config.ts").read_text(encoding="utf-8")
        self.assertNotRegex(next_config, r"\+?9665\d{8}")

    def test_workflows_pin_third_party_actions(self):
        for name in ("deploy.yml", "django.yml", "deploy-production.yml", "cloudflare-ips.yml"):
            workflow = (PROJECT_ROOT / ".github" / "workflows" / name).read_text(encoding="utf-8")
            action_references = re.findall(r"(?m)^\s*(?:-\s+)?uses:\s*(\S+)", workflow)

            with self.subTest(workflow=name):
                self.assertTrue(action_references)
                self.assertEqual(len(action_references), workflow.count("uses:"))
            for reference in action_references:
                with self.subTest(workflow=name, reference=reference):
                    self.assertRegex(reference, r"^[^@]+@[0-9a-f]{40}$")


class ShardingTests(SimpleTestCase):
    def tests(self):
        def case(name, methods):
            return type(name, (unittest.TestCase,), {method: lambda self: None for method in methods})

        return [cls(method) for cls, methods in ((case(f"Case{n}", ("test_a", "test_b")), ("test_a", "test_b")) for n in range(7))
                for method in methods]

    def test_the_shards_run_every_test_once_and_keep_classes_whole(self):
        tests = self.tests()
        shards = [sharding.select(tests, index, 3) for index in (1, 2, 3)]
        self.assertCountEqual([test for shard in shards for test in shard], tests)
        classes = [{type(test) for test in shard} for shard in shards]
        self.assertEqual([len(names) for names in classes], [3, 2, 2])
        self.assertEqual(sum(len(names) for names in classes), len(set.union(*classes)))

    def test_a_module_that_fails_to_import_fails_every_shard(self):
        broken = unittest.defaultTestLoader.loadTestsFromName("mawareeth.no_such_module")._tests
        self.assertEqual(len(broken), 1)
        for index in (1, 2, 3):
            self.assertIn(broken[0], sharding.select(self.tests() + broken, index, 3))

    def test_only_a_real_shard_is_accepted(self):
        self.assertEqual(sharding.shard_type("2/4"), (2, 4))
        for value in ("0/4", "5/4", "1", "1/0", "a/b", ""):
            with self.subTest(value=value), self.assertRaises(ArgumentTypeError):
                sharding.shard_type(value)


class FoundationReadinessTests(SimpleTestCase):
    def test_catalog_failure_and_success_cache(self):
        from mawareeth import ops_views
        with patch.object(ops_views, "_foundation_ok", False), patch("i18n.catalog", side_effect=RuntimeError("broken")):
            with self.assertRaises(RuntimeError):
                ops_views.foundation_ready()
            self.assertFalse(ops_views._foundation_ok)
        with patch.object(ops_views, "_foundation_ok", False):
            self.assertTrue(ops_views.foundation_ready())
            with patch("i18n.catalog", side_effect=RuntimeError("broken")):
                self.assertTrue(ops_views.foundation_ready())

    def test_public_failure(self):
        from mawareeth import ops_views
        from django.test import RequestFactory
        with patch.object(ops_views, "_readiness_checks", side_effect=RuntimeError("broken")), self.assertLogs("mawareeth.ops_views"):
            response = ops_views.ready(RequestFactory().get("/health/ready/"))
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.content, b'{"status": "error"}')


class RemainingDjangoPagesTests(TestCase):
    """The Django pages that remain (moved, 404, 500) are static text: no scripts, no remote assets, no legacy CSP."""

    def test_legacy_csp_middleware_and_policy_are_gone(self):
        from mawareeth import middleware, web_headers

        self.assertFalse(hasattr(middleware, "LegacyPageCSPMiddleware"))
        self.assertFalse(hasattr(web_headers, "LEGACY_CSP"))
        self.assertNotIn("mawareeth.middleware.LegacyPageCSPMiddleware", settings.MIDDLEWARE)

    def test_moved_and_not_found_pages_carry_no_legacy_policy(self):
        for path, status in (("/en/1/results/", 410), ("/en/no-such-legacy-page/", 404)):
            with self.subTest(path=path):
                response = self.client.get(path, secure=True)
                self.assertEqual(response.status_code, status)
                self.assertNotIn("Content-Security-Policy", response)

    def test_no_remaining_template_loads_remote_assets_or_runs_inline_script(self):
        root = Path(settings.BASE_DIR)
        templates = [*root.glob("calc/templates/**/*.html")]
        self.assertTrue(templates)
        remote = re.compile(r'<(?:script|img|iframe|source)\b[^>]*\bsrc\s*=\s*["\']https?://|<link\b[^>]*\bhref\s*=\s*["\']https?://', re.I)
        inline = re.compile(r'<script\b', re.I)
        for template in templates:
            text = template.read_text(encoding="utf-8")
            with self.subTest(template=str(template.relative_to(root))):
                self.assertIsNone(remote.search(text))
                self.assertIsNone(inline.search(text))


class InboundLogRedactionTests(SimpleTestCase):
    def test_redact_replaces_only_the_secret_segment(self):
        from mawareeth.log_redaction import redact
        self.assertEqual(redact('POST /api/v1/support/inbound/Sec_ret-123/ HTTP/1.1 200'),
                         'POST /api/v1/support/inbound/[redacted]/ HTTP/1.1 200')
        self.assertEqual(redact('/api/v1/support/inbound/abc?x=1'), '/api/v1/support/inbound/[redacted]?x=1')
        self.assertEqual(redact('/api/v1/support/contact/'), '/api/v1/support/contact/')

    def test_the_console_filter_redacts_the_formatted_message(self):
        import logging
        from mawareeth.log_redaction import RedactInboundSecret
        record = logging.LogRecord('x', logging.ERROR, __file__, 1, 'Not Found: %s',
                                   ('/api/v1/support/inbound/TOPSECRET/',), None)
        self.assertTrue(RedactInboundSecret().filter(record))
        self.assertNotIn('TOPSECRET', record.getMessage())
        self.assertIn('/support/inbound/[redacted]/', record.getMessage())
        self.assertIn('redact_inbound_secret', settings.LOGGING['filters'])
        self.assertEqual(settings.LOGGING['handlers']['console']['filters'], ['redact_inbound_secret'])

    @unittest.skipUnless(importlib.util.find_spec('fcntl'), 'gunicorn needs fcntl')
    def test_gunicorn_access_log_atoms_are_redacted(self):
        from datetime import timedelta

        from gunicorn.config import Config
        from mawareeth.gunicorn_logging import RedactingLogger
        logger = RedactingLogger(Config())
        request = Mock(headers=[('REFERER', 'https://x/support/inbound/SECRET/')], method='POST',
                       path='/api/v1/support/inbound/SECRET/', query='', version=(1, 1))
        environ = {'REQUEST_METHOD': 'POST', 'RAW_URI': '/api/v1/support/inbound/SECRET/',
                   'SERVER_PROTOCOL': 'HTTP/1.1', 'PATH_INFO': '/api/v1/support/inbound/SECRET/',
                   'HTTP_REFERER': 'https://x/support/inbound/SECRET/'}
        response = Mock(status='200 OK', status_code=200, sent=2, headers=[], response_length=2)
        atoms = logger.atoms(response, request, environ, timedelta(milliseconds=10))
        for key in ('r', 'U', 'f'):
            self.assertNotIn('SECRET', atoms[key])
        self.assertIn('/support/inbound/[redacted]', atoms['r'])


class InboundSecretSettingTests(SimpleTestCase):
    def test_parsing_and_validation(self):
        from mawareeth.settings import _inbound_secrets
        one, two = 'a' * 32, 'B-_' * 20
        self.assertEqual(_inbound_secrets(''), ())
        self.assertEqual(_inbound_secrets('  '), ())
        self.assertEqual(_inbound_secrets(one), (one,))
        self.assertEqual(_inbound_secrets(f'{one},{two}'), (one, two))
        for bad in (f'{one},{two},{one}', f'{one},,{two}', f'{one},', f',{one}', f'{one}/x', 'short', 'a' * 129):
            with self.assertRaises(ImproperlyConfigured, msg=bad):
                _inbound_secrets(bad)


class LocalTestSelectionTests(SimpleTestCase):
    def test_public_api_inputs_select_its_tests(self):
        from scripts.test_changed import select

        chosen, _unmatched = select(["i18n/terms/fr.json"])
        self.assertLessEqual({"public_api.tests.test_lists", "public_api.tests.test_openapi"}, set(chosen))
        for name in ("presets/sa/2025-02-21.toml", "presets/sa/2025-02-21.checklist.toml"):
            self.assertIn("public_api.tests.test_openapi", select([name])[0])
