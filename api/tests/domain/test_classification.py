from datetime import datetime
from decimal import Decimal

from cartos.domain.classification import ClassificationRules, Classifier, Role
from cartos.domain.ledger import Transaction, TransactionKind


def make(kind: TransactionKind, category: str = "", labels: tuple[str, ...] = ()) -> Transaction:
    return Transaction(
        id=1,
        date=datetime(2026, 1, 1),
        kind=kind,
        account_id=1,
        amount=Decimal(1),
        category=category,
        parent_category="",
        item="",
        notes="",
        labels=labels,
        link_id=None,
        scheduled=False,
    )


def test_roles_by_category_name() -> None:
    c = Classifier()
    assert c.role(make(TransactionKind.INCOME, "Unrealized Gain")) is Role.UNREALIZED_GAIN
    assert c.role(make(TransactionKind.EXPENSE, "Unrealized Loss")) is Role.UNREALIZED_LOSS
    assert c.role(make(TransactionKind.EXPENSE, "Fees")) is Role.FEE
    assert c.role(make(TransactionKind.INCOME, "Saveback")) is Role.SAVEBACK
    assert c.role(make(TransactionKind.INCOME, "Investment Return")) is Role.INVESTMENT_RETURN
    assert c.role(make(TransactionKind.EXPENSE, "Mortgage")) is Role.MORTGAGE_INTEREST
    assert c.role(make(TransactionKind.EXPENSE, "Grocery")) is Role.OTHER


def test_transfers_and_opening_balances_ignore_category() -> None:
    c = Classifier()
    assert c.role(make(TransactionKind.TRANSFER, "Fees")) is Role.TRANSFER
    assert c.role(make(TransactionKind.OPENING_BALANCE)) is Role.OPENING_BALANCE


def test_names_are_configurable() -> None:
    c = Classifier(ClassificationRules(fee="Comisiones"))
    assert c.role(make(TransactionKind.EXPENSE, "Comisiones")) is Role.FEE
    assert c.role(make(TransactionKind.EXPENSE, "Fees")) is Role.OTHER


def test_own_contribution_requires_transfer_and_label() -> None:
    c = Classifier()
    assert c.is_own_contribution(make(TransactionKind.TRANSFER, labels=("own-contribution",)))
    assert not c.is_own_contribution(make(TransactionKind.TRANSFER, labels=("Mensual",)))
    assert not c.is_own_contribution(make(TransactionKind.INCOME, labels=("own-contribution",)))
