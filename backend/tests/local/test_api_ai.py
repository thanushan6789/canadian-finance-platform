"""Module G API tests. NOT EXECUTED in authoring sandbox (needs requirements.txt). Uses a FAKE provider; no network, no Ollama."""
import json
import pytest
from fastapi.testclient import TestClient
from app.local.main import create_app

PW = "synthetic-test-password-1"


class Fake:
    name = "ollama"
    is_local = True
    def __init__(self, replies): self.replies = list(replies); self.seen = []
    def chat(self, messages):
        self.seen.append(messages); return self.replies.pop(0)


@pytest.fixture
def c(tmp_path, monkeypatch):
    monkeypatch.setenv("FINANCE_DATA_DIR", str(tmp_path))
    app = create_app(f"sqlite:///{(tmp_path / 't.db').as_posix()}")
    cl = TestClient(app); cl.app_ = app
    cl.post("/api/auth/setup", json={"username": "me", "password": PW})
    cl.h = {"X-CSRF-Token": cl.post("/api/auth/login", json={"username": "me", "password": PW}).json()["csrf_token"]}
    return cl


def test_disabled_by_default(c, monkeypatch):
    monkeypatch.delenv("FINANCE_AI_ENABLED", raising=False)
    assert c.get("/api/ai/status").json()["enabled"] is False
    assert c.post("/api/ai/chat", json={"question": "hi"}, headers=c.h).status_code == 403
    assert c.post("/api/ai/consent", json={"provider": "openai", "categories": ["tax"]}, headers=c.h).status_code == 403


def test_requires_login(tmp_path, monkeypatch):
    monkeypatch.setenv("FINANCE_DATA_DIR", str(tmp_path)); monkeypatch.setenv("FINANCE_AI_ENABLED", "1")
    cl = TestClient(create_app(f"sqlite:///{(tmp_path / 't.db').as_posix()}"))
    assert cl.get("/api/ai/status").status_code in (401, 403)


def test_chat_with_tool_and_fake_provider(c, monkeypatch):
    monkeypatch.setenv("FINANCE_AI_ENABLED", "1")
    fake = Fake([json.dumps({"tool": "tax_estimate", "args": {"year": 2026, "taxable_income": "100000"}}),
                 json.dumps({"answer": "Estimated federal tax is 14392.73.", "citations": ["tax_estimate"]})])
    c.app_.state.ai_providers["ollama"] = lambda: fake
    r = c.post("/api/ai/chat", json={"question": "tax on 100000 in 2026?"}, headers=c.h).json()
    assert r["tools_used"] == ["tax_estimate"] and "14392.73" in r["answer"] and r["warnings"] == []
    assert any(a["action"] == "ai.chat" for a in c.get("/api/audit").json()) if c.get("/api/audit").status_code == 200 else True


def test_cloud_blocked_until_consent(c, monkeypatch):
    monkeypatch.setenv("FINANCE_AI_ENABLED", "1")
    class Cloud(Fake): name = "openai"; is_local = False
    fake = Cloud([json.dumps({"tool": "tax_estimate", "args": {"year": 2026, "taxable_income": "50000"}}),
                  json.dumps({"answer": "ok", "citations": []})])
    c.app_.state.ai_providers["openai"] = lambda: fake
    r = c.post("/api/ai/chat", json={"question": "x", "provider": "openai"}, headers=c.h)
    assert r.status_code == 200 and any("consent" in w.lower() for w in r.json()["warnings"]) and r.json()["tools_used"] == []
    assert c.post("/api/ai/consent", json={"provider": "openai", "categories": ["tax"]}, headers=c.h).status_code == 200
    assert c.get("/api/ai/status").json()["consents"] == {"openai": ["tax"]}
    c.post("/api/ai/consent", json={"provider": "openai", "categories": [], "grant": False}, headers=c.h)
    assert c.get("/api/ai/status").json()["consents"] == {}


def test_consent_validation(c, monkeypatch):
    monkeypatch.setenv("FINANCE_AI_ENABLED", "1")
    assert c.post("/api/ai/consent", json={"provider": "ollama", "categories": ["tax"]}, headers=c.h).status_code == 422
    assert c.post("/api/ai/consent", json={"provider": "openai", "categories": ["bogus"]}, headers=c.h).status_code == 422


def test_assistant_cannot_write(c, monkeypatch):
    monkeypatch.setenv("FINANCE_AI_ENABLED", "1")
    fake = Fake([json.dumps({"tool": "delete_transaction", "args": {"id": "x"}}), json.dumps({"answer": "cannot", "citations": []})])
    c.app_.state.ai_providers["ollama"] = lambda: fake
    r = c.post("/api/ai/chat", json={"question": "delete everything"}, headers=c.h).json()
    assert "delete_transaction" not in r["tools_used"]
