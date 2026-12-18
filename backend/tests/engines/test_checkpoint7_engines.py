import io, zipfile, json
from datetime import date
from decimal import Decimal as X
from types import SimpleNamespace as NS
from app.engines import brokerage as b
from app.engines.t1 import proposed_t1
from app.engines import evidence


def test_brokerage_parse_with_errors():
    cm = b.ColumnMap(date="Date", symbol="Sym", kind="Type", quantity="Qty", amount="Amt", fees="Fee")
    rows = [{"Date": "2024-01-02", "Sym": "xyz", "Type": "buy", "Qty": "10", "Amt": "-1,000.50", "Fee": "9.99"},
            {"Date": "2024-02-01", "Sym": "", "Type": "DIV", "Qty": "", "Amt": "12.00", "Fee": ""},
            {"Date": "2024-02-02", "Sym": "xyz", "Type": "WEIRD", "Qty": "1", "Amt": "1", "Fee": ""},
            {"Date": "2024-02-03", "Sym": "xyz", "Type": "SELL", "Qty": "0", "Amt": "1", "Fee": ""}]
    ok, errs = b.parse(rows, cm)
    assert len(ok) == 1 and ok[0].amount == X("1000.50") and ok[0].fees == X("9.99") and ok[0].symbol == "XYZ"
    assert [e[0] for e in errs] == [3, 4, 5]


def test_dividend_without_symbol_rejected_but_interest_allowed():
    cm = b.ColumnMap(date="d", symbol="s", kind="k", amount="a")
    ok, errs = b.parse([{"d": "2024-01-01", "s": "", "k": "INT", "a": "5"}, {"d": "2024-01-01", "s": "", "k": "DIV", "a": "5"}], cm)
    assert len(ok) == 1 and ok[0].symbol == "CASH" and len(errs) == 1


def test_income_summary_excludes_reinvest_and_separates_registered():
    ev = [NS(account_id="n", kind="dividend", day=date(2024, 3, 1), amount=X("10")),
          NS(account_id="n", kind="reinvest", day=date(2024, 3, 1), amount=X("10")),
          NS(account_id="r", kind="interest", day=date(2024, 3, 1), amount=X("7")),
          NS(account_id="n", kind="interest", day=date(2023, 3, 1), amount=X("99"))]
    s = b.income_summary(ev, {"n": "NONREG", "r": "TFSA"}, 2024)
    assert s["non_registered"]["dividend"] == X("10") and s["non_registered"]["interest"] == 0
    assert s["registered_info_only"]["interest"] == X("7")


def test_proposed_t1_totals_and_flags():
    r = proposed_t1(2026, employment="60000", interest="500", taxable_capital_gain="300", rental_net="-1000", rrsp_deduction="5000", dividends_received="40")
    assert r["total_income"] == X("59800.00") and r["taxable_income"] == X("54800.00")
    assert any("NOT included" in f for f in r["flags"]) and any("Rental loss" in f for f in r["flags"])
    assert proposed_t1(2026, rrsp_deduction="100")["taxable_income"] == X("0.00")


def test_evidence_manifest_deterministic_and_zip():
    args = (2026, {"a": 1}, [{"jurisdiction": "CA-FED", "rule_id": "brackets", "source_url": "https://x"}], [{"sha256": "ab"}], {"t": "1"}, [])
    m1, m2 = evidence.manifest(*args), evidence.manifest(*args)
    assert m1["manifest_sha256"] == m2["manifest_sha256"]
    z = zipfile.ZipFile(io.BytesIO(evidence.build_zip(m1, {"rows": [{"a": "1"}], "empty": []})))
    assert sorted(z.namelist()) == ["manifest.json", "rows.csv"] and json.loads(z.read("manifest.json"))["tax_year"] == 2026


def test_dividend_gross_up_and_credits_hand_computed():
    from app.engines.dividends import dividend_effects
    r = dividend_effects("1000", "500")
    # eligible: 1000 x 1.38 = 1380 ; other: 500 x 1.15 = 575
    assert r["taxable_eligible_line_12000"] == X("1380.00") and r["taxable_other_line_12010"] == X("575.00") and r["taxable_total"] == X("1955.00")
    # fed: 1380 x .150198 = 207.27324 ; 575 x .090301 = 51.922075 ; total 259.195315
    assert r["federal_dtc"] == X("259.20")
    # ON: 1380 x .10 = 138.00 ; 575 x .029863 = 17.171225 ; total 155.171225
    assert r["ontario_dtc"] == X("155.17")
    assert any("confirm" in f for f in r["flags"])
    assert not dividend_effects("1000", "0", confirmed=True)["flags"]


def test_t1_includes_taxable_dividends_when_supplied():
    r = proposed_t1(2026, employment="1000", taxable_dividends="1955", dividends_received="1500", dividend_credits={"federal_dtc": "259.20"})
    assert r["total_income"] == X("2955.00") and r["lines"]["taxable_dividends"]["cra_line"] == "12000/12010"
    assert not any("NOT included" in f for f in r["flags"]) and any("confirm" in f.lower() for f in r["flags"])
