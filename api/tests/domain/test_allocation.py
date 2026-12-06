"""The allocation planner against hand-computed numbers (synthetic accounts)."""

from datetime import date
from decimal import Decimal

from cartos.domain.allocation import (
    AllocationPlan,
    CashAccount,
    CashRate,
    FundAccount,
    LoanAccount,
    Simulation,
    Step,
    StepKind,
    Universe,
    compare,
    simulate,
)

D = Decimal
START = date(2026, 12, 4)
CASH_A, CASH_B, FUND, LOAN = 1, 2, 3, 4
FIXED, MIN_BALANCE, LOAN_STEP, REST = (
    StepKind.FIXED,
    StepKind.MIN_BALANCE,
    StepKind.LOAN,
    StepKind.REST,
)


def plan(*steps: Step) -> AllocationPlan:
    return AllocationPlan("test", steps)


def run(universe: Universe, steps: tuple[Step, ...], surplus: str, months: int = 3) -> Simulation:
    return simulate(
        universe=universe, plan=plan(*steps), surplus=D(surplus), start=START, months=months
    )


def plain(balance_a: str = "0", balance_b: str = "0") -> Universe:
    return Universe(
        cash=(CashAccount(CASH_A, "A", D(balance_a)), CashAccount(CASH_B, "B", D(balance_b))),
        funds=(FundAccount(FUND, "Fund", D(0), D(0)),),
    )


def test_a_rate_that_changes_mid_month_is_weighted_by_days() -> None:
    rate = CashRate(D("0.03"), D("0.025"), date(2026, 12, 12))
    assert rate.for_month(date(2026, 11, 1)) == D("0.03")
    assert rate.for_month(date(2027, 1, 1)) == D("0.025")
    # December: 11 days at 3% (Dec 1-11), 20 days at 2.5%.
    assert rate.for_month(date(2026, 12, 1)) == (D("0.03") * 11 + D("0.025") * 20) / 31
    assert CashRate(D("0.03")).for_month(date(2026, 12, 1)) == D("0.03")


def test_the_rate_drop_and_the_cap_apply_to_the_interest() -> None:
    u = Universe(
        cash=(
            CashAccount(
                CASH_A,
                "TR",
                D(12000),
                CashRate(D("0.03"), D("0.025"), date(2026, 12, 12), D(25000)),
            ),
        )
    )
    s = run(u, (), "0", months=2)
    # December: 12,000 x (0.83/31) / 12 = 26.77; January: 12,026.77 x 2.5% / 12 = 25.06.
    assert s.months[0].interest_earned == D("26.77")
    assert s.months[1].interest_earned == D("25.06")
    capped = Universe(
        cash=(CashAccount(CASH_A, "TR", D(30000), CashRate(D("0.03"), cap=D(25000))),)
    )
    month = run(capped, (), "0", months=1).months[0]
    assert month.interest_earned == D("62.50")  # 25,000 x 3% / 12, not 30,000
    assert month.balances[CASH_A] == D("30062.50")


def test_the_waterfall_serves_the_steps_in_order() -> None:
    steps = (
        Step(FIXED, FUND, D(50)),
        Step(MIN_BALANCE, CASH_A, D(600)),
        Step(REST, CASH_B),
    )
    s = run(plain(balance_a="100"), steps, "1000")
    first, second = s.months[0], s.months[1]
    assert first.allocations == (D(50), D(500), D(450))
    assert first.balances[CASH_A] == D(600) and first.balances[CASH_B] == D(450)
    assert first.balances[FUND] == D(50)
    # Month two: the target is met, so A needs nothing and B gets the rest.
    assert second.allocations == (D(50), D(0), D(950))
    assert s.target_reached == {1: first.month}
    assert first.unallocated == D(0)


def test_a_target_takes_several_months_when_the_surplus_is_small() -> None:
    s = run(plain(), (Step(MIN_BALANCE, CASH_A, D(1000)),), "400", months=4)
    assert [m.balances[CASH_A] for m in s.months] == [D(400), D(800), D(1000), D(1000)]
    assert s.target_reached[0] == s.months[2].month
    assert s.months[3].unallocated == D(200) + D(400)  # what no step wanted stays aside


def test_regular_loan_payments_are_committed_before_the_steps() -> None:
    universe = Universe(
        loans=(LoanAccount(LOAN, "Loan", D(1000), D("0.12"), D(100), date(2026, 12, 12)),)
    )
    s = run(universe, (Step(LOAN_STEP, LOAN),), "300", months=4)
    m1, m2 = s.months[0], s.months[1]
    # Month 1: interest 10.00, principal 90 -> 910; 300 - 100 = 200 extra -> 710.
    assert (m1.regular_payments, m1.loan_interest) == (D(100), D("10.00"))
    assert m1.allocations == (D(200),) and m1.balances[LOAN] == D(710)
    # Month 2: interest 7.10, principal 92.90 -> 617.10; extra 200 -> 417.10.
    assert m2.loan_interest == D("7.10") and m2.balances[LOAN] == D("417.10")
    assert s.months[2].balances[LOAN] == D("121.27")  # 4.17 interest, 95.83 principal, 200 extra


def test_the_loan_is_repaid_and_the_leftover_moves_on() -> None:
    universe = Universe(
        cash=(CashAccount(CASH_A, "A", D(0)),),
        loans=(LoanAccount(LOAN, "Loan", D(1000), D("0.12"), D(100), date(2026, 12, 12)),),
    )
    steps = (Step(LOAN_STEP, LOAN), Step(REST, CASH_A))
    s = run(universe, steps, "300", months=5)
    fourth = s.months[3]
    # Month 4: 1.21 interest, 98.79 principal -> 22.48 left; the extra is capped there.
    assert fourth.balances[LOAN] == D(0)
    assert fourth.allocations == (D("22.48"), D("177.52"))  # the rest of the 200 goes to cash
    assert s.loan_payoff[LOAN] == fourth.month
    assert s.months[4].regular_payments == D(0)  # nothing left to pay
    assert s.months[4].allocations == (D(0), D(300))  # the whole surplus is now free


def test_a_loan_not_yet_due_does_not_take_payments() -> None:
    universe = Universe(
        loans=(LoanAccount(LOAN, "Loan", D(1000), D("0.12"), D(100), date(2027, 2, 12)),)
    )
    s = run(universe, (), "0", months=3)
    assert [m.regular_payments for m in s.months] == [D(0), D(0), D(100)]


def test_a_shortfall_is_flagged_and_taken_from_the_money_set_aside() -> None:
    universe = Universe(
        loans=(LoanAccount(LOAN, "Loan", D(1000), D("0.12"), D(100), date(2026, 12, 12)),)
    )
    s = run(universe, (Step(LOAN_STEP, LOAN),), "50", months=1)
    assert s.months[0].shortfall == D(50) and s.months[0].unallocated == D(-50)
    assert any("does not cover the regular loan payments" in w for w in s.warnings)


def test_money_no_step_takes_stays_as_cash() -> None:
    s = run(plain(balance_a="1000"), (), "500", months=3)
    assert s.months[-1].unallocated == D(1500)
    assert s.final_wealth == D(1000) + D(1500)


def test_steps_after_a_rest_step_get_nothing() -> None:
    s = run(plain(), (Step(REST, CASH_A), Step(FIXED, FUND, D(50))), "400", months=1)
    assert s.months[0].allocations == (D(400), D(0))


def test_funds_compound_monthly_to_their_annual_return() -> None:
    u = Universe(funds=(FundAccount(FUND, "Fund", D(1000), D("0.12")),))
    s = run(u, (), "0", months=12)
    assert abs(s.months[-1].balances[FUND] - D(1120)) < D("1e-18")


def test_invalid_steps_are_ignored_with_a_warning() -> None:
    u = Universe(
        cash=(CashAccount(CASH_A, "A", D(0)),),
        loans=(LoanAccount(LOAN, "Loan", D(1000), D("0.12"), D(100), date(2026, 12, 12)),),
    )
    steps = (
        Step(FIXED, 999, D(10)),  # unknown account
        Step(MIN_BALANCE, LOAN, D(5)),  # a minimum balance on a loan
        Step(FIXED, CASH_A, None),  # a fixed step without an amount
        Step(LOAN_STEP, CASH_A),  # an extra loan payment into a cash account
        Step(REST, CASH_A),
    )
    s = run(u, steps, "500", months=1)
    assert len(s.warnings) == 4
    assert [w.split(":")[0] for w in s.warnings] == [f"Step {i} is ignored" for i in (1, 2, 3, 4)]
    assert s.months[0].allocations[:4] == (D(0),) * 4
    assert s.months[0].allocations[4] == D(400)  # 500 - the 100 regular loan payment


def test_paying_a_dearer_loan_beats_saving_in_cash() -> None:
    universe = Universe(
        cash=(CashAccount(CASH_A, "A", D(0), CashRate(D("0.03"))),),
        loans=(LoanAccount(LOAN, "Loan", D(10000), D("0.12"), D(200), date(2026, 12, 12)),),
    )
    loan_first = AllocationPlan("loan first", (Step(LOAN_STEP, LOAN), Step(REST, CASH_A)))
    cash_first = AllocationPlan("cash first", (Step(REST, CASH_A),))
    sims = [
        simulate(universe=universe, plan=p, surplus=D(700), start=START, months=24)
        for p in (cash_first, loan_first)
    ]
    assert sims[1].final_wealth > sims[0].final_wealth
    assert compare(sims) == (1, 0)
    assert sims[1].total_loan_interest < sims[0].total_loan_interest
    assert sims[0].total_interest_earned > sims[1].total_interest_earned
    assert sims[1].loan_payoff[LOAN] is not None


def test_interest_is_credited_net_of_tax() -> None:
    rate = CashRate(D("0.03"), tax_rate=D("0.19"))
    u = Universe(cash=(CashAccount(CASH_A, "TR", D(12000), rate),))
    month = run(u, (), "0", months=1).months[0]
    # 12,000 x 3% / 12 = 30.00 gross; 19% tax leaves 24.30.
    assert month.interest_earned == D("24.30")
    assert month.balances[CASH_A] == D("12024.30")


def fund_universe(value: str = "0", basis: str | None = None) -> Universe:
    return Universe(
        funds=(FundAccount(FUND, "Fund", D(value), D(0), None if basis is None else D(basis)),)
    )


def test_a_bonus_is_credited_when_the_step_gets_its_full_amount() -> None:
    s = run(fund_universe(), (Step(FIXED, FUND, D(50), D(12)),), "1000", months=2)
    first = s.months[0]
    assert first.allocations == (D(50),) and first.bonuses == D(12)
    assert first.balances[FUND] == D(62)  # 50 paid in + 12 bonus
    assert s.months[1].balances[FUND] == D(124)
    assert s.total_bonus == D(24)
    # The bonus is money from outside: it adds to net worth on top of the unspent surplus.
    assert s.final_wealth == D(124) + D(950) + D(950)


def test_no_bonus_when_the_step_is_not_fully_funded() -> None:
    short = run(fund_universe(), (Step(FIXED, FUND, D(50), D(12)),), "30", months=1)
    assert short.months[0].allocations == (D(30),) and short.months[0].bonuses == D(0)
    crowded = run(plain(), (Step(REST, CASH_A), Step(FIXED, FUND, D(50), D(12))), "400", months=1)
    assert crowded.months[0].bonuses == D(0)  # an earlier step took everything


def test_dropping_the_step_drops_the_bonus() -> None:
    with_step = run(fund_universe(), (Step(FIXED, FUND, D(50), D(12)),), "500", months=3)
    without = run(fund_universe(), (), "500", months=3)
    # 3 months: 150 paid in comes out of the surplus; the 36 of bonus is the difference.
    assert with_step.final_wealth - without.final_wealth == D(36)


def test_a_bonus_on_the_wrong_kind_of_step_is_rejected_with_a_warning() -> None:
    u = Universe(
        cash=(CashAccount(CASH_A, "A", D(0)),),
        loans=(LoanAccount(LOAN, "Loan", D(1000), D("0.12"), D(100), date(2026, 12, 12)),),
    )
    steps = (
        Step(MIN_BALANCE, CASH_A, D(100), D(5)),
        Step(FIXED, LOAN, D(10), D(5)),
        Step(FIXED, CASH_A, D(10), D(-1)),
    )
    s = run(u, steps, "500", months=1)
    assert len(s.warnings) == 3
    assert "a bonus only applies to a fixed monthly amount" in s.warnings[0]
    assert all("bonus" in w for w in s.warnings)
    assert s.months[0].bonuses == D(0)


def test_fund_gains_are_what_a_sale_would_be_taxed_on() -> None:
    s = run(fund_universe(value="1000", basis="800"), (Step(FIXED, FUND, D(100)),), "200", months=1)
    # 1,100 in the fund, 900 paid in: 200 of gain.
    assert s.fund_gains == D(200)
    assert s.after_tax_wealth(D("0.19")) == s.final_wealth - D(38)
    assert s.after_tax_wealth(D(0)) == s.final_wealth


def test_a_bonus_is_taxed_as_a_gain_but_money_paid_in_is_not() -> None:
    s = run(fund_universe(value="1000"), (Step(FIXED, FUND, D(100), D(10)),), "200", months=1)
    assert s.months[0].balances[FUND] == D(1110)
    assert s.fund_gains == D(10)  # only the bonus is a gain
    assert s.after_tax_wealth(D("0.19")) == s.final_wealth - D("1.90")


def test_a_fund_without_a_basis_starts_with_no_gain_and_a_loss_is_not_negative_tax() -> None:
    assert run(fund_universe(value="500"), (), "0", months=1).fund_gains == D(0)
    underwater = run(fund_universe(value="500", basis="900"), (), "0", months=1)
    assert underwater.fund_gains == D(0)
    assert underwater.after_tax_wealth(D("0.19")) == underwater.final_wealth


TRANSFER = StepKind.TRANSFER


def sell(source: int, to: int, amount: str | None = None, start: date | None = None) -> Step:
    return Step(TRANSFER, to, None if amount is None else D(amount), source_id=source, start=start)


def with_fund(value: str, basis: str, loan: str = "5000") -> Universe:
    return Universe(
        cash=(CashAccount(CASH_A, "A", D(0)),),
        funds=(FundAccount(FUND, "Fund", D(value), D(0), D(basis)),),
        loans=(LoanAccount(LOAN, "Loan", D(loan), D(0), D(100), date(2026, 12, 1)),),
    )


def test_selling_a_fund_to_pay_a_loan_costs_the_tax_on_its_gain() -> None:
    u = with_fund("1000", "800")
    sim = simulate(
        universe=u,
        plan=plan(sell(FUND, LOAN)),
        surplus=D(100),
        start=START,
        months=2,
        gains_tax_rate=D("0.19"),
    )
    keep = simulate(
        universe=u, plan=plan(), surplus=D(100), start=START, months=2, gains_tax_rate=D("0.19")
    )
    first = sim.months[0]
    # 1,000 sold with a 20% gain share: tax 1000 x 0.2 x 0.19 = 38, so 962 repays the loan on
    # top of the regular 100 payment.
    assert first.taxes == D(38) and first.allocations == (D(962),)
    assert first.balances[FUND] == 0 and first.balances[LOAN] == D(5000 - 100 - 962)
    assert sim.total_taxes == D(38)
    # With no interest anywhere, the only difference to keeping the fund is the tax paid.
    assert keep.final_wealth - sim.final_wealth == D(38)
    assert sim.fund_gains == 0


def test_a_partial_sale_takes_its_share_of_the_cost_basis() -> None:
    sim = simulate(
        universe=with_fund("1000", "800"),
        plan=plan(sell(FUND, LOAN, "500")),
        surplus=D(100),
        start=START,
        months=1,
        gains_tax_rate=D("0.19"),
    )
    # 500 sold: tax 19, 481 delivered; the 500 left cost 400, so its gain is 100.
    assert sim.months[0].taxes == D(19) and sim.months[0].allocations == (D(481),)
    assert sim.months[0].balances[FUND] == D(500)
    assert sim.fund_gains == D(100)


def test_money_a_loan_cannot_take_stays_as_cash() -> None:
    sim = simulate(
        universe=with_fund("1000", "1000", loan="300"),
        plan=plan(sell(FUND, LOAN)),
        surplus=D(100),
        start=START,
        months=1,
        gains_tax_rate=D("0.19"),
    )
    month = sim.months[0]
    # The regular payment leaves 200; the 1,000 (no gain, no tax) pays that and 800 stays aside.
    assert month.balances[LOAN] == 0 and month.allocations == (D(200),)
    assert month.unallocated == D(800) and sim.loan_payoff[LOAN] == date(2026, 12, 31)


def test_a_transfer_between_cash_and_fund_waits_for_its_month_and_is_untaxed() -> None:
    u = Universe(
        cash=(CashAccount(CASH_A, "A", D(500)),),
        funds=(FundAccount(FUND, "Fund", D(0), D(0), D(0)),),
    )
    sim = simulate(
        universe=u,
        plan=plan(sell(CASH_A, FUND, start=date(2027, 2, 1)), Step(REST, CASH_A)),
        surplus=D(100),
        start=START,
        months=3,
        gains_tax_rate=D("0.19"),
    )
    # December and January: nothing moves, the surplus piles up in A.
    assert [m.allocations[0] for m in sim.months] == [0, 0, D(700)]
    assert sim.months[1].balances[FUND] == 0
    # February: all 700 of A (500 + two surpluses) goes to the fund, then that month's surplus.
    assert sim.months[2].balances[FUND] == D(700) and sim.months[2].balances[CASH_A] == D(100)
    assert sim.total_taxes == 0


def test_a_transfer_does_not_use_up_the_surplus() -> None:
    sim = simulate(
        universe=with_fund("1000", "1000"),
        plan=plan(sell(FUND, LOAN, "100"), Step(REST, CASH_A)),
        surplus=D(100),
        start=START,
        months=1,
    )
    # The 100 regular payment takes the whole surplus, so the rest step gets nothing, but the
    # transfer still repays 100 extra.
    assert sim.months[0].allocations == (D(100), D(0))
    assert sim.months[0].shortfall == 0


def test_invalid_transfers_are_ignored_with_a_warning() -> None:
    u = with_fund("1000", "800")
    for step in (sell(LOAN, CASH_A), sell(FUND, FUND), Step(TRANSFER, LOAN)):
        sim = simulate(universe=u, plan=plan(step), surplus=D(100), start=START, months=1)
        assert sim.months[0].allocations == (D(0),)
        assert any("ignored" in w for w in sim.warnings)


def test_selling_a_fund_with_a_gain_and_no_tax_rate_warns() -> None:
    sim = simulate(
        universe=with_fund("1000", "800"),
        plan=plan(sell(FUND, LOAN)),
        surplus=D(100),
        start=START,
        months=1,
    )
    assert sim.total_taxes == 0
    assert any("no tax rate" in w for w in sim.warnings)


INFLOW = StepKind.INFLOW


def arrives(to: int, amount: str, when: date, backup: int | None = None) -> Step:
    return Step(INFLOW, to, D(amount), start=when, backup_id=backup)


def test_an_inflow_arrives_in_its_month_and_counts_as_outside_money() -> None:
    u = Universe(cash=(CashAccount(CASH_A, "A", D(0)),))
    sim = simulate(
        universe=u,
        plan=plan(arrives(CASH_A, "1000", date(2027, 2, 1))),
        surplus=D(0),
        start=START,
        months=3,
    )
    assert [m.balances[CASH_A] for m in sim.months] == [0, 0, D(1000)]
    assert [m.inflows for m in sim.months] == [0, 0, D(1000)]
    assert sim.months[2].allocations == (D(1000),)
    assert sim.final_wealth == D(1000) and sim.net_value(D(0)) == 0


def test_what_a_loan_cannot_take_of_an_inflow_goes_to_the_backup_account() -> None:
    u = Universe(
        cash=(CashAccount(CASH_A, "A", D(0)), CashAccount(CASH_B, "B", D(0))),
        loans=(LoanAccount(LOAN, "Loan", D(300), D(0), D(100), date(2026, 12, 1)),),
    )
    # December: the regular payment leaves 200 owed; a 500 inflow repays it and 300 is left.
    with_backup = simulate(
        universe=u,
        plan=plan(arrives(LOAN, "500", date(2026, 12, 1), backup=CASH_B)),
        surplus=D(100),
        start=START,
        months=1,
    )
    month = with_backup.months[0]
    assert month.balances[LOAN] == 0 and month.allocations == (D(200),)
    assert month.balances[CASH_B] == D(300) and month.unallocated == 0
    without = simulate(
        universe=u,
        plan=plan(arrives(LOAN, "500", date(2026, 12, 1))),
        surplus=D(100),
        start=START,
        months=1,
    )
    assert without.months[0].balances[CASH_B] == 0 and without.months[0].unallocated == D(300)


def test_a_transfer_to_a_loan_also_uses_the_backup_account() -> None:
    u = Universe(
        cash=(CashAccount(CASH_A, "A", D(0)),),
        funds=(FundAccount(FUND, "Fund", D(1000), D(0), D(1000)),),
        loans=(LoanAccount(LOAN, "Loan", D(300), D(0), D(100), date(2026, 12, 1)),),
    )
    step = Step(TRANSFER, LOAN, None, source_id=FUND, backup_id=CASH_A)
    sim = simulate(universe=u, plan=plan(step), surplus=D(100), start=START, months=1)
    assert sim.months[0].balances[CASH_A] == D(800) and sim.months[0].unallocated == 0


def test_plans_are_ranked_on_what_they_do_with_an_inflow_not_on_having_it() -> None:
    u = Universe(
        cash=(CashAccount(CASH_A, "A", D(0)),),
        loans=(LoanAccount(LOAN, "Loan", D(5000), D("0.06"), D(100), date(2026, 12, 1)),),
    )
    keep = simulate(
        universe=u,
        plan=plan(arrives(CASH_A, "1000", date(2026, 12, 1))),
        surplus=D(100),
        start=START,
        months=12,
    )
    repay = simulate(
        universe=u,
        plan=plan(arrives(LOAN, "1000", date(2026, 12, 1))),
        surplus=D(100),
        start=START,
        months=12,
    )
    assert keep.total_inflows == repay.total_inflows == D(1000)
    # Both received the same 1,000; repaying the 6% loan saved interest, so it ranks first.
    assert compare([keep, repay]) == (1, 0)
    assert repay.net_value(D(0)) > keep.net_value(D(0))


def test_invalid_inflows_and_backups_are_ignored() -> None:
    u = Universe(
        cash=(CashAccount(CASH_A, "A", D(0)),),
        loans=(LoanAccount(LOAN, "Loan", D(300), D(0), D(100), date(2026, 12, 1)),),
    )
    bad = (
        Step(INFLOW, CASH_A, D(100)),  # no date
        Step(INFLOW, CASH_A, D(0), start=START),  # no amount
        Step(INFLOW, LOAN, D(100), start=START, backup_id=LOAN),  # a loan cannot be the backup
        Step(FIXED, CASH_A, D(10), backup_id=CASH_A),  # backups only for transfers and inflows
    )
    for step in bad:
        sim = simulate(universe=u, plan=plan(step), surplus=D(100), start=START, months=1)
        assert any("ignored" in w for w in sim.warnings), step
        assert sim.total_inflows == 0
