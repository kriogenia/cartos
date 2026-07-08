from decimal import Decimal

import pandas as pd
from scipy.stats import gmean

from app.portfolio.entries.models import EntryType
from app.portfolio.models import Portfolio
from app.portfolio.report.models import (
    Aggregation,
    DataRow,
    Period,
    Report,
    Row,
)
from app.util import ZERO

DF = pd.DataFrame


AMOUNT = "amount"
CHANGE = "change"
DATE = "date"
DAY = "day"
INVESTMENT = "investment"
MONTH = "month"
PROFIT = "profit"
PROFIT_YTD = "profit_ytd"
PERIOD_RETURN = "period_return"
RETURN_YTD = "return_ytd"
TOTAL_RETURN = "total_return"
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
    return df.pivot_table(index=index, columns=TYPE, values=AMOUNT, aggfunc="sum", fill_value=0)


def _last(df: DF, group_by: list[str]) -> DF:
    amounts = df.groupby(group_by).last()[[AMOUNT]]
    amounts.rename(columns={AMOUNT: EntryType.VALUE}, inplace=True)
    return amounts


def _ytd(df: DF, column: str) -> tuple[pd.Series, pd.Series]:
    year_end = df.groupby(YEAR)[column].last()
    baseline = year_end.shift(fill_value=0)
    return (df[column] - df[YEAR].map(baseline), year_end)


def _mean(s: pd.Series, ndigits: int = 2) -> Decimal:
    return round(Decimal(s.mean()), ndigits)


def _gmean(s: pd.Series, ndigits: int = 3) -> Decimal:
    shift_return = float(abs(s.min()) + 1)
    shifted = s.astype(float) + shift_return
    return round(Decimal(gmean(shifted) - shift_return), ndigits)


def generate_report(portfolio: Portfolio, group_by: Period = Period.MONTH) -> Report:
    df = _to_df(portfolio)

    sums = _sum(_of_type(df, EntryType.CONTRIBUTION, EntryType.FEE), group_by.idx())
    values = _last(_of_type(df, EntryType.VALUE), group_by.idx())
    grouped = sums.join(values, how="outer").fillna(0).reset_index()

    grouped[INVESTMENT] = grouped[EntryType.CONTRIBUTION].cumsum()
    grouped[PROFIT] = grouped[EntryType.VALUE] - grouped[INVESTMENT]
    grouped[TOTAL_RETURN] = (grouped[PROFIT] / grouped[INVESTMENT] * 100).round(3)
    grouped[CHANGE] = grouped[PROFIT].diff().fillna(grouped[PROFIT].iloc[0])

    prev_values = grouped[EntryType.VALUE].shift(1)
    grouped[PERIOD_RETURN] = (grouped[CHANGE] * 100 / prev_values).fillna(grouped[TOTAL_RETURN].iloc[0]).round(3)

    grouped[PROFIT_YTD], profit_ytd = _ytd(grouped, PROFIT)
    grouped[RETURN_YTD], profit_ytd_pct = _ytd(grouped, TOTAL_RETURN)

    return Report(
        periodic_return=_gmean(grouped[PERIOD_RETURN]),
        currency=portfolio.currency,
        data=[
            DataRow(
                year=getattr(row, YEAR),
                month=getattr(row, MONTH, None),
                day=getattr(row, DAY, None),
                contribution=getattr(row, EntryType.CONTRIBUTION, ZERO),
                fee=getattr(row, EntryType.FEE, ZERO),
                value=getattr(row, EntryType.VALUE, ZERO),
                investment=getattr(row, INVESTMENT, ZERO),
                profit=getattr(row, PROFIT, ZERO),
                total_return=getattr(row, TOTAL_RETURN, ZERO),
                change=getattr(row, CHANGE, ZERO),
                period_return=getattr(row, PERIOD_RETURN, ZERO),
                profit_ytd=getattr(row, PROFIT_YTD, ZERO),
                return_ytd=getattr(row, RETURN_YTD, ZERO),
            )
            for row in grouped.itertuples()
        ],
        aggregations=Aggregation(
            mean=Row(
                contribution=_mean(grouped[EntryType.CONTRIBUTION]),
                fee=_mean(grouped[EntryType.FEE]) if EntryType.FEE in grouped else ZERO,
                value=_mean(grouped[EntryType.VALUE]),
                investment=_mean(grouped[INVESTMENT]),
                profit=_mean(grouped[PROFIT]),
                total_return=_mean(grouped[TOTAL_RETURN], 3),
                change=_mean(grouped[CHANGE]),
                period_return=_mean(grouped[PERIOD_RETURN], 3),
                profit_ytd=_mean(profit_ytd),
                return_ytd=_mean(profit_ytd_pct, 3),
            )
            # TODO: periodic_return, growth_factor?, max.value
        ),
    )
