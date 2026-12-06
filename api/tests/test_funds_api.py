from pathlib import Path

from fastapi.testclient import TestClient

from cartos.api.deps import get_backup_source
from cartos.ingest.source import LocalFileSource
from cartos.main import create_app
from tests.builders import BANK, EXPENSE, INCOME, INVESTMENT, OPENING, BackupBuilder


def make_client(tmp_path: Path) -> tuple[TestClient, int, int]:
    b = BackupBuilder(tmp_path / "b.fydb")
    bank = b.account("Bank", BANK)
    fund = b.account("Fund", INVESTMENT)
    treasury = b.account("Banco de España", INVESTMENT)
    gain = b.category("Investment", "Unrealized Gain")
    saveback = b.category("Income", "Saveback")
    fees = b.category("Others", "Fees")

    b.tx(account=bank, kind=OPENING, amount="5000", date="2026-01-01 08:00:00")
    # January: contribution 100, value 105 (gain 5).
    b.transfer(sender=bank, receiver=fund, amount="100", date="2026-01-05 09:00:00")
    b.tx(account=fund, kind=INCOME, amount="5", date="2026-01-31 12:00:00", category=gain)
    # February: contribution 100, saveback 2, fee 1, adjustment +7 -> value 213 (gain 11).
    b.transfer(sender=bank, receiver=fund, amount="100", date="2026-02-05 09:00:00")
    b.tx(account=fund, kind=INCOME, amount="2", date="2026-02-05 09:00:00", category=saveback)
    b.tx(account=fund, kind=EXPENSE, amount="-1", date="2026-02-20 09:00:00", category=fees)
    b.tx(account=fund, kind=INCOME, amount="7", date="2026-02-28 12:00:00", category=gain)
    # Treasury positions are not market funds.
    b.transfer(sender=bank, receiver=treasury, amount="1000", date="2026-02-10 09:00:00")

    app = create_app()
    path = b.build()
    app.dependency_overrides[get_backup_source] = lambda: LocalFileSource(path)
    return TestClient(app), fund, treasury


def test_lists_funds_without_treasury(tmp_path: Path) -> None:
    client, fund, _ = make_client(tmp_path)
    body = client.get("/funds").json()
    assert [f["name"] for f in body] == ["Fund"]
    f = body[0]
    assert f["id"] == fund
    assert (f["value"], f["contributions"], f["saveback"], f["fees"]) == (
        "213.00",
        "200.00",
        "2.00",
        "1.00",
    )
    assert (f["market_gain"], f["investor_gain"]) == ("11.00", "13.00")
    assert f["months"] == 2
    assert f["market_return"] == "0.054455"  # 11 / 202
    assert f["investor_return"] == "0.065000"  # 13 / 200


def test_monthly_performance_rows(tmp_path: Path) -> None:
    client, fund, _ = make_client(tmp_path)
    body = client.get(f"/funds/{fund}/performance").json()
    assert body["period"] == "month"
    jan, feb = body["rows"]
    assert (jan["label"], jan["value"], jan["market_gain"]) == ("2026-01", "105.00", "5.00")
    assert jan["period_return"] == "0.050000"
    assert (feb["label"], feb["value"], feb["fees"], feb["saveback"]) == (
        "2026-02",
        "213.00",
        "1.00",
        "2.00",
    )
    assert feb["gain_change"] == "6.00"
    # 102 deposited on Feb 5 was invested 24 of 28 days: capital = 105 + 102 * 24/28.
    assert feb["period_return"] == "0.031180"  # 6 / 192.43
    assert feb["partial"] is False


def test_quarterly_rows_roll_months_up(tmp_path: Path) -> None:
    client, fund, _ = make_client(tmp_path)
    rows = client.get(f"/funds/{fund}/performance", params={"period": "quarter"}).json()["rows"]
    assert [r["label"] for r in rows] == ["2026-Q1"]
    assert rows[0]["months"] == 2
    assert rows[0]["contributions"] == "200.00"
    assert rows[0]["period_return"] == "0.082739"  # 1.05 * 1.031180 - 1


def test_weekly_rows_are_iso_weeks_built_from_the_transactions(tmp_path: Path) -> None:
    client, fund, _ = make_client(tmp_path)
    body = client.get(f"/funds/{fund}/performance", params={"period": "week"}).json()
    rows = {r["label"]: r for r in body["rows"]}
    # First deposit Monday 2026-01-05 (W02); last transaction Saturday 2026-02-28 (W09).
    assert list(rows) == [f"2026-W{w:02d}" for w in range(2, 10)]
    assert rows["2026-W02"]["period_start"] == "2026-01-05"
    assert rows["2026-W05"]["period_return"] == "0.050000"  # +5 on 100
    # Thursday deposit of 102 invested 4 of 7 days; no market move that week.
    assert rows["2026-W06"]["contributions"] == "100.00" and rows["2026-W06"]["saveback"] == "2.00"
    assert rows["2026-W06"]["period_return"] == "0.000000"
    assert rows["2026-W08"]["period_return"] == "-0.004831"  # fee -1 on 207
    last = rows["2026-W09"]
    assert last["partial"] is True and last["months"] == 0
    assert (last["value"], last["period_return"]) == ("213.00", "0.033981")  # +7 on 206
    assert last["ytd_gain"] == "11.00"
    # The summary stays monthly.
    assert body["summary"]["months"] == 2


def test_unknown_or_treasury_fund_is_404(tmp_path: Path) -> None:
    client, _, treasury = make_client(tmp_path)
    assert client.get(f"/funds/{treasury}/performance").status_code == 404
    assert client.get("/funds/999/performance").status_code == 404


def test_bad_period_is_422(tmp_path: Path) -> None:
    client, fund, _ = make_client(tmp_path)
    assert client.get(f"/funds/{fund}/performance", params={"period": "day"}).status_code == 422


def test_all_funds_pools_every_fund_and_ignores_transfers_between_them(tmp_path: Path) -> None:
    b = BackupBuilder(tmp_path / "pooled.fydb")
    bank = b.account("Bank", BANK)
    one = b.account("One", INVESTMENT)
    two = b.account("Two", INVESTMENT)
    gain = b.category("Investment", "Unrealized Gain")
    b.tx(account=bank, kind=OPENING, amount="5000", date="2026-01-01 08:00:00")
    b.transfer(sender=bank, receiver=one, amount="100", date="2026-01-05 09:00:00")
    b.transfer(sender=bank, receiver=two, amount="300", date="2026-01-05 09:00:00")
    b.tx(account=one, kind=INCOME, amount="10", date="2026-01-31 12:00:00", category=gain)
    # Moving 50 from One to Two changes neither the total value nor the money put in.
    b.transfer(sender=one, receiver=two, amount="50", date="2026-02-03 09:00:00")
    b.tx(account=two, kind=INCOME, amount="30", date="2026-02-28 12:00:00", category=gain)
    app = create_app()
    path = b.build()
    app.dependency_overrides[get_backup_source] = lambda: LocalFileSource(path)
    client = TestClient(app)

    body = client.get("/funds/0/performance").json()
    summary = body["summary"]
    assert (summary["id"], summary["name"]) == (0, "All funds")
    assert (summary["value"], summary["contributions"]) == ("440.00", "400.00")
    assert summary["market_gain"] == "40.00"
    assert [r["value"] for r in body["rows"]] == ["410.00", "440.00"]
    # The list of funds itself does not include the pseudo fund.
    assert [f["name"] for f in client.get("/funds").json()] == ["Two", "One"]


def test_all_funds_is_unknown_when_there_are_no_funds(tmp_path: Path) -> None:
    b = BackupBuilder(tmp_path / "none.fydb")
    bank = b.account("Bank", BANK)
    b.tx(account=bank, kind=OPENING, amount="10", date="2026-01-01 08:00:00")
    app = create_app()
    path = b.build()
    app.dependency_overrides[get_backup_source] = lambda: LocalFileSource(path)
    assert TestClient(app).get("/funds/0/performance").status_code == 404
