"""Stage 2A document metadata, requires main repository membership schema.
Revision ID: 0005_document_metadata
Revises: 0004_signed_tenant_proof
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID
revision='0005_document_metadata'
down_revision='0004_signed_tenant_proof'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('document_metadata',
        sa.Column('id',UUID(as_uuid=True),primary_key=True),
        sa.Column('tenant_id',UUID(as_uuid=True),nullable=False),
        sa.Column('owner_membership_id',UUID(as_uuid=True),nullable=False),
        sa.Column('sha256',sa.String(64),nullable=False),
        sa.Column('encrypted_object_key',sa.String(255),nullable=False),
        sa.Column('state',sa.String(20),nullable=False,server_default='quarantined'),
        sa.UniqueConstraint('tenant_id','id',name='uq_document_tenant_id'),
        sa.ForeignKeyConstraint(['tenant_id','owner_membership_id'],['memberships.tenant_id','memberships.id'],name='fk_document_owner_same_tenant'),
        sa.CheckConstraint("state IN ('quarantined','approved','rejected')",name='ck_document_state'))
    op.create_index('ix_document_metadata_tenant_id','document_metadata',['tenant_id'])
    op.create_table('document_grants',
        sa.Column('id',UUID(as_uuid=True),primary_key=True),
        sa.Column('tenant_id',UUID(as_uuid=True),nullable=False),
        sa.Column('document_id',UUID(as_uuid=True),nullable=False),
        sa.Column('membership_id',UUID(as_uuid=True),nullable=False),
        sa.Column('permission',sa.String(10),nullable=False),
        sa.ForeignKeyConstraint(['tenant_id','document_id'],['document_metadata.tenant_id','document_metadata.id'],name='fk_document_grant_same_tenant'),
        sa.ForeignKeyConstraint(['tenant_id','membership_id'],['memberships.tenant_id','memberships.id'],name='fk_document_grantee_same_tenant'),
        sa.UniqueConstraint('tenant_id','document_id','membership_id',name='uq_document_grantee'),
        sa.CheckConstraint("permission IN ('read','write')",name='ck_document_permission'))
    for table in ('document_metadata','document_grants'):
        op.execute(f'ALTER TABLE {table} ENABLE ROW LEVEL SECURITY')
        op.execute(f'ALTER TABLE {table} FORCE ROW LEVEL SECURITY')
        # Default deny until trusted tenant+member authorization functions are verified.
        op.execute(f'REVOKE ALL ON {table} FROM PUBLIC')
    # No permissive RLS policy: deliberately inaccessible to runtime until security gate passes.

def downgrade():
    op.drop_table('document_grants')
    op.drop_index('ix_document_metadata_tenant_id',table_name='document_metadata')
    op.drop_table('document_metadata')
