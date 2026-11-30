# Changelog

## 0.2.1-voice-engineering — 2026-11-29

- Upgraded voice-first incident reporting with start/stop microphone capture, interim/final transcript handling, actionable speech errors, transcript playback and installed-language voice matching.
- Added Windows Docker Desktop verification script for tests, Compose validation, PostgreSQL/API startup and health/readiness checks.
- Explicitly excluded SMS and WhatsApp; retained the generic operations notification webhook/outbox.
- Final automated test suite: 61 passed, 0 failed, 0 skipped.

## 0.2.0-engineering — 2026-11-29

- Preserved the original FastAPI, SQLAlchemy and browser application.
- Added role checks to sensitive create/update/approval operations.
- Added process-local login throttling, production secret checks, request size guard and basic security headers.
- Added `/ready` endpoint.
- Added Alembic baseline migration and fresh/legacy migration helper.
- Added signed GPS ingestion, location freshness and idempotency.
- Added organization-scoped facility registry and compatibility-aware facility suggestions.
- Added backend Google Routes API adapter with explicit estimate labeling.
- Added English/Hindi/Kannada browser voice language selection and browser speech synthesis reminder.
- Added expanded tests and security/integration/deployment/backup/privacy documentation.

## 0.1.0 — Original uploaded build

- FastAPI shipment, temperature reading, CSV import and incident detection.
- Tive/generic signed webhook ingestion.
- Deterministic in-process incident investigation worker and human approval queue.
- Browser control room and transcript-based driver report workflow.

## 0.2.2 — Critical acceptance tooling and historical batch performance
- Added credentialed Tive API/webhook inventory and live Google Routes acceptance runner.
- Added signed GPS round-trip and backend route endpoint checks using clearly labelled synthetic test points.
- Added optional signed Tive-format receiver smoke test; it is not represented as a physical tracker test.
- Added real-device voice acceptance page for English, Hindi and Kannada with human scoring and JSON export.
- Updated six-shipment downloader to default to relative replay timestamps when source timezone metadata is absent; absolute timestamps still require verified per-shipment IANA zones.
- Added six-shipment replay/import tool and combined Windows PowerShell runner.
- Optimized batch CSV ingestion to evaluate a full shipment timeline once per batch.
- Verified: 61 automated tests, offline downloader normalization, six-shipment API replay fixture (12 readings / six incidents), synthetic GPS endpoint round-trip, and voice QA page delivery. Real provider credentials, physical device acceptance, full internet dataset download and real microphone acceptance remain environment-dependent and are not claimed as completed.
