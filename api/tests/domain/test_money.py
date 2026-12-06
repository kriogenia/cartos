from decimal import Decimal

from cartos.domain.money import to_cents


def test_rounds_half_even_to_cents() -> None:
    assert to_cents(Decimal("5302.719998")) == Decimal("5302.72")
    assert str(to_cents(Decimal("33"))) == "33.00"
    assert to_cents(Decimal("-0.005")) == Decimal("-0.00")
    assert to_cents(Decimal("0.015")) == Decimal("0.02")
