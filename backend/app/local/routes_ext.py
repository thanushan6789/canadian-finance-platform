"""Extended Phase 1 routes: budgets, vault, property, investments, tax, retirement, dashboard.
All calculations are delegated to app.engines (Decimal, deterministic). AI is not involved."""
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from app import extract, vault_crypto as vc
from app.engines import acb, categorize, ledger, mortgage, property as prop, retirement, tax_data_2025, tax_data_2026
from app.engines.taxrules import MissingTaxRule, Registry
from app.engines import tax_estimate
from app.local import auth
from app.local.config import data_dir
from app.local.models import (Account, AuditLog, Budget, CategoryRule, Document, InvestmentAccountInfo, InvestmentEvent,
                              Mortgage, Property, RecurringBill, RentalEntry, Transaction, TransactionCorrection, User)

TAX = tax_data_2026.load(tax_data_2025.load(Registry()))
Dep = Depends(auth.current_user)


def dec(s: str, name: str) -> Decimal:
    try: return Decimal(str(s))
    except (InvalidOperation, ValueError): raise HTTPException(422, f"bad {name}")


def register(app: FastAPI) -> None:
    app.state.vault_passphrase = None   # held in memory only; never written to disk

    # ---------- budgets ----------
    class RuleIn(BaseModel):
        keyword: str = Field(min_length=1, max_length=120); category: str = Field(min_length=1, max_length=80); priority: int = 100

    @app.post("/api/category-rules", status_code=201)
    def add_rule(r: RuleIn, db: Session = Depends(auth.get_db), _: User = Dep):
        db.add(CategoryRule(**r.model_dump())); db.commit(); return {"ok": True}

    class BudgetIn(BaseModel):
        category: str = Field(min_length=1, max_length=80); monthly_amount: str

    @app.post("/api/budgets", status_code=201)
    def set_budget(b: BudgetIn, db: Session = Depends(auth.get_db), _: User = Dep):
        row = db.scalars(select(Budget).where(Budget.category == b.category)).first()
        amt = dec(b.monthly_amount, "monthly_amount")
        if row: row.monthly_amount = amt
        else: db.add(Budget(category=b.category, monthly_amount=amt))
        db.commit(); return {"ok": True}

    def _month_txns(db, year: int, month: int):
        start = date(year, month, 1); end = date(year + (month == 12), month % 12 + 1, 1)
        return [t for t in db.scalars(select(Transaction).where(Transaction.day >= start, Transaction.day < end))]

    @app.get("/api/budgets/status")
    def budget_status(year: int, month: int, db: Session = Depends(auth.get_db), _: User = Dep):
        if not 1 <= month <= 12: raise HTTPException(422, "bad month")
        rows = _month_txns(db, year, month)
        txns = [ledger.Txn(t.id, t.account_id, t.day, t.amount, t.description) for t in rows]
        ids = {i for p in ledger.pair_transfers(txns) for i in p}
        ids |= {c.transaction_id for c in db.scalars(select(TransactionCorrection).where(TransactionCorrection.is_transfer.is_(True)))}
        rules = [categorize.Rule(r.keyword, r.category) for r in db.scalars(select(CategoryRule).order_by(CategoryRule.priority))]
        corr = {c.transaction_id: c.category for c in db.scalars(select(TransactionCorrection)) if c.category}
        spend = categorize.spend_by_category(txns, rules, ids, corr)
        budgets = {b.category: b.monthly_amount for b in db.scalars(select(Budget))}
        return {k: {kk: (str(vv) if isinstance(vv, Decimal) else vv) for kk, vv in v.items()}
                for k, v in categorize.budget_status(budgets, spend).items()}

    # ---------- vault ----------
    class Unlock(BaseModel):
        passphrase: str = Field(min_length=12, max_length=256)

    @app.post("/api/vault/unlock")
    def unlock(b: Unlock, _: User = Dep):
        app.state.vault_passphrase = b.passphrase; return {"unlocked": True}

    @app.post("/api/vault/lock")
    def lock(_: User = Dep):
        app.state.vault_passphrase = None; return {"unlocked": False}

    def _pass():
        if not app.state.vault_passphrase: raise HTTPException(423, "vault locked")
        return app.state.vault_passphrase

    class DocIn(BaseModel):
        filename: str = Field(max_length=255); content_b64: str = Field(max_length=70_000_000)

    @app.post("/api/documents", status_code=201)
    def add_document(b: DocIn, db: Session = Depends(auth.get_db), u: User = Dep):
        import base64
        pw = _pass()
        try:
            data = base64.b64decode(b.content_b64, validate=True); ext = vc.validate_upload(b.filename, data)
        except (vc.VaultError, ValueError) as e:
            raise HTTPException(422, str(e))
        sha = vc.sha256_hex(data)
        if db.scalars(select(Document).where(Document.sha256 == sha)).first():
            raise HTTPException(409, "duplicate document")
        d = Document(filename=Path(b.filename).name[:255], ext=ext, sha256=sha, size_bytes=len(data))
        db.add(d); db.flush()
        folder = data_dir() / "vault"; folder.mkdir(exist_ok=True)
        (folder / f"{d.id}.bin").write_bytes(vc.encrypt(data, pw, d.id))
        text = ""
        try:
            if ext == ".pdf": text = extract.extract_pdf_text(data)["text"]
            elif ext in (".png", ".jpg", ".jpeg", ".tif", ".tiff"): text = extract.ocr_image(data)["text"]
            elif ext == ".csv": text = data.decode("utf-8-sig", errors="replace")[:20000]
        except RuntimeError:
            pass   # optional extractor missing: document is still stored
        if text:
            d.extracted_text = text[:200000]; d.status = "extracted"
        d.classification = extract.classify_document(text, d.filename)
        db.add(AuditLog(actor=u.username, action="document.add", detail=d.id)); db.commit()
        return {"id": d.id, "sha256": sha, "classification": d.classification, "status": d.status, "flags": extract.flag_text(text)}

    @app.get("/api/documents")
    def list_documents(q: str | None = None, db: Session = Depends(auth.get_db), _: User = Dep):
        rows = db.scalars(select(Document).order_by(Document.created_at.desc()))
        out = [r for r in rows if not q or q.lower() in (r.filename + " " + (r.extracted_text or "")).lower()]
        return [{"id": r.id, "filename": r.filename, "classification": r.classification, "status": r.status, "sha256": r.sha256} for r in out]

    @app.get("/api/documents/{doc_id}/export")
    def export_document(doc_id: str, db: Session = Depends(auth.get_db), u: User = Dep):
        import base64
        d = db.get(Document, doc_id)
        if not d: raise HTTPException(404, "not found")
        try: data = vc.decrypt((data_dir() / "vault" / f"{d.id}.bin").read_bytes(), _pass(), d.id, d.sha256)
        except vc.VaultError as e: raise HTTPException(422, str(e))
        db.add(AuditLog(actor=u.username, action="document.export", detail=d.id)); db.commit()
        return {"filename": d.filename, "content_b64": base64.b64encode(data).decode()}

    @app.post("/api/documents/{doc_id}/approve")
    def approve_document(doc_id: str, db: Session = Depends(auth.get_db), u: User = Dep):
        d = db.get(Document, doc_id)
        if not d: raise HTTPException(404, "not found")
        d.status = "approved"; db.add(AuditLog(actor=u.username, action="document.approve", detail=d.id)); db.commit()
        return {"status": d.status}   # approval records the review only; it never creates financial records

    # ---------- property ----------
    class PropIn(BaseModel):
        name: str; kind: str; purchase_price: str; purchase_date: date; current_value: str; valued_on: date

    @app.post("/api/properties", status_code=201)
    def add_property(b: PropIn, db: Session = Depends(auth.get_db), _: User = Dep):
        if b.kind not in ("principal", "rental"): raise HTTPException(422, "bad kind")
        p = Property(name=b.name, kind=b.kind, purchase_price=dec(b.purchase_price, "purchase_price"), purchase_date=b.purchase_date,
                     current_value=dec(b.current_value, "current_value"), valued_on=b.valued_on)
        db.add(p); db.commit(); return {"id": p.id}

    class MortIn(BaseModel):
        original_principal: str; annual_rate: str; rate_type: str; amort_years: int = Field(gt=0, le=40)
        frequency: str = "monthly"; start_date: date; term_end: date

    @app.post("/api/properties/{pid}/mortgage", status_code=201)
    def add_mortgage(pid: str, b: MortIn, db: Session = Depends(auth.get_db), _: User = Dep):
        if not db.get(Property, pid): raise HTTPException(404, "property not found")
        if b.rate_type not in ("fixed", "variable") or b.frequency not in mortgage.PAYMENTS_PER_YEAR: raise HTTPException(422, "bad rate_type/frequency")
        m = Mortgage(property_id=pid, original_principal=dec(b.original_principal, "principal"), annual_rate=dec(b.annual_rate, "rate"),
                     rate_type=b.rate_type, amort_years=b.amort_years, frequency=b.frequency, start_date=b.start_date, term_end=b.term_end)
        db.add(m); db.commit(); return {"id": m.id}

    def _sched(m: Mortgage):
        comp = "semi_annual" if m.rate_type == "fixed" else "monthly"
        return mortgage.schedule(m.original_principal, m.annual_rate, m.amort_years, m.frequency, comp)

    def _payments_made(m: Mortgage, today: date) -> int:
        ppy = mortgage.PAYMENTS_PER_YEAR[m.frequency]; days = max((today - m.start_date).days, 0)
        return int(days * ppy / 365)   # approximation: confirm against lender statements

    @app.get("/api/properties/{pid}/summary")
    def property_summary(pid: str, db: Session = Depends(auth.get_db), _: User = Dep):
        p = db.get(Property, pid)
        if not p: raise HTTPException(404, "not found")
        m = db.scalars(select(Mortgage).where(Mortgage.property_id == pid)).first()
        out = {"name": p.name, "current_value": str(p.current_value), "valued_on": p.valued_on.isoformat()}
        if m:
            sched = _sched(m); n = _payments_made(m, date.today())
            bal = sched[min(n, len(sched)) - 1].balance if n > 0 else m.original_principal
            out |= {"mortgage_balance_estimate": str(bal), "regular_payment": str(sched[0].payment),
                    "renewal_date": m.term_end.isoformat(), "equity": str(prop.equity(p.current_value, bal)),
                    "note": "balance estimated from schedule; confirm with lender statement"}
        return out

    @app.get("/api/properties/{pid}/mortgage/schedule")
    def mortgage_schedule(pid: str, limit: int = 120, db: Session = Depends(auth.get_db), _: User = Dep):
        m = db.scalars(select(Mortgage).where(Mortgage.property_id == pid)).first()
        if not m: raise HTTPException(404, "no mortgage")
        return [{"n": s.number, "payment": str(s.payment), "interest": str(s.interest), "principal": str(s.principal), "balance": str(s.balance)}
                for s in _sched(m)[:min(limit, 1000)]]

    class RentalIn(BaseModel):
        day: date; kind: str; description: str = ""; amount: str; user_class: str | None = None

    @app.post("/api/properties/{pid}/rental-entries", status_code=201)
    def add_rental(pid: str, b: RentalIn, db: Session = Depends(auth.get_db), _: User = Dep):
        if not db.get(Property, pid): raise HTTPException(404, "property not found")
        if b.kind not in ("income", "expense"): raise HTTPException(422, "bad kind")
        if b.user_class and b.user_class not in prop.CLASSES: raise HTTPException(422, "bad user_class")
        db.add(RentalEntry(property_id=pid, day=b.day, kind=b.kind, description=b.description, amount=dec(b.amount, "amount"), user_class=b.user_class))
        db.commit(); return {"ok": True}

    @app.get("/api/properties/{pid}/rental-report")
    def rental_report(pid: str, year: int, db: Session = Depends(auth.get_db), _: User = Dep):
        rows = [r for r in db.scalars(select(RentalEntry).where(RentalEntry.property_id == pid)) if r.day.year == year]
        income = [r.amount for r in rows if r.kind == "income"]
        exp = [prop.classify(r.description, r.amount, r.user_class) for r in rows if r.kind == "expense"]
        rep = prop.rental_report(income, exp)
        return {"year": year, "income": str(rep["income"]), "expenses_by_class": {k: str(v) for k, v in rep["expenses_by_class"].items()},
                "candidate_deductible_expenses": str(rep["candidate_deductible_expenses"]),
                "net_rental_income_candidate": str(rep["net_rental_income_candidate"]), "cash_flow": str(rep["cash_flow"]), "flags": rep["flags"],
                "note": "Candidate figures for review; capital items need CCA treatment; not a filed return."}

    # ---------- investments ----------
    class InvAcctIn(BaseModel):
        name: str; tax_type: str; broker: str = ""

    @app.post("/api/investment-accounts", status_code=201)
    def add_inv_account(b: InvAcctIn, db: Session = Depends(auth.get_db), _: User = Dep):
        if b.tax_type not in ("TFSA", "RRSP", "FHSA", "NONREG", "OTHER"): raise HTTPException(422, "bad tax_type")
        a = Account(name=b.name, kind="investment"); db.add(a); db.flush()
        db.add(InvestmentAccountInfo(account_id=a.id, tax_type=b.tax_type, broker=b.broker)); db.commit(); return {"id": a.id}

    class EventIn(BaseModel):
        symbol: str = Field(min_length=1, max_length=20); kind: str; day: date
        quantity: str = "0"; amount: str = "0"; fees: str = "0"; ratio: str = "1"

    @app.post("/api/investment-accounts/{aid}/events", status_code=201)
    def add_event(aid: str, b: EventIn, db: Session = Depends(auth.get_db), _: User = Dep):
        if not db.get(InvestmentAccountInfo, aid): raise HTTPException(404, "investment account not found")
        if b.kind not in ("buy", "sell", "reinvest", "roc", "split", "dividend", "interest", "fee"): raise HTTPException(422, "bad kind")
        db.add(InvestmentEvent(account_id=aid, symbol=b.symbol.upper(), kind=b.kind, day=b.day, quantity=dec(b.quantity, "quantity"),
                               amount=dec(b.amount, "amount"), fees=dec(b.fees, "fees"), ratio=dec(b.ratio, "ratio")))
        db.commit(); return {"ok": True}

    @app.get("/api/investment-accounts/{aid}/positions")
    def positions(aid: str, db: Session = Depends(auth.get_db), _: User = Dep):
        info = db.get(InvestmentAccountInfo, aid)
        if not info: raise HTTPException(404, "not found")
        by: dict[str, list] = {}
        for e in db.scalars(select(InvestmentEvent).where(InvestmentEvent.account_id == aid).order_by(InvestmentEvent.day)):
            if e.kind in ("buy", "sell", "reinvest", "roc", "split"): by.setdefault(e.symbol, []).append(e)
        out = []
        for sym, evs in by.items():
            try:
                r = acb.compute([acb.Event(e.kind, e.day, e.quantity, e.amount, e.fees, e.ratio) for e in evs])
            except ValueError as ex:
                out.append({"symbol": sym, "error": str(ex)}); continue
            row = {"symbol": sym, "quantity": str(r.quantity)}
            if info.tax_type == "NONREG":      # gains only apply to non-registered accounts
                row |= {"acb": str(r.acb), "realized": [{"date": d.day.isoformat(), "gain": str(d.gain), "acb_disposed": str(d.acb_disposed), "flags": d.flags} for d in r.dispositions], "flags": r.flags}
            else:
                row["note"] = f"{info.tax_type}: no capital gains reporting"
            out.append(row)
        return out

    # ---------- tax ----------
    @app.get("/api/tax/estimate")
    def tax_estimate_route(year: int, taxable_income: str, net_income: str | None = None, employment_income: str = "0", ontario_dependants: int = 0, _: User = Dep):
        try: e = tax_estimate.estimate(TAX, year, dec(taxable_income, "taxable_income"), dec(net_income, "net_income") if net_income else None,
                                       dec(employment_income, "employment_income"), max(ontario_dependants, 0))
        except MissingTaxRule as ex: raise HTTPException(404, str(ex))
        return {k: (str(v) if isinstance(v, Decimal) else v) for k, v in e.__dict__.items()}

    @app.get("/api/tax/payroll")
    def tax_payroll(year: int, employment_income: str, _: User = Dep):
        try: r = tax_estimate.payroll_contributions(TAX, year, dec(employment_income, "employment_income"))
        except MissingTaxRule as ex: raise HTTPException(404, str(ex))
        return {k: str(v) if isinstance(v, Decimal) else v for k, v in r.items()} | {"note": "Informational employee amounts; excludes Quebec; their tax treatment is not applied in estimates."}

    @app.get("/api/tax/limits")
    def tax_limits(year: int, _: User = Dep):
        try: r = TAX.get(year, "CA-FED", "registered_limits")
        except MissingTaxRule as ex: raise HTTPException(404, str(ex))
        return {k: v for k, v in r.params} | {"source": r.source_url, "verified_on": r.verified_on.isoformat(), "note": r.notes}

    @app.get("/api/tax/dividends")
    def tax_dividends(eligible: str = "0", other: str = "0", confirmed: bool = False, _: User = Dep):
        from app.engines import dividends
        r = dividends.dividend_effects(dec(eligible, "eligible"), dec(other, "other"), None, confirmed)
        return {k: (str(v) if isinstance(v, Decimal) else v) for k, v in r.items()}

    @app.get("/api/tax/unverified")
    def tax_unverified(_: User = Dep): return {"2026": tax_data_2026.UNVERIFIED, "2025": tax_data_2025.UNVERIFIED,
                "capital_gains_inclusion_rate": "Not hard-coded. A Jan 2025 CRA page described a planned rise to two-thirds from 2026; later reports say it was cancelled. Confirm the current rate on canada.ca before use."}

    # ---------- retirement ----------
    class RetireIn(BaseModel):
        current_age: int; retirement_age: int; end_age: int
        current_assets: str; annual_contribution: str; annual_spending: str; annual_pension_income: str
        nominal_return: str; inflation: str

    @app.post("/api/retirement/scenarios")
    def retire(b: RetireIn, _: User = Dep):
        try:
            a = retirement.Assumptions(b.current_age, b.retirement_age, b.end_age, dec(b.current_assets, "current_assets"),
                                       dec(b.annual_contribution, "annual_contribution"), dec(b.annual_spending, "annual_spending"),
                                       dec(b.annual_pension_income, "annual_pension_income"), dec(b.nominal_return, "nominal_return"), dec(b.inflation, "inflation"))
            res = retirement.scenarios(a)
        except ValueError as e: raise HTTPException(422, str(e))
        return {"assumptions_note": "All inputs are assumptions, not facts; results in today's dollars; returns are not guaranteed.",
                "scenarios": {k: {kk: (str(vv) if isinstance(vv, Decimal) else vv) for kk, vv in v.items()} for k, v in res.items()}}

    # ---------- dashboard ----------
    @app.get("/api/dashboard")
    def dashboard(db: Session = Depends(auth.get_db), _: User = Dep):
        today = date.today()
        txns = [ledger.Txn(t.id, t.account_id, t.day, t.amount, t.description) for t in _month_txns(db, today.year, today.month)]
        ids = {i for p in ledger.pair_transfers(txns) for i in p}
        cf = ledger.cash_flow(txns, ids, set())
        accts = list(db.scalars(select(Account)))
        bal = {a.id: a.opening_balance for a in accts}
        for t in db.scalars(select(Transaction)): bal[t.account_id] += t.amount
        nw = ledger.net_worth(bal, {a.id for a in accts if a.kind in ("credit_card", "mortgage")})
        renewals = [{"property_id": m.property_id, "renewal_date": m.term_end.isoformat()} for m in db.scalars(select(Mortgage)) if m.term_end >= today]
        equity = Decimal(0)
        for p in db.scalars(select(Property)):
            m = db.scalars(select(Mortgage).where(Mortgage.property_id == p.id)).first(); bal = Decimal(0)
            if m:
                sched = _sched(m); n = _payments_made(m, today)
                bal = sched[min(n, len(sched)) - 1].balance if n > 0 else m.original_principal
            equity += prop.equity(p.current_value, bal)
        from datetime import timedelta
        bills = []
        for r in db.scalars(select(RecurringBill)):
            d = r.next_due
            while d < today: d += timedelta(days=r.every_days)
            if d <= today + timedelta(days=30): bills.append({"description": r.description, "amount": str(r.amount), "due": d.isoformat()})
        return {"net_worth": {k: str(v) for k, v in nw.items()}, "this_month": {k: str(v) for k, v in cf.items()},
                "mortgage_renewals": sorted(renewals, key=lambda r: r["renewal_date"]),
                "property_equity": {"total": str(equity), "note": "uses last entered valuation and estimated mortgage balance"},
                "upcoming_bills": sorted(bills, key=lambda b: b["due"]),
                "investments_note": "Market values are not tracked (no price feed); see Investments for cost base and realized gains."}
