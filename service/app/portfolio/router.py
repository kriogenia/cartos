from fastapi import APIRouter

from app.dependencies import SessionDep

from .schemas import CreatePortfolio
from .service import new_portfolio

router = APIRouter(prefix="/v1/portfolio")


@router.post(path="")
def create_portfolio(dto: CreatePortfolio, session: SessionDep):
    portfolio = new_portfolio(session, dto)
    return portfolio
