"""Provider-independent AI gateway. Local Ollama is the default; cloud providers are OFF unless the user has
granted per-provider, per-category consent. The gateway only transports text; it has no access to data or tools."""
import json, os, urllib.request
from dataclasses import dataclass, field
from urllib.parse import urlparse

CATEGORIES = ("transactions", "documents", "investments", "tax", "property", "retirement")


class ConsentError(PermissionError):
    pass


class Provider:
    name = "base"
    is_local = True
    def chat(self, messages: list[dict]) -> str:  # pragma: no cover - interface
        raise NotImplementedError


class OllamaProvider(Provider):
    name, is_local = "ollama", True

    def __init__(self, base_url: str | None = None, model: str | None = None, timeout: int = 120):
        self.base_url = (base_url or os.getenv("FINANCE_OLLAMA_URL", "http://127.0.0.1:11434")).rstrip("/")
        host = urlparse(self.base_url).hostname
        if host not in ("127.0.0.1", "localhost", "::1"):
            raise ValueError("Ollama URL must be loopback; a remote host would send data off this computer")
        self.model, self.timeout = model or os.getenv("FINANCE_OLLAMA_MODEL", "llama3.1"), timeout

    def chat(self, messages: list[dict]) -> str:
        body = json.dumps({"model": self.model, "messages": messages, "stream": False, "format": "json"}).encode()
        req = urllib.request.Request(f"{self.base_url}/api/chat", data=body, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            return json.loads(r.read())["message"]["content"]


class _CloudBase(Provider):
    is_local = False
    env_key = ""; env_model = ""

    def _cfg(self):
        key, model = os.getenv(self.env_key), os.getenv(self.env_model)
        if not key or not model:
            raise RuntimeError(f"set {self.env_key} and {self.env_model} to use {self.name}")
        return key, model

    def _post(self, url, headers, payload):
        req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json", **headers})
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.loads(r.read())


class OpenAIProvider(_CloudBase):
    name, env_key, env_model = "openai", "OPENAI_API_KEY", "FINANCE_OPENAI_MODEL"
    def chat(self, messages):
        key, model = self._cfg()
        r = self._post("https://api.openai.com/v1/chat/completions", {"Authorization": f"Bearer {key}"},
                       {"model": model, "messages": messages, "response_format": {"type": "json_object"}})
        return r["choices"][0]["message"]["content"]


class AnthropicProvider(_CloudBase):
    name, env_key, env_model = "anthropic", "ANTHROPIC_API_KEY", "FINANCE_ANTHROPIC_MODEL"
    def chat(self, messages):
        key, model = self._cfg()
        system = "\n".join(m["content"] for m in messages if m["role"] == "system")
        r = self._post("https://api.anthropic.com/v1/messages", {"x-api-key": key, "anthropic-version": "2023-06-01"},
                       {"model": model, "max_tokens": 1500, "system": system, "messages": [m for m in messages if m["role"] != "system"]})
        return r["content"][0]["text"]


class GoogleProvider(_CloudBase):
    name = "google"
    def chat(self, messages):
        raise NotImplementedError("Google provider is not implemented yet")


PROVIDERS = {"ollama": OllamaProvider, "openai": OpenAIProvider, "anthropic": AnthropicProvider, "google": GoogleProvider}


@dataclass
class ConsentState:
    """granted: {provider: set(categories)}. Local providers never need consent. Empty by default."""
    granted: dict[str, set[str]] = field(default_factory=dict)

    def allows(self, provider: Provider, category: str) -> bool:
        return provider.is_local or category in self.granted.get(provider.name, set())

    def require(self, provider: Provider, category: str) -> None:
        if not self.allows(provider, category):
            raise ConsentError(f"no consent to send '{category}' data to {provider.name}")
