# SentinelOps backend — FastAPI + SQLAlchemy + Alembic
# Build context: repo root. Run via docker compose (see docker-compose.yml).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# curl is needed for the HEALTHCHECK below.
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

# Non-root user (no privileged containers).
RUN useradd -m -u 10001 appuser

COPY backend/ ./
# requirements.txt is scaffolded by the backend track; install it when present.
RUN if [ -f requirements.txt ]; then pip install -r requirements.txt; fi

USER appuser
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD curl -fsS http://127.0.0.1:8000/health || exit 1

# Entry point assumes the standard scaffold: backend/app/main.py exposing `app`.
# Migrate first (idempotent; stamps pre-existing create_all schemas).
CMD ["sh", "-c", "python migrate.py && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
