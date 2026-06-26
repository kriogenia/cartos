import datetime
from app.errors import NotYetPersisted
from decimal import Decimal
from enum import StrEnum

from sqlmodel import Field, Relationship, SQLModel


def today() -> datetime.date:
    return datetime.datetime.now(datetime.UTC).date()


class Currency(StrEnum):
    EUR = "EUR"


class PortfolioBase(SQLModel):
    name: str = Field(index=True)
    creation_date: datetime.date = Field(default_factory=today)
    currency: Currency


class Portfolio(PortfolioBase, table=True):
    id: int | None = Field(default=None, primary_key=True)

    entries: list["Entry"] = Relationship(back_populates="portfolio")

    def _append_entry(
        self,
        type: "EntryType",
        amount: Decimal,
        date: datetime.date | None = None,
    ):
        if not self.id:
            raise NotYetPersisted

        entry = Entry(
            date=date or today(),
            type=type,
            amount=amount,
            portfolio_id=self.id,
        )

        if entry in self.entries:
            self.entries.remove(entry)
        self.entries.append(entry)

    def contribute(self, amount: Decimal, date: datetime.date | None = None):
        self._append_entry(EntryType.CONTRIBUTION, amount=amount, date=date)


class PortfolioPublic(PortfolioBase):
    id: int


class PortfolioCreate(PortfolioBase):
    amount: Decimal | None = Field(default=None, gt=0)


class EntryType(StrEnum):
    CONTRIBUTION = "CONT"
    VALUE = "VAL"


class Entry(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)

    date: datetime.date = Field(default_factory=today)
    type: EntryType
    amount: Decimal

    portfolio_id: int = Field(foreign_key="portfolio.id")
    portfolio: Portfolio = Relationship(back_populates="entries")

    def __eq__(self, other) -> bool:
        return (
            type(other) is Entry and self.date == other.date and self.type == other.type
        )
