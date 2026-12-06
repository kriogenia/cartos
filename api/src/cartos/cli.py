"""Command line entry point: ``cartos import [--path FILE]``."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from cartos.ingest.errors import BackupError
from cartos.ingest.source import LocalFileSource
from cartos.services.imports import import_backup
from cartos.settings import get_settings


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="cartos")
    sub = parser.add_subparsers(dest="command", required=True)
    imp = sub.add_parser("import", help="read a Bluecoins backup and print a summary")
    imp.add_argument("--path", type=Path, help="backup file (default: CARTOS_BACKUP_PATH)")
    args = parser.parse_args(argv)

    path: Path = args.path or get_settings().backup_path
    try:
        loaded = import_backup(LocalFileSource(path))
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


if __name__ == "__main__":
    raise SystemExit(main())
