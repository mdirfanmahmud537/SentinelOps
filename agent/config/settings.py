"""Agent configuration: environment variables + optional JSON config file.

Precedence (highest first): environment variables > config file > defaults.
The config file is ``agent-config.json`` next to the agent, or the path in
``AGENT_CONFIG_FILE``. It is optional and never contains secrets in the repo
— see ``agent.env.example``. A ``.env`` file (``agent/.env``) is loaded if
``python-dotenv`` is installed; env vars set in the shell still win.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass

DEFAULT_API_URL = "http://localhost:8000"
DEFAULT_INTERVAL_SECONDS = 15


@dataclass
class AgentSettings:
    api_url: str = DEFAULT_API_URL
    api_key: str = ""
    interval_seconds: int = DEFAULT_INTERVAL_SECONDS
    workspace_id: str = ""
    hostname: str = ""


def _load_config_file(path: str | None) -> dict:
    """Read a JSON config file; missing/unreadable file → {} (not fatal)."""
    candidates = []
    if path:
        # Explicitly configured file: do not silently fall back to some
        # other agent-config.json (wrong backend/key) if it is unreadable.
        candidates.append(path)
    else:
        candidates.append(os.path.join(os.path.dirname(__file__), "..", "agent-config.json"))
        candidates.append("agent-config.json")
    for candidate in candidates:
        try:
            with open(candidate, encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict):
                return data
        except (OSError, json.JSONDecodeError):
            continue
    return {}


def _int_env(name: str, file_value: object, default: int, source: dict) -> int:
    raw = source.get(name)
    if raw is not None:
        try:
            return int(raw)  # type: ignore[arg-type]
        except (ValueError, TypeError):
            return default
    if isinstance(file_value, int) and not isinstance(file_value, bool):
        return file_value
    return default


def load_settings(env: dict | None = None, config_file: str | None = None) -> AgentSettings:
    """Load settings. ``env`` overrides ``os.environ`` (used by tests)."""
    source = os.environ if env is None else env
    file_cfg = _load_config_file(
        config_file or source.get("AGENT_CONFIG_FILE") or os.environ.get("AGENT_CONFIG_FILE")
    )

    def get(name: str, file_key: str, default: str = "") -> str:
        value = source.get(name)
        if value:
            return str(value)
        file_value = file_cfg.get(file_key)
        return str(file_value) if file_value else default

    api_url = get("AGENT_API_URL", "api_url", DEFAULT_API_URL).rstrip("/") or DEFAULT_API_URL
    interval = _int_env(
        "AGENT_INTERVAL_SECONDS",
        file_cfg.get("interval_seconds"),
        DEFAULT_INTERVAL_SECONDS,
        source,
    )
    # Backend ingest allows 1 request / 5s per agent key, so intervals
    # below 6s only generate 429s; clamp to 6s–1h.
    interval = max(6, min(3600, interval))

    return AgentSettings(
        api_url=api_url,
        api_key=get("AGENT_API_KEY", "api_key"),
        interval_seconds=interval,
        workspace_id=get("AGENT_WORKSPACE_ID", "workspace_id"),
        hostname=get("AGENT_HOSTNAME", "hostname"),
    )


def load_dotenv_if_available() -> None:
    """Best-effort ``.env`` loading; silently skipped if dotenv is absent."""
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    load_dotenv()
