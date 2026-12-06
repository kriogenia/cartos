from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response

from cartos.api.deps import get_classifier, get_ledger, get_plan_repository
from cartos.api.schemas import (
    AllocationPlanIn,
    CashTermsIn,
    CashTermsOut,
    PlanDefOut,
    PlanningOut,
    PlanningSettingsIn,
    PlanningSettingsOut,
    StepOut,
)
from cartos.domain.allocation import AllocationPlan
from cartos.domain.classification import Classifier
from cartos.domain.ledger import Ledger
from cartos.domain.plans import CashTerms, PlanningSettings
from cartos.services.planning import CASH_KINDS, build_planning, validate_steps
from cartos.settings import Settings, get_settings
from cartos.storage.repository import PlanRepository

router = APIRouter(prefix="/planning", tags=["planning"])

MAX_PLANS = 10


def _plan_def(plan: AllocationPlan, ledger: Ledger) -> PlanDefOut:
    names = {a.id: a.name for a in ledger.accounts}
    assert plan.id is not None
    return PlanDefOut(
        id=plan.id,
        name=plan.name,
        steps=[
            StepOut(
                kind=s.kind.value,
                account_id=s.account_id,
                account_name=names.get(s.account_id, "unknown account"),
                amount=s.amount,
                bonus=s.bonus,
                source_id=s.source_id,
                source_name=None
                if s.source_id is None
                else names.get(s.source_id, "unknown account"),
                start=s.start,
                backup_id=s.backup_id,
                backup_name=None
                if s.backup_id is None
                else names.get(s.backup_id, "unknown account"),
                note=s.note,
            )
            for s in plan.steps
        ],
    )


@router.get("", response_model=PlanningOut)
def planning(
    ledger: Annotated[Ledger, Depends(get_ledger)],
    classifier: Annotated[Classifier, Depends(get_classifier)],
    settings: Annotated[Settings, Depends(get_settings)],
    repo: Annotated[PlanRepository, Depends(get_plan_repository)],
    horizon_years: Annotated[int, Query(ge=1, le=40)] = 10,
) -> PlanningOut:
    """Your allocation plans simulated month by month and compared with each other.

    Every month the surplus first pays the regular payments of all loans, then goes down each
    plan's steps in order. All plans start from today's balances and share the same accounts, so
    their final wealth is comparable. Everything is pre-tax; fund returns are assumptions.
    """
    report = build_planning(
        ledger,
        classifier,
        treasury_accounts=settings.treasury_accounts,
        plans=repo.allocation_plans(),
        cash_terms=repo.cash_terms(),
        fund_plans=repo.plans(),
        loan_terms=repo.loan_terms(),
        settings=repo.planning_settings(),
        projection_settings=repo.settings(),
        horizon_years=horizon_years,
    )
    return PlanningOut.from_report(report)


@router.put("/settings", response_model=PlanningSettingsOut)
def put_settings(
    body: PlanningSettingsIn, repo: Annotated[PlanRepository, Depends(get_plan_repository)]
) -> PlanningSettingsOut:
    """Set the monthly surplus (what is left each month before any loan payment) and/or the
    plan you follow."""
    current = repo.planning_settings()
    surplus = body.monthly_surplus if "monthly_surplus" in body.model_fields_set else None
    surplus = current.monthly_surplus if surplus is None else surplus
    active = current.active_plan_id
    if "active_plan_id" in body.model_fields_set:
        active = body.active_plan_id
        if active is not None and all(p.id != active for p in repo.allocation_plans()):
            raise HTTPException(status_code=422, detail=f"no plan with id {active}")
    repo.save_planning_settings(PlanningSettings(surplus, active))
    return PlanningSettingsOut.from_settings(repo.planning_settings())


@router.put("/cash-terms/{account_id}", response_model=CashTermsOut)
def put_cash_terms(
    account_id: int,
    body: CashTermsIn,
    ledger: Annotated[Ledger, Depends(get_ledger)],
    repo: Annotated[PlanRepository, Depends(get_plan_repository)],
) -> CashTermsOut:
    """Interest on a bank or cash account (rate now, a later rate and its date, a cap)."""
    account = next(
        (a for a in ledger.accounts if a.id == account_id and a.kind in CASH_KINDS), None
    )
    if account is None:
        raise HTTPException(status_code=404, detail=f"no bank or cash account with id {account_id}")
    terms = CashTerms(
        account_id, body.rate, body.next_rate, body.next_rate_date, body.cap, body.tax_rate
    )
    repo.save_cash_terms(terms)
    return CashTermsOut.from_terms(terms, account.name)


@router.delete("/cash-terms/{account_id}", status_code=204)
def delete_cash_terms(
    account_id: int, repo: Annotated[PlanRepository, Depends(get_plan_repository)]
) -> Response:
    repo.delete_cash_terms(account_id)
    return Response(status_code=204)


def _check(
    body: AllocationPlanIn,
    ledger: Ledger,
    settings: Settings,
    repo: PlanRepository,
) -> AllocationPlan:
    plan = body.to_domain()
    problems = validate_steps(ledger, settings.treasury_accounts, repo.loan_terms(), plan.steps)
    if problems:
        raise HTTPException(status_code=422, detail=" ".join(problems))
    return plan


@router.post("/plans", response_model=PlanDefOut, status_code=201)
def create_plan(
    body: AllocationPlanIn,
    ledger: Annotated[Ledger, Depends(get_ledger)],
    settings: Annotated[Settings, Depends(get_settings)],
    repo: Annotated[PlanRepository, Depends(get_plan_repository)],
) -> PlanDefOut:
    """Create an allocation plan: an ordered table of steps."""
    if len(repo.allocation_plans()) >= MAX_PLANS:
        raise HTTPException(status_code=422, detail=f"at most {MAX_PLANS} plans")
    saved = repo.save_allocation_plan(_check(body, ledger, settings, repo))
    return _plan_def(saved, ledger)


@router.put("/plans/{plan_id}", response_model=PlanDefOut)
def update_plan(
    plan_id: int,
    body: AllocationPlanIn,
    ledger: Annotated[Ledger, Depends(get_ledger)],
    settings: Annotated[Settings, Depends(get_settings)],
    repo: Annotated[PlanRepository, Depends(get_plan_repository)],
) -> PlanDefOut:
    """Replace a plan's name and steps."""
    if plan_id not in {p.id for p in repo.allocation_plans()}:
        raise HTTPException(status_code=404, detail=f"no plan with id {plan_id}")
    plan = _check(body, ledger, settings, repo)
    saved = repo.save_allocation_plan(AllocationPlan(plan.name, plan.steps, plan_id))
    return _plan_def(saved, ledger)


@router.delete("/plans/{plan_id}", status_code=204)
def delete_plan(
    plan_id: int, repo: Annotated[PlanRepository, Depends(get_plan_repository)]
) -> Response:
    repo.delete_allocation_plan(plan_id)
    return Response(status_code=204)
