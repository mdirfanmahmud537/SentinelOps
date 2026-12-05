"""Ingest payload / config / URL tests against the locked API contract.

Contract (docs/API_CONTRACT.md, Agents section): ingest body is
{hostname, os_info, cpu_percent, cpu_count, memory_percent,
memory_used_bytes, memory_total_bytes, disk_percent, disk_used_bytes,
disk_total_bytes, disk_read_bps, disk_write_bps, net_rx_bps, net_tx_bps,
uptime_seconds, load_avg?, cpu_temp_c?} sent to POST /agents/ingest with
``X-Agent-Key`` and no JWT, returning ``{"ok": true}``.
"""

import json

import httpx

from collectors.system import collect_metrics
from config.settings import load_settings
from main import ingest_url, send_heartbeat

CONTRACT_REQUIRED = {
    "hostname": str, "os_info": str, "cpu_percent": (int, float),
    "cpu_count": int, "memory_percent": (int, float),
    "memory_used_bytes": int, "memory_total_bytes": int,
    "disk_percent": (int, float), "disk_used_bytes": int,
    "disk_total_bytes": int, "disk_read_bps": (int, float),
    "disk_write_bps": (int, float), "net_rx_bps": (int, float),
    "net_tx_bps": (int, float), "uptime_seconds": int,
}
CONTRACT_OPTIONAL = {"load_avg": list, "cpu_temp_c": (int, float)}
CONTRACT_ALLOWED = set(CONTRACT_REQUIRED) | set(CONTRACT_OPTIONAL)


def test_payload_shape_matches_contract():
    payload = collect_metrics()
    for key, types in CONTRACT_REQUIRED.items():
        assert key in payload, f"missing required field {key}"
        assert isinstance(payload[key], types), f"{key} has wrong type"
    for key in payload:
        assert key in CONTRACT_ALLOWED, f"unexpected field {key}"
    for key, types in CONTRACT_OPTIONAL.items():
        if key in payload:
            assert isinstance(payload[key], types), f"{key} has wrong type"


def test_payload_is_json_serialisable():
    json.dumps(collect_metrics())


def test_ingest_url_top_level_and_workspace_scoped():
    assert ingest_url("http://localhost:8000") == (
        "http://localhost:8000/api/v1/agents/ingest"
    )
    assert ingest_url("http://localhost:8000/", "ws-123") == (
        "http://localhost:8000/api/v1/workspaces/ws-123/agents/ingest"
    )


def test_send_heartbeat_sends_agent_key_and_no_jwt():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["headers"] = dict(request.headers)
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"ok": True})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    assert send_heartbeat(client, "http://x/api/v1/agents/ingest",
                          "secret-key", collect_metrics()) is True
    assert seen["headers"]["x-agent-key"] == "secret-key"
    assert "authorization" not in seen["headers"]
    assert set(seen["body"]) <= CONTRACT_ALLOWED


def test_send_heartbeat_rejects_401_and_500():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"detail": "unknown agent key"})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    assert send_heartbeat(client, "http://x/api/v1/agents/ingest",
                          "bad-key", collect_metrics()) is False

    def handler_500(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"detail": "boom"})

    client = httpx.Client(transport=httpx.MockTransport(handler_500))
    assert send_heartbeat(client, "http://x/api/v1/agents/ingest",
                          "key", collect_metrics()) is False


def test_settings_defaults_and_env_override(tmp_path):
    settings = load_settings(env={})
    assert settings.api_url == "http://localhost:8000"
    assert settings.interval_seconds == 15
    assert settings.api_key == ""

    settings = load_settings(env={
        "AGENT_API_URL": "https://ops.example.com/",
        "AGENT_API_KEY": "k",
        "AGENT_INTERVAL_SECONDS": "30",
        "AGENT_WORKSPACE_ID": "ws-1",
    })
    assert settings.api_url == "https://ops.example.com"  # trailing slash stripped
    assert settings.api_key == "k"
    assert settings.interval_seconds == 30
    assert settings.workspace_id == "ws-1"


def test_settings_read_json_config_file(tmp_path):
    cfg = tmp_path / "agent-config.json"
    cfg.write_text(json.dumps({
        "api_url": "http://file.example:8000",
        "api_key": "file-key",
        "interval_seconds": 45,
    }), encoding="utf-8")
    settings = load_settings(env={}, config_file=str(cfg))
    assert settings.api_url == "http://file.example:8000"
    assert settings.api_key == "file-key"
    assert settings.interval_seconds == 45
    # Env wins over the file.
    settings = load_settings(
        env={"AGENT_INTERVAL_SECONDS": "10"}, config_file=str(cfg))
    assert settings.interval_seconds == 10
