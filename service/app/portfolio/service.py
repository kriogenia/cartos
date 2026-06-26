from . import Portfolio, Currency
from .schemas import CreatePortfolio


def new_portfolio(dto: CreatePortfolio) -> Portfolio:
    portfolio = Portfolio(
        name=dto.name,
        creation_date=dto.creation_date,
        currency=Currency(dto.currency),
    )

    if dto.amount:
        portfolio.contribute(dto.amount, date=dto.creation_date)

    print(f"Saved to database {portfolio}")

    return portfolio
