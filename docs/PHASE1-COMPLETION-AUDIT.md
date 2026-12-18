# Phase 1 completion audit (against the 20 criteria). Honest status as of checkpoint 7.
Legend: CODE = written; TESTED-SANDBOX = engine tests passed in authoring sandbox; NOT VERIFIED = never run on owner's PC.
| # | Criterion | Status |
|---|---|---|
| 1 | Starts locally on Windows | CODE, NOT VERIFIED (P-05) |
| 2 | React connects to FastAPI | CODE, NOT VERIFIED (P-07) |
| 3 | SQLite initializes (Alembic) | CODE, NOT VERIFIED (P-04); freeze baseline script provided |
| 4 | Local authentication | CODE (Argon2id, lockout, CSRF, IP rate limit), NOT VERIFIED (P-03) |
| 5 | Accounts and transactions | CODE, NOT VERIFIED |
| 6 | CSV/Excel imports | engine TESTED-SANDBOX; API/UI NOT VERIFIED |
| 7 | Budgets and cash flow | engines TESTED-SANDBOX; API/UI NOT VERIFIED |
| 8 | Net worth | engine TESTED-SANDBOX; API NOT VERIFIED |
| 9 | Document Vault with encryption | crypto TESTED-SANDBOX; API/UI/OCR NOT VERIFIED |
| 10 | Property and mortgage | engines TESTED-SANDBOX; API/UI NOT VERIFIED; mortgage vs lender NOT VERIFIED |
| 11 | Investments and ACB | ACB TESTED-SANDBOX; brokerage import generic only; API/UI NOT VERIFIED |
| 12 | Canadian tax calculations | 2026 federal+ON estimate (BPA, employment amount, ON reduction/surtax/health premium, payroll amounts) TESTED-SANDBOX; 2025 estimate available (payroll-guide figures); credit gaps in KNOWN-LIMITATIONS |
| 13 | Retirement projections | engine TESTED-SANDBOX; API/UI NOT VERIFIED |
| 14 | AI Assistant via Ollama | NOT STARTED (docs/MODULE-G-SPEC.md) |
| 15 | Core automated tests pass | sandbox subset PASSED; full suite NOT EXECUTED |
| 16 | Backup and restore verified | crypto/tar TESTED-SANDBOX; real DB drill NOT EXECUTED (P-12) |
| 17 | No real data in Git | .gitignore in place; owner must check `git status` before pushing |
| 18 | Install instructions | docs/INSTALL-WINDOWS.md written, NOT VERIFIED on a clean PC |
| 19 | Known limitations documented | docs/KNOWN-LIMITATIONS.md |
| 20 | CHECKPOINT.md accurate | maintained each checkpoint |
Verdict: Phase 1 is NOT complete. Blocking: unrun app layer, AI assistant, owner verification.
