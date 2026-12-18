"""Ledger integrity: duplicate detection, transfer pairing, cash-flow and net worth.

Source rows are immutable; user corrections live in a separate overlay (never mutate Txn).
Convention: amount > 0 money in, amount < 0 money out, per account.
"""
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from app.engines.money import q2


@dataclass(frozen=True)
class Txn:
    id: str
    account_id: str
    day: date
    amount: Decimal
    description: str = ""
    external_id: str | None = None
    category: str | None = None


def find_duplicates(existing: list[Txn], incoming: list[Txn]) -> dict[str, str]:
    """Map incoming id -> existing id. Match on external_id, else (account, day, amount, description).
    Identical rows inside one import are legitimate (two coffees); only matches against
    existing data are flagged, and consumed one-for-one."""
    pool: dict[tuple, list[str]] = {}
    for t in existing:
        key = ("x", t.account_id, t.external_id) if t.external_id else ("k", t.account_id, t.day, t.amount, t.description.strip().lower())
        pool.setdefault(key, []).append(t.id)
    dups = {}
    for t in incoming:
        key = ("x", t.account_id, t.external_id) if t.external_id else ("k", t.account_id, t.day, t.amount, t.description.strip().lower())
        if pool.get(key):
            dups[t.id] = pool[key].pop(0)
    return dups


def pair_transfers(txns: list[Txn], window_days: int = 3) -> list[tuple[str, str]]:
    """Pair an outflow in one account with an equal inflow in a different account within the window.
    Returns (out_id, in_id). Paired rows are transfers: excluded from income and expense."""
    outs = [t for t in txns if t.amount < 0]
    ins = [t for t in txns if t.amount > 0]
    used, pairs = set(), []
    for o in sorted(outs, key=lambda t: t.day):
        for i in sorted(ins, key=lambda t: t.day):
            if i.id in used or i.account_id == o.account_id or i.amount != -o.amount:
                continue
            if abs((i.day - o.day).days) <= window_days:
                used.add(i.id)
                pairs.append((o.id, i.id))
                break
    return pairs


def cash_flow(txns: list[Txn], transfer_ids: set[str], credit_card_accounts: set[str],
              card_payment_ids: set[str] | None = None) -> dict[str, Decimal]:
    """Income/expense excluding transfers. A card payment (outflow from bank, inflow to card)
    is a transfer, so spending is counted once, at purchase time on the card."""
    skip = set(transfer_ids) | (card_payment_ids or set())
    income = expense = Decimal(0)
    for t in txns:
        if t.id in skip:
            continue
        if t.amount > 0:
            income += t.amount
        else:
            expense += -t.amount
    return {"income": q2(income), "expense": q2(expense), "net": q2(income - expense)}


def net_worth(balances: dict[str, Decimal], liability_accounts: set[str]) -> dict[str, Decimal]:
    """Liabilities are stored as negative balances (money owed)."""
    assets = sum((b for a, b in balances.items() if a not in liability_accounts), Decimal(0))
    liabilities = sum((-b if b < 0 else b for a, b in balances.items() if a in liability_accounts), Decimal(0))
    return {"assets": q2(assets), "liabilities": q2(liabilities), "net_worth": q2(assets - liabilities)}
