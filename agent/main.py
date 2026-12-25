"""SentinelOps monitoring agent — entry point.

Collects system metrics with psutil and heartbeats them to the backend via
``POST /agents/ingest`` (``X-Agent-Key`` header, no JWT) per the locked API
contract (``docs/API_CONTRACT.md``). On failure it retries with exponential
backoff capped at 5 minutes, then resumes the normal interval on success.

Run:  ``python main.py`` (from this directory) or ``python -m agent.main``
from the repo root. See ``README.md`` for install instructions.
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
import time
from urllib.parse import quote, urlparse

import httpx

# Allow running both as ``python main.py`` (script dir on sys.path) and as
# ``python -m agent.main`` (package import) from the repo root.
try:
    from .collectors.system import SystemCollector
    from .config.settings import load_dotenv_if_available, load_settings
except ImportError:  # pragma: no cover - direct-script execution
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from collectors.system import SystemCollector
    from config.settings import load_dotenv_if_available, load_settings

logger = logging.getLogger("sentinelops-agent")

BACKOFF_BASE_SECONDS = 1.0
BACKOFF_MAX_SECONDS = 300.0  # 5 minutes, per spec


def compute_backoff(attempt: int, base: float = BACKOFF_BASE_SECONDS,
                    cap: float = BACKOFF_MAX_SECONDS) -> float:
    """Exponential backoff: base * 2**attempt, capped at ``cap``.

    attempt 0 → 1s, 1 → 2s, 2 → 4s, … capped at 300s (5 min).
    """
    attempt = max(attempt, 0)
    return min(cap, base * (2 ** attempt))


def ingest_url(api_url: str, workspace_id: str = "") -> str:
    """Ingest endpoint. Workspace-scoped when a workspace id is configured,
    otherwise the top-level ``/api/v1/agents/ingest`` route; the agent key
    identifies the agent either way (contract: ``X-Agent-Key``, no JWT)."""
    base = api_url.rstrip("/")
    if workspace_id:
        # Quote: an unescaped workspace id containing ../ would retarget
        # the request (with the agent key header) at another endpoint.
        return f"{base}/api/v1/workspaces/{quote(str(workspace_id), safe='')}/agents/ingest"
    return f"{base}/api/v1/agents/ingest"


def send_heartbeat_result(client: httpx.Client, url: str, api_key: str,
                          payload: dict) -> tuple[bool, float]:
    """POST one payload. Returns (ok, min_retry_delay_seconds).

    On 429 the server's Retry-After (or a 6s floor, just above the
    backend's 1-per-5s agent limit) is returned so the loop never
    retry-storms — e.g. right after the installer's --once test send.
    """
    try:
        response = client.post(url, json=payload, headers={"X-Agent-Key": api_key})
    except httpx.HTTPError as exc:
        logger.warning("Ingest request failed: %s", exc)
        return False, 0.0
    if response.status_code == 200:
        return True, 0.0
    if response.status_code == 429:
        try:
            retry_after = float(response.headers.get("Retry-After", ""))
        except ValueError:
            retry_after = 0.0
        delay = max(6.0, retry_after)
        logger.warning("Ingest rate-limited (429); waiting %.0fs.", delay)
        return False, delay
    if response.status_code in (401, 403):
        logger.error(
            "Ingest rejected (%s): check AGENT_API_KEY — the key may be "
            "unknown or revoked. Create a new agent key in the dashboard.",
            response.status_code,
        )
    else:
        logger.warning("Ingest returned HTTP %s: %s", response.status_code,
                       response.text[:200])
    return False, 0.0


def send_heartbeat(client: httpx.Client, url: str, api_key: str, payload: dict) -> bool:
    """POST one metrics payload. Returns True on HTTP 200, else False."""
    return send_heartbeat_result(client, url, api_key, payload)[0]


def run_once(settings, client: httpx.Client | None = None) -> bool:
    """Collect once and send once. Returns True on success."""
    collector = SystemCollector()
    try:
        payload = collector.collect()
    except Exception as exc:  # noqa: BLE001 - report, don't traceback, on --once
        logger.error("Metric collection failed: %s", exc)
        return False
    if settings.hostname:
        payload["hostname"] = settings.hostname
    own_client = client is None
    if own_client:
        client = httpx.Client(timeout=10.0, trust_env=False)  # local/LAN backend: never via a proxy
    try:
        return send_heartbeat(
            client, ingest_url(settings.api_url, settings.workspace_id),
            settings.api_key, payload,
        )
    finally:
        if own_client:
            client.close()


def run_loop(settings, client: httpx.Client | None = None) -> None:
    """Heartbeat forever: ``interval_seconds`` between successes, exponential
    backoff (max 5 min) after failures. Raises SystemExit on Ctrl-C."""
    collector = SystemCollector()
    own_client = client is None
    if own_client:
        client = httpx.Client(timeout=10.0, trust_env=False)  # local/LAN backend: never via a proxy
    failures = 0
    try:
        while True:
            try:
                payload = collector.collect()
            except Exception as exc:  # noqa: BLE001 - a collector hiccup must not kill the agent
                delay = compute_backoff(failures)
                failures += 1
                logger.warning("Metric collection failed (%s); retrying in %.0fs.", exc, delay)
                time.sleep(delay)
                continue
            if settings.hostname:
                payload["hostname"] = settings.hostname
            ok, min_delay = send_heartbeat_result(
                client, ingest_url(settings.api_url, settings.workspace_id),
                settings.api_key, payload,
            )
            if ok:
                if failures:
                    logger.info("Ingest recovered after %d failure(s).", failures)
                failures = 0
                logger.debug(
                    "Heartbeat ok: cpu=%.1f%% mem=%.1f%% disk=%.1f%%",
                    payload["cpu_percent"], payload["memory_percent"],
                    payload["disk_percent"],
                )
                time.sleep(settings.interval_seconds)
            else:
                delay = max(compute_backoff(failures), min_delay)
                failures += 1
                logger.warning(
                    "Ingest failed (%d in a row); retrying in %.0fs.",
                    failures, delay,
                )
                time.sleep(delay)
    except KeyboardInterrupt:
        logger.info("Agent stopped by user.")
    finally:
        if own_client:
            client.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SentinelOps monitoring agent")
    parser.add_argument("--once", action="store_true",
                        help="Collect and send a single heartbeat, then exit.")
    parser.add_argument("--interval", type=int, default=None,
                        help="Override AGENT_INTERVAL_SECONDS.")
    parser.add_argument("--config", default=None,
                        help="Path to a JSON config file (AGENT_CONFIG_FILE).")
    parser.add_argument("--verbose", "-v", action="store_true",
                        help="Enable debug logging.")
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    load_dotenv_if_available()
    settings = load_settings(config_file=args.config)
    if args.interval is not None:
        settings.interval_seconds = max(6, min(3600, args.interval))
    if not settings.api_key:
        logger.error(
            "AGENT_API_KEY is not set. Create an agent in the dashboard "
            "(Agents page, admin+) to get a key, then set AGENT_API_KEY "
            "in agent/.env or the environment and restart."
        )
        return 2

    _host = urlparse(settings.api_url).hostname or ""
    if urlparse(settings.api_url).scheme == "http" and _host not in ("localhost", "127.0.0.1", "::1", "backend"):
        logger.warning(
            "AGENT_API_URL is plain http:// to a non-local host (%s): the agent "
            "key will travel unencrypted. Use https://.", _host)
    logger.info(
        "SentinelOps agent starting: api=%s interval=%ss workspace=%s",
        settings.api_url, settings.interval_seconds,
        settings.workspace_id or "(key-identified)",
    )
    if args.once:
        return 0 if run_once(settings) else 1
    run_loop(settings)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
