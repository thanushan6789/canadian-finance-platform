"""Reconstructed identity baseline; NOT equivalent to lost signed-proof migration.
Revision ID: 0004_signed_tenant_proof
Revises:
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID
revision='0004_signed_tenant_proof'
down_revision=None
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('tenants',sa.Column('id',UUID(as_uuid=True),primary_key=True),sa.Column('name',sa.String(120),nullable=False))
    op.create_table('memberships',sa.Column('id',UUID(as_uuid=True),primary_key=True),sa.Column('tenant_id',UUID(as_uuid=True),sa.ForeignKey('tenants.id'),nullable=False),sa.Column('user_id',UUID(as_uuid=True),nullable=False),sa.Column('role',sa.String(20),nullable=False),sa.UniqueConstraint('tenant_id','id',name='uq_membership_tenant_id'))
    for table in ('tenants','memberships'):
        op.execute(f'ALTER TABLE {table} ENABLE ROW LEVEL SECURITY')
        op.execute(f'ALTER TABLE {table} FORCE ROW LEVEL SECURITY')
        op.execute(f'REVOKE ALL ON {table} FROM PUBLIC')

def downgrade():
    op.drop_table('memberships')
    op.drop_table('tenants')
