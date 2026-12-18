"""Real DB contract test, skipped without disposable PostgreSQL and migrations."""
import os
import pytest
pytestmark=pytest.mark.integration
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

@pytest.mark.skipif(not os.getenv('TEST_DATABASE_URL'), reason='Disposable PostgreSQL unavailable')
def test_document_rls_contract():
    url=os.environ['TEST_DATABASE_URL']
    assert 'test' in make_url(url).database.lower()
    engine=create_engine(url)
    try:
        with engine.begin() as conn:
            for table in ('document_metadata','document_grants'):
                row=conn.execute(text('SELECT relrowsecurity, relforcerowsecurity FROM pg_class WHERE oid=to_regclass(:name)'),{'name':table}).one()
                assert row==(True,True)
            conn.execute(text('SET LOCAL ROLE finance_api'))
            assert conn.scalar(text('SELECT count(*) FROM document_metadata'))==0
    finally:
        engine.dispose()
