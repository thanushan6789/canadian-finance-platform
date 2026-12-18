"""Financial goals and account reconciliation (Decimal, deterministic)."""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from app.engines.money import D, q2


def goal_progress(target, current, target_date: date, today: date, monthly_contribution=0) -> dict:
    target, current, contrib = D(target), D(current), D(monthly_contribution)
    if target <= 0:
        raise ValueError("target must be positive")
    remaining = max(target - current, Decimal(0))
    months_left = max((target_date.year - today.year) * 12 + (target_date.month - today.month), 0)
    needed = q2(remaining / months_left) if months_left else q2(remaining)
    projected = q2(current + contrib * months_left)
    return {"percent_complete": q2(min(current / target, Decimal(1)) * 100), "remaining": q2(remaining),
            "months_left": months_left, "required_monthly": needed, "projected_at_date": projected,
            "on_track": projected >= target}


def reconcile_account(opening_balance, txn_amounts: list, statement_balance) -> dict:
    """Computed balance vs the statement balance the user types in. Never auto-adjusts records."""
    computed = D(opening_balance) + sum((D(a) for a in txn_amounts), Decimal(0))
    diff = q2(D(statement_balance) - computed)
    return {"computed": q2(computed), "statement": q2(D(statement_balance)), "difference": diff,
            "reconciled": diff == 0,
            "hint": None if diff == 0 else "Check for missing/duplicate transactions, pending items, or a wrong opening balance."}
