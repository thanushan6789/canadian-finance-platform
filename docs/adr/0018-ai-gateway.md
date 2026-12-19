# ADR-0018: AI gateway, consent and read-only tools (Module G)
Status: PROPOSED (owner approval needed)
- Provider-independent gateway; local Ollama (loopback-only URL) is the default and needs no consent.
- Cloud providers (OpenAI, Anthropic; Google is a stub) are disabled unless FINANCE_AI_ENABLED=1 AND the owner grants consent per provider AND per data category. Cloud payloads are redacted (SIN-like, long digit runs, email, postal code, phone).
- The assistant can only call an allowlisted set of read-only tools; the data layer runs on a connection with `PRAGMA query_only=ON`. No tool can write, file, trade or transfer.
- Document text is wrapped as untrusted data; numbers in answers must appear in tool results or the reply carries a warning. Tool loop is bounded (4 steps).
- No new dependencies: providers use the stdlib/httpx already in requirements.
- Consequence: AI explains deterministic results; it never produces tax figures itself.
