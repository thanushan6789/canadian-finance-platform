"""Checkpoint 5 routes: corrections, transfers, reconciliation, goals, recurring bills, tax calc helpers."""
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.engines import categorize, goals, ledger, tax_calc
from app.local import auth
from app.local.models import Account, AuditLog, Goal, RecurringBill, Transaction, TransactionCorrection, User

Dep = Depends(auth.current_user)


def _dec(s, name):
    try: return Decimal(str(s))
    except (InvalidOperation, ValueError): raise HTTPException(422, f"bad {name}")


def register(app: FastAPI) -> None:
    class CorrIn(BaseModel):
        category: str | None = Field(default=None, max_length=80); note: str | None = Field(default=None, max_length=1000); is_transfer: bool = False

    @app.post("/api/transactions/{tid}/correction")
    def correct(tid: str, b: CorrIn, db: Session = Depends(auth.get_db), u: User = Dep):
        """Stores a correction beside the immutable source row; the source transaction is never modified."""
        if not db.get(Transaction, tid): raise HTTPException(404, "not found")
        row = db.scalars(select(TransactionCorrection).where(TransactionCorrection.transaction_id == tid)).first()
        if row is None: row = TransactionCorrection(transaction_id=tid); db.add(row)
        row.category, row.note, row.is_transfer = b.category, b.note, b.is_transfer
        db.add(AuditLog(actor=u.username, action="transaction.correct", detail=tid)); db.commit()
        return {"ok": True}

    class ReconIn(BaseModel):
        statement_balance: str; as_of: date

    @app.post("/api/accounts/{aid}/reconcile")
    def reconcile(aid: str, b: ReconIn, db: Session = Depends(auth.get_db), _: User = Dep):
        a = db.get(Account, aid)
        if not a: raise HTTPException(404, "not found")
        amts = [t.amount for t in db.scalars(select(Transaction).where(Transaction.account_id == aid, Transaction.day <= b.as_of))]
        r = goals.reconcile_account(a.opening_balance, amts, _dec(b.statement_balance, "statement_balance"))
        return {k: (str(v) if isinstance(v, Decimal) else v) for k, v in r.items()} | {"as_of": b.as_of.isoformat()}

    class GoalIn(BaseModel):
        name: str = Field(min_length=1, max_length=120); target_amount: str; current_amount: str = "0"
        monthly_contribution: str = "0"; target_date: date

    @app.post("/api/goals", status_code=201)
    def add_goal(b: GoalIn, db: Session = Depends(auth.get_db), _: User = Dep):
        g = Goal(name=b.name, target_amount=_dec(b.target_amount, "target_amount"), current_amount=_dec(b.current_amount, "current_amount"),
                 monthly_contribution=_dec(b.monthly_contribution, "monthly_contribution"), target_date=b.target_date)
        if g.target_amount <= 0: raise HTTPException(422, "target must be positive")
        db.add(g); db.commit(); return {"id": g.id}

    @app.get("/api/goals")
    def list_goals(db: Session = Depends(auth.get_db), _: User = Dep):
        out = []
        for g in db.scalars(select(Goal)):
            p = goals.goal_progress(g.target_amount, g.current_amount, g.target_date, date.today(), g.monthly_contribution)
            out.append({"id": g.id, "name": g.name, "target_date": g.target_date.isoformat()} | {k: (str(v) if isinstance(v, Decimal) else v) for k, v in p.items()})
        return out

    @app.get("/api/recurring/candidates")
    def recurring_candidates(db: Session = Depends(auth.get_db), _: User = Dep):
        txns = [ledger.Txn(t.id, t.account_id, t.day, t.amount, t.description) for t in db.scalars(select(Transaction))]
        return [{"description": c["description"], "typical_amount": str(c["typical_amount"]), "occurrences": c["occurrences"],
                 "next_expected": c["next_expected"].isoformat()} for c in categorize.detect_recurring(txns)]

    class BillIn(BaseModel):
        description: str = Field(min_length=1, max_length=200); amount: str; next_due: date; every_days: int = Field(default=30, ge=1, le=366)

    @app.post("/api/recurring", status_code=201)
    def confirm_bill(b: BillIn, db: Session = Depends(auth.get_db), _: User = Dep):
        row = RecurringBill(description=b.description, amount=_dec(b.amount, "amount"), next_due=b.next_due, every_days=b.every_days)
        db.add(row); db.commit(); return {"id": row.id}

    @app.get("/api/recurring/upcoming")
    def upcoming(days: int = 30, db: Session = Depends(auth.get_db), _: User = Dep):
        horizon = date.today() + timedelta(days=min(max(days, 1), 366)); out = []
        for r in db.scalars(select(RecurringBill)):
            d = r.next_due
            while d < date.today(): d += timedelta(days=r.every_days)
            if d <= horizon: out.append({"description": r.description, "amount": str(r.amount), "due": d.isoformat()})
        return sorted(out, key=lambda x: x["due"])

    class CapGainIn(BaseModel):
        realized_gains: list[str]; inclusion_rate: str; net_capital_loss_carryforward: str = "0"

    @app.post("/api/tax/capital-gains")
    def capital_gains(b: CapGainIn, _: User = Dep):
        """inclusion_rate is REQUIRED input: confirm it on the CRA capital gains page for the year."""
        try: r = tax_calc.taxable_capital_gain([_dec(g, "gain") for g in b.realized_gains], _dec(b.inclusion_rate, "inclusion_rate"), _dec(b.net_capital_loss_carryforward, "carryforward"))
        except ValueError as e: raise HTTPException(422, str(e))
        return {k: str(v) for k, v in r.items()}

    class RrspIn(BaseModel):
        contributions: str; deduction_limit: str; claimed_so_far: str = "0"

    @app.post("/api/tax/rrsp-deduction")
    def rrsp(b: RrspIn, _: User = Dep):
        r = tax_calc.rrsp_deduction(_dec(b.contributions, "contributions"), _dec(b.deduction_limit, "deduction_limit"), _dec(b.claimed_so_far, "claimed_so_far"))
        return {k: (str(v) if isinstance(v, Decimal) else v) for k, v in r.items()} | {"note": "deduction_limit must come from your CRA Notice of Assessment"}
