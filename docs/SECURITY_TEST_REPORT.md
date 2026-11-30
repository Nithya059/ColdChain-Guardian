# Security Test Report

**Execution:** 2026-11-29  
**Automated test command:** `python -m pytest -q`

## Executed security-related tests
- Authenticated access required for protected APIs.
- Password hashing and token checks from the existing suite.
- Tenant-scoped shipment and agent-resource access from the existing suite.
- Tive signature fixture acceptance/rejection and duplicate event behavior from the existing suite.
- Generic webhook HMAC validation from the existing suite.
- GPS webhook HMAC validation, coordinate validation and event deduplication.
- Driver role denied shipment creation.
- Driver role denied recommendation approval.
- Client cannot spoof manual reading source as Tive.
- Security headers and readiness endpoint.
- Facility and route lookups remain organization-scoped.

**Current full suite result:** 61 passed.

## Not executed / not certified
- External penetration test.
- Full cross-tenant IDOR matrix for every route and export.
- Distributed rate limiting under multiple app replicas.
- PostgreSQL row-level security.
- CSP verification using a browser security scanner.
- Dependency vulnerability scan / SBOM review.
- Load, fuzz and DDoS testing.
- Production TLS, WAF, secret-manager and backup encryption verification.

This report records the automated checks actually run; it is not a security certification.
