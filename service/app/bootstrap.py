import pprint
from datetime import date
from decimal import Decimal

from sqlmodel import Session

from app.dependencies import create_db_and_tables, get_engine
from app.portfolio.models import Currency, Portfolio

create_db_and_tables()


with Session(get_engine()) as session:
    portfolio = Portfolio(name="bootstrap", creation_date=date(2025, 7, 29), currency=Currency.EUR, provider="SomeBank")

    portfolio.contribute(date(2025, 7, 29), Decimal("5000.00"))
    portfolio.set_amount(date(2025, 7, 31), Decimal("5005.62"))
    portfolio.set_amount(date(2025, 8, 31), Decimal("5027.42"))
    portfolio.set_amount(date(2025, 9, 30), Decimal("5067.26"))
    portfolio.charge(date(2025, 10, 12), Decimal("8.23"))
    portfolio.set_amount(date(2025, 10, 31), Decimal("5128.81"))
    portfolio.set_amount(date(2025, 11, 30), Decimal("5131.23"))
    portfolio.contribute(date(2025, 12, 1), Decimal("100.00"))
    portfolio.charge(date(2025, 12, 12), Decimal("8.40"), description="Anual charge")
    portfolio.set_amount(date(2025, 12, 31), Decimal("5238.90"))
    portfolio.contribute(date(2026, 1, 1), Decimal("100.00"))
    portfolio.charge(date(2026, 1, 12), Decimal("11.13"))
    portfolio.set_amount(date(2026, 1, 31), Decimal("5378.48"))
    portfolio.contribute(date(2026, 2, 1), Decimal("100.00"))
    portfolio.set_amount(date(2026, 2, 28), Decimal("5524.59"))
    portfolio.contribute(date(2026, 3, 1), Decimal("150.00"))
    portfolio.contribute(date(2026, 3, 31), Decimal("20"))
    portfolio.set_amount(date(2026, 3, 31), Decimal("5453.88"))

    session.add(portfolio)
    session.commit()
    session.refresh(portfolio)

    pprint.pprint(portfolio)
    pprint.pprint(portfolio.entries)
