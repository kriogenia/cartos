from datetime import date
from decimal import Decimal
from enum import StrEnum

from app.portfolio.entries.models import Entry, EntryType
from app.util import today
from sqlmodel import Field, Relationship, SQLModel


class Currency(StrEnum):
    EUR = "EUR"


class PortfolioBase(SQLModel):
    name: str = Field(index=True, primary_key=True)
    creation_date: date = Field(default_factory=today)
    currency: Currency
    # TODO: entidad


class Portfolio(PortfolioBase, table=True):
    entries: list[Entry] = Relationship()

    def get_entry(self, date: date, type: EntryType) -> Entry | None:
        return next(
            (e for e in self.entries if e.date == date and e.type == type), None
        )

    def contribute(self, amount: Decimal, date: date | None = None) -> Entry | None:
        return self._append_entry(EntryType.CONTRIBUTION, amount=amount, date=date)

    def charge(self, amount: Decimal, date: date | None = None) -> Entry | None:
        return self._append_entry(EntryType.CHARGE, amount=amount, date=date)

    def set_amount(self, amount: Decimal, date: date | None = None) -> Entry | None:
        return self._append_entry(EntryType.VALUE, amount=amount, date=date)

    def _append_entry(
        self,
        type: EntryType,
        amount: Decimal,
        date: date | None = None,
    ) -> Entry | None:
        date = date or today()
        old_entry = self.get_entry(date, type)
        if old_entry:
            prev_entry = old_entry.model_copy()
            old_entry.amount = amount
            return prev_entry

        entry = Entry(date=date, type=type, amount=amount, portfolio_name=self.name)
        self.entries.append(entry)
        return None


class PortfolioPublic(PortfolioBase):
    pass


class PortfolioCreate(PortfolioBase):
    amount: Decimal | None = Field(default=None, gt=0)
