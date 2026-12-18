"""Checkpoint 7 API tests. NOT EXECUTED in authoring sandbox (needs requirements.txt)."""
import base64, io, json, zipfile
import pytest
from fastapi.testclient import TestClient
from app.local.main import create_app

PW = "synthetic-test-password-1"


@pytest.fixture
def c(tmp_path, monkeypatch):
    monkeypatch.setenv("FINANCE_DATA_DIR", str(tmp_path))
    cl = TestClient(create_app(f"sqlite:///{(tmp_path / 't.db').as_posix()}"))
    cl.post("/api/auth/setup", json={"username": "me", "password": PW})
    cl.h = {"X-CSRF-Token": cl.post("/api/auth/login", json={"username": "me", "password": PW}).json()["csrf_token"]}
    return cl


CSV = (b"Date,Sym,Type,Qty,Amt,Fee\n2026-01-05,XYZ,BUY,10,1000.00,0\n2026-06-01,XYZ,SELL,5,700.00,0\n"
       b"2026-03-01,,INT,,12.50,\n2026-04-01,XYZ,DIV,,8.00,\n")
MAP = {"date": "Date", "symbol": "Sym", "kind": "Type", "quantity": "Qty", "amount": "Amt", "fees": "Fee"}


def _seed(c):
    a = c.post("/api/investment-accounts", headers=c.h, json=dict(name="Cash", tax_type="NONREG")).json()["id"]
    body = {"account_id": a, "filename": "x.csv", "content_b64": base64.b64encode(CSV).decode(), "mapping": MAP}
    return a, body


def test_brokerage_preview_commit_idempotent(c):
    a, body = _seed(c)
    p = c.post("/api/brokerage/preview", json=body, headers=c.h).json()
    assert p["importable"] == 4 and p["errors"] == []
    assert c.post("/api/brokerage/commit", json=body, headers=c.h).json()["added"] == 4
    assert c.post("/api/brokerage/commit", json=body, headers=c.h).json() == {"added": 0, "skipped_existing": 4, "errors": 0}
    inc = c.get("/api/investments/income-summary", params={"year": 2026}).json()
    assert inc["non_registered"]["interest"] == "12.50" and inc["non_registered"]["dividend"] == "8.00"


def test_slip_reconciliation_flags_book_value(c):
    a, body = _seed(c); c.post("/api/brokerage/commit", json=body, headers=c.h)
    r = c.post("/api/tax/reconcile-slips", headers=c.h, json={"year": 2026, "t5008": [{"security": "xyz", "proceeds": "700.00", "book_value": "600.00"}],
                                                              "income_totals": {"interest": "12.50", "dividend": "8.00"}}).json()
    assert r["t5008"][0]["status"] == "review" and r["t5008"][0]["book_value_diff"] == "100.00"   # computed ACB 500.00
    assert r["income"]["interest"]["status"] == "ok"


def test_proposed_t1_and_evidence_package(c):
    a, body = _seed(c); c.post("/api/brokerage/commit", json=body, headers=c.h)
    req = {"year": 2026, "inclusion_rate": "0.5", "employment": "60000", "rrsp_contributions": "5000", "rrsp_deduction_limit": "8000"}
    t = c.post("/api/tax/proposed-t1", json=req, headers=c.h).json()
    assert t["capital_gains"]["net_capital_gain"] == "200.00"
    assert t["t1"]["taxable_income"] == "55112.50"   # 60000 + 12.50 interest + 100.00 taxable gain - 5000 RRSP
    e = c.post("/api/tax/evidence-package", json=req, headers=c.h).json()
    z = zipfile.ZipFile(io.BytesIO(base64.b64decode(e["zip_b64"])))
    assert "manifest.json" in z.namelist() and json.loads(z.read("manifest.json"))["manifest_sha256"] == e["manifest_sha256"]
    assert c.post("/api/tax/proposed-t1", json=req | {"inclusion_rate": "2"}, headers=c.h).status_code == 422


def test_backup_audit_settings_ratelimit(c):
    b = c.post("/api/backup", json={"passphrase": "synthetic-backup-pass"}, headers=c.h)
    assert b.status_code == 201 and b.json()["file"].endswith(".enc")
    assert any(r["action"] == "backup.create" for r in c.get("/api/audit").json())
    assert c.get("/api/settings").json()["supported_currencies"] == ["CAD"]
    codes = [c.post("/api/auth/login", json={"username": "x", "password": "y"}).status_code for _ in range(25)]
    assert 429 in codes


def test_blank_inclusion_rate_uses_verified_rule_and_new_tax_endpoints(c):
    a, body = _seed(c); c.post("/api/brokerage/commit", json=body, headers=c.h)
    t = c.post("/api/tax/proposed-t1", json={"year": 2026, "employment": "60000", "rrsp_contributions": "5000", "rrsp_deduction_limit": "8000"}, headers=c.h).json()
    assert t["t1"]["taxable_income"] == "55112.50" and any("verified rule" in f for f in t["t1"]["flags"])
    assert c.post("/api/tax/proposed-t1", json={"year": 2030}, headers=c.h).status_code == 422
    p = c.get("/api/tax/payroll", params={"year": 2026, "employment_income": "100000"}).json()
    assert p["cpp_base"] == "3519.45" and p["ei"] == "1123.07"
    assert c.get("/api/tax/limits", params={"year": 2026}).json()["rrsp_dollar_limit"] == "33810"
    e = c.get("/api/tax/estimate", params={"year": 2026, "taxable_income": "20000"}).json()
    assert e["total"] == "604.83" and e["ontario_tax_reduction"] == "245.94"


def test_dividends_endpoint_and_dashboard_sections(c):
    d = c.get("/api/tax/dividends", params={"eligible": "1000", "other": "500"}).json()
    assert d["taxable_total"] == "1955.00" and d["federal_dtc"] == "259.20" and d["flags"]
    dash = c.get("/api/dashboard").json()
    assert {"property_equity", "upcoming_bills", "investments_note"} <= set(dash)


def test_t1_with_dividends_entered(c):
    r = c.post("/api/tax/proposed-t1", headers=c.h, json={"year": 2026, "employment": "1000", "dividends_eligible": "1000", "dividends_other": "500"}).json()
    assert r["t1"]["total_income"] == "2955.00" and r["t1"]["dividend_credits"]["federal_dtc"] == "259.20"
