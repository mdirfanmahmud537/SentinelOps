# SentinelOps

> **Full-stack infrastructure monitoring — websites, APIs, servers, and incidents in one command center.**

SentinelOps watches your services and servers, tells you the moment
something breaks, and helps you fix it — with real data, honest empty
states, and no invented numbers.

![Status: live demo](https://img.shields.io/badge/status-live%20demo-brightgreen)

**Live demo:** https://sentinelops-e4b.pages.dev — create a free account and add a website to see checks, incidents and alerts working. Hosted on free tiers (Cloudflare Pages + Render + Neon): the backend sleeps after ~15 minutes idle, so the first sign-in can take about a minute while it wakes, and scheduled checks pause while it sleeps. It is a portfolio demo, not a 24/7 production monitor.
![License: MIT](https://img.shields.io/badge/license-MIT-green)

## The problem

Small teams run services across websites, APIs, and servers, but outages
are usually discovered by users first: uptime is checked by hand, server
health lives in a terminal nobody watches, and when something goes down
there is no single place showing *what* broke, *who* is on it, or *what
happened last time*.

## The solution

SentinelOps is one workspace where you:

1. **Add a service** — a website, API, TCP port, or DNS record — and it is
   checked on a schedule you choose.
2. **Install the agent** on any server and see live CPU, memory, disk, and
   network metrics.
3. **Get an incident** the moment a check fails (deduplicated, with severity),
   acknowledge it, investigate it, and resolve it with notes.
4. **Get AI-assisted analysis** that separates *observed facts* from
   *inferred causes*, and only claims a diagnosis when the data supports it.
5. **Publish a public status page** that shows only what outsiders need —
   never hostnames, IPs, or internal details.

## Features

- **Monitoring** — HTTP/HTTPS websites and APIs (with expected status, JSON
  checks, SSL-expiry tracking), TCP ports, DNS records; SSRF-safe checks
  (public IPs only, redirect re-validation, 5 MB response cap).
- **Servers & agent** — lightweight Python agent (`agent/`) reporting CPU,
  memory, disk, network, uptime, load average, and CPU temperature;
  exponential-backoff reconnection, capped at 5 minutes.
- **Live dashboard** — services, hosts, incidents, and alerts, pushed over
  WebSocket; honest zeros/empty states when there is no data yet.
- **Incidents** — auto-created on failure, auto-resolved on recovery,
  with timeline, comments, assignment, and severity.
- **Alerts & notifications** — threshold rules (response time, downtime,
  SSL expiry) with cooldowns; delivered in-app and, best-effort, to the
  workspace's email (Resend or SMTP) and Telegram channels.
- **AI insights** — statistical anomaly detection always available;
  Isolation Forest only with ≥ 50 samples (otherwise `data_sufficient=false`).
- **Analytics & reports** — MTTD/MTTR, uptime, error rate; CSV and PDF export.
- **Status pages** — public, per-workspace, with maintenance windows.
- **Team & audit** — workspace roles (owner / admin / engineer / viewer),
  invites, member management, and an audit log of every write.
- **Recovery actions** — an allowlisted set only (`recheck-service`,
  `restart-agent-collection`). No arbitrary shell commands. Ever.
- **i18n** — English + Bengali UI, switchable in Settings.
- **Demo service** — `demo/` is a tiny app with `/ok`, `/slow`, `/error`,
  `/flaky`, and a toggleable `/down`, so the team can trigger controlled
  incidents without touching external systems.

## Screenshots

> Captured 2026-12-05 from the first full local run (backend :8000, demo service
> :8001, frontend :5173) with real monitoring data — none are fabricated.

![Command Center dashboard](screenshots/dashboard-command-center.png)
![Incident detail — timeline & comments](screenshots/incident-detail.png)

| Screenshot | File |
| --- | --- |
| Dashboard (Command Center) | `screenshots/dashboard-command-center.png` |
| Incident detail — timeline & comments | `screenshots/incident-detail.png` |
| Service detail — uptime & response time | _to be added_ |
| Servers — live host metrics | _to be added_ |
| Public status page | _to be added_ |

## Tech stack

| Layer | Technology |
| --- | --- |
| Backend | Python 3.12, FastAPI, SQLAlchemy, Alembic, PostgreSQL 16 |
| Frontend | React + TypeScript (Vite), Tailwind CSS v3, TanStack Query v5, Recharts, react-router-dom v6 |
| Agent | Python 3.12, psutil, httpx |
| Demo service | FastAPI + uvicorn |
| Infra | Docker Compose (postgres:16, backend, frontend/nginx, agent), GitHub Actions CI |
| Tests | pytest (backend/agent/demo), Vitest + Playwright (frontend) |

## Architecture

```mermaid
flowchart LR
    subgraph Users
        U[Browser / SPA]
        OP[Operator]
    end
    subgraph SentinelOps
        FE[Frontend\nReact + nginx]
        BE[Backend\nFastAPI]
        SCH[Scheduler\ncheck runner]
        WS[WebSocket\nlive events]
        DB[(PostgreSQL 16)]
    end
    AG[Agent\npsutil + httpx]
    DEMO[Demo service\ncontrolled failures]
    EXT[Monitored websites / APIs / TCP / DNS]

    U --> FE --> BE --> DB
    BE --> WS --> U
    SCH --> EXT
    SCH --> DB
    AG -- "X-Agent-Key /ingest" --> BE
    BE --> DEMO
    EXT -.-> DEMO
```

See [ARCHITECTURE.md](ARCHITECTURE.md) for components, data flow, and the
security decisions (SSRF, RBAC, recovery allowlist).

## Database overview

PostgreSQL 16, managed with Alembic migrations. Core tables: `users`,
`workspaces`, `workspace_members`, `invites`, `services`, `checks`,
`agents`, `metric_records`, `incidents`, `incident_events`,
`incident_comments`, `alert_rules`, `notifications`,
`notification_channels`, `ai_analysis`, `status_pages`, `maintenance_windows`,
`api_keys`, `agent_keys`, `audit_logs`, `refresh_tokens`,
`password_reset_tokens`, `recovery_executions`, `settings`.
Every write creates an `audit_logs` row. See `backend/` migrations for the
authoritative schema.

## Quick start

### Prerequisites

- Python 3.12+, Node 24+, PostgreSQL 16 (local install or Docker)
- Windows: PowerShell 7+ recommended · Linux: bash

### Option A — Docker (Windows / any Docker host)

```powershell
Copy-Item .env.example .env   # fill in SECRET_KEY, ENCRYPTION_KEY, POSTGRES_PASSWORD, AGENT_API_KEY
docker compose up --build -d
# Frontend: http://localhost:8080 · Backend: http://localhost:8000/health
docker compose logs -f backend
docker compose down            # data persists in the postgres_data volume
```

> Docker is **not** installed on the Linux build VM used to author this
> repo, so the images have not been built there. The compose file parses
> and the Dockerfiles are syntactically sane; build them on a Docker host.

### Option B — Local dev (Linux)

```bash
cp .env.example .env            # fill in secrets
./scripts/start-dev.sh          # postgres check + backend + frontend (+ agent with --agent)
```

### Option C — Local dev (Windows PowerShell)

```powershell
Copy-Item .env.example .env     # fill in secrets
.\scripts\start-dev.ps1         # same as above; -Agent to also start the agent
```

Manual steps are in [ARCHITECTURE.md](ARCHITECTURE.md) and the per-component
READMEs (`backend/`, `frontend/`, `agent/`, `demo/`).

## Agent setup

```bash
cd agent
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp agent.env.example .env      # paste AGENT_API_KEY from the dashboard (Agents page)
python main.py --once          # single test heartbeat
python main.py                 # run continuously
```

Full instructions (Windows service / systemd, config file, what is sent):
see [agent/README.md](agent/README.md).

## Demo service (controlled incidents)

```bash
cd demo
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --host 127.0.0.1 --port 8001   # bind 127.0.0.1 ONLY
curl -X POST http://127.0.0.1:8001/admin/toggle-down -H 'Content-Type: application/json' -d '{"down": true}'
```

See [demo/README.md](demo/README.md).

## API docs

The locked contract is [docs/API_CONTRACT.md](docs/API_CONTRACT.md) — auth,
workspaces, services, agents/ingest, dashboard, incidents, alerts, AI,
analytics, status pages, team/audit, settings, API keys, and the
recovery-action allowlist. Base URL `http://localhost:8000`, prefix
`/api/v1`. Live OpenAPI docs are off by default (a public deploy should
not expose `/docs`); enable locally with `ENABLE_API_DOCS=true`, then
`http://localhost:8000/docs`.

## Testing

```bash
# Backend (from repo root, once scaffolded)
python -m pytest backend/tests/ -q
# Agent — 17 tests (collectors, ingest payload vs contract, retry/backoff)
pip install -r agent/requirements-dev.txt && python -m pytest agent/tests/ -q
# Demo service — 7 tests, real HTTP against a local uvicorn instance
pip install -r demo/requirements-dev.txt && python -m pytest demo/tests/ -q
# Frontend
npm ci --prefix frontend && npm run test --prefix frontend
```

CI (`.github/workflows/ci.yml`) runs ruff + pytest and eslint + vitest +
build on every push/PR to `main`; `.github/workflows/security.yml` runs
`pip-audit` and `npm audit` weekly (non-blocking, reported).

## Security

See [SECURITY.md](SECURITY.md): SSRF validation, RBAC enforcement in the
backend (not just the UI), encrypted secrets at rest, audit logging, the
recovery-action allowlist, and how to report a vulnerability.

## Roadmap

- v0.1.0 — MVP: auth/RBAC, website & API monitoring, agent metrics, live
  dashboard, incidents, alert rules, status pages, reports, recovery actions.
- Later — TCP/DNS checks hardening, more notification channels, multi-region
  checks, SLOs, mobile-friendly polish, performance pass (see
  [DEVELOPMENT_STATUS.md](DEVELOPMENT_STATUS.md)).

## Known limitations

- Email signup/password-reset needs Resend or SMTP configured; without
  either, tokens are only logged in local dev and never sent in production.
  Google-style OAuth is not part of v0.1.0.
- Access/refresh tokens are stored in browser `localStorage` (XSS would
  expose them; the CSP is strict, but httpOnly cookies are the planned fix).
- SSRF checks validate DNS answers before connecting, but a DNS-rebinding
  TOCTOU window remains between validation and connect.
- Data retention: health checks, metrics and read notifications older than
  each workspace's `retention_days` (default 90) are pruned daily; audit
  logs and incidents are kept.
- The agent running inside Docker reports the *container's* metrics, not
  the host's — run it on the host for real host metrics.
- AI diagnosis requires enough samples; with < 50 samples for a series,
  Isolation Forest reports `data_sufficient=false` instead of guessing.
- Public email signup, the APK-style mobile wrapper, and multi-region
  checks are out of scope for v0.1.0.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) — fork, branch, follow the contract,
add tests, and keep `DEVELOPMENT_STATUS.md` factual (the coordinator owns it).

## License

MIT — see [LICENSE](LICENSE). Copyright © 2026 Md Irfan Mahmud.
