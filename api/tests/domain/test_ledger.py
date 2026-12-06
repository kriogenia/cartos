from datetime import datetime
from decimal import Decimal

import pytest

from cartos.domain.ledger import (
    Account,
    AccountGroup,
    AccountKind,
    Ledger,
    Transaction,
    TransactionKind,
)

BANK = Account(1, "Bank", AccountKind.BANK, AccountGroup.ASSET, "EUR", False)
FUND = Account(2, "Fund", AccountKind.INVESTMENT, AccountGroup.ASSET, "EUR", False)


def tx(
    id: int,
    account: int,
    amount: str,
    day: int,
    *,
    kind: TransactionKind = TransactionKind.TRANSFER,
    link: int | None = None,
    scheduled: bool = False,
) -> Transaction:
    return Transaction(
        id=id,
        date=datetime(2026, 1, day),
        kind=kind,
        account_id=account,
        amount=Decimal(amount),
        category="",
        parent_category="",
        item="",
        notes="",
        labels=(),
        link_id=link,
        scheduled=scheduled,
    )


def test_unknown_account_is_rejected() -> None:
    with pytest.raises(ValueError, match="unknown accounts"):
        Ledger([BANK], [tx(1, 99, "1", 1)])


def test_balance_as_of_date() -> None:
    ledger = Ledger([BANK], [tx(1, 1, "10", 1), tx(2, 1, "5", 10)])
    assert ledger.balance(1) == Decimal(15)
    assert ledger.balance(1, as_of=datetime(2026, 1, 5)) == Decimal(10)


def test_unpaired_transfer_legs_are_reported() -> None:
    ledger = Ledger(
        [BANK, FUND],
        [
            tx(1, 1, "-5", 1, link=7),
            tx(2, 2, "5", 1, link=7),
            tx(3, 1, "-9", 2, link=8),  # receiver leg missing
            tx(4, 1, "-1", 3),  # no link at all
        ],
    )
    assert [t.link_id for t in ledger.transfers()] == [7]
    assert sorted(t.id for t in ledger.unpaired_legs()) == [3, 4]
