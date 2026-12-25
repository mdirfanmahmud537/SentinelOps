import csv
import io
import uuid
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from fpdf import FPDF

from app.core.deps import member_ctx
from app.models import HealthCheck, Incident, Service

router=APIRouter(prefix="/workspaces/{wid}", tags=["analytics"])
def _csv_safe(v):
    s=str(v)
    return "'"+s if s[:1] in ("=","+","-","@","\t","\r") else s
def _parse(s):
    if not s: return None
    try: dt=datetime.fromisoformat(s)
    except (ValueError, TypeError): return None
    # Naive inputs were compared against timestamptz in the DB session
    # timezone; treat them as UTC explicitly.
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt
def _range(from_, to):
    f=_parse(from_) or datetime.now(UTC)-timedelta(days=30)
    t=_parse(to) or datetime.now(UTC)
    if t<f: f,t=t,f
    if (t-f).days>366: f=t-timedelta(days=366)  # bound export/overview scans
    return f,t
@router.get("/analytics/overview")
def overview(wid: uuid.UUID, from_: str=Query(None, alias="from"), to: str=Query(None), ctx=Depends(member_ctx)):
    _user,_m,db=ctx; f,t=_range(from_, to)
    incs=db.query(Incident).filter(Incident.workspace_id==wid, Incident.detected_at>=f, Incident.detected_at<=t).all()
    by_sev={}
    for i in incs: by_sev[i.severity]=by_sev.get(i.severity,0)+1
    mttd=None; mttr=None
    resolved=[i for i in incs if i.resolved_at and i.detected_at]
    if resolved: mttr=sum((i.resolved_at-i.detected_at).total_seconds() for i in resolved)/len(resolved)
    # MTTD: time from first failing check to detection approximated as 0 when auto-created; use duration to ack if present
    acked=[i for i in incs if i.acknowledged_at and i.detected_at]
    if acked: mttd=sum((i.acknowledged_at-i.detected_at).total_seconds() for i in acked)/len(acked)
    checks=db.query(HealthCheck).filter(HealthCheck.workspace_id==wid, HealthCheck.checked_at>=f, HealthCheck.checked_at<=t).all()
    uptime=(sum(1 for c in checks if c.status=="up")/len(checks)*100) if checks else None
    vals=[c.response_time_ms for c in checks if c.response_time_ms is not None]
    avg=sum(vals)/len(vals) if vals else None
    err=(sum(1 for c in checks if c.status!="up")/len(checks)*100) if checks else None
    return {"mttd_seconds":mttd,"mttr_seconds":mttr,"incidents_total":len(incs),"incidents_by_severity":by_sev,"uptime_pct":uptime,"avg_response_ms":avg,"error_rate_pct":err}
@router.get("/analytics/uptime")
def uptime_analytics(wid: uuid.UUID, from_: str=Query(None, alias="from"), to: str=Query(None), ctx=Depends(member_ctx)):
    _user,_m,db=ctx; f,t=_range(from_, to)
    out=[]
    for s in db.query(Service).filter_by(workspace_id=wid).all():
        checks=db.query(HealthCheck).filter(HealthCheck.service_id==s.id, HealthCheck.checked_at>=f, HealthCheck.checked_at<=t).all()
        by={}
        for c in checks:
            d=c.checked_at.date().isoformat(); by.setdefault(d,[0,0]); by[d][0]+=1; by[d][1]+= (1 if c.status!="up" else 0)
        days=[{"date":d,"uptime_pct":((tot-fail)/tot*100 if tot else None),"checks":tot,"failed":fail} for d,(tot,fail) in sorted(by.items())]
        out.append({"service_id":str(s.id),"service_name":s.name,"days":days})
    return out
@router.get("/reports/export.csv")
def export_csv(wid: uuid.UUID, type: str=Query("uptime"), from_: str=Query(None, alias="from"), to: str=Query(None), ctx=Depends(member_ctx)):
    _user,_m,db=ctx; f,t=_range(from_, to)
    buf=io.StringIO(); w=csv.writer(buf)
    if type=="incidents":
        w.writerow(["id","title","severity","status","detected_at","resolved_at"])
        for i in db.query(Incident).filter(Incident.workspace_id==wid, Incident.detected_at>=f, Incident.detected_at<=t).all():
            w.writerow([i.id,_csv_safe(i.title),i.severity,i.status,i.detected_at,i.resolved_at])
    elif type=="checks":
        w.writerow(["service_id","status","status_code","response_time_ms","checked_at"])
        for c in db.query(HealthCheck).filter(HealthCheck.workspace_id==wid, HealthCheck.checked_at>=f, HealthCheck.checked_at<=t).all():
            w.writerow([c.service_id,c.status,c.status_code,c.response_time_ms,c.checked_at])
    else:
        w.writerow(["service_id","service_name","date","uptime_pct","checks","failed"])
        for s in db.query(Service).filter_by(workspace_id=wid).all():
            checks=db.query(HealthCheck).filter(HealthCheck.service_id==s.id, HealthCheck.checked_at>=f, HealthCheck.checked_at<=t).all()
            by={}
            for c in checks:
                d=c.checked_at.date().isoformat(); by.setdefault(d,[0,0]); by[d][0]+=1; by[d][1]+= (1 if c.status!="up" else 0)
            for d,(tot,fail) in sorted(by.items()): w.writerow([s.id,_csv_safe(s.name),d,((tot-fail)/tot*100 if tot else ""),tot,fail])
    buf.seek(0)
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv", headers={"Content-Disposition":"attachment; filename=export.csv"})
@router.get("/reports/export.pdf")
def export_pdf(wid: uuid.UUID, type: str=Query("uptime"), from_: str=Query(None, alias="from"), to: str=Query(None), ctx=Depends(member_ctx)):
    _user,_m,db=ctx
    pdf=FPDF(); pdf.add_page(); pdf.set_font("Helvetica","B",16); pdf.cell(0,10,"SentinelOps Report", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica","",11); pdf.cell(0,8,f"Type: {type}  Workspace: {wid}", new_x="LMARGIN", new_y="NEXT")
    incs=db.query(Incident).filter_by(workspace_id=wid).count()
    svcs=db.query(Service).filter_by(workspace_id=wid).count()
    pdf.cell(0,8,f"Services: {svcs}  Incidents: {incs}", new_x="LMARGIN", new_y="NEXT")
    for i in db.query(Incident).filter_by(workspace_id=wid).order_by(Incident.detected_at.desc()).limit(20).all():
        # Core PDF fonts are latin-1: a Bengali/emoji incident title raised
        # UnicodeEncodeError and 500'd the whole export.
        title=f"- {i.title} [{i.severity}/{i.status}]".encode("latin-1","replace").decode("latin-1")
        pdf.set_font("Helvetica","",10); pdf.cell(0,7,title, new_x="LMARGIN", new_y="NEXT")
    data=bytes(pdf.output())
    return StreamingResponse(iter([data]), media_type="application/pdf", headers={"Content-Disposition":"attachment; filename=report.pdf"})
