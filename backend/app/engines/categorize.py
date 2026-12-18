"""Rule-based categorization and budgets. User corrections always win over rules; source rows untouched."""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from app.engines.ledger import Txn
from app.engines.money import q2, D


@dataclass(frozen=True)
class Rule:
    keyword: str          # case-insensitive substring
    category: str


def categorize(txn: Txn, rules: list[Rule], corrections: dict[str, str] | None = None) -> str:
    if corrections and txn.id in corrections:
        return corrections[txn.id]
    d = txn.description.lower()
    for r in rules:                      # first match wins; order is the user's priority
        if r.keyword.lower() in d:
            return r.category
    return "Uncategorized"


def spend_by_category(txns: list[Txn], rules: list[Rule], transfer_ids: set[str],
                      corrections: dict[str, str] | None = None) -> dict[str, Decimal]:
    out: dict[str, Decimal] = {}
    for t in txns:
        if t.id in transfer_ids or t.amount >= 0:
            continue
        c = categorize(t, rules, corrections)
        out[c] = out.get(c, Decimal(0)) + (-t.amount)
    return {k: q2(v) for k, v in out.items()}


def budget_status(budgets: dict[str, Decimal], actual: dict[str, Decimal]) -> dict[str, dict]:
    res = {}
    for cat in sorted(set(budgets) | set(actual)):
        b, a = D(budgets.get(cat, 0)), D(actual.get(cat, 0))
        res[cat] = {"budget": q2(b), "actual": q2(a), "remaining": q2(b - a), "over": a > b}
    return res


def detect_recurring(txns: list[Txn], min_occurrences: int = 3, tolerance: Decimal = Decimal("0.05")) -> list[dict]:
    """Candidates only (for user confirmation): same normalized description, similar amount, ~monthly spacing."""
    groups: dict[str, list[Txn]] = {}
    for t in txns:
        if t.amount < 0:
            groups.setdefault(t.description.strip().lower(), []).append(t)
    found = []
    for desc, ts in groups.items():
        ts.sort(key=lambda t: t.day)
        if len(ts) < min_occurrences:
            continue
        amts = [-t.amount for t in ts]
        if (max(amts) - min(amts)) > max(amts) * tolerance:
            continue
        gaps = [(b.day - a.day).days for a, b in zip(ts, ts[1:])]
        if all(26 <= g <= 35 for g in gaps):
            found.append({"description": desc, "typical_amount": q2(sum(amts) / len(amts)), "occurrences": len(ts),
                          "next_expected": date.fromordinal(ts[-1].day.toordinal() + 30)})
    return found
