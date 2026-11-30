# Release Notes — ColdChain Guardian Engineering Build

## Version
`0.2.1-voice-engineering`

## Changes
- Preserved existing FastAPI/SQLAlchemy application and browser UI.
- Added server-side role checks for sensitive operations and approvals.
- Added process-local login attempt throttling.
- Added production-mode rejection of development/default secrets.
- Added request size guard and security response headers.
- Added `/ready` readiness endpoint.
- Added Alembic migration baseline and migration helper for fresh/legacy databases.
- Added organization-scoped GPS readings and signed `/api/webhooks/gps`.
- Added GPS freshness endpoint for shipments.
- Added organization-scoped facility registry with source/verification metadata.
- Added product/temperature compatibility filtering for facility recommendations.
- Added Google Routes API server-side adapter; API key never enters the frontend.
- Upgraded voice UX: English/Hindi/Kannada language choices, start/stop microphone capture, interim/final transcript handling, actionable permission/service errors, transcript playback with matching installed voice selection, spoken confirmation reminder and typed fallback.
- Added tests for GPS, facilities, routing adapter, source spoofing and role authorization.
- Added Windows Docker Desktop verification script for test run, Compose validation, image build, PostgreSQL/API startup and health/readiness checks.
- Clarified that SMS and WhatsApp are intentionally out of scope.

## Verification
- Automated suite: 61 passed.
- JavaScript syntax check: passed.
- Python compile checks: passed.
- Alembic fresh SQLite migration smoke test: passed.
- ZIP integrity: verified during final packaging.
- Docker/PostgreSQL/browser E2E/live provider integration: not verified.

## Compatibility
Existing SQLite development and PostgreSQL Compose paths are retained. Existing pre-Alembic databases are detected by `scripts/migrate.py`, bootstrapped additively and stamped at the baseline after backup.
