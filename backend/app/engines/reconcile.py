"""Slip reconciliation: compare slips with independently computed figures. Slips are never auto-trusted."""
from dataclasses import dataclass
from decimal import Decimal
from app.engines.money import D, q2

TOL = Decimal("0.01")


@dataclass(frozen=True)
class T5008Line:
    security: str
    proceeds: Decimal
    book_value: Decimal | None   # may be absent or wrong; informational only


def reconcile_t5008(slip: list[T5008Line], computed: dict[str, dict]) -> list[dict]:
    """computed: security -> {"proceeds": Decimal, "acb": Decimal} from our own ACB engine."""
    out, seen = [], set()
    for s in slip:
        seen.add(s.security)
        c = computed.get(s.security)
        if c is None:
            out.append({"security": s.security, "status": "slip_only", "flags": ["slip line with no matching recorded disposition"]})
            continue
        flags = []
        dp = q2(D(s.proceeds) - D(c["proceeds"]))
        if abs(dp) > TOL: flags.append(f"proceeds differ by {dp}")
        db = None
        if s.book_value is None:
            flags.append("slip book value missing; using computed ACB")
        else:
            db = q2(D(s.book_value) - D(c["acb"]))
            if abs(db) > TOL: flags.append(f"slip book value differs from computed ACB by {db}; computed ACB retained, review")
        out.append({"security": s.security, "status": "ok" if not flags else "review", "proceeds_diff": dp, "book_value_diff": db, "flags": flags})
    for sec in computed:
        if sec not in seen:
            out.append({"security": sec, "status": "recorded_only", "flags": ["recorded disposition not on any slip (registered account or missing slip?)"]})
    return out


def reconcile_income(slip_totals: dict[str, Decimal], recorded_totals: dict[str, Decimal]) -> dict[str, dict]:
    """Per income type (e.g. interest, eligible_dividends, capital_gains_distributions)."""
    res = {}
    for k in sorted(set(slip_totals) | set(recorded_totals)):
        s, r = D(slip_totals.get(k, 0)), D(recorded_totals.get(k, 0))
        d = q2(s - r)
        res[k] = {"slip": q2(s), "recorded": q2(r), "difference": d, "status": "ok" if abs(d) <= TOL else "review"}
    return res
