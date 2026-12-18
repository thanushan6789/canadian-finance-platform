from decimal import Decimal
import pytest
from app.engines import mortgage as m
from app.engines.money import D


def test_known_semi_annual_payment():
    # $500,000, 5.00% fixed (semi-annual), 25y monthly: widely published payment is ~$2,908.
    p = m.regular_payment("500000", "0.05", 25)
    assert Decimal("2905") < p < Decimal("2912")


def test_schedule_ends_at_zero_and_sums():
    s = m.schedule("300000", "0.045", 25)
    assert s[-1].balance == Decimal("0.00")
    assert sum(x.principal for x in s) == Decimal("300000.00")
    assert all(x.interest + x.principal == x.payment for x in s)


def test_principal_and_interest_are_separate_and_positive():
    s = m.schedule("100000", "0.06", 10)
    assert all(x.interest > 0 and x.principal > 0 for x in s)
    assert s[0].interest > s[-1].interest


def test_zero_rate():
    s = m.schedule("12000", "0", 1)
    assert len(s) == 12 and all(x.interest == 0 for x in s)


def test_accelerated_biweekly_pays_off_sooner():
    mon = m.schedule("400000", "0.05", 25)
    acc = m.schedule("400000", "0.05", 25, "accelerated_biweekly")
    assert acc[-1].balance == 0 and len(acc) / 26 < len(mon) / 12


def test_floats_rejected():
    with pytest.raises(TypeError):
        D(0.1)


def test_balance_after():
    assert m.balance_after("100000", "0.05", 25, 0) == Decimal("100000.00")
    assert m.balance_after("100000", "0.05", 25, 12) < Decimal("100000")
