from pathlib import Path

from fastapi.testclient import TestClient

from cartos.api.deps import get_backup_source
from cartos.ingest.source import LocalFileSource
from cartos.main import create_app
from tests.builders import BANK, EXPENSE, INCOME, INVESTMENT, OPENING, SCHEDULED, BackupBuilder

LETRA = "pos=1.0; type=Letras; nominal=1000; term=6m"
BOND = "pos=2.0; type=Bonos; nominal=2000; term=3y"


def make_client(tmp_path: Path) -> TestClient:
    b = BackupBuilder(tmp_path / "b.fydb")
    bank = b.account("Bank", BANK)
    treasury = b.account("Banco de España", INVESTMENT)
    returns = b.category("Investment", "Investment Return")
    taxes = b.category("Others", "Taxes")

    b.tx(account=bank, kind=OPENING, amount="5000", date="2025-01-01 08:00:00")
    # A Letra bought for 980 (discount 20) that matured with a 2 settlement difference.
    b.transfer(
        sender=bank, receiver=treasury, amount="1000", date="2025-01-10 10:00:00", notes=LETRA
    )
    b.tx(
        account=bank,
        kind=INCOME,
        amount="20",
        date="2025-01-10 10:00:00",
        category=returns,
        notes=LETRA,
    )
    b.transfer(
        sender=treasury, receiver=bank, amount="1000", date="2025-07-10 10:00:00", notes=LETRA
    )
    b.tx(
        account=bank,
        kind=EXPENSE,
        amount="-2",
        date="2025-07-10 10:00:00",
        category=taxes,
        notes=LETRA,
    )
    # A bond still open, with a scheduled coupon and maturity.
    b.transfer(
        sender=bank, receiver=treasury, amount="2000", date="2025-02-01 10:00:00", notes=BOND
    )
    b.tx(
        account=bank,
        kind=INCOME,
        amount="30",
        date="2026-06-30 10:00:00",
        category=returns,
        notes=BOND,
        reminder=SCHEDULED,
    )
    b.transfer(
        sender=treasury,
        receiver=bank,
        amount="2000",
        date="2027-06-30 10:00:00",
        notes=BOND,
        reminder=SCHEDULED,
    )
    # A real row later than everything, so "today" is 2026-03-01.
    b.tx(account=bank, kind=INCOME, amount="1", date="2026-03-01 10:00:00")
    path = b.build()
    app = create_app()
    app.dependency_overrides[get_backup_source] = lambda: LocalFileSource(path)
    return TestClient(app)


def test_treasury_endpoint(tmp_path: Path) -> None:
    body = make_client(tmp_path).get("/treasury").json()
    assert body["as_of"] == "2026-03-01"
    ids = {p["id"]: p for p in body["positions"]}
    assert set(ids) == {"1.0", "2.0"}
    assert ids["1.0"]["matured"] is True and ids["1.0"]["cost"] == "980.00"
    assert ids["2.0"]["matured"] is False and ids["2.0"]["matures"] == "2027-06-30"
    s = body["summary"]
    assert s["outstanding_nominal"] == "2000.00"
    assert s["active"] == 1 and s["matured"] == 1
    assert s["realized_profit"] == "18.00"  # 20 income - 2 settlement difference
    assert s["scheduled_profit"] == "30.00"
    assert [(u["kind"], u["amount"]) for u in body["upcoming"]] == [
        ("coupon", "30.00"),
        ("maturity", "2000.00"),
    ]


def test_overview_reports_net_worth_adjusted_for_the_treasury(tmp_path: Path) -> None:
    client = make_client(tmp_path)
    body = client.get("/overview").json()
    unaccrued = body["treasury_unaccrued_discount"]
    assert unaccrued is not None
    # Bond at par (no discount, no premium) accrues nothing, so the adjustment is zero.
    assert unaccrued == "0.00"
    assert body["adjusted_net_worth"] == body["net_worth"]
    dated = client.get("/overview", params={"as_of": "2025-12-31"}).json()
    assert dated["treasury_unaccrued_discount"] is None and dated["adjusted_net_worth"] is None
