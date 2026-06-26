from app.portfolio.entries.models import EntryCreate
from app.portfolio.models import Portfolio, PortfolioCreate
from sqlmodel import Session


def get_portfolio(session: Session, name: str) -> Portfolio | None:
    return session.get(Portfolio, name)


def create_portfolio(session: Session, dto: PortfolioCreate) -> Portfolio:
    portfolio = Portfolio.model_validate(dto)
    if dto.amount:
        portfolio.contribute(EntryCreate(date=dto.creation_date, amount=dto.amount))

    session.add(portfolio)
    session.commit()
    session.refresh(portfolio)

    return portfolio
