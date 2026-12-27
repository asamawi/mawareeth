from collections import Counter
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import connection
from django.db.models import Max
from django.utils import timezone
from api.models import SavedCase, ShareLink, ShareInvite
from api import snapshots
from mawareeth.ops_views import _schema_ready
from mawareeth.release_gates import catalogs
from public_api import prefill
from public_api.models import ApiKey, PrefillToken, UsageCounter


class Command(BaseCommand):
    requires_system_checks = []

    def handle(self, **options):
        try:
            self.check_restore()
        except Exception:
            # Database/setup failures must not expose driver details or credentials.
            self.stdout.write("failures=1")
            raise SystemExit(1)

    def check_restore(self):
        failed = 0
        try:
            assert _schema_ready()
            catalogs()
        except Exception:
            failed += 1
        versions = Counter()
        users = get_user_model().objects.values("pk")
        for row in SavedCase.objects.iterator():
            versions[row.schema_version] += 1
            try:
                assert row.schema_version in snapshots.READ_VERSIONS
                assert snapshots.grapheme_count(row.name) <= snapshots.NAME_LIMIT and row.revision >= 1
                assert users.filter(pk=row.owner_id).exists()
                snapshots.decode(row.schema_version, row.snapshot, "check", "time")
            except Exception:
                failed += 1
                self.stdout.write(f"failed_saved_pk={row.pk}")
        for version, count in sorted(versions.items()):
            self.stdout.write(f"version={version} count={count}")
        now = timezone.now()
        for model in (ShareLink, ShareInvite):
            counts = Counter(active=0, revoked=0, expired=0)
            for row in model.objects.iterator():
                counts["revoked" if row.revoked_at else "expired" if row.expires_at <= now else "active"] += 1
                if not SavedCase.objects.filter(pk=row.saved_case_id).exists():
                    failed += 1
                if model is ShareInvite and row.accepted_at and (row.accepted_by_id is None or not users.filter(pk=row.accepted_by_id).exists()):
                    failed += 1
            self.stdout.write(model.__name__ + " " + " ".join(f"{key}={value}" for key, value in counts.items()))
        # A restored backup brings back expired links; the runbook purges them before this check.
        expired = prefill.expired().count()
        if expired:
            failed += 1
        self.stdout.write(f"prefill tokens={PrefillToken.objects.count()} expired={expired}")
        revoked = ApiKey.objects.filter(revoked_at__isnull=False).count()
        self.stdout.write(f"api_keys active={ApiKey.objects.count() - revoked} revoked={revoked} "
                          f"usage_rows={UsageCounter.objects.count()}")
        failed += self.check_support()
        self.stdout.write(f"failures={failed}")
        if failed:
            raise SystemExit(1)

    def check_support(self):
        from support.deletion import sha256_hex
        from support.models import Outbox, Ticket, TicketDeletion

        failed = 0
        ledger = {hash_: number for hash_, number in TicketDeletion.objects.values_list("token_hash", "number")}
        unreplayed = sum(1 for token in Ticket.objects.values_list("reply_token", flat=True).iterator()
                         if sha256_hex(token) in ledger)
        top = max(Ticket.objects.aggregate(m=Max("number"))["m"] or 0,
                  TicketDeletion.objects.aggregate(m=Max("number"))["m"] or 0)
        sequence_ok = 1
        if connection.vendor == "postgresql":
            with connection.cursor() as cursor:
                cursor.execute("SELECT pg_get_serial_sequence('support_ticket', 'number')")
                name = cursor.fetchone()[0]
                cursor.execute(f"SELECT last_value, is_called FROM {name}")
                last, called = cursor.fetchone()
            sequence_ok = int(last + (1 if called else 0) > top)
        if unreplayed:
            failed += 1
        if not sequence_ok:
            failed += 1
        pending = Outbox.objects.filter(status__in=[Outbox.PENDING, Outbox.SENDING]).count()
        self.stdout.write(
            f"support tickets={Ticket.objects.count()} pending={pending} "
            f"failed={Outbox.objects.filter(status=Outbox.FAILED).count()} ledger={len(ledger)} "
            f"unreplayed={unreplayed} sequence_ok={sequence_ok}")
        return failed
