# Verification rerun — release 0.2.1-voice-engineering

Date: 2026-11-29

- `python -m pytest -q`: **61 passed, 0 failed, 0 skipped**.
- `node --check web/app.js`: passed.
- `python -m compileall -q app scripts migrations`: passed.
- Docker Compose YAML parse: passed.
- Fresh Alembic SQLite migration: passed; expected shipment, GPS, facility and voice-report tables present.
- Playwright login/dashboard smoke test: attempted; browser navigation was blocked by `ERR_BLOCKED_BY_ADMINISTRATOR`.
- Docker image / PostgreSQL runtime: not run because Docker CLI/Engine is not installed in this build environment.
- Full strawberry six-shipment Parquet download: not run because outbound DNS/network access is unavailable and verified source timezone metadata is not available in the included files.
- Real Tive, fleet GPS, Google Routes, microphone, Kannada/Hindi speaker and TTS acceptance: not run; requires provider accounts/devices and/or external credentials.

Windows Docker Desktop acceptance is provided by `scripts/verify-docker.ps1`. Voice acceptance steps are in `docs/VOICE_AND_PRIVACY.md`.
