# ColdChain Guardian — automated test report

Execution date: 2026-11-29 (UTC)  
Runtime: Python 3.13.5  
Command: `python -m pytest -q`

Result: **61 passed, 0 failed, 0 skipped**.

Coverage includes authentication, tenant isolation, shipment CRUD, validation, CSV import/idempotency and batch timeline evaluation, excursion duration, multi-sensor timestamp grouping, incident recovery semantics, voice report extraction/confirmation, recovery action evidence, generic HMAC webhook, Tive documented payload/signature verification, duplicate delivery and Tive Location-to-GPS persistence, GPS signature/coordinate/freshness/idempotency, facilities, Google Routes adapter behavior using a mocked provider response, autonomous background worker, evidence-linked recommendations, human approval, notification outbox, migrations, and import of the published strawberry dataset preview excerpt.

## Additional checks

- `python -m py_compile app/main.py scripts/*.py`: passed.
- `node --check web/app.js`: passed.
- Extracted JavaScript in `web/voice-acceptance.html` and ran `node --check`: passed.
- FastAPI health and voice acceptance static page: HTTP 200.
- Offline downloader normalization with a mocked Parquet reader: passed; output had 16 readings from two rows with a preserved 10-minute interval.
- Six-shipment replay CLI dry-run: passed on a six-file fixture.
- Six-shipment replay through a local running API: passed on a synthetic fixture (12 readings imported, six incidents created).
- Signed GPS webhook round-trip against local API: passed using an explicitly synthetic point.
- Tive webhook fixture with Location latitude/longitude and accuracy: passed; temperature and GPS persisted together.
- Tive receiver payload/signature fixture tests: passed; optional synthetic receiver smoke test is included.
- Docker CLI check: unavailable in this build environment.

## External acceptance not completed

- Tive API authentication and physical tracker event delivery: no authorized account credentials or tracker event available.
- GPS fleet feed: no named provider/model or live device feed available; synthetic signed receiver round-trip is not proof of vendor integration.
- Google Routes live API and backend route call: no API key/project/billing setup available; mocked backend test passed.
- Real microphone, speech recognition and playback acceptance: no physical microphone/speaker/browser session available.
- Full six-shipment Parquet download/replay: outbound DNS/network to Hugging Face is blocked. The full downloader/replay workflow is packaged, but no full-data result is claimed.
- Playwright browser E2E: blocked by environment Chromium policy.
- Docker image build and PostgreSQL runtime: not executed because Docker CLI/Engine is unavailable here.

The public preview excerpt is real historical data. Other automated fixtures are synthetic and are used only to validate application behavior. See `docs/THREE_CRITICAL_ACCEPTANCE_TESTS.md` for exact customer-side acceptance steps and required evidence.
