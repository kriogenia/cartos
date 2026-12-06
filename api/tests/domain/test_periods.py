from datetime import date

from cartos.domain.periods import (
    Period,
    month_end,
    months_between,
    next_month,
    period_label,
    period_start,
)


def test_next_month_rolls_over_the_year() -> None:
    assert next_month(date(2026, 11, 15)) == date(2026, 12, 1)
    assert next_month(date(2026, 12, 31)) == date(2027, 1, 1)


def test_months_between_is_inclusive() -> None:
    assert months_between(date(2026, 11, 20), date(2027, 1, 2)) == [
        date(2026, 11, 1),
        date(2026, 12, 1),
        date(2027, 1, 1),
    ]


def test_month_end_handles_leap_years() -> None:
    assert month_end(date(2028, 2, 1)) == date(2028, 2, 29)
    assert month_end(date(2027, 2, 10)) == date(2027, 2, 28)


def test_period_start_and_labels() -> None:
    assert period_start(date(2026, 5, 1), Period.QUARTER) == date(2026, 4, 1)
    assert period_start(date(2026, 5, 1), Period.YEAR) == date(2026, 1, 1)
    assert period_label(date(2026, 4, 1), Period.QUARTER) == "2026-Q2"
    assert period_label(date(2026, 4, 1), Period.MONTH) == "2026-04"
    assert period_label(date(2026, 1, 1), Period.YEAR) == "2026"
