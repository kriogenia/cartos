"""Overall state of the accounts: net worth, assets against liabilities, balances by kind."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from cartos.domain.ledger import Account, AccountGroup, AccountKind, Ledger
from cartos.domain.money import to_cents


@dataclass(frozen=True, slots=True)
class AccountPosition:
    account: Account
    balance: Decimal


@dataclass(frozen=True, slots=True)
class KindTotal:
    kind: AccountKind
    total: Decimal
    """Signed: liabilities (mortgage, loans) are negative."""


@dataclass(frozen=True, slots=True)
class Overview:
    as_of: datetime | None
    accounts: tuple[AccountPosition, ...]
    assets_total: Decimal
    liabilities_total: Decimal
    """Positive amount owed."""
    net_worth: Decimal
    by_kind: tuple[KindTotal, ...]
    shared_balance: Decimal
    """Net of virtual accounts such as Splitwise: positive = others owe you (ADR-0005)."""


def build_overview(ledger: Ledger, *, as_of: datetime | None = None) -> Overview:
    """Summarise balances (scheduled rows excluded). Hidden and unaccounted accounts are left out.

    Each account balance is rounded to cents once; every total is a sum of those rounded balances,
    so the tables always add up.

    Net worth is the sum of every balance: assets count as they are, liabilities hold negative
    balances, and a virtual account (Splitwise) counts with its sign.
    """
    balances = ledger.balances(as_of=as_of)
    positions = [
        AccountPosition(a, to_cents(balances[a.id]))
        for a in ledger.accounts
        if not a.hidden and a.group is not AccountGroup.UNACCOUNTED
    ]
    positions.sort(key=lambda p: (p.account.group is not AccountGroup.ASSET, -abs(p.balance)))

    zero = Decimal(0)
    assets = sum((p.balance for p in positions if p.account.group is AccountGroup.ASSET), zero)
    liabilities = -sum(
        (p.balance for p in positions if p.account.group is AccountGroup.LIABILITY), zero
    )
    shared = sum((p.balance for p in positions if p.account.kind is AccountKind.VIRTUAL), zero)

    totals: dict[AccountKind, Decimal] = {}
    for p in positions:
        totals[p.account.kind] = totals.get(p.account.kind, Decimal(0)) + p.balance
    by_kind = tuple(
        KindTotal(kind, total) for kind, total in sorted(totals.items(), key=lambda kv: -abs(kv[1]))
    )

    return Overview(
        as_of=as_of,
        accounts=tuple(positions),
        assets_total=assets,
        liabilities_total=liabilities,
        net_worth=assets - liabilities,
        by_kind=by_kind,
        shared_balance=shared,
    )
