# Integration Gaps

| Integration | Current state | Needed for real acceptance |
|---|---|---|
| Historical strawberry shipment dataset | 42-row published preview excerpt included; full downloader exists | Internet access, verified per-shipment timezone metadata, full download, checksums/manifest, six-shipment import and replay evidence |
| Tive temperature tracker | Receiver and signature fixture tests exist | Authorized customer account, webhook secret, HTTPS deployment, provider-side webhook setup, provider shipment ID mapping, genuine event evidence |
| Other sensor providers | Generic HMAC webhook contract | Provider documentation, mapping adapter, credentials and signed live test |
| Physical sensor hardware | Not owned/connected by project | Existing authorized fleet logger/tracker or gateway; no need to purchase hardware if fleet partner already has one |
| GPS | Signed normalized webhook and latest-location API implemented; no live provider | Authorized telematics feed/API, secret provisioning and consent/retention policy |
| Routing | Google Routes backend adapter implemented and mock-tested | Google Cloud project, Routes API enabled, billing, restricted server-side key and live request acceptance |
| Cold-storage facilities | Organization-scoped facility registry and compatibility filtering implemented | Verified facility dataset/API, current capacity/availability and source verification |
| SMS | Not implemented | Provider account, approved sender/template setup, credentials, delivery callback |
| WhatsApp | Not implemented | WhatsApp Business platform/provider setup, templates and recipient opt-in |
| Email | Not implemented | SMTP/API provider account and verified sender domain |
| Voice calls | Not implemented | Telephony provider account, consent and language/region support |
| Speech-to-text | Browser Web Speech API only | Supported browser/provider, microphone permission; Kannada/Hindi production STT needs selected provider and real accent/noise evaluation |
| Text-to-speech | Not implemented | TTS provider/browser implementation and language validation |
| Cloud deployment | Compose definition only | Cloud account, DNS/TLS, managed DB/backup, secrets, monitoring, deployed smoke test |
| PostgreSQL | Compose service definition | Docker runtime and actual Postgres integration/migration test |

## Real data boundary

The included CSV excerpt is genuine historical published data, not live telemetry. The six-shipment research dataset is not an arbitrary current truck feed. No public source can legitimately supply live temperature from a private arbitrary truck without the operator's authorization and connected device/provider.

## Required user-side access

To complete a true live integration, the project owner must arrange access to at least one authorized sensor provider account or a real fleet gateway feed. Credentials should be entered locally in an unshared `.env` or secret manager; do not upload them into this chat or commit them to the archive.
