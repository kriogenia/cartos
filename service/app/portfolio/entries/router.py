from datetime import date
from itertools import groupby

from fastapi import APIRouter, HTTPException, status
from sqlmodel import Session

from app.dependencies import SessionDep
from app.portfolio.entries.models import Day, Days, Entry, EntryCreate, EntryPatch, EntryPublic, EntryType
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

    if entry := portfolio.remove_entry(type, date):
        session.delete(entry)
    session.commit()


@router.patch("/{date}", response_model=Day)
def patch_day(portfolio_name: str, date: date, dto: EntryPatch, session: SessionDep):
    portfolio = get_portfolio(session, portfolio_name)
    if not portfolio:
        raise HTTPException(status_code=404, detail="Portfolio not found")

    day = Day(date=date)
    for entry_type, entry in dto.to_entries():
        _add_entry(entry_type, portfolio_name, date, entry, session)
        setattr(day, entry_type.field(), entry.amount)
    return day


@router.delete("/{date}", status_code=status.HTTP_204_NO_CONTENT)
def delete_day(portfolio_name: str, date: date, session: SessionDep):
    for entry_type in EntryType:
        _remove_entry(entry_type, portfolio_name, date, session)


@router.get("/days", response_model=Days)
def get_days(portfolio_name: str, session: SessionDep):
    portfolio = get_portfolio(session, portfolio_name)
    if not portfolio:
        raise HTTPException(status_code=404, detail="Portfolio not found")

    days = []
    for day, entries in groupby(portfolio.entries, key=lambda e: e.date):
        day = Day(date=day)
        for entry in entries:
            setattr(day, entry.type.field(), entry.amount)
        days.append(day)

    return Days(days=days)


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
