# SentinelOps Demo Service

A tiny FastAPI app with controlled failure modes, for triggering incidents
**without touching external systems**. Point a SentinelOps website/API
service check at it and toggle failures on demand.

## Run (local only)

```bash
cd demo
python3 -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn main:app --host 127.0.0.1 --port 8001
```

> **Bind to `127.0.0.1` only.** `POST /admin/toggle-down` has no auth by
> design (it is a local test switch) — never expose this app on `0.0.0.0`
> or publicly. The toggle state is in-memory; restarting resets it to up.

## Endpoints (base `http://127.0.0.1:8001`)

| Endpoint | Behaviour |
| --- | --- |
| `GET /ok` | `200` immediately — healthy baseline |
| `GET /slow` | `200` after ~2 s — latency / degraded checks |
| `GET /error` | `500` always — failing check → incident |
| `GET /flaky?fail=1` | `500`; without `?fail=1` → `200` (deterministic) |
| `GET /down` | `503` while toggled down, else `200` |
| `POST /admin/toggle-down` | `{"down": true/false}` — flip the `/down` outage |
| `GET /health` | `200` `{"status":"ok","service":"sentinelops-demo"}` |

## Example incident drill

```bash
# 1. Add a SentinelOps service check for http://127.0.0.1:8001/down
# 2. Take it down:
curl -X POST http://127.0.0.1:8001/admin/toggle-down \
  -H 'Content-Type: application/json' -d '{"down": true}'
curl -i http://127.0.0.1:8001/down        # -> 503
# 3. Watch the incident appear on the dashboard, acknowledge it, then:
curl -X POST http://127.0.0.1:8001/admin/toggle-down \
  -H 'Content-Type: application/json' -d '{"down": false}'
curl -i http://127.0.0.1:8001/down        # -> 200 (auto-resolves)
```

## Tests

Tests start a **real uvicorn instance** on a local port and make real
HTTP calls (no mocks of the app itself):

```bash
pip install -r requirements-dev.txt
python -m pytest tests/ -v
```
