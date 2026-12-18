# Integration and PostgreSQL 17 security gate
This package is a reconstructed *integration candidate*, not a merge into the unavailable historical main repository.
The 0004 revision is a minimal reconstructed identity baseline and intentionally **does not implement signed tenant proof**. It is not a drop-in replacement for the earlier 0004 migration. Reconcile against the real revision history before deploying.
## Validation
Run `cd backend && python -m pytest -q` for static and unit tests.
Run `python -m alembic upgrade head --sql` to inspect PostgreSQL DDL without applying it.
For disposable PostgreSQL 17, create separate owner and restricted runtime roles; apply migrations with the owner, grant runtime SELECT to the three protected tables, and set TEST_DATABASE_URL to the restricted runtime DSN before `pytest -m integration`. Do not use superuser, owner, or BYPASSRLS credentials for isolation tests.
The default-deny policies intentionally block all runtime rows, including legitimate member access. The tests therefore do not establish functional sharing or authenticated tenant identity. Signed identity, proof replay resistance, cross-tenant writes, two-household member grants, and restoration tests remain mandatory.
## Security decision
Do not enable upload/download routes or use real financial documents. No live PostgreSQL tests have run in this environment.

A GitHub Actions workflow provisions disposable PostgreSQL 17 and runs the live tests, but this workflow has not been executed. These checks establish only default-deny, not successful cross-household sharing.
