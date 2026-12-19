"""Checkpoint 7 routes: brokerage import, income summary, slip reconciliation, proposed T1, evidence package,
backup, audit viewer, retention, settings. Deterministic engines only; no AI."""
import base64, io, json, shutil, sqlite3, tempfile
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from app import backup as backup_mod, importers
from app.engines import acb, brokerage, evidence, reconcile, t1, tax_calc
from app.local import auth
from app.local.config import data_dir
from app.local.models import (Account, AuditLog, Document, InvestmentAccountInfo, InvestmentEvent, Property, RentalEntry, User)

Dep = Depends(auth.current_user)


def _dec(s, name):
    try: return Decimal(str(s))
    except (InvalidOperation, ValueError): raise HTTPException(422, f"bad {name}")


def _nonreg_events(db: Session):
    ids = {i.account_id for i in db.scalars(select(InvestmentAccountInfo)) if i.tax_type == "NONREG"}
    return ids, [e for e in db.scalars(select(InvestmentEvent)) if e.account_id in ids]


def _dispositions(events, year):
    """Independent ACB per (account, symbol); returns [{security, proceeds, acb, gain}] for the year."""
    groups: dict = {}
    for e in events:
        if e.kind in ("buy", "sell", "reinvest", "roc", "split"): groups.setdefault((e.account_id, e.symbol), []).append(e)
    out = []
    for (aid, sym), evs in groups.items():
        try: r = acb.compute([acb.Event(e.kind, e.day, e.quantity, e.amount, e.fees, e.ratio) for e in sorted(evs, key=lambda x: x.day)])
        except ValueError: continue
        for d in r.dispositions:
            if d.day.year == year: out.append({"security": sym, "proceeds": d.proceeds, "acb": d.acb_disposed, "gain": d.gain, "flags": d.flags, "account_id": aid})
    return out


def register(app: FastAPI) -> None:
    class BrokerIn(BaseModel):
        account_id: str; filename: str; content_b64: str = Field(max_length=70_000_000); mapping: dict

    def _parse(db, b: BrokerIn):
        if not db.get(InvestmentAccountInfo, b.account_id): raise HTTPException(404, "investment account not found")
        try:
            data = base64.b64decode(b.content_b64, validate=True)
            recs = importers.read_csv(data) if b.filename.lower().endswith(".csv") else importers.read_xlsx(data) if b.filename.lower().endswith(".xlsx") else (_ for _ in ()).throw(ValueError("only .csv/.xlsx"))
            return brokerage.parse(recs, brokerage.ColumnMap(**b.mapping))
        except (ValueError, TypeError) as e: raise HTTPException(422, str(e))

    @app.post("/api/brokerage/preview")
    def broker_preview(b: BrokerIn, db: Session = Depends(auth.get_db), _: User = Dep):
        ok, errs = _parse(db, b)
        return {"importable": len(ok), "errors": [{"line": l, "error": e} for l, e in errs],
                "rows": [{"line": e.line, "symbol": e.symbol, "kind": e.kind, "date": e.day.isoformat(), "quantity": str(e.quantity), "amount": str(e.amount)} for e in ok[:500]]}

    @app.post("/api/brokerage/commit", status_code=201)
    def broker_commit(b: BrokerIn, db: Session = Depends(auth.get_db), u: User = Dep):
        ok, errs = _parse(db, b); added = skipped = 0
        existing = {(e.symbol, e.kind, e.day, e.quantity, e.amount, e.fees) for e in db.scalars(select(InvestmentEvent).where(InvestmentEvent.account_id == b.account_id))}
        for e in ok:
            key = (e.symbol, e.kind, e.day, e.quantity, e.amount, e.fees)
            if key in existing: skipped += 1; continue
            db.add(InvestmentEvent(account_id=b.account_id, symbol=e.symbol, kind=e.kind, day=e.day, quantity=e.quantity, amount=e.amount, fees=e.fees)); added += 1
        db.add(AuditLog(actor=u.username, action="brokerage.commit", detail=f"{b.account_id} added={added}")); db.commit()
        return {"added": added, "skipped_existing": skipped, "errors": len(errs)}

    @app.get("/api/investments/income-summary")
    def income_summary(year: int, db: Session = Depends(auth.get_db), _: User = Dep):
        types = {i.account_id: i.tax_type for i in db.scalars(select(InvestmentAccountInfo))}
        r = brokerage.income_summary(list(db.scalars(select(InvestmentEvent))), types, year)
        return {k: {kk: str(vv) for kk, vv in v.items()} for k, v in r.items()} | {"note": "Reinvested distributions are purchases (ACB), not extra income."}

    class SlipIn(BaseModel):
        year: int
        t5008: list[dict] = []          # [{security, proceeds, book_value|null}]
        income_totals: dict[str, str] = {}   # e.g. {"interest": "100.00", "dividend": "20.00"} from T5/T3 boxes

    @app.post("/api/tax/reconcile-slips")
    def reconcile_slips(b: SlipIn, db: Session = Depends(auth.get_db), _: User = Dep):
        ids, events = _nonreg_events(db)
        comp: dict = {}
        for d in _dispositions(events, b.year):
            c = comp.setdefault(d["security"], {"proceeds": Decimal(0), "acb": Decimal(0)}); c["proceeds"] += d["proceeds"]; c["acb"] += d["acb"]
        slip = [reconcile.T5008Line(l["security"].upper(), _dec(l["proceeds"], "proceeds"), None if l.get("book_value") in (None, "") else _dec(l["book_value"], "book_value")) for l in b.t5008]
        rec = brokerage.income_summary(events, {i: "NONREG" for i in ids}, b.year)["non_registered"]
        inc = reconcile.reconcile_income({k: _dec(v, k) for k, v in b.income_totals.items()}, rec)
        return {"t5008": [{k: (str(v) if isinstance(v, Decimal) else v) for k, v in r.items()} for r in reconcile.reconcile_t5008(slip, comp)],
                "income": {k: {kk: (str(vv) if isinstance(vv, Decimal) else vv) for kk, vv in v.items()} for k, v in inc.items()},
                "note": "Slip figures are never auto-trusted; computed ACB is retained. Review every flagged line."}

    class T1In(BaseModel):
        year: int; inclusion_rate: str = ""; employment: str = "0"; business_revenue: str = "0"; business_expenses: dict[str, str] = {}
        rrsp_contributions: str = "0"; rrsp_deduction_limit: str = "0"; other_deductions: str = "0"; net_capital_loss_carryforward: str = "0"
        dividends_eligible: str = "0"; dividends_other: str = "0"; dividend_rates_confirmed: bool = False

    def _t1(db, b: T1In):
        ids, events = _nonreg_events(db); disp = _dispositions(events, b.year)
        from app.local.routes_ext import TAX
        from app.engines.taxrules import MissingTaxRule
        src_flag = []
        if b.inclusion_rate.strip():
            rate = _dec(b.inclusion_rate, "inclusion_rate")
        else:
            try: rr_ = TAX.get(b.year, "CA-FED", "capital_gains_inclusion"); rate = rr_.param("rate"); src_flag.append(f"Inclusion rate {rate} taken from verified rule ({rr_.source_url}); confirm for your situation.")
            except MissingTaxRule: raise HTTPException(422, "no verified inclusion rate for this year; enter inclusion_rate")
        cg = tax_calc.taxable_capital_gain([d["gain"] for d in disp], rate, _dec(b.net_capital_loss_carryforward, "carryforward"))
        inc = brokerage.income_summary(events, {i: "NONREG" for i in ids}, b.year)["non_registered"]
        rental = Decimal(0)
        from app.engines import property as prop
        for p in db.scalars(select(Property).where(Property.kind == "rental")):
            rows = [r for r in db.scalars(select(RentalEntry).where(RentalEntry.property_id == p.id)) if r.day.year == b.year]
            rep = prop.rental_report([r.amount for r in rows if r.kind == "income"], [prop.classify(r.description, r.amount, r.user_class) for r in rows if r.kind == "expense"])
            rental += rep["net_rental_income_candidate"]
        biz = tax_calc.t2125_net(_dec(b.business_revenue, "business_revenue"), {k: _dec(v, k) for k, v in b.business_expenses.items()})
        rr = tax_calc.rrsp_deduction(_dec(b.rrsp_contributions, "rrsp_contributions"), _dec(b.rrsp_deduction_limit, "rrsp_deduction_limit"))
        from app.engines import dividends as div
        dv = div.dividend_effects(_dec(b.dividends_eligible, "dividends_eligible"), _dec(b.dividends_other, "dividends_other"), None, b.dividend_rates_confirmed)
        credits = {k: str(dv[k]) for k in ("federal_dtc", "ontario_dtc")} if dv["taxable_total"] > 0 else None
        res = t1.proposed_t1(b.year, employment=_dec(b.employment, "employment"), interest=inc["interest"], taxable_capital_gain=cg["taxable_capital_gain"],
                             rental_net=rental, business_net=biz["net_business_income"], rrsp_deduction=rr["claimable"], other_deductions=_dec(b.other_deductions, "other_deductions"), dividends_received=inc["dividend"],
                             taxable_dividends=dv["taxable_total"], dividend_credits=credits)
        res["flags"] += dv["flags"] if dv["taxable_total"] > 0 else []
        res["flags"] += src_flag + cg.get("flags", []) + biz["flags"] + rr["flags"] + [f for d in disp for f in d["flags"]]
        return res, cg, disp

    def _ser(o):
        if isinstance(o, Decimal): return str(o)
        if isinstance(o, dict): return {k: _ser(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)): return [_ser(v) for v in o]
        if isinstance(o, date): return o.isoformat()
        return o

    @app.post("/api/tax/proposed-t1")
    def proposed(b: T1In, db: Session = Depends(auth.get_db), _: User = Dep):
        try: res, cg, _d = _t1(db, b)
        except ValueError as e: raise HTTPException(422, str(e))
        return _ser({"t1": res, "capital_gains": cg})

    @app.post("/api/tax/evidence-package")
    def evidence_package(b: T1In, db: Session = Depends(auth.get_db), u: User = Dep):
        from app.local.routes_ext import TAX
        try: res, cg, disp = _t1(db, b)
        except ValueError as e: raise HTTPException(422, str(e))
        rules = [{"jurisdiction": r.jurisdiction, "rule_id": r.rule_id, "version": r.version, "source_url": r.source_url, "verified_on": r.verified_on.isoformat()}
                 for (y, _j, _i), r in TAX._rules.items() if y == b.year]
        docs = [{"filename": d.filename, "sha256": d.sha256, "classification": d.classification, "status": d.status} for d in db.scalars(select(Document)) if d.status == "approved"]
        inputs = {k: v for k, v in b.model_dump().items() if k not in ("business_expenses",)} | {"business_expenses": b.business_expenses}
        man = evidence.manifest(b.year, _ser(inputs), rules, docs, _ser({"t1": res, "capital_gains": cg}), res["flags"])
        z = evidence.build_zip(man, {"dispositions": [_ser({k: v for k, v in d.items() if k != "flags"}) for d in disp], "documents": docs})
        db.add(AuditLog(actor=u.username, action="evidence.export", detail=f"year={b.year} sha={man['manifest_sha256'][:12]}")); db.commit()
        return {"filename": f"evidence-{b.year}.zip", "manifest_sha256": man["manifest_sha256"], "zip_b64": base64.b64encode(z).decode()}

    # ---- retention, audit, settings, backup ----
    class RetIn(BaseModel):
        retention_until: date

    @app.post("/api/documents/{doc_id}/retention")
    def set_retention(doc_id: str, b: RetIn, db: Session = Depends(auth.get_db), u: User = Dep):
        d = db.get(Document, doc_id)
        if not d: raise HTTPException(404, "not found")
        d.retention_until = b.retention_until; db.add(AuditLog(actor=u.username, action="document.retention", detail=doc_id)); db.commit()
        return {"retention_until": b.retention_until.isoformat(), "note": "No delete endpoint exists; originals are preserved."}

    @app.get("/api/audit")
    def audit(limit: int = 100, db: Session = Depends(auth.get_db), _: User = Dep):
        rows = db.scalars(select(AuditLog).order_by(AuditLog.at.desc()).limit(min(limit, 500)))
        return [{"at": r.at.isoformat(), "actor": r.actor, "action": r.action, "detail": r.detail} for r in rows]

    @app.get("/api/settings")
    def settings(_: User = Dep):
        return {"default_currency": "CAD", "supported_currencies": ["CAD"], "currency_note": "Other currencies can be stored on accounts but are not converted.",
                "tenant": "local single-user", "ai_assistant": "not implemented (Module G is built last)"}

    class BackupIn(BaseModel):
        passphrase: str = Field(min_length=12, max_length=256)

    @app.post("/api/backup", status_code=201)
    def make_backup(b: BackupIn, db: Session = Depends(auth.get_db), u: User = Dep):
        """Consistent SQLite copy via the sqlite3 backup API + vault folder, encrypted with the given passphrase."""
        raw = db.get_bind().raw_connection()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                stage = Path(tmp) / "stage"; stage.mkdir()
                dst = sqlite3.connect(stage / "finance.db")
                try: raw.driver_connection.backup(dst)
                finally: dst.close()
                vault = data_dir() / "vault"
                if vault.exists(): shutil.copytree(vault, stage / "vault")
                out_dir = data_dir() / "backups"; out_dir.mkdir(exist_ok=True)
                name = f"backup-{date.today().isoformat()}-{len(list(out_dir.glob('*.enc'))) + 1}.enc"
                sha = backup_mod.create_backup(stage, out_dir / name, b.passphrase)
        finally: raw.close()
        db.add(AuditLog(actor=u.username, action="backup.create", detail=name)); db.commit()
        return {"file": name, "plaintext_sha256": sha, "location": "backups folder in your data directory (keep a copy off this computer)"}
