# Integration Status

| Integration | Code status | Evidence in this release | Remaining external requirement |
|---|---|---|---|
| Tive temperature webhook | Adapter present | Fixture signature/payload tests pass | Authorized Tive account, webhook secret, public HTTPS endpoint, provider-side event delivery |
| Generic temperature webhook | Adapter present | HMAC and ingestion tests | Authorized provider/gateway mapping and secret provisioning |
| GPS webhook | New adapter present | HMAC, coordinate, timestamp, idempotency tests | Authorized telematics provider feed and stable vehicle mapping |
| Facility registry | New organization-scoped API | CRUD/recommendation tests | Real facility records, source and current verification |
| Google Routes API | Backend adapter present | Request/response behavior tested with a mocked provider response | Google Cloud project, Routes API enabled, billing, restricted server-side key and live route acceptance |
| Browser speech input | Web Speech API with start/stop, interim/final transcript capture, status/error feedback and typed fallback | JavaScript syntax checked; Playwright navigation blocked by environment policy; no live microphone test | Supported browser, microphone permission and language quality acceptance test |
| Kannada/Hindi voice | Language selection, editable transcript and SpeechSynthesis voice matching | No real-speaker recognition or pronunciation acceptance test | Browser/device language support and real accent/noise acceptance |
| Browser text-to-speech | SpeechSynthesis playback of transcript and confirmation prompts | JavaScript syntax checked; no device voice acceptance test | Device voice availability and pronunciation validation |
| Notification webhook | Outbox sender present | Local HTTP receiver tests pass | Deployed HTTPS receiver and genuine callback/delivery evidence |
| SMS/WhatsApp | Intentionally excluded from scope | Not implemented | None required |
| Email/voice-call provider | Not included; generic operations webhook/outbox is available | Local webhook receiver tests pass | Add a provider adapter only if later required |
| Full historical strawberry dataset | Downloader and preview importer present | 42-row published preview is covered by tests | Verified timezone map and internet-enabled six-shipment download/replay |
| PostgreSQL | Compose config, psycopg and Alembic migration path present | Not run here; Docker CLI/Engine unavailable | Run `scripts/verify-docker.ps1` with Docker Desktop to build, migrate, start and health-check PostgreSQL/API locally |
| Cloud deployment | Not performed | None | Cloud account, domain, TLS, managed DB, secrets and staging acceptance |

SMS and WhatsApp are intentionally out of scope. Email and voice-call provider adapters are not included; the generic notification webhook/outbox can integrate with an operations endpoint.

## Google Routes provider notes
The Google Routes API uses the HTTPS `routes.googleapis.com/directions/v2:computeRoutes` endpoint. The integration is server-side and requires a restricted API key or OAuth token. Google documents project/API enablement and billing requirements; see official setup and billing documentation linked in the project README.

## Tive provider notes
The Tive adapter follows the documented `X-Tive-Signature` timestamp/HMAC-SHA256/Base64 shape and the default Device Data Structure fields. This is fixture-verified, not a live account verification.

## Critical acceptance tooling added in release 0.2.2

- `scripts/live_provider_acceptance.py`: credentialed Tive API authentication + webhook inventory, optional synthetic Tive-format receiver round-trip (temperature + GPS location), signed generic GPS webhook round-trip, direct live Google Routes request, and live app-to-Google route endpoint verification using synthetic test coordinates. It deliberately labels synthetic GPS/Tive payloads as synthetic; these do not count as physical-device acceptance.
- `web/voice-acceptance.html`: real browser microphone and speech synthesis acceptance for English (India), Hindi (India) and Kannada (India), with human transcript/intelligibility scoring and JSON export. No audio recording is retained.
- `scripts/download_strawberry_truck_dataset.py`: all six shipment splits with `relative-replay` default. This mode preserves within-shipment elapsed intervals using a synthetic UTC anchor and does not invent the original timezone.
- `scripts/replay_strawberry_dataset.py`: imports all six normalized CSVs into separately named historical replay shipments, chunks uploads, verifies row errors and writes a JSON replay report.
- `scripts/run-critical-acceptance.ps1`: combined Windows acceptance runner.
- CSV ingestion now evaluates the complete timeline once per batch rather than rescanning the growing timeline for each row; live individual events still evaluate immediately.

### Acceptance execution status in this build environment

- Full six-file download: **not executed**; outbound DNS/network resolution to Hugging Face is blocked in this environment. Downloader normalization was verified offline with a mocked Parquet reader, including preservation of a 10-minute interval.
- Six-shipment replay: **workflow tested against a local running API using a six-shipment fixture (12 readings, six incidents)**; this is not the full published dataset replay.
- Tive live account authentication: **blocked** because no authorized client ID, client secret or account ID was configured here.
- Physical Tive tracker delivery: **not verified**; requires an active tracker shipment and successful provider delivery evidence.
- GPS normalized endpoint: **signed synthetic round-trip passed against a local running API**. Tive webhook GPS extraction is implemented and covered by the Tive fixture test; a real Tive location fix has not yet been observed. A non-Tive telematics feed is not configured.
- Google Routes live request: **not executed** because no Google API key/billing project was configured here. The credentialed runner now performs a real request when configured.
- Real microphone / speaker tests: **not executed** in this headless environment. The browser acceptance page is included for actual device testing.
- Backend suite after batch optimization and acceptance tooling: **61 passed**.
