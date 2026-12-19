"""Module G routes. OFF unless FINANCE_AI_ENABLED=1. Read-only: the assistant gets a DataAccess object bound to a
SQLite connection set to PRAGMA query_only=ON; nothing it does can write. Consent is stored and audit-logged."""
import os
from datetime import date, datetime, timezone
from decimal import Decimal
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, text
from sqlalchemy.orm import Session
from app.ai import assistant
from app.ai.gateway import CATEGORIES, PROVIDERS, ConsentState
from app.engines import acb, brokerage, ledger, retirement, tax_estimate
from app.engines.taxrules import MissingTaxRule
from app.local import auth
from app.local.models import (Account, AiConsent, AuditLog, Document, InvestmentAccountInfo, InvestmentEvent, Mortgage, Property,
                              Transaction, TransactionCorrection, User)

Dep = Depends(auth.current_user)


def _s(o):
    if isinstance(o, Decimal): return str(o)
    if isinstance(o, dict): return {k: _s(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)): return [_s(v) for v in o]
    if isinstance(o, date): return o.isoformat()
    return o


class SqlReadOnlyAccess:
    """Implements app.ai.tools.DataAccess using read queries only."""
    def __init__(self, db: Session): self.db = db

    def financial_summary(self, year, month):
        today = date.today(); y, m = year or today.year, month or today.month
        accts = list(self.db.scalars(select(Account)))
        rows = [t for t in self.db.scalars(select(Transaction)) if t.day.year == y and t.day.month == m]
        txns = [ledger.Txn(t.id, t.account_id, t.day, t.amount, t.description) for t in rows]
        ids = {i for p in ledger.pair_transfers(txns) for i in p}
        bal = {a.id: a.opening_balance for a in accts}
        for t in self.db.scalars(select(Transaction)): bal[t.account_id] += t.amount
        nw = ledger.net_worth(bal, {a.id for a in accts if a.kind in ("credit_card", "mortgage")})
        return _s({"period": f"{y}-{m:02d}", "net_worth": nw, "cash_flow": ledger.cash_flow(txns, ids, {a.id for a in accts if a.kind == "credit_card"}), "transfers_excluded": len(ids) // 2,
                   "sources": [f"account:{a.id}" for a in accts][:20]})

    def explain_transaction(self, transaction_id):
        t = self.db.get(Transaction, transaction_id)
        if not t: return {"error": "transaction not found"}
        c = self.db.scalars(select(TransactionCorrection).where(TransactionCorrection.transaction_id == t.id)).first()
        a = self.db.get(Account, t.account_id)
        return _s({"id": t.id, "date": t.day, "amount": t.amount, "description": t.description, "account": a.name if a else None,
                   "user_category": c.category if c else None, "marked_transfer": bool(c and c.is_transfer), "sources": [f"transaction:{t.id}"]})

    def search_documents(self, query):
        q = query.lower(); out, src = [], []
        for d in self.db.scalars(select(Document)):
            body = d.extracted_text or ""
            i = body.lower().find(q)
            if i >= 0 or q in d.filename.lower():
                out.append(f"[{d.filename} / {d.classification}] " + body[max(0, i - 100): i + 200].replace("\n", " ") if i >= 0 else f"[{d.filename}]"); src.append(f"document:{d.id}")
            if len(out) >= 5: break
        return {"snippets": out, "sources": src}

    def investment_positions(self, account_id):
        info = self.db.get(InvestmentAccountInfo, account_id)
        if not info: return {"error": "investment account not found"}
        by: dict = {}
        for e in self.db.scalars(select(InvestmentEvent).where(InvestmentEvent.account_id == account_id).order_by(InvestmentEvent.day)):
            if e.kind in ("buy", "sell", "reinvest", "roc", "split"): by.setdefault(e.symbol, []).append(e)
        pos = []
        for sym, evs in by.items():
            try: r = acb.compute([acb.Event(e.kind, e.day, e.quantity, e.amount, e.fees, e.ratio) for e in evs])
            except ValueError as ex: pos.append({"symbol": sym, "error": str(ex)}); continue
            row = {"symbol": sym, "quantity": r.quantity}
            if info.tax_type == "NONREG": row |= {"acb": r.acb, "realized_gains": [{"date": d.day, "gain": d.gain, "flags": d.flags} for d in r.dispositions]}
            pos.append(row)
        return _s({"tax_type": info.tax_type, "positions": pos, "sources": [f"investment_account:{account_id}"]})

    def tax_estimate(self, year, taxable_income):
        from app.local.routes_ext import TAX
        try: e = tax_estimate.estimate(TAX, year, Decimal(taxable_income))
        except MissingTaxRule as ex: return {"error": str(ex)}
        except Exception: return {"error": "invalid taxable_income"}
        return _s({k: v for k, v in e.__dict__.items() if k not in ("sources", "limitations")}) | {"sources": e.sources, "limitations": e.limitations}

    def retirement_scenarios(self, a):
        try:
            asm = retirement.Assumptions(int(a["current_age"]), int(a["retirement_age"]), int(a["end_age"]), Decimal(str(a["current_assets"])),
                                         Decimal(str(a["annual_contribution"])), Decimal(str(a["annual_spending"])), Decimal(str(a["annual_pension_income"])),
                                         Decimal(str(a["nominal_return"])), Decimal(str(a["inflation"])))
            return _s({"scenarios": retirement.scenarios(asm), "note": "assumptions, not facts; today's dollars", "sources": ["user-supplied assumptions"]})
        except (KeyError, ValueError) as ex: return {"error": f"bad assumptions: {ex}"}

    def missing_documents(self, year):
        from app.local.routes_final import _dispositions, _nonreg_events
        docs = list(self.db.scalars(select(Document))); have = {(d.classification, d.status) for d in docs}
        approved = lambda c: (c, "approved") in have
        ids, events = _nonreg_events(self.db); missing = []
        if _dispositions(events, year) and not approved("T5008"): missing.append("T5008 (dispositions recorded in a non-registered account, no approved T5008 document)")
        inc = brokerage.income_summary(events, {i: "NONREG" for i in ids}, year)["non_registered"]
        if (inc["interest"] > 0 or inc["dividend"] > 0) and not (approved("T5") or approved("T3")): missing.append("T5 or T3 (investment income recorded, no approved slip)")
        for m in self.db.scalars(select(Mortgage)):
            if not approved("mortgage_statement"): missing.append(f"mortgage statement for property {m.property_id[:8]}"); break
        return {"year": year, "missing": missing, "note": "heuristic based on document classification and approval status", "sources": [f"document:{d.id}" for d in docs][:20]}

    def get_record(self, kind, record_id):
        if kind == "transaction": return self.explain_transaction(record_id)
        if kind == "document":
            d = self.db.get(Document, record_id)
            return _s({"id": d.id, "filename": d.filename, "classification": d.classification, "status": d.status, "sha256": d.sha256, "sources": [f"document:{d.id}"]}) if d else {"error": "not found"}
        if kind == "property":
            p = self.db.get(Property, record_id)
            return _s({"id": p.id, "name": p.name, "kind": p.kind, "current_value": p.current_value, "valued_on": p.valued_on, "sources": [f"property:{p.id}"]}) if p else {"error": "not found"}
        return {"error": "kind must be transaction, document or property"}


def enabled() -> bool:
    return os.getenv("FINANCE_AI_ENABLED") == "1"


def register(app: FastAPI) -> None:
    app.state.ai_providers = dict(PROVIDERS)     # tests replace entries with fakes

    def _need():
        if not enabled(): raise HTTPException(403, "AI assistant is disabled (set FINANCE_AI_ENABLED=1 to turn it on)")

    def _consent(db) -> ConsentState:
        st = ConsentState()
        for c in db.scalars(select(AiConsent).where(AiConsent.revoked_at.is_(None))):
            st.granted.setdefault(c.provider, set()).update(x for x in c.categories.split(",") if x)
        return st

    @app.get("/api/ai/status")
    def status(db: Session = Depends(auth.get_db), _: User = Dep):
        return {"enabled": enabled(), "default_provider": "ollama", "cloud_providers": ["openai", "anthropic"],
                "categories": list(CATEGORIES), "consents": {k: sorted(v) for k, v in _consent(db).granted.items()},
                "note": "Cloud providers are off until you grant consent per provider and data category."}

    class ConsentIn(BaseModel):
        provider: str; categories: list[str] = Field(default_factory=list); grant: bool = True

    @app.post("/api/ai/consent")
    def set_consent(b: ConsentIn, db: Session = Depends(auth.get_db), u: User = Dep):
        _need()
        if b.provider not in ("openai", "anthropic"): raise HTTPException(422, "consent applies to cloud providers: openai, anthropic")
        bad = [c for c in b.categories if c not in CATEGORIES]
        if bad: raise HTTPException(422, f"unknown categories: {bad}")
        now = datetime.now(timezone.utc)
        for c in db.scalars(select(AiConsent).where(AiConsent.provider == b.provider, AiConsent.revoked_at.is_(None))): c.revoked_at = now
        if b.grant and b.categories: db.add(AiConsent(provider=b.provider, categories=",".join(sorted(set(b.categories)))))
        db.add(AuditLog(actor=u.username, action="ai.consent." + ("grant" if b.grant else "revoke"), detail=f"{b.provider}:{','.join(b.categories)}"[:480])); db.commit()
        return {"provider": b.provider, "granted": sorted(set(b.categories)) if b.grant else []}

    class ChatIn(BaseModel):
        question: str = Field(min_length=1, max_length=4000); provider: str = "ollama"

    @app.post("/api/ai/chat")
    def chat(b: ChatIn, db: Session = Depends(auth.get_db), u: User = Dep):
        _need()
        factory = app.state.ai_providers.get(b.provider)
        if factory is None: raise HTTPException(422, "unknown provider")
        try: provider = factory()
        except (ValueError, RuntimeError) as e: raise HTTPException(422, str(e))
        consent = _consent(db)
        read = app.state.session_factory()
        try:
            read.execute(text("PRAGMA query_only=ON"))
            try: reply = assistant.ask(b.question, provider, SqlReadOnlyAccess(read), consent)
            except NotImplementedError as e: raise HTTPException(501, str(e))
            except OSError as e: raise HTTPException(502, f"could not reach the AI provider: {e}")
        finally:
            read.rollback(); read.execute(text("PRAGMA query_only=OFF")); read.close()
        db.add(AuditLog(actor=u.username, action="ai.chat", detail=f"{b.provider} tools={','.join(reply.tools_used)}"[:480])); db.commit()
        return {"answer": reply.answer, "citations": reply.citations, "tools_used": reply.tools_used, "warnings": reply.warnings,
                "provider": b.provider, "note": "AI explains deterministic results; verify figures against the app."}
