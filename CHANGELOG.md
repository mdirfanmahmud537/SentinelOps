# Changelog

All notable changes to SentinelOps are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [0.1.0] — Unreleased

### Fixed (2026-12-31 audit)

- Alert rules now actually dispatch to email (Resend/SMTP) and Telegram
  notification channels (previously in-app only); delivery is best-effort,
  capped, and recorded in notification history. Email channel status now
  counts Resend as configured.
- Retention enforced: daily prune of health checks, metrics and read
  notifications older than each workspace's `retention_days` (default 90),
  plus expired refresh/email tokens.
- `/docs`, `/redoc` and `/openapi.json` are off unless `ENABLE_API_DOCS=true`.
- Backend security headers (nosniff, frame-deny, referrer, permissions,
  HSTS); CORS methods/headers restricted to what the SPA uses.
- Frontend CSP no longer allows localhost connect-src in production;
  `X-Frame-Options: DENY` to match `frame-ancestors 'none'`.
- Test suite refuses to run against a non-test database (it drop_all()s)
  and can run on SQLite for local checks.

### Changed

- Modernization pass across every page (2026-12-25): shared UI kit
  (search inputs with clear/Escape, filter chips, confirm dialogs replacing
  native `confirm()`, progress bars, status dots, page skeletons, shimmer
  loading), dismissible toasts, command palette arrow-key navigation plus
  `/` and `g`-key shortcuts, skip-to-content, per-route page titles,
  Dashboard getting-started checklist + host CPU/memory/disk bars + refresh,
  service status filter/sort, incident search + severity filter, alert-rule
  search + enable switch, search on servers/agents/insights/team/audit/
  recovery, structured analytics cards instead of raw JSON, API Reference
  now links the real backend docs (was localhost), health auto-refresh,
  register password hint, landing "How it works". Fixed checkbox full-width
  CSS bug. No fake data; design language unchanged.

### Added

- Public landing page at `/` (feature grid, CTAs, honest free-tier note);
  signed-in users go straight to the Command Center. Page metadata
  (description, Open Graph, theme-color, SVG favicon). Auth polish:
  autocomplete, show-password, submitting states with cold-start hint,
  Invite effect fix, Forgot-password error handling. Sidebar GitHub link
  now points to this repo. Dashboard chart Y axis labelled `ms` with an
  updated-at time. Styled 404. Audit + spec in `UPDATE_PROMPT.md`.
- Public deploy (2026-12-25): frontend on Cloudflare Pages
  (https://sentinelops-e4b.pages.dev), backend on Render free tier,
  PostgreSQL on Neon — $0. See `DEPLOY_PLAN.md`.

- Command Center empty-state CTAs ("Add website" / "Install agent"),
  "Services down" shown red only when count > 0, workspace selector no
  longer truncates the workspace name.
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

## 2026-12-25 — Security & dependency finish round (local, not yet pushed)
- Backend: pip-audit 65 vulns/7 pkgs → 1 (Pillow, no fix upstream). FastAPI 0.115.6→0.168.4, PyJWT, python-multipart, cryptography, fpdf2, pytest upgraded. Tests 19/19.
- Security fixes: owner demote/remove protection, mass-assignment whitelists, cross-workspace status-page/maintenance scoping, service PATCH write-method checks, invite tokens hashed + email match, login timing, forgot-password rate limit, refresh-token revocation on password change, SSRF metadata IPv6 + Authorization strip on cross-host redirect, SMTP no plaintext fallback, CSV formula-injection sanitisation, fail-closed SECRET_KEY.
- Frontend: all deps to latest patched in-major (vite 7.3.8, react-router-dom 6.30.6, vitest 3.2.7); npm audit endpoint blocked in this environment — run on PC for count. Code-splitting: initial JS 695→238 kB (gzip 199→78). Vitest 13/13, build pass.
- Added DEPLOY_PLAN.md (free tier: Cloudflare Pages + Render + Neon, $0).

## Bug-fix round — 2026-12-26
- Agent ingest 429 retry storm fixed: backend sends `Retry-After`, agent honours it with a 6s floor, installer waits 6s after the test heartbeat.
- Frontend GET requests retry once after 3s on network error / 502-504 (Render free-tier cold start); mutations are never auto-retried.
- Rate-limit store prunes stale keys (unbounded growth fix).
