from datetime import date
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, Field


class Period(StrEnum):
    DAY = "day"
    # TODO: WEEKLY = "week"
    MONTH = "month"
    # TODO: QUARTER = "quarter"
    YEAR = "year"

    def idx(self) -> list[str]:
        match self:
            case Period.DAY:
                return ["year", "month", "day"]
            case Period.MONTH:
                return ["year", "month"]
            case Period.YEAR:
                return ["year"]


class GetReport(BaseModel):
    period: Period = Field(default=Period.MONTH)
    # TODO: not yet supported
    start: date | None = Field(default=None)
    end: date | None = Field(default=None)
    limit: int = Field(default=25, lt=50, gt=0)
    offset: int = Field(default=0, ge=0)


ZERO = Decimal(0)


class Profit(BaseModel):
    amount: Decimal = Field(default=ZERO)
    variance: Decimal | None = Field(default=None)
    pct: Decimal | None = Field(default=None)
    variance_pct: Decimal | None = Field(default=None)
    ytd: Decimal = Field(default=ZERO)
    ytd_pct: Decimal = Field(default=ZERO)


class Row(BaseModel):
    contribution: Decimal = Field(default=ZERO)
    charge: Decimal = Field(default=ZERO)
    value: Decimal = Field(default=ZERO)
    investment: Decimal = Field(default=ZERO)
    profit: Profit = Field(default_factory=Profit)


class DataRow(Row):
    year: int
    month: int | None = Field(default=None)
    day: int | None = Field(default=None)


class Aggregation(BaseModel):
    mean: Row


class Report(BaseModel):
    data: list[DataRow]
    aggregations: Aggregation
    currency: str
