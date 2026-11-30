$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)

function Require-Command([string]$Name) {
  if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) { throw "Required command '$Name' was not found. Install it and retry." }
}

Require-Command 'python'
Require-Command 'node'
Require-Command 'docker'

if (-not (Test-Path '.env')) {
  function New-Secret([int]$Length = 48) {
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    $bytes = New-Object byte[] $Length
    $rng.GetBytes($bytes)
    $rng.Dispose()
    return [Convert]::ToBase64String($bytes).Replace('+','A').Replace('/','B').Replace('=','')
  }
  $adminPassword = New-Secret 18
  @(
    "POSTGRES_PASSWORD=$(New-Secret 24)"
    "SECRET_KEY=$(New-Secret 48)"
    'ENVIRONMENT=development'
    'ADMIN_EMAIL=admin@coldchain.local'
    "ADMIN_PASSWORD=$adminPassword"
    "WEBHOOK_SECRET=$(New-Secret 48)"
    'GOOGLE_MAPS_API_KEY='
    'TIVE_WEBHOOK_SECRET='
    'NOTIFICATION_WEBHOOK_URL='
    'NOTIFICATION_WEBHOOK_TOKEN='
  ) | Set-Content -Encoding ascii '.env'
  @('ColdChain Guardian local sign-in','Email: admin@coldchain.local',"Password: $adminPassword",'Keep this file private. Do not commit it to GitHub.') | Set-Content -Encoding ascii 'LOCAL_LOGIN.txt'
  Write-Host 'Generated private local secrets and LOCAL_LOGIN.txt.' -ForegroundColor Green
}

Write-Host '[1/6] Running backend tests...' -ForegroundColor Cyan
python -m pytest -q
if ($LASTEXITCODE -ne 0) { throw 'Python test suite failed.' }

Write-Host '[2/6] Checking frontend JavaScript syntax...' -ForegroundColor Cyan
node --check web/app.js
if ($LASTEXITCODE -ne 0) { throw 'JavaScript syntax check failed.' }

Write-Host '[3/6] Checking Docker Engine...' -ForegroundColor Cyan
docker info | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'Docker Desktop is installed but its engine is not running. Start Docker Desktop.' }

Write-Host '[4/6] Validating Compose configuration...' -ForegroundColor Cyan
docker compose config --quiet
if ($LASTEXITCODE -ne 0) { throw 'Docker Compose configuration is invalid.' }

Write-Host '[5/6] Building and starting PostgreSQL + API...' -ForegroundColor Cyan
docker compose up --build -d
if ($LASTEXITCODE -ne 0) { throw 'Docker Compose build/start failed. Run docker compose logs for details.' }

Write-Host 'Waiting for application readiness...' -ForegroundColor Cyan
$ready = $false
for ($i = 0; $i -lt 60; $i++) {
  try {
    $health = Invoke-RestMethod -Uri 'http://localhost:8000/health' -TimeoutSec 3
    $readyResult = Invoke-RestMethod -Uri 'http://localhost:8000/ready' -TimeoutSec 3
    if ($health -and $readyResult) { $ready = $true; break }
  } catch { Start-Sleep -Seconds 3 }
}
if (-not $ready) {
  docker compose ps
  docker compose logs --tail=100 app db
  throw 'Application did not become healthy within 180 seconds.'
}

Write-Host '[6/6] Runtime checks passed. Opening the control room...' -ForegroundColor Green
docker compose ps
Start-Process 'http://localhost:8000'
Write-Host 'Now perform the voice acceptance checklist in docs/VOICE_AND_PRIVACY.md.' -ForegroundColor Yellow
Write-Host 'To stop services without deleting database data: docker compose down'
