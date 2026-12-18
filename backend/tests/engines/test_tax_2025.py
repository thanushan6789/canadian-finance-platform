from decimal import Decimal as X
import pytest
from app.engines.taxrules import Registry, MissingTaxRule, tax_on
from app.engines import tax_data_2025, tax_data_2026
from app.engines.tax_estimate import estimate


def reg():
    return tax_data_2026.load(tax_data_2025.load(Registry()))


def test_2025_federal_brackets_hand_computed():
    r = reg().get(2025, "CA-FED", "brackets")
    # 57375*.145 = 8319.375 ; (100000-57375)*.205 = 8738.125 ; total 17057.50
    assert tax_on("100000", r) == X("17057.50")


def test_2025_ontario_brackets_hand_computed():
    r = reg().get(2025, "CA-ON", "brackets")
    # 52886*.0505 = 2670.743 ; (100000-52886)*.0915 = 4310.931 ; total 6981.674 -> 6981.67
    assert tax_on("100000", r) == X("6981.67")


def test_2025_full_estimate_100k_hand_computed():
    e = estimate(reg(), 2025, "100000")
    # fed: 17057.50 - 16129 x 0.145 (2338.705) = 14718.795 -> 14718.80
    assert e.federal_tax == X("14718.80") and e.federal_bpa_credit == X("2338.71")
    # ON: 6981.674 - 12747 x .0505 (643.7235) = 6337.9505 ; no reduction ; surtax 20% x (6337.9505 - 5710) = 125.5901
    assert e.ontario_basic_tax == X("6337.95") and e.ontario_tax_reduction == X("0.00") and e.ontario_surtax == X("125.59")
    assert e.ontario_health_premium == X("750.00") and e.total == X("21932.34")


def test_2025_employment_amount_and_reduction_and_limits():
    r = reg()
    assert estimate(r, 2025, "50000", employment_income="50000").federal_other_credits == X("213.30")
    assert estimate(r, 2025, "20000").ontario_tax_reduction > 0
    assert r.get(2025, "CA-FED", "registered_limits").param("rrsp_dollar_limit") == X("32490")


def test_2025_and_2026_are_independent():
    assert reg().get(2026, "CA-FED", "brackets") is not reg().get(2025, "CA-FED", "brackets")
    assert reg().get(2025, "CA-FED", "brackets").brackets[0].rate == X("0.145")
