from datetime import date

from fastapi import APIRouter, HTTPException
from sqlmodel import Session

from app.dependencies import SessionDep
from app.portfolio.entries.models import Entry, EntryCreate, EntryPublic, EntryType
from app.portfolio.router import PORTFOLIO_PATH
from app.portfolio.service import get_portfolio

router = APIRouter(prefix=PORTFOLIO_PATH)


def _add_entry(
    type: EntryType,
    portfolio_name: str,
    date: date,
    dto: EntryCreate,
    session: Session,
) -> Entry:
    portfolio = get_portfolio(session, portfolio_name)
    if not portfolio:
        raise HTTPException(status_code=404, detail="Portfolio not found")

    entry = portfolio.add_entry(type, date, dto.amount, dto.description)
    session.commit()
    session.refresh(entry)

    return entry


@router.put(
    path="/amount/{date}",
    response_model=EntryPublic,
    response_model_exclude_none=True,
)
def put_amount(portfolio_name: str, date: date, dto: EntryCreate, session: SessionDep):
    return _add_entry(EntryType.VALUE, portfolio_name, date, dto, session)


@router.put(
    path="/contribution/{date}",
    response_model=EntryPublic,
    response_model_exclude_none=True,
)
def put_contr(portfolio_name: str, date: date, dto: EntryCreate, session: SessionDep):
    return _add_entry(EntryType.CONTRIBUTION, portfolio_name, date, dto, session)


@router.put(
    path="/charge/{date}",
    response_model=EntryPublic,
    response_model_exclude_none=True,
)
def put_charge(portfolio_name: str, date: date, dto: EntryCreate, session: SessionDep):
    return _add_entry(EntryType.CHARGE, portfolio_name, date, dto, session)
