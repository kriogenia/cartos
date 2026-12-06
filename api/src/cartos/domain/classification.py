"""Business meaning of categories and labels, driven by configurable names.

The author's Bluecoins conventions (see docs/plan/01-bluecoins-data-model.md) give some
categories a financial meaning. Names live in ``ClassificationRules`` so nothing downstream
hard-codes them.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from cartos.domain.ledger import Transaction, TransactionKind


class Role(StrEnum):
    UNREALIZED_GAIN = "unrealized_gain"
    UNREALIZED_LOSS = "unrealized_loss"
    FEE = "fee"
    SAVEBACK = "saveback"
    INVESTMENT_RETURN = "investment_return"
    MORTGAGE_INTEREST = "mortgage_interest"
    TAX = "tax"
    TRANSFER = "transfer"
    OPENING_BALANCE = "opening_balance"
    OTHER = "other"


@dataclass(frozen=True, slots=True)
class ClassificationRules:
    unrealized_gain: str = "Unrealized Gain"
    unrealized_loss: str = "Unrealized Loss"
    fee: str = "Fees"
    saveback: str = "Saveback"
    investment_return: str = "Investment Return"
    mortgage_interest: str = "Mortgage"
    tax: str = "Taxes"
    insurance: str = "Insurance"
    """Insurance premiums (suggested as products on the mortgage bonus page)."""
    own_contribution_label: str = "own-contribution"


class Classifier:
    def __init__(self, rules: ClassificationRules | None = None) -> None:
        self.rules = rules or ClassificationRules()
        self._by_category = {
            self.rules.unrealized_gain: Role.UNREALIZED_GAIN,
            self.rules.unrealized_loss: Role.UNREALIZED_LOSS,
            self.rules.fee: Role.FEE,
            self.rules.saveback: Role.SAVEBACK,
            self.rules.investment_return: Role.INVESTMENT_RETURN,
            self.rules.mortgage_interest: Role.MORTGAGE_INTEREST,
            self.rules.tax: Role.TAX,
        }

    def role(self, transaction: Transaction) -> Role:
        if transaction.kind is TransactionKind.TRANSFER:
            return Role.TRANSFER
        if transaction.kind is TransactionKind.OPENING_BALANCE:
            return Role.OPENING_BALANCE
        return self._by_category.get(transaction.category, Role.OTHER)

    def is_own_contribution(self, transaction: Transaction) -> bool:
        """A transfer into a fund labelled as the investor's own money (not a broker bonus)."""
        return (
            transaction.kind is TransactionKind.TRANSFER
            and self.rules.own_contribution_label in transaction.labels
        )
