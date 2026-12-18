from datetime import date
from decimal import Decimal as X
import pytest
from app.engines.ledger import Txn, find_duplicates, pair_transfers, cash_flow, net_worth
from app.engines.retirement import Assumptions, scenarios
from app.engines.taxrules import Registry, TaxRule, Bracket, MissingTaxRule, tax_on


def T(i, acct, d, amt, desc="", ext=None):
    return Txn(i, acct, date(2024, 5, d), X(amt), desc, ext)


def test_dedupe_by_external_id_and_by_fields():
    ex = [T("1", "chq", 1, "-5.00", "Coffee"), T("2", "chq", 2, "-9", ext="B1")]
    inc = [T("a", "chq", 1, "-5.00", " coffee "), T("b", "chq", 2, "-9", ext="B1"), T("c", "chq", 3, "-5.00", "Coffee")]
    assert find_duplicates(ex, inc) == {"a": "1", "b": "2"}


def test_two_identical_rows_in_one_import_are_not_dupes():
    assert find_duplicates([], [T("a", "chq", 1, "-5", "Coffee"), T("b", "chq", 1, "-5", "Coffee")]) == {}


def test_transfer_not_double_counted_and_card_payment_not_expense():
    txns = [
        T("p1", "visa", 1, "-120.00", "Groceries"),        # purchase on card: real expense
        T("pay", "chq", 5, "-120.00", "Visa payment"),     # bank outflow
        T("rcv", "visa", 5, "120.00", "Payment received"), # card inflow
        T("sal", "chq", 3, "3000.00", "Pay"),
    ]
    pairs = pair_transfers(txns)
    assert pairs == [("pay", "rcv")]
    ids = {i for p in pairs for i in p}
    cf = cash_flow(txns, ids, {"visa"})
    assert cf == {"income": X("3000.00"), "expense": X("120.00"), "net": X("2880.00")}


def test_net_worth():
    r = net_worth({"chq": X("1000"), "visa": X("-250"), "mortgage": X("-300000")}, {"visa", "mortgage"})
    assert r["net_worth"] == X("-299250.00")


def test_retirement_three_scenarios_ordered():
    a = Assumptions(40, 65, 95, X("200000"), X("10000"), X("60000"), X("30000"), X("0.05"), X("0.02"))
    s = scenarios(a)
    assert s["conservative"]["assets_at_retirement_real"] < s["expected"]["assets_at_retirement_real"] < s["optimistic"]["assets_at_retirement_real"]
    with pytest.raises(ValueError):
        scenarios(Assumptions(70, 65, 95, X(0), X(0), X(0), X(0), X("0.05"), X("0.02")))


def test_retirement_depletion_detected():
    a = Assumptions(60, 65, 95, X("10000"), X("0"), X("60000"), X("10000"), X("0.04"), X("0.02"))
    assert scenarios(a)["expected"]["depletion_age"] == 65


def test_tax_registry_never_reuses_other_year():
    reg = Registry()
    rule = TaxRule(2099, "TEST", "brackets", "1", "synthetic", date(2099, 1, 1), "https://example.test/rules", date(2026, 12, 17),
                   (Bracket(X("1000"), X("0.10")), Bracket(None, X("0.20"))))
    reg.add(rule)
    assert tax_on("1500", reg.get(2099, "TEST", "brackets")) == X("200.00")  # synthetic numbers only
    with pytest.raises(MissingTaxRule):
        reg.get(2100, "TEST", "brackets")
    with pytest.raises(ValueError):
        reg.add(TaxRule(2099, "TEST", "x", "1", "", date(2099, 1, 1), "http://insecure", date(2026, 12, 17), ()))
