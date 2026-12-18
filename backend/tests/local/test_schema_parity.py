"""Run alembic_local migrations on a temp SQLite DB and compare with the models. NOT EXECUTED in authoring sandbox."""
import subprocess, sys
from pathlib import Path
import sqlite3
from app.local.models import LocalBase

BACKEND = Path(__file__).parents[2]


def test_migrations_match_models(tmp_path):
    db = tmp_path / "p.db"
    env = {"FINANCE_DATABASE_URL": f"sqlite:///{db.as_posix()}", "FINANCE_DATA_DIR": str(tmp_path), "PATH": __import__("os").environ["PATH"]}
    r = subprocess.run([sys.executable, "-m", "alembic", "-c", "alembic_local.ini", "upgrade", "head"], cwd=BACKEND, env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    con = sqlite3.connect(db)
    tables = {n for (n,) in con.execute("select name from sqlite_master where type='table' and name not like 'alembic%' and name not like 'sqlite_%'")}
    assert tables == set(LocalBase.metadata.tables)
    for t in LocalBase.metadata.tables.values():
        cols = {row[1] for row in con.execute(f"pragma table_info({t.name})")}
        assert cols == {c.name for c in t.columns}, t.name
    r2 = subprocess.run([sys.executable, "-m", "alembic", "-c", "alembic_local.ini", "downgrade", "base"], cwd=BACKEND, env=env, capture_output=True, text=True)
    assert r2.returncode == 0, r2.stderr
