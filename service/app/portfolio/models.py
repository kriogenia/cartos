from datetime import date
from decimal import Decimal
from enum import StrEnum
from functools import cached_property
from typing import Literal

from app.portfolio.entries.models import Entry, EntryCreate, EntryType
from app.util import today
from pydantic import computed_field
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
    entries: list[Entry] = Field(default_factory=list, exclude=True)

    @computed_field  # type: ignore[misc]
    @cached_property
    def amount(self) -> Decimal | Literal[0]:
        entries = sorted(self.entries, key=lambda e: e.date, reverse=True)
        return next((e.amount for e in entries if e.type == EntryType.VALUE), 0)

    @computed_field  # type: ignore[misc]
    @cached_property
    def contributed(self) -> Decimal:
        return Decimal(
            sum(e.amount for e in self.entries if e.type == EntryType.CONTRIBUTION)
        )

    @computed_field  # type: ignore[misc]
    @property
    def profit(self) -> Decimal:
        return self.amount - self.contributed

    @computed_field
    def profit_percent(self) -> float | None:
        if self.contributed == 0:
            return None
        return round(float(self.profit * 100 / self.contributed), 2)


class PortfolioCreate(PortfolioBase):
    amount: Decimal | None = Field(default=None, gt=0)
