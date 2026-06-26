from datetime import date
from decimal import Decimal
from enum import StrEnum

from app.portfolio.entries.models import Entry, EntryCreate, EntryType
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

    def contribute(self, dto: EntryCreate) -> Entry | None:
        return self._append_entry(EntryType.CONTRIBUTION, dto)

    def charge(self, dto: EntryCreate) -> Entry | None:
        return self._append_entry(EntryType.CHARGE, dto)

    def set_amount(self, dto: EntryCreate) -> Entry | None:
        return self._append_entry(EntryType.VALUE, dto)

    def _append_entry(self, type: EntryType, dto: EntryCreate) -> Entry | None:
        old_entry = self.get_entry(dto.date, type)
        if old_entry:
            prev_entry = old_entry.model_copy()
            old_entry.amount = dto.amount
            return prev_entry

        base = {"type": type, "portfolio_name": self.name}
        entry = Entry.model_validate(dto.model_dump() | base)

        self.entries.append(entry)
        return None


class PortfolioPublic(PortfolioBase):
    pass


class PortfolioCreate(PortfolioBase):
    amount: Decimal | None = Field(default=None, gt=0)
