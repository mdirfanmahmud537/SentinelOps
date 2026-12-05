# SentinelOps — DEVELOPMENT_STATUS.md

> Continuously updated. Facts only — no invented numbers. Last updated: 2026-12-05 ~13:15 (+06),
> after coordinator integration + full MVP verification.

## Current phase
- **Phases 1–7 implemented; Phase 9 QA (MVP verification) COMPLETE — MVP VERIFIED.**
  Phases 8 (security/performance review) and 10 (docs/deployment polish) are partially done
  (security controls implemented + tested; docs complete; screenshots real). Remaining polish
  items are listed under "Pending features".

## Environment (this VM)
- PostgreSQL 16.15 on localhost:5432; databases `sentinelops` + `sentinelops_test`;
  role `sentinelops` (password in `.dbpass.local`, 600 perms, gitignored).
  Node v24.22.1, Python 3.12.3. No Docker on this VM — Docker files are authored for the
  user's Windows machine and verified locally without Docker (YAML parses; never run).
- Live right now: backend :8000, demo service :8001, frontend :5173, agent ingesting.
  Test account: `mvp@sentinelops.dev` (dev test password kept out of the repo; workspace "MVP Verifier's Workspace",
  owner). Demo services "Demo OK" + "Demo Down" (+ 2× "Demo Slow UI" created by the UI check).

## Completed features
- [x] Phase 1: repo scaffold, FastAPI + SQLAlchemy + Alembic (2 migrations, 23 tables),
  Vite + React + TS + Tailwind, Docker Compose + Dockerfiles, base UI.
- [x] Phase 2: JWT auth (register/login/refresh/logout/forgot/reset/verify-email/me/
  change-password), RBAC owner/admin/engineer/viewer enforced in backend, workspaces,
  invites, workspace isolation, audit logs on every write.
- [x] Phase 3: website/API/TCP/DNS monitoring with SSRF protection (public-IP only by
  default; explicit admin-only `allow_private` opt-in for controlled local targets,
  metadata IP always blocked; 5 MB cap; 10 s timeout; redirects re-validated),
  APScheduler (15 s tick, per-service lock), psutil agent (heartbeat, backoff to 5 min),
  metric storage, demo service (/ok /slow /error /flaky /down toggle).
- [x] Phase 4: live dashboard (real data only) + WebSocket with reconnect + polling fallback.
- [x] Phase 5: incidents (auto-create, dedup, auto-resolve, full lifecycle, comments,
  assignment), alert rules (thresholds, cooldown, dedup), in-app notifications,
  email channel (not_configured without SMTP), Telegram channel (token env).
- [x] Phase 6: AI engine — z-score anomaly detection; Isolation Forest only with >= 50
  samples (else honest insufficient-data warning); rule-based diagnosis with observed
  facts separate from inferred causes + confidence.
- [x] Phase 7: analytics (MTTD/MTTR/uptime/error rate), CSV + PDF export, public status
  pages (sanitized — verified no hostnames/IPs/URLs leak), maintenance windows, team
  invites, audit logs, recovery actions (allowlist only: recheck-service,
  restart-agent-collection; dry-run + confirm + admin-only; NO shell), settings, API keys.
- [x] i18n: English + Bengali UI strings (58 keys each), switcher in Settings.
- [x] CI: GitHub Actions (backend ruff + pytest, frontend lint + vitest + build, agent +
  demo pytest) + weekly security workflow (pip-audit, npm audit) + Dependabot.
- [x] Docs: README, ARCHITECTURE, SECURITY, CONTRIBUTING, CHANGELOG, MIT LICENSE.
  Real screenshots in `screenshots/` (dashboard + incident detail, captured 2026-12-05).

## MVP acceptance (Section 15) — ALL 12 VERIFIED 2026-12-05
1. Start the application locally — PASS (backend :8000, demo :8001, frontend :5173, agent).
2. Register and log in — PASS (201 register, 200 login, owner workspace auto-created).
3. Create a monitoring workspace — PASS (auto-created on register; invites verified in tests).
4. Add an authorized website — PASS (Demo OK + Demo Down, 201; manual check 200 "up" 135.9 ms).
5. Collect real uptime and response time data — PASS (3 scheduled checks, uptime 100%,
   avg 65.9 ms; metrics endpoint returns real points).
6. Connect the local monitoring agent — PASS (agent --once 200 OK; continuous heartbeat;
   status online, hostname htch-runtime, Linux 7.0.0-44-generic).
7. Display actual CPU, RAM, disk metrics — PASS (cpu 2.5%, memory 97.0%, disk 7.3%,
   net 4129 bps; dashboard hosts cpu_avg/memory_avg/disk_max all real).
8. Trigger a controlled test incident — PASS (demo /down toggled to 503; detected in ~35 s).
9. Display the incident on the dashboard — PASS ("Demo Down is down", critical,
   incidents_active 1, services_down 1; UI shows it on Incidents + Dashboard).
10. Acknowledge and resolve the incident — PASS (ack → investigating → comment → assign →
    resolve → reopen → re-resolve, all 200; timeline 5 events).
11. View historical monitoring data — PASS (metrics + 7-day uptime + analytics
    MTTD 94.1 s / MTTR 121.0 s; CSV export 200 with 2 incident rows).
12. Restart the application without losing stored data — PASS (full stop of backend +
    demo + frontend + agent, restart: services 4, incidents 2, checks 17 — identical).

UI verification (Playwright, real backend, no mocks): login → dashboard → incidents →
incident detail → add service via UI (allow_private checkbox) → servers → insights:
all PASS, 0 console errors, 0 failed requests. WebSocket live after fix (see bugs).

## Known bugs (open, not blocking MVP)
- Frontend bundle is a single 695 kB JS chunk (code-splitting not yet done; build warns).
- Pydantic class-based `config` deprecation warning in backend/core/config.py (works;
  migrate to ConfigDict later). Starlette BlockingPortal deprecation warning (library).
- Demo service `/slow` returns ~2 s responses; the response-time chart spike this creates
  is real data, not a bug.
- No SMTP configured: email notifications report `not_configured`; password-reset and
  email-verification tokens go to the backend log in dev (never in API responses).
- Docker Compose + nginx.conf + PowerShell scripts are authored but NOT executed on this
  VM (no Docker/Windows here); CI workflows have never run on GitHub (no repo/push).

## Fixed bugs (found during coordinator verification)
- SSRF blocked the controlled demo service (127.0.0.1) — added explicit admin-only
  `allow_private` per-service opt-in (migration 7a1c9e2b3f44; metadata IP still blocked;
  engineer cannot set it; 4 new backend tests).
- HTTP 5xx was classified "degraded" (high) — 5xx now means "down" (critical);
  other mismatches stay "degraded". Test comment updated.
- Dashboard `hosts.disk_max` was hardcoded `None` — now computed from real disk metrics.
- Incident timeline rendered raw JSON — now renders `event_type` + `message`.
- WebSocket never connected from the UI (showed "Reconnecting"): `wsUrl()` only
  special-cased hostname `localhost`, but the dev server runs on `127.0.0.1`, so the
  WS URL pointed at the Vite server; fixed host handling + added `ws: true` to the
  Vite `/api` proxy. Verified live after fix.
- Frontend service form had no `allow_private` control — added admin-only checkbox.

## Test results (final re-runs, 2026-12-05)
- Backend pytest: **19 passed, 0 failed** (2 deprecation warnings).
- Frontend Vitest: **13 passed, 0 failed**; `npm run build` PASS (9.95 s);
  Playwright e2e (mocked API): 2 passed.
- Agent pytest: **17 passed, 0 failed**. Demo pytest: **7 passed, 0 failed**.
- Total: **56 tests passed, 0 failed** (+ 2 Playwright e2e).
- No Lighthouse scores or benchmarks were measured — none are claimed.

## Security issues
- None open. SSRF, RBAC, workspace isolation, encrypted stored credentials (Fernet),
  hashed agent/API/refresh tokens, rate-limited auth, audit logging all implemented
  and covered by tests (incl. private-IP, metadata-IP, redirect-to-private rejection).

## Required credentials
- None. Local dev uses env vars only (see `.env.example`). SMTP/Telegram optional.
- PostgreSQL local password is in `.dbpass.local` (gitignored, local only).

## Exact next steps
1. User: create the GitHub repo `mdirfanmahmud537/SentinelOps` (or authorize Borobhai to
   create it) and push — NOT done (no push without authorization).
2. Optional: run `docker compose up` on the Windows machine to validate the Docker path.
3. Optional: configure SMTP for email notifications + password-reset emails.
4. Optional: code-split the frontend bundle; migrate Pydantic config to ConfigDict.
5. Optional: add service-detail, servers, and status-page screenshots to `screenshots/`.
6. Phase 8 polish: dependency audit (`pip-audit`, `npm audit`) + load test on the
   user's Ryzen 5 5600G machine.
