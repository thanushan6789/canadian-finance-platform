# ADR-0015: Authorized document metadata boundary
Status: Design/code prototype, not validated against live PostgreSQL.
DocumentMetadata is tenant-scoped, owner-bound and stores only SHA-256 and an opaque encrypted object key. DocumentGrant has a composite tenant/document FK and read/write grants. API authorization is private-by-default, independently checked before any storage retrieval. Document state begins `quarantined`.
No public upload/download endpoints are permitted until PostgreSQL FORCE RLS, trusted tenant/user binding, membership-to-document-grant composite FK, quarantine scanning, audit, encryption keys and restore drill pass. `app.tenant_id` set by application SQL is not sufficient proof of identity.
