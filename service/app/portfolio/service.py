from app.portfolio.models import Portfolio, PortfolioCreate
from sqlmodel import Session


def get_portfolio(session: Session, name: str) -> Portfolio | None:
    return session.get(Portfolio, name)


def create_portfolio(session: Session, dto: PortfolioCreate) -> Portfolio:
    portfolio = Portfolio.model_validate(dto)
    if dto.amount:
        portfolio.contribute(dto.creation_date, dto.amount)
        portfolio.set_amount(dto.creation_date, dto.amount)

    session.add(portfolio)
    session.commit()
    session.refresh(portfolio)

    return portfolio
