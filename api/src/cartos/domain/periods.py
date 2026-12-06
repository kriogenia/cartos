"""Calendar helpers for weekly, monthly, quarterly and yearly reporting.

Weeks are ISO weeks: Monday to Sunday, numbered within the ISO year (the year of the week's
Thursday), so a week never belongs to two years.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from enum import StrEnum


class Period(StrEnum):
    WEEK = "week"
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


def week_start(d: date) -> date:
    """The Monday of ``d``'s ISO week."""
    return d - timedelta(days=d.weekday())


def bucket_start(d: date, period: Period) -> date:
    """First day of the week or month containing ``d`` (the base series are built on these)."""
    if period is Period.WEEK:
        return week_start(d)
    if period is Period.MONTH:
        return month_start(d)
    raise ValueError(f"{period} rows are rolled up from months, not built directly")


def bucket_end(start: date, period: Period) -> date:
    """Last day of the week or month that starts on ``start``."""
    return start + timedelta(days=6) if period is Period.WEEK else month_end(start)


def buckets_between(first: date, last: date, period: Period) -> list[date]:
    """Starts of every week or month from the one containing ``first`` to ``last``'s."""
    starts: list[date] = []
    current, stop = bucket_start(first, period), bucket_start(last, period)
    while current <= stop:
        starts.append(current)
        current = bucket_end(current, period) + timedelta(days=1)
    return starts


def reporting_year(start: date, period: Period) -> int:
    """The year a row's year-to-date figures belong to (the ISO year for a week)."""
    return start.isocalendar().year if period is Period.WEEK else start.year


def end_of_day(d: date) -> datetime:
    return datetime.combine(d, time.max)


def period_start(month: date, period: Period) -> date:
    """First day of the period that contains ``month``."""
    if period is Period.WEEK:
        raise ValueError("weeks are not rolled up from months")
    if period is Period.MONTH:
        return month_start(month)
    if period is Period.QUARTER:
        return date(month.year, 3 * ((month.month - 1) // 3) + 1, 1)
    return date(month.year, 1, 1)


def period_label(start: date, period: Period) -> str:
    if period is Period.WEEK:
        iso = start.isocalendar()
        return f"{iso.year}-W{iso.week:02d}"
    if period is Period.MONTH:
        return f"{start.year}-{start.month:02d}"
    if period is Period.QUARTER:
        return f"{start.year}-Q{(start.month - 1) // 3 + 1}"
    return str(start.year)
