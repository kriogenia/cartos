from datetime import datetime
from decimal import Decimal

from cartos.domain.ledger import (
    Account,
    AccountGroup,
    AccountKind,
    Ledger,
    Transaction,
    TransactionKind,
)
from cartos.domain.overview import build_overview


def account(
    id: int, name: str, kind: AccountKind, group: AccountGroup, hidden: bool = False
) -> Account:
    return Account(id, name, kind, group, "EUR", hidden)


def row(id: int, account_id: int, amount: str, day: int, scheduled: bool = False) -> Transaction:
    return Transaction(
        id=id,
        date=datetime(2026, 1, day),
        kind=TransactionKind.OPENING_BALANCE,
        account_id=account_id,
        amount=Decimal(amount),
        category="",
        parent_category="",
        item="",
        notes="",
        labels=(),
        link_id=None,
        scheduled=scheduled,
    )


ACCOUNTS = [
    account(1, "Bank", AccountKind.BANK, AccountGroup.ASSET),
    account(2, "Flat", AccountKind.PROPERTY, AccountGroup.ASSET),
    account(3, "Mortgage", AccountKind.MORTGAGE, AccountGroup.LIABILITY),
    account(4, "Splitwise", AccountKind.VIRTUAL, AccountGroup.ASSET),
    account(5, "Old", AccountKind.BANK, AccountGroup.ASSET, hidden=True),
]


def ledger(splitwise: str = "33") -> Ledger:
    return Ledger(
        ACCOUNTS,
        [
            row(1, 1, "1000", 1),
            row(2, 2, "200000", 1),
            row(3, 3, "-150000", 1),
            row(4, 4, splitwise, 1),
            row(5, 5, "999", 1),
            row(6, 1, "500", 20, scheduled=True),
        ],
    )


def test_net_worth_assets_and_liabilities() -> None:
    o = build_overview(ledger())
    assert o.assets_total == Decimal(201033)
    assert o.liabilities_total == Decimal(150000)
    assert o.net_worth == Decimal(51033)


def test_hidden_accounts_and_scheduled_rows_are_excluded() -> None:
    o = build_overview(ledger())
    assert "Old" not in {p.account.name for p in o.accounts}
    bank = next(p for p in o.accounts if p.account.name == "Bank")
    assert bank.balance == Decimal(1000)


def test_splitwise_counts_with_its_sign() -> None:
    owed_to_me = build_overview(ledger("33"))
    assert owed_to_me.shared_balance == Decimal(33)
    i_owe = build_overview(ledger("-40"))
    assert i_owe.shared_balance == Decimal(-40)
    assert i_owe.net_worth == owed_to_me.net_worth - Decimal(73)


def test_accounts_are_ordered_assets_first_then_by_size() -> None:
    o = build_overview(ledger())
    assert [p.account.name for p in o.accounts] == ["Flat", "Bank", "Splitwise", "Mortgage"]


def test_by_kind_is_signed_and_sorted_by_size() -> None:
    o = build_overview(ledger())
    assert [(k.kind, k.total) for k in o.by_kind][:3] == [
        (AccountKind.PROPERTY, Decimal(200000)),
        (AccountKind.MORTGAGE, Decimal(-150000)),
        (AccountKind.BANK, Decimal(1000)),
    ]


def test_as_of_limits_rows() -> None:
    o = build_overview(ledger(), as_of=datetime(2025, 12, 31))
    assert o.net_worth == Decimal(0)


def test_balances_are_rounded_once_and_totals_add_up() -> None:
    accounts = [account(1, "Bank", AccountKind.BANK, AccountGroup.ASSET)]
    # Two sub-cent rows that sum to a whole cent amount: rounding rows would give 0.02.
    rows = [row(1, 1, "0.004", 1), row(2, 1, "0.004", 2), row(3, 1, "10.001", 3)]
    o = build_overview(Ledger(accounts, rows))
    assert o.accounts[0].balance == Decimal("10.01")
    assert o.net_worth == Decimal("10.01")
