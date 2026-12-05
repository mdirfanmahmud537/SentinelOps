#!/usr/bin/env bash
# SentinelOps — local dev starter (Linux).
# Starts: PostgreSQL check, backend (venv + uvicorn), frontend (npm run dev),
# and optionally the agent (--agent). Long-running: Ctrl-C stops everything.
# Usage:
#   ./scripts/start-dev.sh            # backend + frontend
#   ./scripts/start-dev.sh --agent    # also start the monitoring agent
# Requires: Python 3.12, Node 24, PostgreSQL 16 running locally, .env present.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

START_AGENT=false
for arg in "$@"; do
  case "$arg" in
    --agent) START_AGENT=true ;;
    -h|--help)
      echo "Usage: $0 [--agent]"
      exit 0
      ;;
    *) echo "Unknown argument: $arg" >&2; exit 2 ;;
  esac
done

[ -f .env ] || { echo "Missing .env — copy .env.example to .env and fill in secrets." >&2; exit 1; }

echo "== Checking PostgreSQL =="
if command -v pg_isready >/dev/null 2>&1; then
  pg_isready -h localhost -p 5432 || { echo "PostgreSQL is not ready on localhost:5432." >&2; exit 1; }
else
  echo "pg_isready not found; skipping DB check (make sure PostgreSQL 16 is running)."
fi

PIDS=()
cleanup() {
  echo; echo "Stopping dev servers..."
  for pid in "${PIDS[@]}"; do kill "$pid" 2>/dev/null || true; done
  wait 2>/dev/null || true
}
trap cleanup INT TERM EXIT

if [ -f backend/requirements.txt ]; then
  echo "== Backend (http://localhost:8000) =="
  [ -d backend/.venv ] || python3 -m venv backend/.venv
  backend/.venv/bin/pip install -q -r backend/requirements.txt
  (cd backend && exec .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload) &
  PIDS+=($!)
else
  echo "backend/requirements.txt not present yet — backend scaffold still landing; skipping backend."
fi

if [ -f frontend/package.json ]; then
  echo "== Frontend (http://localhost:5173) =="
  (cd frontend && npm install --no-audit --no-fund)
  (cd frontend && exec npm run dev) &
  PIDS+=($!)
else
  echo "frontend/package.json not present yet — frontend scaffold still landing; skipping frontend."
fi

if [ "$START_AGENT" = true ]; then
  echo "== Agent =="
  if [ -f agent/.env ] && [ -d agent/.venv ]; then
    (cd agent && exec .venv/bin/python main.py) &
    PIDS+=($!)
  else
    echo "agent/.env or agent/.venv missing — set up the agent first (see agent/README.md); skipping agent."
  fi
fi

if [ "${#PIDS[@]}" -eq 0 ]; then
  echo "Nothing started (scaffolds not present yet). Exiting."
  exit 0
fi
echo "Dev servers running (PIDs: ${PIDS[*]}). Press Ctrl-C to stop."
wait
