from decimal import Decimal
from pathlib import Path

from fastapi.testclient import TestClient

from cartos.api.deps import get_backup_source
from cartos.domain.loans import monthly_payment
from cartos.ingest.source import LocalFileSource
from cartos.main import create_app
from cartos.settings import Settings, get_settings
from tests.builders import BANK, EXPENSE, LOAN, MORTGAGE, OPENING, SCHEDULED, BackupBuilder

D = Decimal


def make_client(tmp_path: Path) -> tuple[TestClient, int, int, int]:
    """A 1,000 loan at 12% (1% a month) with a 100 payment, and a car loan with no payments.

    Real payments: 2026-01-01 (interest 10.00, principal 90.00 -> 910) and 2026-02-01 (interest
    9.10, principal 90.90 -> 819.10). Bluecoins then repeats the first split for four months.
    Returns (client, mortgage id, car loan id, bank id).
    """
    b = BackupBuilder(tmp_path / "b.fydb")
    bank = b.account("Bank", BANK)
    mortgage = b.account("Mortgage", MORTGAGE)
    car = b.account("Car loan", LOAN)
    interest = b.category("Household", "Mortgage")
    b.tx(account=bank, kind=OPENING, amount="5000", date="2025-12-01 08:00:00")
    b.tx(account=mortgage, kind=OPENING, amount="-1000", date="2025-12-01 08:00:00")
    b.tx(account=car, kind=OPENING, amount="-5000", date="2025-12-01 08:00:00")

    def payment(
        day: str, principal: str, interest_amount: str, reminder: int | None = None
    ) -> None:
        link = b.transfer(
            sender=bank,
            receiver=mortgage,
            amount=principal,
            date=f"{day} 09:00:00",
            reminder=reminder,
        )
        b.tx(
            account=bank,
            kind=EXPENSE,
            amount=f"-{interest_amount}",
            date=f"{day} 09:00:00",
            category=interest,
            link=link,
            reminder=reminder,
        )

    payment("2026-01-01", "90.00", "10.00")
    payment("2026-02-01", "90.90", "9.10")
    for month in range(3, 7):
        payment(f"2026-{month:02d}-01", "90.00", "10.00", SCHEDULED)
    path = b.build()
    app = create_app()
    app.dependency_overrides[get_backup_source] = lambda: LocalFileSource(path)
    settings = Settings(app_db_path=tmp_path / "app.db", backup_path=path)
    app.dependency_overrides[get_settings] = lambda: settings
    return TestClient(app), mortgage, car, bank


def loan(body: dict, name: str) -> dict:  # type: ignore[type-arg]
    return next(x for x in body["loans"] if x["name"] == name)


def test_terms_are_inferred_from_the_recorded_payments(tmp_path: Path) -> None:
    client, _, _, _ = make_client(tmp_path)
    m = loan(client.get("/loans").json(), "Mortgage")
    assert m["outstanding"] == "819.10"
    assert D(m["rate"]) == D("0.12") and m["rate_source"] == "bluecoins"
    assert m["payment"] == "100.00" and m["payment_source"] == "schedule"
    assert m["first_payment"] == "2026-03-01"


def test_the_real_amortization_replaces_the_flat_schedule(tmp_path: Path) -> None:
    client, _, _, _ = make_client(tmp_path)
    m = loan(client.get("/loans").json(), "Mortgage")
    base = m["baseline"]
    first, second = base["rows"][:2]
    # 819.10 x 1% = 8.19 interest; the split moves to principal every month.
    assert (first["date"], first["interest"], first["principal"]) == ("2026-03-01", "8.19", "91.81")
    assert first["balance"] == "727.29"
    assert D(second["principal"]) > D(first["principal"])
    assert base["repaid"] is True and base["months"] == 9
    assert base["payoff_date"] == base["rows"][-1]["date"] == "2026-11-01"
    assert D(base["rows"][-1]["balance"]) == 0
    assert D(base["total_paid"]) == D("819.10") + D(base["total_interest"])


def test_warnings_flag_where_bluecoins_disagrees(tmp_path: Path) -> None:
    client, _, _, _ = make_client(tmp_path)
    m = loan(client.get("/loans").json(), "Mortgage")
    assert m["schedule"]["flat_split"] is True and m["schedule"]["payments"] == 4
    assert m["schedule"]["last_date"] == "2026-06-01"
    assert m["schedule"]["principal_total"] == "360.00"
    assert m["schedule"]["unpaid_at_end"] == "459.10"  # 819.10 - 4 x 90
    text = " ".join(m["warnings"])
    assert "repeats the same split" in text and "would repay only 360.00 of the 819.10" in text


def test_extra_monthly_payments_shorten_the_loan_and_compare_with_investing(
    tmp_path: Path,
) -> None:
    client, _, _, _ = make_client(tmp_path)
    m = loan(client.get("/loans", params={"extra_monthly": "100"}).json(), "Mortgage")
    w = m["what_if"]
    assert w["scenario"]["months"] == 5 and w["months_saved"] == 4  # 200 a month instead of 100
    assert D(w["interest_saved"]) > 0 and w["payment_after"] is None
    prepay = m["prepay"]
    assert prepay is not None and D(prepay["budget"]) == D(200)
    assert D(prepay["advantage_of_investing"]) == D(prepay["invest_pot"]) - D(prepay["prepay_pot"])


def test_a_lump_sum_can_lower_the_payment(tmp_path: Path) -> None:
    client, _, _, _ = make_client(tmp_path)
    params = {"lump_sum": "400", "lump_date": "2026-03-15", "lump_lowers_payment": "true"}
    w = loan(client.get("/loans", params=params).json(), "Mortgage")["what_if"]
    assert w["payment_after"] is not None and D(w["payment_after"]) < D(100)
    assert w["scenario"]["months"] >= 8  # the term is kept (about 9 months)
    shorter = loan(
        client.get("/loans", params={"lump_sum": "400", "lump_date": "2026-03-15"}).json(),
        "Mortgage",
    )["what_if"]
    assert shorter["scenario"]["months"] < 9 and shorter["payment_after"] is None


def test_a_loan_without_payments_needs_terms_then_works_with_them(tmp_path: Path) -> None:
    client, _, car, _ = make_client(tmp_path)
    c = loan(client.get("/loans").json(), "Car loan")
    assert c["outstanding"] == "5000.00" and c["baseline"] is None and c["rate"] is None
    assert any("Needs the annual rate" in w for w in c["warnings"])

    saved = client.put(
        f"/loans/{car}/terms", json={"annual_rate": "0.06", "monthly_payment": "500"}
    )
    assert saved.status_code == 200 and saved.json()["monthly_payment"] == "500.00"
    c = loan(client.get("/loans").json(), "Car loan")
    assert c["rate_source"] == "plan" and c["payment_source"] == "plan"
    assert c["baseline"]["months"] == 11  # 5,000 at 0.5% a month, 500 a payment
    assert c["baseline"]["rows"][0]["interest"] == "25.00"
    assert any("assuming the first one next month" in w for w in c["warnings"])


def test_a_rate_that_contradicts_bluecoins_is_flagged(tmp_path: Path) -> None:
    client, mortgage, _, _ = make_client(tmp_path)
    client.put(f"/loans/{mortgage}/terms", json={"annual_rate": "0.05"})
    m = loan(client.get("/loans").json(), "Mortgage")
    assert m["rate_source"] == "plan" and D(m["rate"]) == D("0.05")
    assert any("differs from the 12.0000%" in w for w in m["warnings"])


def test_insurance_break_even(tmp_path: Path) -> None:
    client, mortgage, _, _ = make_client(tmp_path)
    # The bonus (3 points on the balance) starts near 2 a month and the products cost 1.
    client.put(
        f"/loans/{mortgage}/terms",
        json={"unbonified_rate": "0.15", "insurance_monthly": "1"},
    )
    be = loan(client.get("/loans").json(), "Mortgage")["break_even"]
    assert be is not None and be["saving_now"] == "2.05"  # 819.10 x 3% / 12
    assert be["monthly_cost"] == "1.00"
    assert be["first_unprofitable"] is not None and be["first_unprofitable"] > "2026-03-01"
    assert D(be["total_net_until"]) > 0 and len(be["yearly"]) == 1


def test_terms_validation_and_removal(tmp_path: Path) -> None:
    client, mortgage, _, bank = make_client(tmp_path)
    url = f"/loans/{mortgage}/terms"
    assert client.put(url, json={"annual_rate": "0.9"}).status_code == 422
    assert client.put(url, json={"monthly_payment": "0"}).status_code == 422
    assert client.put(url, json={"insurance_monthly": "-1"}).status_code == 422
    assert client.put(f"/loans/{bank}/terms", json={}).status_code == 404
    assert client.put("/loans/999/terms", json={}).status_code == 404
    client.put(url, json={"annual_rate": "0.05"})
    assert client.delete(url).status_code == 204
    m = loan(client.get("/loans").json(), "Mortgage")
    assert m["terms"] is None and m["rate_source"] == "bluecoins"


def test_query_validation(tmp_path: Path) -> None:
    client, _, _, _ = make_client(tmp_path)
    assert client.get("/loans", params={"extra_monthly": "-1"}).status_code == 422
    assert client.get("/loans", params={"lump_sum": "-5"}).status_code == 422
    assert client.get("/loans", params={"invest_return": "0.9"}).status_code == 422


def test_the_payment_of_a_new_loan_is_estimated_from_its_rate_and_maturity(tmp_path: Path) -> None:
    client, _, car, _ = make_client(tmp_path)
    terms = {"annual_rate": "0.06", "maturity_date": "2026-12-12"}
    assert client.put(f"/loans/{car}/terms", json=terms).json()["maturity_date"] == "2026-12-12"
    c = loan(client.get("/loans").json(), "Car loan")
    # Today is 2026-02-01, so payments fall on the 12th: Feb 12 .. Dec 12 2026 = 11 payments.
    assert c["first_payment"] == "2026-02-12"
    assert c["payment_source"] == "estimate"
    assert D(c["payment"]) == monthly_payment(D(5000), D("0.06"), 11)
    base = c["baseline"]
    assert base["months"] == 11 and base["payoff_date"] == "2026-12-12"
    assert base["rows"][0]["date"] == "2026-02-12" and base["rows"][0]["interest"] == "25.00"
    text = " ".join(c["warnings"])
    assert "Estimated monthly payment: 11 payments from 2026-02-12 to 2026-12-12" in text
    assert "assuming the first one next month" not in text


def test_a_known_payment_replaces_the_estimate_and_is_checked_against_the_maturity(
    tmp_path: Path,
) -> None:
    client, _, car, _ = make_client(tmp_path)
    url = f"/loans/{car}/terms"
    client.put(
        url, json={"annual_rate": "0.06", "monthly_payment": "500", "maturity_date": "2026-12-12"}
    )
    c = loan(client.get("/loans").json(), "Car loan")
    assert c["payment_source"] == "plan" and c["baseline"]["payoff_date"] == "2026-12-12"
    assert not any("maturity date" in w for w in c["warnings"])  # consistent: no warning

    client.put(
        url, json={"annual_rate": "0.06", "monthly_payment": "600", "maturity_date": "2026-12-12"}
    )
    c = loan(client.get("/loans").json(), "Car loan")
    assert c["baseline"]["payoff_date"] == "2026-10-12"
    assert any("ends in 2026-10, but its maturity date is 2026-12-12" in w for w in c["warnings"])


def test_a_maturity_in_the_past_gives_no_estimate(tmp_path: Path) -> None:
    client, _, car, _ = make_client(tmp_path)
    client.put(f"/loans/{car}/terms", json={"annual_rate": "0.06", "maturity_date": "2026-01-12"})
    c = loan(client.get("/loans").json(), "Car loan")
    assert c["payment"] is None and c["baseline"] is None
    assert any("Needs the annual rate and the monthly payment" in w for w in c["warnings"])


def test_a_bad_maturity_date_is_rejected(tmp_path: Path) -> None:
    client, _, car, _ = make_client(tmp_path)
    assert client.put(f"/loans/{car}/terms", json={"maturity_date": "tomorrow"}).status_code == 422


def test_history_runs_from_the_first_row_with_cumulative_amounts_paid(tmp_path: Path) -> None:
    client, _, _, _ = make_client(tmp_path)
    m = loan(client.get("/loans").json(), "Mortgage")
    # Opened 2025-12-01, today is 2026-02-01 (latest real row): December, January, February.
    assert [(p["date"], p["balance"]) for p in m["history"]] == [
        ("2025-12-31", "1000.00"),
        ("2026-01-31", "910.00"),
        ("2026-02-01", "819.10"),
    ]
    assert [(p["principal_paid"], p["interest_paid"]) for p in m["history"]] == [
        ("0.00", "0.00"),
        ("90.00", "10.00"),
        ("180.90", "19.10"),
    ]
    # What was borrowed = what is owed now + what has been repaid; interest is on top of it.
    assert (m["original"], m["principal_paid"], m["interest_paid"]) == (
        "1000.00",
        "180.90",
        "19.10",
    )
    car = loan(client.get("/loans").json(), "Car loan")
    assert (car["original"], car["principal_paid"], car["interest_paid"]) == (
        "5000.00",
        "0.00",
        "0.00",
    )
