"""Money helpers. Amounts are exact ``Decimal`` values; rounding happens only for display."""

from decimal import ROUND_HALF_EVEN, Decimal

CENT = Decimal("0.01")
RATE = Decimal("0.000001")


def to_cents(amount: Decimal) -> Decimal:
    """Round a balance to cents (all data is EUR). Round balances, never individual rows:
    Bluecoins stores sub-cent amounts and micro-unit noise (e.g. ``5619999`` for 5.62) that
    cancel out when summed."""
    return amount.quantize(CENT, rounding=ROUND_HALF_EVEN)


def to_rate(ratio: Decimal) -> Decimal:
    """Round a ratio (return, drag) to 6 decimals for reporting."""
    return ratio.quantize(RATE, rounding=ROUND_HALF_EVEN)
