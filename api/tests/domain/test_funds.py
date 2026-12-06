"""Fund metrics against hand-computed numbers (synthetic, shaped like the author's sheets)."""

from datetime import date, datetime
from decimal import Decimal

from cartos.domain.classification import Classifier
from cartos.domain.funds import (
    aggregate,
    chain,
    monthly_series,
    reference_date,
    summarize,
    weekly_series,
)
from cartos.domain.ledger import (
    Account,
    AccountGroup,
    AccountKind,
    Ledger,
    Transaction,
    TransactionKind,
)
from cartos.domain.periods import Period, period_label, week_start

BANK = Account(1, "Bank", AccountKind.BANK, AccountGroup.ASSET, "EUR", False)
FUND = Account(2, "Fund", AccountKind.INVESTMENT, AccountGroup.ASSET, "EUR", False)
D = Decimal

TRF, EXP, INC, OPEN = (
    TransactionKind.TRANSFER,
    TransactionKind.EXPENSE,
    TransactionKind.INCOME,
    TransactionKind.OPENING_BALANCE,
)

_ids = iter(range(1, 10_000))


def row(
    day: str,
    kind: TransactionKind,
    amount: str,
    category: str = "",
    *,
    scheduled: bool = False,
) -> Transaction:
    return Transaction(
        id=next(_ids),
        date=datetime.fromisoformat(day),
        kind=kind,
        account_id=2,
        amount=D(amount),
        category=category,
        parent_category="",
        item="",
        notes="",
        labels=(),
        link_id=None,
        scheduled=scheduled,
    )


def vanguard_like() -> Ledger:
    """Own contribution 50 + saveback 10 per month, value set by gain/loss entries.

    Aug: income 60, value 59 -> gain -1.   Sep: income 120, value 122 -> gain 2.
    Oct: income 180, value 190 -> gain 10.
    """
    return Ledger(
        [BANK, FUND],
        [
            row("2026-08-05 09:00:00", TRF, "50"),
            row("2026-08-05 09:00:00", INC, "10", "Saveback"),
            row("2026-08-31 12:00:00", EXP, "-1", "Unrealized Loss"),
            row("2026-09-04 09:00:00", TRF, "50"),
            row("2026-09-04 09:00:00", INC, "10", "Saveback"),
            row("2026-09-30 12:00:00", INC, "3", "Unrealized Gain"),
            row("2026-10-05 09:00:00", TRF, "50"),
            row("2026-10-05 09:00:00", INC, "10", "Saveback"),
            row("2026-10-31 12:00:00", INC, "8", "Unrealized Gain"),
            row("2026-11-04 09:00:00", TRF, "50", scheduled=True),
        ],
    )


def close(actual: Decimal | None, expected: Decimal) -> None:
    """Chained ratios differ in the last of 28 digits; compare with a tiny tolerance."""
    assert actual is not None and abs(actual - expected) < Decimal("1e-20")


def series(ledger: Ledger, as_of: date = date(2026, 10, 31)):  # type: ignore[no-untyped-def]
    return monthly_series(ledger, 2, Classifier(), as_of=as_of)


def test_first_month_matches_the_sheet_convention() -> None:
    aug = series(vanguard_like())[0]
    assert (aug.contributions, aug.saveback, aug.income) == (D(50), D(10), D(60))
    assert (aug.value, aug.market_gain, aug.investor_gain) == (D(59), D(-1), D(9))
    # First month: market gain / income, and the gain itself is the "variation".
    assert aug.market_return == D(-1) / D(60)
    assert aug.period_return == D(-1) / D(60)
    assert aug.gain_change == D(-1)
    assert aug.investor_return == D(9) / D(50)
    assert aug.ytd_gain == D(-1)
    close(aug.ytd_return, D(-1) / D(60))


def test_monthly_return_is_modified_dietz() -> None:
    rows = series(vanguard_like())
    sep, oct_ = rows[1], rows[2]
    # Gain goes -1 -> 2 (change 3). Previous value 59; 60 of deposits arrived on Sep 4, so
    # they were invested 27 of the 30 days: capital at work = 59 + 60 * 27/30 = 113.
    assert sep.value == D(122)
    assert sep.gain_change == D(3)
    close(sep.period_return, D(3) / D(113))
    assert sep.ytd_gain == D(2)
    # Oct 5: 27 of 31 days. Capital = 122 + 60 * 27/31.
    assert oct_.gain_change == D(8)
    close(oct_.period_return, D(8) / (D(122) + D(60) * D(27) / D(31)))


def test_growth_index_chains_monthly_returns_from_100() -> None:
    rows = series(vanguard_like())
    first = 100 * (1 + D(-1) / D(60))
    close(rows[0].growth_index, first)
    close(rows[1].growth_index, first * (1 + D(3) / D(113)))
    q = aggregate(rows, Period.QUARTER)
    # Aug+Sep are 2026-Q3 and Oct is Q4: each quarter ends where its last month does.
    assert q[0].growth_index == rows[1].growth_index
    assert q[1].growth_index == rows[2].growth_index


def test_dietz_does_not_overstate_returns_when_deposits_are_large() -> None:
    """The sheet's formula (change / previous value) would give 3/59 = 5.1% here."""
    sep = series(vanguard_like())[1]
    assert sep.period_return is not None
    assert sep.period_return < D(3) / D(59) * D("0.6")  # about half of the sheet's figure


def test_withdrawals_reduce_the_capital_at_work() -> None:
    ledger = Ledger(
        [BANK, FUND],
        [
            row("2026-01-02 09:00:00", TRF, "1000"),
            row("2026-01-31 09:00:00", INC, "0", "Unrealized Gain"),
            row("2026-02-01 09:00:00", TRF, "-500"),  # whole month without the 500
            row("2026-02-28 09:00:00", INC, "10", "Unrealized Gain"),
        ],
    )
    feb = monthly_series(ledger, 2, Classifier(), as_of=date(2026, 2, 28))[1]
    assert feb.gain_change == D(10)
    close(feb.period_return, D(10) / D(500))  # capital = 1000 - 500 * 28/28


def test_partial_month_return_is_measured_over_elapsed_days() -> None:
    ledger = Ledger(
        [BANK, FUND],
        [
            row("2026-01-31 09:00:00", TRF, "1000"),
            row("2026-02-05 09:00:00", TRF, "100"),
            row("2026-02-10 09:00:00", INC, "11", "Unrealized Gain"),
        ],
    )
    feb = monthly_series(ledger, 2, Classifier(), as_of=date(2026, 2, 10))[1]
    assert feb.partial
    # 10 elapsed days; the 100 deposit was invested 6 of them: capital = 1000 + 100 * 6/10.
    close(feb.period_return, D(11) / D(1060))


def test_ytd_return_chains_the_monthly_returns() -> None:
    rows = series(vanguard_like())
    expected = (1 + D(-1) / D(60)) * (1 + D(3) / D(113)) * (
        1 + D(8) / (D(122) + D(60) * D(27) / D(31))
    ) - 1
    close(rows[2].ytd_return, expected)


def test_scheduled_rows_are_ignored() -> None:
    rows = series(vanguard_like(), as_of=date(2026, 11, 30))
    assert rows[-1].period_start == date(2026, 11, 1)
    assert rows[-1].contributions == D(0)
    assert rows[-1].value == D(190)


def test_months_without_activity_carry_the_value_forward() -> None:
    rows = series(vanguard_like(), as_of=date(2026, 12, 31))
    assert [r.label for r in rows[-2:]] == ["2026-11", "2026-12"]
    assert rows[-1].value == D(190)
    assert rows[-1].period_return == D(0)
    assert rows[-1].gain_change == D(0)


def test_current_month_is_partial() -> None:
    ledger = vanguard_like()
    mid = series(ledger, as_of=date(2026, 10, 15))
    assert mid[-1].partial and not mid[0].partial
    assert not series(ledger, as_of=date(2026, 10, 31))[-1].partial


def test_year_rollover_resets_ytd() -> None:
    ledger = Ledger(
        [BANK, FUND],
        [
            row("2026-11-02 09:00:00", TRF, "100"),
            row("2026-11-30 09:00:00", INC, "5", "Unrealized Gain"),  # value 105, gain 5
            row("2026-12-31 09:00:00", INC, "5", "Unrealized Gain"),  # value 110, gain 10
            row("2027-01-31 09:00:00", INC, "11", "Unrealized Gain"),  # value 121, gain 21
        ],
    )
    rows = monthly_series(ledger, 2, Classifier(), as_of=date(2027, 1, 31))
    dec, jan = rows[1], rows[2]
    assert dec.ytd_gain == D(10)
    assert jan.ytd_gain == D(11)  # 21 - gain at the end of 2026 (10)
    close(jan.ytd_return, D(11) / D(110))  # chain restarts in January


def test_fees_are_positive_and_part_of_the_gain() -> None:
    ledger = Ledger(
        [BANK, FUND],
        [
            row("2026-01-02 09:00:00", TRF, "1000"),
            row("2026-01-20 09:00:00", EXP, "-8", "Fees"),
            row("2026-01-31 09:00:00", INC, "30", "Unrealized Gain"),
        ],
    )
    jan = monthly_series(ledger, 2, Classifier(), as_of=date(2026, 1, 31))[0]
    assert jan.fees == D(8)
    assert jan.adjustments == D(30)
    assert jan.value == D(1022)
    assert jan.market_gain == D(22)


def test_withdrawals_reduce_contributions() -> None:
    ledger = Ledger(
        [BANK, FUND],
        [row("2026-01-02 09:00:00", TRF, "100"), row("2026-02-02 09:00:00", TRF, "-40")],
    )
    feb = monthly_series(ledger, 2, Classifier(), as_of=date(2026, 2, 28))[1]
    assert feb.contributions == D(-40)
    assert feb.invested == D(60)
    assert feb.value == D(60)


def test_opening_balance_counts_as_a_contribution() -> None:
    ledger = Ledger([BANK, FUND], [row("2026-01-02 09:00:00", OPEN, "500")])
    jan = monthly_series(ledger, 2, Classifier(), as_of=date(2026, 1, 31))[0]
    assert jan.contributions == D(500) and jan.invested == D(500)


def test_empty_account_has_no_series() -> None:
    assert monthly_series(Ledger([BANK, FUND], []), 2, Classifier()) == []


def test_reference_date_is_latest_real_transaction() -> None:
    assert reference_date(vanguard_like()) == date(2026, 10, 31)
    assert reference_date(Ledger([BANK, FUND], [])) is None


def test_quarter_and_year_aggregation() -> None:
    ledger = Ledger(
        [BANK, FUND],
        [
            row("2026-01-02 09:00:00", TRF, "100"),
            row("2026-01-31 09:00:00", INC, "10", "Unrealized Gain"),  # value 110
            row("2026-02-02 09:00:00", TRF, "100"),
            row("2026-02-28 09:00:00", INC, "-10", "Unrealized Loss"),  # value 200
            row("2026-03-31 09:00:00", INC, "20", "Unrealized Gain"),  # value 220
            row("2026-04-30 09:00:00", INC, "22", "Unrealized Gain"),  # value 242
        ],
    )
    months = monthly_series(ledger, 2, Classifier(), as_of=date(2026, 4, 30))
    r1, r2, r3 = months[0].period_return, months[1].period_return, months[2].period_return
    assert r1 == D(10) / D(100) and r3 == D(20) / D(200)
    # Feb: the 100 deposit on Feb 2 was invested 27 of 28 days: capital = 110 + 100 * 27/28.
    close(r2, D(-10) / (D(110) + D(100) * D(27) / D(28)))

    q = aggregate(months, Period.QUARTER)
    assert [r.label for r in q] == ["2026-Q1", "2026-Q2"]
    q1 = q[0]
    assert q1.months == 3
    assert q1.contributions == D(200)
    assert q1.value == D(220) and q1.invested == D(200)
    assert q1.gain_change == D(20)
    assert r1 is not None and r2 is not None and r3 is not None
    close(q1.period_return, (1 + r1) * (1 + r2) * (1 + r3) - 1)

    y = aggregate(months, Period.YEAR)
    assert [r.label for r in y] == ["2026"] and y[0].months == 4
    assert aggregate(months, Period.MONTH) == months


def test_chain_ignores_missing_returns() -> None:
    assert chain([None, None]) is None
    assert chain([D("0.1"), None, D("0.1")]) == D("0.21")


def test_summary_totals() -> None:
    ledger = vanguard_like()
    months = series(ledger)
    s = summarize(ledger, FUND, months, as_of=date(2026, 10, 31))
    assert (s.contributions, s.saveback, s.fees) == (D(150), D(30), D(0))
    assert (s.value, s.market_gain, s.investor_gain) == (D(190), D(10), D(40))
    assert s.market_return == D(10) / D(180)
    assert s.investor_return == D(40) / D(150)
    assert s.months == 3
    assert s.first_month == date(2026, 8, 1) and s.last_month == date(2026, 10, 1)
    assert s.avg_monthly_contribution == D(50)
    assert s.annual_fee_rate is None  # under a year of history
    assert s.twr == chain([r.period_return for r in months])  # same function, same inputs
    assert s.xirr is None  # under a year of history
    assert s.annualised_twr is None
    assert s.volatility is None  # under 6 months
    assert s.max_drawdown is not None and s.max_drawdown <= D(0)


def test_summary_fee_rate_annualised_return_and_xirr() -> None:
    ledger = Ledger(
        [BANK, FUND],
        [
            row("2025-01-02 09:00:00", TRF, "1000"),
            row("2025-06-20 09:00:00", EXP, "-10", "Fees"),
            row("2025-12-31 09:00:00", INC, "110", "Unrealized Gain"),  # value 1100
        ],
    )
    months = monthly_series(ledger, 2, Classifier(), as_of=date(2026, 1, 2))
    s = summarize(ledger, FUND, months, as_of=date(2026, 1, 2))
    assert s.fees == D(10)
    # 10 of fees over exactly one year, on the average month-end value (13 months).
    average = (5 * D(1000) + 6 * D(990) + 2 * D(1100)) / 13
    close(s.annual_fee_rate, D(10) / average)
    assert s.xirr is not None and D("0.09") < s.xirr < D("0.11")
    assert s.annualised_twr is not None and D("0.09") < s.annualised_twr < D("0.11")


def test_summary_of_an_empty_fund() -> None:
    s = summarize(Ledger([BANK, FUND], []), FUND, [], as_of=date(2026, 1, 1))
    assert s.months == 0 and s.value == D(0) and s.twr is None and s.first_month is None


# --- weeks ------------------------------------------------------------------------------------


def test_weeks_are_iso_weeks() -> None:
    assert week_start(date(2026, 12, 3)) == date(2026, 11, 30)  # Thursday -> Monday
    assert week_start(date(2026, 11, 30)) == date(2026, 11, 30)
    assert period_label(date(2026, 12, 28), Period.WEEK) == "2026-W53"  # 2026 has 53 weeks
    assert period_label(date(2027, 1, 4), Period.WEEK) == "2027-W01"
    assert period_label(date(2025, 12, 29), Period.WEEK) == "2026-W01"  # ISO year of Thursday


def test_weekly_return_is_modified_dietz_over_the_week() -> None:
    ledger = Ledger(
        [BANK, FUND],
        [
            row("2026-11-30 09:00:00", TRF, "700"),  # Monday
            row("2026-12-06 12:00:00", INC, "7", "Unrealized Gain"),  # Sunday: value 707
            row("2026-12-10 09:00:00", TRF, "300"),  # Thursday, invested 4 of 7 days
            row("2026-12-13 12:00:00", INC, "11", "Unrealized Gain"),  # value 1018
        ],
    )
    first, second = weekly_series(ledger, 2, Classifier(), as_of=date(2026, 12, 13))
    assert (first.label, second.label) == ("2026-W49", "2026-W50")
    assert first.period_return == D(7) / D(700)
    close(second.period_return, D(11) / (D(707) + D(300) * D(4) / D(7)))
    close(second.growth_index, 100 * (1 + D(7) / D(700)) * (1 + D(11) / (D(707) + D(1200) / D(7))))
    assert not second.partial and second.months == 0


def test_partial_week_is_measured_over_elapsed_days() -> None:
    ledger = Ledger(
        [BANK, FUND],
        [
            row("2026-12-06 09:00:00", TRF, "1000"),  # Sunday of W49
            row("2026-12-08 09:00:00", TRF, "100"),  # Tuesday, invested 2 of 3 days
            row("2026-12-09 09:00:00", INC, "11", "Unrealized Gain"),  # Wednesday
        ],
    )
    week = weekly_series(ledger, 2, Classifier(), as_of=date(2026, 12, 9))[-1]
    assert week.partial
    close(week.period_return, D(11) / (D(1000) + D(100) * D(2) / D(3)))


def test_weeks_without_activity_carry_the_value_forward() -> None:
    rows = weekly_series(vanguard_like(), 2, Classifier(), as_of=date(2026, 10, 31))
    assert rows[0].label == "2026-W32"  # week of 2026-08-05
    quiet = next(r for r in rows if r.period_start == date(2026, 8, 10))
    # The -1 valuation only arrives on Aug 31, so the week of Aug 10 is still worth 60.
    assert quiet.value == D(60) and quiet.period_return == D(0) and quiet.contributions == D(0)
    assert rows[-1].value == D(190)
    assert rows[-1].market_gain == series(vanguard_like())[-1].market_gain


def test_weekly_ytd_restarts_with_the_first_iso_week() -> None:
    ledger = Ledger(
        [BANK, FUND],
        [
            row("2026-12-21 09:00:00", TRF, "100"),
            row("2027-01-02 12:00:00", INC, "10", "Unrealized Gain"),  # still 2026-W53
            row("2027-01-08 12:00:00", INC, "11", "Unrealized Gain"),  # 2027-W01
        ],
    )
    rows = weekly_series(ledger, 2, Classifier(), as_of=date(2027, 1, 10))
    w53, w01 = rows[-2], rows[-1]
    assert (w53.label, w01.label) == ("2026-W53", "2027-W01")
    assert w53.ytd_gain == D(10)
    assert w01.ytd_gain == D(11)
    close(w01.ytd_return, D(11) / D(110))
