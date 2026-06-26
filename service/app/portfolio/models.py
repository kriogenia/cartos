from enum import StrEnum
from sqlmodel import Field, SQLModel

from datetime import date, datetime, UTC


class Currency(StrEnum):
    EUR = "EUR"


class PortfolioBase(SQLModel):
    name: str = Field(index=True)
    creation_date: date = Field(default_factory=lambda: datetime.now(UTC).date())
    currency: Currency


class Portfolio(PortfolioBase, table=True):
    id: int | None = Field(default=None, primary_key=True)


class PortfolioPublic(PortfolioBase):
    id: int


class PortfolioCreate(PortfolioBase):
    amount: int | None = Field(default=None)
