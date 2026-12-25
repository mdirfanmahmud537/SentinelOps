# SentinelOps Agent installer for Windows PC
# Run in PowerShell:  .\install-sentinelops-agent.ps1
# It will ask for the Agent key (from SentinelOps > Agents > Create agent).
# The key is saved only in agent\.env on this PC. Never share it.

$ErrorActionPreference = "Stop"
$ApiUrl = "https://sentinelops-0yxf.onrender.com"
$Root = Join-Path $HOME "SentinelOps"

Write-Host "SentinelOps Agent install shuru..." -ForegroundColor Green

# 1) Python check
try { py --version | Out-Host } catch {
  Write-Host "Python nai. https://www.python.org/downloads/ theke Python install kore 'Add python.exe to PATH' tick diye abar chalan." -ForegroundColor Red
  exit 1
}

# 2) Repo clone / update
if (-not (Test-Path (Join-Path $Root "agent\main.py"))) {
  git clone https://github.com/mdirfanmahmud537/SentinelOps.git $Root
} else {
  Write-Host "Repo age thekei ache: $Root"
}
Set-Location (Join-Path $Root "agent")

# 3) Virtualenv + packages (psutil, httpx, python-dotenv)
if (-not (Test-Path ".venv\Scripts\python.exe")) { py -m venv .venv }
& .\.venv\Scripts\python.exe -m pip install --upgrade pip
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 4) Agent key (hidden typing)
$secure = Read-Host "Agent key paste koren (SentinelOps > Agents > Create agent)" -AsSecureString
$key = [Runtime.InteropServices.Marshal]::PtrToStringAuto(
  [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure))
if (-not $key) { Write-Host "Key khali, bondho." -ForegroundColor Red; exit 1 }

@"
AGENT_API_URL=$ApiUrl
AGENT_API_KEY=$key
AGENT_INTERVAL_SECONDS=15
"@ | Set-Content -Encoding ascii ".env"
Write-Host ".env ready (key shudhu ei PC-te save hoise)." -ForegroundColor Green

# 5) Test heartbeat, then run continuously
Write-Host "Test heartbeat pathacchi (server ghum theke uthte 1 min lagte pare)..."
& .\.venv\Scripts\python.exe main.py --once
if ($LASTEXITCODE -ne 0) {
  Write-Host "Test fail. Key thik ache kina dekhen, tarpor abar chalan." -ForegroundColor Red
  exit 1
}
Write-Host "Test OK! Ekhon agent cholbe. Bondho korte Ctrl+C." -ForegroundColor Green
Start-Sleep -Seconds 6  # avoid agent 1-per-5s rate limit after test heartbeat
Write-Host "Dashboard: https://sentinelops-e4b.pages.dev/agents  (Hosts/Servers-e CPU, RAM dekhben)"
& .\.venv\Scripts\python.exe main.py
