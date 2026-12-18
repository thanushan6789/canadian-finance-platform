"""API tests for the Phase 1 local app. Require: pip install -r requirements.txt.
STATUS in this repo's history: written but NOT EXECUTED until run on a machine with dependencies."""
import base64
import pytest
from fastapi.testclient import TestClient
from app.local.main import create_app

CSV = b"Date,Description,Amount,ID\n2024-05-01,Pay,3000.00,A1\n2024-05-02,Coffee,-5.00,A2\n"
MAP = {"date": "Date", "description": "Description", "amount": "Amount", "external_id": "ID", "date_format": "%Y-%m-%d"}
PW = "synthetic-test-password-1"


@pytest.fixture
def client(tmp_path):
    app = create_app(f"sqlite:///{(tmp_path / 't.db').as_posix()}")
    return TestClient(app)


def login(c):
    assert c.post("/api/auth/setup", json={"username": "me", "password": PW}).status_code == 201
    r = c.post("/api/auth/login", json={"username": "me", "password": PW})
    assert r.status_code == 200
    return {"X-CSRF-Token": r.json()["csrf_token"]}


def test_requires_auth(client):
    assert client.get("/api/accounts").status_code == 401


def test_short_password_rejected_and_setup_once(client):
    assert client.post("/api/auth/setup", json={"username": "me", "password": "short"}).status_code == 422
    login(client)
    assert client.post("/api/auth/setup", json={"username": "x", "password": PW}).status_code == 409


def test_csrf_required_on_post(client):
    login(client)
    assert client.post("/api/accounts", json={"name": "A", "kind": "bank"}).status_code == 403


def test_lockout_after_failures(client):
    login(client)
    for _ in range(5):
        client.post("/api/auth/login", json={"username": "me", "password": "wrong-password-xx"})
    assert client.post("/api/auth/login", json={"username": "me", "password": PW}).status_code == 429


def test_import_preview_commit_networth(client):
    h = login(client)
    acct = client.post("/api/accounts", json={"name": "Chequing", "kind": "bank", "opening_balance": "100.00"}, headers=h).json()
    body = {"account_id": acct["id"], "filename": "s.csv", "content_b64": base64.b64encode(CSV).decode(), "mapping": MAP}
    prev = client.post("/api/imports/preview", json=body, headers=h).json()
    assert prev["summary"]["importable"] == 2
    assert client.get("/api/transactions").json() == []        # preview commits nothing
    assert client.post("/api/imports/commit", json=body, headers=h).status_code == 201
    assert client.post("/api/imports/commit", json=body, headers=h).status_code == 409   # same file twice
    assert client.get("/api/networth").json()["net_worth"] == "3095.00"
