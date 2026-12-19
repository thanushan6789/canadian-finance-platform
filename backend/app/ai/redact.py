"""Data minimisation before text leaves the machine (cloud providers only). Best-effort, not a guarantee."""
import re

_PATTERNS = [
    (re.compile(r"\b\d{3}[ -]?\d{3}[ -]?\d{3}\b"), "[SIN-like]"),              # 9 digits, SIN format
    (re.compile(r"\b\d{9,20}\b"), "[ACCOUNT#]"),                                 # long digit runs
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "[EMAIL]"),
    (re.compile(r"\b[A-Za-z]\d[A-Za-z][ -]?\d[A-Za-z]\d\b"), "[POSTAL]"),         # Canadian postal code
    (re.compile(r"\b(?:\+?1[ -.]?)?\(?\d{3}\)?[ -.]\d{3}[ -.]\d{4}\b"), "[PHONE]"),
]


def redact(text: str) -> str:
    for pat, rep in _PATTERNS:
        text = pat.sub(rep, text)
    return text


def redact_messages(messages: list[dict]) -> list[dict]:
    return [{**m, "content": redact(m["content"])} for m in messages]
