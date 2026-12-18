"""Proposed T1 summary: assembles already-calculated pieces. Display/review only; never filed.
Line numbers are navigation aids, verify against the CRA form for the year.
Dividends: grossed-up amounts included when supplied; credits are reported separately, not applied. NOT implemented: CPP/EI treatment, most deductions and credits."""
from decimal import Decimal
from app.engines.money import D, q2

LINES = {"taxable_dividends": "12000/12010", "employment": "10100", "interest_other_investment": "12100", "rental": "12600", "taxable_capital_gains": "12700",
         "business": "13500", "rrsp_deduction": "20800", "taxable_income": "26000"}


def proposed_t1(year: int, employment=0, interest=0, taxable_capital_gain=0, rental_net=0, business_net=0,
                rrsp_deduction=0, other_deductions=0, dividends_received=0, taxable_dividends=0, dividend_credits=None) -> dict:
    inc = {"employment": D(employment), "interest_other_investment": D(interest), "rental": D(rental_net),
           "taxable_capital_gains": D(taxable_capital_gain), "business": D(business_net), "taxable_dividends": D(taxable_dividends)}
    total_income = sum(inc.values(), Decimal(0))
    ded = D(rrsp_deduction) + D(other_deductions)
    taxable = max(total_income - ded, Decimal(0))
    flags = ["Estimate for review, not a return. Nothing is filed automatically."]
    if D(dividends_received) > 0 and D(taxable_dividends) == 0:
        flags.append("Dividends were recorded but no eligible/other amounts were entered, so they are NOT included. Enter them from your T5/T3/T4PS slips.")
    if D(taxable_dividends) > 0:
        flags.append("Dividend credit rates are reference values; confirm them (see dividend flags).")
    if inc["rental"] < 0:
        flags.append("Rental loss: restrictions may apply, review.")
    return {"tax_year": year, "lines": {k: {"cra_line": LINES[k], "amount": q2(v)} for k, v in inc.items()},
            "total_income": q2(total_income), "deductions": {"rrsp_deduction": {"cra_line": LINES["rrsp_deduction"], "amount": q2(D(rrsp_deduction))},
            "other_deductions": q2(D(other_deductions))}, "taxable_income": q2(taxable), "taxable_income_line": LINES["taxable_income"], "dividend_credits": dividend_credits, "flags": flags}
