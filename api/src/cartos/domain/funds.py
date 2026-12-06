"""Performance of a market-valued fund account, as the author's spreadsheet computes it.

Conventions (docs/plan/05-metrics-and-projections.md):

* The account balance is the fund's real value (the author keeps it in sync with
  ``Unrealized Gain/Loss`` entries), so fees are already netted out of it.
* **Contributions** are transfers into the account (net of withdrawals) and opening balances.
* **Saveback** is a broker bonus booked as income; it is not the investor's own money.
* **Market gain** = value - all income (contributions + saveback).
  **Investor gain** = value - own contributions.
* **Monthly return** (Modified Dietz) = change in market gain / (previous value + deposits
  weighted by the share of the month they were invested). The spreadsheet divides by the
  previous value only, which overstates the return whenever deposits are large next to the
  balance (e.g. a 60 deposit on a 60 fund). With no previous value (first month) it is
  market gain / income, as in the spreadsheet.
* **Period return** chains the monthly returns (time-weighted), so contributions do not
  inflate it.
* **Weekly rows** (ISO weeks, Monday to Sunday) are built the same way as months, straight from
  the transactions: Modified Dietz over the week's days, YTD restarting with the first ISO week.
  They are only as fine as the valuations: a week without an ``Unrealized Gain/Loss`` entry
  shows the deposits but no market move.
"""

from __future__ import annotations

from collections.abc import Collection, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from cartos.domain.classification import Classifier, Role
from cartos.domain.ledger import Account, Ledger, TransactionKind
from cartos.domain.periods import (
    Period,
    bucket_end,
    bucket_start,
    buckets_between,
    end_of_day,
    period_label,
    period_start,
    reporting_year,
)
from cartos.domain.rates import annualise, max_drawdown, volatility, xirr

ZERO = Decimal(0)
ONE = Decimal(1)
INDEX_BASE = Decimal(100)


@dataclass(frozen=True, slots=True)
class PeriodRow:
    """One week, month, quarter or year of a fund. State fields are as of the period's end."""

    period_start: date
    label: str
    months: int
    """Months in the period (0 for a week)."""
    partial: bool
    """True when the period includes the current, unfinished week or month."""
    contributions: Decimal
    saveback: Decimal
    fees: Decimal
    """Positive amount charged."""
    adjustments: Decimal
    """Net ``Unrealized Gain/Loss`` entries."""
    value: Decimal
    invested: Decimal
    """Cumulative own contributions."""
    income: Decimal
    """Cumulative contributions + saveback."""
    market_gain: Decimal
    investor_gain: Decimal
    market_return: Decimal | None
    investor_return: Decimal | None
    gain_change: Decimal
    """Change in market gain during the period."""
    period_return: Decimal | None
    """Chain-linked monthly returns."""
    ytd_gain: Decimal
    ytd_return: Decimal | None
    growth_index: Decimal
    """Growth of 100 invested at the start, chaining the monthly returns (time-weighted)."""


@dataclass(frozen=True, slots=True)
class FundSummary:
    account: Account
    months: int
    first_month: date | None
    last_month: date | None
    value: Decimal
    contributions: Decimal
    saveback: Decimal
    fees: Decimal
    market_gain: Decimal
    investor_gain: Decimal
    market_return: Decimal | None
    investor_return: Decimal | None
    twr: Decimal | None
    """Time-weighted return since the first month."""
    xirr: Decimal | None
    """Annualised money-weighted return on own contributions (needs a year of history)."""
    annualised_twr: Decimal | None
    """Time-weighted return compounded to a per-year rate (needs a year of history)."""
    volatility: Decimal | None
    """Annualised standard deviation of monthly returns (needs 6 months)."""
    max_drawdown: Decimal | None
    """Worst peak-to-trough fall of the growth index, 0 or negative."""
    avg_monthly_contribution: Decimal
    annual_fee_rate: Decimal | None
    """Fees per year as a share of the average value (needs a year of history)."""


def reference_date(ledger: Ledger) -> date | None:
    """Date of the latest real (non-scheduled) transaction: the default "today" for reports."""
    real = [t.date.date() for t in ledger.transactions if not t.scheduled]
    return max(real) if real else None


def monthly_series(
    ledger: Ledger,
    account_id: int | Collection[int],
    classifier: Classifier,
    *,
    as_of: date | None = None,
) -> list[PeriodRow]:
    """Monthly rows from the account's first transaction up to the month of ``as_of``.

    Pass several account ids to get the funds' joint series: their rows are pooled, so a
    transfer between two of them is neither a contribution nor a withdrawal.

    ``as_of`` defaults to the date of the latest real transaction in the ledger. Scheduled
    (future) rows are ignored. The month containing ``as_of`` is partial unless ``as_of`` is
    its last day.
    """
    return _series(ledger, account_id, classifier, as_of, Period.MONTH)


def weekly_series(
    ledger: Ledger,
    account_id: int | Collection[int],
    classifier: Classifier,
    *,
    as_of: date | None = None,
) -> list[PeriodRow]:
    """ISO-week rows (Monday to Sunday), built like ``monthly_series``. The week containing
    ``as_of`` is partial unless ``as_of`` is a Sunday."""
    return _series(ledger, account_id, classifier, as_of, Period.WEEK)


def _series(
    ledger: Ledger,
    account_id: int | Collection[int],
    classifier: Classifier,
    as_of: date | None,
    period: Period,
) -> list[PeriodRow]:
    ids = {account_id} if isinstance(account_id, int) else set(account_id)
    rows = ledger.accounts_transactions(ids)
    as_of = as_of or reference_date(ledger)
    if not rows or as_of is None:
        return []
    cutoff = end_of_day(as_of)
    rows = tuple(t for t in rows if t.date <= cutoff)
    if not rows:
        return []

    by_bucket: dict[date, list[int]] = {}
    for i, t in enumerate(rows):
        by_bucket.setdefault(bucket_start(t.date.date(), period), []).append(i)

    value = invested = income = prev_gain = prev_value = ZERO
    year_base_gain = ZERO
    chain_year = ONE
    growth = INDEX_BASE
    year: int | None = None
    current = bucket_start(as_of, period)
    series: list[PeriodRow] = []

    for start in buckets_between(rows[0].date.date(), as_of, period):
        end = bucket_end(start, period)
        contributions = saveback = fees = adjustments = delta = weighted_flows = ZERO
        # Days over which the return is measured (the current bucket ends at as_of).
        span = ((as_of if start == current else end) - start).days + 1
        for i in by_bucket.get(start, ()):
            t = rows[i]
            delta += t.amount
            role = classifier.role(t)
            weight = Decimal(span - (t.date.date() - start).days) / span
            if t.kind in (TransactionKind.TRANSFER, TransactionKind.OPENING_BALANCE):
                contributions += t.amount
                weighted_flows += t.amount * weight
            elif role is Role.SAVEBACK:
                saveback += t.amount
                weighted_flows += t.amount * weight
            elif role is Role.FEE:
                fees -= t.amount
            elif role in (Role.UNREALIZED_GAIN, Role.UNREALIZED_LOSS):
                adjustments += t.amount

        value += delta
        invested += contributions
        income += contributions + saveback
        gain = value - income
        investor_gain = value - invested
        gain_change = gain - prev_gain

        market_return = gain / income if income > 0 else None
        investor_return = investor_gain / invested if invested > 0 else None
        capital = prev_value + weighted_flows
        if prev_value > 0 and capital > 0:
            bucket_return: Decimal | None = gain_change / capital
        elif prev_value > 0:
            bucket_return = None
        else:
            bucket_return = market_return

        if reporting_year(start, period) != year:
            year = reporting_year(start, period)
            year_base_gain = prev_gain
            chain_year = ONE
        if bucket_return is not None:
            chain_year *= ONE + bucket_return
            growth *= ONE + bucket_return

        series.append(
            PeriodRow(
                period_start=start,
                label=period_label(start, period),
                months=1 if period is Period.MONTH else 0,
                partial=start == current and as_of < end,
                contributions=contributions,
                saveback=saveback,
                fees=fees,
                adjustments=adjustments,
                value=value,
                invested=invested,
                income=income,
                market_gain=gain,
                investor_gain=investor_gain,
                market_return=market_return,
                investor_return=investor_return,
                gain_change=gain_change,
                period_return=bucket_return,
                ytd_gain=gain - year_base_gain,
                ytd_return=chain_year - ONE,
                growth_index=growth,
            )
        )
        prev_gain, prev_value = gain, value
    return series


def chain(returns: Sequence[Decimal | None]) -> Decimal | None:
    """Compound a sequence of period returns; ``None`` when there is nothing to compound."""
    known = [r for r in returns if r is not None]
    if not known:
        return None
    total = ONE
    for r in known:
        total *= ONE + r
    return total - ONE


def aggregate(months: Sequence[PeriodRow], period: Period) -> list[PeriodRow]:
    """Roll monthly rows up into quarters or years (flows add up, state is the last month's).

    Weeks do not fit inside months; build them with ``weekly_series`` instead."""
    if period is Period.MONTH:
        return list(months)
    groups: dict[date, list[PeriodRow]] = {}
    for row in months:
        groups.setdefault(period_start(row.period_start, period), []).append(row)

    rolled: list[PeriodRow] = []
    for start, group in groups.items():
        last = group[-1]
        rolled.append(
            PeriodRow(
                period_start=start,
                label=period_label(start, period),
                months=len(group),
                partial=last.partial,
                contributions=sum((r.contributions for r in group), ZERO),
                saveback=sum((r.saveback for r in group), ZERO),
                fees=sum((r.fees for r in group), ZERO),
                adjustments=sum((r.adjustments for r in group), ZERO),
                value=last.value,
                invested=last.invested,
                income=last.income,
                market_gain=last.market_gain,
                investor_gain=last.investor_gain,
                market_return=last.market_return,
                investor_return=last.investor_return,
                gain_change=sum((r.gain_change for r in group), ZERO),
                period_return=chain([r.period_return for r in group]),
                ytd_gain=last.ytd_gain,
                ytd_return=last.ytd_return,
                growth_index=last.growth_index,
            )
        )
    return rolled


def summarize(
    ledger: Ledger,
    account: Account,
    months: Sequence[PeriodRow],
    *,
    as_of: date,
    account_ids: Collection[int] | None = None,
) -> FundSummary:
    if not months:
        return FundSummary(
            account=account,
            months=0,
            first_month=None,
            last_month=None,
            value=ZERO,
            contributions=ZERO,
            saveback=ZERO,
            fees=ZERO,
            market_gain=ZERO,
            investor_gain=ZERO,
            market_return=None,
            investor_return=None,
            twr=None,
            xirr=None,
            annualised_twr=None,
            volatility=None,
            max_drawdown=None,
            avg_monthly_contribution=ZERO,
            annual_fee_rate=None,
        )
    last = months[-1]
    flows: list[tuple[date, Decimal]] = [
        (t.date.date(), -t.amount)
        for t in ledger.accounts_transactions(account_ids or {account.id})
        if t.kind in (TransactionKind.TRANSFER, TransactionKind.OPENING_BALANCE)
        and t.amount != 0
        and t.date.date() <= as_of
    ]
    flows.append((as_of, last.value))
    saveback = sum((r.saveback for r in months), ZERO)
    fees = sum((r.fees for r in months), ZERO)
    returns = [r.period_return for r in months if r.period_return is not None]
    twr = chain(returns)
    started = flows[0][0] if flows else months[0].period_start
    years = (as_of - started).days / 365.0
    average_value = sum((r.value for r in months), ZERO) / len(months)
    eligible = years >= 1.0 and average_value > 0
    fee_rate = fees / Decimal(repr(years)) / average_value if eligible else None
    return FundSummary(
        account=account,
        months=len(months),
        first_month=months[0].period_start,
        last_month=last.period_start,
        value=last.value,
        contributions=last.invested,
        saveback=saveback,
        fees=fees,
        market_gain=last.market_gain,
        investor_gain=last.investor_gain,
        market_return=last.market_return,
        investor_return=last.investor_return,
        twr=twr,
        xirr=xirr(flows),
        annualised_twr=annualise(twr, years) if twr is not None else None,
        volatility=volatility(returns),
        max_drawdown=max_drawdown(returns),
        avg_monthly_contribution=last.invested / len(months),
        annual_fee_rate=fee_rate,
    )
