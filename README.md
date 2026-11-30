# ColdChain Guardian — evidence-linked incident and recovery platform

Software-only deployment. It can run without your own hardware and accept **real historical measurements** via CSV, actual operator measurements, or authenticated provider/gateway webhooks. It does not manufacture live temperature data.

## What works in this codebase
- FastAPI application and responsive browser control-room UI.
- PostgreSQL in Docker Compose; SQLite can be used for local tests.
- Shipment configuration and per-shipment temperature thresholds.
- CSV historical-data import with source attribution, validation, duplicate handling and original observation timestamps.
- Operator measurement entry (must be an actual measurement).
- HMAC-SHA256 authenticated generic JSON webhook and a Tive Device Data Structure webhook receiver with `X-Tive-Signature` verification.
- Duration-based excursion detection, one active incident per continuing breach, return-to-range state (not food-safety clearance).
- Voice-first incident reporting: English (`en-IN`), Hindi (`hi-IN`) and Kannada (`kn-IN`) browser speech input where supported, interim/final transcript capture, start/stop controls, spoken transcript playback, spoken confirmation reminders, typed fallback, rule-based extraction and human confirmation/correction.
- Recovery action assignment and completion requiring evidence.
- Audit events and analytics.
- Tenant-scoped authenticated APIs and signed bearer tokens.
- Persistent autonomous incident jobs, background worker, evidence-linked deterministic recommendations, approval/rejection workflow, retry/dead-letter job states, and a control-room agent view.
- Multi-sensor timestamp aggregation so nine probes at one time are treated as one time point rather than nine elapsed time steps.

## Important limitations (do not overclaim)
- The Tive receiver is implemented against Tive's documented default Device Data Structure and signature scheme. It is ready for configuration, but it is NOT connected to a Tive customer account in this environment. A real end-to-end provider test requires an authorized Tive account, its webhook `secretKey`, a deployed HTTPS endpoint, account webhook configuration, and a shipment-to-Tive `ShipmentId` mapping. Controlant and Webfleet adapters are not implemented.
- No universal public feed exposes live temperature of arbitrary trucks. Live monitoring needs a real, authorized provider account and already-installed tracker/logger; this product does not require you to buy your own sensor hardware.
- GPS webhook ingestion, shipment location lookup, facility recommendations and a Google Routes API adapter are included. They require authorized fleet telemetry and a configured Google Cloud Routes API key for live operation.
- SMS and WhatsApp delivery are intentionally excluded. The app includes a generic notification webhook/outbox adapter for an operations endpoint; it is not an email provider.
- Browser speech recognition depends on browser support and may use a browser/vendor service; microphone permissions, installed language models/voices and network conditions matter. The app stores transcript text, not raw audio. Kannada/Hindi recognition must be acceptance-tested with the intended devices and speakers.
- The primary historical transport dataset is the six-shipment strawberry dataset derived from Abdella et al. (2021); its download/normalization script is provided. The full Parquet dataset could not be downloaded in this build environment because outbound DNS/network access is unavailable, and the upstream timestamps do not provide a verified per-shipment timezone mapping in the included files. A full real-dataset replay is therefore not claimed. See DATASET.md.
- This is a tested hackathon/early-pilot foundation, not certified production food-safety software. A production deployment needs security review, backups, monitoring, rate limiting, migrations, privacy review, and vendor-specific integration testing.

## Run with Docker (Windows / Mac / Linux)
1. Install and start Docker Desktop (Windows/macOS) or Docker Engine + Compose (Linux).
2. Copy `.env.example` to `.env`.
3. Replace every secret/default password in `.env` with unique random values.
4. In this directory run:

```bash
docker compose up --build
```

5. Open http://localhost:8000
6. Sign in using the ADMIN_EMAIL and ADMIN_PASSWORD values from `.env`.
7. API docs: http://localhost:8000/docs ; health: http://localhost:8000/health.

The app and database start together. PostgreSQL data persists in the `postgres_data` Docker volume. The Windows helper `scripts/verify-docker.ps1` runs the local tests, validates Compose, builds/starts the stack, checks `/health` and `/ready`, and opens the browser for a manual voice/microphone acceptance check. To stop: `docker compose down`. Do NOT run `docker compose down -v` unless you intend to delete the database volume.

## Run locally on Windows without Docker
Double-click `start-local-windows.bat`. It creates a Python virtual environment, installs dependencies, generates private local credentials in `LOCAL_LOGIN.txt`, and starts the app using SQLite. Open http://127.0.0.1:8000. This mode is for local development and does not provide PostgreSQL deployment characteristics.

## Run locally without Docker
Requires Python 3.12+.

```bash
python -m venv .venv
# Windows PowerShell: .venv\\Scripts\\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

The default local database is `./coldchain.db`. Change the admin password using environment variables before any network exposure.

## Download the historical strawberry truck dataset

Install the optional Parquet reader with `python -m pip install -r requirements-dataset.txt`. Copy `data/strawberry_timezone_map.example.json` to `data/strawberry_timezone_map.json`, fill in the verified IANA timezone for each shipment, then run:

```powershell
python scripts/download_strawberry_truck_dataset.py --timezone-map data/strawberry_timezone_map.json
```

This downloads the six real historical shipment splits and writes one normalized CSV per shipment plus a manifest containing source hashes and row counts. The dataset is CC BY 4.0 and derived from Abdella et al. (2021). It is historical, not live. Read DATASET.md before importing; do not guess the per-shipment timezone or treat research risk labels as food-safety clearance.

The older optional Zenodo cold-storage-room importer remains available as `python scripts/download_zenodo_dataset.py`, but that data is not truck telemetry.

## Tive live webhook integration

The receiver at `POST /api/webhooks/tive` accepts Tive's documented default Device Data Structure and validates the `X-Tive-Signature` HMAC-SHA256 signature using the Tive webhook secret. It maps `ShipmentId` to the shipment's `provider_shipment_id`, ingests `Temperature.Celsius` (or `ProbeTemperature.Celsius` if the primary field is absent), and de-duplicates device/time events.

1. Deploy the app at a public HTTPS address.
2. Set `TIVE_WEBHOOK_SECRET` to the `secretKey` for the Tive webhook in your protected `.env`.
3. Create the local shipment with `provider_shipment_id` equal to the Tive `ShipmentId`.
4. In the Tive platform, an account administrator creates a webhook for **All Shipment Events** or **All Tracker Data Streams**, pointing to `https://YOUR-DOMAIN/api/webhooks/tive`. Keep the default JSON Device Data Structure and enable Tive webhook signing.
5. Use Tive's webhook test function, then verify that a genuine measurement appears in the shipment readings and agent audit history.

Tive documents at-least-once delivery and out-of-order records; the receiver uses a stable device/time event key and the incident engine evaluates readings by observed timestamp. This code's signature and payload handling are covered by automated tests using a documented-shape fixture, not by a live Tive account test. Do not claim a live Tive connection until step 5 succeeds with actual account events.

## Live provider/gateway integration contract

POST JSON to `/api/webhooks/readings` with `X-Webhook-Signature` equal to lowercase hex HMAC-SHA256 of the exact raw request body using `WEBHOOK_SECRET`.

```json
{
  "organization_id": "your-org-id",
  "shipment_code": "YOUR-SHIPMENT-CODE",
  "temperature_c": 5.8,
  "observed_at": "2026-11-28T12:00:00Z",
  "device_id": "logger-123",
  "event_id": "unique-provider-event-id"
}
```

The sample above is an API contract example, not a real reading. Configure your authorized provider or gateway to map its genuine event fields to this contract. Use a unique stable event ID to make retries idempotent. The webhook rejects unsigned events. In production, provision a distinct secret per integration/tenant and add IP allowlists or mTLS if supported.

## Test

```bash
pytest -q
```

Tests use isolated temporary SQLite databases. They include a 42-reading excerpt from the published strawberry truck dataset and explicitly synthetic fixtures shaped like provider events. They validate backend behavior, including Tive signature verification logic, but do not prove a live Tive account connection or full historical Parquet replay. Browser automation and Docker deployment tests must be run in an environment with Docker and a browser runtime.


## New engineering capabilities in release 0.2.0

### Security and roles
Sensitive write operations and recommendation approvals enforce server-side roles. Login attempts are throttled per process. Production mode refuses weak/default secrets. Basic security headers, a 12 MB request limit and `/ready` endpoint are included. This is not a complete enterprise IAM implementation; see `docs/SECURITY.md` and `docs/KNOWN_LIMITATIONS.md`.

### Database migrations
Alembic is now included. For a fresh database:

```bash
python scripts/migrate.py
```

The helper applies the baseline migration to a fresh database. For a pre-Alembic database it first runs the existing additive schema bootstrap and stamps the baseline. Back up existing databases before migration. The app's startup schema check remains for local compatibility.

### GPS and facilities
- `POST /api/webhooks/gps` accepts normalized GPS events signed with `X-Webhook-Signature` using HMAC-SHA256 over the exact raw JSON body and `WEBHOOK_SECRET`.
- `GET /api/shipments/{id}/location` returns the latest organization-scoped GPS point and freshness.
- `POST /api/facilities` and `GET /api/facilities` maintain organization-scoped facilities with source and verification metadata.
- `GET /api/shipments/{id}/facility-recommendations` ranks product/temperature-compatible facilities by straight-line distance from a fresh GPS point. It does not claim a road route, current capacity or confirmed availability.

Example signed GPS payload:

```json
{
  "organization_id": "your-org-id",
  "vehicle_id": "TRUCK-001",
  "device_id": "telematics-device-01",
  "latitude": 13.34,
  "longitude": 77.10,
  "observed_at": "2026-11-29T12:00:00Z",
  "provider": "your-authorized-provider",
  "event_id": "provider-unique-event-id",
  "accuracy_m": 10,
  "speed_kph": 0
}
```

The example is an API contract, not a real vehicle location. Use only authorized telematics feeds.

### Road routing
Set `GOOGLE_MAPS_API_KEY` in the backend environment to enable:

`GET /api/shipments/{shipment_id}/facility-routes/{facility_id}`

The backend calls Google's Routes API over HTTPS and returns an explicitly estimated driving distance/duration. Keep the key server-side and restrict it to the Routes API and your server. Google requires an enabled Cloud project and billing for normal Routes API use; see [official setup](https://developers.google.com/maps/documentation/routes/get-api-key) and [usage/billing](https://developers.google.com/maps/documentation/routes/usage-and-billing). The adapter was tested with a mocked response only; no live paid request was made.

### Voice language options
The incident screen provides English (`en-IN`), Hindi (`hi-IN`) and Kannada (`kn-IN`) voice input options, start/stop capture, interim/final transcript display, transcript playback and spoken confirmation reminders. Actual support and recognition quality depend on the browser/device/provider. This is not a validated production STT/TTS service and does not claim reliable Kannada/Hindi transcription until tested with real speakers, accents and noise. Drivers must not interact with the screen while driving. The upgraded voice interface is not a validated production STT/TTS service; real-device speaker acceptance is required.

### Verification performed for this build
- `python -m pytest -q`: 61 passed, 0 failed, 0 skipped.
- `node --check web/app.js`: passed.
- Python compile checks: passed.
- Alembic fresh SQLite migration smoke test: passed.
- A Playwright browser E2E attempt was blocked by the environment's Chromium administrator policy. No browser E2E pass is claimed.
- Docker is not installed in the build environment. No Docker build, PostgreSQL startup or deployment pass is claimed.
- No live Tive, telematics or Google Routes account was configured. SMS and WhatsApp are intentionally out of scope. No external email or voice-call provider is included.

See `docs/INTEGRATION_STATUS.md`, `docs/SECURITY_TEST_REPORT.md` and `docs/PRODUCTION_READINESS_REPORT.md` for evidence and remaining blockers.

## Autonomous agent and API overview
The app process starts a persistent polling worker. An excursion creates a durable `investigate_incident` job; the worker creates an evidence-linked recommendation and leaves it pending for human approval. It also writes a durable notification outbox event. Set `NOTIFICATION_WEBHOOK_URL` (HTTPS; localhost is allowed for development) and optionally `NOTIFICATION_WEBHOOK_TOKEN` to deliver alerts to your control-room integration. Without an endpoint, notifications are explicitly marked `blocked_configuration`, never falsely marked sent. Delivery retries up to five times with backoff. Job and notification states are visible through `GET /api/agent/status`, `/api/agent/jobs`, `/api/agent/recommendations`, and `/api/agent/notifications`. Approve/reject with `PATCH /api/agent/recommendations/{id}`. `POST /api/agent/run-once` is an authenticated diagnostic trigger. The agent does not autonomously clear food, dispatch a vehicle, or claim a corrective action was completed. The worker is embedded in the single app process; use a dedicated externally managed worker/queue and database row locking before horizontally scaling multiple app instances.

- `POST /api/auth/login`, `GET /api/me`
- `POST/GET /api/shipments`
- `POST/GET /api/shipments/{id}/readings`
- `POST /api/import/csv?shipment_id={id}`
- `GET /api/incidents`
- `POST /api/incidents/{id}/voice-reports`
- `POST /api/voice-reports/{id}/confirm`
- `POST /api/incidents/{id}/actions`, `PATCH /api/actions/{id}`
- `GET /api/incidents/{id}/timeline`
- `POST /api/webhooks/readings` (generic signed webhook), `POST /api/webhooks/tive` (Tive signed webhook)
- `GET /api/agent/status`, `/api/agent/jobs`, `/api/agent/recommendations`; `PATCH /api/agent/recommendations/{id}`
- `GET /api/audit`, `GET /api/analytics`, `GET /api/data-sources`

## License
Project code: MIT. Third-party datasets retain their own licenses; see DATASET.md.

## Easiest Windows startup (no code editing)
Double-click `start-windows.bat` after installing and starting Docker Desktop. On first run it generates random local secrets, writes the sign-in credentials to `LOCAL_LOGIN.txt`, and runs Docker Compose. Keep `.env` and `LOCAL_LOGIN.txt` private; never commit them to GitHub. When the containers are ready, open http://localhost:8000. Stop the running app with Ctrl+C in the terminal; use `docker compose down` to stop containers while retaining the database volume.


## Critical external acceptance tests (Tive, GPS, Google Routes, voice, full dataset)

See [`docs/THREE_CRITICAL_ACCEPTANCE_TESTS.md`](docs/THREE_CRITICAL_ACCEPTANCE_TESTS.md) for the complete runbook. New tooling: `scripts/live_provider_acceptance.py`, `scripts/replay_strawberry_dataset.py`, `scripts/run-critical-acceptance.ps1`, and the real-device test page at `/static/voice-acceptance.html`. The historical dataset downloader defaults to relative replay timestamps so it preserves elapsed intervals without inventing original timezones.
