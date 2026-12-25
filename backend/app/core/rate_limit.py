import hashlib
import math
import threading
import time
from collections import OrderedDict

from fastapi import HTTPException

# In-memory, per-process limiter. NOTE: limits are per worker/instance; behind
# a proxy request.client.host is the proxy unless uvicorn --proxy-headers is
# set with a trusted forwarded-allow-ips, so auth limits can become global.
_hits: "OrderedDict[str, list[float]]" = OrderedDict()
_lock = threading.Lock()
_MAX_KEYS = 20000
_last_prune = 0.0


def _prune(now: float) -> None:
    # Amortised: full scan at most once a minute (was O(keys) on every call,
    # and iterating while another thread inserted could raise RuntimeError).
    global _last_prune
    if now - _last_prune < 60 and len(_hits) <= _MAX_KEYS:
        return
    _last_prune = now
    for key in [k for k, v in _hits.items() if not v or now - v[-1] > 3600]:
        del _hits[key]
    # Hard cap: evict least-recently-used keys so a flood of distinct keys
    # (e.g. bogus agent keys) cannot grow memory without bound.
    while len(_hits) > _MAX_KEYS:
        _hits.popitem(last=False)


def check_rate(key, limit, window_seconds):
    now = time.time()
    with _lock:
        _prune(now)
        lst = [t for t in _hits.get(key, []) if now - t < window_seconds]
        if len(lst) >= limit:
            retry = max(1, math.ceil(window_seconds - (now - lst[0])))
            raise HTTPException(429, "Too many requests", headers={"Retry-After": str(retry)})
        lst.append(now)
        _hits[key] = lst
        _hits.move_to_end(key)


def check_agent_rate(key):
    # Never store the raw agent key as a dict key (secret sitting in memory,
    # visible in heap dumps / debug output); hash it first.
    hashed = hashlib.sha256(str(key).encode()).hexdigest()
    now = time.time()
    with _lock:
        _prune(now)
        last_list = _hits.get(f"agent:{hashed}") or []
        last = last_list[-1] if last_list else 0
        if now - last < 5:
            retry = max(1, math.ceil(5 - (now - last)))
            raise HTTPException(
                429,
                "Rate limit: 1 request per 5 seconds",
                headers={"Retry-After": str(retry)},
            )
        _hits[f"agent:{hashed}"] = [now]
        _hits.move_to_end(f"agent:{hashed}")
