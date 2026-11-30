$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$pythonCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $pythonCmd) { Write-Host 'Python 3.12+ is required. Install Python and retry.' -ForegroundColor Red; exit 1 }
if (-not (Test-Path '.venv\Scripts\python.exe')) { python -m venv .venv; if ($LASTEXITCODE -ne 0) { throw 'Could not create Python virtual environment.' } }
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path '.env.local')) {
  function New-Secret([int]$Length = 48) {
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    $bytes = New-Object byte[] $Length
    $rng.GetBytes($bytes); $rng.Dispose()
    return [Convert]::ToBase64String($bytes).Replace('+','A').Replace('/','B').Replace('=','')
  }
  $password = New-Secret 18
  @(
    'DATABASE_URL=sqlite:///./coldchain.db'
    'ENVIRONMENT=development'
    "SECRET_KEY=$(New-Secret 48)"
    'ADMIN_EMAIL=admin@coldchain.local'
    "ADMIN_PASSWORD=$password"
    "WEBHOOK_SECRET=$(New-Secret 48)"
    'GOOGLE_MAPS_API_KEY='
    'TIVE_WEBHOOK_SECRET='
    'NOTIFICATION_WEBHOOK_URL='
    'NOTIFICATION_WEBHOOK_TOKEN='
  ) | Set-Content -Encoding ascii '.env.local'
  @('ColdChain Guardian local sign-in','Email: admin@coldchain.local',"Password: $password",'Keep this file private. Do not commit it to GitHub.') | Set-Content -Encoding ascii 'LOCAL_LOGIN.txt'
}
Get-Content '.env.local' | ForEach-Object {
  if ($_ -match '^([^=]+)=(.*)$') { [Environment]::SetEnvironmentVariable($matches[1],$matches[2],'Process') }
}
Write-Host 'Installing/verifying Python dependencies. The first run may take several minutes...' -ForegroundColor Cyan
& $python -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
Write-Host 'Applying database migrations...' -ForegroundColor Cyan
& $python scripts/migrate.py
if ($LASTEXITCODE -ne 0) { throw 'Database migration failed.' }
Write-Host 'Starting ColdChain Guardian on http://127.0.0.1:8000' -ForegroundColor Green
Write-Host 'Sign-in credentials are stored in LOCAL_LOGIN.txt. Keep it private.' -ForegroundColor Yellow
& $python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
