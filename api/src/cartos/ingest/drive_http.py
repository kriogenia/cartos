"""Google Drive v3 REST client authenticated with a service account (ADR-0010).

Read-only scope. Only file metadata and content of the configured folder are requested.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any, Protocol

from cartos.ingest.drive import DriveFile
from cartos.ingest.errors import BackupUnavailableError

DRIVE_SCOPE = "https://www.googleapis.com/auth/drive.readonly"
FILES_URL = "https://www.googleapis.com/drive/v3/files"
TIMEOUT_SECONDS = 30
CHUNK_BYTES = 1 << 20


class HttpResponse(Protocol):
    status_code: int

    def json(self) -> Any: ...

    def iter_content(self, chunk_size: int) -> Iterator[bytes]: ...

    def close(self) -> None: ...


class HttpSession(Protocol):
    def get(
        self, url: str, *, params: Mapping[str, str], stream: bool, timeout: float
    ) -> HttpResponse: ...


def _quote(value: str) -> str:
    """Escape a string literal for a Drive search query."""
    return value.replace("\\", "\\\\").replace("'", "\\'")


class HttpDriveClient:
    def __init__(self, session: HttpSession) -> None:
        self._session = session

    def find(self, folder_id: str, name: str) -> DriveFile | None:
        query = f"'{_quote(folder_id)}' in parents and name = '{_quote(name)}' and trashed = false"
        params = {
            "q": query,
            "fields": "files(id,name,md5Checksum,modifiedTime)",
            "orderBy": "modifiedTime desc",
            "pageSize": "1",
            "supportsAllDrives": "true",
            "includeItemsFromAllDrives": "true",
        }
        response = self._get(FILES_URL, params, stream=False)
        try:
            files = response.json().get("files", [])
        finally:
            response.close()
        if not files:
            return None
        f = files[0]
        return DriveFile(
            id=str(f["id"]),
            name=str(f["name"]),
            md5=f.get("md5Checksum"),
            modified_time=str(f.get("modifiedTime", "")),
        )

    def download(self, file_id: str, dest: Path) -> None:
        params = {"alt": "media", "supportsAllDrives": "true"}
        response = self._get(f"{FILES_URL}/{file_id}", params, stream=True)
        try:
            with dest.open("wb") as out:
                for chunk in response.iter_content(chunk_size=CHUNK_BYTES):
                    out.write(chunk)
        except OSError as exc:
            raise BackupUnavailableError(f"Google Drive download failed: {exc}") from exc
        finally:
            response.close()

    def _get(self, url: str, params: Mapping[str, str], *, stream: bool) -> HttpResponse:
        try:
            response = self._session.get(url, params=params, stream=stream, timeout=TIMEOUT_SECONDS)
        except Exception as exc:  # network and token-refresh errors from requests/google-auth
            raise BackupUnavailableError(f"Google Drive unreachable: {exc}") from exc
        if response.status_code != 200:
            response.close()
            raise BackupUnavailableError(f"Google Drive returned HTTP {response.status_code}")
        return response


def service_account_client(credentials_path: Path) -> HttpDriveClient:
    """A Drive client signed in as the service account whose JSON key is at ``credentials_path``."""
    # Imported here so the app runs in local mode without touching Google libraries.
    from google.auth.transport.requests import AuthorizedSession
    from google.oauth2 import service_account

    if not credentials_path.is_file():
        raise BackupUnavailableError(f"Drive service account key not found: {credentials_path}")
    try:
        credentials = service_account.Credentials.from_service_account_file(  # type: ignore[no-untyped-call]
            str(credentials_path), scopes=[DRIVE_SCOPE]
        )
    except (ValueError, KeyError) as exc:
        raise BackupUnavailableError(f"invalid Drive service account key: {exc}") from exc
    session: HttpSession = AuthorizedSession(credentials)  # type: ignore[no-untyped-call]
    return HttpDriveClient(session)
