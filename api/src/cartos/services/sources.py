"""Pick the backup source from settings: a local file or Google Drive.

See docs/features/drive-sync.md.
"""

from __future__ import annotations

from cartos.ingest.drive import DriveClient, GoogleDriveSource
from cartos.ingest.errors import BackupUnavailableError
from cartos.ingest.source import BackupSource, LocalFileSource
from cartos.settings import Settings


def backup_source_for(settings: Settings) -> BackupSource:
    if settings.backup_source == "local":
        return LocalFileSource(settings.backup_path)

    def connect() -> DriveClient:
        # Imported lazily so local mode never loads the Google libraries.
        from cartos.ingest.drive_http import service_account_client

        if not settings.drive_folder_id:
            raise BackupUnavailableError("CARTOS_DRIVE_FOLDER_ID is not set")
        return service_account_client(settings.drive_credentials_path)

    return GoogleDriveSource(
        connect=connect,
        folder_id=settings.drive_folder_id,
        file_name=settings.drive_file_name,
        cache_dir=settings.drive_cache_dir,
    )
