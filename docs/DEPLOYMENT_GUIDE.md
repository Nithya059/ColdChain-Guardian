# Deployment Guide

## Local Windows development
1. Install Python 3.12+.
2. Run `start-local-windows.bat`.
3. The script creates a virtual environment, generates local credentials in `LOCAL_LOGIN.txt`, installs dependencies, runs Alembic migration helper and starts Uvicorn.
4. Open `http://127.0.0.1:8000`.
5. Keep `.env.local`, `LOCAL_LOGIN.txt` and `coldchain.db` private.

## Docker Compose
1. Install Docker Desktop and start its engine.
2. Copy `.env.example` to `.env`.
3. Replace `POSTGRES_PASSWORD`, `SECRET_KEY`, `ADMIN_PASSWORD`, and `WEBHOOK_SECRET` with unique random values.
4. Set `ENVIRONMENT=production` only after the reverse proxy, TLS, secrets and operational controls are configured.
5. Optional integrations: `TIVE_WEBHOOK_SECRET`, `GOOGLE_MAPS_API_KEY`, `NOTIFICATION_WEBHOOK_URL`, `NOTIFICATION_WEBHOOK_TOKEN`.
6. Run `docker compose up --build`.
7. Check `http://localhost:8000/health`, `http://localhost:8000/ready`, and `/docs`.
8. Stop with `docker compose down`; do not use `-v` unless deleting the database volume is intended.

## Linux
Use the same Compose commands. For local Python mode, create a virtual environment, install `requirements.txt`, configure environment variables, run `python scripts/migrate.py`, then run `uvicorn app.main:app --host 127.0.0.1 --port 8000`.

## Production deployment requirements
- Put the app behind a TLS-terminating reverse proxy.
- Do not expose PostgreSQL to the public internet.
- Store secrets in a secret manager.
- Restrict webhook ingress and Google Routes API key usage.
- Use a distributed rate limiter and dedicated worker/queue before multiple replicas.
- Configure structured log collection, alerting, encrypted backups and restore drills.
- Run the security review and live integration acceptance tests before production use.

Docker and cloud deployment were not executed in the supplied build environment; the guide is not evidence of a successful deployment.
