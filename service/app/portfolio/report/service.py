from decimal import Decimal

import pandas as pd

from app.portfolio.entries.models import EntryType
from app.portfolio.models import Portfolio
from app.portfolio.report.models import (
    Aggregation,
    DataRow,
    Period,
    Profit,
    Report,
    Row,
)

DF = pd.DataFrame


AMOUNT = "amount"
DATE = "date"
DAY = "day"
INVESTMENT = "investment"
MONTH = "month"
PROFIT = "profit"
PROFIT_PCT = "profit_pct"
PROFIT_VAR = "profit_var"
PROFIT_YTD = "profit_ytd"
PROFIT_YTD_PCT = "profit_ytd_pct"
TYPE = "type"
VARIANCE = "var"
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
    return df.pivot_table(index=index, columns=TYPE, values=AMOUNT, aggfunc="sum", fill_value=0)


def _last(df: DF, group_by: list[str]) -> DF:
    return df.groupby(group_by).last()[[AMOUNT]]


def _ytd(df: DF, column: str) -> tuple[pd.Series, pd.Series]:
    year_end = df.groupby(YEAR)[column].last()
    baseline = year_end.shift(fill_value=0)
    return (df[column] - df[YEAR].map(baseline), year_end)


def _mean(s: pd.Series, ndigits: int = 2) -> Decimal:
    return round(Decimal(s.mean()), ndigits)


def generate_report(portfolio: Portfolio, group_by: Period = Period.MONTH) -> Report:
    df = _to_df(portfolio)

    sums = _sum(_of_type(df, EntryType.CONTRIBUTION, EntryType.CHARGE), group_by.idx())
    values = _last(_of_type(df, EntryType.VALUE), group_by.idx())
    grouped = sums.join(values, how="outer").fillna(0).reset_index()

    grouped[INVESTMENT] = grouped[EntryType.CONTRIBUTION].cumsum()
    grouped[PROFIT] = grouped[AMOUNT] - grouped[INVESTMENT]
    grouped[PROFIT_PCT] = (grouped[PROFIT] / grouped[INVESTMENT] * 100).round(3)
    grouped[VARIANCE] = grouped[PROFIT].diff().fillna(grouped[PROFIT].iloc[0])
    grouped[PROFIT_VAR] = grouped[PROFIT_PCT].diff().fillna(grouped[PROFIT_PCT].iloc[0])

    grouped[PROFIT_YTD], profit_ytd = _ytd(grouped, PROFIT)
    grouped[PROFIT_YTD_PCT], profit_ytd_pct = _ytd(grouped, PROFIT_PCT)

    return Report(
        data=[
            DataRow(
                year=getattr(row, YEAR),
                month=getattr(row, MONTH, None),
                day=getattr(row, DAY, None),
                contribution=getattr(row, EntryType.CONTRIBUTION, Decimal(0)),
                charge=getattr(row, EntryType.CHARGE, Decimal(0)),
                value=getattr(row, AMOUNT, Decimal(0)),
                investment=getattr(row, INVESTMENT, Decimal(0)),
                profit=Profit(
                    amount=getattr(row, PROFIT, Decimal(0)),
                    variance=getattr(row, VARIANCE, None),
                    pct=getattr(row, PROFIT_PCT, None),
                    variance_pct=getattr(row, PROFIT_VAR, None),
                    ytd=getattr(row, PROFIT_YTD, Decimal(0)),
                    ytd_pct=getattr(row, PROFIT_YTD_PCT, Decimal(0)),
                ),
            )
            for row in grouped.itertuples()
        ],
        aggregations=Aggregation(
            mean=Row(
                contribution=_mean(grouped[EntryType.CONTRIBUTION]),
                charge=_mean(grouped[EntryType.CHARGE]) if EntryType.CHARGE in grouped else Decimal("0.00"),
                value=_mean(grouped[AMOUNT]),
                investment=_mean(grouped[INVESTMENT]),
                profit=Profit(
                    amount=_mean(grouped[PROFIT]),
                    variance=_mean(grouped[VARIANCE]),
                    pct=_mean(grouped[PROFIT_PCT], 3),
                    variance_pct=_mean(grouped[PROFIT_VAR], 3),
                    ytd=_mean(profit_ytd),
                    ytd_pct=_mean(profit_ytd_pct, 3),
                ),
            )
        ),
        currency=portfolio.currency,
    )
