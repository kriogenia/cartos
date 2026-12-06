"""Build Google Drive-backed services from settings: the backup source and the app DB backup.

See docs/features/drive-sync.md.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from cartos.ingest.drive import GoogleDriveSource
from cartos.ingest.errors import BackupUnavailableError
from cartos.ingest.source import BackupSource, LocalFileSource
from cartos.services.db_backup import DatabaseBackup
from cartos.settings import Settings

if TYPE_CHECKING:
    from cartos.ingest.drive_http import HttpDriveClient


def drive_connector(settings: Settings) -> Callable[[], HttpDriveClient]:
    def connect() -> HttpDriveClient:
        # Imported lazily so local-only setups never load the Google libraries.
        from cartos.ingest.drive_http import service_account_client

        return service_account_client(settings.drive_credentials_path)

    return connect


def backup_source_for(settings: Settings) -> BackupSource:
    if settings.backup_source == "local":
        return LocalFileSource(settings.backup_path)
    connect = drive_connector(settings)

    def connect_to_folder() -> HttpDriveClient:
        if not settings.drive_folder_id:
            raise BackupUnavailableError("CARTOS_DRIVE_FOLDER_ID is not set")
        return connect()

    return GoogleDriveSource(
        connect=connect_to_folder,
        folder_id=settings.drive_folder_id,
        file_name=settings.drive_file_name,
        cache_dir=settings.drive_cache_dir,
    )


def database_backup_for(settings: Settings) -> DatabaseBackup | None:
    """The Drive backup of the app database, or None when no backup file id is configured."""
    if not settings.drive_db_backup_file_id:
        return None
    return DatabaseBackup(
        drive_connector(settings), settings.drive_db_backup_file_id, settings.app_db_path
    )
