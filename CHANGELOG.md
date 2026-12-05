# Changelog

All notable changes to SentinelOps are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [0.1.0] — Unreleased

### Added

- Locked API contract (`docs/API_CONTRACT.md`): auth, workspaces, services,
  agents/ingest, dashboard, incidents, alerts, AI insights, analytics,
  status pages, team/audit, settings, API keys, recovery-action allowlist.
- Monitoring agent (`agent/`): psutil collectors (CPU, memory, disk, network,
  uptime, load average, CPU temperature where supported), `X-Agent-Key`
  ingest heartbeat, exponential backoff capped at 5 minutes, env + JSON-file
  config, Windows + Linux support, 17 pytest tests.
- Controlled demo service (`demo/`): FastAPI app with `/ok`, `/slow`,
  `/error`, deterministic `/flaky`, toggleable `/down`, and `/health`;
  7 pytest tests using real HTTP calls against a local uvicorn instance.
- Docker support: `backend/Dockerfile`, `frontend/Dockerfile` (+ nginx SPA
  config with `/api` proxy), `agent/Dockerfile`, `docker-compose.yml`
  (postgres:16 with named volume + healthcheck, backend, frontend, agent;
  resource limits; no privileged containers). Docker runtime not yet verified
  on the build VM (Docker not installed there).
- CI: `.github/workflows/ci.yml` (ruff + pytest; eslint + vitest + build),
  `.github/workflows/security.yml` (pip-audit, npm audit — non-blocking,
  reported), `.github/dependabot.yml`.
- Documentation: `README.md`, `ARCHITECTURE.md`, `SECURITY.md`,
  `CONTRIBUTING.md`, this changelog, MIT `LICENSE`.
- Dev scripts: `scripts/start-dev.sh`, `scripts/start-dev.ps1`,
  `scripts/seed_demo.sh`, `scripts/seed_demo.ps1`.
- PostgreSQL 16 databases `sentinelops` / `sentinelops_test` (local dev).

### Known limitations

- Backend and frontend scaffolds are being built in parallel; Dockerfiles
  assume the standard scaffold layout (`backend/app/main.py`,
  `frontend/package.json` + `npm run build`).
- Docker images have not been built on the Linux build VM (no Docker there).
- Public email signup needs SMTP; Google-style OAuth is not in v0.1.0.
- The agent inside Docker reports container metrics, not host metrics.
