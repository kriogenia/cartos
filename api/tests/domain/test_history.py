from datetime import date, datetime
from decimal import Decimal

from cartos.domain.history import net_worth_history
from cartos.domain.ledger import (
    Account,
    AccountGroup,
    AccountKind,
    Ledger,
    Transaction,
    TransactionKind,
)

D = Decimal
BANK = Account(1, "Bank", AccountKind.BANK, AccountGroup.ASSET, "EUR", False)
FLAT = Account(2, "Flat", AccountKind.PROPERTY, AccountGroup.ASSET, "EUR", False)
LOAN = Account(3, "Mortgage", AccountKind.MORTGAGE, AccountGroup.LIABILITY, "EUR", False)
HIDDEN = Account(4, "Old", AccountKind.BANK, AccountGroup.ASSET, "EUR", True)

_ids = iter(range(1, 1000))


def row(account: int, day: str, amount: str, *, scheduled: bool = False) -> Transaction:
    return Transaction(
        id=next(_ids),
        date=datetime.fromisoformat(f"{day} 10:00:00"),
        kind=TransactionKind.INCOME,
        account_id=account,
        amount=D(amount),
        category="",
        parent_category="",
        item="",
        notes="",
        labels=(),
        link_id=None,
        scheduled=scheduled,
    )


def ledger() -> Ledger:
    return Ledger(
        [BANK, FLAT, LOAN, HIDDEN],
        [
            row(1, "2026-01-15", "1000"),
            row(1, "2026-02-10", "500"),
            row(2, "2026-03-05", "200000"),  # property added in March
            row(3, "2026-03-05", "-150000"),
            row(4, "2026-01-20", "999"),  # hidden: never counted
            row(1, "2026-05-01", "700", scheduled=True),  # future: never counted
        ],
    )


def test_one_point_per_month_end_with_running_balances() -> None:
    points = net_worth_history(ledger(), date(2026, 3, 20))
    assert [p.date for p in points] == [date(2026, 1, 31), date(2026, 2, 28), date(2026, 3, 20)]
    assert [p.net_worth for p in points] == [D(1000), D(1500), D(51500)]
    assert points[2].assets == D(201500) and points[2].liabilities == D(150000)


def test_the_last_point_is_the_as_of_date_not_the_month_end() -> None:
    assert net_worth_history(ledger(), date(2026, 3, 20))[-1].date == date(2026, 3, 20)


def test_excluding_housing_removes_the_step() -> None:
    from cartos.services.overview import HOUSING_KINDS

    points = net_worth_history(ledger(), date(2026, 3, 20), exclude_kinds=HOUSING_KINDS)
    assert [p.net_worth for p in points] == [D(1000), D(1500), D(1500)]


def test_rows_after_as_of_and_scheduled_rows_are_ignored() -> None:
    points = net_worth_history(ledger(), date(2026, 2, 12))
    assert [p.net_worth for p in points] == [D(1000), D(1500)]
    assert net_worth_history(ledger(), date(2026, 6, 30))[-1].net_worth == D(51500)


def test_no_rows_no_points() -> None:
    assert net_worth_history(Ledger([BANK], []), date(2026, 1, 1)) == []
