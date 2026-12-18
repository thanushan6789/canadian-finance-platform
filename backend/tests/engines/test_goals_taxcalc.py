from datetime import date
from decimal import Decimal as X
import pytest
from app.engines.goals import goal_progress, reconcile_account
from app.engines.tax_calc import taxable_capital_gain, rrsp_deduction, t2125_net


def test_goal_progress():
    r = goal_progress("12000", "3000", date(2027, 12, 1), date(2026, 12, 1), "500")
    assert r["months_left"] == 12 and r["required_monthly"] == X("750.00") and r["on_track"] is False
    assert r["percent_complete"] == X("25.00") and r["projected_at_date"] == X("9000.00")
    with pytest.raises(ValueError): goal_progress("0", "0", date(2027, 1, 1), date(2026, 1, 1))


def test_reconcile_account():
    ok = reconcile_account("100.00", ["50.00", "-20.00"], "130.00")
    assert ok["reconciled"] and ok["computed"] == X("130.00")
    bad = reconcile_account("100", ["50"], "140")
    assert bad["difference"] == X("-10.00") and bad["hint"]


def test_capital_gain_with_carryforward_synthetic_rate():
    r = taxable_capital_gain(["1000", "-200"], "0.5", "100")   # synthetic rate used in the test only
    assert r["net_capital_gain"] == X("800.00") and r["taxable_capital_gain_before_carryforward"] == X("400.00")
    assert r["carryforward_used"] == X("100.00") and r["taxable_capital_gain"] == X("300.00")


def test_net_loss_carries_forward_and_rate_required():
    r = taxable_capital_gain(["-1000"], "0.5", "50")
    assert r["net_capital_loss_for_year"] == X("500.00") and r["carryforward_remaining"] == X("550.00")
    for bad in ("0", "1.5", "-1"):
        with pytest.raises(ValueError): taxable_capital_gain(["1"], bad)


def test_rrsp_and_t2125():
    r = rrsp_deduction("10000", "8000", "1000")
    assert r["claimable"] == X("7000.00") and r["unused_contributions_carried"] == X("3000.00") and r["flags"]
    b = t2125_net("50000", {"office": "1000", "bad": "-5"})
    assert b["net_business_income"] == X("49005.00")
    assert b["flags"] == ["negative expense in bad"]
