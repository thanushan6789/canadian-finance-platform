"""Decimal helpers. Engines never use float and never import DB or AI code."""
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation

CENT = Decimal("0.01")


def D(value) -> Decimal:
    """Convert str/int/Decimal to Decimal; floats are rejected on purpose."""
    if isinstance(value, float):
        raise TypeError("float is not allowed for monetary values; pass str or Decimal")
    try:
        return value if isinstance(value, Decimal) else Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError(f"not a decimal: {value!r}") from exc


def q2(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)
