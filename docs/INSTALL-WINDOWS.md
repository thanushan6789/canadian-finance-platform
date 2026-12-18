# Local installation (Windows 10/11) - Phase 1
Status: written but NOT yet verified on a clean PC. Report any step that fails.
1. Install Python 3.12+ (tick "Add to PATH"), Node 20+, Git. Optional: Tesseract OCR (UB-Mannheim build) for scanned documents.
2. Turn on BitLocker / Device Encryption (ADR-0017). The app does not encrypt the SQLite file itself.
3. Clone the repo and open PowerShell in it.
4. Backend:
```
cd backend
py -m venv .venv ; .venv\Scripts\Activate.ps1
pip install -r requirements.txt
python scripts/freeze_baseline.py        # once, before first real use; delete alembic_local/versions/0001_local_baseline.py afterwards
alembic -c alembic_local.ini upgrade head
py run.py                                 # serves http://127.0.0.1:8000 only
```
5. Frontend (second terminal): `cd frontend ; npm install ; npm run dev` then open http://127.0.0.1:5173
6. First visit: create the local account (12+ character password). Then use Settings to create an encrypted backup; copy it to another drive.
7. Data location: `%LOCALAPPDATA%\CanadianFinance\` (database, `vault\`, `backups\`). Override with FINANCE_DATA_DIR. Never commit this folder.
8. Restore: `python scripts/restore_backup.py <backup.enc> <new-empty-folder>`; set FINANCE_DATA_DIR to that folder.
9. Do not expose port 8000 to the network. The app binds 127.0.0.1 only; do not change that or port-forward it.
