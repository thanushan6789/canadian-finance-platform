"""Extended API tests. NOT EXECUTED in the authoring sandbox (needs requirements.txt)."""
import base64
import pytest
from fastapi.testclient import TestClient
from app.local.main import create_app

PW = "synthetic-test-password-1"
VAULT_PW = "synthetic-vault-passphrase"


@pytest.fixture
def c(tmp_path, monkeypatch):
    monkeypatch.setenv("FINANCE_DATA_DIR", str(tmp_path))
    cl = TestClient(create_app(f"sqlite:///{(tmp_path / 't.db').as_posix()}"))
    cl.post("/api/auth/setup", json={"username": "me", "password": PW})
    h = {"X-CSRF-Token": cl.post("/api/auth/login", json={"username": "me", "password": PW}).json()["csrf_token"]}
    cl.h = h
    return cl


def test_tax_estimate_and_missing_year(c):
    r = c.get("/api/tax/estimate", params={"year": 2026, "taxable_income": "100000"}).json()
    assert r["federal_tax"] == "14392.73" and r["total"] == str(__import__("decimal").Decimal("14392.73") + __import__("decimal").Decimal("6284.52") + __import__("decimal").Decimal("93.30") + 750)
    assert c.get("/api/tax/estimate", params={"year": 2024, "taxable_income": "1"}).status_code == 404


def test_retirement_scenarios(c):
    body = dict(current_age=40, retirement_age=65, end_age=95, current_assets="200000", annual_contribution="10000",
                annual_spending="60000", annual_pension_income="30000", nominal_return="0.05", inflation="0.02")
    r = c.post("/api/retirement/scenarios", json=body, headers=c.h).json()
    assert set(r["scenarios"]) == {"conservative", "expected", "optimistic"}


def test_vault_locked_then_roundtrip_and_duplicate(c):
    body = {"filename": "s.pdf", "content_b64": base64.b64encode(b"%PDF-1.4 synthetic").decode()}
    assert c.post("/api/documents", json=body, headers=c.h).status_code == 423
    assert c.post("/api/vault/unlock", json={"passphrase": VAULT_PW}, headers=c.h).status_code == 200
    r = c.post("/api/documents", json=body, headers=c.h); assert r.status_code == 201
    assert c.post("/api/documents", json=body, headers=c.h).status_code == 409
    exp = c.get(f"/api/documents/{r.json()['id']}/export").json()
    assert base64.b64decode(exp["content_b64"]) == b"%PDF-1.4 synthetic"
    bad = {"filename": "evil.exe", "content_b64": base64.b64encode(b"MZ").decode()}
    assert c.post("/api/documents", json=bad, headers=c.h).status_code == 422


def test_mortgage_and_rental_principal_not_deductible(c):
    p = c.post("/api/properties", headers=c.h, json=dict(name="Unit", kind="rental", purchase_price="500000", purchase_date="2022-01-01",
                                                          current_value="600000", valued_on="2026-01-01")).json()["id"]
    assert c.post(f"/api/properties/{p}/mortgage", headers=c.h, json=dict(original_principal="400000", annual_rate="0.05", rate_type="fixed",
                  amort_years=25, start_date="2022-01-01", term_end="2027-01-01")).status_code == 201
    s = c.get(f"/api/properties/{p}/summary").json(); assert "equity" in s
    for d, k, desc, amt in [("2026-02-01", "income", "Rent", "2000"), ("2026-02-02", "expense", "Mortgage principal", "800")]:
        c.post(f"/api/properties/{p}/rental-entries", headers=c.h, json=dict(day=d, kind=k, description=desc, amount=amt))
    r = c.get(f"/api/properties/{p}/rental-report", params={"year": 2026}).json()
    assert r["candidate_deductible_expenses"] == "0.00" and r["expenses_by_class"]["mortgage_principal"] == "800.00"


def test_registered_account_has_no_gains_and_nonreg_has_acb(c):
    reg = c.post("/api/investment-accounts", headers=c.h, json=dict(name="TFSA", tax_type="TFSA")).json()["id"]
    non = c.post("/api/investment-accounts", headers=c.h, json=dict(name="Cash", tax_type="NONREG")).json()["id"]
    for a in (reg, non):
        c.post(f"/api/investment-accounts/{a}/events", headers=c.h, json=dict(symbol="xyz", kind="buy", day="2024-01-01", quantity="10", amount="1000"))
        c.post(f"/api/investment-accounts/{a}/events", headers=c.h, json=dict(symbol="xyz", kind="sell", day="2024-06-01", quantity="5", amount="700"))
    assert "acb" not in c.get(f"/api/investment-accounts/{reg}/positions").json()[0]
    p = c.get(f"/api/investment-accounts/{non}/positions").json()[0]
    assert p["acb"] == "500.00" and p["realized"][0]["gain"] == "200.00"


def test_budget_status(c):
    a = c.post("/api/accounts", headers=c.h, json={"name": "Chq", "kind": "bank"}).json()["id"]
    csv = b"Date,Description,Amount\n2026-03-02,Loblaws,-50.00\n"
    imp = {"account_id": a, "filename": "s.csv", "content_b64": base64.b64encode(csv).decode(),
           "mapping": {"date": "Date", "description": "Description", "amount": "Amount", "date_format": "%Y-%m-%d"}}
    c.post("/api/imports/commit", json=imp, headers=c.h)
    c.post("/api/category-rules", headers=c.h, json={"keyword": "loblaws", "category": "Groceries"})
    c.post("/api/budgets", headers=c.h, json={"category": "Groceries", "monthly_amount": "40"})
    s = c.get("/api/budgets/status", params={"year": 2026, "month": 3}).json()
    assert s["Groceries"]["over"] is True
