# ADR-0016: Two-phase architecture (local first, then public multi-tenant)
Status: Accepted (proposed by assessment checkpoint; needs owner approval)
Date: 2026-12-17

## Decision
- Phase 1: single-user local Windows app. FastAPI + React/TS/Vite, SQLite, encrypted local file vault, localhost only, Ollama AI last.
- Phase 2: same codebase hardened for public multi-tenant use. PostgreSQL, MFA, RBAC, RLS, Redis workers, HTTPS, monitoring.
- Modular monolith. Calculation engines (finance, tax, retirement) are pure Python/Decimal with no DB or AI imports.
- Every domain table carries tenant_id; Phase 1 uses one fixed local tenant. No fake RLS on SQLite.

## Database strategy (SQLite without touching PostgreSQL history)
- Existing Alembic chain `0004 -> 0005` stays untouched under `backend/alembic/versions/` (PostgreSQL-only: UUID dialect type, RLS, REVOKE).
- Add a separate Alembic environment `backend/alembic_local/` with its own `versions/` and baseline for SQLite. Selected by `APP_PROFILE=local`.
- Domain models use portable types (`sa.Uuid`, `sa.Numeric` stored as string-backed Decimal on SQLite, `sa.JSON`), not `postgresql.UUID`. Existing models.py/document_models.py are PG-specific and get a portable refactor, documented in a later ADR, not rewritten silently.
- SQLite -> PostgreSQL: export via application-level JSON/CSV with checksums, load into a freshly migrated PG schema, reconcile row counts and balances. Never rely on copying the SQLite file or reusing local migrations.

## Consequences
- Two migration trees must be kept in sync by schema-parity tests.
- Phase 2 security gates (docs/UNTESTED-REGISTER.md) remain mandatory before any public deployment.
