# API Guide

OpenAPI/Swagger UI is served at `/docs`; schema at `/openapi.json`.

## Health
- `GET /health` — liveness/database check.
- `GET /ready` — readiness/database check.

## Authentication
- `POST /api/auth/login`
- `GET /api/me`

Use the returned bearer token in `Authorization: Bearer <token>`.

## Shipments and temperature
- `POST /api/shipments`
- `GET /api/shipments`
- `POST /api/shipments/{id}/readings`
- `GET /api/shipments/{id}/readings`
- `POST /api/import/csv?shipment_id={id}`
- `GET /api/incidents`

Manual readings are always stored as `operator_manual`; a client cannot claim a manual entry came from a sensor provider.

## Voice and recovery
- `POST /api/incidents/{id}/voice-reports`
- `POST /api/voice-reports/{id}/confirm`
- `POST /api/incidents/{id}/actions`
- `PATCH /api/actions/{id}`
- `GET /api/incidents/{id}/timeline`
- `GET /api/incidents/{id}/actions`

Voice transcription uses browser-native support in the current frontend. The backend parses a transcript; it does not provide an independent speech-to-text model.

## Integrations
- `POST /api/webhooks/readings` — normalized temperature feed.
- `POST /api/webhooks/tive` — Tive default device data webhook.
- `POST /api/webhooks/gps` — normalized signed GPS feed.
- `GET /api/shipments/{id}/location` — latest fresh GPS point.
- `POST /api/facilities`, `GET /api/facilities` — facility registry.
- `GET /api/shipments/{id}/facility-recommendations` — compatible nearby facilities using straight-line estimates.
- `GET /api/shipments/{id}/facility-routes/{facility_id}` — Google Routes API road route when a backend key is configured.

## Agent and audit
- `GET /api/agent/status`
- `GET /api/agent/jobs`
- `GET /api/agent/recommendations`
- `PATCH /api/agent/recommendations/{id}`
- `POST /api/agent/run-once`
- `GET /api/agent/notifications`
- `GET /api/audit`
- `GET /api/analytics`
- `GET /api/data-sources`

All provider webhook examples in docs are contracts only. Do not copy sample IDs or timestamps as if they were actual operational events.
