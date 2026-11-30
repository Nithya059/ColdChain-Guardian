# Test Audit — Updated Engineering Tree

## Final automated execution

Command: `python -m pytest -q`

**Latest result: 61 passed, 0 failed.**

Additional checks executed separately:
- JavaScript syntax check: passed.
- Python compile checks: passed.
- Alembic fresh SQLite migration: passed.
- Legacy database migration adoption smoke test: passed.
- Production startup rejects weak/default secrets: passed.
- Docker Compose YAML parse: passed.
- FastAPI health smoke test: HTTP 200.

## What remains unverified
- Docker image build and Compose startup: Docker unavailable.
- PostgreSQL migration/persistence/concurrency: no local PostgreSQL or Docker runtime.
- Playwright browser UI test: blocked by Chromium administrator policy (`ERR_BLOCKED_BY_ADMINISTRATOR`).
- Real Tive or other sensor provider events, GPS telematics, live Google Routes API request, and real-device microphone/speaker acceptance. SMS and WhatsApp are intentionally excluded; email/telephony adapters are not included.
- Real Kannada/Hindi speech recognition and pronunciation.
- Full six-shipment historical Parquet download/replay.
- Cloud deployment, TLS, backup/restore drill, load test and penetration test.

Mocks and fixtures are labelled as such; they are not counted as external provider acceptance.
