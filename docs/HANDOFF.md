# Handoff for the next agent (Claude Code, Copilot, Gemini, or another model)
Updated at checkpoint 7 (2026-12-17) by Claude Sonnet 5.5. The repo is the source of truth. Read: CHECKPOINT.md, AGENTS.md, this file, docs/PENDING-TESTS.md, docs/PHASE1-COMPLETION-AUDIT.md, docs/KNOWN-LIMITATIONS.md, docs/MODULE-G-SPEC.md, ADR-0016/0017, docs/rules/*.md.

## 1. Situation
Canadian personal finance/tax platform, two phases only. Phase 1 (local single-user: SQLite, FastAPI, React/TS/Vite, Ollama last) has code for modules A-F; Module G (AI) is intentionally unbuilt. Phase 2 (public multi-tenant, PostgreSQL, RLS, MFA) has not started. The authoring sandbox could not install FastAPI/SQLAlchemy/npm packages, so only the pure-Python layer (engines, importers, vault crypto, backup, extraction helpers) has executed tests (63 passed, 1 skipped). Everything else is compile-checked only. Expect bugs in app/local/*, alembic_local, frontend, and tests/local/*.

## 2. First session (in order)
1. `git status` / branch / log. Preserve uncommitted work. No history rewrites, no force-push, no merging to main.
2. Install: `cd backend && pip install -r requirements.txt`; `cd ../frontend && npm install`.
3. Run `cd backend && python -m pytest -q`; record real results. Fix tests/local/* failures first (never run before).
4. Run `python scripts/freeze_baseline.py`, replace the baseline, `alembic -c alembic_local.ini upgrade head`/`downgrade base`; add the schema-parity test (P-34).
5. `py run.py` + `npm run build` + `npm run dev`; click through every page; fix runtime errors. Run Playwright (P-36).
6. Update docs/PENDING-TESTS.md and CHECKPOINT.md with actual results only.

## 3. Code map
| Area | Path | State |
|---|---|---|
| Engines (Decimal, DB/AI-free) | backend/app/engines/*.py: money, mortgage, acb, ledger, categorize, property, reconcile, retirement, goals, tax_calc, taxrules, tax_data_2026, tax_data_2025, tax_estimate, brokerage, t1, evidence | TESTED-SANDBOX |
| Import preview | backend/app/importers.py | TESTED-SANDBOX |
| Vault crypto, upload validation, encrypted backup/restore | backend/app/vault_crypto.py, backup.py | TESTED-SANDBOX |
| Extraction/classification | backend/app/extract.py | classifier tested; PyMuPDF/OCR paths NOT RUN |
| SQLite models/db/auth | backend/app/local/{config,db,models,auth}.py | UNRUN |
| API routes | backend/app/local/{main,routes_ext,routes_more,routes_final}.py | UNRUN |
| Migrations (SQLite) | backend/alembic_local/, scripts/freeze_baseline.py, scripts/restore_backup.py | UNRUN |
| API tests | backend/tests/local/test_api*.py (3 files) | NOT EXECUTED |
| Frontend | frontend/src/{App,Pages,Pages2,Pages3,Transactions,api}.tsx/ts | UNRUN |
| E2E | frontend/playwright.config.ts, e2e/smoke.spec.ts | NOT EXECUTED |
| PostgreSQL prototype (Phase 2) | backend/app/models.py, document_models.py, alembic/versions/0004,0005, tests/test_live_postgres.py | DO NOT EDIT; unverified |
| CI | .github/workflows/local-tests.yml, document-postgres.yml | NEVER RUN |

## 4. Rules you must keep
Decimal for all money/tax; engines never import DB or AI. Source rows immutable, corrections separate; imports preview-then-approve and re-derived server-side. Slips never auto-trusted. Tax rules only from official canada.ca/Ontario pages with URL + verification date; never reuse another year; inclusion rate and unverified credits are explicit inputs/flags; nothing is filed. Do not edit Alembic 0004/0005 or PostgreSQL files; no fake RLS on SQLite; tenant_id on every domain table. No real data/secrets in Git. 3-8 file checkpoints; CHECKPOINT.md under 40 lines; list every unrun test in docs/PENDING-TESTS.md. No Phase 2 until Phase 1 is verified and approved.

## 5. Remaining work, in order
A. Fix everything the first real run exposes (P-01..P-40).
B. Freeze baseline + parity test (P-33/P-34).
C. Official-source tax gaps (2026 health premium, Ontario tax reduction, CPP/EI amounts, RRSP/TFSA/FHSA limits, inclusion rate were completed in checkpoint 8): 2025 CPP/EI amounts; apply dividend credits and CPP/EI treatment inside the estimate; other federal/Ontario credits (age, pension, tuition, donations, medical); CPP/EI tax treatment (base CPP and EI credits, enhanced CPP deduction); dividend credits: wire engines/dividends.py into proposed T1 and estimate once rates are verified (P-49); verify health premium and reduction against ON428 (P-44). Each as a versioned rule with URL/date and a hand-computed test.
D. Wealthsimple preset after the owner supplies a redacted export; transfers between accounts; corporate actions UI; superficial-loss computation (currently flagged only); foreign-currency ACB (currently unsupported).
E. UX polish: replace JSON dumps with tables/charts (dashboard: assets, liabilities, net worth, income, expenses, cash flow, investments, property equity, upcoming bills, mortgage renewals), responsive layout, accessibility pass, document review/approve UI, transaction correction UI, account reconciliation UI, property/mortgage amortization table, retirement charts, recurring-bill confirmation UI, PWA manifest/service worker.
F. Mortgage engine vs lender (P-14); variable-rate history; renewal reminders UI.
G. Security hardening: owner decision on ADR-0017; secure-cookie flag handling; audit viewer filters; dependency pinning (requirements lock); login/lockout tests with time travel; file-upload fuzz tests.
H. Backup/restore drill on real data copy (P-12/P-35); document restore steps.
I. Module G (AI) per docs/MODULE-G-SPEC.md, LAST.
J. Re-run the 20-criteria audit (docs/PHASE1-COMPLETION-AUDIT.md); only then request owner approval to mark Phase 1 complete.

## 6. Owner decisions still open
Original backend copy (auth/MFA/Redis/PostgreSQL)? Redacted Wealthsimple export? First tax year (2025 return vs 2026 planning)? Approve ADR-0017? Confirmed capital gains inclusion rate?

## 7. Commit instructions (owner)
Branches in the sandbox are not on GitHub. Copy the zip over your clone, `git checkout -b phase1/local-app`, `git status` (no .env, *.db, vault/, backups/, statements), commit, `git push -u origin phase1/local-app`, open a PR, do not merge without review.

## 8. Risks
Unrun app layer; partial tax coverage; mortgage balance approximation; SQLite not app-encrypted; minimal UI; PostgreSQL gate unverified.
