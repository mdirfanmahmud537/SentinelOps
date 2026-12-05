# SentinelOps monitoring agent — psutil + httpx
# Build context: repo root. Run via docker compose (see docker-compose.yml).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN useradd -m -u 10001 appuser

COPY agent/requirements.txt ./
RUN pip install -r requirements.txt
COPY agent/ ./

USER appuser

# AGENT_API_URL defaults to the compose backend service; AGENT_API_KEY must
# be supplied via the root .env (see .env.example) — the agent exits if unset.
ENV AGENT_API_URL=http://backend:8000
ENV AGENT_INTERVAL_SECONDS=15

CMD ["python", "main.py"]
