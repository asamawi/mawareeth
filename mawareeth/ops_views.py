import logging

from django.conf import settings
from django.contrib.auth.decorators import login_not_required
from django.db import connections, transaction
from django.db.migrations.executor import MigrationExecutor
from django.http import JsonResponse
from django.views.decorators.cache import never_cache

logger = logging.getLogger(__name__)

# A stalled or locked database must fail the probe quickly (Caddy's active
# health check gives up after 3s) instead of pinning a gunicorn worker until
# gunicorn's 60s timeout. Both limits apply per statement, not to the probe as
# a whole, and do not cover connecting (DATABASE_CONNECT_TIMEOUT does).
READINESS_DB_TIMEOUT = "2s"


def _database_ready():
    connection = connections["default"]
    connection.ensure_connection()
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
        row = cursor.fetchone()
    return bool(row and row[0] == 1)


def _schema_ready():
    # Ready only when every migration this release ships has been applied.
    # Migrations applied by a newer release are ignored, so an older slot
    # stays ready across a compatible expand/migrate handover.
    executor = MigrationExecutor(connections["default"])
    targets = executor.loader.graph.leaf_nodes()
    return not executor.migration_plan(targets)


def _support_ready():
    # Cheap existence probes: the support tables are part of this release's schema, and SMTP is deliberately
    # not a dependency (an outside outage must not take a slot out of rotation; the outbox retries).
    from support.models import Outbox, SupportSignal, Ticket, TicketDeletion, TicketMessage

    for model in (Ticket, TicketMessage, Outbox, TicketDeletion, SupportSignal):
        model.objects.exists()
    return True


def _checks_pass():
    if not _database_ready():
        logger.warning("Readiness check failed: database did not answer SELECT 1.")
        return False
    if not _schema_ready():
        logger.warning("Readiness check failed: unapplied migrations for this release.")
        return False
    _support_ready()
    foundation_ready()
    return True


def _readiness_checks():
    connection = connections["default"]
    if connection.vendor != "postgresql" or connection.in_atomic_block:
        # Inside an outer atomic block the probe's atomic() would only be a
        # savepoint, and SET LOCAL would outlive it until the outer transaction
        # ends, so the timeouts are applied only in the probe's own transaction.
        return _checks_pass()
    # SET LOCAL lasts only until this transaction ends, so pooled connections
    # (conn_max_age) keep their session defaults for ordinary requests.
    # The timeouts bound each statement; connect_timeout bounds connecting.
    with transaction.atomic(using="default"):
        with connection.cursor() as cursor:
            cursor.execute(f"SET LOCAL statement_timeout = '{READINESS_DB_TIMEOUT}'")
            cursor.execute(f"SET LOCAL lock_timeout = '{READINESS_DB_TIMEOUT}'")
        return _checks_pass()


@login_not_required
@never_cache
def live(request):
    return JsonResponse({"status": "ok", "service": "mawareeth"})


# Kept out of ATOMIC_REQUESTS so the probe's own transaction, and its SET LOCAL
# timeouts, still apply if that setting is ever enabled.
@login_not_required
@transaction.non_atomic_requests
@never_cache
def ready(request):
    try:
        if _readiness_checks():
            return JsonResponse({"status": "ok", "database": "ok", "schema": "ok", "foundation": "ok",
                                 "support": "ok"})
    except Exception:
        # Readiness must remain safe for public probes: do not expose driver,
        # database, or configuration details when its dependency is unavailable.
        # The cause is logged server-side only.
        logger.exception("Readiness check failed.")
    return JsonResponse({"status": "error"}, status=503)


@login_not_required
@never_cache
def release(request):
    from api.snapshots import READ_VERSIONS, reader_content, write_version, writer_content

    # What the readers accept and what the persisting writer can emit; release.sh hands the prior slot's
    # reader advertisement to release_check, which compares it with this image's writer.
    reads_relationships, reads_features = reader_content()
    writes_relationships, writes_features = writer_content()
    payload = {
        "status": "ok",
        "version": settings.APP_VERSION,
        "release": settings.RELEASE_VERSION,
        "snapshot_reads": sorted(READ_VERSIONS),
        "snapshot_writes": write_version(),
        "snapshot_relationships": list(reads_relationships),
        "snapshot_features": list(reads_features),
        "snapshot_writes_relationships": list(writes_relationships),
        "snapshot_writes_features": list(writes_features),
    }
    if settings.RELEASE_COMMIT_SHA:
        payload["commit"] = settings.RELEASE_COMMIT_SHA
    return JsonResponse(payload)


_foundation_ok = False


def foundation_ready():
    global _foundation_ok
    if not _foundation_ok:
        import engine
        import presentation
        from api import snapshots
        from mawareeth.release_gates import catalogs
        catalogs()
        if snapshots.write_version() not in snapshots.READ_VERSIONS:
            raise ValueError("snapshot writer unsupported")
        _foundation_ok = True
    return True
