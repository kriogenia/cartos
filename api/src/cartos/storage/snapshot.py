"""Consistent copies of the app database, and a check that a file is one (for restore)."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path


class InvalidAppDatabaseError(Exception):
    """The file is not a usable Cartos app database."""


def snapshot(source: Path, dest: Path) -> None:
    """Copy ``source`` to ``dest`` with SQLite's online backup API (safe while the app writes)."""
    with (
        closing(sqlite3.connect(f"file:{source}?mode=ro", uri=True)) as src,
        closing(sqlite3.connect(dest)) as out,
    ):
        src.backup(out)


def check_app_database(path: Path) -> str:
    """Return the migration revision of the database at ``path``, or raise if it is not one."""
    try:
        with closing(sqlite3.connect(f"file:{path}?mode=ro", uri=True)) as conn:
            if conn.execute("PRAGMA integrity_check").fetchone() != ("ok",):
                raise InvalidAppDatabaseError("integrity check failed")
            row = conn.execute("SELECT version_num FROM alembic_version").fetchone()
    except sqlite3.DatabaseError as exc:
        raise InvalidAppDatabaseError(f"not a Cartos app database: {exc}") from exc
    if row is None:
        raise InvalidAppDatabaseError("not a Cartos app database: no migration revision")
    return str(row[0])
