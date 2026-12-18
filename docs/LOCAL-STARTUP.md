# Minimum local startup requirements (Phase 1, Windows)
Required: Python 3.12+, Node 20+ and npm, Git. Optional: Tesseract (OCR, Module B), Ollama (Module G).
Commands (code written, NOT YET EXECUTED by the author; report results in CHECKPOINT.md):
1. `cd backend && py -m venv .venv && .venv\Scripts\activate && pip install -r requirements.txt`
2. `alembic -c alembic_local.ini upgrade head`
3. `py run.py` (binds 127.0.0.1:8000), then `pytest -q` including tests/local
4. `cd frontend && npm install && npm run dev` (Vite proxies /api to 127.0.0.1:8000)
Local data dir (git-ignored): `%LOCALAPPDATA%\CanadianFinance\` with db, encrypted vault, backups. Secrets via Windows Credential Manager or a passphrase-derived key; never in the repo.
