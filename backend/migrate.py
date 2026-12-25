"""Bring the database schema to head before the app starts.

Nothing ran migrations on deploy (Dockerfile/Render start only uvicorn, and
the app never calls create_all), so a fresh database had no tables at all.
This is safe to run on every start:

- fresh DB                -> alembic upgrade head
- DB already at a revision -> alembic upgrade head (no-op if current)
- DB created out-of-band (create_all / manual) with no alembic_version
  -> stamp the revision matching its actual schema, then upgrade, instead
     of crashing on "relation already exists".
"""
import logging
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect

from app.db import engine

log = logging.getLogger("migrate")


def main() -> int:
    logging.basicConfig(level=logging.INFO)
    cfg = Config(os.path.join(os.path.dirname(os.path.abspath(__file__)), "alembic.ini"))
    insp = inspect(engine)
    tables = set(insp.get_table_names())
    if "users" in tables and "alembic_version" not in tables:
        cols = {c["name"] for c in insp.get_columns("services")} if "services" in tables else set()
        # 7a1c9e2b3f44 added services.allow_private; stamp whichever of the
        # two pre-existing revisions the live schema actually matches.
        idx = {i["name"] for i in insp.get_indexes("health_checks")} if "health_checks" in tables else set()
        if "ix_health_checks_service_checked" in idx:
            stamp = "a3f7c1d92e08"  # create_all from current models
        elif "allow_private" in cols:
            stamp = "7a1c9e2b3f44"
        else:
            stamp = "95c0b4eadfd7"
        log.info("existing schema without alembic_version; stamping %s", stamp)
        command.stamp(cfg, stamp)
    command.upgrade(cfg, "head")
    log.info("database schema at head")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
