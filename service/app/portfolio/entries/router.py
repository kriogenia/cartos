from datetime import date

from app.dependencies import SessionDep
from app.portfolio.entries.models import EntryCreate, EntryPublic
from app.portfolio.service import get_portfolio
from fastapi import APIRouter, HTTPException

router = APIRouter(prefix="/v1/portfolio/{portfolio_name}")


@router.put(path="/amount/{date}", response_model=EntryPublic)
def post_amount(portfolio_name: str, date: date, dto: EntryCreate, session: SessionDep):
    portfolio = get_portfolio(session, portfolio_name)
    if not portfolio:
        raise HTTPException(status_code=404, detail="Portfolio not found")

    entry = portfolio.set_amount(date, dto.amount, dto.description)
    session.commit()
    session.refresh(entry)

    return entry
