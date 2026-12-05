"""Retry / backoff / reconnection tests, using httpx fake transports.

No real network is used: a MockTransport fails N times, then succeeds,
and the tests assert the agent's behaviour at each step.
"""

import httpx

from collectors.system import collect_metrics
from main import BACKOFF_MAX_SECONDS, compute_backoff, run_once, send_heartbeat
from config.settings import AgentSettings


def test_backoff_doubles_and_caps_at_five_minutes():
    assert compute_backoff(0) == 1.0
    assert compute_backoff(1) == 2.0
    assert compute_backoff(2) == 4.0
    assert compute_backoff(3) == 8.0
    assert compute_backoff(8) == 256.0
    assert compute_backoff(9) == 300.0
    assert compute_backoff(20) == 300.0
    assert compute_backoff(100) == BACKOFF_MAX_SECONDS == 300.0
    assert compute_backoff(-5) == 1.0


def test_reconnection_after_transient_failures():
    """Two 500s then a 200: the agent must keep trying and then succeed."""
    attempts = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        attempts["n"] += 1
        if attempts["n"] <= 2:
            return httpx.Response(500, json={"detail": "temporary"})
        return httpx.Response(200, json={"ok": True})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    assert send_heartbeat(client, "http://x/ingest", "k", collect_metrics()) is False
    assert send_heartbeat(client, "http://x/ingest", "k", collect_metrics()) is False
    assert send_heartbeat(client, "http://x/ingest", "k", collect_metrics()) is True
    assert attempts["n"] == 3


def test_connection_error_is_a_retryable_failure_not_a_crash():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    assert send_heartbeat(client, "http://x/ingest", "k", collect_metrics()) is False


def test_run_once_success_and_failure():
    settings = AgentSettings(api_url="http://x", api_key="k")

    ok_client = httpx.Client(
        transport=httpx.MockTransport(lambda r: httpx.Response(200, json={"ok": True})))
    assert run_once(settings, client=ok_client) is True

    bad_client = httpx.Client(
        transport=httpx.MockTransport(lambda r: httpx.Response(401, json={"detail": "no"})))
    assert run_once(settings, client=bad_client) is False
