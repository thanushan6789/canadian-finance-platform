"""Dividend gross-up and tax credits (pure, Decimal). REFERENCE RATES ONLY, not a verified year rule.
Sources read 2026-12-17:
  gross-up 138% eligible / 115% other: https://www.canada.ca/line-12000 (current CRA page; page does not print a year)
  federal DTC 15.0198% (eligible) / 9.0301% (other) of the taxable amount: CRA 2020 archived guide (line 425), NOT re-verified for 2025/2026
  Ontario DTC 10.0% eligible / 2.9863% other: https://www.ontario.ca/page/ontario-dividend-tax-credit (table lists 2020-2025; 2026 not listed)
Because the credit rates are not verified for the tax year, callers must confirm them (confirmed=True) and the result says so."""
from decimal import Decimal as X
from app.engines.money import D, q2

REFERENCE = {
    "gross_up_eligible": X("1.38"), "gross_up_other": X("1.15"),
    "fed_dtc_eligible": X("0.150198"), "fed_dtc_other": X("0.090301"),
    "on_dtc_eligible": X("0.10"), "on_dtc_other": X("0.029863"),
}
SOURCES = ["https://www.canada.ca/line-12000", "https://www.canada.ca/en/revenue-agency/services/forms-publications/tax-packages-years/archived-general-income-tax-benefit-package-2020/5000-g/income-tax-benefit-guide-federal-tax-credits.html",
           "https://www.ontario.ca/page/ontario-dividend-tax-credit"]


def dividend_effects(eligible_actual, other_actual, rates: dict | None = None, confirmed: bool = False) -> dict:
    """Taxable (grossed-up) amounts and credits. Taxable amounts go to lines 12000/12010; credits reduce tax payable."""
    r = {**REFERENCE, **(rates or {})}
    r = {k: D(v) for k, v in r.items()}
    e, o = D(eligible_actual), D(other_actual)
    te, to = e * r["gross_up_eligible"], o * r["gross_up_other"]
    flags = []
    if not confirmed:
        flags.append("Credit rates are reference values not verified for this tax year; confirm them before use (confirmed=false).")
    if rates: flags.append("Custom rates supplied by the user were used.")
    return {"actual_eligible": q2(e), "actual_other": q2(o), "taxable_eligible_line_12000": q2(te), "taxable_other_line_12010": q2(to),
            "taxable_total": q2(te + to),
            "federal_dtc": q2(te * r["fed_dtc_eligible"] + to * r["fed_dtc_other"]),
            "ontario_dtc": q2(te * r["on_dtc_eligible"] + to * r["on_dtc_other"]),
            "rates_used": {k: str(v) for k, v in r.items()}, "sources": SOURCES, "flags": flags}
