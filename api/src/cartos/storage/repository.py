"""Read and write the user's plans and projection settings."""

from __future__ import annotations

from dataclasses import fields, replace
from decimal import Decimal

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from cartos.domain.allocation import AllocationPlan, Step, StepKind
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
