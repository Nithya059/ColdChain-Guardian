# ColdChain Guardian Threat Model

## Assets
- Organization shipment records, sensor readings, GPS positions, incident evidence and voice transcripts.
- User credentials and bearer tokens.
- Provider webhook secrets and optional Google Routes API key.
- Approval decisions, notification records and audit events.

## Trust boundaries
1. Browser to FastAPI API.
2. Sensor/telematics provider to signed webhook endpoints.
3. FastAPI to SQL database.
4. FastAPI to external notification and routing providers.
5. Background agent worker to persisted incident/workflow records.

## Principal threats and controls
| Threat | Current control | Remaining risk |
|---|---|---|
| Cross-organization object access | Organization filters on tenant-scoped reads/writes; tests cover representative paths | Full endpoint-by-endpoint IDOR matrix and DB-level row security are not complete |
| Credential guessing | Process-local login failure window and 429 response | Not shared across replicas; use a distributed limiter at deployment edge/Redis |
| Weak production secrets | Production startup rejects short/default secrets | Secret rotation and secret-manager integration remain operational tasks |
| Unauthorized approvals | Role checks on recommendation approvals | User/role lifecycle management and complete RBAC administration are incomplete |
| Forged sensor/GPS webhooks | HMAC signature validation | Per-tenant key registry, provider IP allowlists/mTLS and key rotation workflow not implemented |
| Replay of generic/GPS webhook | Unique provider event ID prevents duplicate persistence | Generic/GPS webhook signed timestamp/nonce window is not implemented |
| Invalid sensor values | Finite and plausible temperature validation; GPS coordinate constraints | Provider-specific bounds, device registry and quarantine workflow remain incomplete |
| Browser script injection | Dynamic user strings are escaped in existing UI; basic security headers added | CSP is not yet configured; conduct a full frontend XSS review |
| Data exposure in logs | No secrets intentionally logged | Centralized redaction policy and structured logging not complete |
| Provider outage | Webhook outbox retries for notifications; timeouts on routing call | Dedicated worker/queue and circuit breakers are not implemented |
| Voice privacy | Browser speech capture and transcript persistence | Explicit consent UX, transcript retention/deletion and provider-specific privacy review required |

## High-level abuse cases
- A driver attempts to approve an operational recommendation: denied by server-side role check.
- A client labels a manual reading as a Tive reading: API overrides the supplied source and stores `operator_manual`.
- A provider retries an event: event key prevents duplicate GPS/temperature persistence where a stable event ID is supplied.
- A stale GPS position is used for routing: route/facility recommendation endpoints reject stale positions.
- A user attempts to infer facility availability from missing data: unknown availability remains unknown and is not ranked as confirmed available.

## Security posture
This is an engineering threat model, not a penetration-test certificate. Production use requires external security review, deployment controls, full tenant-isolation testing, secret management, CSP, distributed rate limiting, backup protection and incident response procedures.
