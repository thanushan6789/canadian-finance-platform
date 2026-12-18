"""Static checks for operator scripts (they need SQLAlchemy to run, so only syntax is checked here)."""
import py_compile
from pathlib import Path

def test_scripts_compile():
    for f in ("freeze_baseline.py", "restore_backup.py"):
        py_compile.compile(str(Path(__file__).parents[1] / "scripts" / f), doraise=True)
