"""Builds small, anonymized Bluecoins backups using the real schema (tests/bluecoins_schema.sql)."""

from __future__ import annotations

import sqlite3
from decimal import Decimal
from pathlib import Path

SCHEMA = Path(__file__).with_name("bluecoins_schema.sql")

ACCOUNT_TYPES = {
    0: ("(No Account)", 0),
    3: ("Bank", 1),
    4: ("Cash", 1),
    5: ("Investments", 1),
    7: ("Properties", 1),
    9: ("Loans", 2),
    11: ("Mortgages", 2),
    15: ("Virtual Accounts", 1),
}

BANK, CASH, INVESTMENT, PROPERTY, MORTGAGE, VIRTUAL, LOAN = 3, 4, 5, 7, 11, 15, 9
OPENING, EXPENSE, INCOME, TRANSFER = 2, 3, 4, 5
LIVE, DELETED = 6, 5
SCHEDULED = 9


def raw(amount: str | int | Decimal) -> int:
    return int(Decimal(amount) * 1_000_000)


class BackupBuilder:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.conn = sqlite3.connect(path)
        self.conn.executescript(SCHEMA.read_text())
        self.conn.executemany(
            "INSERT INTO ACCOUNTINGGROUPTABLE VALUES (?, ?)",
            [(0, "(Unaccounted)"), (1, "Assets"), (2, "Liabilities")],
        )
        self.conn.executemany(
            "INSERT INTO ACCOUNTTYPETABLE VALUES (?, ?, ?)",
            [(tid, name, group) for tid, (name, group) in ACCOUNT_TYPES.items()],
        )
        self.conn.execute(
            "INSERT INTO ACCOUNTSTABLE (accountsTableID, accountName, accountTypeID, "
            "accountHidden, accountCurrency) VALUES (0, '(No Account)', 0, 0, 'EUR')"
        )
        self._next = 1000

    def _id(self) -> int:
        self._next += 1
        return self._next

    def account(self, name: str, type_id: int, *, hidden: bool = False) -> int:
        account_id = self._id()
        self.conn.execute(
            "INSERT INTO ACCOUNTSTABLE (accountsTableID, accountName, accountTypeID, "
            "accountHidden, accountCurrency) VALUES (?, ?, ?, ?, 'EUR')",
            (account_id, name, type_id, int(hidden)),
        )
        return account_id

    def category(self, parent: str, child: str) -> int:
        parent_row = self.conn.execute(
            "SELECT parentCategoryTableID FROM PARENTCATEGORYTABLE WHERE parentCategoryName = ?",
            (parent,),
        ).fetchone()
        if parent_row is None:
            parent_id = self._id()
            self.conn.execute(
                "INSERT INTO PARENTCATEGORYTABLE (parentCategoryTableID, parentCategoryName) "
                "VALUES (?, ?)",
                (parent_id, parent),
            )
        else:
            parent_id = parent_row[0]
        child_id = self._id()
        self.conn.execute(
            "INSERT INTO CHILDCATEGORYTABLE (categoryTableID, childCategoryName, parentCategoryID) "
            "VALUES (?, ?, ?)",
            (child_id, child, parent_id),
        )
        return child_id

    def item(self, name: str) -> int:
        row = self.conn.execute("SELECT itemTableID FROM ITEMTABLE WHERE itemName = ?", (name,))
        found = row.fetchone()
        if found:
            return int(found[0])
        cur = self.conn.execute("INSERT INTO ITEMTABLE (itemName) VALUES (?)", (name,))
        assert cur.lastrowid is not None
        return cur.lastrowid

    def tx(
        self,
        *,
        account: int,
        kind: int,
        amount: str | int | Decimal,
        date: str,
        category: int = 0,
        item: str = "",
        notes: str = "",
        labels: tuple[str, ...] = (),
        link: int | None = None,
        deleted: int = LIVE,
        reminder: int | None = None,
    ) -> int:
        tx_id = self._id()
        self.conn.execute(
            "INSERT INTO TRANSACTIONSTABLE (transactionsTableID, itemID, uidPairID, amount, "
            "transactionCurrency, conversionRateNew, date, transactionTypeID, categoryID, "
            "accountID, accountPairID, notes, status, deletedTransaction, transferGroupID, "
            "reminderTransaction) VALUES (?, ?, ?, ?, 'EUR', 1.0, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?)",
            (
                tx_id,
                self.item(item) if item else 0,
                tx_id,
                raw(amount),
                date,
                kind,
                category,
                account,
                account,
                notes,
                deleted,
                link,
                reminder,
            ),
        )
        for label in labels:
            self.conn.execute(
                "INSERT INTO LABELSTABLE (labelName, transactionIDLabels) VALUES (?, ?)",
                (label, tx_id),
            )
        return tx_id

    def transfer(
        self,
        *,
        sender: int,
        receiver: int,
        amount: str | int | Decimal,
        date: str,
        item: str = "",
        notes: str = "",
        labels: tuple[str, ...] = (),
        reminder: int | None = None,
    ) -> int:
        """Insert both legs sharing a link id (the sender leg id); returns the link id."""
        link = self._next + 1
        for account, sign in ((sender, -1), (receiver, 1)):
            self.tx(
                account=account,
                kind=TRANSFER,
                amount=sign * Decimal(amount),
                date=date,
                item=item,
                notes=notes,
                labels=labels,
                link=link,
                reminder=reminder,
            )
        return link

    def build(self) -> Path:
        self.conn.commit()
        self.conn.close()
        return self.path
