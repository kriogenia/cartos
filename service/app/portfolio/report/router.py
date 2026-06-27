from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from app.dependencies import SessionDep
from app.portfolio.report import service
from app.portfolio.report.models import GetReport, Report
from app.portfolio.router import PORTFOLIO_PATH
from app.portfolio.service import get_portfolio

router = APIRouter(prefix=PORTFOLIO_PATH)


@router.get("/report", response_model=Report, response_model_exclude_none=True)
def get_report(
    portfolio_name: str,
    query: Annotated[GetReport, Query()],
    session: SessionDep,
):
    portfolio = get_portfolio(session, portfolio_name)
    if not portfolio:
        raise HTTPException(status_code=404, detail="Portfolio not found")

    return service.generate_report(portfolio, group_by=query.period)
