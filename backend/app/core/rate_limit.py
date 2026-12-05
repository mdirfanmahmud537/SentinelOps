import time
from collections import defaultdict

from fastapi import HTTPException

_hits = defaultdict(list)
def check_rate(key, limit, window_seconds):
    now = time.time()
    lst = [t for t in _hits[key] if now - t < window_seconds]
    if len(lst) >= limit: raise HTTPException(429, "Too many requests")
    lst.append(now); _hits[key] = lst
def check_agent_rate(key):
    now = time.time()
    last = _hits.get(f"agent:{key}", [0])[-1] if _hits.get(f"agent:{key}") else 0
    if now - last < 5: raise HTTPException(429, "Rate limit: 1 request per 5 seconds")
    _hits[f"agent:{key}"] = [now]
