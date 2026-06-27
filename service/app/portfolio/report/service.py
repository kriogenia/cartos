from decimal import Decimal

import pandas as pd

from app.portfolio.entries.models import EntryType
from app.portfolio.models import Portfolio
from app.portfolio.report.models import Period, Report, Row

DF = pd.DataFrame


AMOUNT = "amount"
DATE = "date"
DAY = "day"
INVESTMENT = "investment"
MONTH = "month"
TYPE = "type"
YEAR = "year"


def _to_df(portfolio: Portfolio) -> DF:
    df = DF(e.model_dump(include={DATE, AMOUNT, TYPE}) for e in portfolio.entries)
    df.sort_values(DATE, inplace=True)

    df[DATE] = pd.to_datetime(df[DATE])
    df[YEAR] = df[DATE].dt.year
    df[MONTH] = df[DATE].dt.month
    df[DAY] = df[DATE].dt.day
    return df


def _of_type(df: DF, *types: EntryType) -> DF:
    return df[df[TYPE].isin(types)]


def _sum(df: DF, index: list[str]) -> DF:
    return df.pivot_table(
        index=index, columns=TYPE, values=AMOUNT, aggfunc="sum", fill_value=0
    )


def _last(df: DF, group_by: list[str]) -> DF:
    return df.sort_values(DATE).groupby(group_by).last()[[AMOUNT]]


def generate_report(portfolio: Portfolio, group_by: Period = Period.MONTH) -> Report:
    df = _to_df(portfolio)

    sums = _sum(_of_type(df, EntryType.CONTRIBUTION, EntryType.CHARGE), group_by.idx())
    values = _last(_of_type(df, EntryType.VALUE), group_by.idx())
    grouped = sums.join(values, how="outer").fillna(0).reset_index()

    grouped[INVESTMENT] = grouped[EntryType.CONTRIBUTION].cumsum()
    # grouped["profit"] = grouped[AMOUNT] - grouped["investment"]
    # grouped["variance"] = grouped["profit"].diff()

    return Report(
        data=[
            Row(
                year=getattr(row, YEAR, None),
                month=getattr(row, MONTH, None),
                day=getattr(row, DAY, None),
                contribution=Decimal(getattr(row, EntryType.CONTRIBUTION, 0)),
                charge=Decimal(getattr(row, EntryType.CHARGE, 0)),
                value=Decimal(getattr(row, AMOUNT, 0)),
                investment=Decimal(getattr(row, INVESTMENT, 0)),
                # variance=Decimal(str(row.variance)),
            )
            for row in grouped.itertuples()
        ]
    )
