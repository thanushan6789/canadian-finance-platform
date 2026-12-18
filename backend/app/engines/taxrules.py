"""Versioned tax rule registry. Ships with NO numeric thresholds by design:
rule values must be entered from official CRA / Ontario sources with a verification date.
Missing year/jurisdiction raises instead of silently reusing another year.
"""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from app.engines.money import D, q2


class MissingTaxRule(LookupError):
    pass


@dataclass(frozen=True)
class Bracket:
    up_to: Decimal | None   # None = no upper limit
    rate: Decimal


@dataclass(frozen=True)
class TaxRule:
    tax_year: int
    jurisdiction: str          # "CA-FED" | "CA-ON"
    rule_id: str
    version: str
    formula: str
    effective_date: date
    source_url: str
    verified_on: date
    brackets: tuple[Bracket, ...] = ()
    params: tuple[tuple[str, str], ...] = ()   # (name, Decimal-as-string) verified constants
    notes: str = ""

    def param(self, name: str) -> Decimal:
        return Decimal(dict(self.params)[name])


class Registry:
    def __init__(self):
        self._rules: dict[tuple[int, str, str], TaxRule] = {}

    def add(self, rule: TaxRule):
        if not rule.source_url.startswith("https://") or not rule.verified_on:
            raise ValueError("rule needs an official https source URL and verification date")
        self._rules[(rule.tax_year, rule.jurisdiction, rule.rule_id)] = rule

    def get(self, year: int, jurisdiction: str, rule_id: str) -> TaxRule:
        try:
            return self._rules[(year, jurisdiction, rule_id)]
        except KeyError:
            raise MissingTaxRule(f"no verified rule {rule_id} for {jurisdiction} {year}") from None


def tax_on_raw(taxable_income, rule: TaxRule) -> Decimal:
    """Basic progressive tax from bracket table, before credits. Returns the calculation inputs
    implicitly via the rule object so reports can display formula and source."""
    income = D(taxable_income)
    if income <= 0:
        return Decimal(0)
    tax, lower = Decimal(0), Decimal(0)
    for b in rule.brackets:
        upper = b.up_to if b.up_to is not None else income
        if income > lower:
            tax += (min(income, upper) - lower) * b.rate
        lower = upper
        if income <= upper:
            break
    return tax


def tax_on(taxable_income, rule: TaxRule) -> Decimal:
    """Rounded to cents. Estimators use tax_on_raw and round only final components."""
    return q2(tax_on_raw(taxable_income, rule))
