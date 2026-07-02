from datetime import date
from decimal import Decimal
from enum import StrEnum
from functools import cached_property

from pydantic import computed_field
from sqlmodel import Field, Relationship, SQLModel

from app.portfolio.entries.models import Entry, EntryType


class Currency(StrEnum):
    EUR = "EUR"


class PortfolioBase(SQLModel):
    name: str = Field(index=True, primary_key=True)
    creation_date: date = Field(default_factory=date.today)
    currency: Currency
    provider: str = Field(min_length=1)


class Portfolio(PortfolioBase, table=True):
    entries: list[Entry] = Relationship()

    def get_entry(self, date: date, type: EntryType) -> Entry | None:
        return next((e for e in self.entries if e.date == date and e.type == type), None)

    def contribute(self, date: date, amount: Decimal, description: str | None = None) -> Entry:
        return self.add_entry(EntryType.CONTRIBUTION, date, amount, description)

    def charge(self, date: date, amount: Decimal, description: str | None = None) -> Entry:
        return self.add_entry(EntryType.CHARGE, date, amount, description)

    def set_amount(self, date: date, amount: Decimal, description: str | None = None) -> Entry:
        return self.add_entry(EntryType.VALUE, date, amount, description)

    def add_entry(
        self,
        type: EntryType,
        date: date,
        amount: Decimal,
        description: str | None = None,
    ) -> Entry:
        old_entry = self.get_entry(date, type)
        if old_entry:
            old_entry.amount = amount
            return old_entry

        entry = Entry(
            date=date,
            type=type,
            amount=amount,
            description=description,
            portfolio_name=self.name,
        )

        self.entries.append(entry)
        return entry

    def remove_entry(self, type: EntryType, date: date) -> Entry | None:
        if entry := self.get_entry(date, type):
            self.entries.remove(entry)
            return entry
        return None


class PortfolioPublic(PortfolioBase):
    entries: list[Entry] = Field(default_factory=list, exclude=True)

    @computed_field  # type: ignore[misc]
    @cached_property
    def amount(self) -> Decimal:
        entries = sorted(self.entries, key=lambda e: e.date, reverse=True)
        return next(e.amount for e in entries if e.type == EntryType.VALUE)

    @computed_field  # type: ignore[misc]
    @cached_property
    def investment(self) -> Decimal:
        return Decimal(sum(e.amount for e in self.entries if e.type == EntryType.CONTRIBUTION))

    @computed_field  # type: ignore[misc]
    @property
    def profit(self) -> Decimal:
        return self.amount - self.investment

    @computed_field
    def profit_percent(self) -> Decimal:
        result = Decimal(self.profit * 100 / self.investment)
        return round(result, 2)


class PortfolioCreate(PortfolioBase):
    amount: Decimal = Field(gt=0)
