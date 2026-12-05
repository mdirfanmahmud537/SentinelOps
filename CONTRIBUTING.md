# Contributing to SentinelOps

## Ground rules

- **The API contract is locked.** `docs/API_CONTRACT.md` is the single source
  of truth for backend, frontend, agent, and tests. If your change needs a
  new or different endpoint, update the contract first and get agreement —
  do not silently diverge from it.
- **Facts only.** Report real test counts, real URLs, and real behaviour.
  Never fabricate a screenshot, a test result, or a "verified" claim.
  `DEVELOPMENT_STATUS.md` is owned by the coordinator — do not edit it.
- **No pushes without authorization.** Do not push to GitHub or create a
  repo unless the maintainer explicitly asks.

## Workflow

1. Fork the repo and create a branch from `main`:
   `git checkout -b feat/short-description` (or `fix/...`).
2. Make the change, keeping backend/frontend/agent consistent with the contract.
3. Add or update tests for the behaviour you changed.
4. Run the checks for the area you touched (see below) and make sure they pass.
5. Open a pull request describing what changed, why, and the test evidence
   (commands run + counts). CI runs on every push/PR to `main`.

## Checks

```bash
# Backend
ruff check backend/ && python -m pytest backend/tests/ -q
# Agent (17 tests)
pip install -r agent/requirements-dev.txt && python -m pytest agent/tests/ -q
# Demo service (7 tests, real HTTP vs local uvicorn)
pip install -r demo/requirements-dev.txt && python -m pytest demo/tests/ -q
# Frontend
npm ci --prefix frontend && npm run lint --prefix frontend \
  && npm run test --prefix frontend && npm run build --prefix frontend
# YAML sanity (compose + workflows)
python3 -c "import yaml,glob; [yaml.safe_load(open(f)) for f in glob.glob('docker-compose.yml')+glob.glob('.github/**/*.yml',recursive=True)]"
```

## Style

- Python: `ruff` defaults; type hints on new public functions; docstrings
  for non-obvious behaviour. Keep the agent Windows-compatible — guard every
  platform-specific call (see `agent/collectors/system.py`).
- TypeScript/React: follow the existing component patterns; Tailwind v3;
  design tokens in the contract (bg `#090B0F`, accent emerald `#10B981`).
- Keep functions small, prefer explicit errors over silent fallbacks, and
  never log secrets (keys, tokens, passwords).

## Secrets

- Never commit `.env`, `.dbpass.local`, `agent/.env`, `agent-config.json`
  with a real key, keystores, or `*.pem`/`*.key` files. They are gitignored;
  if you accidentally commit one, rotate it immediately and tell the maintainer.
- Use `.env.example` / `agent/agent.env.example` for placeholders only.

## Reporting bugs

Open an issue with: what you did, what you expected, what actually happened
(including logs/URLs), and your environment (OS, Python/Node versions).
For security issues, follow `SECURITY.md` — report privately, not in an issue.
