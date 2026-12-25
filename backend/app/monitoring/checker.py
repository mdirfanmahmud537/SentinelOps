import json
import logging
import socket
import ssl
import time
from datetime import UTC, datetime, timedelta
from urllib.parse import urljoin, urlparse

import httpx
from fastapi import HTTPException
from sqlalchemy import case, func

from app.core.broadcast import broadcaster
from app.core.config import settings
from app.incidents.engine import auto_resolve, create_incident_if_needed
from app.models import HealthCheck, MetricRecord
from app.services.common import check_out, service_out
from app.services.ssrf import validate_host, validate_url

log = logging.getLogger(__name__)


def _now(): return datetime.now(UTC)

def _ssl_days(host, port=443, allow_private=False):
    try:
        # Re-validate: DNS may have rebound since the service was created.
        validate_host(host, allow_private)
        ctx = ssl.create_default_context()
        with socket.create_connection((host, port), timeout=5) as s, ctx.wrap_socket(s, server_hostname=host) as ss:
            cert = ss.getpeercert()
            exp = datetime.strptime(cert["notAfter"], "%b %d %H:%M:%S %Y %Z").replace(tzinfo=UTC)
            return max(0, (exp - _now()).days)
    except Exception:  # noqa: BLE001 - SSL probe is best-effort (OSError, SSLError, KeyError, HTTPException...)
        return None

def _http_check(service):
    url = service.url
    allow_private = bool(getattr(service, "allow_private", False))
    # Re-validate the *initial* target on every check, not just redirects:
    # the stored URL may predate an allow_private downgrade, or DNS may have
    # rebound to a private/metadata address since creation.
    try:
        validate_url(url, allow_private)
    except HTTPException as e:
        return {"status": "down", "status_code": None, "response_time_ms": 0.0,
                "error": f"Blocked URL: {e.detail}", "dns_ms": None, "ssl_days_left": None}
    timeout = min(service.timeout_seconds or 10, 30)
    headers = {}
    from app.core.encryption import decrypt_dict, decrypt_str
    if service.headers_enc: headers.update(decrypt_dict(service.headers_enc))
    if service.auth_header_enc:
        v = decrypt_str(service.auth_header_enc)
        if v: headers["Authorization"] = v
    method = (service.method or "GET").upper()
    start = time.time(); dns_ms = None
    try:
        host = urlparse(url).hostname
        t0 = time.time()
        try: socket.getaddrinfo(host, None)
        except OSError: pass
        dns_ms = (time.time() - t0) * 1000
    except (OSError, ValueError): pass
    current = url; status_code = None; body = b""; err = None
    for hop in range(4):
        # One total budget across all hops (was: full timeout per hop, so a
        # redirect chain could block the scheduler thread for minutes).
        remaining = timeout - (time.time() - start)
        if remaining <= 0:
            err = "Check timed out (total budget exceeded)"; break
        try:
            with httpx.Client(timeout=remaining, follow_redirects=False, trust_env=False) as c:
                with c.stream(method, current, headers=headers) as r:
                    status_code = r.status_code
                    # Stream with a hard cap: r.content read the whole body
                    # into memory first and sliced afterwards, so
                    # MAX_RESPONSE_BYTES did not bound memory at all.
                    chunks = []
                    size = 0
                    for chunk in r.iter_bytes():
                        chunks.append(chunk); size += len(chunk)
                        if size >= settings.MAX_RESPONSE_BYTES: break
                    body = b"".join(chunks)[:settings.MAX_RESPONSE_BYTES]
                    location = r.headers.get("location")
            if status_code in (301, 302, 303, 307, 308) and location:
                loc = urljoin(current, location)
                try: validate_url(loc, allow_private)
                except HTTPException as e: err = f"Redirect to blocked URL: {e.detail}"; status_code = None; break
                if urlparse(loc).hostname != urlparse(current).hostname:
                    # Never forward stored custom headers (API keys etc.) or
                    # Authorization to a different host on redirect.
                    headers = {}
                if status_code == 303 or (status_code in (301, 302) and method == "POST"):
                    method = "GET" if method != "HEAD" else method
                current = loc; continue
            break
        except httpx.HTTPError as e:
            err = str(e); break
    elapsed = (time.time() - start) * 1000
    ssl_days = None
    if service.check_ssl and urlparse(url).hostname:
        ssl_days = _ssl_days(urlparse(url).hostname, urlparse(url).port or 443, allow_private)
    if err:
        return {"status": "down", "status_code": status_code, "response_time_ms": elapsed, "error": err, "dns_ms": dns_ms, "ssl_days_left": ssl_days}
    ok = (status_code == service.expected_status)
    if ok: status = "up"
    elif status_code is not None and status_code >= 500: status = "down"
    else: status = "degraded"
    if service.type == "api" and service.expected_json_path and ok:
        try:
            data = json.loads(body.decode(errors="ignore"))
            cur = data
            for part in service.expected_json_path.split("."):
                if isinstance(cur, dict): cur = cur.get(part)
                else: cur = None; break
            if service.expected_json_value is not None and str(cur) != service.expected_json_value:
                status = "degraded"; err = f"JSON path {service.expected_json_path}={cur!r} != expected {service.expected_json_value}"
        except (ValueError, TypeError) as e:
            status = "degraded"; err = f"JSON validation failed: {e}"
    if ssl_days is not None and ssl_days < 14 and status == "up":
        status = "degraded"; err = f"SSL expires in {ssl_days} days"
    return {"status": status, "status_code": status_code, "response_time_ms": elapsed, "error": err, "dns_ms": dns_ms, "ssl_days_left": ssl_days}

def _tcp_check(service):
    start = time.time()
    try:
        validate_host(service.host, bool(getattr(service, "allow_private", False)))
    except HTTPException as e:
        return {"status": "down", "status_code": None, "response_time_ms": 0.0, "error": f"Blocked host: {e.detail}", "dns_ms": None, "ssl_days_left": None}
    port = service.port or 80
    if not (1 <= port <= 65535):
        return {"status": "down", "status_code": None, "response_time_ms": 0.0, "error": f"Invalid port: {port}", "dns_ms": None, "ssl_days_left": None}
    try:
        with socket.create_connection((service.host, port), timeout=min(service.timeout_seconds or 10, 30)):
            return {"status": "up", "status_code": None, "response_time_ms": (time.time() - start) * 1000, "error": None, "dns_ms": None, "ssl_days_left": None}
    except (OSError, OverflowError) as e:
        return {"status": "down", "status_code": None, "response_time_ms": (time.time() - start) * 1000, "error": str(e), "dns_ms": None, "ssl_days_left": None}

def _dns_check(service):
    start = time.time()
    try:
        validate_host(service.host, bool(getattr(service, "allow_private", False)))
        t0 = time.time(); socket.getaddrinfo(service.host, None); dns = (time.time() - t0) * 1000
        return {"status": "up", "status_code": None, "response_time_ms": (time.time() - start) * 1000, "error": None, "dns_ms": dns, "ssl_days_left": None}
    except HTTPException as e:
        return {"status": "down", "status_code": None, "response_time_ms": 0.0, "error": f"Blocked host: {e.detail}", "dns_ms": None, "ssl_days_left": None}
    except OSError as e:
        return {"status": "down", "status_code": None, "response_time_ms": (time.time() - start) * 1000, "error": str(e), "dns_ms": None, "ssl_days_left": None}

def run_check(db, service):
    if service.type == "tcp": res = _tcp_check(service)
    elif service.type == "dns": res = _dns_check(service)
    else: res = _http_check(service)
    chk = HealthCheck(service_id=service.id, workspace_id=service.workspace_id, status=res["status"], status_code=res.get("status_code"), response_time_ms=res.get("response_time_ms"), error=res.get("error"), dns_ms=res.get("dns_ms"), ssl_days_left=res.get("ssl_days_left"))
    db.add(chk)
    if res.get("response_time_ms") is not None:
        db.add(MetricRecord(workspace_id=service.workspace_id, service_id=service.id, metric="response_time", value=float(res["response_time_ms"])))
    service.status = res["status"]; service.last_checked_at = _now()
    db.flush()
    # Keep the denormalised aggregates service_out exposes actually current
    # (they were never written and always read back as null).
    since = _now() - timedelta(days=30)
    total, up_count, avg_ms = db.query(
        func.count(HealthCheck.id),
        func.sum(case((HealthCheck.status == "up", 1), else_=0)),
        func.avg(HealthCheck.response_time_ms),
    ).filter(HealthCheck.service_id == service.id, HealthCheck.checked_at >= since).one()
    if total:
        service.uptime_30d = (up_count or 0) / total * 100
        service.avg_response_ms = float(avg_ms) if avg_ms is not None else None
    if res["status"] == "up":
        auto_resolve(db, service)
    else:
        reason = "down" if res["status"] == "down" else "degraded"
        if res.get("ssl_days_left") is not None and res["ssl_days_left"] < 14: reason = "ssl_expiry"
        create_incident_if_needed(db, service, reason, res["status"], res.get("error"))
    try:
        from app.notifications.evaluator import evaluate_alerts
        evaluate_alerts(db, service, res)
    except Exception as e:  # noqa: BLE001 - alert evaluation must never break a health check
        log.warning("alert evaluation failed: %s", e)
    db.commit(); db.refresh(chk); db.refresh(service)
    broadcaster.publish(service.workspace_id, "service_status", service_out(service))
    broadcaster.publish(service.workspace_id, "metric", {"service_id": str(service.id), "check": check_out(chk)})
    return chk
