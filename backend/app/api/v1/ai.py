import uuid

from fastapi import APIRouter, Depends, HTTPException, Query

from app.ai_engine.engine import analyze_series
from app.core.deps import member_ctx, paginate, require_role
from app.models import AIAnalysis, HealthCheck, Service
from app.services.common import analysis_out

router=APIRouter(prefix="/workspaces/{wid}", tags=["ai"])
@router.get("/insights")
def list_insights(wid: uuid.UUID, service_id: str=Query(None), type: str=Query(None), page: int=1, page_size: int=20, ctx=Depends(member_ctx)):
    _user,_m,db=ctx; q=db.query(AIAnalysis).filter_by(workspace_id=wid)
    if service_id:
        try: q=q.filter_by(service_id=uuid.UUID(service_id))
        except ValueError: raise HTTPException(400,"Invalid service_id")
    if type: q=q.filter_by(type=type)
    q=q.order_by(AIAnalysis.created_at.desc()); r=paginate(q, page, page_size); r["items"]=[analysis_out(a) for a in r["items"]]; return r
@router.get("/insights/{iid}")
def get_insight(wid: uuid.UUID, iid: uuid.UUID, ctx=Depends(member_ctx)):
    _user,_m,db=ctx; a=db.query(AIAnalysis).filter_by(id=iid, workspace_id=wid).first()
    if not a: raise HTTPException(404,"Analysis not found")
    return analysis_out(a)
@router.post("/services/{sid}/analyze")
def analyze(wid: uuid.UUID, sid: uuid.UUID, ctx=Depends(require_role("engineer"))):
    _user,_m,db=ctx; s=db.query(Service).filter_by(id=sid, workspace_id=wid).first()
    if not s: raise HTTPException(404,"Service not found")
    checks=db.query(HealthCheck).filter_by(service_id=sid).order_by(HealthCheck.checked_at.desc()).limit(200).all()
    vals=[c.response_time_ms for c in reversed(checks) if c.response_time_ms is not None]
    res=analyze_series(vals, "response_time")
    a=AIAnalysis(workspace_id=wid, service_id=sid, type="anomaly", title=res["title"], summary=res["summary"], observed=res["observed"], inferred_causes=res["inferred_causes"], suggested_actions=res["suggested_actions"], confidence=res["confidence"], data_sufficient=res["data_sufficient"], model=res["model"])
    db.add(a); db.commit(); db.refresh(a); return analysis_out(a)
@router.get("/incidents/{iid}/analysis")
def incident_analysis(wid: uuid.UUID, iid: uuid.UUID, ctx=Depends(member_ctx)):
    _user,_m,db=ctx
    a=db.query(AIAnalysis).filter_by(incident_id=uuid.UUID(str(iid)), workspace_id=wid).order_by(AIAnalysis.created_at.desc()).first()
    if not a: raise HTTPException(404,"No analysis for this incident")
    return analysis_out(a)
