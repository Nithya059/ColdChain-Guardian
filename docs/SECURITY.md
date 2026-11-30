# Security Guide

## Required configuration
- Keep `.env`, `.env.local`, `LOCAL_LOGIN.txt`, database files and provider secrets private.
- Set unique random `SECRET_KEY`, `WEBHOOK_SECRET`, `ADMIN_PASSWORD` and `POSTGRES_PASSWORD`.
- Set `ENVIRONMENT=production` only after configuring secrets and HTTPS. Production startup refuses short/default secret values.
- Keep `GOOGLE_MAPS_API_KEY` on the backend only. Restrict it to Routes API and your server IP/address where supported.
- Configure `TIVE_WEBHOOK_SECRET` only from an authorized Tive webhook setup.

## Authentication and authorization
- Passwords use salted PBKDF2-HMAC-SHA256.
- Bearer tokens are signed and expire after 12 hours.
- Server-side role checks restrict shipment creation, historical import, measured-reading entry, recovery actions, facility management, worker triggering and approvals.
- Legacy `admin` maps to organization administrator.
- This release does not yet include password reset, refresh-token rotation, logout revocation, organization/user administration or a full permission matrix.

## Webhooks
- Temperature and GPS webhook payloads are HMAC-SHA256 verified against the configured webhook secret.
- Tive uses the provider's timestamped `X-Tive-Signature` format and HMAC-SHA256/Base64 validation.
- Provide stable event IDs to enable idempotency.
- Configure separate per-tenant integration secrets and key rotation before production; current generic/GPS endpoints use the configured shared secret.

## Network
- Use HTTPS in deployed environments.
- Keep database ports private.
- Configure explicit ingress allowlists, reverse-proxy request limits, TLS renewal and outbound destination restrictions.
- Do not expose provider credentials in browser bundles.

## Operational privacy
- Avoid collecting raw audio. The current browser voice path sends transcript text; review browser speech provider privacy before operational deployment.
- Establish consent, transcript retention, deletion and access rules before using personal driver data.
- GPS tracking must be authorized by the fleet/operator and disclosed to affected users.

## Reporting
Report security issues privately to the project maintainer. Do not publish secrets, personal data, real shipment identifiers or webhook payloads containing sensitive information in issue trackers.
