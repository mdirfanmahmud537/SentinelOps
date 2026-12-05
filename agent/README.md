# SentinelOps Monitoring Agent

Lightweight Python agent that collects host metrics (CPU, memory, disk,
network, uptime) with `psutil` and heartbeats them to the SentinelOps
backend via `POST /agents/ingest` using an `X-Agent-Key` header (no JWT),
per the locked API contract in `docs/API_CONTRACT.md`.

- Interval: 15 s by default (`AGENT_INTERVAL_SECONDS`)
- Failure handling: exponential backoff, 1 s → 2 s → 4 s … capped at 5 min
- Platforms: Linux and Windows (platform-specific collectors are guarded;
  load average and CPU temperature are sent only when the OS reports them)
- Resource use: one small Python process, no extra services

## 1. Create the agent key (dashboard)

1. Log in to SentinelOps, open the workspace, go to **Agents**.
2. Click **Add agent**, give it a name (e.g. `web-01`), and copy the API key.
   The key is shown **only once** — if you lose it, delete the agent and
   create a new one. An unknown hostname is rejected with 401 by the backend.

## 2. Install

### Linux

```bash
cd agent
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp agent.env.example .env   # then edit .env and paste AGENT_API_KEY
python main.py --once       # single test heartbeat; exit code 0 = success
python main.py              # run continuously (Ctrl-C to stop)
```

Run it as a service with systemd (example unit — adjust paths):

```ini
[Unit]
Description=SentinelOps monitoring agent
After=network-online.target

[Service]
WorkingDirectory=/opt/sentinelops/agent
ExecStart=/opt/sentinelops/agent/.venv/bin/python main.py
Restart=always
RestartSec=5
EnvironmentFile=/opt/sentinelops/agent/.env

[Install]
WantedBy=multi-user.target
```

### Windows (PowerShell)

```powershell
cd agent
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item agent.env.example .env   # then edit .env and paste AGENT_API_KEY
py main.py --once                  # single test heartbeat
py main.py                         # run continuously (Ctrl-C to stop)
```

> If `Activate.ps1` is blocked, run once (as Administrator):
> `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser`.

To run on startup, use Task Scheduler with
`py main.py` in this directory, or `nssm` as a Windows service.

### Docker

See the repo-root `docker-compose.yml` — the `agent` service runs this
agent. Set `AGENT_API_KEY` in the root `.env` (see `.env.example`).

## 3. Configuration

Environment variables (or a `.env` file in this directory, or a JSON file
— see `config/settings.py` for precedence: env > config file > defaults):

| Variable | Default | Description |
| --- | --- | --- |
| `AGENT_API_URL` | `http://localhost:8000` | Backend base URL (no `/api/v1` suffix) |
| `AGENT_API_KEY` | — (required) | Agent key from the dashboard |
| `AGENT_INTERVAL_SECONDS` | `15` | Seconds between heartbeats (1–3600) |
| `AGENT_WORKSPACE_ID` | — | Optional; uses the workspace-scoped ingest route when set |
| `AGENT_HOSTNAME` | OS hostname | Override the reported hostname |
| `AGENT_CONFIG_FILE` | — | Path to a JSON config file |

JSON config file example (`agent-config.json`, never commit real keys):

```json
{
  "api_url": "http://localhost:8000",
  "api_key": "PASTE_AGENT_KEY_HERE",
  "interval_seconds": 15
}
```

CLI flags: `python main.py --once` (single heartbeat),
`--interval 30`, `--config path/to/agent-config.json`, `--verbose`.

## 4. What is sent (per heartbeat)

`hostname, os_info, cpu_percent, cpu_count, memory_percent,
memory_used_bytes, memory_total_bytes, disk_percent, disk_used_bytes,
disk_total_bytes, disk_read_bps, disk_write_bps, net_rx_bps, net_tx_bps,
uptime_seconds`, plus `load_avg` and `cpu_temp_c` only when the platform
reports them. Disk/network rates are deltas since the previous sample, so
they are `0.0` on the very first heartbeat. Nothing else is collected —
no process lists, no file contents, no user data.

## 5. Tests

```bash
pip install -r requirements-dev.txt
python -m pytest tests/ -v
```

Tests cover: sane collector values on Linux, ingest payload shape vs the
contract, settings (env/file/defaults), and retry/backoff with fake
transports (no real network).
