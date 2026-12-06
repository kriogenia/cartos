"""Projection math against hand-computed numbers."""

from datetime import date
from decimal import Decimal

import pytest

from cartos.domain.projections import (
    after_tax_value,
    bootstrap,
    deflate,
    monthly_rate,
    months_to_target,
    project,
    required_contribution,
    scenarios,
    yearly_rows,
)

D = Decimal
START = date(2026, 12, 3)


def close(actual: Decimal | None, expected: Decimal, tol: str = "1e-9") -> None:
    assert actual is not None and abs(actual - expected) < Decimal(tol)


def test_monthly_rate_compounds_to_the_annual_return() -> None:
    r = monthly_rate(D("0.12"))
    close((1 + r) ** 12 - 1, D("0.12"), "1e-20")
    # Not the linear 1%: compounding needs a smaller monthly rate.
    assert r < D("0.01")
    assert monthly_rate(D(0)) == D(0)


def test_monthly_rate_rejects_a_total_loss() -> None:
    with pytest.raises(ValueError, match="above -100%"):
        monthly_rate(D(-1))


def test_projection_with_no_return_just_adds_contributions() -> None:
    pts = project(
        start=START,
        start_value=D(1000),
        start_invested=D(900),
        annual_return=D(0),
        contributions=[D(100)] * 3,
    )
    assert [p.value for p in pts] == [D(1000), D(1100), D(1200), D(1300)]
    assert [p.invested for p in pts] == [D(900), D(1000), D(1100), D(1200)]
    assert pts[-1].gain == D(100)
    assert [p.date for p in pts] == [START, date(2027, 1, 31), date(2027, 2, 28), date(2027, 3, 31)]
    assert [p.months for p in pts] == [0, 1, 2, 3]


def test_a_deposit_earns_the_month_it_is_made() -> None:
    r = monthly_rate(D("0.12"))
    pts = project(
        start=START,
        start_value=D(1000),
        start_invested=D(1000),
        annual_return=D("0.12"),
        contributions=[D(100), D(100)],
    )
    first = (D(1000) + 100) * (1 + r)
    close(pts[1].value, first)
    close(pts[2].value, (first + 100) * (1 + r))


def test_twelve_months_without_contributions_grow_by_exactly_the_annual_return() -> None:
    pts = project(
        start=START,
        start_value=D(1000),
        start_invested=D(1000),
        annual_return=D("0.05"),
        contributions=[D(0)] * 12,
    )
    close(pts[-1].value, D(1050), "1e-20")


def test_scenarios_spread_around_the_base() -> None:
    s = scenarios(
        start=START,
        start_value=D(1000),
        start_invested=D(1000),
        base_return=D("0.04"),
        spread=D("0.02"),
        contributions=[D(0)] * 12,
    )
    assert [x.name for x in s] == ["pessimistic", "base", "optimistic"]
    assert [x.annual_return for x in s] == [D("0.02"), D("0.04"), D("0.06")]
    assert s[0].points[-1].value < s[1].points[-1].value < s[2].points[-1].value
    close(s[1].points[-1].value, D(1040), "1e-20")


def test_scenario_returns_never_reach_a_total_loss() -> None:
    s = scenarios(
        start=START,
        start_value=D(1),
        start_invested=D(1),
        base_return=D("-0.5"),
        spread=D("2"),
        contributions=[D(0)],
    )
    assert s[0].annual_return == D("-0.99")


def test_deflate_to_todays_money() -> None:
    close(deflate(D("1102.5"), 24, D("0.05")), D(1000), "1e-20")
    assert deflate(D(500), 12, D(0)) == D(500)
    assert deflate(D(500), 0, D("0.05")) == D(500)


def test_after_tax_only_taxes_the_gain() -> None:
    assert after_tax_value(D(1500), D(1000), D("0.20")) == D(1400)
    assert after_tax_value(D(900), D(1000), D("0.20")) == D(900)  # a loss is not taxed
    assert after_tax_value(D(1500), D(1000), D(0)) == D(1500)


def test_months_to_target() -> None:
    pts = project(
        start=START,
        start_value=D(0),
        start_invested=D(0),
        annual_return=D(0),
        contributions=[D(100)] * 10,
    )
    assert months_to_target(pts, D(350)) == 4
    assert months_to_target(pts, D(0)) == 0
    assert months_to_target(pts, D(5000)) is None


def test_required_contribution_reaches_the_target() -> None:
    needed = required_contribution(
        start_value=D(1000), target=D(10000), annual_return=D("0.06"), months=60
    )
    assert needed is not None
    pts = project(
        start=START,
        start_value=D(1000),
        start_invested=D(1000),
        annual_return=D("0.06"),
        contributions=[needed] * 60,
    )
    close(pts[-1].value, D(10000), "1e-18")


def test_required_contribution_edge_cases() -> None:
    zero_rate = required_contribution(
        start_value=D(1000), target=D(2200), annual_return=D(0), months=12
    )
    assert zero_rate == D(100)
    assert required_contribution(
        start_value=D(5000), target=D(1000), annual_return=D("0.03"), months=12
    ) == D(0)
    assert (
        required_contribution(start_value=D(0), target=D(1), annual_return=D(0), months=0) is None
    )


def test_yearly_rows_roll_months_into_calendar_years() -> None:
    pts = project(
        start=date(2026, 11, 15),
        start_value=D(1000),
        start_invested=D(1000),
        annual_return=D(0),
        contributions=[D(100)] * 4,  # Dec 2026, Jan, Feb, Mar 2027
    )
    rows = yearly_rows(pts)
    assert [r.year for r in rows] == [2026, 2027]
    assert (rows[0].contributions, rows[0].start_value, rows[0].end_value) == (
        D(100),
        D(1000),
        D(1100),
    )
    assert (rows[1].contributions, rows[1].start_value, rows[1].end_value) == (
        D(300),
        D(1100),
        D(1400),
    )
    assert rows[1].gain == D(0) and rows[1].end_invested == D(1400)


def test_yearly_gain_excludes_contributions() -> None:
    pts = project(
        start=date(2026, 12, 31),
        start_value=D(1000),
        start_invested=D(1000),
        annual_return=D("0.05"),
        contributions=[D(0)] * 12,
    )
    (row,) = yearly_rows(pts)
    close(row.gain, D(50), "1e-20")


def test_bootstrap_with_a_constant_return_has_no_spread() -> None:
    bands = bootstrap(
        start_value=D(1000),
        contributions=[D(100)] * 3,
        monthly_returns=[D("0.01")],
        paths=200,
    )
    assert [b.months for b in bands] == [1, 2, 3]
    first = (D(1000) + 100) * D("1.01")
    second = (first + 100) * D("1.01")
    assert bands[0].p10 == bands[0].p50 == bands[0].p90 == first.quantize(D("0.01"))
    assert bands[1].p50 == second.quantize(D("0.01"))


def test_bootstrap_range_is_ordered_and_reproducible() -> None:
    kwargs = {
        "start_value": D(1000),
        "contributions": [D(50)] * 24,
        "monthly_returns": [D("0.03"), D("-0.02"), D("0.01"), D("-0.04"), D("0.02")],
        "paths": 500,
    }
    a = bootstrap(**kwargs, seed=7)  # type: ignore[arg-type]
    b = bootstrap(**kwargs, seed=7)  # type: ignore[arg-type]
    assert a == b
    assert a != bootstrap(**kwargs, seed=8)  # type: ignore[arg-type]
    assert all(x.p10 <= x.p50 <= x.p90 for x in a)
    assert a[-1].p90 > a[-1].p10  # the range widens over time


def test_bootstrap_needs_returns_and_months() -> None:
    assert bootstrap(start_value=D(1), contributions=[], monthly_returns=[D("0.01")]) == ()
    assert bootstrap(start_value=D(1), contributions=[D(1)], monthly_returns=[]) == ()
