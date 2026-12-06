"""Bluecoins encodings, normalized in ONE place.

Everything the backup encodes oddly is decoded here and nowhere else. Observed on a real backup
(Room user_version 47); see docs/plan/01-bluecoins-data-model.md.
"""

from datetime import datetime
from decimal import Decimal

from cartos.domain.ledger import AccountGroup, AccountKind, TransactionKind

AMOUNT_SCALE = Decimal(1_000_000)

DELETED_FLAG_LIVE = 6
"""``deletedTransaction``: 6 = live row, 5 = deleted."""

NO_ACCOUNT_TYPE_ID = 0
"""Placeholder accounts such as '(No Account)' use this account type."""

_ACCOUNT_KIND_BY_TYPE_ID = {
    1: AccountKind.OTHER,
    2: AccountKind.OTHER,
    3: AccountKind.BANK,
    4: AccountKind.CASH,
    5: AccountKind.INVESTMENT,
    6: AccountKind.RECEIVABLE,
    7: AccountKind.PROPERTY,
    8: AccountKind.CREDIT_CARD,
    9: AccountKind.LOAN,
    10: AccountKind.PAYABLE,
    11: AccountKind.MORTGAGE,
    12: AccountKind.OTHER,
    13: AccountKind.OTHER,
    15: AccountKind.VIRTUAL,
    16: AccountKind.CRYPTO,
}

_ACCOUNT_GROUP_BY_ID = {
    1: AccountGroup.ASSET,
    2: AccountGroup.LIABILITY,
}

_TRANSACTION_KIND_BY_TYPE_ID = {
    2: TransactionKind.OPENING_BALANCE,
    3: TransactionKind.EXPENSE,
    4: TransactionKind.INCOME,
    5: TransactionKind.TRANSFER,
}


def parse_amount(raw: int) -> Decimal:
    """Amounts are integers scaled by 1,000,000 (``5000000000`` = 5,000.00). Kept exact: round
    balances for display with ``cartos.domain.money.to_cents``, not individual rows."""
    return Decimal(raw) / AMOUNT_SCALE


def parse_date(raw: str) -> datetime:
    """Dates are text ``YYYY-MM-DD HH:MM:SS`` with optional fractional seconds."""
    return datetime.fromisoformat(raw)


def is_live(deleted_flag: int | None) -> bool:
    return deleted_flag == DELETED_FLAG_LIVE


def is_scheduled(reminder_flag: int | None) -> bool:
    """``reminderTransaction`` is NULL (or 0) on real rows; 9 marks a generated future row."""
    return bool(reminder_flag)


def account_kind(type_id: int) -> AccountKind:
    return _ACCOUNT_KIND_BY_TYPE_ID.get(type_id, AccountKind.OTHER)


def account_group(group_id: int | None) -> AccountGroup:
    return _ACCOUNT_GROUP_BY_ID.get(group_id or 0, AccountGroup.UNACCOUNTED)


def transaction_kind(type_id: int) -> TransactionKind:
    try:
        return _TRANSACTION_KIND_BY_TYPE_ID[type_id]
    except KeyError:
        raise ValueError(f"unknown Bluecoins transaction type id: {type_id}") from None
