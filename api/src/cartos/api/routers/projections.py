from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response

from cartos.api.deps import get_classifier, get_ledger, get_plan_repository
from cartos.api.schemas import (
    PlanIn,
    PlanOut,
    ProjectionSettingsIn,
    ProjectionSettingsOut,
    ProjectionsOut,
)
from cartos.domain.classification import Classifier
from cartos.domain.ledger import Ledger
from cartos.domain.plans import AccountPlan
from cartos.services.funds import fund_accounts
from cartos.services.projections import build_projections
from cartos.settings import Settings, get_settings
from cartos.storage.repository import PlanRepository

router = APIRouter(prefix="/projections", tags=["projections"])


@router.get("", response_model=ProjectionsOut)
def projections(
    ledger: Annotated[Ledger, Depends(get_ledger)],
    classifier: Annotated[Classifier, Depends(get_classifier)],
    settings: Annotated[Settings, Depends(get_settings)],
    repo: Annotated[PlanRepository, Depends(get_plan_repository)],
    horizon_years: Annotated[int, Query(ge=1, le=40)] = 10,
) -> ProjectionsOut:
    """Per-fund scenarios, targets and (with 12+ months of history) a Monte Carlo range.

    The return is a net annual return you set (default in settings); history is shown only as
    a reference. Contributions come from the plan, or else from the Bluecoins schedule.
    """
    report = build_projections(
        ledger,
        classifier,
        settings.treasury_accounts,
        repo.plans(),
        repo.settings(),
        horizon_years,
    )
    return ProjectionsOut.from_report(report)


@router.get("/settings", response_model=ProjectionSettingsOut)
def get_projection_settings(
    repo: Annotated[PlanRepository, Depends(get_plan_repository)],
) -> ProjectionSettingsOut:
    return ProjectionSettingsOut.from_settings(repo.settings())


@router.put("/settings", response_model=ProjectionSettingsOut)
def put_projection_settings(
    body: ProjectionSettingsIn,
    repo: Annotated[PlanRepository, Depends(get_plan_repository)],
) -> ProjectionSettingsOut:
    repo.save_settings(body.to_domain())
    return ProjectionSettingsOut.from_settings(repo.settings())


@router.put("/plans/{account_id}", response_model=PlanOut)
def put_plan(
    account_id: int,
    body: PlanIn,
    ledger: Annotated[Ledger, Depends(get_ledger)],
    settings: Annotated[Settings, Depends(get_settings)],
    repo: Annotated[PlanRepository, Depends(get_plan_repository)],
) -> PlanOut:
    """Save the plan of a fund (its return assumption, monthly contribution and target)."""
    if account_id not in {a.id for a in fund_accounts(ledger, settings.treasury_accounts)}:
        raise HTTPException(status_code=404, detail=f"no fund with id {account_id}")
    plan = AccountPlan(
        account_id,
        body.annual_return,
        body.monthly_contribution,
        body.target_value,
        body.target_date,
    )
    repo.save_plan(plan)
    return PlanOut.from_plan(plan)


@router.delete("/plans/{account_id}", status_code=204)
def delete_plan(
    account_id: int, repo: Annotated[PlanRepository, Depends(get_plan_repository)]
) -> Response:
    """Forget the plan of a fund: it goes back to the defaults and the Bluecoins schedule."""
    repo.delete_plan(account_id)
    return Response(status_code=204)
