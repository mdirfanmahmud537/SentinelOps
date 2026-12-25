# SentinelOps — Public Deploy Plan (free, $0)

Prepared 2026-12-25. Nothing deployed yet — needs owner's go-ahead + accounts.

## Recommended free stack
| Piece | Service | Free limits | Catch |
|---|---|---|---|
| Frontend (React/Vite static) | Cloudflare Pages | unlimited bandwidth, custom domain | none for this use |
| Backend (FastAPI + WebSocket + scheduler) | Render free web service | 750 hrs/mo, 512 MB RAM | sleeps after 15 min idle, ~1 min wake; scheduler pauses while asleep |
| PostgreSQL | Neon free | 0.5 GB, autosuspend | wake delay on first query |
| Demo service | same Render service or skip publicly | — | optional |

Alternatives: Railway ($5 trial then $1/mo credit — too small for always-on), Fly.io (no free tier for new orgs), Koyeb (1 free instance 512 MB). Render free Postgres expires in 30 days — use Neon instead.

Honest limit: on free tier the monitor sleeps when nobody visits, so checks/incidents pause. Fine for a portfolio demo ("live demo, free tier — wakes on visit"); not a real 24/7 monitor. Always-on starts ~$7/mo (Render) — not recommended now.

## Exact steps (owner accounts needed)
1. Neon: create project → copy DATABASE_URL (postgres://…?sslmode=require).
2. Render: New Web Service → connect GitHub repo mdirfanmahmud537/SentinelOps → root `backend`, Docker or Python; start `uvicorn app.main:app --host 0.0.0.0 --port $PORT`; env: DATABASE_URL, SECRET_KEY (64-char random), ENCRYPTION_KEY, FRONTEND_URL=https://<pages-domain>, ENVIRONMENT=production. Run migrations: `alembic upgrade head` (Render shell or pre-deploy command).
3. Cloudflare Pages: connect repo, root `frontend`, build `npm run build`, output `dist`, env VITE_API_URL=https://<render-service>.onrender.com.
4. Seed demo workspace + read-only demo account; add "Live demo" link to README + Portfolio.
5. Verify: register/login, add service, incident flow, WebSocket, status page — on public URLs.

Cost: $0. Accounts: Neon, Render, Cloudflare (GitHub sign-in for all).
