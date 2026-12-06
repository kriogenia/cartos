"""Loan maths against hand-computed numbers (synthetic loans)."""

from datetime import date
from decimal import Decimal

import pytest

from cartos.domain.loans import (
    add_months,
    amortize,
    insurance_break_even,
    monthly_payment,
    prepay_vs_invest,
    what_if,
)

D = Decimal
FIRST = date(2027, 1, 31)


def test_add_months_clamps_the_day() -> None:
    assert add_months(date(2027, 1, 31), 1) == date(2027, 2, 28)
    assert add_months(date(2027, 1, 31), 2) == date(2027, 3, 31)
    assert add_months(date(2027, 11, 15), 3) == date(2028, 2, 15)
    assert add_months(date(2028, 1, 31), 1) == date(2028, 2, 29)


def test_monthly_payment_matches_the_annuity_formula() -> None:
    # 1,000 at 12% a year (1% a month) over 12 months: the textbook 88.85.
    assert monthly_payment(D(1000), D("0.12"), 12) == D("88.85")
    assert monthly_payment(D(1200), D(0), 12) == D(100)
    with pytest.raises(ValueError, match="positive"):
        monthly_payment(D(1000), D("0.12"), 0)


def test_the_split_changes_every_month() -> None:
    a = amortize(balance=D(1000), annual_rate=D("0.12"), payment=D(100), first_date=FIRST)
    first, second, third = a.rows[:3]
    assert (first.interest, first.principal, first.balance) == (D("10.00"), D(90), D(910))
    assert (second.interest, second.principal, second.balance) == (
        D("9.10"),
        D("90.90"),
        D("819.10"),
    )
    assert third.interest == D("8.19") and third.principal == D("91.81")
    dates = [r.date for r in a.rows[:3]]
    assert dates == [date(2027, 1, 31), date(2027, 2, 28), date(2027, 3, 31)]
    # The principal repaid grows while the payment stays constant.
    assert all(r.payment == D(100) for r in a.rows[:-1])
    assert a.rows[1].principal > a.rows[0].principal


def test_the_loan_is_repaid_exactly_with_a_smaller_last_payment() -> None:
    a = amortize(balance=D(1000), annual_rate=D("0.12"), payment=D(100), first_date=FIRST)
    assert a.repaid and a.rows[-1].balance == 0
    assert a.rows[-1].payment < D(100)
    assert sum((r.principal + r.extra for r in a.rows), D(0)) == D(1000)
    assert a.total_paid == D(1000) + a.total_interest
    assert a.payoff_date == a.rows[-1].date


def test_a_payment_below_the_interest_never_repays() -> None:
    a = amortize(balance=D(1000), annual_rate=D("0.12"), payment=D(5), first_date=FIRST)
    assert a.repaid is False and a.payoff_date is None


def test_zero_rate_loan() -> None:
    a = amortize(balance=D(300), annual_rate=D(0), payment=D(100), first_date=FIRST)
    assert a.months == 3 and a.total_interest == D(0) and a.payoff_date == date(2027, 3, 31)


def test_extra_monthly_payments_shorten_the_term() -> None:
    w = what_if(
        balance=D(300), annual_rate=D(0), payment=D(100), first_date=FIRST, extra_monthly=D(50)
    )
    assert w is not None
    assert (w.baseline.months, w.scenario.months, w.months_saved) == (3, 2, 1)
    assert w.interest_saved == D(0) and w.payment_after is None


def test_a_lump_sum_can_shorten_the_term() -> None:
    w = what_if(
        balance=D(300),
        annual_rate=D(0),
        payment=D(100),
        first_date=FIRST,
        lump_amount=D(100),
        lump_date=FIRST,
    )
    assert w is not None
    assert (w.baseline.months, w.scenario.months, w.months_saved) == (3, 2, 1)


def test_a_lump_sum_can_lower_the_payment_instead() -> None:
    w = what_if(
        balance=D(300),
        annual_rate=D(0),
        payment=D(100),
        first_date=FIRST,
        lump_amount=D(100),
        lump_date=FIRST,
        lump_lowers_payment=True,
    )
    assert w is not None
    # 300 - 100 (payment) - 100 (lump) = 100 left over the 2 remaining months: 50 each.
    assert w.payment_after == D(50)
    assert (w.scenario.months, w.months_saved) == (3, 0)
    assert [r.payment for r in w.scenario.rows] == [D(100), D(50), D(50)]


def test_a_lump_sum_saves_interest_and_is_capped_at_the_balance() -> None:
    w = what_if(
        balance=D(1000),
        annual_rate=D("0.12"),
        payment=D(100),
        first_date=FIRST,
        lump_amount=D(5000),
        lump_date=FIRST,
    )
    assert w is not None
    assert w.scenario.months == 1 and w.scenario.rows[0].balance == 0
    # The first payment repays 90 of principal, so the lump sum is capped at the 910 still owed.
    assert w.scenario.rows[0].extra == D("910.00")
    assert w.interest_saved > 0


def test_a_late_lump_sum_applies_in_its_month() -> None:
    a = amortize(
        balance=D(300),
        annual_rate=D(0),
        payment=D(50),
        first_date=FIRST,
        lump_amount=D(100),
        lump_date=date(2027, 3, 15),
    )
    assert [r.extra for r in a.rows][:3] == [D(0), D(0), D(100)]


def test_what_if_is_none_when_the_plan_never_repays() -> None:
    assert what_if(balance=D(1000), annual_rate=D("0.12"), payment=D(5), first_date=FIRST) is None


def test_prepay_wins_when_the_loan_costs_more_than_the_market_pays() -> None:
    base = amortize(balance=D(1000), annual_rate=D("0.12"), payment=D(100), first_date=FIRST)
    fast = amortize(
        balance=D(1000),
        annual_rate=D("0.12"),
        payment=D(100),
        first_date=FIRST,
        extra_monthly=D(100),
    )
    result = prepay_vs_invest(
        baseline=base, with_extra=fast, payment=D(100), extra_monthly=D(100), invest_return=D(0)
    )
    assert result is not None and result.budget == D(200)
    assert result.advantage_of_investing < 0  # interest saved, nothing earned elsewhere
    # With no return and no loan rate the two uses end exactly equal.
    flat_base = amortize(balance=D(1200), annual_rate=D(0), payment=D(100), first_date=FIRST)
    flat_fast = amortize(
        balance=D(1200), annual_rate=D(0), payment=D(100), first_date=FIRST, extra_monthly=D(100)
    )
    equal = prepay_vs_invest(
        baseline=flat_base,
        with_extra=flat_fast,
        payment=D(100),
        extra_monthly=D(100),
        invest_return=D(0),
    )
    assert equal is not None and equal.advantage_of_investing == 0


def test_investing_wins_when_the_market_pays_much_more_than_the_loan_costs() -> None:
    base = amortize(balance=D(1200), annual_rate=D("0.01"), payment=D(100), first_date=FIRST)
    fast = amortize(
        balance=D(1200),
        annual_rate=D("0.01"),
        payment=D(100),
        first_date=FIRST,
        extra_monthly=D(100),
    )
    result = prepay_vs_invest(
        baseline=base,
        with_extra=fast,
        payment=D(100),
        extra_monthly=D(100),
        invest_return=D("0.12"),
    )
    assert result is not None and result.advantage_of_investing > 0


def test_prepay_comparison_needs_a_positive_extra_and_repayable_loans() -> None:
    base = amortize(balance=D(1000), annual_rate=D("0.12"), payment=D(100), first_date=FIRST)
    never = amortize(balance=D(1000), annual_rate=D("0.12"), payment=D(5), first_date=FIRST)
    assert (
        prepay_vs_invest(
            baseline=base, with_extra=base, payment=D(100), extra_monthly=D(0), invest_return=D(0)
        )
        is None
    )
    assert (
        prepay_vs_invest(
            baseline=never, with_extra=base, payment=D(100), extra_monthly=D(10), invest_return=D(0)
        )
        is None
    )


def test_insurance_break_even_when_the_bonus_shrinks_below_the_cost() -> None:
    a = amortize(balance=D(120000), annual_rate=D("0.02"), payment=D(1000), first_date=FIRST)
    # Bonus: 1 point on the opening balance. At 120,000 that is 100 a month; it falls below a
    # 60 a month cost once the balance is under 72,000.
    result = insurance_break_even(
        a.rows, bonified_rate=D("0.02"), unbonified_rate=D("0.03"), monthly_cost=D(60)
    )
    assert result is not None
    assert result.saving_now == D("100.00")
    first = next(r for r in a.rows if r.opening_balance * D("0.01") / 12 < D(60) - D("0.005"))
    assert result.first_unprofitable == first.date
    assert result.total_net_until > 0
    assert result.yearly[0].interest_saved > result.yearly[0].cost  # profitable in year one
    assert result.yearly[-1].interest_saved < result.yearly[-1].cost  # not in the last year


def test_insurance_that_is_never_worth_it_or_always_worth_it() -> None:
    a = amortize(balance=D(120000), annual_rate=D("0.02"), payment=D(1000), first_date=FIRST)
    never = insurance_break_even(
        a.rows, bonified_rate=D("0.02"), unbonified_rate=D("0.03"), monthly_cost=D(500)
    )
    assert never is not None and never.first_unprofitable == a.rows[0].date
    assert never.total_net_until == D(0)  # not worth it from the first month
    always = insurance_break_even(
        a.rows, bonified_rate=D("0.02"), unbonified_rate=D("0.03"), monthly_cost=D("0.01")
    )
    assert always is not None and always.first_unprofitable is None


def test_insurance_break_even_needs_a_real_bonus() -> None:
    a = amortize(balance=D(1000), annual_rate=D("0.02"), payment=D(100), first_date=FIRST)
    assert (
        insurance_break_even(
            a.rows, bonified_rate=D("0.03"), unbonified_rate=D("0.03"), monthly_cost=D(1)
        )
        is None
    )
    assert (
        insurance_break_even(
            [], bonified_rate=D("0.02"), unbonified_rate=D("0.03"), monthly_cost=D(1)
        )
        is None
    )
