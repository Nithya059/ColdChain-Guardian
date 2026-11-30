# Backup and Restore Guide

## PostgreSQL backup
Run from the host with Docker Compose:

```bash
docker compose exec -T db pg_dump -U coldchain -d coldchain -Fc > coldchain-backup.dump
```

Protect the backup as sensitive operational data. Encrypt it at rest and transfer it only through approved secure storage.

## PostgreSQL restore
Stop application writes first. Restore into a clean target database:

```bash
cat coldchain-backup.dump | docker compose exec -T db pg_restore -U coldchain -d coldchain --clean --if-exists
```

Validate row counts, migration version, tenant visibility and a sample incident timeline before returning the service to use.

## SQLite development backup
Stop the local application and copy `coldchain.db` to a protected backup location. Do not copy while the database is actively being written unless using SQLite's backup API.

## Important
The commands are documented procedures, not a verified backup/restore test. Perform and record a restore drill in the target deployment before production.
