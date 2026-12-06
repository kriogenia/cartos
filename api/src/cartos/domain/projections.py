"""Deterministic and Monte Carlo projections of a fund (docs/plan/09-methodology-review.md).

* The return assumption is a **net annual return** (after fees), set by the user. Observed
  history is only a reference: 18 months cannot estimate an expected return.
* Returns compound monthly at ``(1 + annual) ** (1/12) - 1``; they are never added linearly.
* Each month: ``value = (value + contribution) * (1 + monthly_rate)``, the same timing as the
  spreadsheet, so a deposit earns the month it is made.
* Scenarios are the base return and a pessimistic/optimistic spread around it.
* Values can be shown in today's money (deflated by an inflation assumption) and after the tax
  that selling would trigger on the unrealised gain.
* Money is exact ``Decimal``; the Monte Carlo uses ``float`` (statistics, not accounting).
"""

from __future__ import annotations

import random
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from cartos.domain.ledger import Ledger, TransactionKind
from cartos.domain.money import to_cents
from cartos.domain.periods import month_end, next_month

ZERO = Decimal(0)
ONE = Decimal(1)
TWELVE = Decimal(12)
MAX_TARGET_MONTHS = 600
"""Stop searching for a target after 50 years."""


@dataclass(frozen=True, slots=True)
class ProjectionPoint:
    date: date
    """Month-end of the projected month (the first point is the starting date itself)."""
    months: int
    """Months since the start."""
    contribution: Decimal
    value: Decimal
    invested: Decimal
    """Cumulative own contributions, including what was already invested."""

    @property
    def gain(self) -> Decimal:
        return self.value - self.invested


@dataclass(frozen=True, slots=True)
class Scenario:
    name: str
    annual_return: Decimal
    points: tuple[ProjectionPoint, ...]


@dataclass(frozen=True, slots=True)
class YearRow:
    year: int
    contributions: Decimal
    start_value: Decimal
    end_value: Decimal
    gain: Decimal
    """End value - start value - contributions."""
    end_invested: Decimal


def scheduled_contributions(
    ledger: Ledger, account_id: int, today: date, months: int
) -> list[Decimal]:
    """Planned contributions per future month, from the Bluecoins scheduled transfers.

    Index 0 is the month after ``today``'s. Scheduled transfers still pending in the current
    month are counted in the first projected month. Negative legs (withdrawals) subtract.
    """
    planned = [ZERO] * months
    for t in ledger.account_transactions(account_id, include_scheduled=True):
        if not t.scheduled or t.kind is not TransactionKind.TRANSFER or t.date.date() <= today:
            continue
        offset = max(1, (t.date.year - today.year) * 12 + t.date.month - today.month)
        if offset <= months:
            planned[offset - 1] += t.amount
    return planned


def monthly_rate(annual_return: Decimal) -> Decimal:
    """Monthly rate that compounds to ``annual_return`` over 12 months."""
    if annual_return <= -ONE:
        raise ValueError("annual return must be above -100%")
    return (ONE + annual_return) ** (ONE / TWELVE) - ONE


def project(
    *,
    start: date,
    start_value: Decimal,
    start_invested: Decimal,
    annual_return: Decimal,
    contributions: Sequence[Decimal],
) -> tuple[ProjectionPoint, ...]:
    """Month-by-month projection from ``start``; one point per entry of ``contributions``.

    The first projected month is the one after ``start``'s month. The returned tuple begins with
    a point for ``start`` itself (month 0).
    """
    rate = monthly_rate(annual_return)
    value, invested = start_value, start_invested
    points = [ProjectionPoint(start, 0, ZERO, value, invested)]
    month = next_month(start)
    for i, contribution in enumerate(contributions, start=1):
        value = (value + contribution) * (ONE + rate)
        invested += contribution
        points.append(ProjectionPoint(month_end(month), i, contribution, value, invested))
        month = next_month(month)
    return tuple(points)


def scenarios(
    *,
    start: date,
    start_value: Decimal,
    start_invested: Decimal,
    base_return: Decimal,
    spread: Decimal,
    contributions: Sequence[Decimal],
) -> tuple[Scenario, ...]:
    """Pessimistic, base and optimistic projections (returns floored just above -100%)."""
    floor = Decimal("-0.99")
    return tuple(
        Scenario(
            name,
            rate,
            project(
                start=start,
                start_value=start_value,
                start_invested=start_invested,
                annual_return=rate,
                contributions=contributions,
            ),
        )
        for name, rate in (
            ("pessimistic", max(floor, base_return - spread)),
            ("base", max(floor, base_return)),
            ("optimistic", max(floor, base_return + spread)),
        )
    )


def deflate(value: Decimal, months: int, inflation: Decimal) -> Decimal:
    """Express a future value in today's purchasing power."""
    if inflation == 0 or months == 0:
        return value
    return value / (ONE + inflation) ** (Decimal(months) / TWELVE)


def after_tax_value(value: Decimal, invested: Decimal, tax_rate: Decimal) -> Decimal:
    """What is left after selling everything: tax applies to the unrealised gain only."""
    return value - tax_rate * max(ZERO, value - invested)


def months_to_target(points: Sequence[ProjectionPoint], target: Decimal) -> int | None:
    """First month in which the value reaches ``target``; ``None`` if it never does."""
    return next((p.months for p in points if p.value >= target), None)


def required_contribution(
    *, start_value: Decimal, target: Decimal, annual_return: Decimal, months: int
) -> Decimal | None:
    """Flat monthly contribution that reaches ``target`` after ``months`` (0 if already on track).

    Solves ``target = S (1+r)^n + C (1+r) ((1+r)^n - 1) / r`` for the timing used by
    ``project``. ``None`` when there are no months left.
    """
    if months <= 0:
        return None
    r = monthly_rate(annual_return)
    growth = (ONE + r) ** months
    gap = target - start_value * growth
    if gap <= 0:
        return ZERO
    if r == 0:
        return gap / months
    return gap * r / ((ONE + r) * (growth - ONE))


def yearly_rows(points: Sequence[ProjectionPoint]) -> tuple[YearRow, ...]:
    """Roll the monthly points up into calendar years (the spreadsheet's yearly view)."""
    rows: list[YearRow] = []
    previous = points[0] if points else None
    by_year: dict[int, list[ProjectionPoint]] = {}
    for p in points[1:]:
        by_year.setdefault(p.date.year, []).append(p)
    for year, group in by_year.items():
        assert previous is not None
        contributions = sum((p.contribution for p in group), ZERO)
        end = group[-1]
        rows.append(
            YearRow(
                year=year,
                contributions=contributions,
                start_value=previous.value,
                end_value=end.value,
                gain=end.value - previous.value - contributions,
                end_invested=end.invested,
            )
        )
        previous = end
    return tuple(rows)


@dataclass(frozen=True, slots=True)
class Band:
    """Percentiles of simulated values at one month."""

    months: int
    p10: Decimal
    p50: Decimal
    p90: Decimal


def bootstrap(
    *,
    start_value: Decimal,
    contributions: Sequence[Decimal],
    monthly_returns: Sequence[Decimal],
    paths: int = 2000,
    seed: int = 1,
) -> tuple[Band, ...]:
    """Monte Carlo by resampling the fund's own monthly returns (with replacement).

    Each path applies the same timing as ``project``. The seed makes it reproducible. It can
    only reproduce what history contained: with a short history the range understates the real
    uncertainty, so it must be presented as a range, not a forecast.
    """
    if not monthly_returns or not contributions:
        return ()
    rng = random.Random(seed)
    sample = [float(r) for r in monthly_returns]
    adds = [float(c) for c in contributions]
    values = [float(start_value)] * paths
    bands: list[Band] = []
    for month, add in enumerate(adds, start=1):
        for i in range(paths):
            values[i] = (values[i] + add) * (1.0 + rng.choice(sample))
        ordered = sorted(values)
        bands.append(
            Band(
                month,
                _percentile(ordered, 0.10),
                _percentile(ordered, 0.50),
                _percentile(ordered, 0.90),
            )
        )
    return tuple(bands)


def _percentile(ordered: Sequence[float], q: float) -> Decimal:
    """Value at quantile ``q`` of an ascending sample, rounded to cents."""
    return to_cents(Decimal(repr(ordered[min(len(ordered) - 1, int(q * len(ordered)))])))
