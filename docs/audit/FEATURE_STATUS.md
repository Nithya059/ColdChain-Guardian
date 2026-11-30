# Feature Status — Updated Engineering Tree

| Feature | Current classification | Evidence / limitation |
|---|---|---|
| FastAPI and browser control room | IMPLEMENTED AND TESTED | API suite passes; browser E2E blocked by Chromium policy. |
| Shipment management and CSV import | IMPLEMENTED AND TESTED | API tests and 42-row historical preview test. |
| Temperature ingestion and incident rules | IMPLEMENTED AND TESTED | Deterministic rule tests; full provider data not connected. |
| Generic signed temperature webhook | IMPLEMENTED AND TESTED | HMAC and freshness tests; real gateway not connected. |
| Tive adapter | IMPLEMENTED, FIXTURE-TESTED; LIVE UNVERIFIED | Uses official Tive webhook signature/data shape; real account event required. |
| Persistent agent job and recommendation | PARTIALLY IMPLEMENTED | In-process polling worker; deterministic recommendation; no modular multi-agent architecture or distributed queue. |
| Human approval | PARTIALLY IMPLEMENTED | Role-gated recommendation approve/reject; no separate approval entity or full RBAC admin. |
| Recovery action evidence | IMPLEMENTED AND TESTED | Completion requires evidence text; no field/photo evidence workflow. |
| Incident lifecycle and verification | PARTIALLY IMPLEMENTED | Existing open/recovered states; full requested state machine and quality closure not complete. |
| Voice transcript parsing | PARTIALLY IMPLEMENTED | Rule-based transcript extraction. |
| English/Hindi/Kannada browser voice selection | IMPLEMENTED, DEVICE-DEPENDENT; NOT ACCEPTANCE-TESTED | Browser SpeechRecognition with interim/final capture and SpeechSynthesis playback; device-dependent, no hosted speech provider. |
| Offline voice drafts/sync | MISSING | No offline encrypted queue. |
| Signed GPS ingestion | IMPLEMENTED AND AUTOMATED-TESTED; REAL FEED UNVERIFIED | GPS HMAC endpoint, coordinates, timestamp, idempotency. |
| GPS location freshness | IMPLEMENTED AND TESTED | Organization/vehicle-scoped latest reading and freshness. |
| Facility registry | IMPLEMENTED AND TESTED | Operator-managed facility records with source and verification metadata. |
| Facility recommendation | PARTIALLY IMPLEMENTED | Product/temperature compatibility and straight-line distance; no discovery or live capacity verification. |
| Google Routes adapter | IMPLEMENTED, MOCK-TESTED; LIVE UNVERIFIED | Requires backend API key, billing and provider acceptance. |
| Notification webhook outbox | IMPLEMENTED AND TESTED LOCALLY | Local HTTP receiver tests; no external delivery acceptance. |
| SMS/WhatsApp | INTENTIONALLY OUT OF SCOPE | User does not require these channels. |
| Email/voice-call providers | NOT IMPLEMENTED | Generic notification webhook/outbox exists; no email/telephony provider adapter. |
| Historical strawberry dataset | PARTIALLY IMPLEMENTED | 42-row public preview excerpt imported/tested; full six-shipment Parquet not downloaded. |
| ML anomaly/prediction | MISSING | Deterministic rules only; no trained/evaluated model. |
| Server-side role checks | PARTIALLY IMPLEMENTED | Sensitive operations/approval restricted; no full role/permission administration. |
| Login rate limiting | PARTIALLY IMPLEMENTED | Process-local only; distributed limiter needed for multiple replicas. |
| Alembic migration baseline | IMPLEMENTED AND SQLITE-TESTED | Fresh migration and legacy adoption smoke-tested; PostgreSQL migration not run. |
| PostgreSQL / Docker | CONFIGURATION PRESENT, NOT VERIFIED | Docker executable unavailable; no build/start test. |
| Browser/mobile E2E | NOT VERIFIED | Playwright Chromium launch blocked by environment administrator policy. |
| Cloud deployment | MISSING / NOT VERIFIED | No staging environment credentials or deployment. |
