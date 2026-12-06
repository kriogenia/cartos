from pathlib import Path

import pytest

from tests.builders import (
    BANK,
    EXPENSE,
    INCOME,
    INVESTMENT,
    MORTGAGE,
    OPENING,
    SCHEDULED,
    BackupBuilder,
)


@pytest.fixture(autouse=True)
def no_google_drive(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ignore any Drive settings in a developer's .env: tests must never touch the real Drive
    (an API test that saves would otherwise upload its throwaway database over the real backup).
    Environment variables take precedence over .env."""
    monkeypatch.setenv("CARTOS_BACKUP_SOURCE", "local")
    monkeypatch.setenv("CARTOS_DRIVE_FOLDER_ID", "")
    monkeypatch.setenv("CARTOS_DRIVE_DB_BACKUP_FILE_ID", "")


@pytest.fixture
def backup_path(tmp_path: Path) -> Path:
    """A tiny backup following the author's conventions (fund, fees, mortgage, scheduled rows)."""
    b = BackupBuilder(tmp_path / "backup.fydb")
    bank = b.account("Bank", BANK)
    fund = b.account("Fund", INVESTMENT)
    mortgage = b.account("Mortgage", MORTGAGE)
    b.account("Hidden", BANK, hidden=True)

    gain = b.category("Investment", "Unrealized Gain")
    fees = b.category("Others", "Fees")
    interest = b.category("Household", "Mortgage")

    b.tx(account=bank, kind=OPENING, amount="1000", date="2026-01-01 10:00:00")
    b.tx(account=mortgage, kind=OPENING, amount="-100000", date="2026-01-01 10:00:00")

    # Contribution to the fund, labelled as own money.
    b.transfer(
        sender=bank,
        receiver=fund,
        amount="500",
        date="2026-02-01 09:00:00",
        item="Monthly",
        labels=("own-contribution",),
    )
    b.tx(
        account=fund,
        kind=INCOME,
        amount="12.50",
        date="2026-02-28 11:00:00",
        category=gain,
        item="Adjustment",
    )
    b.tx(
        account=fund,
        kind=EXPENSE,
        amount="-3.25",
        date="2026-03-20 11:00:00",
        category=fees,
        item="Fee",
        labels=("Quarterly",),
    )

    # Mortgage payment: principal transfer plus linked interest expense.
    link = b.transfer(
        sender=bank,
        receiver=mortgage,
        amount="300",
        date="2026-03-01 09:00:00",
        item="Mortgage",
    )
    b.tx(
        account=bank,
        kind=EXPENSE,
        amount="-280",
        date="2026-03-01 09:00:00",
        category=interest,
        item="Mortgage",
        link=link,
    )

    # A deleted row and a scheduled (future) transfer.
    b.tx(account=bank, kind=EXPENSE, amount="-999", date="2026-03-02 09:00:00", deleted=5)
    b.transfer(
        sender=bank,
        receiver=fund,
        amount="500",
        date="2027-01-01 09:00:00",
        item="Monthly",
        reminder=SCHEDULED,
    )
    return b.build()
