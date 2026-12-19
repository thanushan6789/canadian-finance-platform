"""Phase 1 local API. Run: uvicorn app.local.main:app --host 127.0.0.1 --port 8000
Imports are preview-then-approve; AI is not wired in yet (Module G is last)."""
import base64, json
from datetime import date
from decimal import Decimal
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.engines import ledger
from app.importers import Mapping, build_preview
from app.local import auth
from app.local.config import FRONTEND_ORIGIN
from app.local.db import SessionLocal, make_engine
from app.local.models import Account, AuditLog, ImportBatch, LocalBase, Transaction, TransactionCorrection, User


def create_app(database_url: str | None = None) -> FastAPI:
    app = FastAPI(title="Canadian Finance (local)", docs_url=None, redoc_url=None)
    engine = make_engine(database_url)
    LocalBase.metadata.create_all(engine) if database_url else None   # tests only; real use runs Alembic
    SessionLocal.configure(bind=engine)
    app.state.session_factory = SessionLocal
    app.add_middleware(CORSMiddleware, allow_origins=[FRONTEND_ORIGIN], allow_credentials=True,
                       allow_methods=["GET", "POST"], allow_headers=["Content-Type", "X-CSRF-Token"])

    import time
    hits: dict[str, list[float]] = {}

    @app.middleware("http")
    async def login_rate_limit(request: Request, call_next):
        if request.url.path == "/api/auth/login" and request.method == "POST":
            ip = request.client.host if request.client else "?"; now = time.time()
            recent = [t for t in hits.get(ip, []) if now - t < 60]
            if len(recent) >= 20:
                from fastapi.responses import JSONResponse
                return JSONResponse({"detail": "too many attempts"}, status_code=429)
            hits[ip] = recent + [now]
        return await call_next(request)

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        resp = await call_next(request)
        resp.headers["X-Content-Type-Options"] = "nosniff"; resp.headers["Cache-Control"] = "no-store"; resp.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"; resp.headers["X-Frame-Options"] = "DENY"
        return resp

    @app.exception_handler(Exception)
    async def safe_errors(_: Request, exc: Exception):   # never leak internals
        from fastapi.responses import JSONResponse
        return JSONResponse({"detail": "internal error"}, status_code=500)

    class Creds(BaseModel):
        username: str = Field(min_length=1, max_length=80)
        password: str = Field(min_length=1, max_length=256)

    @app.get("/api/health")
    def health(): return {"status": "ok"}

    @app.get("/api/auth/status")
    def status(db: Session = Depends(auth.get_db)): return {"setup_complete": db.query(User).count() > 0}

    @app.post("/api/auth/setup", status_code=201)
    def setup(c: Creds, db: Session = Depends(auth.get_db)):
        auth.create_user(db, c.username, c.password); return {"ok": True}

    @app.post("/api/auth/login")
    def login(c: Creds, response: Response, db: Session = Depends(auth.get_db)):
        token, csrf = auth.login(db, c.username, c.password)
        response.set_cookie(auth.COOKIE, token, httponly=True, samesite="strict", secure=False,  # HTTP on localhost
                            max_age=8 * 3600, path="/")
        return {"csrf_token": csrf}

    @app.post("/api/auth/logout")
    def logout(response: Response, request: Request, db: Session = Depends(auth.get_db), user: User = Depends(auth.current_user)):
        auth.logout(db, request.cookies.get(auth.COOKIE)); response.delete_cookie(auth.COOKIE); return {"ok": True}

    class AccountIn(BaseModel):
        name: str = Field(min_length=1, max_length=120)
        kind: str
        currency: str = Field(default="CAD", min_length=3, max_length=3)
        opening_balance: str = "0"

    def _acct(a: Account): return {"id": a.id, "name": a.name, "kind": a.kind, "currency": a.currency, "opening_balance": str(a.opening_balance)}

    @app.get("/api/accounts")
    def accounts(db: Session = Depends(auth.get_db), _: User = Depends(auth.current_user)):
        return [_acct(a) for a in db.scalars(select(Account))]

    @app.post("/api/accounts", status_code=201)
    def add_account(a: AccountIn, db: Session = Depends(auth.get_db), u: User = Depends(auth.current_user)):
        try: bal = Decimal(a.opening_balance)
        except Exception: raise HTTPException(422, "bad opening_balance")
        row = Account(name=a.name, kind=a.kind, currency=a.currency.upper(), opening_balance=bal)
        db.add(row)
        try: db.flush()
        except IntegrityError: db.rollback(); raise HTTPException(422, "invalid account kind")
        db.add(AuditLog(actor=u.username, action="account.create", detail=row.id)); db.commit()
        return _acct(row)

    class ImportIn(BaseModel):
        account_id: str
        filename: str
        content_b64: str = Field(max_length=70_000_000)
        mapping: dict

    def _existing(db, account_id):
        return [ledger.Txn(t.id, t.account_id, t.day, t.amount, t.description, t.external_id)
                for t in db.scalars(select(Transaction).where(Transaction.account_id == account_id))]

    def _preview(db, body: ImportIn):
        if db.get(Account, body.account_id) is None: raise HTTPException(404, "account not found")
        try:
            data = base64.b64decode(body.content_b64, validate=True)
            return build_preview(data, body.filename, body.account_id, Mapping(**body.mapping), _existing(db, body.account_id))
        except (ValueError, TypeError) as e:
            raise HTTPException(422, str(e))

    @app.post("/api/imports/preview")
    def import_preview(body: ImportIn, db: Session = Depends(auth.get_db), _: User = Depends(auth.current_user)):
        p = _preview(db, body)
        return {"file_sha256": p.file_sha256, "summary": p.summary, "rows": [
            {"line": r.line, "errors": r.errors, "duplicate_of": r.duplicate_of,
             "date": r.txn.day.isoformat() if r.txn else None, "amount": str(r.txn.amount) if r.txn else None,
             "description": r.txn.description if r.txn else None} for r in p.rows[:500]]}

    @app.post("/api/imports/commit", status_code=201)
    def import_commit(body: ImportIn, db: Session = Depends(auth.get_db), u: User = Depends(auth.current_user)):
        p = _preview(db, body)   # re-derived server-side; client rows are never trusted
        batch = ImportBatch(account_id=body.account_id, file_sha256=p.file_sha256, filename=body.filename[:255])
        db.add(batch)
        try: db.flush()
        except IntegrityError: db.rollback(); raise HTTPException(409, "this file was already imported for this account")
        for r in p.ok_rows:
            db.add(Transaction(account_id=body.account_id, batch_id=batch.id, day=r.txn.day, amount=r.txn.amount,
                               description=r.txn.description, external_id=r.txn.external_id, raw_json=json.dumps(r.raw)))
        db.add(AuditLog(actor=u.username, action="import.commit", detail=f"{batch.id} rows={len(p.ok_rows)}")); db.commit()
        return {"batch_id": batch.id, "imported": len(p.ok_rows), "skipped_duplicates": p.summary["duplicates"], "errors": p.summary["errors"]}

    @app.get("/api/transactions")
    def transactions(account_id: str | None = None, limit: int = 200, db: Session = Depends(auth.get_db), _: User = Depends(auth.current_user)):
        q = select(Transaction).order_by(Transaction.day.desc()).limit(min(limit, 1000))
        if account_id: q = q.where(Transaction.account_id == account_id)
        return [{"id": t.id, "account_id": t.account_id, "date": t.day.isoformat(), "amount": str(t.amount), "description": t.description} for t in db.scalars(q)]

    def _balances(db):
        bal = {a.id: a.opening_balance for a in db.scalars(select(Account))}
        for t in db.scalars(select(Transaction)): bal[t.account_id] += t.amount
        return bal

    @app.get("/api/networth")
    def networth(db: Session = Depends(auth.get_db), _: User = Depends(auth.current_user)):
        accts = list(db.scalars(select(Account)))
        liab = {a.id for a in accts if a.kind in ("credit_card", "mortgage")}
        r = ledger.net_worth(_balances(db), liab)
        return {k: str(v) for k, v in r.items()} | {"currency": "CAD", "note": "CAD accounts only; other currencies not converted"}

    @app.get("/api/cashflow")
    def cashflow(start: date, end: date, db: Session = Depends(auth.get_db), _: User = Depends(auth.current_user)):
        rows = [t for t in db.scalars(select(Transaction).where(Transaction.day >= start, Transaction.day <= end))]
        txns = [ledger.Txn(t.id, t.account_id, t.day, t.amount, t.description) for t in rows]
        pairs = ledger.pair_transfers(txns)
        ids = {i for p in pairs for i in p}
        r = ledger.cash_flow(txns, ids, set())
        return {k: str(v) for k, v in r.items()} | {"transfers_excluded": len(pairs)}

    from app.local.routes_ext import register
    register(app)
    from app.local.routes_more import register as register_more
    register_more(app)
    from app.local.routes_final import register as register_final
    register_final(app)
    from app.local.routes_ai import register as register_ai
    register_ai(app)
    return app

