# Existing Architecture

## Current runtime shape

```text
Browser (web/index.html + web/app.js)
       | Bearer token / JSON / multipart CSV
       v
FastAPI app (app/main.py)
       | SQLAlchemy ORM / SessionLocal
       v
SQLite (local/tests) or PostgreSQL (Compose target)

External sensor/provider / telematics
       | signed HTTP POST
       v
/api/webhooks/readings or /api/webhooks/tive
       |
       v
Reading ingestion -> deterministic excursion rule -> Incident + AgentJob
                                              |
                                              v
                                in-process polling worker
                                  | recommendation
                                  | notification outbox
                                  v
                              human approval UI
```

## Frontend-to-backend flow

1. Browser login calls `POST /api/auth/login`.
2. The access token is retained by the browser JavaScript and sent in an `Authorization: Bearer ...` header.
3. `web/app.js` calls JSON APIs for shipments, incidents, actions, agent jobs/recommendations and audit events.
4. CSV upload uses `multipart/form-data` at `/api/import/csv`.
5. Voice input uses the browser Web Speech API when available; the resulting transcript is sent to the backend. A typed transcript is the fallback.
6. Dynamic values are generally passed through an HTML escaping helper before insertion into `innerHTML`, but there is no CSP/security-header layer.

## Backend-to-database flow

- Routes receive SQLAlchemy `Session` dependencies.
- ORM models and engine/session factory are all defined in `app/main.py`.
- `org_id` is used as an application-level tenant filter on most authenticated reads and writes.
- `record_reading()` inserts a reading, reloads the shipment's readings, groups them by normalized timestamp, and evaluates the most recent continuous out-of-range segment.
- A qualifying incident creates an `AgentJob`.
- The worker persists recommendations and notification outbox rows.
- Audit rows are written alongside selected business operations.

## Architectural observations

- The application is a single large module rather than modular routers/services/repositories.
- The worker runs in the API process; scaling multiple app replicas risks worker coordination problems and SQLite is unsuitable for production concurrency.
- There is no formal migration framework. `migrate_schema()` performs `create_all()` plus one explicit additive column migration.
- No explicit API version prefix exists.
- `/health` exists; a distinct readiness endpoint and dependency-aware health contract are absent.
- No separate frontend build or browser E2E suite is included.
- Agent logic is deterministic Python rules, not an LLM agent. This is a reasonable safety baseline, but its capabilities should be described accurately.

## Persistence models currently defined

`User`, `Shipment`, `Reading`, `Incident`, `VoiceReport`, `RecoveryAction`, `Audit`, `AgentJob`, `AgentRecommendation`, `NotificationOutbox`.

The updated schema adds GPS readings and facilities, but does not yet implement the full domain model in the brief (organizations as first-class entities, roles/permissions, fleets, vehicles, drivers, shipment assignments, temperature devices, GPS, facilities, approvals as a separate entity, webhook event ledger, integration configurations, etc.).
