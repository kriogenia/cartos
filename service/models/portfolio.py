from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from decimal import Decimal
from enum import StrEnum


class Event(StrEnum):
    # Signals capital contribution to the portfolio
    CONTRIBUTION = "Contribution"
    # Signals the value of the portfolio on a given day
    VALUE = "Value"


@dataclass(frozen=True)
class Entry:
    date: date
    event: Event
    amount: Decimal

    def __eq__(self, other):
        if not isinstance(other, Entry):
            return NotImplemented
        return (self.date, self.event) == (other.date, other.event)

    def __hash__(self):
        return hash((self.date, self.event))


class Currency(StrEnum):
    EUR = "EUR"


@dataclass
class Portfolio:
    name: str
    creation_date: datetime
    currency: Currency
    entries: list[Entry] = field(default_factory=list)

    @property
    def amount(self) -> Decimal:
        if last := self._last_value():
            return last.amount
        return Decimal(0)

    def _append_entry(self, entry: Entry):
        if entry in self.entries:
            self.entries.remove(entry)
        self.entries.append(entry)
        self.entries.sort(key=lambda e: e.date)

    def _last_value(self) -> Entry | None:
        for entry in reversed(self.entries):
            if entry.event == Event.VALUE:
                return entry
        return None

    def contribute(self, amount: Decimal, date: date | None = None):
        date = date or datetime.now(UTC).date()
        entry = Entry(date=date, event=Event.CONTRIBUTION, amount=amount)

        self._append_entry(entry)
        self.set_amount(self.amount + amount, date=date)

    def set_amount(self, amount: Decimal, date: date | None = None):
        date = date or datetime.now(UTC).date()
        entry = Entry(date=date, event=Event.VALUE, amount=amount)

        self._append_entry(entry)


if __name__ == "__main__":
    from datetime import timedelta

    dt = datetime.now(UTC).date()
    portfolio = Portfolio(
        name="Test", creation_date=datetime.now(UTC), currency=Currency.EUR
    )

    portfolio.contribute(Decimal(5000), date=dt)
    portfolio.contribute(Decimal(150), date=dt + timedelta(days=1))
    portfolio.set_amount(Decimal(5183), date=dt + timedelta(days=1))

    print(portfolio)
