# Database Audit

## Current persistence

The updated ORM defines 12 tables:

1. `users`
2. `shipments`
3. `readings`
4. `incidents`
5. `voice_reports`
6. `recovery_actions`
7. `audit_events`
8. `agent_jobs`
9. `agent_recommendations`
10. `notification_outbox`
11. `gps_readings`
12. `facilities`

## Existing relationships and constraints

- Shipment has unique `(org_id, code)`.
- Reading references shipment and has unique `(org_id, source, external_id)`.
- Incident references shipment.
- Voice report and recovery action reference incident.
- Agent job references incident and is unique by `(org_id, incident_id, kind)`.
- Recommendation and notification outbox reference incident; notification is unique by `(org_id, incident_id, channel)`.
- `org_id` is stored on most tenant-owned records and indexed.
- Observed/received timestamps are represented as SQLAlchemy `DateTime(timezone=True)`.

## Gaps against requested schema

- No first-class Organization, Role, Permission, Fleet, Vehicle, Driver, ShipmentAssignment, TemperatureDevice, Approval, WebhookEvent or IntegrationConfiguration tables. GPSReading and Facility were added.
- `org_id` is a string rather than a foreign key to an organizations table.
- Several foreign keys do not explicitly declare `ondelete` behavior.
- No formal retention/partitioning policy for high-volume sensor readings.
- No dedicated idempotency ledger for all incoming events.
- An Alembic initial schema migration and migration helper were added. The FastAPI startup still runs `create_all()` plus a narrow hand-written additive migration for local/legacy compatibility. PostgreSQL execution is not yet verified.
- No documented PostgreSQL migration/rollback test was executed in this environment.
- Application tests use SQLite and therefore do not prove PostgreSQL-specific locking, indexes, transaction isolation or worker behavior.

## Data integrity risks to address

- Manual API `source` is client-controlled.
- CSV ingestion converts floats but should explicitly reject non-finite values and validate row-level unit/device/source constraints.
- Device-to-shipment association is not represented as a separately managed device registry.
- No systematic stale/future timestamp quarantine policy.
- Naive timestamps are normalized as UTC in `normdt()`. The dataset documentation correctly warns that original source timestamps may lack timezone metadata, but this assumption must be made explicit at each ingestion boundary.
- Sensor readings are stored in Celsius only; provider unit provenance/normalization metadata is not modeled.
- Full historical replay could be expensive because the current rule function reloads all shipment readings for each new reading.

## Conclusion

The current schema is adequate for a small demonstrator and local pilot, but requires normalized domain entities, formal migrations, explicit retention and a PostgreSQL-specific verification plan before multi-organization production use.
