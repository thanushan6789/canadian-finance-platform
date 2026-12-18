"""SQLite migration environment. Separate from backend/alembic (PostgreSQL chain 0004/0005)."""
from alembic import context
from sqlalchemy import pool
from app.local.db import make_engine
from app.local.models import LocalBase

target_metadata = LocalBase.metadata
engine = make_engine()
with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=target_metadata, render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()
