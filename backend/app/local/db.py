from decimal import Decimal
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.types import TypeDecorator, String
from app.local.config import database_url


class DecimalText(TypeDecorator):
    """Exact Decimal stored as TEXT; SQLite NUMERIC would silently become float."""
    impl = String
    cache_ok = True
    def process_bind_param(self, value, dialect):
        if value is None: return None
        if isinstance(value, float): raise TypeError("float not allowed for money")
        return str(Decimal(value))
    def process_result_value(self, value, dialect):
        return None if value is None else Decimal(value)


def make_engine(url: str | None = None):
    engine = create_engine(url or database_url(), future=True, connect_args={"check_same_thread": False})
    @event.listens_for(engine, "connect")
    def _pragmas(dbapi_conn, _):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON"); cur.execute("PRAGMA journal_mode=WAL")
        cur.close()
    return engine


SessionLocal = sessionmaker(autoflush=False, expire_on_commit=False)
