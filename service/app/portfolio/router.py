from fastapi import APIRouter

from .schemas import CreatePortfolio
from .service import new_portfolio

router = APIRouter(prefix="/v1/portfolio")


@router.post(path="")
def create_portfolio(dto: CreatePortfolio):
    portfolio = new_portfolio(dto)
    return portfolio
