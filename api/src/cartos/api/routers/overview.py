from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from cartos.api.deps import get_classifier, get_ledger
from cartos.api.schemas import NetWorthPointOut, OverviewOut
from cartos.domain.classification import Classifier
from cartos.domain.ledger import Ledger
from cartos.services.overview import get_net_worth_history, get_overview
from cartos.services.treasury import get_treasury
from cartos.settings import Settings, get_settings

router = APIRouter(prefix="/overview", tags=["overview"])


@router.get("", response_model=OverviewOut)
def overview(
    ledger: Annotated[Ledger, Depends(get_ledger)],
    classifier: Annotated[Classifier, Depends(get_classifier)],
    settings: Annotated[Settings, Depends(get_settings)],
    as_of: Annotated[date | None, Query(description="Balances up to the end of this day")] = None,
) -> OverviewOut:
    """Net worth, assets vs. liabilities and per-account balances (scheduled rows excluded).

    For the current date it also reports net worth adjusted for the treasury discount that
    Bluecoins counts but has not been earned yet.
    """
    unaccrued = None
    if as_of is None:
        unaccrued = get_treasury(
            ledger, classifier, settings.treasury_accounts
        ).summary.unaccrued_discount
    return OverviewOut.from_overview(get_overview(ledger, as_of), unaccrued)


@router.get("/history", response_model=list[NetWorthPointOut])
def history(
    ledger: Annotated[Ledger, Depends(get_ledger)],
    include_housing: Annotated[
        bool, Query(description="Count the property and its mortgage")
    ] = True,
) -> list[NetWorthPointOut]:
    """Net worth at each month-end (the last point is the latest real transaction date)."""
    points = get_net_worth_history(ledger, include_housing=include_housing)
    return [NetWorthPointOut.from_point(p) for p in points]
