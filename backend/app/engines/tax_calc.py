"""Tax building blocks that take their official parameters from the caller or the verified registry.
No inclusion rate, RRSP limit or other threshold is hard-coded here: unverified values must be supplied
explicitly (and are recorded in the result) so reports can show the assumption."""
from dataclasses import dataclass
from decimal import Decimal
from app.engines.money import D, q2


def taxable_capital_gain(realized_gains: list, inclusion_rate, net_capital_loss_carryforward=0) -> dict:
    """realized_gains: signed per-disposition gains (non-registered only). Net capital losses carried
    forward are applied against taxable capital gains; superficial-loss review must be done BEFORE this."""
    rate = D(inclusion_rate)
    if not (Decimal(0) < rate <= Decimal(1)):
        raise ValueError("inclusion_rate must be in (0, 1]; confirm it on the CRA capital gains page")
    net = sum((D(g) for g in realized_gains), Decimal(0))
    carry = D(net_capital_loss_carryforward)
    if net >= 0:
        taxable = net * rate
        used = min(carry, taxable)
        return {"net_capital_gain": q2(net), "taxable_capital_gain_before_carryforward": q2(taxable),
                "carryforward_used": q2(used), "taxable_capital_gain": q2(taxable - used),
                "net_capital_loss_for_year": Decimal("0.00"), "carryforward_remaining": q2(carry - used),
                "inclusion_rate_used": rate}
    loss = -net * rate   # net capital loss expressed at the inclusion rate (CRA convention: taxable portion of the loss)
    return {"net_capital_gain": q2(net), "taxable_capital_gain_before_carryforward": Decimal("0.00"),
            "carryforward_used": Decimal("0.00"), "taxable_capital_gain": Decimal("0.00"),
            "net_capital_loss_for_year": q2(loss), "carryforward_remaining": q2(carry + loss),
            "inclusion_rate_used": rate}


def rrsp_deduction(contributions, deduction_limit, claimed_so_far=0) -> dict:
    """User supplies the CRA-stated deduction limit (from the Notice of Assessment). Never guessed."""
    contrib, limit, used = D(contributions), D(deduction_limit), D(claimed_so_far)
    room = max(limit - used, Decimal(0))
    claim = min(contrib, room)
    return {"claimable": q2(claim), "unused_contributions_carried": q2(contrib - claim), "room_before": q2(room),
            "flags": ["contribution exceeds deduction room; check for over-contribution penalty"] if contrib > room else []}


def t2125_net(revenue, expenses: dict) -> dict:
    """Business income summary. Personal/mixed-use items must be pre-allocated by the user; flagged if any expense is negative."""
    rev = D(revenue)
    total = sum((D(v) for v in expenses.values()), Decimal(0))
    flags = [f"negative expense in {k}" for k, v in expenses.items() if D(v) < 0]
    return {"revenue": q2(rev), "total_expenses": q2(total), "net_business_income": q2(rev - total), "flags": flags}
