"""Read and write the user's plans and projection settings."""

from __future__ import annotations

from dataclasses import fields, replace
from decimal import Decimal

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from cartos.domain.allocation import AllocationPlan, Step, StepKind
from cartos.domain.mortgage_bonus import (
    BonusConfig,
    BonusGroup,
    BonusProduct,
    BonusTerms,
    BundleTier,
)
from cartos.domain.plans import (
    AccountPlan,
    CashTerms,
    LoanTerms,
    PlanningSettings,
    ProjectionSettings,
)
from cartos.storage.models import (
    AccountPlanRow,
    AllocationPlanRow,
    AllocationStepRow,
    BonusBundleTierRow,
    BonusPremiumRow,
    BonusProductRow,
    BonusTermsRow,
    CashTermsRow,
    LoanTermsRow,
    SettingRow,
)


class PlanRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    # --- plans -----------------------------------------------------------------------------
    def plans(self) -> dict[int, AccountPlan]:
        rows = self._session.scalars(select(AccountPlanRow)).all()
        return {
            r.account_id: AccountPlan(
                r.account_id, r.annual_return, r.monthly_contribution, r.target_value, r.target_date
            )
            for r in rows
        }

    def save_plan(self, plan: AccountPlan) -> None:
        row = self._session.get(AccountPlanRow, plan.account_id) or AccountPlanRow(
            account_id=plan.account_id
        )
        row.annual_return = plan.annual_return
        row.monthly_contribution = plan.monthly_contribution
        row.target_value = plan.target_value
        row.target_date = plan.target_date
        self._session.add(row)
        self._session.commit()

    def delete_plan(self, account_id: int) -> bool:
        row = self._session.get(AccountPlanRow, account_id)
        if row is None:
            return False
        self._session.delete(row)
        self._session.commit()
        return True

    # --- loan terms ------------------------------------------------------------------------
    def loan_terms(self) -> dict[int, LoanTerms]:
        rows = self._session.scalars(select(LoanTermsRow)).all()
        return {
            r.account_id: LoanTerms(
                r.account_id,
                r.annual_rate,
                r.monthly_payment,
                r.unbonified_rate,
                r.insurance_monthly,
                r.maturity_date,
            )
            for r in rows
        }

    def save_loan_terms(self, terms: LoanTerms) -> None:
        row = self._session.get(LoanTermsRow, terms.account_id) or LoanTermsRow(
            account_id=terms.account_id
        )
        row.annual_rate = terms.annual_rate
        row.monthly_payment = terms.monthly_payment
        row.unbonified_rate = terms.unbonified_rate
        row.insurance_monthly = terms.insurance_monthly
        row.maturity_date = terms.maturity_date
        self._session.add(row)
        self._session.commit()

    def delete_loan_terms(self, account_id: int) -> bool:
        row = self._session.get(LoanTermsRow, account_id)
        if row is None:
            return False
        self._session.delete(row)
        self._session.commit()
        return True

    # --- cash interest terms -----------------------------------------------------------------
    def cash_terms(self) -> dict[int, CashTerms]:
        rows = self._session.scalars(select(CashTermsRow)).all()
        return {
            r.account_id: CashTerms(
                r.account_id, r.rate, r.next_rate, r.next_rate_date, r.cap, r.tax_rate
            )
            for r in rows
        }

    def save_cash_terms(self, terms: CashTerms) -> None:
        row = self._session.get(CashTermsRow, terms.account_id) or CashTermsRow(
            account_id=terms.account_id, rate=terms.rate
        )
        row.rate = terms.rate
        row.next_rate = terms.next_rate
        row.next_rate_date = terms.next_rate_date
        row.cap = terms.cap
        row.tax_rate = terms.tax_rate
        self._session.add(row)
        self._session.commit()

    def delete_cash_terms(self, account_id: int) -> bool:
        row = self._session.get(CashTermsRow, account_id)
        if row is None:
            return False
        self._session.delete(row)
        self._session.commit()
        return True

    # --- allocation plans ------------------------------------------------------------------
    def allocation_plans(self) -> list[AllocationPlan]:
        plans = self._session.scalars(
            select(AllocationPlanRow).order_by(AllocationPlanRow.id)
        ).all()
        steps = self._session.scalars(
            select(AllocationStepRow).order_by(
                AllocationStepRow.plan_id, AllocationStepRow.position
            )
        ).all()
        by_plan: dict[int, list[Step]] = {}
        for s in steps:
            by_plan.setdefault(s.plan_id, []).append(
                Step(
                    StepKind(s.kind),
                    s.account_id,
                    s.amount,
                    s.bonus,
                    s.source_account_id,
                    s.start_date,
                    s.backup_account_id,
                    s.note,
                )
            )
        return [AllocationPlan(p.name, tuple(by_plan.get(p.id, ())), p.id) for p in plans]

    def save_allocation_plan(self, plan: AllocationPlan) -> AllocationPlan:
        """Insert a plan (``id`` is ``None``) or replace an existing one with the same id."""
        row = self._session.get(AllocationPlanRow, plan.id) if plan.id is not None else None
        if row is None:
            row = AllocationPlanRow(name=plan.name)
            self._session.add(row)
            self._session.flush()
        row.name = plan.name
        self._session.execute(delete(AllocationStepRow).where(AllocationStepRow.plan_id == row.id))
        for position, step in enumerate(plan.steps):
            self._session.add(
                AllocationStepRow(
                    plan_id=row.id,
                    position=position,
                    kind=step.kind.value,
                    account_id=step.account_id,
                    amount=step.amount,
                    bonus=step.bonus,
                    source_account_id=step.source_id,
                    start_date=step.start,
                    backup_account_id=step.backup_id,
                    note=step.note,
                )
            )
        self._session.commit()
        return AllocationPlan(row.name, plan.steps, row.id)

    def delete_allocation_plan(self, plan_id: int) -> bool:
        row = self._session.get(AllocationPlanRow, plan_id)
        if row is None:
            return False
        self._session.execute(delete(AllocationStepRow).where(AllocationStepRow.plan_id == plan_id))
        self._session.delete(row)
        current = self.planning_settings()
        if current.active_plan_id == plan_id:
            self.save_planning_settings(PlanningSettings(current.monthly_surplus, None))
        self._session.commit()
        return True

    # --- planning settings -----------------------------------------------------------------
    def planning_settings(self) -> PlanningSettings:
        surplus = self._session.get(SettingRow, "planning.monthly_surplus")
        active = self._session.get(SettingRow, "planning.active_plan_id")
        return PlanningSettings(
            Decimal(surplus.value) if surplus else Decimal(0),
            int(active.value) if active and active.value else None,
        )

    def save_planning_settings(self, settings: PlanningSettings) -> None:
        row = self._session.get(SettingRow, "planning.monthly_surplus") or SettingRow(
            key="planning.monthly_surplus", value=""
        )
        row.value = str(settings.monthly_surplus)
        self._session.add(row)
        active = self._session.get(SettingRow, "planning.active_plan_id") or SettingRow(
            key="planning.active_plan_id", value=""
        )
        active.value = "" if settings.active_plan_id is None else str(settings.active_plan_id)
        self._session.add(active)
        self._session.commit()

    # --- settings --------------------------------------------------------------------------
    def settings(self) -> ProjectionSettings:
        stored = {r.key: r.value for r in self._session.scalars(select(SettingRow)).all()}
        defaults = ProjectionSettings()
        return replace(
            defaults,
            **{f.name: Decimal(stored[f.name]) for f in fields(defaults) if f.name in stored},
        )

    def save_settings(self, settings: ProjectionSettings) -> None:
        for f in fields(settings):
            row = self._session.get(SettingRow, f.name) or SettingRow(key=f.name, value="")
            row.value = str(getattr(settings, f.name))
            self._session.add(row)
        self._session.commit()

    # --- mortgage bonus --------------------------------------------------------------------
    _CAP_COLUMNS = (
        (BonusGroup.INCOME, "income_cap"),
        (BonusGroup.INSURANCE, "insurance_cap"),
        (BonusGroup.INVESTMENT, "investment_cap"),
    )

    def bonus_config(self, account_id: int) -> BonusConfig | None:
        row = self._session.get(BonusTermsRow, account_id)
        if row is None:
            return None
        caps = {
            group: value
            for group, column in self._CAP_COLUMNS
            if (value := getattr(row, column)) is not None
        }
        products = self._session.scalars(
            select(BonusProductRow)
            .where(BonusProductRow.loan_account_id == account_id)
            .order_by(BonusProductRow.position)
        ).all()
        tiers = self._session.scalars(
            select(BonusBundleTierRow)
            .where(BonusBundleTierRow.loan_account_id == account_id)
            .order_by(BonusBundleTierRow.id)
        ).all()
        premiums: dict[int, list[tuple[int, Decimal]]] = {}
        for pr in self._session.scalars(
            select(BonusPremiumRow)
            .where(BonusPremiumRow.product_id.in_([p.id for p in products]))
            .order_by(BonusPremiumRow.year)
        ):
            premiums.setdefault(pr.product_id, []).append((pr.year, pr.amount))
        return BonusConfig(
            account_id=account_id,
            terms=BonusTerms(
                row.base_rate,
                row.bonus_from,
                row.total_cap,
                caps,
                tuple(BundleTier(t.from_total, t.discount) for t in tiers),
                row.bundle_min_policies,
            ),
            products=tuple(
                BonusProduct(
                    name=p.name,
                    group=BonusGroup(p.bonus_group),
                    points=p.points,
                    annual_cost=p.annual_cost,
                    cost_if_dropped=p.cost_if_dropped,
                    always=p.always,
                    selected=p.selected,
                    min_premium=p.min_premium,
                    account_id=p.account_id,
                    min_balance=p.min_balance,
                    bundled=p.bundled,
                    renewal=p.renewal_date,
                    premiums=tuple(premiums.get(p.id, ())),
                    id=p.id,
                )
                for p in products
            ),
        )

    def save_bonus_config(self, config: BonusConfig) -> BonusConfig:
        """Insert or replace a loan's bonus terms and its whole product list."""
        t = config.terms
        row = self._session.get(BonusTermsRow, config.account_id) or BonusTermsRow(
            account_id=config.account_id
        )
        row.base_rate, row.bonus_from, row.total_cap = t.base_rate, t.bonus_from, t.total_cap
        for group, column in self._CAP_COLUMNS:
            setattr(row, column, t.group_caps.get(group))
        row.bundle_min_policies = t.bundle_min_policies
        self._session.add(row)
        self._session.flush()
        self._delete_bonus_children(config.account_id)
        for tier in t.bundle_tiers:
            self._session.add(
                BonusBundleTierRow(
                    loan_account_id=config.account_id,
                    from_total=tier.from_total,
                    discount=tier.discount,
                )
            )
        for position, p in enumerate(config.products):
            product_row = BonusProductRow(
                loan_account_id=config.account_id,
                position=position,
                name=p.name,
                bonus_group=p.group.value,
                points=p.points,
                annual_cost=p.annual_cost,
                cost_if_dropped=p.cost_if_dropped,
                always=p.always,
                selected=p.selected,
                min_premium=p.min_premium,
                account_id=p.account_id,
                min_balance=p.min_balance,
                bundled=p.bundled,
                renewal_date=p.renewal,
            )
            self._session.add(product_row)
            self._session.flush()
            for year, amount in p.premiums:
                self._session.add(
                    BonusPremiumRow(product_id=product_row.id, year=year, amount=amount)
                )
        self._session.commit()
        saved = self.bonus_config(config.account_id)
        assert saved is not None
        return saved

    def delete_bonus_config(self, account_id: int) -> bool:
        row = self._session.get(BonusTermsRow, account_id)
        if row is None:
            return False
        self._delete_bonus_children(account_id)
        self._session.delete(row)
        self._session.commit()
        return True

    def _delete_bonus_children(self, account_id: int) -> None:
        """Products (with their premium schedules) and bundle tiers of a loan."""
        product_ids = select(BonusProductRow.id).where(
            BonusProductRow.loan_account_id == account_id
        )
        self._session.execute(
            delete(BonusPremiumRow).where(BonusPremiumRow.product_id.in_(product_ids))
        )
        self._session.execute(
            delete(BonusProductRow).where(BonusProductRow.loan_account_id == account_id)
        )
        self._session.execute(
            delete(BonusBundleTierRow).where(BonusBundleTierRow.loan_account_id == account_id)
        )
