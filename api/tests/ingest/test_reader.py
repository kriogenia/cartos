import hashlib
from decimal import Decimal
from pathlib import Path

import pytest

from cartos.domain.ledger import AccountKind, TransactionKind
from cartos.ingest.bluecoins.reader import BluecoinsReader
from cartos.ingest.errors import BackupNotFoundError, InvalidBackupError
from cartos.ingest.source import LocalFileSource


def test_reads_accounts_without_placeholder(backup_path: Path) -> None:
    ledger = BluecoinsReader(backup_path).read().ledger
    names = {a.name: a for a in ledger.accounts}
    assert set(names) == {"Bank", "Fund", "Mortgage", "Hidden"}
    assert names["Fund"].kind is AccountKind.INVESTMENT
    assert names["Hidden"].hidden


def test_skips_deleted_rows(backup_path: Path) -> None:
    result = BluecoinsReader(backup_path).read()
    assert result.skipped_deleted == 1
    assert all(t.amount != Decimal(-999) for t in result.ledger.transactions)


def test_balances_exclude_scheduled_rows(backup_path: Path) -> None:
    ledger = BluecoinsReader(backup_path).read().ledger
    by_name = {a.name: a.id for a in ledger.accounts}
    # bank: 1000 opening - 500 fund - 300 mortgage - 280 interest
    assert ledger.balance(by_name["Bank"]) == Decimal("-80")
    # fund: 500 + 12.50 gain - 3.25 fee
    assert ledger.balance(by_name["Fund"]) == Decimal("509.25")
    assert ledger.balance(by_name["Mortgage"]) == Decimal("-99700")


def test_scheduled_rows_can_be_included(backup_path: Path) -> None:
    ledger = BluecoinsReader(backup_path).read().ledger
    fund = next(a.id for a in ledger.accounts if a.name == "Fund")
    assert ledger.balance(fund, include_scheduled=True) == Decimal("1009.25")
    assert sum(t.scheduled for t in ledger.transactions) == 2


def test_categories_items_and_labels(backup_path: Path) -> None:
    ledger = BluecoinsReader(backup_path).read().ledger
    fee = next(t for t in ledger.transactions if t.category == "Fees")
    assert (fee.parent_category, fee.item, fee.labels) == ("Others", "Fee", ("Quarterly",))
    assert fee.kind is TransactionKind.EXPENSE


def test_transfers_pair_and_collect_linked_interest(backup_path: Path) -> None:
    ledger = BluecoinsReader(backup_path).read().ledger
    assert ledger.unpaired_legs() == ()
    names = {a.id: a.name for a in ledger.accounts}
    payment = next(t for t in ledger.transfers() if names[t.to_account_id] == "Mortgage")
    assert payment.amount == Decimal(300)
    assert names[payment.from_account_id] == "Bank"
    assert [e.amount for e in payment.linked_expenses] == [Decimal(-280)]
    assert payment.linked_expenses[0].category == "Mortgage"


def test_reading_never_modifies_the_file(backup_path: Path) -> None:
    before = hashlib.sha256(backup_path.read_bytes()).hexdigest()
    BluecoinsReader(backup_path).read()
    assert hashlib.sha256(backup_path.read_bytes()).hexdigest() == before
    assert list(backup_path.parent.glob("*-wal")) == []
    assert list(backup_path.parent.glob("*-shm")) == []


def test_missing_file(tmp_path: Path) -> None:
    with pytest.raises(BackupNotFoundError):
        BluecoinsReader(tmp_path / "nope.fydb").read()
    with pytest.raises(BackupNotFoundError):
        LocalFileSource(tmp_path / "nope.fydb").fetch()


def test_not_a_database(tmp_path: Path) -> None:
    bad = tmp_path / "bad.fydb"
    bad.write_text("this is not sqlite")
    with pytest.raises(InvalidBackupError):
        BluecoinsReader(bad).read()
