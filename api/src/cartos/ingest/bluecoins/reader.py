"""Read-only loader that turns a Bluecoins ``.fydb`` backup into a domain ``Ledger``."""

from __future__ import annotations

import sqlite3
from collections import defaultdict
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from cartos.domain.ledger import Account, Ledger, Transaction
from cartos.ingest.bluecoins import normalize
from cartos.ingest.errors import BackupNotFoundError, InvalidBackupError

_ACCOUNTS_SQL = """
SELECT a.accountsTableID, a.accountName, a.accountTypeID, a.accountHidden, a.accountCurrency,
       t.accountingGroupID
FROM ACCOUNTSTABLE a
LEFT JOIN ACCOUNTTYPETABLE t ON t.accountTypeTableID = a.accountTypeID
"""

_TRANSACTIONS_SQL = """
SELECT x.transactionsTableID, x.date, x.transactionTypeID, x.accountID, x.amount,
       x.notes, x.transferGroupID, x.deletedTransaction, x.reminderTransaction,
       COALESCE(c.childCategoryName, '') AS category,
       COALESCE(p.parentCategoryName, '') AS parent_category,
       COALESCE(i.itemName, '') AS item
FROM TRANSACTIONSTABLE x
LEFT JOIN CHILDCATEGORYTABLE c ON c.categoryTableID = x.categoryID
LEFT JOIN PARENTCATEGORYTABLE p ON p.parentCategoryTableID = c.parentCategoryID
LEFT JOIN ITEMTABLE i ON i.itemTableID = x.itemID
"""

_LABELS_SQL = "SELECT transactionIDLabels, labelName FROM LABELSTABLE ORDER BY labelsTableID"


@dataclass(frozen=True, slots=True)
class ReadResult:
    ledger: Ledger
    skipped_deleted: int


class BluecoinsReader:
    """Reads a backup without ever writing to it (``mode=ro&immutable=1``)."""

    def __init__(self, path: Path) -> None:
        self._path = path

    def read(self) -> ReadResult:
        if not self._path.is_file():
            raise BackupNotFoundError(f"Bluecoins backup not found: {self._path}")
        uri = f"{self._path.resolve().as_uri()}?mode=ro&immutable=1"
        try:
            with closing(sqlite3.connect(uri, uri=True)) as conn:
                return self._read(conn)
        except sqlite3.DatabaseError as exc:
            raise InvalidBackupError(f"not a readable Bluecoins database: {exc}") from exc

    def _read(self, conn: sqlite3.Connection) -> ReadResult:
        accounts = [
            Account(
                id=row[0],
                name=row[1],
                kind=normalize.account_kind(row[2]),
                group=normalize.account_group(row[5]),
                currency=row[4] or "EUR",
                hidden=bool(row[3]),
            )
            for row in conn.execute(_ACCOUNTS_SQL)
            if row[2] != normalize.NO_ACCOUNT_TYPE_ID
        ]
        known_accounts = {a.id for a in accounts}

        labels: dict[int, list[str]] = defaultdict(list)
        for transaction_id, label in conn.execute(_LABELS_SQL):
            labels[transaction_id].append(label)

        transactions: list[Transaction] = []
        skipped_deleted = 0
        for row in conn.execute(_TRANSACTIONS_SQL):
            if not normalize.is_live(row[7]):
                skipped_deleted += 1
                continue
            if row[3] not in known_accounts:
                continue
            transactions.append(
                Transaction(
                    id=row[0],
                    date=normalize.parse_date(row[1]),
                    kind=normalize.transaction_kind(row[2]),
                    account_id=row[3],
                    amount=normalize.parse_amount(row[4]),
                    notes=row[5] or "",
                    link_id=row[6],
                    scheduled=normalize.is_scheduled(row[8]),
                    category=row[9],
                    parent_category=row[10],
                    item=row[11],
                    labels=tuple(labels.get(row[0], ())),
                )
            )
        return ReadResult(Ledger(accounts, transactions), skipped_deleted)
