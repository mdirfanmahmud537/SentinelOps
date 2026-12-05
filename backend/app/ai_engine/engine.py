import logging
import statistics

log = logging.getLogger(__name__)


def analyze_series(values, label="response_time"):
    """values: list of floats. Returns dict for AIAnalysis."""
    n=len(values)
    if n<3:
        return {"title":f"Insufficient data for {label} analysis","summary":"Not enough samples to detect anomalies.","observed":{"samples":n,"metric":label},"inferred_causes":[],"suggested_actions":["Collect more monitoring data."],"confidence":0.0,"data_sufficient":False,"model":"statistical","anomalies":[]}
    mean=statistics.mean(values); stdev=statistics.pstdev(values) if n>1 else 0
    anomalies=[]
    for i,v in enumerate(values):
        z=(v-mean)/stdev if stdev>0 else 0
        if abs(z)>3: anomalies.append({"index":i,"value":v,"z_score":round(z,2)})
    model="statistical"; data_sufficient=True
    # Isolation Forest when >=50
    if n>=50:
        try:
            import numpy as np
            from sklearn.ensemble import IsolationForest
            X=np.array(values).reshape(-1,1)
            clf=IsolationForest(contamination=0.05, random_state=42).fit(X)
            preds=clf.predict(X)
            if anomalies or (preds==-1).any(): model="isolation_forest"
        except Exception as e:  # noqa: BLE001 - Isolation Forest is best-effort; z-score results stand on failure
            log.debug("isolation forest skipped: %s", e)
    else:
        data_sufficient=False
    if anomalies:
        title=f"Anomaly detected in {label} ({len(anomalies)} outlier(s))"
        summary=f"{len(anomalies)} of {n} samples deviate significantly (z-score > 3). Mean {mean:.1f}, stdev {stdev:.1f}."
        causes=["Sudden latency spike or resource contention","Upstream dependency slowdown"]
        actions=["Check service logs around the anomalous timestamps","Review recent deployments or config changes","Verify upstream dependencies"]
        conf=0.8
    else:
        title=f"No anomalies in {label}"
        summary=f"{n} samples analysed; no values beyond z-score 3. Mean {mean:.1f}."
        causes=[]; actions=["Continue monitoring"]; conf=0.6
    if n<50:
        summary+=" Warning: fewer than 50 samples — Isolation Forest not available; statistical z-score used."
    return {"title":title,"summary":summary,"observed":{"samples":n,"mean":round(mean,2),"stdev":round(stdev,2),"max":max(values),"min":min(values),"metric":label,"anomalies":anomalies},"inferred_causes":causes,"suggested_actions":actions,"confidence":conf,"data_sufficient":data_sufficient,"model":model,"anomalies":anomalies}
def diagnose_incident(incident, checks):
    vals=[c.response_time_ms for c in checks if c.response_time_ms is not None]
    base=analyze_series(vals, "response_time") if vals else {"title":"No check data","summary":"No response-time samples available.","observed":{"samples":0},"inferred_causes":[],"suggested_actions":["Run a manual check."],"confidence":0.0,"data_sufficient":False,"model":"rule_based","anomalies":[]}
    base["type"]="diagnosis"
    if incident:
        base["observed"]["incident_status"]=incident.status; base["observed"]["severity"]=incident.severity
        if incident.status and "down" in (incident.reason or ""):
            base["inferred_causes"]=["Service unreachable — possible outage, DNS failure, or firewall block"]
            base["suggested_actions"]=["Verify the service URL/host is reachable","Check DNS and firewall rules","Review recent deployments"]
    return base
