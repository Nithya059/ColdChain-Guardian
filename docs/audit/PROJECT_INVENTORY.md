# ColdChain Guardian — Project Inventory

**Audit basis:** uploaded `coldchain-guardian-agent-build.zip`  
**Archive SHA-256:** `6c6596e337658442e5d6dc79b3ef1736feb4440568241fc4a1f8f15d126b3be7`  
**Original input archive integrity:** ZIP CRC check passed; 26 entries; 44,784 bytes.

**Updated release tree:** includes the original application plus GPS/facility/routing additions, Alembic migrations, operational docs and expanded tests.  
**Audit date:** 2026-11-29  
**Scope:** static source inspection plus execution of the existing automated test suite. No source files were changed during Phase 1.

## Repository structure

| Path | Purpose |
|---|---|
| `app/main.py` | FastAPI application: SQLAlchemy models, configuration, password hashing, token auth, tenant filtering, ingestion, incident rules, voice transcript parsing, recovery actions, agent worker, notifications, Tive/generic webhooks, analytics and routes. |
| `app/__init__.py` | Package marker. |
| `web/index.html` | Single-page control-room UI and CSS. |
| `web/app.js` | Browser-side API calls, login, shipment/readings, CSV upload, incident views, voice capture, action management, agent approvals and audit rendering. |
| `tests/conftest.py` | Isolated test database/client setup and fixtures. |
| `tests/test_workflow.py` | API, auth, tenant, ingestion, incident, webhook, agent and workflow tests. |
| `scripts/download_strawberry_truck_dataset.py` | Downloads and normalizes the six-shipment historical strawberry dataset. |
| `scripts/download_zenodo_dataset.py` | Optional cold-storage-room dataset downloader; not truck telemetry. |
| `data/strawberry_public_preview_excerpt.csv` | 42-reading public preview excerpt from the published strawberry dataset. |
| `data/strawberry_timezone_map.example.json` | Per-shipment timezone map template; placeholders must be replaced with verified values. |
| `requirements.txt` | Pinned core Python dependencies. |
| `requirements-dataset.txt` | Optional Parquet/data dependencies. |
| `Dockerfile` | Python 3.12 container image. |
| `docker-compose.yml` | PostgreSQL and app services with persistent database volume. |
| `.env.example` | Environment-variable template; contains placeholders, not usable credentials. |
| `start-windows.bat`, `start-windows.ps1` | Docker-based Windows startup wrapper and checks. |
| `start-local-windows.bat`, `start-local-windows.ps1` | SQLite/local Windows setup, dependency installation and local secret generation. |
| `README.md` | Setup, current capabilities, limitations, provider webhook contract and API overview. |
| `DATASET.md` | Dataset provenance, license, timestamp caveats and limitations. |
| `TEST_REPORT.md`, `VERIFICATION_RERUN.md` | Existing authored test notes; execution in this audit is separately recorded in `TEST_AUDIT.md`. |
| `pytest.ini` | Pytest configuration. |
| `alembic.ini`, `migrations/` | Alembic configuration and generated initial schema migration. |
| `scripts/migrate.py` | Fresh database migration and legacy-schema adoption helper. |
| `docs/` | Deployment, API, security, voice privacy, backup/restore, integration and production readiness documentation; original Phase 1 audit reports under `docs/audit/`. |
| `.dockerignore` | Excludes local secrets, DB files and Python caches from Docker build context. |
| `.gitignore` | Ignore rules. |
| `LICENSE` | Project license. |

## Technology observed

- Python 3.12 container target; audit runtime Python 3.13.5.
- FastAPI 0.128.2; Uvicorn 0.48.0.
- SQLAlchemy 2.0.50; Pydantic v2.
- PostgreSQL via psycopg in Docker; SQLite used by tests/local setup.
- Vanilla JavaScript, HTML and CSS frontend.
- Pytest and HTTPX tests.
- No Redis, Celery/RQ/Arq, frontend build system or dedicated worker service. Alembic was added in the updated tree. Browser automation was attempted but blocked by the environment policy.

## Application entry point

`app.main:app`, started by Uvicorn. The FastAPI lifespan calls `migrate_schema()`, seeds an administrator if one is absent, and starts an asynchronous polling worker inside the web application process.

## Inventory conclusion

This is a compact early-pilot/hackathon foundation with meaningful backend behavior. It is not yet the full multi-role, voice-first, provider-connected closed-loop platform described in the master brief.
