import datetime
from decimal import Decimal
from enum import StrEnum

from sqlmodel import Field, Relationship, SQLModel


def today() -> datetime.date:
    return datetime.datetime.now(datetime.UTC).date()


class Currency(StrEnum):
    EUR = "EUR"


class PortfolioBase(SQLModel):
    name: str = Field(index=True, primary_key=True)
    creation_date: datetime.date = Field(default_factory=today)
    currency: Currency


class Portfolio(PortfolioBase, table=True):
    entries: list["Entry"] = Relationship(back_populates="portfolio")

    def _append_entry(
        self,
        type: "EntryType",
        amount: Decimal,
        date: datetime.date | None = None,
    ):
        entry = Entry(
            date=date or today(),
            type=type,
            amount=amount,
            portfolio_name=self.name,
        )

        if entry in self.entries:
            self.entries.remove(entry)
        self.entries.append(entry)

    def contribute(self, amount: Decimal, date: datetime.date | None = None):
        self._append_entry(EntryType.CONTRIBUTION, amount=amount, date=date)


class PortfolioPublic(PortfolioBase):
    pass


class PortfolioCreate(PortfolioBase):
    amount: Decimal | None = Field(default=None, gt=0)


class EntryType(StrEnum):
    CONTRIBUTION = "CONT"
    VALUE = "VAL"


class EntryBase(SQLModel):
    date: datetime.date = Field(default_factory=today)
    amount: Decimal


class Entry(EntryBase, table=True):
    id: int | None = Field(default=None, primary_key=True)

    type: EntryType

    portfolio_name: str = Field(foreign_key="portfolio.name")
    portfolio: Portfolio = Relationship(back_populates="entries")

    def __eq__(self, other) -> bool:
        return (
            type(other) is Entry and self.date == other.date and self.type == other.type
        )


class EntryCreate(EntryBase):
    pass
