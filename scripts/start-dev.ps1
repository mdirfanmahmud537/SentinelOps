# SentinelOps — local dev starter (Windows PowerShell).
# Starts: PostgreSQL check, backend (venv + uvicorn), frontend (npm run dev),
# and optionally the agent (-Agent). Long-running: Ctrl-C stops the script;
# child processes are stopped on exit.
# Usage:
#   .\scripts\start-dev.ps1          # backend + frontend
#   .\scripts\start-dev.ps1 -Agent   # also start the monitoring agent
# Requires: Python 3.12, Node 24, PostgreSQL 16 running locally, .env present.
param(
    [switch]$Agent
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $Root

if (-not (Test-Path .env)) {
    Write-Error "Missing .env — copy .env.example to .env and fill in secrets."
    exit 1
}

$Jobs = @()
function Start-DevJob {
    param([string]$Name, [scriptblock]$Script)
    Write-Host "== $Name =="
    $Jobs += Start-Job -Name $Name -ScriptBlock $Script -ArgumentList $Root
}

Write-Host "== Checking PostgreSQL =="
if (Get-Command pg_isready -ErrorAction SilentlyContinue) {
    pg_isready -h localhost -p 5432
    if ($LASTEXITCODE -ne 0) { Write-Error "PostgreSQL is not ready on localhost:5432."; exit 1 }
} else {
    Write-Host "pg_isready not found; skipping DB check (make sure PostgreSQL 16 is running)."
}

try {
    if (Test-Path backend\requirements.txt) {
        Start-DevJob "backend" {
            param($Root)
            Set-Location "$Root\backend"
            if (-not (Test-Path .venv)) { py -m venv .venv }
            .\.venv\Scripts\Activate.ps1
            pip install -q -r requirements.txt
            .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
        }
    } else {
        Write-Host "backend\requirements.txt not present yet — backend scaffold still landing; skipping backend."
    }

    if (Test-Path frontend\package.json) {
        Start-DevJob "frontend" {
            param($Root)
            Set-Location "$Root\frontend"
            npm install --no-audit --no-fund
            npm run dev
        }
    } else {
        Write-Host "frontend\package.json not present yet — frontend scaffold still landing; skipping frontend."
    }

    if ($Agent) {
        if (Test-Path agent\.env) {
            Start-DevJob "agent" {
                param($Root)
                Set-Location "$Root\agent"
                .\.venv\Scripts\python.exe main.py
            }
        } else {
            Write-Host "agent\.env missing — copy agent\agent.env.example to agent\.env first; skipping agent."
        }
    }

    if ($Jobs.Count -eq 0) {
        Write-Host "Nothing started (scaffolds not present yet). Exiting."
        exit 0
    }

    Write-Host "Dev servers running. Press Ctrl-C to stop."
    Write-Host "  Backend:  http://localhost:8000"
    Write-Host "  Frontend: http://localhost:5173"
    while ($true) {
        $running = $Jobs | Where-Object { $_.State -eq 'Running' }
        if ($running.Count -eq 0) { break }
        $Jobs | Receive-Job
        Start-Sleep -Seconds 2
    }
} finally {
    Write-Host "Stopping dev servers..."
    $Jobs | Stop-Job -ErrorAction SilentlyContinue
    $Jobs | Remove-Job -Force -ErrorAction SilentlyContinue
}
