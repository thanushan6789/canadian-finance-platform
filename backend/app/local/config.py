"""Phase 1 local settings. Data lives outside the repo; nothing secret is committed."""
import os
from pathlib import Path

LOCAL_TENANT_ID = "00000000-0000-0000-0000-000000000001"   # one fixed tenant in Phase 1
HOST = "127.0.0.1"                                          # localhost only, never 0.0.0.0
PORT = int(os.getenv("FINANCE_PORT", "8000"))
SESSION_HOURS = int(os.getenv("FINANCE_SESSION_HOURS", "8"))
FRONTEND_ORIGIN = os.getenv("FINANCE_FRONTEND_ORIGIN", "http://127.0.0.1:5173")


def data_dir() -> Path:
    base = os.getenv("FINANCE_DATA_DIR")
    if not base:
        root = os.getenv("LOCALAPPDATA") or str(Path.home() / ".local" / "share")
        base = str(Path(root) / "CanadianFinance")
    p = Path(base); p.mkdir(parents=True, exist_ok=True)
    return p


def database_url() -> str:
    return os.getenv("FINANCE_DATABASE_URL") or f"sqlite:///{(data_dir() / 'finance.db').as_posix()}"
