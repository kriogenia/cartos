from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Depends

from app.dependencies import database
from app.internal.database import Database
from app.internal.models.portfolio import Currency, Portfolio
from app.routers.models.request import Portfolio as PortfolioDTO

router = APIRouter()


@router.post("/portfolio")
def create_portfolio(
    dto: PortfolioDTO,
    database: Annotated[Database, Depends(database)],
):
    portfolio = Portfolio(
        name=dto.name, creation_date=dto.creation_date, currency=Currency(dto.currency)
    )

    if dto.amount:
        portfolio.contribute(dto.amount, date=dto.creation_date)

    database.new_portfolio(portfolio)
    return asdict(portfolio)
