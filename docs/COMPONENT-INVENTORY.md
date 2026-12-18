# Component inventory (assessed 2026-12-17, branch assessment/phase1-baseline)
Evidence: cloned main @ 54dea0f; ran `pytest tests/test_document_access.py` (3 passed). Other tests NOT EXECUTED: sqlalchemy/alembic/fastapi not installed, pip network disabled in this session.

| Component | Class | Notes |
|---|---|---|
| document_access.py (deny-by-default authz function) | Working and tested | 3 unit tests passed; pure Python, reusable in both phases |
| Tenant / Membership / DocumentMetadata / DocumentGrant models | Implemented but unverified | Use postgresql.UUID; static DDL tests not executed here; need portable types for SQLite |
| Alembic 0004 (reconstructed baseline) | Unsafe | Explicitly NOT the original signed-proof migration; never apply to an existing DB |
| Alembic 0005 document metadata + FORCE RLS | Implemented but unverified | Default-deny only; no policies, so runtime role sees nothing |
| PostgreSQL RLS, signed tenant identity, grants policies | Deferred to Phase 2 | Not implemented (UNTESTED-REGISTER DB-03/05/07) |
| GitHub Actions PG17 workflow | Implemented but unverified | Never run; `-x ci=true` is passed but unused by env.py |
| FastAPI app, auth, Argon2id, sessions, MFA, Redis | Missing | Described as prior work but absent from repo |
| Encryption interfaces, audit log, backup/restore | Missing | |
| Frontend (React/Vite) | Missing | |
| Modules A-G (finance, vault, property, investments, tax, retirement, AI) | Missing | |
| docs/rules/*.md | Missing | Planned for checkpoint 1 |
| migration-preview.sql | Partial | Offline PG DDL preview, committed artifact |

Reusable: access function, model constraints (composite tenant FKs), ADR-0015, verification register.
Risks: `main` contains only ~475 lines; earlier backend/auth/MFA work appears lost (CHECKPOINT confirms "prior main repository absent"). Recover it from the owner's local copies if they exist before rebuilding.

## Update at checkpoint 7 (supersedes the "Missing" rows above)
Working and tested (sandbox): engines (mortgage, ACB, ledger, categorize, property, reconcile, retirement, goals, tax_calc, tax rules/2026/2025-partial/estimator, brokerage parser, T1 summary, evidence), importers, vault crypto, encrypted backup.
Implemented but unverified: SQLite app/API/auth, alembic_local, backup/audit/retention/rate-limit routes, all React pages, Playwright scaffold, CI workflows, PDF/OCR extraction.
Partial: tax coverage, brokerage import (generic), UI polish.
Missing: Module G (AI), Wealthsimple preset, dividend gross-up/credits, superficial-loss computation, DB-at-rest encryption, malware scanning.
Unsafe: PostgreSQL 0004 reconstruction (unchanged). Deferred to Phase 2: RLS, multi-tenant, MFA, Redis workers, production deployment.
