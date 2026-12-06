"""Command line: ``cartos import [--path FILE]``, ``cartos backup``, ``cartos restore``."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from cartos.ingest.errors import BackupError
from cartos.ingest.source import LocalFileSource
from cartos.services.imports import import_backup
from cartos.services.sources import backup_source_for, database_backup_for
from cartos.settings import Settings, get_settings
from cartos.storage.snapshot import InvalidAppDatabaseError


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="cartos")
    sub = parser.add_subparsers(dest="command", required=True)
    imp = sub.add_parser("import", help="read a Bluecoins backup and print a summary")
    imp.add_argument("--path", type=Path, help="local backup file (default: the configured source)")
    sub.add_parser("backup", help="upload the app database to its Google Drive backup file")
    sub.add_parser(
        "restore", help="replace the app database with the Drive copy (stop the API first)"
    )
    args = parser.parse_args(argv)

    if args.command in ("backup", "restore"):
        return _drive_db(args.command, get_settings())

    source = LocalFileSource(args.path) if args.path else backup_source_for(get_settings())
    try:
        loaded = import_backup(source)
    except BackupError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    s = loaded.summary
    print(f"{s.source_name}: {s.transaction_count} rows ({s.scheduled_count} scheduled)")
    print(f"skipped deleted: {s.skipped_deleted}")
    print(f"unpaired transfer legs: {s.unpaired_transfer_legs}")
    print(f"dates: {s.first_date} .. last real {s.last_real_date}")
    width = max((len(ab.account.name) for ab in s.accounts), default=0)
    for ab in s.accounts:
        print(f"  {ab.account.name:<{width}}  {ab.account.kind.value:<11} {ab.balance:>14,.2f}")
    return 0


def _drive_db(command: str, settings: Settings) -> int:
    db_backup = database_backup_for(settings)
    if db_backup is None:
        print("error: CARTOS_DRIVE_DB_BACKUP_FILE_ID is not set", file=sys.stderr)
        return 1
    try:
        if command == "backup":
            db_backup.backup()
            print(f"backed up {settings.app_db_path} to Google Drive")
        else:
            kept = db_backup.restore()
            print(f"restored {settings.app_db_path} from Google Drive")
            if kept is not None:
                print(f"previous database kept at {kept}")
    except (BackupError, InvalidAppDatabaseError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
