from app.schemas import iso


def user_out(u): return {"id":str(u.id),"email":u.email,"full_name":u.full_name,"created_at":iso(u.created_at)}
def ws_out(w, role=None):
    d={"id":str(w.id),"name":w.name,"created_at":iso(w.created_at)}
    if role: d["role"]=role
    return d
def service_out(s):
    return {"id":str(s.id),"workspace_id":str(s.workspace_id),"name":s.name,"type":s.type,"url":s.url,"host":s.host,"port":s.port,"method":s.method,"interval_seconds":s.interval_seconds,"timeout_seconds":s.timeout_seconds,"expected_status":s.expected_status,"allow_write_methods":s.allow_write_methods,"expected_json_path":s.expected_json_path,"expected_json_value":s.expected_json_value,"check_ssl":s.check_ssl,"is_public":s.is_public,"allow_private":s.allow_private,"status":s.status,"last_checked_at":iso(s.last_checked_at),"uptime_30d":s.uptime_30d,"avg_response_ms":s.avg_response_ms,"created_at":iso(s.created_at)}
def check_out(c): return {"id":str(c.id),"service_id":str(c.service_id),"status":c.status,"status_code":c.status_code,"response_time_ms":c.response_time_ms,"error":c.error,"dns_ms":c.dns_ms,"ssl_days_left":c.ssl_days_left,"checked_at":iso(c.checked_at)}
def incident_out(i): return {"id":str(i.id),"workspace_id":str(i.workspace_id),"service_id":str(i.service_id) if i.service_id else None,"agent_id":str(i.agent_id) if i.agent_id else None,"title":i.title,"description":i.description,"severity":i.severity,"status":i.status,"detected_at":iso(i.detected_at),"acknowledged_at":iso(i.acknowledged_at),"resolved_at":iso(i.resolved_at),"duration_seconds":i.duration_seconds,"assigned_to":str(i.assigned_to) if i.assigned_to else None,"root_cause":i.root_cause,"resolution_notes":i.resolution_notes,"created_by":i.created_by}
def agent_out(a): return {"id":str(a.id),"workspace_id":str(a.workspace_id),"name":a.name,"hostname":a.hostname,"os_info":a.os_info,"status":a.status,"last_heartbeat_at":iso(a.last_heartbeat_at),"created_at":iso(a.created_at)}
def notif_out(n): return {"id":str(n.id),"title":n.title,"body":n.body,"severity":n.severity,"channel":n.channel,"read":n.read,"created_at":iso(n.created_at),"incident_id":str(n.incident_id) if n.incident_id else None,"service_id":str(n.service_id) if n.service_id else None}
def analysis_out(a): return {"id":str(a.id),"service_id":str(a.service_id) if a.service_id else None,"agent_id":str(a.agent_id) if a.agent_id else None,"incident_id":str(a.incident_id) if a.incident_id else None,"type":a.type,"title":a.title,"summary":a.summary,"observed":a.observed or {},"inferred_causes":a.inferred_causes or [],"suggested_actions":a.suggested_actions or [],"confidence":a.confidence,"data_sufficient":a.data_sufficient,"model":a.model,"created_at":iso(a.created_at)}
def audit_out(a): return {"id":str(a.id),"workspace_id":str(a.workspace_id) if a.workspace_id else None,"actor_id":str(a.actor_id) if a.actor_id else None,"action":a.action,"resource":a.resource,"details":a.details or {},"created_at":iso(a.created_at)}
def rule_out(r): return {"id":str(r.id),"name":r.name,"metric":r.metric,"operator":r.operator,"threshold":r.threshold,"duration_seconds":r.duration_seconds,"severity":r.severity,"service_id":str(r.service_id) if r.service_id else None,"enabled":r.enabled,"cooldown_seconds":r.cooldown_seconds}
