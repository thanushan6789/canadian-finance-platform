from uuid import uuid4
from app.document_access import Identity, Document, Grant, allowed

def test_private_by_default_and_explicit_read():
    tenant=uuid4(); member=uuid4(); doc=Document(uuid4(),tenant,uuid4(),'a'*64,'opaque-key')
    actor=Identity(tenant,member,True)
    assert not allowed(actor,doc,[],'read')
    grant=Grant(tenant,doc.id,member,'read',True)
    assert allowed(actor,doc,[grant],'read')
    assert not allowed(actor,doc,[grant],'write')

def test_cross_tenant_and_inactive_denied():
    tenant,other=uuid4(),uuid4(); member=uuid4()
    doc=Document(uuid4(),other,member,'b'*64,'opaque-key')
    assert not allowed(Identity(tenant,member,True),doc,[],'read')
    assert not allowed(Identity(other,member,False),doc,[],'read')
    assert not allowed(Identity(other,member,True),doc,[],'delete')

def test_revoked_grant_denied():
    tenant=uuid4(); member=uuid4(); doc=Document(uuid4(),tenant,uuid4(),'c'*64,'opaque-key')
    assert not allowed(Identity(tenant,member,True),doc,[Grant(tenant,doc.id,member,'write',False)],'read')
