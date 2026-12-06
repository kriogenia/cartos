from pathlib import Path
from typing import Protocol

from cartos.ingest.errors import BackupNotFoundError


class BackupSource(Protocol):
    """Where a Bluecoins backup comes from (local file now, Google Drive later)."""

    def fetch(self) -> Path:
        """Return a local path to the backup file. The file must be treated as read-only."""
        ...


class LocalFileSource:
    def __init__(self, path: Path) -> None:
        self._path = path

    def fetch(self) -> Path:
        if not self._path.is_file():
            raise BackupNotFoundError(f"Bluecoins backup not found: {self._path}")
        return self._path
