# Verification register: security gates
Status is based on commands actually run, not workflow configuration.
| ID | Test / control | Status | Reason / exit condition |
|---|---|---|---|
| DB-01 | PostgreSQL 17 live Alembic upgrade/downgrade | NOT RUN | No PostgreSQL/Docker/CI access; execute disposable PG17 workflow and capture job log. |
| DB-02 | Restricted runtime role, no BYPASSRLS, FORCE RLS | NOT RUN | Requires PG17 owner and runtime connections. |
| DB-03 | Two synthetic households: authorized same-tenant reads | NOT IMPLEMENTED | Current RLS is default-deny, no trusted identity policy. |
| DB-04 | Cross-household reads/writes and forged tenant setting | PARTIAL TEST CREATED, NOT RUN | Requires live PG17 and seeded synthetic records; default-deny alone is insufficient. |
| DB-05 | Same-tenant document grant read/write and revoke | NOT IMPLEMENTED | DB-side member identity and grant policies pending. |
| DB-06 | Cross-tenant composite FK enforcement | STATIC DDL CHECK ONLY | Requires live insert tests. |
| DB-07 | Signed tenant proof authenticity, expiry, replay | NOT IMPLEMENTED IN RECONSTRUCTED BASELINE | Original signed proof revision unavailable. |
| DB-08 | Runtime session pooling context reset | NOT RUN | Requires live pooled DB connections. |
| SEC-01 | Live Redis session revocation, MFA, CSRF | NOT RUN | Earlier modules absent from current reconstructed candidate. |
| SEC-02 | Encrypted PostgreSQL backup/restore/key recovery | NOT RUN | Requires backup engine and disposable DB. |
| VAULT-01 | Malware quarantine, PDF upload and encrypted download | NOT ENABLED | Await all security gates. |
| CI-01 | GitHub Actions workflow execution | NOT RUN | No GitHub repository credentials or Actions execution connector available. |
| LOCAL-01 | Unit/static tests | 5 PASSED, 2 SKIPPED, 1 WARNING | `cd backend && python -m pytest -q` executed. |
| LOCAL-02 | Alembic SQL offline generation | PASSED | `python -m alembic upgrade head --sql` executed; not a database migration. |

## How to execute the existing GitHub Actions workflow
1. Create a **private** GitHub repository and add the contents of the ZIP at repository root, including `.github/workflows/document-postgres.yml`.
2. Enable GitHub Actions in the repository; open **Actions > Disposable PostgreSQL 17 security gate > Run workflow** (or push a branch).
3. Inspect each step: PostgreSQL 17 health, role creation, migration upgrade, grants, integration pytest. Download/save the full job log.
4. Do not mark DB-03/05/07 passed merely because default-deny checks pass. Reconcile original migration 0004 first; this candidate's 0004 is a reconstructed baseline.
5. Do not upload real bank, tax, or family records to GitHub. Use synthetic data only.

## Acceptance criteria
No skipped integration tests, no owner/BYPASSRLS runtime connection, successful same-tenant authorized access and denial of all cross-tenant access, failed forged tenant identity, successful grant/revoke, successful migration rollback, and verified encrypted backup restoration. Until then: security gate FAILED/UNVERIFIED.
