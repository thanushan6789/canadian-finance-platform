"""Static migration and model contract checks; NOT a live database test."""
from pathlib import Path
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable
from sqlalchemy import Table, Column
from sqlalchemy.dialects.postgresql import UUID
from app.document_models import Base

def test_compiled_document_schema_has_composite_foreign_keys():
    # Reconstruct the referenced membership table only for SQL compilation.
    Table('memberships', Base.metadata, Column('tenant_id', UUID(as_uuid=True)), Column('id', UUID(as_uuid=True)))
    tables=Base.metadata.tables
    assert {'document_metadata','document_grants'}.issubset(tables)
    for table in (tables['document_metadata'], tables['document_grants']):
        sql=str(CreateTable(table).compile(dialect=postgresql.dialect()))
        assert 'tenant_id' in sql
        assert 'FOREIGN KEY(tenant_id' in sql

def test_migration_fails_closed_without_permissive_rls():
    text=(Path(__file__).parents[1]/'alembic/versions/0005_document_metadata.py').read_text()
    assert 'FORCE ROW LEVEL SECURITY' in text
    assert 'REVOKE ALL' in text
    assert 'CREATE POLICY' not in text
