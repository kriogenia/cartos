from datetime import date

from fastapi import APIRouter, HTTPException, status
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


def _remove_entry(type: EntryType, portfolio_name: str, date: date, session: Session):
    portfolio = get_portfolio(session, portfolio_name)
    if not portfolio:
        raise HTTPException(status_code=404, detail="Portfolio not found")

    _ = portfolio.remove_entry(type, date)
    session.commit()


def new_crud(key: str, type: EntryType) -> APIRouter:
    router = APIRouter(prefix=f"/{key}")

    @router.put(path="/{date}", response_model=EntryPublic, response_model_exclude_none=True)
    def put(portfolio_name: str, date: date, dto: EntryCreate, session: SessionDep):
        return _add_entry(type, portfolio_name, date, dto, session)

    @router.delete(path="/{date}", status_code=status.HTTP_204_NO_CONTENT)
    def delete_amount(portfolio_name: str, date: date, session: SessionDep):
        return _remove_entry(type, portfolio_name, date, session)

    return router


router.include_router(new_crud("amount", EntryType.VALUE))
router.include_router(new_crud("contribution", EntryType.CONTRIBUTION))
router.include_router(new_crud("charge", EntryType.CHARGE))
