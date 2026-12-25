import math
import time
from collections import defaultdict

from fastapi import HTTPException

_hits = defaultdict(list)


def _prune(now: float) -> None:
    # Drop stale keys so the in-memory store cannot grow unbounded.
    for key in [k for k, v in _hits.items() if not v or now - v[-1] > 3600]:
        del _hits[key]


def check_rate(key, limit, window_seconds):
    now = time.time()
    _prune(now)
    lst = [t for t in _hits[key] if now - t < window_seconds]
    if len(lst) >= limit:
        retry = max(1, math.ceil(window_seconds - (now - lst[0])))
        raise HTTPException(429, "Too many requests", headers={"Retry-After": str(retry)})
    lst.append(now)
    _hits[key] = lst


def check_agent_rate(key):
    now = time.time()
    _prune(now)
    last_list = _hits.get(f"agent:{key}") or []
    last = last_list[-1] if last_list else 0
    if now - last < 5:
        retry = max(1, math.ceil(5 - (now - last)))
        raise HTTPException(
            429,
            "Rate limit: 1 request per 5 seconds",
            headers={"Retry-After": str(retry)},
        )
    _hits[f"agent:{key}"] = [now]
