import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy import text

from app.db import SessionLocal, engine
from app.models import (Agent, EmailToken, HealthCheck, MetricRecord,
                        Notification, RefreshToken, Service, Workspace)
from app.monitoring.checker import run_check

log = logging.getLogger(__name__)
_locks = set(); _lock = threading.Lock()
scheduler = None
# Bounded concurrency: checks used to run strictly sequentially in the
# scheduler thread, so one 30s-timeout service delayed every other service.
_MAX_PARALLEL_CHECKS = 5
# Agents heartbeat every ~15s; no heartbeat for 2 minutes means offline.
# (Status was never swept, so dead agents showed "online" forever.)
_AGENT_OFFLINE_AFTER = timedelta(seconds=120)
_ADVISORY_LOCK_KEY = 727272


def _mark_stale_agents_offline(db, now):
    cutoff = now - _AGENT_OFFLINE_AFTER
    stale = (db.query(Agent)
             .filter(Agent.status == "online", Agent.last_heartbeat_at.isnot(None),
                     Agent.last_heartbeat_at < cutoff).all())
    for a in stale:
        a.status = "offline"
    if stale:
        db.commit()
        log.info("marked %d stale agent(s) offline", len(stale))


def _check_one(service_id):
    with _lock:
        if str(service_id) in _locks:
            return
        _locks.add(str(service_id))
    try:
        sdb = SessionLocal()
        try:
            svc = sdb.get(Service, service_id)
            if svc: run_check(sdb, svc)
        finally: sdb.close()
    except Exception:
        log.exception("check failed for %s", service_id)
    finally:
        with _lock: _locks.discard(str(service_id))


def check_due_services():
    db = SessionLocal()
    lock_conn = None
    try:
        # Multi-worker/multi-instance deploys would otherwise each run every
        # check (duplicate rows, duplicate incidents). A Postgres advisory
        # lock elects one ticker; other dialects (tests) skip it.
        if engine.dialect.name == "postgresql":
            # Dedicated connection: a session commit would return the
            # session's connection to the pool still holding the lock.
            lock_conn = engine.connect()
            got = lock_conn.execute(
                text("SELECT pg_try_advisory_lock(:k)"), {"k": _ADVISORY_LOCK_KEY}).scalar()
            if not got:
                log.debug("another instance holds the scheduler lock; skipping tick")
                return
        now = datetime.now(UTC)
        _mark_stale_agents_offline(db, now)
        rows = db.query(Service.id, Service.last_checked_at, Service.interval_seconds).all()
        due = []
        for sid, last_checked, interval in rows:
            interval = max(interval or 60, 30)
            if last_checked is not None:
                if last_checked.tzinfo is None:
                    last_checked = last_checked.replace(tzinfo=UTC)
                if (now - last_checked).total_seconds() < interval:
                    continue
            due.append(sid)
        if due:
            with ThreadPoolExecutor(max_workers=_MAX_PARALLEL_CHECKS) as pool:
                list(pool.map(_check_one, due))
    except Exception:
        log.exception("scheduler tick failed")
    finally:
        if lock_conn is not None:
            try:
                lock_conn.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": _ADVISORY_LOCK_KEY})
            except Exception:  # noqa: BLE001 - connection close releases the lock anyway
                pass
            lock_conn.close()
        db.close()


def prune_old_data():
    """Enforce each workspace's retention_days (default 90) on the
    high-volume tables, and drop expired auth tokens. Audit logs and
    incidents are kept. Idempotent; safe to run from any instance."""
    db = SessionLocal()
    try:
        now = datetime.now(UTC)
        total = 0
        for ws in db.query(Workspace).all():
            try:
                days = int((ws.settings_json or {}).get("retention_days", 90))
            except (TypeError, ValueError):
                days = 90
            days = max(1, min(days, 3650))
            cutoff = now - timedelta(days=days)
            total += (db.query(HealthCheck)
                      .filter(HealthCheck.workspace_id == ws.id,
                              HealthCheck.checked_at < cutoff)
                      .delete(synchronize_session=False))
            total += (db.query(MetricRecord)
                      .filter(MetricRecord.workspace_id == ws.id,
                              MetricRecord.recorded_at < cutoff)
                      .delete(synchronize_session=False))
            total += (db.query(Notification)
                      .filter(Notification.workspace_id == ws.id,
                              Notification.read.is_(True),
                              Notification.created_at < cutoff)
                      .delete(synchronize_session=False))
        total += (db.query(RefreshToken)
                  .filter(RefreshToken.expires_at < now)
                  .delete(synchronize_session=False))
        total += (db.query(EmailToken)
                  .filter(EmailToken.expires_at < now)
                  .delete(synchronize_session=False))
        db.commit()
        if total:
            log.info("retention prune removed %d row(s)", total)
        return total
    except Exception:
        db.rollback()
        log.exception("retention prune failed")
        return 0
    finally:
        db.close()


def start_scheduler():
    global scheduler
    if scheduler: return scheduler
    scheduler = BackgroundScheduler()
    scheduler.add_job(check_due_services, "interval", seconds=15, id="check_due",
                      replace_existing=True, max_instances=1, coalesce=True,
                      misfire_grace_time=30)
    scheduler.add_job(prune_old_data, "interval", hours=24, id="retention_prune",
                      replace_existing=True, max_instances=1, coalesce=True,
                      next_run_time=datetime.now(UTC) + timedelta(minutes=5))
    scheduler.start(); log.info("Scheduler started")
    return scheduler


def stop_scheduler():
    global scheduler
    if scheduler: scheduler.shutdown(wait=False); scheduler = None
