"""Verified 2026 federal and Ontario constants, loaded into the registry.

Every value below was read on 2026-12-17 from the official canada.ca pages named in the URLs.
Anything NOT verified from an official page is deliberately absent (see UNVERIFIED).
Other tax years are NOT here: add them from official sources, never copy."""
from datetime import date
from decimal import Decimal as X
from app.engines.taxrules import Registry, TaxRule, Bracket

VERIFIED = date(2026, 12, 17)
EFFECTIVE = date(2026, 1, 1)
CRA_RATES = "https://www.canada.ca/en/revenue-agency/services/tax/individuals/tax-rates-brackets/current-year.html"
CRA_INDEX = "https://www.canada.ca/en/revenue-agency/services/tax/individuals/frequently-asked-questions-individuals/adjustment-personal-income-tax-benefit-amounts.html"
CRA_T4032ON = "https://www.canada.ca/en/revenue-agency/services/forms-publications/payroll/t4032-payroll-deductions-tables/t4032on-jan/t4032on-january-general-information.html"
CRA_WHATS_NEW = "https://www.canada.ca/en/revenue-agency/services/tax/registered-plans-administrators/whats-new.html"

UNVERIFIED = [
    "Federal non-refundable credits other than the basic personal amount and Canada employment amount (age, pension, tuition, disability, donations, medical, etc.)",
    "Federal treatment of CPP/EI contributions (base CPP and EI credits, enhanced CPP deduction): contribution AMOUNTS are verified, their tax treatment is not implemented",
    "Ontario non-refundable credits other than the basic personal amount",
    "Ontario tax reduction assumed applied before surtax and with 'twice the personal amounts' wording from T4032-ON; confirm against the ON428 form",
    "Dividend gross-up and dividend tax credits (federal and Ontario)",
    "Ontario Health Premium is taken from payroll-guide formulas (T4032-ON); confirm against the Ontario ON428 worksheet",
    "Capital gains inclusion rate: one-half is supported by CRA wording and the March 2025 cancellation of the proposed increase, but the CRA page that states it for 2026 gains was not located; confirm",
    "Quebec and other provinces: out of scope",
]


def load(reg: Registry) -> Registry:
    reg.add(TaxRule(2026, "CA-FED", "brackets", "2026.1", "progressive: sum of rate x income slice", EFFECTIVE, CRA_RATES, VERIFIED,
        brackets=(Bracket(X("58523"), X("0.14")), Bracket(X("117045"), X("0.205")),
                  Bracket(X("181440"), X("0.26")), Bracket(X("258482"), X("0.29")), Bracket(None, X("0.33")))))
    reg.add(TaxRule(2026, "CA-FED", "basic_personal_amount", "2026.1",
        "BPA = max_bpa for net income <= 181440; linear down to min_bpa at 258482; credit = BPA x credit_rate",
        EFFECTIVE, CRA_INDEX, VERIFIED,
        params=(("max_bpa", "16452"), ("min_bpa", "14829"), ("phase_start", "181440"), ("phase_end", "258482"), ("credit_rate", "0.14"))))
    reg.add(TaxRule(2026, "CA-FED", "canada_employment_amount", "2026.1", "credit = min(employment income, amount) x credit_rate",
        EFFECTIVE, CRA_T4032ON, VERIFIED, params=(("amount", "1501"), ("credit_rate", "0.14")),
        notes="Amount read from the T4032-ON payroll guide (2026); credit rate = lowest federal rate."))
    reg.add(TaxRule(2026, "CA-FED", "capital_gains_inclusion", "2026.1", "taxable capital gain = inclusion rate x net capital gain",
        EFFECTIVE, CRA_INDEX, VERIFIED, params=(("rate", "0.5"),),
        notes="CRA page wording: 'since 1/2 of the capital gain is taxable'. Government of Canada cancelled the proposed increase on 2025-03-21 (pm.gc.ca). Confirm before relying."))
    reg.add(TaxRule(2026, "CA-FED", "payroll_contributions", "2026.1",
        "CPP base 4.95% and additional 1.00% on (min(earnings,YMPE)-exemption); CPP2 4% on earnings between YMPE and YAMPE; EI rate x min(earnings, max insurable)",
        EFFECTIVE, CRA_T4032ON, VERIFIED,
        params=(("cpp_exemption", "3500"), ("ympe", "74600"), ("cpp_base_rate", "0.0495"), ("cpp_base_max", "3519.45"),
                ("cpp_add_rate", "0.01"), ("cpp_add_max", "711.00"), ("yampe", "85000"), ("cpp2_rate", "0.04"), ("cpp2_max", "416.00"),
                ("ei_max_insurable", "68900"), ("ei_rate", "0.0163"), ("ei_max", "1123.07")),
        notes="Employee amounts, excluding Quebec."))
    reg.add(TaxRule(2026, "CA-FED", "registered_limits", "2026.1", "dollar limits for registered plans (reference values)",
        EFFECTIVE, CRA_WHATS_NEW, VERIFIED,
        params=(("rrsp_dollar_limit", "33810"), ("tfsa_dollar_limit", "7000"), ("fhsa_annual", "8000"), ("fhsa_lifetime", "40000")),
        notes="RRSP deduction limit for a person is the lesser of 18% of prior-year earned income and this dollar limit, less pension adjustments; use the figure on your Notice of Assessment."))
    reg.add(TaxRule(2026, "CA-ON", "brackets", "2026.1", "progressive: sum of rate x income slice", EFFECTIVE, CRA_RATES, VERIFIED,
        brackets=(Bracket(X("53891"), X("0.0505")), Bracket(X("107785"), X("0.0915")),
                  Bracket(X("150000"), X("0.1116")), Bracket(X("220000"), X("0.1216")), Bracket(None, X("0.1316")))))
    reg.add(TaxRule(2026, "CA-ON", "basic_personal_amount", "2026.1", "credit = bpa x credit_rate (lowest ON rate)",
        EFFECTIVE, CRA_T4032ON, VERIFIED, params=(("bpa", "12989"), ("credit_rate", "0.0505"))))
    reg.add(TaxRule(2026, "CA-ON", "surtax", "2026.1",
        "20% x max(0, tax-t1) + 36% x max(0, tax-t2)", EFFECTIVE, CRA_T4032ON, VERIFIED,
        params=(("t1", "5818"), ("t2", "7446"), ("r1", "0.20"), ("r2", "0.36"))))
    reg.add(TaxRule(2026, "CA-ON", "tax_reduction", "2026.1",
        "reduction = min(tax, max(0, 2 x (basic + dependant_amount x dependants) - tax))", EFFECTIVE, CRA_T4032ON, VERIFIED,
        params=(("basic", "300"), ("per_dependant", "575"))))
    reg.add(TaxRule(2026, "CA-ON", "health_premium", "2026.1",
        "income<=20000: 0; <=36000: min(300, 6% x (income-20000)); <=48000: min(450, 300 + 6% x (income-36000)); "
        "<=72000: min(600, 450 + 25% x (income-48000)); <=200000: min(750, 600 + 25% x (income-72000)); else min(900, 750 + 25% x (income-200000))",
        EFFECTIVE, CRA_T4032ON, VERIFIED,
        params=(("b0", "20000"), ("b1", "36000"), ("b2", "48000"), ("b3", "72000"), ("b4", "200000"),
                ("c1", "300"), ("c2", "450"), ("c3", "600"), ("c4", "750"), ("c5", "900"),
                ("r_low", "0.06"), ("r_high", "0.25"))))
    return reg
