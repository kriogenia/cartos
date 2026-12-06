from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from cartos.api.deps import get_backup_source
from cartos.domain.loans import monthly_payment
from cartos.domain.mortgage_bonus import LoanState, schedule_with_bonus
from cartos.ingest.source import LocalFileSource
from cartos.main import create_app
from cartos.settings import Settings, get_settings
from tests.builders import (
    BANK,
    EXPENSE,
    INVESTMENT,
    LOAN,
    MORTGAGE,
    OPENING,
    SCHEDULED,
    BackupBuilder,
)

D = Decimal
PAYMENT = monthly_payment(D(12_000), D("0.02"), 120)  # 110.42


def make_client(tmp_path: Path) -> tuple[TestClient, dict[str, int]]:
    """A 12,000 mortgage at 2% (one real payment: interest 20.00), a car loan, a fund worth
    9,000, and insurance premiums in Bluecoins (home 400 a year, health 30 a month)."""
    b = BackupBuilder(tmp_path / "b.fydb")
    bank = b.account("Bank", BANK)
    fund = b.account("Fund", INVESTMENT)
    car = b.account("Car loan", LOAN)
    mortgage = b.account("Mortgage", MORTGAGE)
    interest = b.category("Household", "Mortgage")
    insurance = b.category("Others", "Insurance")
    b.tx(account=bank, kind=OPENING, amount="5000", date="2025-12-01 08:00:00")
    b.tx(account=fund, kind=OPENING, amount="9000", date="2025-12-01 08:00:00")
    b.tx(account=car, kind=OPENING, amount="-3000", date="2025-12-01 08:00:00")
    b.tx(account=mortgage, kind=OPENING, amount="-12000", date="2025-12-01 08:00:00")
    for day, item, amount in (
        ("2025-12-15", "Home", "-400"),
        ("2025-12-20", "Health", "-30"),
        ("2026-01-20", "Health", "-30"),
    ):
        b.tx(
            account=bank,
            kind=EXPENSE,
            amount=amount,
            date=f"{day} 09:00:00",
            category=insurance,
            item=item,
        )

    def pay(day: str, principal: Decimal, interest_amount: str, reminder: int | None) -> None:
        link = b.transfer(
            sender=bank, receiver=mortgage, amount=str(principal), date=day, reminder=reminder
        )
        b.tx(
            account=bank,
            kind=EXPENSE,
            amount=f"-{interest_amount}",
            date=day,
            category=interest,
            link=link,
            reminder=reminder,
        )

    pay("2026-01-01 09:00:00", PAYMENT - D("20.00"), "20.00", None)
    pay("2026-02-01 09:00:00", PAYMENT - D("19.85"), "19.85", SCHEDULED)
    path = b.build()
    app = create_app()
    app.dependency_overrides[get_backup_source] = lambda: LocalFileSource(path)
    settings = Settings(app_db_path=tmp_path / "app.db", backup_path=path)
    app.dependency_overrides[get_settings] = lambda: settings
    return TestClient(app), {"mortgage": mortgage, "car": car, "fund": fund, "bank": bank}


TERMS = {
    "base_rate": "0.04",
    "bonus_from": "2026-04-01",
    "total_cap": "0.01",
    "income_cap": "0.005",
    "insurance_cap": "0.01",
    "investment_cap": "0.003",
}


def products(fund: int) -> list[dict[str, Any]]:
    return [
        {"name": "Salary", "group": "income", "points": "0.005", "always": True},
        {
            "name": "Home",
            "group": "insurance",
            "points": "0.002",
            "annual_cost": "400",
            "cost_if_dropped": "150",
            "min_premium": "300",
        },
        {
            "name": "Health",
            "group": "insurance",
            "points": "0.001",
            "annual_cost": "360",
            "min_premium": "200",
        },
        {
            "name": "Fund",
            "group": "investment",
            "points": "0.001",
            "account_id": fund,
            "min_balance": "10000",
        },
    ]


def test_loans_are_listed_mortgage_first(tmp_path: Path) -> None:
    client, _ = make_client(tmp_path)
    body = client.get("/mortgage-bonus").json()
    assert [(x["name"], x["kind"], x["configured"]) for x in body] == [
        ("Mortgage", "mortgage", False),
        ("Car loan", "loan", False),
    ]


def test_before_any_terms_it_shows_the_loan_and_suggests_insurances(tmp_path: Path) -> None:
    client, ids = make_client(tmp_path)
    body = client.get(f"/mortgage-bonus/{ids['mortgage']}").json()
    assert body["terms"] is None and body["products"] == [] and body["selection"] is None
    assert body["loan"]["balance"] == str(D(12_000) - PAYMENT + D(20))
    assert body["loan"]["current_rate"] == "0.020000"
    assert body["loan"]["next_payment"] == "2026-02-01"
    assert body["loan"]["payments_left"] == 119
    assert [(s["name"], s["last_amount"], s["payments"]) for s in body["suggestions"]] == [
        ("Health", "30.00", 2),
        ("Home", "400.00", 1),
    ]
    assert {a["name"] for a in body["accounts"]} == {"Bank", "Fund"}


def test_saved_terms_price_the_selection_and_the_alternatives(tmp_path: Path) -> None:
    client, ids = make_client(tmp_path)
    saved = client.put(
        f"/mortgage-bonus/{ids['mortgage']}",
        json={"terms": TERMS, "products": products(ids["fund"])},
    )
    assert saved.status_code == 200
    body = saved.json()
    by_name = {p["name"]: p for p in body["products"]}
    assert [p["eligible"] for p in body["products"]] == [True, True, True, False]  # fund < 10,000
    assert body["suggestions"] == []  # both insurances are products now

    sel = body["selection"]
    assert (sel["points"], sel["rate"]) == ("0.008000", "0.032000")  # 0.5 + 0.2 + 0.1
    # Two payments at 2% (Feb, Mar), then the payment recalculated at 3.2% over 117 months.
    state = LoanState(D(body["loan"]["balance"]), D("0.02"), PAYMENT, date(2026, 2, 1), 119)
    plan = schedule_with_bonus(state, D("0.032"), date(2026, 4, 1))
    assert sel["payment"] == str(plan.rows[2].payment)
    assert sel["payoff_date"] == body["loan"]["payoff_date"]
    assert sel["products_monthly"] == "63.33"  # (400 + 360) / 12
    assert sel["monthly_total"] == str(D(sel["payment"]) + D("63.33"))
    assert body["minimum"]["rate"] == "0.035000"
    assert body["minimum"]["products_monthly"] == "12.50"  # the 150 of cover bought elsewhere
    assert body["everything"]["kept"] == [p["id"] for p in body["products"]]

    assert by_name["Fund"]["value"]["points_added"] == "0.000000"
    assert by_name["Salary"]["value"] is None
    # 0.1 points on about 12,000 saves about 12 a year: far less than 360 of health premiums.
    assert D(by_name["Health"]["value"]["value_first_year"]) < -340
    cheapest = body["cheapest"]
    assert by_name["Health"]["id"] not in cheapest["kept"]
    assert D(cheapest["total_to_end"]) <= D(sel["total_to_end"])


def test_a_selection_can_be_tried_without_saving_it(tmp_path: Path) -> None:
    client, ids = make_client(tmp_path)
    url = f"/mortgage-bonus/{ids['mortgage']}"
    body = client.put(url, json={"terms": TERMS, "products": products(ids["fund"])}).json()
    home = next(p["id"] for p in body["products"] if p["name"] == "Home")
    tried = client.get(url, params={"selected": str(home)}).json()
    assert tried["selection"]["rate"] == "0.033000"
    assert client.get(url, params={"selected": ""}).json()["selection"]["rate"] == "0.035000"
    assert client.get(url).json()["selection"]["rate"] == "0.032000"  # still the saved one
    assert client.get(url, params={"selected": "a,b"}).status_code == 422


def test_bad_input_is_rejected_and_terms_can_be_deleted(tmp_path: Path) -> None:
    client, ids = make_client(tmp_path)
    url = f"/mortgage-bonus/{ids['mortgage']}"
    unlinked = [{"name": "Fund", "group": "investment", "points": "0.001", "min_balance": "1"}]
    assert client.put(url, json={"terms": TERMS, "products": unlinked}).status_code == 422
    unknown = [{"name": "Fund", "group": "investment", "points": "0.001", "account_id": 999}]
    assert client.put(url, json={"terms": TERMS, "products": unknown}).status_code == 422
    assert (
        client.put(
            f"/mortgage-bonus/{ids['bank']}", json={"terms": TERMS, "products": []}
        ).status_code
        == 404
    )
    assert client.get(f"/mortgage-bonus/{ids['fund']}").status_code == 404
    assert client.put(url, json={"terms": TERMS, "products": []}).status_code == 200
    assert client.delete(url).status_code == 204
    assert client.delete(url).status_code == 404
    assert client.get(url).json()["terms"] is None


def test_premium_schedules_and_the_bundle_discount_are_priced(tmp_path: Path) -> None:
    client, ids = make_client(tmp_path)
    url = f"/mortgage-bonus/{ids['mortgage']}"
    terms = {
        **TERMS,
        "bundle_tiers": [
            {"from_total": "500.01", "discount": "0.03"},
            {"from_total": "1000.01", "discount": "0.04"},
        ],
        "bundle_min_policies": 2,
    }
    home = {**products(ids["fund"])[1], "bundled": True}
    life = {
        "name": "Life",
        "group": "insurance",
        "points": "0.001",
        "annual_cost": "300",
        "bundled": True,
        "renewal_date": "2026-06-30",
        "premiums": [{"year": 2026, "amount": "300"}, {"year": 2027, "amount": "720"}],
    }
    body = client.put(url, json={"terms": terms, "products": [home, life]}).json()
    assert body["terms"]["bundle_tiers"][1] == {"from_total": "1000.01", "discount": "0.04"}
    saved_life = body["products"][1]
    assert saved_life["bundled"] and saved_life["renewal_date"] == "2026-06-30"
    assert [p["year"] for p in saved_life["premiums"]] == [2026, 2027]
    sel = body["selection"]
    # February 2026: 400 + 300 = 700 bundled earns 3% -> 679 a year.
    assert sel["products_monthly"] == "56.58"
    # From July 2026: 400 + 720 = 1,120 earns 4%.
    assert D(sel["discount_to_end"]) > 0
    first = client.get(url, params={"selected": str(saved_life["id"])}).json()["selection"]
    assert first["discount_to_end"] == "0.00"  # one policy is not a bundle


def test_a_schedule_needs_a_renewal_date_and_unique_years(tmp_path: Path) -> None:
    client, ids = make_client(tmp_path)
    url = f"/mortgage-bonus/{ids['mortgage']}"
    base = {"name": "Life", "group": "insurance", "points": "0.001", "annual_cost": "300"}
    no_date = {**base, "premiums": [{"year": 2026, "amount": "300"}]}
    assert client.put(url, json={"terms": TERMS, "products": [no_date]}).status_code == 422
    twice = {
        **base,
        "renewal_date": "2026-06-30",
        "premiums": [{"year": 2026, "amount": "300"}, {"year": 2026, "amount": "310"}],
    }
    assert client.put(url, json={"terms": TERMS, "products": [twice]}).status_code == 422
