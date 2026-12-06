"""Rate-of-return helpers. Ratios are not money, so ``float`` is used inside the solver only."""

from __future__ import annotations

import statistics
from collections.abc import Sequence
from datetime import date
from decimal import Decimal

MIN_XIRR_DAYS = 365
"""Annualising a shorter history gives meaningless numbers, so no XIRR is reported."""


def xirr(flows: Sequence[tuple[date, Decimal]]) -> Decimal | None:
    """Annualised money-weighted return (Excel XIRR) of dated cash flows.

    Returns ``None`` when there is no sign change, the history is under ``MIN_XIRR_DAYS``, or
    the solver does not converge. Result is rounded to 6 decimals.
    """
    if len(flows) < 2:
        return None
    amounts = [float(a) for _, a in flows]
    if not (any(a > 0 for a in amounts) and any(a < 0 for a in amounts)):
        return None
    first = min(d for d, _ in flows)
    if (max(d for d, _ in flows) - first).days < MIN_XIRR_DAYS:
        return None
    years = [(d - first).days / 365.0 for d, _ in flows]

    def npv(rate: float) -> float:
        return float(sum(a / (1.0 + rate) ** t for a, t in zip(amounts, years, strict=True)))

    low, high = -0.999999, 1.0
    while npv(low) * npv(high) > 0:
        high *= 2
        if high > 1e6:
            return None
    for _ in range(200):
        mid = (low + high) / 2
        value = npv(mid)
        if abs(value) < 1e-9:
            break
        if npv(low) * value < 0:
            high = mid
        else:
            low = mid
    return Decimal(repr(round((low + high) / 2, 6)))


MIN_ANNUALISE_YEARS = 1.0
MIN_VOLATILITY_MONTHS = 6


def _decimal(value: float) -> Decimal:
    return Decimal(repr(round(value, 6)))


def annualise(total_return: Decimal, years: float) -> Decimal | None:
    """Compound a total return into a per-year rate (CAGR); needs at least a year of history.

    Never annualise by multiplying a monthly average by 12: returns compound, and short
    histories extrapolate noise.
    """
    if years < MIN_ANNUALISE_YEARS or total_return <= -1:
        return None
    return _decimal((1.0 + float(total_return)) ** (1.0 / years) - 1.0)


def volatility(monthly_returns: Sequence[Decimal]) -> Decimal | None:
    """Annualised standard deviation of monthly returns (sample, x sqrt(12))."""
    if len(monthly_returns) < MIN_VOLATILITY_MONTHS:
        return None
    return _decimal(statistics.stdev(float(r) for r in monthly_returns) * 12**0.5)


def max_drawdown(monthly_returns: Sequence[Decimal]) -> Decimal | None:
    """Worst peak-to-trough fall of the growth index built from monthly returns (<= 0)."""
    if not monthly_returns:
        return None
    index = peak = 1.0
    worst = 0.0
    for r in monthly_returns:
        index *= 1.0 + float(r)
        peak = max(peak, index)
        worst = min(worst, index / peak - 1.0)
    return _decimal(worst)
