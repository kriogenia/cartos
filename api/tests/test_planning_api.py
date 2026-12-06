from decimal import Decimal
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from cartos.api.deps import get_backup_source
from cartos.ingest.source import LocalFileSource
from cartos.main import create_app
from cartos.settings import Settings, get_settings
from tests.builders import BANK, EXPENSE, INCOME, INVESTMENT, LOAN, OPENING, BackupBuilder

D = Decimal


class World:
    def __init__(self, client: TestClient, ids: dict[str, int]) -> None:
        self.client = client
        self.ids = ids

    def planning(self, **params: Any) -> dict[str, Any]:
        return self.client.get("/planning", params=params).json()  # type: ignore[no-any-return]

    def plan(self, name: str, *steps: dict[str, Any]) -> Any:
        return self.client.post("/planning/plans", json={"name": name, "steps": list(steps)})


def step(kind: str, account_id: int, amount: str | None = None) -> dict[str, Any]:
    return {"kind": kind, "account_id": account_id, "amount": amount}


def make_world(tmp_path: Path, *, saveback: bool = False) -> World:
    """Today is 2027-01-10. Salary 3,000 and spending 1,000 a month (one 5,000 one-off in
    October), so the median monthly leftover is 2,000. Bank A holds 7,900, bank B 500."""
    b = BackupBuilder(tmp_path / "b.fydb")
    bank_a = b.account("Bank A", BANK)
    bank_b = b.account("Bank B", BANK)
    fund = b.account("Fund", INVESTMENT)
    loan = b.account("Car loan", LOAN)
    salary = b.category("Employer", "Salary")
    food = b.category("Household", "Grocery")
    b.tx(account=bank_a, kind=OPENING, amount="1000", date="2026-06-01 08:00:00")
    b.tx(account=bank_b, kind=OPENING, amount="500", date="2026-06-01 08:00:00")
    b.tx(account=fund, kind=OPENING, amount="1000", date="2026-06-01 08:00:00")
    for month in range(7, 13):
        b.tx(
            account=bank_a,
            kind=INCOME,
            amount="3000",
            date=f"2026-{month:02d}-28 09:00:00",
            category=salary,
        )
        spent = "6000" if month == 10 else "1000"  # October has a 5,000 one-off
        b.tx(
            account=bank_a,
            kind=EXPENSE,
            amount=f"-{spent}",
            date=f"2026-{month:02d}-15 09:00:00",
            category=food,
        )
    b.tx(account=loan, kind=OPENING, amount="-5000", date="2026-12-20 08:00:00")
    b.tx(account=bank_a, kind=EXPENSE, amount="-100", date="2027-01-10 09:00:00", category=food)
    if saveback:
        bonus = b.category("Income", "Saveback")
        for month, amount in ((8, "13.00"), (9, "12.00"), (10, "11.00"), (11, "12.00")):
            b.tx(
                account=fund,
                kind=INCOME,
                amount=amount,
                date=f"2026-{month:02d}-05 09:00:00",
                category=bonus,
            )
    path = b.build()
    app = create_app()
    app.dependency_overrides[get_backup_source] = lambda: LocalFileSource(path)
    settings = Settings(app_db_path=tmp_path / "app.db", backup_path=path)
    app.dependency_overrides[get_settings] = lambda: settings
    return World(TestClient(app), {"a": bank_a, "b": bank_b, "fund": fund, "loan": loan})


def prepare(w: World) -> None:
    c, i = w.client, w.ids
    assert c.put("/planning/settings", json={"monthly_surplus": "1000"}).status_code == 200
    terms = {"rate": "0.03", "next_rate": "0.025", "next_rate_date": "2027-02-12", "cap": "25000"}
    assert c.put(f"/planning/cash-terms/{i['b']}", json=terms).status_code == 200
    loan_terms = {"annual_rate": "0.06", "monthly_payment": "500"}
    assert c.put(f"/loans/{i['loan']}/terms", json=loan_terms).status_code == 200


def test_the_surplus_suggestion_is_the_median_before_loan_payments(tmp_path: Path) -> None:
    w = make_world(tmp_path)
    body = w.planning()
    # 2,000 in five months and -3,000 in October: the median ignores the one-off.
    assert body["suggestion"] == {"amount": "2000.00", "months_used": 6}
    assert body["settings"]["monthly_surplus"] == "0.00"
    assert body["as_of"] == "2027-01-10" and body["start"] == "2027-01-01"


def test_accounts_are_offered_with_their_kind_and_balance(tmp_path: Path) -> None:
    w = make_world(tmp_path)
    options = {o["name"]: o for o in w.planning()["options"]}
    assert options["Bank A"]["kind"] == "cash" and options["Bank A"]["balance"] == "7900.00"
    assert options["Fund"]["kind"] == "fund" and options["Fund"]["balance"] == "1000.00"
    assert options["Car loan"]["kind"] == "loan" and options["Car loan"]["balance"] == "5000.00"
    # The loan has no rate or payment yet, so it cannot be planned.
    assert options["Car loan"]["usable"] is False
    assert any("Car loan is left out" in x for x in w.planning()["warnings"])


def test_a_plan_is_simulated_month_by_month(tmp_path: Path) -> None:
    w = make_world(tmp_path)
    prepare(w)
    i = w.ids
    created = w.plan(
        "Mine",
        step("min_balance", i["b"], "3000"),
        step("loan", i["loan"]),
        step("rest", i["fund"]),
    )
    assert created.status_code == 201 and created.json()["steps"][0]["account_name"] == "Bank B"
    body = w.planning()
    assert body["regular_payments"] == [{"name": "Car loan", "payment": "500.00"}]
    (plan,) = body["plans"]
    jan, feb = plan["months"][:2]
    # January: 500 x 3% / 12 = 1.25 interest; the loan is not due yet, so all 1,000 goes to B.
    assert jan["interest_earned"] == "1.25" and jan["regular_payments"] == "0.00"
    assert jan["allocations"] == ["1000.00", "0.00", "0.00"]
    assert jan["balances"][str(i["b"])] == "1501.25"
    # February: the rate falls on the 12th (11 days at 3%, 17 at 2.5%): 3.37 interest.
    # The loan takes its 500 payment first (interest 25.00), leaving 500 for the first step.
    assert feb["interest_earned"] == "3.37"
    assert (feb["regular_payments"], feb["loan_interest"]) == ("500.00", "25.00")
    assert feb["allocations"][0] == "500.00"
    assert plan["summary"]["targets"][0]["reached"] is not None
    assert plan["summary"]["loan_payoffs"][0]["payoff"] is not None


def test_plans_are_ranked_and_measured_against_keeping_the_cash(tmp_path: Path) -> None:
    w = make_world(tmp_path)
    prepare(w)
    i = w.ids
    w.plan("Loan first", step("loan", i["loan"]), step("rest", i["b"]))
    w.plan("Savings only", step("rest", i["b"]))
    body = w.planning()
    by_name = {p["name"]: p["summary"] for p in body["plans"]}
    # The loan costs 6% and the savings account pays 3%: paying the loan off wins.
    assert by_name["Loan first"]["rank"] == 1 and by_name["Savings only"]["rank"] == 2
    assert D(by_name["Loan first"]["delta_vs_best"]) == 0
    assert D(by_name["Savings only"]["delta_vs_best"]) < 0
    assert D(by_name["Loan first"]["loan_interest"]) < D(by_name["Savings only"]["loan_interest"])
    assert D(by_name["Savings only"]["interest_earned"]) > D(
        by_name["Loan first"]["interest_earned"]
    )
    ref = body["reference"]
    assert ref["name"] == "Keep it as cash" and ref["id"] is None
    assert D(by_name["Loan first"]["gain_vs_reference"]) > 0


def test_the_yield_ranking_puts_the_dearest_loan_first(tmp_path: Path) -> None:
    w = make_world(tmp_path)
    prepare(w)
    rows = w.planning()["yields"]
    assert rows[0]["name"] == "Car loan"
    assert rows[0]["rate"] == "0.06" and rows[0]["certain"] is True
    assert rows[-1]["name"] == "Bank A"  # no interest
    bank_b = next(r for r in rows if r["name"] == "Bank B")
    assert (bank_b["rate"], bank_b["next_rate"], bank_b["next_date"], bank_b["cap"]) == (
        "0.03",
        "0.025",
        "2027-02-12",
        "25000.00",
    )
    fund = next(r for r in rows if r["name"] == "Fund")
    assert fund["certain"] is False  # an assumed return, not a guarantee


def test_a_shortfall_is_reported_when_the_surplus_cannot_pay_the_loan(tmp_path: Path) -> None:
    w = make_world(tmp_path)
    prepare(w)
    w.client.put("/planning/settings", json={"monthly_surplus": "300"})
    w.plan("Anything", step("rest", w.ids["b"]))
    (plan,) = w.planning()["plans"]
    assert any("does not cover the regular loan payments" in x for x in plan["warnings"])
    assert plan["months"][1]["shortfall"] == "200.00"


def test_plans_are_validated_when_saved(tmp_path: Path) -> None:
    w = make_world(tmp_path)
    prepare(w)
    i = w.ids
    bad = w.plan("x", step("rest", 999))
    assert bad.status_code == 422 and "Step 1" in bad.json()["detail"]
    assert w.plan("x", step("min_balance", i["b"])).status_code == 422  # no target
    assert w.plan("x", step("fixed", i["fund"], "0")).status_code == 422  # not positive
    assert w.plan("x", step("loan", i["b"])).status_code == 422  # a loan step needs a loan
    assert w.plan("x", step("min_balance", i["loan"], "10")).status_code == 422
    assert w.plan("", step("rest", i["b"])).status_code == 422  # a plan needs a name
    assert (
        w.client.post(
            "/planning/plans", json={"name": "x", "steps": [{"kind": "bogus"}]}
        ).status_code
        == 422
    )
    assert w.planning()["plans"] == []  # nothing was saved


def test_plans_can_be_replaced_and_deleted(tmp_path: Path) -> None:
    w = make_world(tmp_path)
    prepare(w)
    i = w.ids
    plan_id = w.plan("First", step("rest", i["b"])).json()["id"]
    renamed = w.client.put(
        f"/planning/plans/{plan_id}",
        json={"name": "Second", "steps": [step("fixed", i["fund"], "50"), step("rest", i["a"])]},
    )
    assert renamed.status_code == 200 and renamed.json()["name"] == "Second"
    (plan,) = w.planning()["plans"]
    assert plan["id"] == plan_id and [s["kind"] for s in plan["steps"]] == ["fixed", "rest"]
    assert w.client.put("/planning/plans/999", json={"name": "x", "steps": []}).status_code == 404
    assert w.client.delete(f"/planning/plans/{plan_id}").status_code == 204
    assert w.planning()["plans"] == []


def test_at_most_ten_plans(tmp_path: Path) -> None:
    w = make_world(tmp_path)
    for n in range(10):
        assert w.plan(f"Plan {n}", step("rest", w.ids["a"])).status_code == 201
    assert w.plan("One too many", step("rest", w.ids["a"])).status_code == 422


def test_cash_terms_validation_and_removal(tmp_path: Path) -> None:
    w = make_world(tmp_path)
    url = f"/planning/cash-terms/{w.ids['b']}"
    assert w.client.put(url, json={"rate": "0.9"}).status_code == 422
    assert w.client.put(url, json={"rate": "0.03", "next_rate": "0.02"}).status_code == 422
    assert (
        w.client.put(url, json={"rate": "0.03", "next_rate_date": "2027-02-12"}).status_code == 422
    )
    assert (
        w.client.put(f"/planning/cash-terms/{w.ids['fund']}", json={"rate": "0.03"}).status_code
        == 404
    )
    assert w.client.put(url, json={"rate": "0.03"}).status_code == 200
    assert [t["account_name"] for t in w.planning()["cash_terms"]] == ["Bank B"]
    assert w.client.delete(url).status_code == 204
    assert w.planning()["cash_terms"] == []


def test_settings_validation_and_the_horizon(tmp_path: Path) -> None:
    w = make_world(tmp_path)
    assert w.client.put("/planning/settings", json={"monthly_surplus": "-1"}).status_code == 422
    assert w.client.get("/planning", params={"horizon_years": 0}).status_code == 422
    prepare(w)
    w.plan("P", step("rest", w.ids["b"]))
    assert len(w.planning(horizon_years=2)["plans"][0]["months"]) == 24


def test_interest_is_credited_net_of_the_tax_you_enter(tmp_path: Path) -> None:
    w = make_world(tmp_path)
    prepare(w)
    terms = {
        "rate": "0.03",
        "next_rate": "0.025",
        "next_rate_date": "2027-02-12",
        "tax_rate": "0.19",
    }
    assert (
        w.client.put(f"/planning/cash-terms/{w.ids['b']}", json=terms).json()["tax_rate"] == "0.19"
    )
    w.plan("Savings", step("rest", w.ids["b"]))
    body = w.planning()
    # 500 x 3% / 12 = 1.25 gross; 19% tax leaves 1.0125, credited as 1.01.
    assert body["plans"][0]["months"][0]["interest_earned"] == "1.01"
    assert body["cash_terms"][0]["tax_rate"] == "0.19"
    rows = {r["name"]: r for r in body["yields"]}
    bank = rows["Bank B"]
    assert (bank["rate"], bank["net_rate"]) == ("0.03", "0.024300")
    assert (bank["next_rate"], bank["net_next_rate"]) == ("0.025", "0.020250")
    # Ranked by what is kept after tax: the 3% fund now ranks above the taxed 3% account.
    names = [r["name"] for r in body["yields"]]
    assert names.index("Fund") < names.index("Bank B")
    assert rows["Car loan"]["net_rate"] == "0.060000"


def test_the_saveback_a_fund_received_is_offered_as_its_bonus(tmp_path: Path) -> None:
    w = make_world(tmp_path, saveback=True)
    options = {o["name"]: o for o in w.planning()["options"]}
    # 13 + 12 + 11 + 12 over four months with one: 12.00 a month.
    assert options["Fund"]["suggested_bonus"] == "12.00"
    assert options["Bank A"]["suggested_bonus"] is None
    fund_row = next(r for r in w.planning()["yields"] if r["name"] == "Fund")
    assert fund_row["bonus"] == "12.00"
    (tmp_path / "other").mkdir()
    plain = {o["name"]: o for o in make_world(tmp_path / "other").planning()["options"]}
    assert plain["Fund"]["suggested_bonus"] is None


def test_the_bonus_is_earned_only_while_the_step_is_in_the_plan(tmp_path: Path) -> None:
    w = make_world(tmp_path, saveback=True)
    prepare(w)
    i = w.ids
    with_bonus = {"kind": "fixed", "account_id": i["fund"], "amount": "50", "bonus": "12"}
    created = w.client.post(
        "/planning/plans",
        json={"name": "With saveback", "steps": [with_bonus, step("rest", i["a"])]},
    )
    assert created.status_code == 201
    w.plan("Without", step("rest", i["a"]))
    body = w.planning(horizon_years=1)
    by_name = {p["name"]: p for p in body["plans"]}
    mine, other = by_name["With saveback"], by_name["Without"]
    assert mine["steps"][0]["bonus"] == "12.00"
    assert mine["summary"]["bonuses"] == "144.00" and other["summary"]["bonuses"] == "0.00"
    # 50 a month goes to the fund either way out of the surplus; the 144 of bonus is the extra.
    assert D(mine["summary"]["final_wealth"]) - D(other["summary"]["final_wealth"]) > D(144)


def test_a_bonus_on_the_wrong_step_is_rejected(tmp_path: Path) -> None:
    w = make_world(tmp_path)
    prepare(w)
    bad = {"kind": "min_balance", "account_id": w.ids["b"], "amount": "100", "bonus": "5"}
    response = w.client.post("/planning/plans", json={"name": "x", "steps": [bad]})
    assert response.status_code == 422 and "bonus" in response.json()["detail"]
    negative = {"kind": "fixed", "account_id": w.ids["fund"], "amount": "50", "bonus": "-1"}
    assert (
        w.client.post("/planning/plans", json={"name": "x", "steps": [negative]}).status_code == 422
    )


def test_plans_are_ranked_after_tax_on_fund_gains_when_a_rate_is_set(tmp_path: Path) -> None:
    w = make_world(tmp_path)
    prepare(w)
    w.plan("Into the fund", step("rest", w.ids["fund"]))
    before = w.planning()
    pre = before["plans"][0]["summary"]
    assert before["gains_tax_rate"] == "0" and pre["after_tax_wealth"] == pre["final_wealth"]

    settings = {
        "default_annual_return": "0.03",
        "scenario_spread": "0.02",
        "inflation": "0.02",
        "tax_rate": "0.19",
    }
    assert w.client.put("/projections/settings", json=settings).status_code == 200
    after = w.planning()
    taxed = after["plans"][0]["summary"]
    assert after["gains_tax_rate"] == "0.19"
    assert D(taxed["after_tax_wealth"]) < D(taxed["final_wealth"])  # the fund has a gain
    assert D(taxed["final_wealth"]) == D(pre["final_wealth"])  # the simulation itself is unchanged
    # The gain over keeping cash is measured after tax, so it shrinks.
    assert D(taxed["gain_vs_reference"]) < D(pre["gain_vs_reference"])


def transfer(
    source: int, to: int, amount: str | None = None, start: str | None = None
) -> dict[str, Any]:
    return {
        "kind": "transfer",
        "account_id": to,
        "source_id": source,
        "amount": amount,
        "start": start,
    }


def test_selling_a_fund_to_repay_a_loan_pays_tax_and_clears_the_loan_sooner(
    tmp_path: Path,
) -> None:
    w = make_world(tmp_path)
    prepare(w)
    i = w.ids
    taxed = {
        "default_annual_return": "0.03",
        "scenario_spread": "0.02",
        "inflation": "0.02",
        "tax_rate": "0.19",
    }
    assert w.client.put("/projections/settings", json=taxed).status_code == 200
    created = w.plan("Sell the fund", transfer(i["fund"], i["loan"]), step("rest", i["a"]))
    assert created.status_code == 201
    saved = created.json()["steps"][0]
    assert (saved["kind"], saved["source_id"], saved["source_name"]) == (
        "transfer",
        i["fund"],
        "Fund",
    )
    w.plan("Keep the fund", step("rest", i["a"]), step("rest", i["fund"]))
    body = w.planning(horizon_years=3)
    sold = next(p for p in body["plans"] if p["name"] == "Sell the fund")
    kept = next(p for p in body["plans"] if p["name"] == "Keep the fund")
    # The fund grows for the month before it is sold: its gain is taxed at 19%.
    assert D(sold["summary"]["taxes_paid"]) > 0
    first = sold["months"][0]
    assert first["balances"][str(i["fund"])] == "0.00"
    # The proceeds clear the loan sooner (the freed money then sits as 0% cash, so the fund
    # that keeps compounding can still end ahead: the comparison shows that trade-off).
    payoff = {p["name"]: p["summary"]["loan_payoffs"][0]["payoff"] for p in (sold, kept)}
    assert payoff["Sell the fund"] < payoff["Keep the fund"]
    assert kept["summary"]["taxes_paid"] == "0.00"


def test_a_transfer_needs_a_source_that_is_cash_or_a_fund(tmp_path: Path) -> None:
    w = make_world(tmp_path)
    prepare(w)
    i = w.ids
    for bad in (
        transfer(i["loan"], i["a"]),
        transfer(i["a"], i["a"]),
        {"kind": "transfer", "account_id": i["loan"], "amount": None},
    ):
        response = w.client.post("/planning/plans", json={"name": "x", "steps": [bad]})
        assert response.status_code == 422, bad
    ok = w.client.post(
        "/planning/plans",
        json={"name": "later", "steps": [transfer(i["a"], i["fund"], "200", "2027-03-01")]},
    )
    assert ok.status_code == 201 and ok.json()["steps"][0]["start"] == "2027-03-01"


def test_a_fund_shows_its_own_history_next_to_the_assumed_return(tmp_path: Path) -> None:
    w = make_world(tmp_path)
    fund = next(o for o in w.planning()["options"] if o["name"] == "Fund")
    # Under a year of history is too short to annualise, but the length is reported.
    assert fund["history_return"] is None and fund["history_months"] >= 6
    row = next(r for r in w.planning()["yields"] if r["name"] == "Fund")
    assert row["history_months"] == fund["history_months"]


def test_you_choose_the_plan_to_follow_and_deleting_it_clears_the_choice(tmp_path: Path) -> None:
    w = make_world(tmp_path)
    prepare(w)
    first = w.plan("One", step("rest", w.ids["a"])).json()["id"]
    second = w.plan("Two", step("rest", w.ids["fund"])).json()["id"]
    assert w.planning()["settings"]["active_plan_id"] is None
    put = w.client.put("/planning/settings", json={"active_plan_id": second})
    assert put.status_code == 200 and put.json()["active_plan_id"] == second
    # Changing only the surplus keeps the chosen plan; an explicit null clears it.
    again = w.client.put("/planning/settings", json={"monthly_surplus": "900"}).json()
    assert (again["monthly_surplus"], again["active_plan_id"]) == ("900.00", second)
    assert w.client.put("/planning/settings", json={"active_plan_id": 999}).status_code == 422
    assert (
        w.client.put("/planning/settings", json={"active_plan_id": None}).json()["active_plan_id"]
        is None
    )
    w.client.put("/planning/settings", json={"active_plan_id": first})
    assert w.client.delete(f"/planning/plans/{first}").status_code == 204
    assert w.planning()["settings"]["active_plan_id"] is None


def test_an_inflow_with_a_backup_account_round_trips_and_is_ranked_without_the_money(
    tmp_path: Path,
) -> None:
    w = make_world(tmp_path)
    prepare(w)
    i = w.ids

    def inflow(to: int, backup: int | None = None) -> dict[str, Any]:
        return {
            "kind": "inflow",
            "account_id": to,
            "amount": "2000",
            "start": "2027-02-01",
            "backup_id": backup,
        }

    repay = w.plan("Repay with the bonus", inflow(i["loan"], i["b"]))
    assert repay.status_code == 201
    saved = repay.json()["steps"][0]
    assert (saved["backup_id"], saved["backup_name"], saved["start"]) == (
        i["b"],
        "Bank B",
        "2027-02-01",
    )
    w.plan("Keep the bonus", inflow(i["a"]))
    body = w.planning(horizon_years=2)
    mine = next(p for p in body["plans"] if p["name"] == "Repay with the bonus")
    other = next(p for p in body["plans"] if p["name"] == "Keep the bonus")
    assert mine["summary"]["inflows"] == other["summary"]["inflows"] == "2000.00"
    # The 2,000 is more than the loan still owes in February: the rest lands in Bank B.
    february = next(m for m in mine["months"] if m["date"].startswith("2027-02"))
    assert february["inflows"] == "2000.00" and mine["months"][0]["inflows"] == "0.00"
    assert D(february["balances"][str(i["b"])]) > 500
    # Repaying a 6% loan beats holding the cash, so it ranks first.
    assert mine["summary"]["rank"] == 1 and D(mine["summary"]["delta_vs_best"]) == 0


def test_inflow_and_backup_validation(tmp_path: Path) -> None:
    w = make_world(tmp_path)
    prepare(w)
    i = w.ids
    bad = (
        {"kind": "inflow", "account_id": i["a"], "amount": "100"},
        {"kind": "inflow", "account_id": i["a"], "start": "2027-02-01"},
        {
            "kind": "inflow",
            "account_id": i["a"],
            "amount": "100",
            "start": "2027-02-01",
            "backup_id": i["loan"],
        },
        {"kind": "fixed", "account_id": i["a"], "amount": "10", "backup_id": i["b"]},
    )
    for step_body in bad:
        response = w.client.post("/planning/plans", json={"name": "x", "steps": [step_body]})
        assert response.status_code == 422, step_body


def test_steps_keep_a_note_that_does_not_change_the_result(tmp_path: Path) -> None:
    w = make_world(tmp_path)
    prepare(w)
    i = w.ids
    plain = w.plan("Plain", step("min_balance", i["b"], "1000"), step("rest", i["fund"]))
    assert plain.status_code == 201
    noted = w.plan(
        "Noted",
        {**step("min_balance", i["b"], "1000"), "note": "  Emergency fund: 6 months  "},
        {**step("rest", i["fund"]), "note": "   "},
    )
    assert noted.status_code == 201
    assert [s["note"] for s in noted.json()["steps"]] == ["Emergency fund: 6 months", None]

    by_name = {p["name"]: p for p in w.planning()["plans"]}
    assert [s["note"] for s in by_name["Noted"]["steps"]] == ["Emergency fund: 6 months", None]
    assert by_name["Noted"]["months"] == by_name["Plain"]["months"]

    too_long = w.plan("Long", {**step("rest", i["fund"]), "note": "x" * 201})
    assert too_long.status_code == 422
