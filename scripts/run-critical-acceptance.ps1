$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
if (-not (Test-Path '.env')) { throw 'Copy .env.example to .env and configure credentials first.' }
Write-Host '[1/4] Installing dataset reader...' -ForegroundColor Cyan
python -m pip install -r requirements.txt -r requirements-dataset.txt
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
Write-Host '[2/4] Downloading and normalizing all six historical shipment splits...' -ForegroundColor Cyan
python scripts/download_strawberry_truck_dataset.py --timestamp-mode relative-replay
if ($LASTEXITCODE -ne 0) { throw 'Dataset download/normalization failed. Check internet access and data source availability.' }
Write-Host '[3/4] Replaying all six shipments into the running ColdChain Guardian API...' -ForegroundColor Cyan
python scripts/replay_strawberry_dataset.py
if ($LASTEXITCODE -ne 0) { throw 'Historical replay failed. Ensure Docker app is running and .env admin credentials match.' }
Write-Host '[4/4] Running credentialed live provider checks...' -ForegroundColor Cyan
python scripts/live_provider_acceptance.py
if ($LASTEXITCODE -ne 0) { throw 'One or more live provider checks failed. Review the generated report.' }
Write-Host 'Automated acceptance sequence completed. Now open http://localhost:8000/static/voice-acceptance.html and run English, Hindi and Kannada speaker tests.' -ForegroundColor Green
Start-Process 'http://localhost:8000/static/voice-acceptance.html'
