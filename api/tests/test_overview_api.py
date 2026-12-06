from pathlib import Path

from fastapi.testclient import TestClient

from cartos.api.deps import get_backup_source
from cartos.ingest.source import LocalFileSource
from cartos.main import create_app
from tests.builders import BANK, INCOME, MORTGAGE, OPENING, PROPERTY, VIRTUAL, BackupBuilder


def make_client(tmp_path: Path) -> TestClient:
    b = BackupBuilder(tmp_path / "b.fydb")
    bank = b.account("Bank", BANK)
    flat = b.account("Flat", PROPERTY)
    mortgage = b.account("Mortgage", MORTGAGE)
    splitwise = b.account("Splitwise", VIRTUAL)
    b.tx(account=bank, kind=OPENING, amount="1000", date="2026-01-01 10:00:00")
    b.tx(account=flat, kind=OPENING, amount="200000", date="2026-01-01 10:00:00")
    b.tx(account=mortgage, kind=OPENING, amount="-150000", date="2026-01-01 10:00:00")
    b.tx(account=splitwise, kind=INCOME, amount="33", date="2026-02-01 10:00:00")
    b.tx(account=bank, kind=INCOME, amount="500", date="2026-03-01 10:00:00")
    path = b.build()
    app = create_app()
    app.dependency_overrides[get_backup_source] = lambda: LocalFileSource(path)
    return TestClient(app)


def test_overview_imports_on_first_use(tmp_path: Path) -> None:
    response = make_client(tmp_path).get("/overview")
    assert response.status_code == 200
    body = response.json()
    assert body["net_worth"] == "51533.00"
    assert body["assets_total"] == "201533.00"
    assert body["liabilities_total"] == "150000.00"
    assert body["shared_balance"] == "33.00"
    assert [a["name"] for a in body["accounts"]] == ["Flat", "Bank", "Splitwise", "Mortgage"]


def test_overview_as_of_date(tmp_path: Path) -> None:
    body = make_client(tmp_path).get("/overview", params={"as_of": "2026-02-15"}).json()
    assert body["net_worth"] == "51033.00"
    assert body["as_of"].startswith("2026-02-15")


def test_overview_rejects_bad_date(tmp_path: Path) -> None:
    assert make_client(tmp_path).get("/overview", params={"as_of": "nope"}).status_code == 422


def test_overview_without_backup_is_404(tmp_path: Path) -> None:
    app = create_app()
    app.dependency_overrides[get_backup_source] = lambda: LocalFileSource(tmp_path / "x.fydb")
    assert TestClient(app).get("/overview").status_code == 404


def test_history_endpoint_and_housing_toggle(tmp_path: Path) -> None:
    client = make_client(tmp_path)
    full = client.get("/overview/history").json()
    assert [p["date"] for p in full] == ["2026-01-31", "2026-02-28", "2026-03-01"]
    # Splitwise (33) only appears in February.
    assert [p["net_worth"] for p in full] == ["51000.00", "51033.00", "51533.00"]
    assert full[-1]["assets"] == "201533.00" and full[-1]["liabilities"] == "150000.00"
    financial = client.get("/overview/history", params={"include_housing": "false"}).json()
    assert [p["net_worth"] for p in financial] == ["1000.00", "1033.00", "1533.00"]


def test_history_without_backup_is_404(tmp_path: Path) -> None:
    app = create_app()
    app.dependency_overrides[get_backup_source] = lambda: LocalFileSource(tmp_path / "x.fydb")
    assert TestClient(app).get("/overview/history").status_code == 404
