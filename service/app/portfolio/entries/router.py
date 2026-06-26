from app.dependencies import SessionDep
from app.portfolio.entries.models import EntryCreate, EntryPublic
from app.portfolio.service import get_portfolio
from fastapi import APIRouter, HTTPException

router = APIRouter(prefix="/v1/portfolio/{portfolio_name}")


@router.post(path="/amount", response_model=EntryPublic)
def post_amount(portfolio_name: str, dto: EntryCreate, session: SessionDep):
    portfolio = get_portfolio(session, portfolio_name)
    if not portfolio:
        raise HTTPException(status_code=404, detail="Portfolio not found")

    prev_amount = portfolio.set_amount(amount=dto.amount, date=dto.date)
    session.commit()
    session.refresh(portfolio)

    entry = EntryPublic.model_validate(dto)
    if prev_amount:
        entry.previous_amount = prev_amount.amount

    return entry
