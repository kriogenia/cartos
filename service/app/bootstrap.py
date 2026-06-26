import pprint
from datetime import date
from decimal import Decimal

from app.dependencies import create_db_and_tables, engine
from app.portfolio.entries.models import EntryCreate
from app.portfolio.models import Currency, Portfolio
from sqlmodel import Session

create_db_and_tables()


def dto(amount: str, date: date, **kwargs) -> EntryCreate:
    return EntryCreate.model_validate(
        {"amount": Decimal(amount), "date": date, **kwargs}
    )


with Session(engine) as session:
    portfolio = Portfolio(
        name="moderado",
        creation_date=date(2025, 7, 29),
        currency=Currency.EUR,
    )

    portfolio.contribute(dto("5000.00", date(2025, 7, 29)))
    portfolio.set_amount(dto("5005.62", date(2025, 7, 31)))
    portfolio.set_amount(dto("5027.42", date(2025, 8, 31)))
    portfolio.set_amount(dto("5067.26", date(2025, 9, 30)))
    portfolio.charge(dto("8.23", date(2025, 8, 12)))
    portfolio.set_amount(dto("5128.81", date(2025, 10, 31)))
    portfolio.set_amount(dto("5131.23", date(2025, 11, 30)))
    portfolio.contribute(dto("100.00", date(2025, 12, 1)))
    portfolio.charge(dto("8.40", date(2025, 12, 12), description="Anual charge"))
    portfolio.set_amount(dto("5238.90", date(2025, 12, 31)))

    session.add(portfolio)
    session.commit()
    session.refresh(portfolio)

    pprint.pprint(portfolio)
    pprint.pprint(portfolio.entries)
