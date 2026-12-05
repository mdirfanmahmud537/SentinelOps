# SentinelOps — seed a controlled incident drill (Windows PowerShell).
# Starts the demo service on 127.0.0.1:8001, waits for /health, and prints
# the exact commands to trigger an incident. It does NOT create backend data
# by itself: add a service check for http://127.0.0.1:8001/down in the
# dashboard (or via the API), then run the toggle commands below.
# Usage: .\scripts\seed_demo.ps1   (Ctrl-C stops the demo service)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location "$Root\demo"

if (-not (Test-Path .venv)) { py -m venv .venv }
.\.venv\Scripts\Activate.ps1
pip install -q -r requirements.txt

$Job = Start-Job -ScriptBlock {
    Set-Location $using:PWD
    .\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8001
}
try {
    $up = $false
    for ($i = 0; $i -lt 40; $i++) {
        try {
            $r = Invoke-RestMethod -Uri http://127.0.0.1:8001/health -TimeoutSec 2
            if ($r.status -eq "ok") { $up = $true; break }
        } catch { Start-Sleep -Milliseconds 500 }
    }
    if (-not $up) { throw "Demo service did not become healthy in 20s." }
    Write-Host "Demo service is up: http://127.0.0.1:8001/health"

    @"

Demo drill — run these in another PowerShell window:
  # Take the /down endpoint down (incident appears after the next check):
  Invoke-RestMethod -Uri http://127.0.0.1:8001/admin/toggle-down -Method Post -ContentType 'application/json' -Body '{"down": true}'
  Invoke-WebRequest -Uri http://127.0.0.1:8001/down
  # Bring it back (incident auto-resolves):
  Invoke-RestMethod -Uri http://127.0.0.1:8001/admin/toggle-down -Method Post -ContentType 'application/json' -Body '{"down": false}'
  # Other endpoints: /ok (200)  /slow (~2s)  /error (500)  /flaky?fail=1 (500)
"@
    Write-Host "Press Ctrl-C to stop the demo service."
    while ($true) { Start-Sleep -Seconds 2; $Job | Receive-Job }
} finally {
    $Job | Stop-Job -ErrorAction SilentlyContinue
    $Job | Remove-Job -Force -ErrorAction SilentlyContinue
}
