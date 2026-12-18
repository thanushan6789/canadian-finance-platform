"""Shared identity and vault metadata registry (reconstructed baseline)."""
import uuid
from sqlalchemy import ForeignKeyConstraint, UniqueConstraint, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column
from app.base import Base

class Tenant(Base):
    __tablename__ = 'tenants'
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(120), nullable=False)

class Membership(Base):
    __tablename__ = 'memberships'
    __table_args__ = (UniqueConstraint('tenant_id','id',name='uq_membership_tenant_id'),
                      ForeignKeyConstraint(['tenant_id'], ['tenants.id']),)
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default='member')

from app.document_models import DocumentMetadata, DocumentGrant  # noqa: E402,F401
