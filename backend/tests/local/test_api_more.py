"""Checkpoint 5 API tests. NOT EXECUTED in authoring sandbox (needs requirements.txt)."""
import base64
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


def _seed(c):
    a = c.post("/api/accounts", headers=c.h, json={"name": "Chq", "kind": "bank", "opening_balance": "100.00"}).json()["id"]
    csv = b"Date,Description,Amount\n2026-03-02,Coffee,-5.00\n2026-03-03,Pay,50.00\n"
    imp = {"account_id": a, "filename": "s.csv", "content_b64": base64.b64encode(csv).decode(),
           "mapping": {"date": "Date", "description": "Description", "amount": "Amount", "date_format": "%Y-%m-%d"}}
    assert c.post("/api/imports/commit", json=imp, headers=c.h).status_code == 201
    return a


def test_reconcile_matches_and_flags_difference(c):
    a = _seed(c)
    ok = c.post(f"/api/accounts/{a}/reconcile", headers=c.h, json={"statement_balance": "145.00", "as_of": "2026-03-31"}).json()
    assert ok["reconciled"] is True
    bad = c.post(f"/api/accounts/{a}/reconcile", headers=c.h, json={"statement_balance": "150.00", "as_of": "2026-03-31"}).json()
    assert bad["difference"] == "5.00"


def test_correction_does_not_change_source_row(c):
    _seed(c)
    t = c.get("/api/transactions").json()[0]
    assert c.post(f"/api/transactions/{t['id']}/correction", headers=c.h, json={"category": "Dining"}).status_code == 200
    assert c.get("/api/transactions").json()[0]["amount"] == t["amount"]


def test_goal_and_recurring_and_tax_helpers(c):
    assert c.post("/api/goals", headers=c.h, json={"name": "Trip", "target_amount": "1000", "target_date": "2099-01-01"}).status_code == 201
    assert c.get("/api/goals").json()[0]["name"] == "Trip"
    assert c.post("/api/recurring", headers=c.h, json={"description": "Rogers", "amount": "60", "next_due": "2020-01-01", "every_days": 30}).status_code == 201
    assert isinstance(c.get("/api/recurring/upcoming").json(), list)
    r = c.post("/api/tax/capital-gains", headers=c.h, json={"realized_gains": ["1000"], "inclusion_rate": "0.5"}).json()
    assert r["taxable_capital_gain"] == "500.00"
    assert c.post("/api/tax/capital-gains", headers=c.h, json={"realized_gains": ["1"], "inclusion_rate": "2"}).status_code == 422
    assert c.post("/api/tax/rrsp-deduction", headers=c.h, json={"contributions": "10000", "deduction_limit": "8000"}).json()["claimable"] == "8000.00"
