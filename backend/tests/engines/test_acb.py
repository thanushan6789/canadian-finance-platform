from datetime import date
from decimal import Decimal as X
import pytest
from app.engines.acb import Event, compute, unrealized, t5008_difference


def test_average_cost_and_gain():
    r = compute([
        Event("buy", date(2024, 1, 10), X(100), X(1000), X(10)),
        Event("buy", date(2024, 3, 10), X(100), X(2000), X(10)),
        Event("sell", date(2024, 9, 1), X(50), X(1500), X(10)),
    ])
    # pool ACB 3020 over 200 sh = 15.10/sh; 50 sh -> 755.00; gain = 1500-10-755 = 735
    assert r.dispositions[0].acb_disposed == X("755.00")
    assert r.dispositions[0].gain == X("735.00")
    assert r.quantity == 150 and r.acb == X("2265.00")


def test_return_of_capital_reduces_acb():
    r = compute([Event("buy", date(2024, 1, 1), X(10), X(1000)), Event("roc", date(2024, 6, 1), amount=X(100))])
    assert r.acb == X("900.00")


def test_roc_exceeding_acb_flagged():
    r = compute([Event("buy", date(2024, 1, 1), X(10), X(100)), Event("roc", date(2024, 6, 1), amount=X(150))])
    assert r.acb == 0 and r.flags


def test_split_preserves_acb():
    r = compute([Event("buy", date(2024, 1, 1), X(10), X(1000)), Event("split", date(2024, 2, 1), ratio=X(2))])
    assert r.quantity == 20 and r.acb == X("1000.00")


def test_superficial_loss_flagged():
    r = compute([
        Event("buy", date(2024, 1, 1), X(10), X(1000)),
        Event("sell", date(2024, 5, 1), X(10), X(800)),
        Event("buy", date(2024, 5, 15), X(10), X(800)),
    ])
    assert r.dispositions[0].gain == X("-200.00") and r.dispositions[0].flags


def test_oversell_rejected():
    with pytest.raises(ValueError):
        compute([Event("buy", date(2024, 1, 1), X(1), X(10)), Event("sell", date(2024, 2, 1), X(2), X(30))])


def test_unrealized_and_t5008_diff():
    r = compute([Event("buy", date(2024, 1, 1), X(10), X(1000))])
    assert unrealized(r, "120") == X("200.00")
    assert t5008_difference(X("755.00"), "800") == X("45.00")
