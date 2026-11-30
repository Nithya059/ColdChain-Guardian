# ColdChain Guardian — Consolidated Engineering Release Report

**Release:** 0.2.2-critical-acceptance-tooling  
**Build date:** 2026-11-29  
**Production decision:** NO-GO until customer-specific acceptance evidence is collected  
**Automated tests:** 61 passed, 0 failed, 0 skipped

## What is included

- Existing FastAPI application and browser control room, preserved and extended.
- SQLAlchemy persistence, PostgreSQL Compose configuration, SQLite development/test support and Alembic migrations.
- Authentication, role checks, tenant isolation, login throttling, production weak-secret guard, security headers and readiness endpoint.
- Temperature ingestion, signed Tive/generic webhooks, stale-event rejection and incident rules.
- Persistent incident jobs, evidence-linked recommendations, human approval, recovery actions and notification outbox.
- Voice-first incident reporting with English/Hindi/Kannada selection, interim/final speech capture, playback, typed fallback and human confirmation.
- Dedicated real-device voice acceptance page at `/static/voice-acceptance.html`, including human scoring and JSON report export.
- Signed GPS ingestion, shipment location, facility registry, compatibility filtering and Google Routes server-side adapter.
- Credentialed acceptance runner for Tive API/webhook inventory, signed GPS receiver, live Google Routes request and backend route endpoint.
- Six-shipment historical dataset downloader with safe relative-replay timestamp mode, full replay importer, manifest/report generation and Windows combined runner.
- Batch CSV optimization: shipment timeline is evaluated once per import batch rather than rescanned for every inserted row.
- Threat model, security, API, deployment, backup/restore, integration and acceptance documentation.

## Verification evidence in this environment

- Pytest: 61 passed.
- Python compile checks: passed.
- JavaScript syntax checks: passed for main UI and voice acceptance page script.
- Fresh Alembic SQLite migration: passed.
- Legacy database adoption smoke test: passed.
- Production weak/default-secret guard: passed.
- Docker Compose YAML parse: passed.
- FastAPI health/readiness/static voice acceptance page: HTTP 200.
- Offline dataset downloader normalization test with mocked Parquet reader: passed; verified 10-minute interval preservation and relative timestamp semantics.
- Six-shipment replay workflow against a local running API fixture: 12 readings imported, six incidents detected.
- Signed GPS webhook round-trip against local API: passed with synthetic test point.
- Tive receiver signature/payload fixture tests: passed in the automated suite; optional acceptance runner can exercise a synthetic signed event.

## Not verified — do not interpret tooling as completed external acceptance

- **Tive live account:** no authorized client ID, client secret or account ID was available. Real tracker delivery to the public endpoint has not been observed. The new runner can authenticate and inspect webhook inventory once configured.
- **Real GPS fleet feed:** signed normalized endpoint has passed a synthetic round-trip, but no specific telematics vendor/model or authorized live vehicle feed was supplied. Vendor-specific field mapping remains customer-dependent.
- **Google Routes live request:** not executed because no Google API key/project/billing setup was configured. The new runner performs an actual `computeRoutes` request and backend route check when configured.
- **Real microphone and speaker acceptance:** not performed in this headless environment. The new page requires real browser, microphone and consenting English/Hindi/Kannada speakers.
- **Full historical six-split download/replay:** not performed because outbound DNS/network access to Hugging Face is blocked here. The downloader and replay runner are implemented; only mocked normalization and a local six-shipment fixture were executed.
- Browser E2E: Playwright navigation remains blocked by environment policy (`ERR_BLOCKED_BY_ADMINISTRATOR`).
- Docker image build, Compose startup and PostgreSQL runtime: not run because Docker CLI/Engine is unavailable in this build environment. A Windows script is included for the user's Docker Desktop.
- Cloud deployment, TLS, backup/restore drill and penetration test: not run.

## Required customer-side acceptance

Follow `docs/THREE_CRITICAL_ACCEPTANCE_TESTS.md`. Keep the Tive webhook delivery record, live Google Routes report, named fleet-provider event evidence, voice acceptance JSON and full dataset manifest/replay JSON with the release. A PASS for a synthetic webhook is not a physical-device test.

Do not use this build as the sole authority for food-safety decisions, shipment diversion, product release or disposal. Human approval and qualified quality review remain required.
