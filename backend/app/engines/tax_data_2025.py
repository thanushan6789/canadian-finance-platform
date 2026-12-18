"""2025 data, read 2026-12-17 from official canada.ca pages (Ontario items from the T4032-ON July 2025 payroll guide).
Loaded: federal brackets, federal BPA, Canada employment amount, Ontario brackets, BPA, surtax, tax reduction, health premium,
registered plan limits, capital gains inclusion rule. NOT loaded: 2025 CPP/EI amounts and other credits.
The federal lowest rate for 2025 is the CRA's blended 14.5% (15% cut to 14% on July 1, 2025); the CRA's maximum Canada employment
credit of $213.30 = $1,471 x 14.5% confirms the 14.5% credit rate."""
from datetime import date
from decimal import Decimal as X
from app.engines.taxrules import Registry, TaxRule, Bracket

VERIFIED = date(2026, 12, 17)
EFFECTIVE = date(2025, 1, 1)
RATES_2025 = "https://www.canada.ca/en/revenue-agency/services/tax/individuals/frequently-asked-questions-individuals/canadian-income-tax-rates-individuals-current-previous-years/last-year.html"
BPA_2025 = "https://www.canada.ca/line-30000"
T4032ON_JUL_2025 = "https://www.canada.ca/en/revenue-agency/services/forms-publications/payroll/t4032-payroll-deductions-tables-previous-years/t4032on-july-2025/t4032on-july-general-information.html"
WHATS_NEW = "https://www.canada.ca/en/revenue-agency/services/tax/registered-plans-administrators/whats-new.html"
CRA_CG_2025 = "https://www.canada.ca/en/revenue-agency/news/newsroom/tax-tips/tax-tips-2025/update-cra-administration-proposed-capital-gains-taxation-changes.html"

UNVERIFIED = [
    "2025 CPP/EI contribution amounts (not read)",
    "Federal and Ontario non-refundable credits other than the basic personal amount and Canada employment amount",
    "CPP/EI tax treatment, dividend credits (see engines/dividends.py), Ontario tax reduction order vs surtax (confirm on ON428)",
    "Ontario figures come from the July 2025 payroll guide; confirm against the 2025 ON428 form",
]


def load(reg: Registry) -> Registry:
    reg.add(TaxRule(2025, "CA-FED", "brackets", "2025.1", "progressive: sum of rate x income slice (lowest rate is blended 14.5%)", EFFECTIVE, RATES_2025, VERIFIED,
        brackets=(Bracket(X("57375"), X("0.145")), Bracket(X("114750"), X("0.205")), Bracket(X("177882"), X("0.26")),
                  Bracket(X("253414"), X("0.29")), Bracket(None, X("0.33")))))
    reg.add(TaxRule(2025, "CA-FED", "basic_personal_amount", "2025.1",
        "BPA = max_bpa for net income <= 177882; linear down to min_bpa at 253414 (CRA Worksheet 5000-D1); credit = BPA x credit_rate",
        EFFECTIVE, BPA_2025, VERIFIED,
        params=(("max_bpa", "16129"), ("min_bpa", "14538"), ("phase_start", "177882"), ("phase_end", "253414"), ("credit_rate", "0.145"))))
    reg.add(TaxRule(2025, "CA-ON", "brackets", "2025.1", "progressive: sum of rate x income slice", EFFECTIVE, RATES_2025, VERIFIED,
        brackets=(Bracket(X("52886"), X("0.0505")), Bracket(X("105775"), X("0.0915")), Bracket(X("150000"), X("0.1116")),
                  Bracket(X("220000"), X("0.1216")), Bracket(None, X("0.1316")))))
    reg.add(TaxRule(2025, "CA-ON", "basic_personal_amount", "2025.1", "credit = bpa x credit_rate (lowest ON rate)", EFFECTIVE, T4032ON_JUL_2025, VERIFIED,
        params=(("bpa", "12747"), ("credit_rate", "0.0505"))))
    reg.add(TaxRule(2025, "CA-ON", "surtax", "2025.1", "20% x max(0, tax-t1) + 36% x max(0, tax-t2)", EFFECTIVE, T4032ON_JUL_2025, VERIFIED,
        params=(("t1", "5710"), ("t2", "7307"), ("r1", "0.20"), ("r2", "0.36"))))
    reg.add(TaxRule(2025, "CA-ON", "tax_reduction", "2025.1", "reduction = min(tax, max(0, 2 x (basic + dependant_amount x dependants) - tax))", EFFECTIVE, T4032ON_JUL_2025, VERIFIED,
        params=(("basic", "294"), ("per_dependant", "544"))))
    reg.add(TaxRule(2025, "CA-ON", "health_premium", "2025.1", "same band formulas as 2026 (see tax_data_2026)", EFFECTIVE, T4032ON_JUL_2025, VERIFIED,
        params=(("b0", "20000"), ("b1", "36000"), ("b2", "48000"), ("b3", "72000"), ("b4", "200000"),
                ("c1", "300"), ("c2", "450"), ("c3", "600"), ("c4", "750"), ("c5", "900"), ("r_low", "0.06"), ("r_high", "0.25"))))
    reg.add(TaxRule(2025, "CA-FED", "canada_employment_amount", "2025.1", "credit = min(employment income, amount) x credit_rate", EFFECTIVE, T4032ON_JUL_2025, VERIFIED,
        params=(("amount", "1471"), ("credit_rate", "0.145")), notes="CRA: maximum credit $213.30 = 1471 x 14.5%."))
    reg.add(TaxRule(2025, "CA-FED", "registered_limits", "2025.1", "dollar limits for registered plans (reference values)", EFFECTIVE, WHATS_NEW, VERIFIED,
        params=(("rrsp_dollar_limit", "32490"), ("tfsa_dollar_limit", "7000"), ("fhsa_annual", "8000"), ("fhsa_lifetime", "40000"))))
    reg.add(TaxRule(2025, "CA-FED", "capital_gains_inclusion", "2025.1", "taxable capital gain = inclusion rate x net capital gain", EFFECTIVE, CRA_CG_2025, VERIFIED,
        params=(("rate", "0.5"),), notes="CRA: 'all capital gains realized before January 1, 2026 will be subject to the currently enacted inclusion rate of one-half.'"))
    return reg
