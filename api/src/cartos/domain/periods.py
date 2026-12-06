"""Calendar helpers for monthly, quarterly and yearly reporting."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from enum import StrEnum


class Period(StrEnum):
    MONTH = "month"
    QUARTER = "quarter"
    YEAR = "year"


def month_start(d: date) -> date:
    return d.replace(day=1)


def next_month(d: date) -> date:
    """First day of the month after ``d``."""
    return date(d.year + d.month // 12, d.month % 12 + 1, 1)


def months_between(first: date, last: date) -> list[date]:
    """First days of every month from ``first``'s month to ``last``'s month, inclusive."""
    months: list[date] = []
    current = month_start(first)
    stop = month_start(last)
    while current <= stop:
        months.append(current)
        current = next_month(current)
    return months


def month_end(month: date) -> date:
    """Last calendar day of ``month``."""
    return next_month(month) - timedelta(days=1)


def end_of_day(d: date) -> datetime:
    return datetime.combine(d, time.max)


def period_start(month: date, period: Period) -> date:
    """First day of the period that contains ``month``."""
    if period is Period.MONTH:
        return month_start(month)
    if period is Period.QUARTER:
        return date(month.year, 3 * ((month.month - 1) // 3) + 1, 1)
    return date(month.year, 1, 1)


def period_label(start: date, period: Period) -> str:
    if period is Period.MONTH:
        return f"{start.year}-{start.month:02d}"
    if period is Period.QUARTER:
        return f"{start.year}-Q{(start.month - 1) // 3 + 1}"
    return str(start.year)
