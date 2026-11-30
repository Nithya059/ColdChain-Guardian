# Development Roadmap and Critical Blockers

## Recommended implementation order

### Gate 0 — Confirm operating constraints
1. Confirm the intended commodity and customer-provided temperature policy source.
2. Select the first authorized sensor data source (Tive account or generic gateway).
3. Obtain approved test account/webhook credentials and a test shipment mapping outside source control.
4. Confirm browser voice support and acceptance requirements; SMS/WhatsApp are excluded, and generic webhook notifications are the configured notification integration path.
5. Confirm cloud target and data retention/privacy policy.

### Phase 1 — Architecture and release baseline
1. Preserve the current tested behavior.
2. Split `app/main.py` into configuration, database, models, schemas, repositories, services, routers and worker modules.
3. Introduce Alembic migrations and PostgreSQL integration tests.
4. Add CI with lint, type checks, unit tests and dependency/security scanning.

### Phase 2 — Security foundation (must precede autonomy expansion)
1. Fail closed on weak/default secrets.
2. Add explicit organization/user/role/permission entities and server-side RBAC.
3. Add rate limiting, login abuse controls, password reset, account disable, token revocation and refresh policy.
4. Add request limits, security headers, explicit CORS, secure cookie/CSRF design if cookies are adopted.
5. Harden webhook timestamps/replay/idempotency and per-tenant credentials.
6. Prevent source spoofing; validate sensor/device associations, units, finite values and timestamp freshness.
7. Expand cross-tenant IDOR/approval/export regression tests.
8. Define voice transcript retention/deletion and audit immutability strategy.

### Phase 3 — Sensor and real-data ingestion
1. Implement provider adapter interface with typed event schemas.
2. Verify official provider docs and real account payloads.
3. Implement shipment/device mapping and provider event ledger.
4. Add quarantine for unknown devices, invalid values, stale/future events and malformed payloads.
5. Run full six-shipment dataset import after verifying timezone metadata.
6. Capture genuine Tive/gateway event and verify database/audit/incident evidence.

### Phase 4 — Incident and recovery workflow
1. Implement complete incident state machine and transition guards.
2. Add severity policy per shipment/product/customer specification.
3. Add evidence-backed investigation and configurable verification windows.
4. Add durable approvals with approver identity, policy and decision history.
5. Separate workflow worker from API process; persistent queue, retry/backoff, lease/locking, dead-letter and restart tests.
6. Close only after required measurements and authorized quality review.

### Phase 5 — Voice-first closed-loop interface
1. Build speech provider abstraction and Kannada/Hindi/English STT.
2. Add language selection/detection, confidence scoring, intent/entity schema and clarification.
3. Read back extracted fields; require explicit confirmation for sensitive commands.
4. Add TTS responses and voice interaction logging controls.
5. Add parked-mode confirmation and driving-safe interaction design.
6. Add offline drafts and encrypted sync only after threat/privacy review.
7. Test real speakers, accents, noise, device/browser compatibility and consent.

### Phase 6 — GPS, facilities and communications
1. Integrate authorized GPS/telematics.
2. Add verified facility registry and provenance/last-verified timestamps.
3. Add routing adapter with clearly labelled estimates.
4. Keep SMS/WhatsApp excluded; add an email provider adapter only if the project owner later requests it. The generic operations webhook/outbox is already present.
5. Run real test delivery with consented recipients.

### Phase 7 — Frontend, QA and deployment
1. Add role-specific responsive interfaces and accessibility checks.
2. Add browser E2E tests across desktop/mobile sizes.
3. Run PostgreSQL, Docker build/Compose, restart, backup/restore, load and failure tests.
4. Deploy to staging; verify HTTPS, secrets, monitoring and real provider events.
5. Run independent security review and production readiness gate.

### Phase 8 — Release packaging
1. Generate release notes and known limitations.
2. Verify ZIP contents and secret scanning.
3. Run full CI from a clean checkout.
4. Calculate SHA-256.
5. Release only when required acceptance criteria pass.

## Critical blockers now

- No real sensor provider account credentials or connected hardware feed were supplied.
- Full six-shipment historical Parquet dataset was not downloaded/replayed.
- Browser-native Hindi/Kannada language selection and browser speech synthesis hooks are present; no hosted/validated production speech pipeline.
- SMS/WhatsApp are intentionally out of scope. No email/voice-call provider adapter is included; generic webhook delivery is available.
- GPS webhook and facility registry APIs are now present; real telematics and facility records are not connected. Google Routes adapter is present but requires a key/billing and live acceptance.
- RBAC, rate limiting, token revocation and several security controls are missing.
- PostgreSQL/Docker deployment could not be executed here.
- No browser/mobile E2E or accessibility tests were executed.
- Current incident lifecycle and worker are not sufficient for production closed-loop recovery.

## Phase 1 recommendation

**Proceed to controlled engineering work, but NO-GO for production deployment.** Preserve the current passing test baseline and fix the security/data-integrity foundations before expanding agent autonomy.
