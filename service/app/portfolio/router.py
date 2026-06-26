from rich import print
from fastapi import APIRouter

from app.dependencies import SessionDep

from .models import Portfolio, PortfolioCreate, PortfolioPublic

router = APIRouter(prefix="/v1/portfolio")


@router.post(path="", response_model=PortfolioPublic)
def create_portfolio(dto: PortfolioCreate, session: SessionDep):
    portfolio = Portfolio.model_validate(dto)
    session.add(portfolio)
    session.commit()
    session.refresh(portfolio)

    if dto.amount:
        portfolio.contribute(dto.amount, dto.creation_date)
        session.commit()
        session.refresh(portfolio)
        print(portfolio.entries)

    return portfolio
