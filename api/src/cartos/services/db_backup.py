"""Back up the app database to one Google Drive file, and restore it (ADR-0011).

The Drive file is a placeholder the author created and shared with the service account as
Editor; each backup overwrites its content and Drive's version history keeps earlier copies.
"""

from __future__ import annotations

import logging
import os
import shutil
import tempfile
import threading
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from typing import Protocol

from cartos.storage.snapshot import check_app_database, snapshot

log = logging.getLogger(__name__)


class DriveFileStore(Protocol):
    def download(self, file_id: str, dest: Path) -> None: ...

    def upload(self, file_id: str, src: Path) -> None: ...


@contextmanager
def _temp_file(directory: Path, prefix: str) -> Iterator[Path]:
    directory.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=directory, prefix=prefix)
    os.close(fd)
    path = Path(name)
    try:
        yield path
    finally:
        path.unlink(missing_ok=True)


class DatabaseBackup:
    def __init__(self, connect: Callable[[], DriveFileStore], file_id: str, db_path: Path) -> None:
        self._connect = connect
        self._file_id = file_id
        self._db_path = db_path

    def backup(self) -> None:
        """Upload a consistent snapshot of the app database. Raises ``BackupUnavailableError``."""
        if not self._db_path.is_file():
            log.info("no app database at %s yet; nothing to back up", self._db_path)
            return
        with _temp_file(self._db_path.parent, ".snapshot-") as snap:
            snapshot(self._db_path, snap)
            self._connect().upload(self._file_id, snap)
        log.info("app database backed up to Google Drive")

    def restore(self) -> Path | None:
        """Replace the app database with the Drive copy; return where the old file was kept.

        The download is checked (integrity, migration revision) before anything is replaced.
        Run it with the API stopped.
        """
        with _temp_file(self._db_path.parent, ".restore-") as downloaded:
            self._connect().download(self._file_id, downloaded)
            check_app_database(downloaded)
            kept: Path | None = None
            if self._db_path.exists():
                kept = self._db_path.with_name(self._db_path.name + ".bak")
                shutil.copy2(self._db_path, kept)
            downloaded.replace(self._db_path)
        return kept


class BackupScheduler:
    """Runs backups on one background thread, coalescing bursts of changes into one upload.

    A change during an upload queues exactly one more. Failures are logged, never raised: a
    save in the app must not fail because Drive is down.
    """

    def __init__(
        self,
        run: Callable[[], None],
        submit: Callable[[Callable[[], None]], object] | None = None,
    ) -> None:
        self._run = run
        self._lock = threading.Lock()
        self._queued = False
        if submit is None:
            executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="cartos-db-backup")
            submit = executor.submit
        self._submit = submit

    def request(self) -> None:
        with self._lock:
            if self._queued:
                return
            self._queued = True
        self._submit(self._work)

    def _work(self) -> None:
        with self._lock:
            self._queued = False
        try:
            self._run()
        except Exception:
            log.exception("app database backup to Google Drive failed")
