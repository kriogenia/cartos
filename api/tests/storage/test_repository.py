from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

from sqlalchemy import inspect

from cartos.domain.allocation import AllocationPlan, Step, StepKind
from cartos.domain.plans import (
    AccountPlan,
    CashTerms,
    LoanTerms,
    PlanningSettings,
    ProjectionSettings,
)
from cartos.storage.db import Database
from cartos.storage.repository import PlanRepository

D = Decimal


def test_a_fresh_file_is_created_and_migrated(tmp_path: Path) -> None:
    path = tmp_path / "nested" / "app.db"
    db = Database(path)
    assert path.is_file()
    tables = set(inspect(db.engine).get_table_names())
    expected = {"account_plans", "app_settings", "loan_terms", "cash_terms"}
    assert expected | {"allocation_plans", "allocation_steps", "alembic_version"} <= tables


def test_reopening_an_existing_database_keeps_its_data(tmp_path: Path) -> None:
    path = tmp_path / "app.db"
    with Database(path).session() as session:
        PlanRepository(session).save_plan(AccountPlan(7, annual_return=D("0.04")))
    with Database(path).session() as session:  # migrates again: must be a no-op
        assert PlanRepository(session).plans()[7].annual_return == D("0.04")


def test_plans_round_trip_with_exact_decimals(tmp_path: Path) -> None:
    plan = AccountPlan(
        account_id=2,
        annual_return=D("0.0375"),
        monthly_contribution=D("150.50"),
        target_value=D("25000"),
        target_date=date(2032, 6, 30),
    )
    with Database(tmp_path / "app.db").session() as session:
        repo = PlanRepository(session)
        repo.save_plan(plan)
        assert repo.plans() == {2: plan}


def test_saving_again_updates_and_empty_fields_are_kept_as_none(tmp_path: Path) -> None:
    with Database(tmp_path / "app.db").session() as session:
        repo = PlanRepository(session)
        repo.save_plan(AccountPlan(2, annual_return=D("0.04"), monthly_contribution=D(100)))
        repo.save_plan(AccountPlan(2, annual_return=D("0.05")))
        assert repo.plans()[2] == AccountPlan(2, annual_return=D("0.05"))
        assert len(repo.plans()) == 1


def test_delete_plan(tmp_path: Path) -> None:
    with Database(tmp_path / "app.db").session() as session:
        repo = PlanRepository(session)
        repo.save_plan(AccountPlan(2, annual_return=D("0.04")))
        assert repo.delete_plan(2) is True
        assert repo.delete_plan(2) is False
        assert repo.plans() == {}


def test_settings_default_then_persist(tmp_path: Path) -> None:
    with Database(tmp_path / "app.db").session() as session:
        repo = PlanRepository(session)
        assert repo.settings() == ProjectionSettings()
        custom = ProjectionSettings(
            default_annual_return=D("0.05"),
            scenario_spread=D("0.015"),
            inflation=D("0.025"),
            tax_rate=D("0.19"),
        )
        repo.save_settings(custom)
        assert repo.settings() == custom
        repo.save_settings(ProjectionSettings(tax_rate=D("0.21")))
        assert repo.settings().tax_rate == D("0.21")
        assert repo.settings().default_annual_return == D("0.03")


def test_loan_terms_round_trip_update_and_delete(tmp_path: Path) -> None:
    terms = LoanTerms(
        5,
        annual_rate=D("0.022"),
        monthly_payment=D("598.03"),
        unbonified_rate=D("0.0315"),
        insurance_monthly=D("120.5"),
        maturity_date=date(2032, 12, 12),
    )
    with Database(tmp_path / "app.db").session() as session:
        repo = PlanRepository(session)
        assert repo.loan_terms() == {}
        repo.save_loan_terms(terms)
        assert repo.loan_terms() == {5: terms}
        repo.save_loan_terms(LoanTerms(5, annual_rate=D("0.03")))
        assert repo.loan_terms()[5] == LoanTerms(5, annual_rate=D("0.03"))
        assert repo.delete_loan_terms(5) is True
        assert repo.delete_loan_terms(5) is False
        assert repo.loan_terms() == {}


def test_an_old_database_is_upgraded_to_the_latest_migration(tmp_path: Path) -> None:
    from cartos.storage.db import upgrade

    path = tmp_path / "old.db"
    url = f"sqlite:///{path}"
    from alembic import command
    from alembic.config import Config

    from cartos.storage.db import MIGRATIONS

    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS))
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "0001")  # a database created before loans existed
    with Database(path).session() as session:  # opening it applies 0002
        PlanRepository(session).save_loan_terms(LoanTerms(1, annual_rate=D("0.02")))
        assert PlanRepository(session).loan_terms()[1].annual_rate == D("0.02")
    upgrade(url)  # running it again is a no-op


def test_cash_terms_round_trip_update_and_delete(tmp_path: Path) -> None:
    terms = CashTerms(3, D("0.03"), D("0.025"), date(2026, 12, 12), D("25000"), D("0.19"))
    with Database(tmp_path / "app.db").session() as session:
        repo = PlanRepository(session)
        assert repo.cash_terms() == {}
        repo.save_cash_terms(terms)
        assert repo.cash_terms() == {3: terms}
        repo.save_cash_terms(CashTerms(3, D("0.02")))
        assert repo.cash_terms()[3] == CashTerms(3, D("0.02"))
        assert repo.delete_cash_terms(3) is True and repo.delete_cash_terms(3) is False


def test_allocation_plans_keep_their_steps_in_order(tmp_path: Path) -> None:
    steps = (
        Step(StepKind.FIXED, 5, D("50"), D("12.17")),
        Step(StepKind.MIN_BALANCE, 3, D("6000")),
        Step(StepKind.LOAN, 9, note="Car first: highest rate"),
        Step(StepKind.REST, 2),
    )
    with Database(tmp_path / "app.db").session() as session:
        repo = PlanRepository(session)
        assert repo.allocation_plans() == []
        saved = repo.save_allocation_plan(AllocationPlan("My plan", steps))
        assert saved.id is not None
        assert repo.allocation_plans() == [AllocationPlan("My plan", steps, saved.id)]


def test_saving_a_plan_again_replaces_its_steps_and_other_plans_are_untouched(
    tmp_path: Path,
) -> None:
    with Database(tmp_path / "app.db").session() as session:
        repo = PlanRepository(session)
        first = repo.save_allocation_plan(
            AllocationPlan("A", (Step(StepKind.REST, 1), Step(StepKind.FIXED, 2, D(10))))
        )
        other = repo.save_allocation_plan(AllocationPlan("B", (Step(StepKind.REST, 7),)))
        again = repo.save_allocation_plan(
            AllocationPlan("A renamed", (Step(StepKind.LOAN, 9),), first.id)
        )
        assert again.id == first.id
        plans = {p.id: p for p in repo.allocation_plans()}
        assert plans[first.id] == AllocationPlan("A renamed", (Step(StepKind.LOAN, 9),), first.id)
        assert plans[other.id].steps == (Step(StepKind.REST, 7),)


def test_deleting_a_plan_removes_its_steps_only(tmp_path: Path) -> None:
    with Database(tmp_path / "app.db").session() as session:
        repo = PlanRepository(session)
        a = repo.save_allocation_plan(AllocationPlan("A", (Step(StepKind.REST, 1),)))
        b = repo.save_allocation_plan(AllocationPlan("B", (Step(StepKind.REST, 2),)))
        assert a.id is not None and b.id is not None
        assert repo.delete_allocation_plan(a.id) is True
        assert repo.delete_allocation_plan(a.id) is False
        assert [p.name for p in repo.allocation_plans()] == ["B"]
        assert repo.allocation_plans()[0].steps == (Step(StepKind.REST, 2),)


def test_planning_settings_default_then_persist(tmp_path: Path) -> None:
    with Database(tmp_path / "app.db").session() as session:
        repo = PlanRepository(session)
        assert repo.planning_settings() == PlanningSettings()
        repo.save_planning_settings(PlanningSettings(D("1500.50")))
        assert repo.planning_settings().monthly_surplus == D("1500.50")
        assert repo.settings() == ProjectionSettings()  # the other settings are unaffected


def test_a_database_from_before_taxes_and_bonuses_gets_safe_defaults(tmp_path: Path) -> None:
    import sqlite3

    from alembic import command
    from alembic.config import Config

    from cartos.storage.db import MIGRATIONS

    path = tmp_path / "old.db"
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS))
    config.set_main_option("sqlalchemy.url", f"sqlite:///{path}")
    command.upgrade(config, "0004")
    with sqlite3.connect(path) as raw:
        raw.execute("INSERT INTO cash_terms (account_id, rate) VALUES (3, '0.03')")
        raw.execute("INSERT INTO allocation_plans (id, name) VALUES (1, 'Old')")
        raw.execute(
            "INSERT INTO allocation_steps (plan_id, position, kind, account_id, amount) "
            "VALUES (1, 0, 'fixed', 5, '50')"
        )
    with Database(path).session() as session:  # applies 0005
        repo = PlanRepository(session)
        assert repo.cash_terms()[3].tax_rate == D(0)  # untaxed, as before
        assert repo.allocation_plans()[0].steps == (Step(StepKind.FIXED, 5, D("50"), None),)


def test_mortgage_bonus_config_round_trips_and_is_replaced_whole(tmp_path: Path) -> None:
    from cartos.domain.mortgage_bonus import (
        BonusConfig,
        BonusGroup,
        BonusProduct,
        BonusTerms,
        BundleTier,
    )

    terms = BonusTerms(
        base_rate=D("0.04"),
        bonus_from=date(2027, 2, 1),
        total_cap=D("0.01"),
        group_caps={BonusGroup.INCOME: D("0.005"), BonusGroup.INVESTMENT: D("0.003")},
        bundle_tiers=(BundleTier(D("500.01"), D("0.03")), BundleTier(D("1000.01"), D("0.04"))),
        bundle_min_policies=2,
    )
    products = (
        BonusProduct("Salary", BonusGroup.INCOME, D("0.005"), always=True),
        BonusProduct(
            "Home", BonusGroup.INSURANCE, D("0.002"), D("400.10"), D("150"), min_premium=D(300)
        ),
        BonusProduct(
            "Life",
            BonusGroup.INSURANCE,
            D("0.001"),
            D("423.56"),
            bundled=True,
            renewal=date(2026, 6, 30),
            premiums=((2026, D("423.56")), (2027, D("432.95"))),
        ),
        BonusProduct(
            "Fund",
            BonusGroup.INVESTMENT,
            D("0.001"),
            selected=False,
            account_id=9,
            min_balance=D(10_000),
        ),
    )
    with Database(tmp_path / "app.db").session() as session:
        repo = PlanRepository(session)
        assert repo.bonus_config(3) is None
        saved = repo.save_bonus_config(BonusConfig(3, terms, products))
        assert saved.terms == terms
        assert [replace(p, id=None) for p in saved.products] == list(products)
        assert all(p.id is not None for p in saved.products)

        again = repo.save_bonus_config(BonusConfig(3, terms, products[:1]))
        assert [p.name for p in again.products] == ["Salary"]
        assert repo.delete_bonus_config(3) and repo.bonus_config(3) is None
        assert not repo.delete_bonus_config(3)
