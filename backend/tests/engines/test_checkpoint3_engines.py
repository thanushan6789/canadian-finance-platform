from datetime import date
from decimal import Decimal as X
import pytest
from app.engines.ledger import Txn
from app.engines.categorize import Rule, categorize, spend_by_category, budget_status, detect_recurring
from app.engines.property import classify, rental_report, equity
from app.engines.reconcile import T5008Line, reconcile_t5008, reconcile_income


def T(i, d, amt, desc, acct="chq"):
    return Txn(i, acct, date(2024, 1, d), X(amt), desc)


def test_rules_first_match_and_correction_wins():
    rules = [Rule("loblaws", "Groceries"), Rule("lob", "Other")]
    t = T("1", 1, "-50", "LOBLAWS #12")
    assert categorize(t, rules) == "Groceries"
    assert categorize(t, rules, {"1": "Household"}) == "Household"
    assert categorize(T("2", 1, "-5", "???"), rules) == "Uncategorized"


def test_spend_excludes_transfers_and_income_and_budget_status():
    txns = [T("a", 1, "-50", "Loblaws"), T("b", 2, "-100", "Visa payment"), T("c", 3, "2000", "Pay")]
    s = spend_by_category(txns, [Rule("loblaws", "Groceries")], {"b"})
    assert s == {"Groceries": X("50.00")}
    st = budget_status({"Groceries": X("40")}, s)
    assert st["Groceries"]["over"] and st["Groceries"]["remaining"] == X("-10.00")


def test_recurring_detection():
    ts = [Txn(str(i), "chq", date(2024, m, 5), X("-60.00"), "Rogers") for i, m in enumerate((1, 2, 3, 4))]
    r = detect_recurring(ts)
    assert len(r) == 1 and r[0]["typical_amount"] == X("60.00")
    assert detect_recurring(ts[:2]) == []


def test_principal_never_deductible_and_flags():
    exp = [classify("Mortgage principal", "800"), classify("Mortgage interest", "400"),
           classify("Roof replace", "5000"), classify("Furnace repair", "300")]
    assert exp[0].cls == "mortgage_principal"
    assert any("capital" in f for f in exp[2].flags)
    rep = rental_report(["2000"], exp)
    assert rep["expenses_by_class"]["mortgage_principal"] == X("800.00")
    assert rep["candidate_deductible_expenses"] == X("5700.00")   # interest+repairs+roof(flagged); principal excluded
    assert rep["cash_flow"] == X("2000") - X("6500.00")


def test_user_class_override_and_equity():
    assert classify("x", "1", "capital_improvement").cls == "capital_improvement"
    with pytest.raises(ValueError):
        classify("x", "1", "bogus")
    assert equity("700000", "400000.50") == X("299999.50")


def test_t5008_not_trusted_blindly():
    slip = [T5008Line("AAA", X("1500"), X("900")), T5008Line("BBB", X("10"), None)]
    comp = {"AAA": {"proceeds": X("1500"), "acb": X("755")}, "CCC": {"proceeds": X("5"), "acb": X("4")}}
    r = {x["security"]: x for x in reconcile_t5008(slip, comp)}
    assert r["AAA"]["status"] == "review" and r["AAA"]["book_value_diff"] == X("145.00")
    assert r["BBB"]["status"] == "slip_only" and r["CCC"]["status"] == "recorded_only"


def test_income_reconciliation():
    r = reconcile_income({"interest": X("100.00")}, {"interest": X("100.00"), "dividends": X("5")})
    assert r["interest"]["status"] == "ok" and r["dividends"]["status"] == "review"
