"""Retirement projection with three scenarios. All inputs are labelled ASSUMPTIONS, not facts.
Real-dollar projection: nominal return is deflated by inflation, so outputs are in today's dollars.
Does not guarantee returns. CPP/OAS amounts are user-supplied assumptions (no built-in values).
"""
from dataclasses import dataclass
from decimal import Decimal
from app.engines.money import D, q2


@dataclass(frozen=True)
class Assumptions:
    current_age: int
    retirement_age: int
    end_age: int
    current_assets: Decimal
    annual_contribution: Decimal
    annual_spending: Decimal          # in today's dollars, from retirement start
    annual_pension_income: Decimal    # CPP+OAS+pension, today's dollars, user-supplied
    nominal_return: Decimal
    inflation: Decimal


SCENARIO_RETURN_DELTA = {"conservative": Decimal("-0.02"), "expected": Decimal("0"), "optimistic": Decimal("0.02")}


def project(a: Assumptions) -> dict:
    if not (a.current_age < a.retirement_age < a.end_age):
        raise ValueError("require current_age < retirement_age < end_age")
    real = (1 + a.nominal_return) / (1 + a.inflation) - 1
    assets = a.current_assets
    for _ in range(a.retirement_age - a.current_age):
        assets = assets * (1 + real) + a.annual_contribution
    at_retirement = assets
    gap = max(a.annual_spending - a.annual_pension_income, Decimal(0))
    depleted_age = None
    for age in range(a.retirement_age, a.end_age):
        assets = assets * (1 + real) - gap
        if assets < 0:
            depleted_age = age
            assets = Decimal(0)
            break
    return {
        "assets_at_retirement_real": q2(at_retirement),
        "annual_funding_gap_real": q2(gap),
        "assets_at_end_real": q2(assets),
        "depletion_age": depleted_age,
        "ready": depleted_age is None,
        "real_return_used": real,
    }


def scenarios(a: Assumptions) -> dict[str, dict]:
    out = {}
    for name, delta in SCENARIO_RETURN_DELTA.items():
        adj = Assumptions(**{**a.__dict__, "nominal_return": a.nominal_return + delta})
        out[name] = project(adj)
    return out
