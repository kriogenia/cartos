from app.routers.models.request import Portfolio


class Database:
    portfolios: list[Portfolio]

    def new_portfolio(self, portfolio: Portfolio):
        print(portfolio)
