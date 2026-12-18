"""Rental/property classification and reports. Tax treatment is FLAGGED, never silently decided.
Mortgage principal is never deductible rental interest."""
from dataclasses import dataclass, field
from decimal import Decimal
from app.engines.money import D, q2

CLASSES = ("mortgage_principal", "mortgage_interest", "repairs", "maintenance",
           "capital_improvement", "other_rental_expense")
AMBIGUOUS_WORDS = ("renovat", "replace", "new roof", "upgrade", "install", "addition", "remodel")


@dataclass
class Classified:
    amount: Decimal
    cls: str
    flags: list[str] = field(default_factory=list)


def classify(description: str, amount, user_class: str | None = None) -> Classified:
    amt = D(amount)
    if user_class:
        if user_class not in CLASSES:
            raise ValueError(f"unknown class {user_class}")
        return Classified(amt, user_class)
    d = description.lower()
    flags: list[str] = []
    if "principal" in d:
        cls = "mortgage_principal"
    elif "mortgage interest" in d or d.strip() == "interest":
        cls = "mortgage_interest"; flags.append("confirm interest relates to the rental portion only")
    elif "repair" in d or "fix" in d:
        cls = "repairs"
    elif "maintenance" in d or "cleaning" in d or "landscap" in d:
        cls = "maintenance"
    elif "capital" in d:
        cls = "capital_improvement"
    else:
        cls = "other_rental_expense"; flags.append("unclassified: review")
    if cls in ("repairs", "maintenance", "other_rental_expense") and any(w in d for w in AMBIGUOUS_WORDS):
        flags.append("may be a capital improvement rather than a current expense: review")
    return Classified(amt, cls, flags)


def rental_report(income: list, expenses: list[Classified]) -> dict:
    inc = sum((D(i) for i in income), Decimal(0))
    by = {c: Decimal(0) for c in CLASSES}
    for e in expenses:
        by[e.cls] += e.amount
    deductible = by["mortgage_interest"] + by["repairs"] + by["maintenance"] + by["other_rental_expense"]
    cash_out = sum(by.values(), Decimal(0))
    return {
        "income": q2(inc),
        "expenses_by_class": {k: q2(v) for k, v in by.items()},
        "candidate_deductible_expenses": q2(deductible),   # candidate only; capital items excluded (CCA)
        "net_rental_income_candidate": q2(inc - deductible),
        "cash_flow": q2(inc - cash_out),                    # includes principal; differs from taxable income
        "flags": [f for e in expenses for f in e.flags],
    }


def equity(market_value, mortgage_balance) -> Decimal:
    return q2(D(market_value) - D(mortgage_balance))
