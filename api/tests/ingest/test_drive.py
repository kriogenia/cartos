from __future__ import annotations

import json
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

import pytest

from cartos.ingest.drive import DriveClient, DriveFile, GoogleDriveSource
from cartos.ingest.drive_http import HttpDriveClient, service_account_client
from cartos.ingest.errors import BackupNotFoundError, BackupUnavailableError
from cartos.services.sources import backup_source_for
from cartos.settings import Settings

FOLDER = "folder-1"
NAME = "bluecoins.fydb"


class FakeDrive:
    def __init__(self, content: bytes = b"v1", md5: str | None = "m1") -> None:
        self.content = content
        self.md5 = md5
        self.file_id = "file-1"
        self.downloads = 0
        self.present = True
        self.fail_find = False
        self.fail_download = False

    def find(self, folder_id: str, name: str) -> DriveFile | None:
        if self.fail_find:
            raise BackupUnavailableError("offline")
        assert (folder_id, name) == (FOLDER, NAME)
        if not self.present:
            return None
        return DriveFile(self.file_id, name, self.md5, "2026-12-01T10:00:00Z")

    def download(self, file_id: str, dest: Path) -> None:
        if self.fail_download:
            dest.write_bytes(b"partial")
            raise BackupUnavailableError("connection reset")
        assert file_id == self.file_id
        self.downloads += 1
        dest.write_bytes(self.content)


def source(drive: DriveClient, cache: Path) -> GoogleDriveSource:
    return GoogleDriveSource(lambda: drive, FOLDER, NAME, cache)


def test_downloads_into_cache(tmp_path: Path) -> None:
    drive = FakeDrive()
    path = source(drive, tmp_path / "cache").fetch()
    assert path == tmp_path / "cache" / NAME
    assert path.read_bytes() == b"v1"
    assert drive.downloads == 1


def test_skips_download_when_md5_unchanged(tmp_path: Path) -> None:
    drive = FakeDrive()
    src = source(drive, tmp_path)
    src.fetch()
    src.fetch()
    assert drive.downloads == 1


def test_redownloads_when_file_changes(tmp_path: Path) -> None:
    drive = FakeDrive()
    src = source(drive, tmp_path)
    src.fetch()
    drive.content, drive.md5 = b"v2", "m2"
    assert src.fetch().read_bytes() == b"v2"
    assert drive.downloads == 2


def test_always_downloads_without_md5(tmp_path: Path) -> None:
    drive = FakeDrive(md5=None)
    src = source(drive, tmp_path)
    src.fetch()
    src.fetch()
    assert drive.downloads == 2


def test_missing_remote_file_is_not_found(tmp_path: Path) -> None:
    drive = FakeDrive()
    drive.present = False
    with pytest.raises(BackupNotFoundError, match="shared with the service account"):
        source(drive, tmp_path).fetch()


def test_offline_without_cache_raises(tmp_path: Path) -> None:
    drive = FakeDrive()
    drive.fail_find = True
    with pytest.raises(BackupUnavailableError):
        source(drive, tmp_path).fetch()


def test_offline_uses_cached_copy(tmp_path: Path) -> None:
    drive = FakeDrive()
    src = source(drive, tmp_path)
    src.fetch()
    drive.fail_find = True
    assert src.fetch().read_bytes() == b"v1"


def test_failed_download_keeps_previous_copy(tmp_path: Path) -> None:
    drive = FakeDrive()
    src = source(drive, tmp_path)
    src.fetch()
    drive.md5, drive.fail_download = "m2", True
    assert src.fetch().read_bytes() == b"v1"
    assert sorted(p.name for p in tmp_path.iterdir()) == [NAME, f"{NAME}.drive.json"]


def test_connect_failure_falls_back_to_cache(tmp_path: Path) -> None:
    source(FakeDrive(), tmp_path).fetch()

    def no_credentials() -> DriveClient:
        raise BackupUnavailableError("no key")

    assert GoogleDriveSource(no_credentials, FOLDER, NAME, tmp_path).fetch().read_bytes() == b"v1"


# --- HTTP client ---------------------------------------------------------------------------


class FakeResponse:
    def __init__(self, status_code: int, payload: Any = None, body: bytes = b"") -> None:
        self.status_code = status_code
        self._payload = payload
        self._body = body
        self.closed = False

    def json(self) -> Any:
        return self._payload

    def iter_content(self, chunk_size: int) -> Iterator[bytes]:
        yield from (self._body[i : i + chunk_size] for i in range(0, len(self._body), chunk_size))

    def close(self) -> None:
        self.closed = True


class FakeSession:
    def __init__(self, response: FakeResponse | Exception) -> None:
        self.response = response
        self.calls: list[tuple[str, Mapping[str, str]]] = []
        self.uploaded: bytes | None = None

    def get(
        self, url: str, *, params: Mapping[str, str], stream: bool, timeout: float
    ) -> FakeResponse:
        self.calls.append((url, params))
        if isinstance(self.response, Exception):
            raise self.response
        return self.response

    def patch(
        self,
        url: str,
        *,
        params: Mapping[str, str],
        data: bytes,
        headers: Mapping[str, str],
        timeout: float,
    ) -> FakeResponse:
        self.calls.append((url, params))
        self.uploaded = data
        if isinstance(self.response, Exception):
            raise self.response
        return self.response


def test_http_find_builds_query_and_parses() -> None:
    payload = {
        "files": [
            {"id": "abc", "name": NAME, "md5Checksum": "m", "modifiedTime": "2026-12-01T00:00:00Z"}
        ]
    }
    session = FakeSession(FakeResponse(200, payload))
    found = HttpDriveClient(session).find("fold'er", NAME)
    assert found == DriveFile("abc", NAME, "m", "2026-12-01T00:00:00Z")
    query = session.calls[0][1]["q"]
    assert "'fold\\'er' in parents" in query
    assert f"name = '{NAME}'" in query and "trashed = false" in query


def test_http_find_returns_none_when_empty() -> None:
    assert HttpDriveClient(FakeSession(FakeResponse(200, {"files": []}))).find("f", NAME) is None


def test_http_error_status_is_unavailable() -> None:
    response = FakeResponse(403)
    with pytest.raises(BackupUnavailableError, match="403"):
        HttpDriveClient(FakeSession(response)).find("f", NAME)
    assert response.closed


def test_http_network_error_is_unavailable() -> None:
    with pytest.raises(BackupUnavailableError, match="unreachable"):
        HttpDriveClient(FakeSession(ConnectionError("dns"))).find("f", NAME)


def test_http_download_writes_content(tmp_path: Path) -> None:
    session = FakeSession(FakeResponse(200, body=b"x" * 3_000_000))
    dest = tmp_path / "out"
    HttpDriveClient(session).download("abc", dest)
    assert dest.stat().st_size == 3_000_000
    assert session.calls[0][1]["alt"] == "media"


def test_http_upload_overwrites_file(tmp_path: Path) -> None:
    src = tmp_path / "db"
    src.write_bytes(b"sqlite")
    session = FakeSession(FakeResponse(200, {"id": "abc"}))
    HttpDriveClient(session).upload("abc", src)
    url, params = session.calls[0]
    assert url.endswith("/upload/drive/v3/files/abc") and params["uploadType"] == "media"
    assert session.uploaded == b"sqlite"


def test_http_upload_forbidden_hints_at_sharing(tmp_path: Path) -> None:
    src = tmp_path / "db"
    src.write_bytes(b"sqlite")
    with pytest.raises(BackupUnavailableError, match="shared with the service account"):
        HttpDriveClient(FakeSession(FakeResponse(403))).upload("abc", src)


def test_service_account_key_missing(tmp_path: Path) -> None:
    with pytest.raises(BackupUnavailableError, match="not found"):
        service_account_client(tmp_path / "key.json")


def test_service_account_key_invalid(tmp_path: Path) -> None:
    key = tmp_path / "key.json"
    key.write_text(json.dumps({"type": "service_account"}))
    with pytest.raises(BackupUnavailableError, match="invalid"):
        service_account_client(key)


# --- settings factory ----------------------------------------------------------------------


def test_factory_local_by_default(tmp_path: Path) -> None:
    settings = Settings(backup_source="local", backup_path=tmp_path / "b.fydb")
    with pytest.raises(BackupNotFoundError):
        backup_source_for(settings).fetch()


def test_factory_drive_requires_folder(tmp_path: Path) -> None:
    settings = Settings(backup_source="drive", drive_folder_id="", drive_cache_dir=tmp_path)
    with pytest.raises(BackupUnavailableError, match="CARTOS_DRIVE_FOLDER_ID"):
        backup_source_for(settings).fetch()


def test_factory_drive_reports_missing_key(tmp_path: Path) -> None:
    settings = Settings(
        backup_source="drive",
        drive_folder_id=FOLDER,
        drive_credentials_path=tmp_path / "missing.json",
        drive_cache_dir=tmp_path / "cache",
    )
    with pytest.raises(BackupUnavailableError, match="key not found"):
        backup_source_for(settings).fetch()
