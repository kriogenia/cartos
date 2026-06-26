import datetime
from decimal import Decimal
from enum import StrEnum

from app.util import today
from sqlmodel import Column, Field, Numeric, SQLModel


class EntryType(StrEnum):
    CHARGE = "CHRG"
    CONTRIBUTION = "CONT"
    VALUE = "VAL"


class EntryBase(SQLModel):
    date: datetime.date = Field(default_factory=today)
    amount: Decimal = Field(sa_column=Column(Numeric(10, 2)), decimal_places=2)
    description: str | None = Field(default=None)


class Entry(EntryBase, table=True):
    id: int | None = Field(default=None, primary_key=True)

    type: EntryType

    portfolio_name: str = Field(foreign_key="portfolio.name")

    def __eq__(self, other) -> bool:
        return (
            type(other) is Entry and self.date == other.date and self.type == other.type
        )


class EntryPublic(EntryBase):
    previous_amount: Decimal | None = Field(default=None)


class EntryCreate(EntryBase):
    pass
