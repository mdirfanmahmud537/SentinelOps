# SentinelOps — Architecture

## Components

| Component | Location | Responsibility |
| --- | --- | --- |
| Frontend (SPA) | `frontend/` | React + TypeScript + Tailwind. Pages per `docs/API_CONTRACT.md` (dashboard, services, servers, incidents, alerts, insights, recovery, analytics, team, status, audit, settings, docs). TanStack Query, base `/api/v1`, 401 → refresh once → retry, else `/login`. |
| Backend API | `backend/app/` | FastAPI + SQLAlchemy + Alembic. Auth (JWT 60 min / refresh 7 days, rotation), workspaces, services, checks, agents, incidents, alerts, AI, analytics, status pages, audit, settings, API keys, recovery actions. |
| Scheduler / check runner | `backend/` | Runs service checks on each service's `interval_seconds` (30–3600 s), stores `checks` rows, creates/resolves incidents, evaluates alert rules. |
| Monitoring agent | `agent/` | Python + psutil. Heartbeats metrics to `POST /agents/ingest` (`X-Agent-Key`, no JWT) every 15 s by default, exponential backoff (max 5 min) on failure. See `agent/README.md`. |
| Demo service | `demo/` | Tiny FastAPI app with controlled failure modes for incident drills. Local-only (`127.0.0.1`), toggle has no auth by design. See `demo/README.md`. |
| Database | PostgreSQL 16 | All state. Alembic migrations in `backend/`. Named Docker volume `postgres_data` in compose. |
| Reverse proxy | `frontend/nginx.conf` | Serves the built SPA, `/api/` proxied to the backend, SPA fallback for React Router. |

## Data flow

```
Browser ──► nginx (SPA + /api proxy) ──► FastAPI ──► PostgreSQL
   ▲                                        │  ▲
   └────── WebSocket /api/v1/ws ─────────────┘  │
                                                 │
Agent ── X-Agent-Key ──► POST /agents/ingest ────┘
Scheduler ──► HTTP/TCP/DNS checks ──► checks ──► incidents ──► alerts/notifications
```

1. **Check cycle.** Scheduler picks due services, runs the check (SSRF-validated
   HTTP, TCP connect, or DNS lookup), records response time / status code /
   error, and updates the service's `status` and `uptime_30d`.
2. **Incident cycle.** A failed check creates an incident (severity by cause:
   down = critical, degraded = high, SSL < 14 days = medium) **only if** no
   open incident exists for the same service + reason. A passing check after
   failure auto-resolves it with a `recovered` event.
3. **Agent cycle.** Agent collects metrics, POSTs ingest, backend validates
   the key (unknown hostname → 401), updates `last_heartbeat_at`, stores one
   `metric_records` row. Rate limit: max 1 ingest / 5 s per key.
4. **Live updates.** Backend pushes `service_status` / `metric` / `incident` /
   `alert` events over WebSocket (JWT in the query param); the client
   reconnects with backoff.
5. **AI cycle.** `POST /services/{id}/analyze` runs statistical z-score
   analysis (always) and Isolation Forest (only with ≥ 50 samples). Observed
   facts and inferred causes are stored in separate fields — never merged.

## Key decisions

- **Locked API contract first.** `docs/API_CONTRACT.md` is the single source
  of truth; backend, frontend, agent, and tests are built against it in
  parallel. No endpoint is added or changed without updating the contract.
- **PostgreSQL, not SQLite.** Concurrent check writes, metric ingestion, and
  audit logging need a real database; SQLite would serialize the scheduler.
- **JWT in memory + refresh in httpOnly cookie (ideal); localStorage for the
  access token is acceptable for the MVP** with a documented note — never
  store passwords client-side.
- **Agent is dumb, backend is smart.** The agent only collects and posts;
  all validation, rate limiting, and storage live in the backend, so a
  compromised agent key can only submit metrics for its own host.
- **Demo service instead of breaking real systems.** All incident drills use
  `demo/` (`/down` toggle, `/flaky`, `/slow`, `/error`); no external service
  is ever used as a test target.
- **Docker for the user's Windows machine; local venvs on the Linux build VM.**
  Docker is not installed on the build VM, so compose/Dockerfiles are authored
  and YAML-validated there, and built on a Docker host.

## SSRF notes

Service checks are the highest-risk surface (a user supplies a URL and the
server fetches it), so the backend must:

- Accept only `http`/`https`; resolve the host and require a **public** IP —
  block loopback, RFC1918, link-local, multicast, reserved, and the cloud
  metadata address `169.254.169.254`.
- Follow at most 3 redirects, re-validating each hop the same way.
- Enforce the service's `timeout_seconds` (max 30 s) and a 5 MB response cap.
- Never follow redirects to non-HTTP(S) schemes; never send the user's
  stored `auth_header` to a redirected host.
- `type=api` write methods (POST/PUT/PATCH) require `allow_write_methods=true`
  **and** admin+ role; DELETE is never an allowed check method.

## RBAC notes

- Roles are workspace-scoped: `owner` > `admin` > `engineer` > `viewer`.
- The backend enforces the minimum role per endpoint (see the contract);
  the UI only hides buttons — it is not a security boundary.
- Viewer is read-only. Engineer adds services/checks/incidents. Admin adds
  members, alert rules, API keys, recovery actions, settings. Owner adds
  workspace deletion, owner transfer, and owner-role changes.
- Every write creates an `audit_logs` row (actor, workspace, action,
  resource, details).

## Security notes (summary — see SECURITY.md)

- Secrets (service `headers`/`auth_header`, Telegram bot token, API keys)
  are encrypted at rest and never returned by the API (API keys are shown
  only once, at creation; agent keys likewise).
- Public status pages never include hostnames, IPs, URLs, or internal details.
- Recovery actions are an **allowlist** (`recheck-service`, `restart-agent-collection`);
  the backend never executes arbitrary shell commands.
- Password reset / forgot-password never reveals whether an account exists.
- Rate limits: agent ingest max 1/5 s per key; auth endpoints rate-limited.

## Environments

| Environment | How to run | Notes |
| --- | --- | --- |
| Local dev (Linux) | `scripts/start-dev.sh` | venvs + `uvicorn` + `npm run dev` + optional agent |
| Local dev (Windows) | `scripts/start-dev.ps1` | PowerShell equivalent |
| Docker (Windows host) | `docker compose up --build -d` | postgres + backend + frontend + agent |
| CI | GitHub Actions | ruff + pytest; eslint + vitest + build; weekly audits |
