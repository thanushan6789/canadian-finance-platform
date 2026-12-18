"""Tenant-scoped vault metadata, sharing and ownership constraints."""
import uuid
from sqlalchemy import CheckConstraint, ForeignKeyConstraint, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column
from app.base import Base


class DocumentMetadata(Base):
    __tablename__ = 'document_metadata'
    __table_args__ = (
        UniqueConstraint('tenant_id','id',name='uq_document_tenant_id'),
        ForeignKeyConstraint(['tenant_id','owner_membership_id'],['memberships.tenant_id','memberships.id'],name='fk_document_owner_same_tenant'),
        CheckConstraint("state IN ('quarantined','approved','rejected')",name='ck_document_state'),
    )
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    owner_membership_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    encrypted_object_key: Mapped[str] = mapped_column(String(255), nullable=False)
    state: Mapped[str] = mapped_column(String(20), nullable=False, default='quarantined')

class DocumentGrant(Base):
    __tablename__ = 'document_grants'
    __table_args__ = (
        ForeignKeyConstraint(['tenant_id','document_id'],['document_metadata.tenant_id','document_metadata.id'],name='fk_document_grant_same_tenant'),
        ForeignKeyConstraint(['tenant_id','membership_id'],['memberships.tenant_id','memberships.id'],name='fk_document_grantee_same_tenant'),
        CheckConstraint("permission IN ('read','write')",name='ck_document_permission'),
        UniqueConstraint('tenant_id','document_id','membership_id',name='uq_document_grantee'),
    )
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    document_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    membership_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    permission: Mapped[str] = mapped_column(String(10), nullable=False)
