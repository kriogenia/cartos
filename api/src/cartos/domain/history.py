"""Net worth over time, one point per month-end."""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from cartos.domain.ledger import AccountGroup, AccountKind, Ledger
from cartos.domain.money import to_cents
from cartos.domain.periods import end_of_day, month_end, months_between

ZERO = Decimal(0)


@dataclass(frozen=True, slots=True)
class NetWorthPoint:
    date: date
    """Month-end, or ``as_of`` for the current (unfinished) month."""
    assets: Decimal
    liabilities: Decimal
    """Positive amount owed."""
    net_worth: Decimal


def net_worth_history(
    ledger: Ledger,
    as_of: date,
    *,
    exclude_kinds: Collection[AccountKind] = (),
) -> list[NetWorthPoint]:
    """Month-end net worth from the first real transaction to ``as_of``.

    Same rules as the overview: scheduled rows, hidden and unaccounted accounts are left out
    and each account balance is rounded to cents once. ``exclude_kinds`` drops account types
    (e.g. property and mortgage, to look at financial net worth only). Opening balances show up
    as steps on the date their account was added to Bluecoins.
    """
    accounts = {
        a.id: a
        for a in ledger.accounts
        if not a.hidden and a.group is not AccountGroup.UNACCOUNTED and a.kind not in exclude_kinds
    }
    rows = [t for t in ledger.transactions if not t.scheduled and t.account_id in accounts]
    rows = [t for t in rows if t.date <= end_of_day(as_of)]
    if not rows:
        return []

    balances = {account_id: ZERO for account_id in accounts}
    points: list[NetWorthPoint] = []
    position = 0
    for month in months_between(rows[0].date.date(), as_of):
        point_date = min(month_end(month), as_of)
        cutoff = end_of_day(point_date)
        while position < len(rows) and rows[position].date <= cutoff:
            balances[rows[position].account_id] += rows[position].amount
            position += 1
        rounded = {i: to_cents(b) for i, b in balances.items()}
        assets = sum(
            (b for i, b in rounded.items() if accounts[i].group is AccountGroup.ASSET), ZERO
        )
        liabilities = -sum(
            (b for i, b in rounded.items() if accounts[i].group is AccountGroup.LIABILITY), ZERO
        )
        points.append(NetWorthPoint(point_date, assets, liabilities, assets - liabilities))
    return points
