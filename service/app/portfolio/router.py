from fastapi import APIRouter, HTTPException, status

from app.dependencies import SessionDep
from app.portfolio import service
from app.portfolio.models import PortfolioCreate, PortfolioPublic

router = APIRouter(prefix="/v1/portfolio")

PORTFOLIO_PATH = "/v1/portfolio/{portfolio_name}"


@router.get("/{name}", response_model=PortfolioPublic, response_model_exclude_none=True)
def get_portfolio(name: str, session: SessionDep):
    if portfolio := service.get_portfolio(session, name):
        return portfolio
    raise HTTPException(status_code=404, detail="Portfolio not found")


@router.post(
    path="",
    status_code=status.HTTP_201_CREATED,
    response_model=PortfolioPublic,
    response_model_exclude_none=True,
)
def post_portfolio(dto: PortfolioCreate, session: SessionDep):
    return service.create_portfolio(session, dto)


@router.delete(path="", status_code=status.HTTP_204_NO_CONTENT)
def delete_portfolio(name: str, session: SessionDep):
    service.delete_portfolio(session, name)
