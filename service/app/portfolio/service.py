from sqlmodel import Session

from . import Currency, Portfolio, db
from .schemas import CreatePortfolio


def new_portfolio(session: Session, dto: CreatePortfolio) -> db.Portfolio:
    portfolio = Portfolio(
        name=dto.name,
        creation_date=dto.creation_date,
        currency=Currency(dto.currency),
    )

    if dto.amount:
        portfolio.contribute(dto.amount, date=dto.creation_date)

    db_entry = db.Portfolio(
        name=portfolio.name,
        creation_date=portfolio.creation_date,
        currency=portfolio.currency,
    )

    with session:
        session.add(db_entry)
        session.commit()
        session.refresh(db_entry)

    return db_entry
