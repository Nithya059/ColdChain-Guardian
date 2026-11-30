$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
  Write-Host 'Docker Desktop is not installed or docker.exe is not on PATH.' -ForegroundColor Red
  Write-Host 'Install Docker Desktop, start it, then double-click start-windows.bat again.'
  exit 1
}
docker info *> $null
if ($LASTEXITCODE -ne 0) {
  Write-Host 'Docker Engine is not running. Start Docker Desktop and retry.' -ForegroundColor Red
  exit 1
}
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
  @(
    'ColdChain Guardian local sign-in'
    'Email: admin@coldchain.local'
    "Password: $adminPassword"
    'Keep this file private. Do not commit it to GitHub.'
  ) | Set-Content -Encoding ascii 'LOCAL_LOGIN.txt'
  Write-Host 'Generated private local secrets and LOCAL_LOGIN.txt.' -ForegroundColor Green
}
Write-Host 'Building and starting ColdChain Guardian. First start may take several minutes...' -ForegroundColor Cyan
docker compose up --build
