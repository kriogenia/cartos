"""Ledger model: accounts and transactions as the rest of the app sees them.

Pure domain code: no I/O. Amounts are signed ``Decimal`` values in the account's currency.
Expenses are negative, income positive, and transfer legs are negative (sender) / positive
(receiver). Backup-specific quirks are handled in ``cartos.ingest``, not here.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Collection, Iterable
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import StrEnum


class AccountGroup(StrEnum):
    ASSET = "asset"
    LIABILITY = "liability"
    UNACCOUNTED = "unaccounted"


class AccountKind(StrEnum):
    BANK = "bank"
    CASH = "cash"
    INVESTMENT = "investment"
    PROPERTY = "property"
    MORTGAGE = "mortgage"
    LOAN = "loan"
    CREDIT_CARD = "credit_card"
    VIRTUAL = "virtual"
    CRYPTO = "crypto"
    RECEIVABLE = "receivable"
    PAYABLE = "payable"
    OTHER = "other"


class TransactionKind(StrEnum):
    OPENING_BALANCE = "opening_balance"
    EXPENSE = "expense"
    INCOME = "income"
    TRANSFER = "transfer"


@dataclass(frozen=True, slots=True)
class Account:
    id: int
    name: str
    kind: AccountKind
    group: AccountGroup
    currency: str
    hidden: bool


@dataclass(frozen=True, slots=True)
class Transaction:
    """One row of the ledger (for transfers, one leg)."""

    id: int
    date: datetime
    kind: TransactionKind
    account_id: int
    amount: Decimal
    category: str
    parent_category: str
    item: str
    notes: str
    labels: tuple[str, ...]
    link_id: int | None
    """Shared by both legs of a transfer and by any fee expense booked with it."""
    scheduled: bool
    """True for future rows generated from a recurring reminder."""


@dataclass(frozen=True, slots=True)
class Transfer:
    """A transfer collapsed from its two legs, with the expenses linked to it."""

    link_id: int
    date: datetime
    from_account_id: int
    to_account_id: int
    amount: Decimal
    scheduled: bool
    sender_leg: Transaction
    receiver_leg: Transaction
    linked_expenses: tuple[Transaction, ...]


class Ledger:
    def __init__(self, accounts: Iterable[Account], transactions: Iterable[Transaction]) -> None:
        self._accounts = {a.id: a for a in accounts}
        self._transactions = tuple(sorted(transactions, key=lambda t: (t.date, t.id)))
        unknown = {t.account_id for t in self._transactions} - self._accounts.keys()
        if unknown:
            raise ValueError(f"transactions reference unknown accounts: {sorted(unknown)}")

    @property
    def accounts(self) -> tuple[Account, ...]:
        return tuple(self._accounts.values())

    @property
    def transactions(self) -> tuple[Transaction, ...]:
        return self._transactions

    def account(self, account_id: int) -> Account:
        return self._accounts[account_id]

    def account_transactions(
        self, account_id: int, *, include_scheduled: bool = False
    ) -> tuple[Transaction, ...]:
        """Rows of one account in date order (scheduled future rows excluded by default)."""
        return tuple(
            t
            for t in self._transactions
            if t.account_id == account_id and (include_scheduled or not t.scheduled)
        )

    def accounts_transactions(
        self, account_ids: Collection[int], *, include_scheduled: bool = False
    ) -> tuple[Transaction, ...]:
        """Rows of several accounts together, in date order."""
        wanted = set(account_ids)
        return tuple(
            t
            for t in self._transactions
            if t.account_id in wanted and (include_scheduled or not t.scheduled)
        )

    def balance(
        self,
        account_id: int,
        *,
        as_of: datetime | None = None,
        include_scheduled: bool = False,
    ) -> Decimal:
        """Balance of an account: sum of its signed rows, optionally up to ``as_of``."""
        total = Decimal(0)
        for t in self._transactions:
            if t.account_id != account_id:
                continue
            if t.scheduled and not include_scheduled:
                continue
            if as_of is not None and t.date > as_of:
                continue
            total += t.amount
        return total

    def balances(
        self, *, as_of: datetime | None = None, include_scheduled: bool = False
    ) -> dict[int, Decimal]:
        return {
            a.id: self.balance(a.id, as_of=as_of, include_scheduled=include_scheduled)
            for a in self._accounts.values()
        }

    def transfers(self) -> tuple[Transfer, ...]:
        """Collapse transfer legs into transfers; incomplete groups are in ``unpaired_legs``."""
        paired, _ = self._pair_transfers()
        return paired

    def unpaired_legs(self) -> tuple[Transaction, ...]:
        """Transfer legs that do not form exactly one sender/receiver pair."""
        _, unpaired = self._pair_transfers()
        return unpaired

    def _pair_transfers(self) -> tuple[tuple[Transfer, ...], tuple[Transaction, ...]]:
        legs: dict[int, list[Transaction]] = defaultdict(list)
        linked: dict[int, list[Transaction]] = defaultdict(list)
        unpaired: list[Transaction] = []
        for t in self._transactions:
            if t.kind is TransactionKind.TRANSFER:
                if t.link_id is None:
                    unpaired.append(t)
                else:
                    legs[t.link_id].append(t)
            elif t.link_id is not None:
                linked[t.link_id].append(t)

        transfers: list[Transfer] = []
        for link_id, group in legs.items():
            senders = [t for t in group if t.amount < 0]
            receivers = [t for t in group if t.amount > 0]
            if len(group) != 2 or len(senders) != 1 or len(receivers) != 1:
                unpaired.extend(group)
                continue
            sender, receiver = senders[0], receivers[0]
            transfers.append(
                Transfer(
                    link_id=link_id,
                    date=sender.date,
                    from_account_id=sender.account_id,
                    to_account_id=receiver.account_id,
                    amount=receiver.amount,
                    scheduled=sender.scheduled,
                    sender_leg=sender,
                    receiver_leg=receiver,
                    linked_expenses=tuple(linked.get(link_id, ())),
                )
            )
        transfers.sort(key=lambda x: (x.date, x.link_id))
        unpaired.sort(key=lambda x: (x.date, x.id))
        return tuple(transfers), tuple(unpaired)
