# Owner checklist: do these before handing over to another agent
Tick each box. Paste any failure output into the next agent's first message. Never put real financial data in the repo or in GitHub.

## A. Put the code on GitHub (about 10 minutes)
- [ ] 1. Unzip `canadian-finance-platform-handoff.zip` into a NEW folder (not over your clone yet).
- [ ] 2. In your existing clone (`canadian-finance-platform`), run `git status`. If you have uncommitted work, commit or stash it first.
- [ ] 3. `git checkout -b phase1/local-app`
- [ ] 4. Copy the unzipped files over the clone (keep your `.git` folder). Overwrite when asked.
- [ ] 5. `git status` and review the list. Make sure there is NO `.env`, `*.db`, `*.sqlite3`, `vault/`, `backups/`, `*.key`, bank statements or tax slips. `.gitignore` covers most of these, but check.
- [ ] 6. `git add -A` then `git commit -m "Phase 1 local app: engines, SQLite API, vault, frontend scaffold, handoff docs"`
- [ ] 7. `git push -u origin phase1/local-app`
- [ ] 8. On github.com, open the repo. Confirm the branch exists, `docs/HANDOFF.md` is visible, and no personal data is present.
- [ ] 9. Open a Pull Request into `main` but do NOT merge yet. Keep it as the review point.
- [ ] 10. Repo is public: you are fine as long as no real data is committed. Consider making it private (Settings > General > Danger Zone) since it will hold tax logic and later your workflow history.
- [ ] 11. Settings > Actions > General: make sure Actions are enabled. Settings > Secrets: do NOT add real secrets; CI uses synthetic values only.

## B. Install prerequisites on your Windows PC
- [ ] Python 3.12+ (python.org, tick "Add to PATH"); check `py --version`
- [ ] Node 20+ (nodejs.org); check `node -v` and `npm -v`
- [ ] Git; check `git --version`
- [ ] Tesseract OCR (UB-Mannheim Windows build), add to PATH; check `tesseract --version` (only needed for OCR test)
- [ ] Optional now, needed later: Ollama (ollama.com) for the AI assistant

## C. Run the automated tests (PowerShell, from the repo folder)
```
cd backend
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pytest -q -rs
```
- [ ] C1. Record the summary line (passed/failed/skipped). Expected: PostgreSQL integration tests skip (no TEST_DATABASE_URL); everything else should pass. The sandbox already passed 48 of the engine/importer/vault tests.
- [ ] C2. If `tests/local/*` fail, copy the full traceback. These were never run before.
- [ ] C3. `set FINANCE_DATA_DIR=%TEMP%\cf-test` (cmd) or `$env:FINANCE_DATA_DIR="$env:TEMP\cf-test"` (PowerShell), then `alembic -c alembic_local.ini upgrade head`, then `alembic -c alembic_local.ini downgrade base`. Both should succeed.
- [ ] C4. `cd ..\frontend ; npm install ; npm run build`. Should finish without TypeScript errors.

## D. Manual app checks (two terminals)
Terminal 1: `cd backend ; py run.py`. Terminal 2: `cd frontend ; npm run dev`. Open http://127.0.0.1:5173
- [ ] D1. Health: http://127.0.0.1:8000/api/health shows `{"status":"ok"}`.
- [ ] D2. Localhost only: from your phone or another PC on your network, http://YOUR-PC-IP:8000 must NOT load.
- [ ] D3. First screen asks to create an account. Try a short password (under 12 characters): rejected.
- [ ] D4. Create account, sign in. Wrong password 5 times: login locks for 15 minutes.
- [ ] D5. Accounts page: add a Chequing (bank) and a Visa (credit_card). They appear in the list.
- [ ] D6. Dashboard shows net worth, assets and liabilities.
- [ ] D7. Tax Centre: year 2026, income 100000. Expect federal tax 14392.73, Ontario basic tax 6284.52, surtax 93.30, health premium 750. Try year 2025: must give a "no verified rule" error. Try income 30000: total is withheld with a limitation message.
- [ ] D8. Retirement: enter sample assumptions; three scenarios appear (conservative < expected < optimistic assets at retirement).
- [ ] D9. Keyboard only: Tab through the nav and forms; every control reachable and visible focus.
- [ ] D10. Errors: stop the backend and reload. A readable error appears, not a blank page.

## E. Checks that need a tool (until the UI pages exist)
Use http://127.0.0.1:8000 with a REST client (Bruno/Postman) or the interactive steps the next agent builds. Log in first via POST /api/auth/login; send the returned csrf_token as header `X-CSRF-Token` on POST requests.
- [ ] E1. Import: create a tiny SYNTHETIC CSV (Date,Description,Amount). POST /api/imports/preview shows rows and nothing is saved. POST /api/imports/commit saves. Posting the same file again returns 409.
- [ ] E2. Vault: POST /api/vault/unlock with a 12+ character passphrase; POST /api/documents with a synthetic PDF; open the file in `%LOCALAPPDATA%\CanadianFinance\vault\` in Notepad: must be unreadable ciphertext. Export it back and compare with the original (identical). Upload a .exe renamed .pdf: rejected.
- [ ] E3. Database check: `sqlite3 %LOCALAPPDATA%\CanadianFinance\finance.db "select typeof(amount) from transactions limit 1"` returns `text`.
- [ ] E4. Backup/restore drill: use `app.backup.create_backup` on a COPY of the data folder, restore to a new folder, confirm identical files; confirm a wrong passphrase fails.
- [ ] E5. Mortgage: create a property + mortgage via the API with a loan you can check against your lender or a Canadian mortgage calculator (3 cases: fixed semi-annual monthly, variable monthly, accelerated bi-weekly). Payment should match within a few cents. Report differences.
- [ ] E6. Tax: compare the estimate with the CRA or a trusted tax calculator for incomes 60k, 100k, 150k, 250k. Differences are expected only from credits not yet implemented.
- [ ] E7. Rental: add rent income and a "Mortgage principal" expense; report must show principal NOT in candidate deductible expenses.
- [ ] E8. OCR: run `app.extract.ocr_image` on a synthetic scanned PNG; text recovered.

## F. GitHub Actions (after pushing)
- [ ] F1. Actions tab > "Local app tests" runs on push. Record green or red; open failed steps and copy the log.
- [ ] F2. Actions > "Disposable PostgreSQL 17 security gate" > Run workflow. This is Phase 2 groundwork and may fail: the migration chain 0004 is a reconstruction. Record the result only; do not fix yet.

## G. Gather things the next agent needs
- [ ] G1. Does a copy of your ORIGINAL backend (auth, MFA, Redis, PostgreSQL work) exist anywhere (old laptop, other GitHub repo, Copilot/Claude session export)? Note the location.
- [ ] G2. Export a Wealthsimple activity CSV, then REDACT it (replace real amounts/dates/names with fake ones, keep column headers and formats). Save as `samples/wealthsimple_synthetic.csv` outside Git until redacted.
- [ ] G3. Decide the first tax year to support (2025 return vs 2026 planning).
- [ ] G4. Decide how to protect the SQLite file at rest (BitLocker/OS encryption is the simplest; SQLCipher is stronger but adds a dependency).
- [ ] G5. Confirm the repo should be private.

## H. Hand over
- [ ] H1. Update `CHECKPOINT.md` Test Status with the real C/D/E/F results (PASSED/FAILED/SKIPPED/NOT EXECUTED) and update statuses in `docs/PENDING-TESTS.md`.
- [ ] H2. Commit and push those updates.
- [ ] H3. Start the new agent in the repo folder and paste `docs/NEXT-AGENT-PROMPT.md`, followed by your failure logs and answers to section G.

## I. Added at checkpoint 7
- [ ] I1. Run `python scripts/freeze_baseline.py`, delete `alembic_local/versions/0001_local_baseline.py`, then `alembic -c alembic_local.ini upgrade head` (P-33).
- [ ] I2. Turn on BitLocker/Device Encryption and tell the agent whether you approve ADR-0017.
- [ ] I3. Confirm the capital gains inclusion rate on canada.ca and use it in Tax Centre > Return preparation (P-30, P-38).
- [ ] I4. Create a backup in Settings, then restore it into a new folder with scripts/restore_backup.py and open the app on it (P-35).
- [ ] I5. Run Playwright (P-36) and the full list in docs/PENDING-TESTS.md P-31..P-40.
- [ ] I6. Importing a redacted brokerage export through Investments (P-37); send a sample to the agent for a vendor preset.
