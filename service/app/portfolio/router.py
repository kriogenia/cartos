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
    return portfolio
