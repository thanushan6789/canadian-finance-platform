"""Generic brokerage CSV importer driven by a user-supplied column mapping.
No vendor layout is assumed: a Wealthsimple preset must be built from a real (redacted) export sample.
Output is a PREVIEW list of events; nothing is committed here. Amounts are Decimal, abs() applied to cost/proceeds."""
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

KINDS = {"buy", "sell", "reinvest", "roc", "split", "dividend", "interest", "fee"}
DEFAULT_KIND_MAP = {"BUY": "buy", "SELL": "sell", "DIV": "dividend", "DIVIDEND": "dividend", "INT": "interest", "INTEREST": "interest",
                    "FEE": "fee", "DRIP": "reinvest", "REINVEST": "reinvest"}


@dataclass
class ColumnMap:
    date: str
    symbol: str
    kind: str
    quantity: str | None = None
    amount: str | None = None
    fees: str | None = None
    kind_map: dict = field(default_factory=lambda: dict(DEFAULT_KIND_MAP))
    date_format: str = "%Y-%m-%d"


@dataclass
class ParsedEvent:
    line: int
    symbol: str
    kind: str
    day: date
    quantity: Decimal
    amount: Decimal
    fees: Decimal


def _dec(v) -> Decimal:
    if v is None or str(v).strip() == "": return Decimal(0)
    if isinstance(v, float): v = repr(v)
    t = str(v).replace("$", "").replace(",", "").strip()
    neg = t.startswith("(") and t.endswith(")")
    try: d = Decimal(t.strip("()"))
    except InvalidOperation: raise ValueError(f"bad number {v!r}")
    return -d if neg else d


def parse(records: list[dict], cm: ColumnMap) -> tuple[list[ParsedEvent], list[tuple[int, str]]]:
    ok, errs = [], []
    for i, r in enumerate(records, start=2):
        try:
            raw_kind = str(r.get(cm.kind) or "").strip().upper()
            kind = cm.kind_map.get(raw_kind)
            if kind not in KINDS: raise ValueError(f"unmapped activity type {raw_kind!r}")
            d = r.get(cm.date)
            day = d.date() if isinstance(d, datetime) else d if isinstance(d, date) else datetime.strptime(str(d).strip(), cm.date_format).date()
            sym = str(r.get(cm.symbol) or "").strip().upper()
            if not sym and kind not in ("interest", "fee"): raise ValueError("missing symbol")
            qty = abs(_dec(r.get(cm.quantity))) if cm.quantity else Decimal(0)
            amt = abs(_dec(r.get(cm.amount))) if cm.amount else Decimal(0)
            fee = abs(_dec(r.get(cm.fees))) if cm.fees else Decimal(0)
            if kind in ("buy", "sell", "reinvest") and qty <= 0: raise ValueError("quantity must be positive")
            ok.append(ParsedEvent(i, sym or "CASH", kind, day, qty, amt, fee))
        except (ValueError, TypeError) as e:
            errs.append((i, str(e)))
    return ok, errs


def income_summary(events: list, account_tax_type: dict[str, str], year: int) -> dict:
    """events: objects with account_id, kind, day, amount. Counts only dividend/interest events (cash income).
    Reinvested distributions appear as 'reinvest' purchases (ACB) and must NOT be added again as income.
    Registered accounts are reported separately because they do not produce T5/T3 slips."""
    out = {"non_registered": {"interest": Decimal(0), "dividend": Decimal(0)}, "registered_info_only": {"interest": Decimal(0), "dividend": Decimal(0)}}
    for e in events:
        if e.day.year != year or e.kind not in ("interest", "dividend"): continue
        bucket = "non_registered" if account_tax_type.get(e.account_id) == "NONREG" else "registered_info_only"
        out[bucket][e.kind] += e.amount
    return out
