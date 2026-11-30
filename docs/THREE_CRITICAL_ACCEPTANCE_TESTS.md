# Three Critical Acceptance Tests — ColdChain Guardian

This release adds repeatable acceptance tooling for the three high-priority gaps. These checks intentionally distinguish a successful application-side integration test from proof that a real external device/provider is delivering production events.

## A. Tive live account and webhook

### What is implemented
- The receiver is `POST /api/webhooks/tive`.
- It validates the documented `X-Tive-Signature` timestamp and Base64 HMAC-SHA256 over `timestamp + '.' + raw_request_body`.
- It rejects stale signatures/events, validates the default Device Data Structure fields, requires an unambiguous `ShipmentId` mapping, and deduplicates events.
- When the documented `Location.Latitude` and `Location.Longitude` fields are present, it stores the same signed Tive event as a GPSReading against the mapped shipment vehicle, including `Location.Accuracy.Meters` when supplied. If Tive has no location fix for an event, temperature ingestion still works and no GPS position is fabricated.
- `scripts/live_provider_acceptance.py` authenticates against the Tive Public API and lists the configured account's webhooks.

### Required account-side setup
1. In the Tive organization API settings, an authorized account administrator creates client ID/secret credentials and associates the correct account.
2. Configure a public HTTPS deployment URL ending in `/api/webhooks/tive` in the Tive account's webhook settings.
3. Enable the tracker data stream and select the default Device Data Structure (or confirm the exact configured template against the receiver mapping).
4. Set `TIVE_WEBHOOK_SECRET` to the webhook's actual signature secret and map each app shipment's `provider_shipment_id` to the exact Tive `ShipmentId`.
5. Put `TIVE_CLIENT_ID`, `TIVE_CLIENT_SECRET`, `TIVE_ACCOUNT_ID`, `TIVE_WEBHOOK_URL` and `TIVE_WEBHOOK_SECRET` in the private server `.env` file. Never put them in browser JavaScript or commit `.env`.

### Test
Run `python scripts/live_provider_acceptance.py`. The Tive portion verifies live API authentication and reads webhook inventory. A PASS here proves account API access and webhook inventory access only. It does not prove that a physical tracker has emitted a measurement.

For the final device acceptance, use a real active Tive shipment/tracker and confirm all of the following:
- Tive shows a successful webhook delivery to the public endpoint.
- The application responds 2xx.
- The matching shipment receives a new `tive_webhook` reading with the correct device, temperature and event timestamp.
- When the tracker event includes coordinates, `/api/shipments/{id}/location` returns a fresh location with provider `tive` and the expected coordinate/accuracy values.
- Sending the same event again does not create a duplicate.
- An invalid signature is rejected.

Do not use a synthetic event as evidence of a physical tracker test.

## B. Live GPS/telematics and Google Routes

### GPS receiver contract
For GPS-enabled Tive trackers, prefer the same signed Tive device stream: the Tive adapter now reads `Location.Latitude`, `Location.Longitude` and `Location.Accuracy.Meters` and stores the position against the shipment's mapped vehicle. Tive documents these fields in its default Device Data Structure. For non-Tive fleet devices, the generic normalized receiver is `POST /api/webhooks/gps`. It requires `X-Webhook-Signature`, an HMAC-SHA256 hex digest over the exact raw JSON request body, and these fields:

```json
{
  "organization_id": "your-organization-id",
  "vehicle_id": "your-exact-vehicle-key",
  "device_id": "provider-device-id",
  "latitude": 12.9716,
  "longitude": 77.5946,
  "observed_at": "2026-11-29T10:00:00Z",
  "provider": "your-provider-name",
  "event_id": "unique-provider-event-id",
  "accuracy_m": 10,
  "speed_kph": 0
}
```

The coordinates above are illustrative only. A fleet vendor must map its real event fields into this normalized schema and sign the exact JSON bytes with the configured `WEBHOOK_SECRET`. The app validates coordinate ranges, freshness, duplicates and vehicle identity. It does not claim a real fleet provider is connected until that provider's actual event is observed.

### Test
`python scripts/live_provider_acceptance.py` sends one clearly labelled synthetic GPS event to the running application and reads the location back. This validates the signed generic app endpoint, not the upstream vendor feed. The optional synthetic Tive receiver check also verifies that Tive `Location` coordinates are stored with its temperature event.

To finish the real GPS integration, the specific fleet telematics vendor/model and its webhook/API documentation are required. The current generic receiver is ready for an adapter, but no vendor can be truthfully named or tested without that information and authorized access.

### Google Routes live request
Enable Routes API and billing in the Google Cloud project, create a server-only API key restricted to the Routes API and server egress IP, and set `GOOGLE_MAPS_API_KEY`. Add approved non-sensitive test origin/destination coordinates as `ROUTE_ORIGIN_LAT`, `ROUTE_ORIGIN_LNG`, `ROUTE_DEST_LAT`, `ROUTE_DEST_LNG` in `.env`.

Run `python scripts/live_provider_acceptance.py`. A Google PASS means a real `computeRoutes` request returned a route with distance and duration. The application route endpoint additionally requires a fresh GPS location, a compatible registered facility, and the signed GPS integration to have populated the database. Route estimates are not guarantees and do not authorize diversion.

## C. Real microphone and Kannada/Hindi/English speaker acceptance

Open `https://your-deployment/static/voice-acceptance.html` (or `http://localhost:8000/static/voice-acceptance.html` for local testing). Use a current browser with microphone permission and a secure context for remote access.

For each of English (India), Hindi (India) and Kannada (India):
1. A real speaker reads the displayed phrase at a natural pace while stationary.
2. Start and stop microphone recognition.
3. Compare the raw recognized transcript with the spoken meaning. Do not mark pass merely because a transcript exists.
4. Play the synthesized phrase and have a second listener assess intelligibility and pronunciation.
5. Mark all three acceptance criteria and record device, browser, microphone, accent and noise conditions.
6. Export `coldchain-voice-acceptance.json` and retain it with release evidence.

The page does not record or upload audio. Browser speech services, available installed voices, language coverage, network policies, microphones and speaker accents vary. The application cannot certify language accuracy without the actual device and speakers. Never use the UI while driving; a driver should report only when safely stopped or use an approved hands-free process.

## D. Full historical six-shipment download and replay

The public Hugging Face release has six shipment splits S1–S6, 14,398 source rows, nine sensor channels and 10-minute aligned readings. It is licensed CC BY 4.0. It is historical research data, not live telemetry, and its rule labels are study-specific.

### Timestamp handling
The displayed timestamps do not provide explicit timezone metadata. The downloader therefore defaults to `relative-replay`: it anchors each shipment to a synthetic UTC start and preserves the elapsed intervals within that shipment. It does not pretend that the synthetic anchor is the original wall-clock timestamp. If absolute wall-clock timestamps are required, supply verified per-shipment IANA timezones and use `--timestamp-mode absolute --timezone-map <file>`.

### Download and validate
```powershell
python -m pip install -r requirements.txt -r requirements-dataset.txt
python scripts/download_strawberry_truck_dataset.py --timestamp-mode relative-replay
python scripts/replay_strawberry_dataset.py --dry-run
```

### Replay through the running application
Ensure the app is running and `.env` contains the same `ADMIN_EMAIL` and `ADMIN_PASSWORD` used by the app, then:

```powershell
python scripts/replay_strawberry_dataset.py
```

The script creates six explicitly named `HIST-S1` through `HIST-S6` replay shipments (with a unique run suffix), imports each normalized multi-sensor CSV in chunks, checks row-level import errors, and writes `data/strawberry_truck/replay-report-<run-id>.json`. It uses 0–4 °C and 30 minutes as research replay defaults; override them for a different experiment. These values are not universal food-safety rules. The script never labels replay readings as live sensor readings.

## Combined acceptance runner

On Windows PowerShell, with Docker Desktop running and the application already started:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run-critical-acceptance.ps1
```

The combined runner downloads and replays all six shipments, runs credentialed Tive/GPS/Google checks, and opens the voice acceptance page for manual real-speaker testing. It stops on errors. Keep its JSON reports with the release.

## What still requires customer-specific inputs
- Tive: account credentials, account ID, webhook URL/secret, real tracker and shipment mapping.
- GPS: exact telematics provider/model and its event/API specification, plus authorized test vehicle feed.
- Google: enabled Routes API, billing, restricted server key and approved test coordinates.
- Voice: actual browser/device/microphone and consenting English, Hindi and Kannada speakers.
- Historical data: outbound internet access to Hugging Face and successful execution of the download/replay scripts.

No honest engineering process can mark those external acceptance checks complete before those inputs and observations exist.
