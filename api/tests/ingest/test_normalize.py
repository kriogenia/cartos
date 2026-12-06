from datetime import datetime
from decimal import Decimal

import pytest

from cartos.domain.ledger import AccountGroup, AccountKind, TransactionKind
from cartos.ingest.bluecoins import normalize


def test_amounts_are_scaled_by_a_million() -> None:
    assert normalize.parse_amount(5_000_000_000) == Decimal("5000")
    assert normalize.parse_amount(-12_440_000) == Decimal("-12.44")
    assert normalize.parse_amount(0) == Decimal(0)


def test_amounts_stay_exact_rounding_is_for_balances() -> None:
    assert normalize.parse_amount(5_619_999) == Decimal("5.619999")
    assert normalize.parse_amount(-220_710_000) == Decimal("-220.71")


def test_dates_with_and_without_fraction() -> None:
    assert normalize.parse_date("2026-07-20 11:07:18") == datetime(2026, 7, 20, 11, 7, 18)
    assert normalize.parse_date("2026-09-01 09:00:57.438").microsecond == 438000


def test_flags() -> None:
    assert normalize.is_live(6) and not normalize.is_live(5) and not normalize.is_live(None)
    assert normalize.is_scheduled(9)
    assert not normalize.is_scheduled(None) and not normalize.is_scheduled(0)


def test_account_mappings() -> None:
    assert normalize.account_kind(5) is AccountKind.INVESTMENT
    assert normalize.account_kind(11) is AccountKind.MORTGAGE
    assert normalize.account_kind(15) is AccountKind.VIRTUAL
    assert normalize.account_kind(999) is AccountKind.OTHER
    assert normalize.account_group(1) is AccountGroup.ASSET
    assert normalize.account_group(2) is AccountGroup.LIABILITY
    assert normalize.account_group(None) is AccountGroup.UNACCOUNTED


def test_transaction_kinds() -> None:
    assert normalize.transaction_kind(2) is TransactionKind.OPENING_BALANCE
    assert normalize.transaction_kind(5) is TransactionKind.TRANSFER
    with pytest.raises(ValueError, match="unknown"):
        normalize.transaction_kind(42)
