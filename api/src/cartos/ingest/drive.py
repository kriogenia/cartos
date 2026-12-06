"""Google Drive backup source: download the Bluecoins sync file into a local cache.

This module holds the caching logic only; the HTTP client lives in ``drive_http.py`` so tests can
use a fake ``DriveClient`` without network or credentials. See docs/features/drive-sync.md.
"""

from __future__ import annotations

import json
import logging
import os
import tempfile
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Protocol

from cartos.ingest.errors import BackupNotFoundError, BackupUnavailableError

log = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class DriveFile:
    id: str
    name: str
    md5: str | None
    modified_time: str


class DriveClient(Protocol):
    def find(self, folder_id: str, name: str) -> DriveFile | None:
        """The newest non-trashed file called ``name`` directly inside ``folder_id``."""
        ...

    def download(self, file_id: str, dest: Path) -> None:
        """Write the file's content to ``dest``."""
        ...


class GoogleDriveSource:
    """A ``BackupSource`` that mirrors one Drive file into ``cache_dir``.

    ``connect`` builds the client on each fetch, so missing or bad credentials surface as
    ``BackupUnavailableError`` like any other Drive failure. The download is skipped when the
    cached copy has the same Drive id and md5. If Drive cannot be reached, the cached copy is used
    (with a warning) so the app keeps working offline.
    """

    def __init__(
        self,
        connect: Callable[[], DriveClient],
        folder_id: str,
        file_name: str,
        cache_dir: Path,
    ) -> None:
        self._connect = connect
        self._folder_id = folder_id
        self._file_name = file_name
        self._cache_dir = cache_dir

    @property
    def cached_path(self) -> Path:
        return self._cache_dir / self._file_name

    @property
    def _meta_path(self) -> Path:
        return self._cache_dir / f"{self._file_name}.drive.json"

    def fetch(self) -> Path:
        try:
            client = self._connect()
            remote = client.find(self._folder_id, self._file_name)
        except BackupUnavailableError as exc:
            return self._fallback(exc)
        if remote is None:
            raise BackupNotFoundError(
                f"{self._file_name} not found in Drive folder {self._folder_id} "
                "(is the folder shared with the service account?)"
            )
        if self._is_cached(remote):
            return self.cached_path
        try:
            self._download(client, remote)
        except BackupUnavailableError as exc:
            return self._fallback(exc)
        return self.cached_path

    def _is_cached(self, remote: DriveFile) -> bool:
        if not self.cached_path.is_file() or remote.md5 is None:
            return False
        try:
            cached = DriveFile(**json.loads(self._meta_path.read_text()))
        except (OSError, ValueError, TypeError):
            return False
        return cached.id == remote.id and cached.md5 == remote.md5

    def _download(self, client: DriveClient, remote: DriveFile) -> None:
        self._cache_dir.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(dir=self._cache_dir, prefix=".download-")
        os.close(fd)
        tmp = Path(tmp_name)
        try:
            client.download(remote.id, tmp)
            # Atomic swap: a reader never sees a half-written backup.
            tmp.replace(self.cached_path)
        finally:
            tmp.unlink(missing_ok=True)
        self._meta_path.write_text(json.dumps(asdict(remote)))
        log.info("downloaded %s from Drive (modified %s)", remote.name, remote.modified_time)

    def _fallback(self, exc: BackupUnavailableError) -> Path:
        if self.cached_path.is_file():
            log.warning("Google Drive unavailable, using cached backup: %s", exc)
            return self.cached_path
        raise exc
