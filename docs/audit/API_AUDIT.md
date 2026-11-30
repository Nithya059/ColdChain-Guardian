# API Audit

## Routes observed

| Method | Route | Purpose |
|---|---|---|
| GET | `/health` | Health check |
| POST | `/api/auth/login` | Login |
| GET | `/api/me` | Current account |
| POST / GET | `/api/shipments` | Create/list shipments |
| POST / GET | `/api/shipments/{sid}/readings` | Add/list readings |
| POST | `/api/import/csv` | Historical CSV import |
| GET | `/api/incidents` | List incidents |
| POST | `/api/incidents/{iid}/voice-reports` | Parse/store driver transcript |
| POST | `/api/voice-reports/{rid}/confirm` | Confirm/correct report |
| POST | `/api/incidents/{iid}/actions` | Create recovery action |
| GET | `/api/incidents/{iid}/timeline` | Incident audit timeline |
| GET | `/api/incidents/{iid}/actions` | List actions |
| POST | `/api/webhooks/readings` | Generic signed sensor webhook |
| POST | `/api/webhooks/tive` | Tive-format signed webhook |
| GET | `/api/audit` | Tenant audit events |
| GET | `/api/analytics` | Basic aggregate counts |
| GET | `/api/agent/status` | Worker/outbox status |
| GET | `/api/agent/jobs` | Agent job history |
| GET | `/api/agent/recommendations` | Recommendations |
| PATCH | `/api/agent/recommendations/{recommendation_id}` | Approve/reject recommendation |
| POST | `/api/agent/run-once` | Authenticated diagnostic job trigger |
| GET | `/api/agent/notifications` | Outbox status |
| GET | `/` | Browser application |
| PATCH | `/api/actions/{action_id}` | Update recovery action |
| GET | `/api/data-sources` | Disclose source types |
| POST | `/api/webhooks/gps` | Signed normalized GPS ingestion |
| GET | `/api/shipments/{sid}/location` | Latest organization-scoped GPS point and freshness |
| POST / GET | `/api/facilities` | Create/list organization-scoped facility records |
| GET | `/api/shipments/{sid}/facility-recommendations` | Compatible facilities ranked by straight-line distance |
| GET | `/api/shipments/{sid}/facility-routes/{facility_id}` | Google Routes API driving estimate, if configured |
| GET | `/ready` | Database readiness check |

## API design observations

- Routes are all defined in `app/main.py`; no modular routers or `/api/v1` prefix.
- Pydantic request models exist for core inputs, but validation is incomplete for role permissions, state transitions, IDs, units and provider-specific schemas.
- OpenAPI is provided by FastAPI defaults.
- `/health` and `/ready` exist; readiness currently checks database connectivity, not external provider/worker health.
- Pagination/filtering is limited; most lists have hard-coded caps or return all tenant records.
- Consistent response envelopes and centralized exception handling are absent.
- No documented idempotency header standard exists across mutating APIs.
- The manual reading API accepts a client-supplied `source` value; server-controlled source classification is recommended.
- Generic webhook event contract requires an HMAC but no timestamp/nonce field.
- No explicit API rate limits or per-provider quotas exist.

## Recommended next API structure

`/api/v1/auth`, `/api/v1/organizations`, `/api/v1/users`, `/api/v1/shipments`, `/api/v1/sensors`, `/api/v1/readings`, `/api/v1/incidents`, `/api/v1/workflows`, `/api/v1/approvals`, `/api/v1/voice`, `/api/v1/integrations`, `/api/v1/notifications`, `/api/v1/facilities`, `/api/v1/analytics`, `/api/v1/audit`.
