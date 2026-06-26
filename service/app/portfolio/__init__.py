from enum import StrEnum
from decimal import Decimal
from datetime import date, datetime, UTC
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Entry:
    date: date
    amount: Decimal

    def __eq__(self, other):
        if not isinstance(other, Entry):
            return NotImplemented
        return self.date == other.date

    def __hash__(self):
        return hash(self.date)


class Currency(StrEnum):
    EUR = "EUR"


@dataclass
class Portfolio:
    name: str
    creation_date: datetime
    currency: Currency
    contributions: list[Entry] = field(default_factory=list)
    values: list[Entry] = field(default_factory=list)

    @property
    def current_value(self) -> Decimal:
        if self.values:
            return self.values[-1].amount
        return Decimal(0)

    def contribute(self, amount: Decimal, date: date | None = None):
        entry = Entry(date=date or datetime.now(UTC).date(), amount=amount)
        self._append_entry(self.contributions, entry)

    def set_amount(self, amount: Decimal, date: date | None = None):
        entry = Entry(date=date or datetime.now(UTC).date(), amount=amount)
        self._append_entry(self.values, entry)

    def _append_entry(self, lst: list[Entry], entry: Entry):
        if entry in lst:
            lst.remove(entry)
        lst.append(entry)
        lst.sort(key=lambda e: e.date)


if __name__ == "__main__":
    from datetime import timedelta
    from pprint import pprint

    dt = datetime.now(UTC).date()
    portfolio = Portfolio(
        name="Test", creation_date=datetime.now(UTC), currency=Currency.EUR
    )

    portfolio.contribute(Decimal(4000), date=dt)
    portfolio.contribute(Decimal(150), date=dt + timedelta(days=1))
    portfolio.set_amount(Decimal(5183), date=dt + timedelta(days=1))
    portfolio.contribute(Decimal(1000), date=dt - timedelta(days=1))

    pprint(portfolio)
