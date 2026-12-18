BEGIN;

CREATE TABLE alembic_version (
    version_num VARCHAR(32) NOT NULL, 
    CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);

-- Running upgrade  -> 0004_signed_tenant_proof

CREATE TABLE tenants (
    id UUID NOT NULL, 
    name VARCHAR(120) NOT NULL, 
    PRIMARY KEY (id)
);

CREATE TABLE memberships (
    id UUID NOT NULL, 
    tenant_id UUID NOT NULL, 
    user_id UUID NOT NULL, 
    role VARCHAR(20) NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT uq_membership_tenant_id UNIQUE (tenant_id, id), 
    FOREIGN KEY(tenant_id) REFERENCES tenants (id)
);

ALTER TABLE tenants ENABLE ROW LEVEL SECURITY;

ALTER TABLE tenants FORCE ROW LEVEL SECURITY;

REVOKE ALL ON tenants FROM PUBLIC;

ALTER TABLE memberships ENABLE ROW LEVEL SECURITY;

ALTER TABLE memberships FORCE ROW LEVEL SECURITY;

REVOKE ALL ON memberships FROM PUBLIC;

INSERT INTO alembic_version (version_num) VALUES ('0004_signed_tenant_proof') RETURNING alembic_version.version_num;

-- Running upgrade 0004_signed_tenant_proof -> 0005_document_metadata

CREATE TABLE document_metadata (
    id UUID NOT NULL, 
    tenant_id UUID NOT NULL, 
    owner_membership_id UUID NOT NULL, 
    sha256 VARCHAR(64) NOT NULL, 
    encrypted_object_key VARCHAR(255) NOT NULL, 
    state VARCHAR(20) DEFAULT 'quarantined' NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT uq_document_tenant_id UNIQUE (tenant_id, id), 
    CONSTRAINT fk_document_owner_same_tenant FOREIGN KEY(tenant_id, owner_membership_id) REFERENCES memberships (tenant_id, id), 
    CONSTRAINT ck_document_state CHECK (state IN ('quarantined','approved','rejected'))
);

CREATE INDEX ix_document_metadata_tenant_id ON document_metadata (tenant_id);

CREATE TABLE document_grants (
    id UUID NOT NULL, 
    tenant_id UUID NOT NULL, 
    document_id UUID NOT NULL, 
    membership_id UUID NOT NULL, 
    permission VARCHAR(10) NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT fk_document_grant_same_tenant FOREIGN KEY(tenant_id, document_id) REFERENCES document_metadata (tenant_id, id), 
    CONSTRAINT fk_document_grantee_same_tenant FOREIGN KEY(tenant_id, membership_id) REFERENCES memberships (tenant_id, id), 
    CONSTRAINT uq_document_grantee UNIQUE (tenant_id, document_id, membership_id), 
    CONSTRAINT ck_document_permission CHECK (permission IN ('read','write'))
);

ALTER TABLE document_metadata ENABLE ROW LEVEL SECURITY;

ALTER TABLE document_metadata FORCE ROW LEVEL SECURITY;

REVOKE ALL ON document_metadata FROM PUBLIC;

ALTER TABLE document_grants ENABLE ROW LEVEL SECURITY;

ALTER TABLE document_grants FORCE ROW LEVEL SECURITY;

REVOKE ALL ON document_grants FROM PUBLIC;

UPDATE alembic_version SET version_num='0005_document_metadata' WHERE alembic_version.version_num = '0004_signed_tenant_proof';

COMMIT;

