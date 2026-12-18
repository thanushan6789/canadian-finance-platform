from decimal import Decimal as X
import pytest
from app.engines.taxrules import Registry, MissingTaxRule
from app.engines import tax_data_2026
from app.engines.tax_estimate import estimate


def reg():
    return tax_data_2026.load(Registry())


def test_100k_hand_computed():
    e = estimate(reg(), 2026, "100000")
    # fed: 58523*.14 + 41477*.205 = 8193.22 + 8502.785 = 16696.005; credit 16452*.14 = 2303.28
    assert e.federal_before_credits == X("16696.01") and e.federal_bpa_credit == X("2303.28")
    assert e.federal_tax == X("14392.73")
    # ON: 53891*.0505 + 46109*.0915 = 2721.4955 + 4218.9735 = 6940.469; credit 12989*.0505 = 655.9445
    assert e.ontario_basic_tax == X("6284.52")
    assert e.ontario_surtax == X("93.30")          # 20% x (6284.5245-5818)
    assert e.ontario_health_premium == X("750")
    assert e.total == X("14392.73") + X("6284.52") + X("93.30") + X("750")


def test_bpa_phase_down_midpoint():
    e = estimate(reg(), 2026, "219961", net_income="219961")
    # midpoint of 181440..258482 -> BPA 15640.5 -> credit 2189.67
    assert e.federal_bpa_credit == X("2189.67")


def test_health_premium_all_bands_hand_computed():
    from app.engines.tax_estimate import health_premium
    rule = reg().get(2026, "CA-ON", "health_premium")
    cases = {"15000": "0", "22000": "120", "30000": "300", "37000": "360", "40000": "450", "48500": "575", "50000": "600",
             "72100": "625", "100000": "750", "200100": "775", "250000": "900", "20000": "0", "36000": "300", "48000": "450"}
    for income, want in cases.items():
        assert health_premium(X(income), rule) == X(want), income


def test_low_income_estimate_with_tax_reduction():
    e = estimate(reg(), 2026, "20000")
    # federal: 2800 - 2303.28 = 496.72 ; ON: 1010 - 655.9445 = 354.0555 ; reduction = 600 - 354.0555 = 245.9445
    assert e.federal_tax == X("496.72") and e.ontario_basic_tax == X("354.06")
    assert e.ontario_tax_reduction == X("245.94") and e.ontario_tax_after_reduction == X("108.11")
    assert e.ontario_health_premium == X("0.00") and e.total == X("604.83")


def test_tax_reduction_with_dependant_and_nil_at_higher_income():
    e = estimate(reg(), 2026, "20000", ontario_dependants=1)
    assert e.ontario_tax_reduction == X("354.06") and e.ontario_tax_after_reduction == X("0.00")   # 2*(300+575)=1750 > tax
    assert estimate(reg(), 2026, "100000").ontario_tax_reduction == X("0.00")


def test_canada_employment_amount_credit():
    e = estimate(reg(), 2026, "50000", employment_income="50000")
    assert e.federal_other_credits == X("210.14")     # 1501 x 0.14 = 210.14


def test_payroll_contributions_hand_computed():
    from app.engines.tax_estimate import payroll_contributions
    hi = payroll_contributions(reg(), 2026, "100000")
    assert (hi["cpp_base"], hi["cpp_additional"], hi["cpp2"], hi["ei"]) == (X("3519.45"), X("711.00"), X("416.00"), X("1123.07"))
    mid = payroll_contributions(reg(), 2026, "50000")   # pensionable 46500
    assert (mid["cpp_base"], mid["cpp_additional"], mid["cpp2"], mid["ei"]) == (X("2301.75"), X("465.00"), X("0.00"), X("815.00"))


def test_registered_limits_and_inclusion_rate_rules_present():
    r = reg()
    assert r.get(2026, "CA-FED", "registered_limits").param("rrsp_dollar_limit") == X("33810")
    assert r.get(2026, "CA-FED", "capital_gains_inclusion").param("rate") == X("0.5")


def test_no_fallback_to_other_year():
    with pytest.raises(MissingTaxRule):
        estimate(reg(), 2025, "100000")


def test_every_rule_has_official_source_and_date():
    for r in reg()._rules.values():
        assert r.source_url.startswith("https://www.canada.ca/") and r.verified_on.year == 2026
