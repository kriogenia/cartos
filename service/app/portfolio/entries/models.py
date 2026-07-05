import datetime
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel
from sqlmodel import Field, SQLModel

from app.util import DateField, DecimalField, DecimalOrNoneField, DecimalOrZeroField


class EntryType(StrEnum):
    CHARGE = "CHRG"
    CONTRIBUTION = "CONT"
    VALUE = "VAL"

    def field(self) -> str:
        match self:
            case EntryType.CHARGE:
                return "charge"
            case EntryType.CONTRIBUTION:
                return "contribution"
            case EntryType.VALUE:
                return "amount"


class EntryBase(SQLModel):
    amount: Decimal = DecimalField
    description: str | None = Field(default=None)


class Entry(EntryBase, table=True):
    id: int | None = Field(default=None, primary_key=True)
    date: datetime.date = DateField

    type: EntryType

    portfolio_name: str = Field(foreign_key="portfolio.name")

    def __eq__(self, other) -> bool:
        return type(other) is Entry and self.date == other.date and self.type == other.type


class EntryPublic(EntryBase):
    date: datetime.date = DateField


class EntryCreate(EntryBase):
    pass


class EntryPatch(BaseModel):
    amount: Decimal | None = DecimalOrNoneField
    contribution: Decimal | None = DecimalOrNoneField
    charge: Decimal | None = DecimalOrNoneField

    def to_entries(self) -> list[tuple[EntryType, EntryCreate]]:
        # TODO: instead of ignoring explicit nulls, enforce deletion of the entry
        return [
            (entry, EntryCreate(amount=amount)) for entry in EntryType if (amount := getattr(self, entry.field(), None))
        ]


class Day(BaseModel):
    date: datetime.date
    contribution: Decimal = DecimalOrZeroField
    charge: Decimal = DecimalOrZeroField
    amount: Decimal = DecimalOrZeroField


class Days(BaseModel):
    days: list[Day]
