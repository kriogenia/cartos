from pathlib import Path

from fastapi.testclient import TestClient

from cartos.api.deps import get_backup_source
from cartos.ingest.drive import DriveClient, GoogleDriveSource
from cartos.ingest.errors import BackupUnavailableError
from cartos.ingest.source import LocalFileSource
from cartos.main import create_app


def client_for(path: Path) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_backup_source] = lambda: LocalFileSource(path)
    return TestClient(app)


def test_import_returns_summary(backup_path: Path) -> None:
    client = client_for(backup_path)
    response = client.post("/imports")
    assert response.status_code == 200
    body = response.json()
    assert body["transaction_count"] == 11  # 9 real + 2 scheduled legs
    assert body["scheduled_count"] == 2
    assert body["skipped_deleted"] == 1
    assert body["unpaired_transfer_legs"] == 0
    balances = {a["name"]: a["balance"] for a in body["accounts"]}
    assert balances["Fund"] == "509.25"
    assert balances["Mortgage"] == "-99700.00"


def test_latest_requires_an_import(backup_path: Path) -> None:
    client = client_for(backup_path)
    assert client.get("/imports/latest").status_code == 404
    client.post("/imports")
    assert client.get("/imports/latest").status_code == 200


def test_missing_backup_is_404(tmp_path: Path) -> None:
    response = client_for(tmp_path / "nope.fydb").post("/imports")
    assert response.status_code == 404


def test_invalid_backup_is_422(tmp_path: Path) -> None:
    bad = tmp_path / "bad.fydb"
    bad.write_text("not sqlite")
    assert client_for(bad).post("/imports").status_code == 422


def test_unavailable_source_is_503(tmp_path: Path) -> None:
    def offline() -> DriveClient:
        raise BackupUnavailableError("offline")

    app = create_app()
    app.dependency_overrides[get_backup_source] = lambda: GoogleDriveSource(
        offline, "folder", "bluecoins.fydb", tmp_path
    )
    client = TestClient(app)
    assert client.post("/imports").status_code == 503
    assert client.get("/overview").status_code == 503
