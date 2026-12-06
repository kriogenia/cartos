from decimal import Decimal
from pathlib import Path

from fastapi.testclient import TestClient

from cartos.api.deps import get_backup_source
from cartos.ingest.source import LocalFileSource
from cartos.main import create_app
from cartos.settings import Settings, get_settings
from tests.builders import BANK, INCOME, INVESTMENT, SCHEDULED, BackupBuilder

D = Decimal
FLAT_ZERO = {"annual_return": "0", "monthly_contribution": "50"}
SETTINGS = {
    "default_annual_return": "0.03",
    "scenario_spread": "0.02",
    "inflation": "0.02",
    "tax_rate": "0.9",
}


def make_client(tmp_path: Path) -> tuple[TestClient, int, int]:
    """A fund with 13 months of history: 100 in and a +10 adjustment every month.

    Today (latest real row) is 2026-01-28: value 1,430, own contributions 1,300. A scheduled
    transfer of 100 follows every month from 2026-02 to 2027-12. Returns (client, fund, treasury).
    """
    b = BackupBuilder(tmp_path / "b.fydb")
    bank = b.account("Bank", BANK)
    fund = b.account("Fund", INVESTMENT)
    treasury = b.account("Banco de España", INVESTMENT)
    gain = b.category("Investment", "Unrealized Gain")
    for year, month in [(2025, m) for m in range(1, 13)] + [(2026, 1)]:
        stamp = f"{year}-{month:02d}-05 09:00:00"
        b.transfer(sender=bank, receiver=fund, amount="100", date=stamp)
        b.tx(
            account=fund,
            kind=INCOME,
            amount="10",
            date=f"{year}-{month:02d}-28 12:00:00",
            category=gain,
        )
    for year, month in [(2026, m) for m in range(2, 13)] + [(2027, m) for m in range(1, 13)]:
        b.transfer(
            sender=bank,
            receiver=fund,
            amount="100",
            date=f"{year}-{month:02d}-05 09:00:00",
            reminder=SCHEDULED,
        )
    path = b.build()
    app = create_app()
    app.dependency_overrides[get_backup_source] = lambda: LocalFileSource(path)
    settings = Settings(app_db_path=tmp_path / "app.db", backup_path=path)
    app.dependency_overrides[get_settings] = lambda: settings
    return TestClient(app), fund, treasury


def base(fund: dict, key: str = "value", month: int = 12) -> Decimal:  # type: ignore[type-arg]
    scenario = next(s for s in fund["scenarios"] if s["name"] == "base")
    return D(scenario["points"][month][key])


def test_defaults_use_the_bluecoins_schedule_and_the_default_return(tmp_path: Path) -> None:
    client, fund_id, _ = make_client(tmp_path)
    body = client.get("/projections", params={"horizon_years": 1}).json()
    assert body["as_of"] == "2026-01-28" and body["horizon_years"] == 1
    (fund,) = body["funds"]  # the treasury account is not a fund
    assert fund["id"] == fund_id
    assert (fund["value"], fund["invested"], fund["history_months"]) == ("1430.00", "1300.00", 13)
    assert fund["contribution_source"] == "schedule" and fund["return_is_default"] is True
    assert D(fund["annual_return"]) == D("0.03")
    assert [s["name"] for s in fund["scenarios"]] == ["pessimistic", "base", "optimistic"]
    assert [s["annual_return"] for s in fund["scenarios"]] == ["0.01", "0.03", "0.05"]
    points = fund["scenarios"][1]["points"]
    assert len(points) == 13 and points[0]["date"] == "2026-01-28"
    assert [p["contribution"] for p in points[1:4]] == ["100.00"] * 3  # from the schedule
    assert points[-1]["invested"] == "2500.00"  # 1300 + 12 x 100
    assert body["total"][1]["points"][-1]["value"] == points[-1]["value"]  # one fund = the total


def test_a_plan_overrides_return_and_contribution(tmp_path: Path) -> None:
    client, fund_id, _ = make_client(tmp_path)
    saved = client.put(f"/projections/plans/{fund_id}", json=FLAT_ZERO)
    assert saved.status_code == 200 and saved.json()["monthly_contribution"] == "50.00"
    (fund,) = client.get("/projections", params={"horizon_years": 1}).json()["funds"]
    assert fund["contribution_source"] == "plan" and fund["return_is_default"] is False
    assert base(fund) == D("2030.00")  # 1430 + 12 x 50 at 0% return
    assert base(fund, "invested") == D("1900.00")


def test_values_in_todays_money_and_after_tax(tmp_path: Path) -> None:
    client, fund_id, _ = make_client(tmp_path)
    client.put(
        f"/projections/plans/{fund_id}", json={"annual_return": "0", "monthly_contribution": "50"}
    )
    settings = client.put("/projections/settings", json={**SETTINGS, "tax_rate": "0.20"})
    assert settings.status_code == 200
    (fund,) = client.get("/projections", params={"horizon_years": 1}).json()["funds"]
    last = fund["scenarios"][1]["points"][-1]
    # 2030 nominal; deflated by 2% over exactly one year; tax of 20% on the 130 gain (2030 - 1900).
    assert D(last["real_value"]) == (D(2030) / D("1.02")).quantize(D("0.01"))
    assert D(last["after_tax_value"]) == D(2030) - D("0.20") * D(130)
    first = fund["scenarios"][1]["points"][0]
    assert first["real_value"] == first["value"] == "1430.00"


def test_target_months_and_required_contribution(tmp_path: Path) -> None:
    client, fund_id, _ = make_client(tmp_path)
    client.put(
        f"/projections/plans/{fund_id}",
        json={
            "annual_return": "0",
            "monthly_contribution": "50",
            "target_value": "2030",
            "target_date": "2027-01-31",
        },
    )
    (fund,) = client.get("/projections", params={"horizon_years": 5}).json()["funds"]
    target = fund["target"]
    assert target["target_value"] == "2030.00" and target["target_date"] == "2027-01-31"
    # 0% base reaches 2030 after exactly 12 months.
    months = target["months_to_target"]
    # (+2% a year adds about 30 over the year, less than one 50 contribution, so it is "no
    # later", not "sooner"; a pessimistic -2% needs longer.)
    assert months["base"] == 12 and months["optimistic"] <= 12
    assert months["pessimistic"] is None or months["pessimistic"] > 12
    assert target["required_monthly"] == "50.00"  # (2030 - 1430) / 12 months at 0%


def test_monte_carlo_range_needs_a_year_of_history(tmp_path: Path) -> None:
    client, _, _ = make_client(tmp_path)
    (fund,) = client.get("/projections", params={"horizon_years": 2}).json()["funds"]
    bands = fund["bands"]
    assert len(bands) == 24 and bands[0]["months"] == 1
    assert all(D(b["p10"]) <= D(b["p50"]) <= D(b["p90"]) for b in bands)
    assert fund["observed_annualised_return"] is not None


def test_yearly_roll_forward_follows_the_base_scenario(tmp_path: Path) -> None:
    client, fund_id, _ = make_client(tmp_path)
    client.put(
        f"/projections/plans/{fund_id}", json={"annual_return": "0", "monthly_contribution": "50"}
    )
    (fund,) = client.get("/projections", params={"horizon_years": 2}).json()["funds"]
    rows = {r["year"]: r for r in fund["yearly"]}
    assert set(rows) == {2026, 2027, 2028}
    assert rows[2026]["contributions"] == "550.00"  # Feb-Dec 2026: 11 x 50
    assert (rows[2026]["start_value"], rows[2026]["end_value"]) == ("1430.00", "1980.00")
    assert rows[2027]["contributions"] == "600.00" and rows[2027]["gain"] == "0.00"


def test_plans_are_validated_and_removable(tmp_path: Path) -> None:
    client, fund_id, treasury_id = make_client(tmp_path)
    assert (
        client.put(f"/projections/plans/{fund_id}", json={"annual_return": "0.9"}).status_code
        == 422
    )
    assert (
        client.put(f"/projections/plans/{fund_id}", json={"monthly_contribution": "-5"}).status_code
        == 422
    )
    assert (
        client.put(f"/projections/plans/{fund_id}", json={"target_value": "0"}).status_code == 422
    )
    assert client.put(f"/projections/plans/{treasury_id}", json={}).status_code == 404
    assert client.put("/projections/plans/999", json={}).status_code == 404

    client.put(f"/projections/plans/{fund_id}", json={"annual_return": "0.05"})
    assert client.delete(f"/projections/plans/{fund_id}").status_code == 204
    (fund,) = client.get("/projections", params={"horizon_years": 1}).json()["funds"]
    assert fund["plan"] is None and fund["return_is_default"] is True


def test_settings_are_validated_and_persist(tmp_path: Path) -> None:
    client, _, _ = make_client(tmp_path)
    assert client.get("/projections/settings").json()["inflation"] == "0.02"
    bad = {
        "default_annual_return": "0.03",
        "scenario_spread": "0.02",
        "inflation": "0.02",
        "tax_rate": "0.9",
    }
    assert client.put("/projections/settings", json=bad).status_code == 422
    good = {**bad, "tax_rate": "0.19", "default_annual_return": "0.045"}
    assert client.put("/projections/settings", json=good).json()["tax_rate"] == "0.19"
    assert client.get("/projections/settings").json()["default_annual_return"] == "0.045"
    (fund,) = client.get("/projections", params={"horizon_years": 1}).json()["funds"]
    assert D(fund["annual_return"]) == D("0.045")


def test_horizon_is_bounded(tmp_path: Path) -> None:
    client, _, _ = make_client(tmp_path)
    assert client.get("/projections", params={"horizon_years": 0}).status_code == 422
    assert client.get("/projections", params={"horizon_years": 41}).status_code == 422
