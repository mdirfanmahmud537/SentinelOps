import hashlib
import ipaddress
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

def client_ip(request) -> str:
    """Real client IP without trusting spoofable X-Forwarded-For blindly.
    XFF is honoured only when the direct peer is a configured trusted proxy
    (TRUSTED_PROXY_CIDRS) or, by default, a private/loopback address (the
    platform proxy on Render/containers). A public direct peer's XFF is
    ignored. Walks the chain right-to-left past trusted hops."""
    peer = request.client.host if request is not None and getattr(request, "client", None) else ""
    if not peer:
        return "unknown"
    try:
        peer_ip = ipaddress.ip_address(peer)
    except ValueError:
        return peer
    from app.core.config import settings
    nets = []
    for part in (settings.TRUSTED_PROXY_CIDRS or "").split(","):
        part = part.strip()
        if part:
            try: nets.append(ipaddress.ip_network(part, strict=False))
            except ValueError: pass
    def trusted(ip):
        if nets: return any(ip in n for n in nets)
        # RFC1918/loopback/link-local only (is_private also covers doc ranges)
        return ip.is_loopback or ip.is_link_local or any(ip in ipaddress.ip_network(c) for c in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16','fc00::/7'))
    if not trusted(peer_ip):
        return peer
    xff = request.headers.get("x-forwarded-for", "") if getattr(request, "headers", None) else ""
    chain = []
    for part in xff.split(","):
        part = part.strip()
        try: chain.append(ipaddress.ip_address(part))
        except ValueError: return peer  # malformed chain: fall back to peer
    for ip in reversed(chain):
        if not trusted(ip):
            return str(ip)
    return str(chain[0]) if chain else peer
