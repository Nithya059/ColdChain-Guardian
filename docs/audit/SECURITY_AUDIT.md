# Security Audit — Phase 1

**Scope:** static inspection of the uploaded archive. This is not a penetration test or formal security certification.

## Positive controls observed

The updated tree adds role checks for sensitive write/approval operations, process-local login throttling, production-mode secret checks, request size limits and basic response security headers. Automated regression tests cover representative driver-role denials and manual-source anti-spoofing. These controls do not constitute complete enterprise RBAC or distributed abuse protection.

- Passwords are stored using salted PBKDF2-HMAC-SHA256 with 260,000 iterations; legacy hash compatibility is present.
- Bearer tokens are HMAC-signed and expire after 12 hours.
- Most authenticated API queries include an `org_id` condition.
- SQLAlchemy ORM is used rather than string-built SQL for normal data access.
- Generic webhook validates an HMAC signature over the raw body.
- Tive webhook validates the documented-style signature format and has a 24-hour timestamp acceptance window.
- CSV upload has a 10 MB size check.
- Browser dynamic content frequently passes through an HTML escaping helper.
- The included ZIP contains `.env.example` placeholders, not an obvious live credential.

## High-priority gaps

1. **No role-based authorization enforcement.** The user role is stored, but route guards generally require only an authenticated user. A normal tenant user could access administrator-like operations within their organization.
2. **No login throttling / brute-force protection.** The login endpoint has no observed rate limiting, lockout or abuse controls.
3. **No logout, token revocation or refresh lifecycle.** A stolen token remains usable until expiry or account deletion/secret rotation.
4. **Development fallback secrets and administrator password.** `app/main.py` defines default `SECRET_KEY`, `ADMIN_PASSWORD` and webhook secret values. Deployment must fail closed when weak defaults are present; documentation alone is insufficient.
5. **Generic webhook replay protection is absent.** HMAC authentication exists, but no signed timestamp/nonce window exists for the generic endpoint. Event IDs deduplicate only when present and stable.
6. **Tive replay window is broad.** A signed message up to 24 hours old is accepted; event deduplication helps, but a narrower provider-compatible tolerance and explicit replay tests are recommended.
7. **No global request/body size policy.** CSV has a local size cap, but webhook bodies and other request payloads lack a common maximum-size guard.
8. **No security headers / CSP observed.** Add a documented CSP, frame restrictions, MIME sniffing protection and referrer policy suitable for the frontend.
9. **No explicit CORS policy.** No CORS middleware was observed; this is not automatically exploitable in the current same-origin setup, but allowed origins should be explicit before cross-origin use.
10. **Tenant isolation requires broader tests.** Existing tests cover shipment list isolation and some agent isolation, but not the complete cross-tenant incident/action/approval/export matrix requested.
11. **Source provenance can be mislabeled on the authenticated manual-reading endpoint.** `ReadingIn.source` is client-controlled; deterministic server-side source assignment should prevent a user from labelling a manual reading as a provider/live source.
12. **Audit trail is mutable application data.** No append-only/WORM protection, integrity chain or external audit sink is implemented.
13. **Notification webhook target is environment-configured.** Production deployment should enforce HTTPS, destination allowlists and outbound network policy to mitigate SSRF/misconfiguration risks.
14. **Voice transcript privacy controls are incomplete.** Transcript text is stored; retention, deletion, consent and role-based access policies are not implemented.

## Additional concerns

- Password reset and account lifecycle workflows are absent.
- Secret rotation procedure is not implemented beyond changing environment variables.
- No automated dependency vulnerability scan or static security scan is included.
- No explicit database backup encryption/restore validation is included.
- Generic webhook currently uses a single environment secret, not distinct per-tenant integration credentials.
- Some exceptions are swallowed in the worker loop, reducing operational visibility.

## Additional updated controls

- GPS webhook HMAC validation, coordinate bounds, timestamp freshness and duplicate event protection.
- Provider temperature webhooks reject stale/future event timestamps.
- Manual temperature API always records `operator_manual`, ignoring a client-supplied provider label.
- Facility and GPS reads/writes are organization-scoped.
- Google Routes API key is read only by backend configuration.

## Recommended security gate

Do not expose this build publicly or use it for live operational decisions until the high-priority gaps are fixed and regression-tested. A dedicated security phase should precede adding AI autonomy.
