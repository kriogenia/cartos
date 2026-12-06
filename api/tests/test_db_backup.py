from __future__ import annotations

from collections.abc import Callable
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from cartos.cli import main
from cartos.domain.plans import AccountPlan
from cartos.ingest.errors import BackupUnavailableError
from cartos.services.db_backup import BackupScheduler, DatabaseBackup
from cartos.storage.db import Database
from cartos.storage.models import AccountPlanRow
from cartos.storage.repository import PlanRepository
from cartos.storage.snapshot import InvalidAppDatabaseError, check_app_database

FILE_ID = "backup-file"


class FakeDriveFile:
    """One Drive file the service account may overwrite."""

    def __init__(self) -> None:
        self.content = b""
        self.uploads = 0
        self.offline = False

    def upload(self, file_id: str, src: Path) -> None:
        assert file_id == FILE_ID
        if self.offline:
            raise BackupUnavailableError("offline")
        self.uploads += 1
        self.content = src.read_bytes()

    def download(self, file_id: str, dest: Path) -> None:
        assert file_id == FILE_ID
        if self.offline:
            raise BackupUnavailableError("offline")
        dest.write_bytes(self.content)


def save_plan(db: Database, account_id: int, annual_return: str) -> None:
    with db.session() as session:
        PlanRepository(session).save_plan(
            AccountPlan(account_id, annual_return=Decimal(annual_return))
        )


def plans(path: Path) -> dict[int, AccountPlan]:
    with Database(path).session() as session:
        return PlanRepository(session).plans()


# --- change notification -------------------------------------------------------------------


def test_commits_that_write_notify(tmp_path: Path) -> None:
    calls: list[None] = []
    db = Database(tmp_path / "app.db", on_change=lambda: calls.append(None))
    save_plan(db, 1, "0.03")
    assert len(calls) == 1
    with db.session() as session:
        PlanRepository(session).plans()  # read only
        session.commit()
    assert len(calls) == 1
    with db.session() as session:
        assert PlanRepository(session).delete_plan(1)
    assert len(calls) == 2


def test_rolled_back_writes_do_not_notify(tmp_path: Path) -> None:
    calls: list[None] = []
    db = Database(tmp_path / "app.db", on_change=lambda: calls.append(None))
    with db.session() as session:
        session.add(AccountPlanRow(account_id=5))
        session.flush()
        session.rollback()
        session.commit()
    assert calls == []


# --- backup and restore --------------------------------------------------------------------


def test_backup_then_restore_round_trips(tmp_path: Path) -> None:
    drive = FakeDriveFile()
    path = tmp_path / "app.db"
    save_plan(Database(path), 1, "0.03")
    backup = DatabaseBackup(lambda: drive, FILE_ID, path)
    backup.backup()
    check_app_database_bytes(tmp_path, drive.content)

    save_plan(Database(path), 1, "0.09")  # a later change we then undo by restoring
    kept = backup.restore()
    assert plans(path)[1].annual_return == Decimal("0.03")
    assert kept is not None and plans(kept)[1].annual_return == Decimal("0.09")


def check_app_database_bytes(tmp_path: Path, content: bytes) -> None:
    copy = tmp_path / "uploaded.db"
    copy.write_bytes(content)
    assert check_app_database(copy)


def test_backup_without_database_does_nothing(tmp_path: Path) -> None:
    drive = FakeDriveFile()
    DatabaseBackup(lambda: drive, FILE_ID, tmp_path / "missing.db").backup()
    assert drive.uploads == 0


def test_restore_rejects_a_file_that_is_not_an_app_database(tmp_path: Path) -> None:
    drive = FakeDriveFile()
    drive.content = b"placeholder text"
    path = tmp_path / "app.db"
    save_plan(Database(path), 1, "0.03")
    with pytest.raises(InvalidAppDatabaseError):
        DatabaseBackup(lambda: drive, FILE_ID, path).restore()
    assert plans(path)[1].annual_return == Decimal("0.03")
    assert sorted(p.name for p in tmp_path.iterdir()) == ["app.db"]


def test_restore_into_an_empty_data_dir(tmp_path: Path) -> None:
    drive = FakeDriveFile()
    source = tmp_path / "a" / "app.db"
    save_plan(Database(source), 2, "0.05")
    DatabaseBackup(lambda: drive, FILE_ID, source).backup()
    target = tmp_path / "b" / "app.db"
    assert DatabaseBackup(lambda: drive, FILE_ID, target).restore() is None
    assert plans(target)[2].annual_return == Decimal("0.05")


# --- scheduler -----------------------------------------------------------------------------


class ManualExecutor:
    def __init__(self) -> None:
        self.queue: list[Callable[[], None]] = []

    def submit(self, fn: Callable[[], None]) -> None:
        self.queue.append(fn)

    def drain(self) -> None:
        while self.queue:
            self.queue.pop(0)()


def test_scheduler_coalesces_bursts() -> None:
    runs: list[None] = []
    executor = ManualExecutor()
    scheduler = BackupScheduler(lambda: runs.append(None), submit=executor.submit)
    scheduler.request()
    scheduler.request()
    scheduler.request()
    executor.drain()
    assert len(runs) == 1
    scheduler.request()
    executor.drain()
    assert len(runs) == 2


def test_scheduler_logs_failures(caplog: pytest.LogCaptureFixture) -> None:
    def fail() -> None:
        raise BackupUnavailableError("offline")

    executor = ManualExecutor()
    scheduler = BackupScheduler(fail, submit=executor.submit)
    scheduler.request()
    executor.drain()
    assert "backup to Google Drive failed" in caplog.text
    scheduler.request()  # still accepts work after a failure
    assert len(executor.queue) == 1


def test_scheduler_default_executor_runs_in_background() -> None:
    import threading

    done = threading.Event()
    BackupScheduler(done.set).request()
    assert done.wait(timeout=5)


# --- API and CLI ---------------------------------------------------------------------------


def test_api_save_triggers_backup(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from cartos.main import create_app

    monkeypatch.setenv("CARTOS_APP_DB_PATH", str(tmp_path / "app.db"))
    app = create_app()
    requests: list[None] = []
    app.state.db_backup = BackupScheduler(lambda: None, submit=lambda fn: requests.append(None))
    client = TestClient(app)
    assert client.get("/projections/settings").status_code == 200
    assert requests == []
    body = client.get("/projections/settings").json()
    assert client.put("/projections/settings", json=body).status_code == 200
    assert len(requests) == 1


def cli_settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, drive: FakeDriveFile) -> Path:
    path = tmp_path / "app.db"
    monkeypatch.setenv("CARTOS_APP_DB_PATH", str(path))
    monkeypatch.setenv("CARTOS_DRIVE_DB_BACKUP_FILE_ID", FILE_ID)
    monkeypatch.setattr("cartos.services.sources.drive_connector", lambda s: lambda: drive)
    return path


def test_cli_backup_and_restore(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    drive = FakeDriveFile()
    path = cli_settings(tmp_path, monkeypatch, drive)
    save_plan(Database(path), 1, "0.03")
    assert main(["backup"]) == 0
    assert drive.uploads == 1
    assert main(["restore"]) == 0
    assert "previous database kept" in capsys.readouterr().out


def test_cli_reports_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    drive = FakeDriveFile()
    cli_settings(tmp_path, monkeypatch, drive)
    assert main(["restore"]) == 1  # empty placeholder: not a database
    assert "not a Cartos app database" in capsys.readouterr().err
    drive.offline = True
    save_plan(Database(tmp_path / "app.db"), 1, "0.03")
    assert main(["backup"]) == 1


def test_cli_requires_file_id(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("CARTOS_DRIVE_DB_BACKUP_FILE_ID", "")
    assert main(["backup"]) == 1
    assert "CARTOS_DRIVE_DB_BACKUP_FILE_ID" in capsys.readouterr().err
