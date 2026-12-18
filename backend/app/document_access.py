"""Pure, deny-by-default authorization for document metadata."""
from dataclasses import dataclass
from uuid import UUID

@dataclass(frozen=True)
class Identity:
    tenant_id: UUID
    membership_id: UUID
    active: bool

@dataclass(frozen=True)
class Document:
    id: UUID
    tenant_id: UUID
    owner_membership_id: UUID
    sha256: str
    encrypted_object_key: str

@dataclass(frozen=True)
class Grant:
    tenant_id: UUID
    document_id: UUID
    membership_id: UUID
    permission: str
    active: bool

def allowed(actor: Identity, doc: Document, grants: list[Grant], operation: str) -> bool:
    if not actor.active or actor.tenant_id != doc.tenant_id or operation not in ('read','write'):
        return False
    if actor.membership_id == doc.owner_membership_id:
        return True
    return any(g.active and g.tenant_id == doc.tenant_id and g.document_id == doc.id
               and g.membership_id == actor.membership_id
               and (g.permission == operation or (g.permission == 'write' and operation == 'read'))
               for g in grants)
