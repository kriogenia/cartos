from datetime import date
from enum import StrEnum

from pydantic import BaseModel, Field

from app.util import ZERO, ADecimal, Percent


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


class Row(BaseModel):
    contribution: ADecimal = Field(default=ZERO)
    fee: ADecimal = Field(default=ZERO)
    value: ADecimal = Field(default=ZERO)
    investment: ADecimal = Field(default=ZERO)
    profit: ADecimal = Field(default=ZERO)
    total_return: Percent = Field(default=ZERO)
    change: ADecimal = Field(default=ZERO)
    period_return: Percent = Field(default=ZERO)
    profit_ytd: ADecimal = Field(default=ZERO)
    return_ytd: Percent = Field(default=ZERO)


class DataRow(Row):
    year: int
    month: int | None = Field(default=None)
    day: int | None = Field(default=None)


class Aggregation(BaseModel):
    mean: Row


class Report(BaseModel):
    periodic_return: Percent
    currency: str
    data: list[DataRow]
    aggregations: Aggregation
