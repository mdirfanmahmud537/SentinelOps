import json
import logging
import socket
import ssl
import time
from datetime import UTC, datetime
from urllib.parse import urljoin, urlparse

import httpx
from fastapi import HTTPException

from app.core.broadcast import broadcaster
from app.core.config import settings
from app.incidents.engine import auto_resolve, create_incident_if_needed
from app.models import HealthCheck, MetricRecord
from app.services.common import check_out, service_out
from app.services.ssrf import validate_url

log = logging.getLogger(__name__)


def _now(): return datetime.now(UTC)

def _ssl_days(host, port=443):
    try:
        ctx=ssl.create_default_context()
        with socket.create_connection((host, port), timeout=5) as s, ctx.wrap_socket(s, server_hostname=host) as ss:
            cert=ss.getpeercert()
            exp=datetime.strptime(cert["notAfter"], "%b %d %H:%M:%S %Y %Z").replace(tzinfo=UTC)
            return max(0, (exp-_now()).days)
    except (OSError, ValueError): return None

def _http_check(service):
    url=service.url; timeout=min(service.timeout_seconds or 10, 30)
    headers={}
    # headers are encrypted; decrypt lazily in caller? service object has headers_enc
    from app.core.encryption import decrypt_dict, decrypt_str
    if service.headers_enc: headers.update(decrypt_dict(service.headers_enc))
    if service.auth_header_enc:
        v=decrypt_str(service.auth_header_enc)
        if v: headers["Authorization"]=v
    method=(service.method or "GET").upper()
    start=time.time(); dns_ms=None
    try:
        host=urlparse(url).hostname
        t0=time.time()
        try: socket.getaddrinfo(host, None)
        except OSError: pass
        dns_ms=(time.time()-t0)*1000
    except (OSError, ValueError): pass
    current=url; status_code=None; body=b""; err=None
    for hop in range(4):
        try:
            with httpx.Client(timeout=timeout, follow_redirects=False, trust_env=False) as c:
                r=c.request(method, current, headers=headers)
            status_code=r.status_code; body=r.content[:settings.MAX_RESPONSE_BYTES]
            if r.status_code in (301,302,303,307,308) and r.headers.get("location"):
                loc=urljoin(current, r.headers["location"])
                # re-validate redirect target (SSRF) with the service's own flag
                try: validate_url(loc, bool(getattr(service, "allow_private", False)))
                except HTTPException as e: err=f"Redirect to blocked URL: {e}"; status_code=None; break
                if urlparse(loc).hostname != urlparse(current).hostname:
                    headers={k:v for k,v in headers.items() if k.lower()!="authorization"}
                current=loc; continue
            break
        except httpx.HTTPError as e:
            err=str(e); break
    elapsed=(time.time()-start)*1000
    ssl_days=None
    if service.check_ssl and urlparse(url).hostname:
        ssl_days=_ssl_days(urlparse(url).hostname)
    if err:
        return {"status":"down","status_code":status_code,"response_time_ms":elapsed,"error":err,"dns_ms":dns_ms,"ssl_days_left":ssl_days}
    ok = (status_code==service.expected_status)
    if ok: status="up"
    elif status_code is not None and status_code>=500: status="down"  # 5xx = server failure, not just degraded
    else: status="degraded"
    if service.type=="api" and service.expected_json_path and ok:
        try:
            data=json.loads(body.decode(errors="ignore"))
            # simple dot path
            cur=data
            for part in service.expected_json_path.split("."):
                if isinstance(cur, dict): cur=cur.get(part)
                else: cur=None; break
            if service.expected_json_value is not None and str(cur)!=service.expected_json_value:
                status="degraded"; err=f"JSON path {service.expected_json_path}={cur!r} != expected {service.expected_json_value}"
        except (ValueError, TypeError) as e:
            status="degraded"; err=f"JSON validation failed: {e}"
    if ssl_days is not None and ssl_days<14 and status=="up":
        status="degraded"; err=f"SSL expires in {ssl_days} days"
    return {"status":status,"status_code":status_code,"response_time_ms":elapsed,"error":err,"dns_ms":dns_ms,"ssl_days_left":ssl_days}

def _tcp_check(service):
    start=time.time()
    try:
        with socket.create_connection((service.host, service.port or 80), timeout=min(service.timeout_seconds or 10,30)):
            return {"status":"up","status_code":None,"response_time_ms":(time.time()-start)*1000,"error":None,"dns_ms":None,"ssl_days_left":None}
    except OSError as e:
        return {"status":"down","status_code":None,"response_time_ms":(time.time()-start)*1000,"error":str(e),"dns_ms":None,"ssl_days_left":None}

def _dns_check(service):
    start=time.time()
    try:
        t0=time.time(); socket.getaddrinfo(service.host, None); dns=(time.time()-t0)*1000
        return {"status":"up","status_code":None,"response_time_ms":(time.time()-start)*1000,"error":None,"dns_ms":dns,"ssl_days_left":None}
    except OSError as e:
        return {"status":"down","status_code":None,"response_time_ms":(time.time()-start)*1000,"error":str(e),"dns_ms":None,"ssl_days_left":None}

def run_check(db, service):
    if service.type=="tcp": res=_tcp_check(service)
    elif service.type=="dns": res=_dns_check(service)
    else: res=_http_check(service)
    chk=HealthCheck(service_id=service.id, workspace_id=service.workspace_id, status=res["status"], status_code=res.get("status_code"), response_time_ms=res.get("response_time_ms"), error=res.get("error"), dns_ms=res.get("dns_ms"), ssl_days_left=res.get("ssl_days_left"))
    db.add(chk)
    if res.get("response_time_ms") is not None:
        db.add(MetricRecord(workspace_id=service.workspace_id, service_id=service.id, metric="response_time", value=float(res["response_time_ms"])))
    service.status=res["status"]; service.last_checked_at=_now()
    # update aggregates (30d approx from recent checks)
    db.flush()
    if res["status"]=="up":
        auto_resolve(db, service)
    else:
        reason="down" if res["status"]=="down" else "degraded"
        if res.get("ssl_days_left") is not None and res["ssl_days_left"]<14: reason="ssl_expiry"
        create_incident_if_needed(db, service, reason, res["status"], res.get("error"))
    # alert rules evaluation (simple threshold on response_time / downtime)
    try:
        from app.notifications.evaluator import evaluate_alerts
        evaluate_alerts(db, service, res)
    except Exception as e:  # noqa: BLE001 - alert evaluation must never break a health check
        log.warning("alert evaluation failed: %s", e)
    db.commit(); db.refresh(chk); db.refresh(service)
    broadcaster.publish(service.workspace_id, "service_status", service_out(service))
    broadcaster.publish(service.workspace_id, "metric", {"service_id":str(service.id), "check":check_out(chk)})
    return chk
