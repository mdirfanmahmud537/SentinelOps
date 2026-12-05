#!/usr/bin/env bash
# SentinelOps — seed a controlled incident drill (Linux).
# Starts the demo service on 127.0.0.1:8001, waits for /health, and prints
# the exact curl commands to trigger an incident. It does NOT create backend
# data by itself: add a service check for http://127.0.0.1:8001/down in the
# dashboard (or via the API), then run the toggle commands below.
# Usage: ./scripts/seed_demo.sh   (Ctrl-C stops the demo service)
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT/demo"

[ -d .venv ] || python3 -m venv .venv
# shellcheck disable=SC1091
source .venv/bin/activate
pip install -q -r requirements.txt

echo "Starting demo service on http://127.0.0.1:8001 (Ctrl-C to stop)..."
.venv/bin/python -m uvicorn main:app --host 127.0.0.1 --port 8001 &
UVICORN_PID=$!
trap 'kill $UVICORN_PID 2>/dev/null || true' INT TERM EXIT

for _ in $(seq 1 40); do
  if curl -fsS -m 2 http://127.0.0.1:8001/health >/dev/null 2>&1; then break; fi
  sleep 0.5
done
curl -fsS http://127.0.0.1:8001/health && echo " <- demo service is up"
cat <<'EOF'

Demo drill — run these in another terminal:
  # Take the /down endpoint down (incident appears after the next check):
  curl -X POST http://127.0.0.1:8001/admin/toggle-down -H 'Content-Type: application/json' -d '{"down": true}'
  curl -i http://127.0.0.1:8001/down
  # Bring it back (incident auto-resolves):
  curl -X POST http://127.0.0.1:8001/admin/toggle-down -H 'Content-Type: application/json' -d '{"down": false}'
  # Other endpoints: /ok (200)  /slow (~2s)  /error (500)  /flaky?fail=1 (500)
EOF
wait "$UVICORN_PID"
