"""Fund performance use cases."""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass

from cartos.domain.classification import Classifier
from cartos.domain.funds import (
    FundSummary,
    PeriodRow,
    aggregate,
    monthly_series,
    reference_date,
    summarize,
    weekly_series,
)
from cartos.domain.ledger import Account, AccountGroup, AccountKind, Ledger
from cartos.domain.periods import Period

ALL_FUNDS_ID = 0
"""Pseudo fund id for every fund pooled together."""


class UnknownFundError(LookupError):
    """The id is not a market-valued fund account."""


@dataclass(frozen=True, slots=True)
class FundPerformance:
    summary: FundSummary
    period: Period
    rows: tuple[PeriodRow, ...]


def fund_accounts(ledger: Ledger, treasury_accounts: Collection[str]) -> list[Account]:
    """Visible investment accounts that are not treasury positions."""
    return [
        a
        for a in ledger.accounts
        if a.kind is AccountKind.INVESTMENT and not a.hidden and a.name not in treasury_accounts
    ]


def fund_summaries(
    ledger: Ledger, classifier: Classifier, treasury_accounts: Collection[str]
) -> list[FundSummary]:
    """Summaries of every fund, largest first."""
    today = reference_date(ledger)
    if today is None:
        return []
    summaries = [
        summarize(
            ledger,
            account,
            monthly_series(ledger, account.id, classifier, as_of=today),
            as_of=today,
        )
        for account in fund_accounts(ledger, treasury_accounts)
    ]
    return sorted(summaries, key=lambda s: s.value, reverse=True)


def fund_performance(
    ledger: Ledger,
    fund_id: int,
    classifier: Classifier,
    treasury_accounts: Collection[str],
    period: Period,
) -> FundPerformance:
    funds = fund_accounts(ledger, treasury_accounts)
    today = reference_date(ledger)
    if fund_id == ALL_FUNDS_ID and funds:
        account = Account(
            id=ALL_FUNDS_ID,
            name="All funds",
            kind=AccountKind.INVESTMENT,
            group=AccountGroup.ASSET,
            currency=funds[0].currency,
            hidden=False,
        )
        ids = {a.id for a in funds}
    else:
        found = next((a for a in funds if a.id == fund_id), None)
        if found is None:
            raise UnknownFundError(f"no fund with id {fund_id}")
        account, ids = found, {found.id}
    if today is None:
        raise UnknownFundError(f"no fund with id {fund_id}")
    months = monthly_series(ledger, ids, classifier, as_of=today)
    # The summary (volatility, XIRR, fee rate, ...) is always defined on months.
    if period is Period.WEEK:
        rows = tuple(weekly_series(ledger, ids, classifier, as_of=today))
    else:
        rows = tuple(aggregate(months, period))
    return FundPerformance(
        summary=summarize(ledger, account, months, as_of=today, account_ids=ids),
        period=period,
        rows=rows,
    )
