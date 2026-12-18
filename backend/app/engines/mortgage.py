"""Canadian mortgage amortization (Decimal only).

Fixed-rate mortgages are quoted with semi-annual compounding (Interest Act, Canada);
variable-rate mortgages are modelled with monthly compounding. The caller states which.
Principal and interest are always reported separately; principal is never interest.
"""
from dataclasses import dataclass
from decimal import Decimal, localcontext
from app.engines.money import D, q2

PAYMENTS_PER_YEAR = {
    "monthly": 12, "semi_monthly": 24, "biweekly": 26, "weekly": 52,
    "accelerated_biweekly": 26, "accelerated_weekly": 52,
}


@dataclass(frozen=True)
class Payment:
    number: int
    payment: Decimal
    interest: Decimal
    principal: Decimal
    balance: Decimal


def periodic_rate(annual_rate: Decimal, ppy: int, compounding: str) -> Decimal:
    annual_rate = D(annual_rate)
    comp = {"semi_annual": 2, "monthly": 12}.get(compounding)
    if comp is None:
        raise ValueError("compounding must be 'semi_annual' or 'monthly'")
    with localcontext() as ctx:
        ctx.prec = 40
        return (1 + annual_rate / comp) ** (Decimal(comp) / Decimal(ppy)) - 1


def regular_payment(principal, annual_rate, amort_years: int, frequency: str = "monthly",
                    compounding: str = "semi_annual") -> Decimal:
    principal, annual_rate = D(principal), D(annual_rate)
    if principal <= 0 or amort_years <= 0:
        raise ValueError("principal and amortization must be positive")
    if frequency not in PAYMENTS_PER_YEAR:
        raise ValueError(f"unknown frequency {frequency}")
    ppy = PAYMENTS_PER_YEAR[frequency]
    if frequency.startswith("accelerated"):
        monthly = regular_payment(principal, annual_rate, amort_years, "monthly", compounding)
        return q2(monthly / (2 if frequency == "accelerated_biweekly" else 4))
    n = amort_years * ppy
    if annual_rate == 0:
        return q2(principal / n)
    with localcontext() as ctx:
        ctx.prec = 40
        r = periodic_rate(annual_rate, ppy, compounding)
        pay = principal * r / (1 - (1 + r) ** (-n))
    return q2(pay)


def schedule(principal, annual_rate, amort_years: int, frequency: str = "monthly",
             compounding: str = "semi_annual", max_payments: int | None = None) -> list[Payment]:
    """Full schedule; the last payment is adjusted so the balance ends at exactly 0.00."""
    principal = D(principal)
    ppy = PAYMENTS_PER_YEAR[frequency]
    pay = regular_payment(principal, annual_rate, amort_years, frequency, compounding)
    r = periodic_rate(D(annual_rate), ppy, compounding) if D(annual_rate) != 0 else Decimal(0)
    balance, out, n = principal, [], 0
    limit = max_payments or amort_years * ppy * 2 + 10  # accelerated pays off early
    while balance > 0 and n < limit:
        n += 1
        interest = q2(balance * r)
        pmt = pay
        if pmt - interest >= balance or n == amort_years * ppy:
            pmt = balance + interest
        princ = q2(pmt - interest)
        balance = q2(balance - princ)
        out.append(Payment(n, q2(pmt), interest, princ, balance))
    return out


def balance_after(principal, annual_rate, amort_years, payments_made: int, **kw) -> Decimal:
    sched = schedule(principal, annual_rate, amort_years, **kw)
    if payments_made <= 0:
        return q2(D(principal))
    return sched[min(payments_made, len(sched)) - 1].balance
