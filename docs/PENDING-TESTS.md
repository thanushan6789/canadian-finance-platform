# Pending tests (run these on your PC and report results)
Rule: any code written but not executed is listed here with its exact command and expected result.
Report each as PASSED / FAILED / SKIPPED / NOT EXECUTED / BLOCKED in CHECKPOINT.md. Paste failures to the agent.

## 0. One-time setup (Windows PowerShell)
```
cd backend
py -m venv .venv ; .venv\Scripts\Activate.ps1
pip install -r requirements.txt
# Tesseract OCR binary (for OCR test): install from the UB-Mannheim Windows build, add to PATH
cd ..\frontend ; npm install ; npx playwright install chromium
```

| ID | Command (from `backend/` unless noted) | Expected | Status |
|---|---|---|---|
| P-01 | `pytest -q tests/engines tests/test_importers.py tests/test_vault_backup.py tests/test_document_access.py tests/test_extract.py` | all pass; 1 skip only if PyMuPDF absent (these ran PASSED in the authoring sandbox: 48 passed, 1 skipped) | PASSED in sandbox; re-run locally NOT EXECUTED |
| P-02 | `pytest -q tests/test_extract.py -rs` | PDF text test runs (not skipped) once pymupdf installed | NOT EXECUTED |
| P-03 | `pytest -q tests/local/test_api.py` | 6 tests pass: auth required, short password, CSRF, lockout, import preview/commit, net worth 3095.00 | NOT EXECUTED |
| P-04 | `alembic -c alembic_local.ini upgrade head` then `alembic -c alembic_local.ini downgrade base` | creates then drops tables in the local SQLite DB (set FINANCE_DATA_DIR to a temp folder first) | NOT EXECUTED |
| P-05 | `py run.py`, then open http://127.0.0.1:8000/api/health | `{"status":"ok"}`; confirm NOT reachable from another machine on the LAN | NOT EXECUTED |
| P-06 | `cd ../frontend ; npm run build` | TypeScript compiles, Vite builds | NOT EXECUTED |
| P-07 | `cd ../frontend ; npm run dev` with backend running | setup/login works in browser; Dashboard shows net worth (e.g. after creating an account) | NOT EXECUTED |
| P-08 | `pytest -q` (everything) | no failures; PostgreSQL integration tests skip without TEST_DATABASE_URL | NOT EXECUTED |
| P-09 | `alembic upgrade head --sql` (PG chain) | still generates the 85-line PostgreSQL DDL; unchanged by this work | NOT EXECUTED since new code |
| P-10 | Push branch to GitHub and run workflow "Disposable PostgreSQL 17 security gate" | see docs/UNTESTED-REGISTER.md DB-01..DB-08 | NOT RUN |
| P-11 | Manual: OCR a synthetic scanned PNG via `app.extract.ocr_image` | text recovered; flagged if instruction-like | NOT EXECUTED |
| P-12 | Manual: backup then restore the data dir on a second folder using `app.backup`; open restored DB | identical rows; wrong passphrase fails | engine part PASSED in sandbox (tests/test_vault_backup.py); real-DB drill NOT EXECUTED |
| P-13 | Manual: import a synthetic bank CSV in the UI, check preview, approve, re-import same file | second import rejected (409) | NOT EXECUTED |
| P-14 | Verify mortgage schedule against a lender calculator for 3 cases (fixed semi-annual, variable monthly, accelerated biweekly) | payment within $0.01-$0.05 | NOT EXECUTED |
| P-15 | Compare `tax_estimate.estimate` for 2026 against CRA/TaxTips calculators for incomes 60k, 100k, 150k, 250k | agree within rounding after allowing for omitted credits | NOT EXECUTED |
| P-16 | Playwright E2E (not yet written) | author later | NOT IMPLEMENTED |

## Added in checkpoint 4 (all NOT EXECUTED; code compile-checked only)
| ID | Command | Expected | Status |
|---|---|---|---|
| P-17 | `pytest -q tests/local/test_api_ext.py` (from backend/) | 6 tests: tax estimate 2026 (federal 14392.73) and 2025 -> 404; retirement 3 scenarios; vault locked(423)/roundtrip/duplicate(409)/bad type(422); rental principal not deductible; registered account has no ACB while NONREG ACB 500.00 gain 200.00; budget over | NOT EXECUTED |
| P-18 | Push branch; run workflow "Local app tests" on GitHub | backend and frontend jobs green | NOT RUN |
| P-19 | UI manual: Accounts page add/list; Tax Centre estimate for 100000; Retirement three scenarios | renders results, errors shown in alert regions, keyboard operable | NOT EXECUTED |
| P-20 | Manual: unlock vault via API, upload a synthetic PDF, confirm file in %LOCALAPPDATA%\CanadianFinance\vault is not readable text | ciphertext only | NOT EXECUTED |
| P-21 | Manual: confirm SQLite DB contains money as TEXT (e.g. `sqlite3 finance.db "select amount from transactions"`) and `typeof(amount)='text'` | text, not real | NOT EXECUTED |

## Added in checkpoint 5
| ID | Command / action | Expected | Status |
|---|---|---|---|
| P-22 | `pytest -q tests/engines/test_goals_taxcalc.py` | 5 passed | PASSED in sandbox; local re-run NOT EXECUTED |
| P-23 | `pytest -q tests/local/test_api_more.py` (backend/) | 3 tests: reconcile (145.00 ok, 150.00 -> diff 5.00), correction leaves source row unchanged, goals/recurring/tax helpers (cap gains 500.00 at synthetic 0.5 rate; inclusion rate 2 -> 422; RRSP claimable 8000.00) | NOT EXECUTED |
| P-24 | UI: Transactions page, choose a SYNTHETIC CSV, set account ID from Accounts, Preview, Approve; re-import same file | preview shows rows, nothing saved until Approve; second import shows error "already imported" | NOT EXECUTED |
| P-25 | Frontend `npm run build` after adding Transactions.tsx | no TypeScript errors (fix `String.fromCharCode(...)` spread if the compiler complains) | NOT EXECUTED |

## Added in checkpoint 6
| ID | Command / action | Expected | Status |
|---|---|---|---|
| P-26 | `pytest -q tests/engines/test_tax_2025.py` | 4 passed (2025 federal 100000 -> 17057.50; Ontario 100000 -> 6981.67; full 2025 estimate refused) | PASSED in sandbox; local re-run NOT EXECUTED |
| P-27 | Compare 2025 federal/Ontario bracket tax at 100000 against the CRA 2025 T1 calculator or a trusted tool | matches 17057.50 and 6981.67 before credits | NOT EXECUTED |
| P-28 | UI manual: Budgets (set budget, rule, status; Goals section), Documents (unlock, upload, search), Properties, Investments pages | forms submit, results/errors shown, keyboard operable | NOT EXECUTED |
| P-29 | `npm run build` with Pages2.tsx | no TypeScript errors | NOT EXECUTED |
| P-30 | Confirm capital gains inclusion rate currently in force on canada.ca (a Jan 2025 CRA page said a rise to two-thirds from 2026; later reports say cancelled) | owner confirms; value is supplied by the user per calculation | NOT VERIFIED |

## Added in checkpoint 7
| ID | Command / action | Expected | Status |
|---|---|---|---|
| P-31 | `pytest -q tests/engines/test_checkpoint7_engines.py tests/test_scripts_static.py` | 6 passed | PASSED in sandbox; local re-run NOT EXECUTED |
| P-32 | `pytest -q tests/local/test_api_final.py` | 4 tests: brokerage preview/commit idempotent (added 4 then 0), slip reconciliation flags book value diff 100.00, proposed T1 taxable income 55112.50 + evidence zip manifest, backup/audit/settings/login rate-limit 429 | NOT EXECUTED |
| P-33 | `python scripts/freeze_baseline.py`, delete `alembic_local/versions/0001_local_baseline.py`, `alembic -c alembic_local.ini upgrade head` then `downgrade base` | generates 0001_frozen_baseline.py, migration applies and reverses, tables match models | NOT EXECUTED |
| P-34 | After P-33: write a parity test comparing `sqlite_master` tables/columns with `LocalBase.metadata` (agent task) | no drift | NOT IMPLEMENTED |
| P-35 | `python scripts/restore_backup.py <backup.enc> <new folder>` using a backup from Settings; run the app with FINANCE_DATA_DIR set to the restored folder | same accounts/transactions; documents export OK; wrong passphrase fails | NOT EXECUTED |
| P-36 | Playwright: `cd frontend ; npx playwright install chromium ; npm run test:e2e` (initialise e2e DB first with alembic using the same FINANCE_DATABASE_URL) | 2 tests pass (setup/login/account/tax 14392.73; wrong password alert) | NOT EXECUTED |
| P-37 | Real redacted brokerage export through Investments > Brokerage import (map columns) | rows parse; unknown activity types listed as errors; re-import adds 0 | NOT EXECUTED |
| P-38 | Tax Centre > Return preparation with inclusion rate you confirmed on canada.ca; compare with your own T1 working | figures reconcile or differences explained by flagged gaps | NOT EXECUTED |
| P-39 | Confirm BitLocker/Device Encryption is on (ADR-0017) | enabled | NOT EXECUTED |
| P-40 | Security review by hand: confirm port 8000 unreachable from LAN; session cookie HttpOnly+SameSite=Strict in browser dev tools; CSRF header required | as stated | NOT EXECUTED |

## Added in checkpoint 8 (2026 tax completion)
| ID | Command / action | Expected | Status |
|---|---|---|---|
| P-41 | `pytest -q tests/engines/test_tax_2026.py` | 11 tests pass (health premium every band, low-income estimate total 604.83 with tax reduction 245.94, dependant reduction, employment amount credit 210.14, payroll 3519.45/711.00/416.00/1123.07 and 2301.75/465.00/0/815.00) | PASSED in sandbox; local re-run NOT EXECUTED |
| P-42 | `pytest -q tests/local/test_api_final.py` (now 5 tests) | adds blank inclusion rate -> verified rule + flag; /api/tax/payroll, /limits, /estimate at 20000 | NOT EXECUTED |
| P-43 | Compare 2026 estimates (taxable 20k, 40k, 60k, 100k, 150k, 250k) with the CRA/Ontario ON428 worksheet or a trusted calculator, with only BPA and employment amount credits entered | agree to the cent or differences explained by UNVERIFIED credits | NOT EXECUTED |
| P-44 | Verify Ontario Health Premium and tax reduction against the Ontario ON428 form text (not only payroll guide) | matches; if not, fix tax_data_2026.py and record the ON428 URL | NOT EXECUTED |
| P-45 | Confirm 2026 CPP/EI figures and RRSP $33,810 on the CRA pages at filing time | unchanged | NOT EXECUTED |

## Added in checkpoint 9
| ID | Command / action | Expected | Status |
|---|---|---|---|
| P-46 | `pytest -q tests/engines/test_checkpoint7_engines.py` | 6 tests incl. dividend gross-up (1000 eligible + 500 other -> taxable 1955.00, federal DTC 259.20, Ontario DTC 155.17) | PASSED in sandbox; local re-run NOT EXECUTED |
| P-47 | `pytest -q tests/local/test_schema_parity.py` | alembic upgrade/downgrade on temp SQLite; tables/columns equal the models | NOT EXECUTED |
| P-48 | `pytest -q tests/local/test_api_final.py` (6 tests) | adds dividends endpoint and dashboard sections | NOT EXECUTED |
| P-49 | Verify federal DTC 15.0198% / 9.0301% and Ontario DTC 10% / 2.9863% for the tax year on the current CRA/Ontario forms (Schedule 1 line 40425, ON428), then record the URLs | match; otherwise override via rates and fix dividends.py | NOT VERIFIED |
| P-50 | Browser: Dashboard shows tables (net worth, cash flow, property equity, upcoming bills); install as PWA from the browser menu; confirm DevTools > Application shows /api is not cached | as stated | NOT EXECUTED |

## Added in checkpoint 10
| ID | Command / action | Expected | Status |
|---|---|---|---|
| P-51 | `pytest -q tests/engines/test_tax_2025.py tests/engines/test_checkpoint7_engines.py` | 5 + 7 pass (2025 estimate at 100000 = 21932.34: federal 14718.80, Ontario 6337.95, surtax 125.59, premium 750) | PASSED in sandbox; local re-run NOT EXECUTED |
| P-52 | `pytest -q tests/local/test_api_final.py` (7 tests) | adds T1 with dividends entered (total income 2955.00, federal credit 259.20) | NOT EXECUTED |
| P-53 | Compare the 2025 estimate (20k, 60k, 100k, 150k) with the CRA 2025 T1/ON428 worksheet or a trusted calculator; confirm the Ontario figures against the 2025 ON428 form (currently sourced from the July 2025 payroll guide) | agree to the cent | NOT EXECUTED |
| P-54 | UI: Tax Centre > Return preparation with dividends_eligible/other and dividend_rates_confirmed true/false | flags change; credits reported, not applied | NOT EXECUTED |

## Results reported by the owner on Windows (2026-12-18)
| ID | Result |
|---|---|
## Checkpoint 12 (Module G) - all NOT EXECUTED unless stated
| ID | Test | Status |
|---|---|---|
| P-55 | `pytest -q tests/ai` (10 tests, fake providers) | PASSED in authoring sandbox only; re-run on PC |
| P-56 | `pytest -q tests/local/test_api_ai.py` (disabled by default, login required, fake-provider chat, cloud consent grant/revoke, write tools refused) | NOT EXECUTED |
| P-57 | Live Ollama: install Ollama, `ollama pull <model>`, set `FINANCE_OLLAMA_MODEL`, `FINANCE_AI_ENABLED=1`, ask "What was my net worth this month?" and confirm numbers match the Dashboard | NOT EXECUTED |
| P-58 | Cloud provider with a throwaway key: confirm blocked before consent, redaction in the sent payload, revoke works | NOT EXECUTED |
| P-59 | Frontend: AI Assistant nav item appears only when enabled; consent fieldset only for cloud providers | NOT EXECUTED |
| P-60 | Alembic baseline must be re-frozen after the new `ai_consents` table (P-33/P-34) and schema-parity test re-run | NOT EXECUTED |

| P-01 / P-08 | FAILED at collection (18 errors, `No module named 'app'`) because pytest was run without backend on sys.path. Fix shipped in checkpoint 11 (pytest.ini + conftest.py). Re-run NOT EXECUTED yet. |
| P-47 | FAILED at collection for the same reason; re-run pending. |
| P-04 / P-05 | NOT EXECUTED: the command was mistyped with "then" included; also alembic CLI needed `prepend_sys_path` (added to alembic_local.ini in checkpoint 11). |
| P-06 / P-07 | NOT EXECUTED: `vite` not found because `npm install` had not completed. |
Next: re-run `pytest -q -rs` from backend/ and send the new output.
