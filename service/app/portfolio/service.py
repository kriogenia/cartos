from app.portfolio.models import Portfolio, PortfolioCreate
from sqlmodel import Session


def get_portfolio(session: Session, name: str) -> Portfolio | None:
    return session.get(Portfolio, name)


def create_portfolio(session: Session, dto: PortfolioCreate) -> Portfolio:
    portfolio = Portfolio.model_validate(dto)
    if dto.amount:
        portfolio.contribute(dto.amount, dto.creation_date)

    session.add(portfolio)
    session.commit()
    session.refresh(portfolio)

    return portfolio
