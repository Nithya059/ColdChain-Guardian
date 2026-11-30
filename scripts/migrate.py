"""Safe first-run/legacy adoption helper for Alembic migrations."""
import os, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sqlalchemy import inspect
from app import main

inspector=inspect(main.engine)
has_app_tables=inspector.has_table('users') or inspector.has_table('shipments')
has_version=inspector.has_table('alembic_version')
if has_app_tables and not has_version:
    # Preserve an existing pre-Alembic installation. Apply additive ORM table/column
    # bootstrap, then mark the baseline as adopted. Back up production data first.
    main.migrate_schema()
    subprocess.check_call([sys.executable,'-m','alembic','stamp','head'])
else:
    subprocess.check_call([sys.executable,'-m','alembic','upgrade','head'])
