# Known Limitations

- No Tive account or live sensor hardware feed was available during this build.
- SMS and WhatsApp are intentionally excluded. Email and phone-call provider delivery are not implemented; the existing generic notification webhook can forward events to an operations endpoint.
- GPS ingestion is implemented as a signed provider adapter, but no fleet telematics account was connected.
- Facility records are operator-managed; the software does not discover real facilities or independently verify their capacity.
- Facility proximity is a straight-line estimate. Road route/ETA requires a configured Google Routes API key.
- Google Routes behavior was tested with a mocked response, not a paid/live provider request.
- Browser voice uses browser-native speech APIs; Kannada/Hindi recognition and TTS quality are device/browser dependent and were not tested with real speakers.
- No raw audio retention is implemented, but transcript retention/deletion policies still need production controls.
- No ML model is trained. Deterministic incident rules are the operational baseline; historical research labels are not verified spoilage outcomes.
- Only the 42-row public strawberry preview excerpt is included and tested. The full six-shipment Parquet dataset was not downloaded/replayed.
- The current worker runs inside the FastAPI process. Use a dedicated queue/worker and distributed coordination before scaling multiple app replicas.
- Login rate limiting is process-local; use Redis or an ingress limiter for multi-instance production.
- No complete user/organization administration, password reset, token revocation, refresh-token rotation or full permission management.
- PostgreSQL/Docker deployment, browser automation, mobile device microphone and cloud deployment were not verified in this environment.
- Audit events are ordinary database rows, not immutable/WORM storage.
- No food-safety certification or automated product-release decision is provided.

## Critical external acceptance still required
The latest release includes runnable acceptance tooling for Tive, GPS, Google Routes, real-device voice and all six historical dataset splits. This does not mean external acceptance has already occurred. No Tive account credentials, Google Maps key/billing project, named GPS telematics provider, real microphone/speakers or outbound dataset network were available in the build environment. See `docs/THREE_CRITICAL_ACCEPTANCE_TESTS.md` and retain its generated JSON reports as evidence.
