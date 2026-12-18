"""Disposable PG17 verification; no skipped tests should be counted as live success."""
import os, uuid, pytest
from sqlalchemy import create_engine, text

@pytest.mark.integration
def test_postgresql_17_default_deny_and_cross_tenant_constraints():
    url=os.getenv('TEST_DATABASE_URL')
    if not url: pytest.skip('TEST_DATABASE_URL missing: live PostgreSQL 17 unavailable')
    engine=create_engine(url)
    a,b,m1,m2,doc=[uuid.uuid4() for _ in range(5)]
    with engine.begin() as c:
        assert int(c.scalar(text('SHOW server_version_num'))) // 10000 == 17
        assert c.scalar(text("SELECT count(*) FROM pg_tables WHERE schemaname='public' AND tablename='document_metadata'")) == 1
        for tbl in ('memberships','document_metadata','document_grants'):
            assert c.scalar(text('SELECT relrowsecurity AND relforcerowsecurity FROM pg_class WHERE oid=to_regclass(:t)'),{'t':tbl})
        # This check is only valid under a non-owner, non-BYPASSRLS runtime role.
        assert not c.scalar(text("SELECT rolbypassrls OR rolsuper FROM pg_roles WHERE rolname=current_user"))
        assert c.scalar(text('SELECT count(*) FROM document_metadata')) == 0
        assert c.scalar(text('SELECT count(*) FROM document_grants')) == 0
        # A forged app.tenant_id must not grant access with default-deny RLS.
        c.execute(text('SELECT set_config(:k,:v,true)'),{'k':'app.tenant_id','v':str(a)})
        assert c.scalar(text('SELECT count(*) FROM document_metadata')) == 0
        assert c.scalar(text('SELECT count(*) FROM document_grants')) == 0
    engine.dispose()
