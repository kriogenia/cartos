from datetime import date
from decimal import Decimal

from cartos.domain.rates import annualise, max_drawdown, volatility, xirr


def test_xirr_of_a_simple_ten_percent_year() -> None:
    flows = [(date(2025, 1, 1), Decimal(-1000)), (date(2026, 1, 1), Decimal(1100))]
    assert xirr(flows) == Decimal("0.1")


def test_xirr_with_a_loss() -> None:
    flows = [(date(2025, 1, 1), Decimal(-1000)), (date(2026, 1, 1), Decimal(900))]
    assert xirr(flows) == Decimal("-0.1")


def test_xirr_needs_both_signs() -> None:
    assert xirr([(date(2025, 1, 1), Decimal(-1)), (date(2026, 1, 1), Decimal(-1))]) is None


def test_xirr_needs_a_year_of_history() -> None:
    short = [(date(2026, 1, 1), Decimal(-1000)), (date(2026, 11, 1), Decimal(1100))]
    assert xirr(short) is None  # annualising 10 months would mislead
    just_enough = [(date(2025, 1, 1), Decimal(-1000)), (date(2026, 1, 1), Decimal(1100))]
    assert xirr(just_enough) is not None


def test_xirr_with_several_contributions() -> None:
    flows = [
        (date(2025, 1, 1), Decimal(-1000)),
        (date(2025, 7, 2), Decimal(-1000)),
        (date(2026, 1, 1), Decimal(2200)),
    ]
    rate = xirr(flows)
    assert rate is not None and Decimal("0.1") < rate < Decimal("0.3")


def test_annualise_compounds_and_needs_a_year() -> None:
    assert annualise(Decimal("0.21"), 2.0) == Decimal("0.1")  # 1.1 ** 2 = 1.21
    assert annualise(Decimal("0.1"), 1.0) == Decimal("0.1")
    assert annualise(Decimal("0.05"), 0.5) is None
    assert annualise(Decimal("-1"), 2.0) is None


def test_volatility_needs_six_months_and_scales_by_sqrt_12() -> None:
    assert volatility([Decimal("0.01")] * 5) is None
    flat = volatility([Decimal("0.01")] * 6)
    assert flat == Decimal(0)
    # stdev of +1% / -1% alternating (n=6) is sqrt(6/5) * 1%; annualised by sqrt(12).
    swings = volatility([Decimal("0.01"), Decimal("-0.01")] * 3)
    assert swings is not None
    assert abs(swings - Decimal(repr(round((0.012**0.5 * 0.1 * 12**0.5), 6)))) < Decimal("0.000002")


def test_max_drawdown_is_peak_to_trough() -> None:
    # index: 1.10, 0.99 (from 1.10: -10%), 1.089 -> worst is -10%
    assert max_drawdown([Decimal("0.10"), Decimal("-0.10"), Decimal("0.10")]) == Decimal("-0.1")
    assert max_drawdown([Decimal("0.01"), Decimal("0.02")]) == Decimal(0)
    assert max_drawdown([]) is None
