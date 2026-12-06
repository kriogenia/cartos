"""Import use case: read a backup into a ledger and summarise it."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

from cartos.domain.ledger import Account, Ledger
from cartos.domain.money import to_cents
from cartos.ingest.bluecoins.reader import BluecoinsReader
from cartos.ingest.source import BackupSource


@dataclass(frozen=True, slots=True)
class AccountBalance:
    account: Account
    balance: Decimal


@dataclass(frozen=True, slots=True)
class ImportSummary:
    imported_at: datetime
    source_name: str
    accounts: tuple[AccountBalance, ...]
    transaction_count: int
    scheduled_count: int
    skipped_deleted: int
    unpaired_transfer_legs: int
    first_date: datetime | None
    last_real_date: datetime | None


@dataclass(frozen=True, slots=True)
class LoadedBackup:
    ledger: Ledger
    summary: ImportSummary


class LedgerStore:
    """Holds the most recently imported backup in memory."""

    def __init__(self) -> None:
        self.current: LoadedBackup | None = None


def import_backup(
    source: BackupSource,
    *,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> LoadedBackup:
    path: Path = source.fetch()
    result = BluecoinsReader(path).read()
    ledger = result.ledger

    real = [t for t in ledger.transactions if not t.scheduled]
    balances = ledger.balances()
    summary = ImportSummary(
        imported_at=now(),
        source_name=path.name,
        accounts=tuple(AccountBalance(a, to_cents(balances[a.id])) for a in ledger.accounts),
        transaction_count=len(ledger.transactions),
        scheduled_count=len(ledger.transactions) - len(real),
        skipped_deleted=result.skipped_deleted,
        unpaired_transfer_legs=len(ledger.unpaired_legs()),
        first_date=ledger.transactions[0].date if ledger.transactions else None,
        last_real_date=real[-1].date if real else None,
    )
    return LoadedBackup(ledger, summary)
