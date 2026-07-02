from sqlite3 import IntegrityError

from fastapi import HTTPException
from sqlmodel import Session

from app.portfolio.models import Portfolio, PortfolioCreate


def get_portfolio(session: Session, name: str) -> Portfolio | None:
    return session.get(Portfolio, name)


def create_portfolio(session: Session, dto: PortfolioCreate) -> Portfolio:
    portfolio = Portfolio.model_validate(dto)
    portfolio.contribute(dto.creation_date, dto.amount)
    portfolio.set_amount(dto.creation_date, dto.amount)

    try:
        session.add(portfolio)
        session.commit()
        session.refresh(portfolio)
    except IntegrityError as ie:
        # TODO: extract custom exception and log
        raise HTTPException(status_code=400, detail="Name already used") from ie

    return portfolio


def delete_portfolio(session: Session, name: str):
    if portfolio := get_portfolio(session, name):
        for entry in portfolio.entries:
            session.delete(entry)
        session.delete(portfolio)
        session.commit()
