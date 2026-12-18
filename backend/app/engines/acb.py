"""Adjusted cost base, average-cost pool per (account, security) for non-registered accounts.

ACB is computed independently of any slip (T5008 book value is only a comparison input).
Registered accounts (TFSA/RRSP/FHSA) have no capital gains; callers must not feed them here.
Superficial losses are FLAGGED for review, not silently computed.
"""
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from app.engines.money import D, q2


@dataclass(frozen=True)
class Event:
    kind: str                  # buy | sell | reinvest | roc | split
    day: date
    quantity: Decimal = Decimal(0)
    amount: Decimal = Decimal(0)   # buy/reinvest: gross cost; sell: gross proceeds; roc: amount
    fees: Decimal = Decimal(0)
    ratio: Decimal = Decimal(1)    # split: new shares per old share


@dataclass
class Disposition:
    day: date
    quantity: Decimal
    proceeds: Decimal
    fees: Decimal
    acb_disposed: Decimal
    gain: Decimal
    flags: list[str] = field(default_factory=list)


@dataclass
class PoolResult:
    quantity: Decimal
    acb: Decimal
    dispositions: list[Disposition]
    flags: list[str]


def compute(events: list[Event]) -> PoolResult:
    qty, acb = Decimal(0), Decimal(0)
    disps: list[Disposition] = []
    flags: list[str] = []
    ordered = sorted(events, key=lambda e: e.day)  # stable: same-day order preserved
    buys = [e for e in ordered if e.kind in ("buy", "reinvest")]
    for e in ordered:
        if e.kind in ("buy", "reinvest"):
            if e.quantity <= 0:
                raise ValueError("buy quantity must be positive")
            qty += e.quantity
            acb += e.amount + e.fees
        elif e.kind == "split":
            qty = qty * e.ratio
        elif e.kind == "roc":
            acb -= e.amount
            if acb < 0:
                flags.append(f"{e.day}: return of capital exceeded ACB; excess is a capital gain (review)")
                acb = Decimal(0)
        elif e.kind == "sell":
            if e.quantity <= 0 or e.quantity > qty:
                raise ValueError(f"{e.day}: cannot sell {e.quantity}; holding {qty}")
            disposed = acb * e.quantity / qty
            gain = e.amount - e.fees - disposed
            d = Disposition(e.day, e.quantity, e.amount, e.fees, q2(disposed), q2(gain))
            if gain < 0 and any(abs((b.day - e.day).days) <= 30 and b is not e for b in buys):
                d.flags.append("possible superficial loss (purchase within 30 days); review before claiming")
            disps.append(d)
            qty -= e.quantity
            acb -= disposed
        else:
            raise ValueError(f"unknown event kind {e.kind}")
    return PoolResult(qty, q2(acb), disps, flags)


def unrealized(result: PoolResult, market_price) -> Decimal:
    return q2(result.quantity * D(market_price) - result.acb)


def t5008_difference(computed_acb_of_disposition: Decimal, slip_book_value) -> Decimal:
    """Positive = slip book value higher than our independent ACB. Never auto-adopted."""
    return q2(D(slip_book_value) - computed_acb_of_disposition)
