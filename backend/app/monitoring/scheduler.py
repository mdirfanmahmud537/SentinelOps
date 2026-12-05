import threading, logging
from datetime import datetime, timezone, timedelta
from apscheduler.schedulers.background import BackgroundScheduler
from app.db import SessionLocal
from app.models import Service
from app.monitoring.checker import run_check
log=logging.getLogger(__name__)
_locks=set(); _lock=threading.Lock()
scheduler=None
def check_due_services():
    db=SessionLocal()
    try:
        now=datetime.now(timezone.utc)
        services=db.query(Service).all()
        for s in services:
            interval=max(s.interval_seconds or 60, 30)
            if s.last_checked_at and (now-s.last_checked_at).total_seconds() < interval: continue
            with _lock:
                if str(s.id) in _locks: continue
                _locks.add(str(s.id))
            try:
                # fresh session per service to avoid stale state
                sdb=SessionLocal()
                try:
                    svc=sdb.get(Service, s.id)
                    if svc: run_check(sdb, svc)
                finally: sdb.close()
            except Exception as e:
                log.exception("check failed for %s: %s", s.id, e)
            finally:
                with _lock: _locks.discard(str(s.id))
    except Exception as e:
        log.exception("scheduler tick failed: %s", e)
    finally: db.close()
def start_scheduler():
    global scheduler
    if scheduler: return scheduler
    scheduler=BackgroundScheduler()
    scheduler.add_job(check_due_services, "interval", seconds=15, id="check_due", replace_existing=True)
    scheduler.start(); log.info("Scheduler started")
    return scheduler
def stop_scheduler():
    global scheduler
    if scheduler: scheduler.shutdown(wait=False); scheduler=None
