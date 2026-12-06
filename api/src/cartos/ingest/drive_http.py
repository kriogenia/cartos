"""Google Drive v3 REST client authenticated with a service account (ADR-0010, ADR-0011).

The service account only sees what the author shares with it: the Bluecoins folder (Viewer) and,
optionally, one placeholder file it overwrites with the app database backup (Editor).
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any, Protocol

from cartos.ingest.drive import DriveFile
from cartos.ingest.errors import BackupUnavailableError

# Full scope is needed to overwrite the backup file; sharing limits what the account can reach.
DRIVE_SCOPE = "https://www.googleapis.com/auth/drive"
FILES_URL = "https://www.googleapis.com/drive/v3/files"
UPLOAD_URL = "https://www.googleapis.com/upload/drive/v3/files"
SIMPLE_UPLOAD_LIMIT = 5 * 1024 * 1024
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

    def patch(
        self,
        url: str,
        *,
        params: Mapping[str, str],
        data: bytes,
        headers: Mapping[str, str],
        timeout: float,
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

    def upload(self, file_id: str, src: Path) -> None:
        """Replace the content of an existing file (Drive keeps the old one as a revision).

        Service accounts have no storage quota, so they cannot create files in a personal Drive;
        overwriting a file the author owns and shared as Editor is allowed.
        """
        data = src.read_bytes()
        if len(data) > SIMPLE_UPLOAD_LIMIT:
            raise BackupUnavailableError(f"{src.name} is over the 5 MB simple-upload limit")
        params = {"uploadType": "media", "supportsAllDrives": "true", "fields": "id"}
        headers = {"Content-Type": "application/x-sqlite3"}
        try:
            response = self._session.patch(
                f"{UPLOAD_URL}/{file_id}",
                params=params,
                data=data,
                headers=headers,
                timeout=TIMEOUT_SECONDS,
            )
        except Exception as exc:  # network and token-refresh errors from requests/google-auth
            raise BackupUnavailableError(f"Google Drive unreachable: {exc}") from exc
        self._check(response).close()

    def _get(self, url: str, params: Mapping[str, str], *, stream: bool) -> HttpResponse:
        try:
            response = self._session.get(url, params=params, stream=stream, timeout=TIMEOUT_SECONDS)
        except Exception as exc:  # network and token-refresh errors from requests/google-auth
            raise BackupUnavailableError(f"Google Drive unreachable: {exc}") from exc
        return self._check(response)

    @staticmethod
    def _check(response: HttpResponse) -> HttpResponse:
        if response.status_code != 200:
            response.close()
            hint = (
                " (is it shared with the service account?)"
                if response.status_code in (403, 404)
                else ""
            )
            raise BackupUnavailableError(f"Google Drive returned HTTP {response.status_code}{hint}")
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
