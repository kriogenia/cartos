from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from cartos.api.deps import get_classifier, get_ledger
from cartos.api.schemas import FundPerformanceOut, FundSummaryOut
from cartos.domain.classification import Classifier
from cartos.domain.ledger import Ledger
from cartos.domain.periods import Period
from cartos.services.funds import UnknownFundError, fund_performance, fund_summaries
from cartos.settings import Settings, get_settings

router = APIRouter(prefix="/funds", tags=["funds"])


@router.get("", response_model=list[FundSummaryOut])
def list_funds(
    ledger: Annotated[Ledger, Depends(get_ledger)],
    classifier: Annotated[Classifier, Depends(get_classifier)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> list[FundSummaryOut]:
    """Market-valued funds with their totals and returns, largest first."""
    summaries = fund_summaries(ledger, classifier, settings.treasury_accounts)
    return [FundSummaryOut.from_summary(s) for s in summaries]


@router.get("/{fund_id}/performance", response_model=FundPerformanceOut)
def performance(
    fund_id: int,
    ledger: Annotated[Ledger, Depends(get_ledger)],
    classifier: Annotated[Classifier, Depends(get_classifier)],
    settings: Annotated[Settings, Depends(get_settings)],
    period: Annotated[Period, Query(description="Row granularity")] = Period.MONTH,
) -> FundPerformanceOut:
    """Weekly, monthly, quarterly or yearly rows (oldest first) plus the fund's totals."""
    try:
        result = fund_performance(ledger, fund_id, classifier, settings.treasury_accounts, period)
    except UnknownFundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return FundPerformanceOut.from_performance(result)
