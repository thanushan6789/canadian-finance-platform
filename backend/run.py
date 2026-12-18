"""Start the local app: py run.py  (binds 127.0.0.1 only; run `alembic -c alembic_local.ini upgrade head` first)."""
import uvicorn
from app.local.config import HOST, PORT
from app.local.main import create_app

if __name__ == "__main__":
    uvicorn.run(create_app(), host=HOST, port=PORT, log_level="info")
