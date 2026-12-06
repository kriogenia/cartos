"""Allocation planner: where each month's leftover money goes, and what that does over time.

A plan is an ordered table of steps. Every month, at month end (when the salary arrives):

1. interest is credited on cash accounts (``CashRate``: a rate, an optional later rate from a
   date, an optional cap on the balance that earns it), funds grow at their net annual return,
   and each loan accrues interest and takes its regular payment;
2. the regular payments of the loans in the plan are **committed first**, out of the surplus;
3. ``transfer`` and ``inflow`` steps due this month move money once. A transfer takes it from
   one account to another (selling a fund realises its gain, taxed at the fund-gains rate); an
   inflow is money arriving from outside (a bonus, a refund). Either pays a loan or tops up an
   account, and what a loan cannot take goes to the step's backup account (or stays as cash);
4. what is left of the surplus goes down the other steps in order: ``fixed`` (a monthly
   amount), ``min_balance`` (top an account up to a target), ``loan`` (everything remaining as
   an extra payment until it is repaid) and ``rest`` (everything remaining). Money no step takes
   stays as cash (earning nothing), so it is never lost; a month whose surplus does not cover
   the regular loan payments is flagged as a shortfall.

All plans in a comparison share the same starting balances and the same universe of accounts, so
their final wealth is directly comparable. Money is exact ``Decimal``; interest is rounded to
cents each month. Cash interest is credited net of its tax, sales of funds are taxed, and the
simulation is deterministic: fund returns are assumptions.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import StrEnum

from cartos.domain.loans import add_months
from cartos.domain.money import to_cents
from cartos.domain.periods import month_end
from cartos.domain.projections import monthly_rate

ZERO = Decimal(0)
TWELVE = Decimal(12)


class StepKind(StrEnum):
    FIXED = "fixed"
    MIN_BALANCE = "min_balance"
    LOAN = "loan"
    REST = "rest"
    TRANSFER = "transfer"
    INFLOW = "inflow"


ONE_OFF = frozenset({StepKind.TRANSFER, StepKind.INFLOW})
"""Steps that move money once, in their month, instead of taking from the monthly surplus."""


@dataclass(frozen=True, slots=True)
class Step:
    kind: StepKind
    account_id: int
    amount: Decimal | None = None
    """``fixed``: the monthly amount. ``min_balance``: the target balance. ``transfer``: the
    gross amount taken from the source (everything when empty). ``inflow``: the amount that
    arrives. Unused otherwise."""
    bonus: Decimal | None = None
    """``fixed`` only: credited to the account each month the step gets its full amount."""
    source_id: int | None = None
    """``transfer`` only: the cash account or fund the money is taken from (``account_id`` is
    where it goes)."""
    start: date | None = None
    """``transfer``: the month it happens (the first month when empty). ``inflow``: the month
    the money arrives."""
    backup_id: int | None = None
    """``transfer`` and ``inflow``: a cash account or fund that receives what a loan destination
    cannot take."""
    note: str | None = None
    """The author's own words about the step (why, what it is for). Not used by the simulation."""


@dataclass(frozen=True, slots=True)
class AllocationPlan:
    name: str
    steps: tuple[Step, ...]
    id: int | None = None


@dataclass(frozen=True, slots=True)
class CashRate:
    """Interest of a cash account: today's rate, optionally a different one from a date."""

    rate: Decimal = ZERO
    next_rate: Decimal | None = None
    next_date: date | None = None
    cap: Decimal | None = None
    """Only the first ``cap`` of the balance earns interest."""
    tax_rate: Decimal = ZERO
    """Share of the interest paid as tax; the interest is credited net of it."""

    def for_month(self, month_start: date) -> Decimal:
        """The annual rate in force over the month, weighted by days if it changes inside it."""
        if self.next_rate is None or self.next_date is None:
            return self.rate
        days = month_end(month_start).day
        if self.next_date <= month_start:
            return self.next_rate
        if self.next_date > month_end(month_start):
            return self.rate
        before = (self.next_date - month_start).days
        return (self.rate * before + self.next_rate * (days - before)) / days


@dataclass(frozen=True, slots=True)
class CashAccount:
    id: int
    name: str
    balance: Decimal
    rate: CashRate = field(default_factory=CashRate)


@dataclass(frozen=True, slots=True)
class FundAccount:
    id: int
    name: str
    value: Decimal
    annual_return: Decimal
    """Net annual return assumed (an assumption, not a promise)."""
    basis: Decimal | None = None
    """What was paid in so far (the base for a gain); ``None`` means the current value."""


@dataclass(frozen=True, slots=True)
class LoanAccount:
    id: int
    name: str
    outstanding: Decimal
    annual_rate: Decimal
    payment: Decimal
    """Regular total monthly payment."""
    first_payment: date
    """From this month on the regular payment is due."""


@dataclass(frozen=True, slots=True)
class Universe:
    cash: tuple[CashAccount, ...] = ()
    funds: tuple[FundAccount, ...] = ()
    loans: tuple[LoanAccount, ...] = ()

    def names(self) -> dict[int, str]:
        names = {a.id: a.name for a in self.cash}
        names.update({a.id: a.name for a in self.funds})
        names.update({a.id: a.name for a in self.loans})
        return names


@dataclass(frozen=True, slots=True)
class MonthResult:
    month: date
    """Month end."""
    balances: dict[int, Decimal]
    """Cash balance, fund value or loan outstanding of every account, after the month."""
    allocations: tuple[Decimal, ...]
    """Amount each step took this month (same order as the plan's steps)."""
    unallocated: Decimal
    """Cash held aside that no step took (cumulative; negative after a shortfall)."""
    interest_earned: Decimal
    """Interest credited on cash accounts, after tax."""
    loan_interest: Decimal
    regular_payments: Decimal
    shortfall: Decimal
    """What the surplus failed to cover of the regular loan payments this month."""
    bonuses: Decimal = ZERO
    """Step bonuses credited this month."""
    loan_interests: dict[int, Decimal] = field(default_factory=dict)
    """Interest charged this month by each loan that was charged."""
    taxes: Decimal = ZERO
    """Tax paid this month on the gain of funds that were sold."""
    inflows: Decimal = ZERO
    """Money that arrived this month from outside (``inflow`` steps)."""


@dataclass(frozen=True, slots=True)
class Simulation:
    plan: AllocationPlan
    universe: Universe
    months: tuple[MonthResult, ...]
    wealth: tuple[Decimal, ...]
    """Net worth of the accounts involved after each month (cash + funds + aside - loans)."""
    loan_payoff: dict[int, date | None]
    """Month end each loan reaches zero (``None`` if not within the horizon)."""
    target_reached: dict[int, date | None]
    """For each ``min_balance`` step (by index), the first month end the target was met."""
    warnings: tuple[str, ...]
    fund_gains: Decimal = ZERO
    """Final value of the funds above what was paid in (what a sale would be taxed on)."""

    @property
    def final_wealth(self) -> Decimal:
        return self.wealth[-1] if self.wealth else ZERO

    @property
    def total_interest_earned(self) -> Decimal:
        return sum((m.interest_earned for m in self.months), ZERO)

    @property
    def total_inflows(self) -> Decimal:
        return sum((m.inflows for m in self.months), ZERO)

    def net_value(self, gains_tax_rate: Decimal) -> Decimal:
        """After-tax wealth without the money that arrived from outside: what a plan did with
        what it had, comparable between plans that expect different inflows."""
        return self.after_tax_wealth(gains_tax_rate) - self.total_inflows

    @property
    def total_taxes(self) -> Decimal:
        return sum((m.taxes for m in self.months), ZERO)

    @property
    def total_bonus(self) -> Decimal:
        return sum((m.bonuses for m in self.months), ZERO)

    def after_tax_wealth(self, gains_tax_rate: Decimal) -> Decimal:
        """Final wealth minus the tax that selling every fund would trigger on its gain."""
        return self.final_wealth - gains_tax_rate * self.fund_gains

    @property
    def total_loan_interest(self) -> Decimal:
        return sum((m.loan_interest for m in self.months), ZERO)

    def contributed(self, step_index: int) -> Decimal:
        return sum((m.allocations[step_index] for m in self.months), ZERO)


def step_problem(
    step: Step,
    kind: str | None,
    source_kind: str | None = None,
    backup_kind: str | None = None,
) -> str | None:
    """Why a step cannot run against an account of ``kind`` (``cash``, ``fund``, ``loan`` or
    ``None`` for an unknown account), or ``None`` if it is fine. ``source_kind`` is the kind of
    the account a transfer takes its money from, ``backup_kind`` the kind of its backup."""
    if kind is None:
        return "its account is not available for planning"
    if step.backup_id is not None:
        if step.kind not in (StepKind.TRANSFER, StepKind.INFLOW):
            return "a backup account only applies to a transfer or an inflow"
        if backup_kind not in ("cash", "fund"):
            return "the backup account must be a cash account or a fund"
        if step.backup_id == step.account_id:
            return "the backup account must differ from the destination"
    if step.kind is StepKind.INFLOW:
        if step.amount is None or step.amount <= 0:
            return "an inflow needs a positive amount"
        if step.start is None:
            return "an inflow needs the date the money arrives"
    if step.kind is StepKind.TRANSFER:
        if step.source_id is None or source_kind not in ("cash", "fund"):
            return "a transfer needs a cash account or a fund to take the money from"
        if step.source_id == step.account_id:
            return "a transfer needs two different accounts"
        if step.amount is not None and step.amount <= 0:
            return "a transfer amount must be positive (leave it empty to move everything)"
    if step.kind is StepKind.LOAN and kind != "loan":
        return "an extra loan payment needs a loan account"
    if step.kind is StepKind.MIN_BALANCE:
        if kind == "loan":
            return "a minimum balance needs a cash or fund account"
        if step.amount is None or step.amount < 0:
            return "a minimum balance needs a target amount"
    if step.kind is StepKind.FIXED and (step.amount is None or step.amount <= 0):
        return "a fixed amount needs a positive monthly amount"
    if step.bonus is not None:
        if step.kind is not StepKind.FIXED:
            return "a bonus only applies to a fixed monthly amount"
        if kind == "loan" or step.bonus < 0:
            return "a bonus needs a cash or fund account and cannot be negative"
    return None


class _Books:
    """Mutable balances of one simulation run."""

    def __init__(self, universe: Universe) -> None:
        self.universe = universe
        self.cash = {a.id: a.balance for a in universe.cash}
        self.funds = {a.id: a.value for a in universe.funds}
        self.basis = {a.id: a.value if a.basis is None else a.basis for a in universe.funds}
        self.loans = {a.id: a.outstanding for a in universe.loans}

    def balance(self, account_id: int) -> Decimal:
        """Cash balance or fund value (what a minimum balance is measured on)."""
        return self.cash[account_id] if account_id in self.cash else self.funds[account_id]

    def kind_of(self, account_id: int) -> str | None:
        if account_id in self.cash:
            return "cash"
        if account_id in self.funds:
            return "fund"
        return "loan" if account_id in self.loans else None

    def problem(self, step: Step) -> str | None:
        source = None if step.source_id is None else self.kind_of(step.source_id)
        backup = None if step.backup_id is None else self.kind_of(step.backup_id)
        return step_problem(step, self.kind_of(step.account_id), source, backup)

    def deliver(self, step: Step, net: Decimal) -> tuple[Decimal, Decimal]:
        """Put ``net`` money into the step's destination. A loan takes only what it owes; the
        rest goes to the backup account if there is one. Returns (delivered to the destination,
        left over with nowhere to go)."""
        if step.account_id in self.loans:
            paid = min(net, self.loans[step.account_id])
            self.loans[step.account_id] -= paid
            extra = net - paid
            if extra > 0 and step.backup_id is not None:
                self.credit(step.backup_id, extra)
                extra = ZERO
            return paid, extra
        self.credit(step.account_id, net)
        return net, ZERO

    def transfer(self, step: Step, tax_rate: Decimal) -> tuple[Decimal, Decimal, Decimal, bool]:
        """Move money for a transfer step.

        Returns (delivered to the destination, tax paid, left over because a loan could not take
        it all, whether a taxable gain was sold with no tax rate set).
        """
        assert step.source_id is not None
        source = step.source_id
        available = self.balance(source)
        gross = available if step.amount is None else min(step.amount, available)
        if gross <= 0:
            return ZERO, ZERO, ZERO, False
        tax = ZERO
        untaxed_gain = False
        if source in self.funds:
            value, basis = self.funds[source], self.basis[source]
            share = max(ZERO, value - basis) / value
            tax = to_cents(gross * share * tax_rate)
            untaxed_gain = tax_rate == 0 and share > 0
            self.basis[source] = basis - basis * gross / value
            self.funds[source] = value - gross
        else:
            self.cash[source] -= gross
        delivered, leftover = self.deliver(step, gross - tax)
        return delivered, tax, leftover, untaxed_gain

    def apply(self, step: Step, remaining: Decimal) -> Decimal:
        """Move money for one step; returns how much it took."""
        if remaining <= 0 or step.kind in ONE_OFF or self.problem(step) is not None:
            return ZERO
        if step.kind is StepKind.FIXED:
            wanted = step.amount or ZERO
        elif step.kind is StepKind.MIN_BALANCE:
            wanted = max(ZERO, (step.amount or ZERO) - self.balance(step.account_id))
        else:  # LOAN and REST take everything that is left
            wanted = remaining
        take = min(remaining, wanted)
        if step.account_id in self.loans:
            take = min(take, self.loans[step.account_id])
            self.loans[step.account_id] -= take
        else:
            self.credit(step.account_id, take)
        return max(ZERO, take)

    def credit(self, account_id: int, amount: Decimal, *, paid_in: bool = True) -> None:
        """Add money to a cash account or a fund. Money you paid in raises a fund's basis; a bonus
        does not, so it is taxed as a gain when the fund is sold (the cautious choice)."""
        if account_id in self.cash:
            self.cash[account_id] += amount
        else:
            self.funds[account_id] += amount
            if paid_in:
                self.basis[account_id] += amount

    def fund_gains(self) -> Decimal:
        return sum((max(ZERO, v - self.basis[i]) for i, v in self.funds.items()), ZERO)

    def wealth(self, aside: Decimal) -> Decimal:
        return (
            sum(self.cash.values(), ZERO)
            + sum(self.funds.values(), ZERO)
            + aside
            - sum(self.loans.values(), ZERO)
        )


def simulate(
    *,
    universe: Universe,
    plan: AllocationPlan,
    surplus: Decimal,
    start: date,
    months: int,
    gains_tax_rate: Decimal = ZERO,
) -> Simulation:
    """Run ``plan`` for ``months`` months; the first month is the one containing ``start``."""
    books = _Books(universe)
    warnings = [
        f"Step {i + 1} is ignored: {problem}."
        for i, step in enumerate(plan.steps)
        if (problem := books.problem(step)) is not None
    ]
    first_month = start.replace(day=1)
    payoff: dict[int, date | None] = {
        loan.id: first_month if loan.outstanding <= 0 else None for loan in universe.loans
    }
    reached: dict[int, date | None] = {
        i: None for i, s in enumerate(plan.steps) if s.kind is StepKind.MIN_BALANCE
    }
    aside = ZERO
    done: set[int] = set()
    results: list[MonthResult] = []
    wealth: list[Decimal] = []

    for m in range(months):
        month_start = add_months(first_month, m)
        day = month_end(month_start)
        earned = loan_interest = regular = ZERO
        loan_interests: dict[int, Decimal] = {}

        for account in universe.cash:
            base = books.cash[account.id]
            if account.rate.cap is not None:
                base = min(base, account.rate.cap)
            gross = to_cents(max(ZERO, base) * account.rate.for_month(month_start) / TWELVE)
            interest = to_cents(gross * (1 - account.rate.tax_rate))
            books.cash[account.id] += interest
            earned += interest
        for fund in universe.funds:
            books.funds[fund.id] *= 1 + monthly_rate(fund.annual_return)
        for loan in universe.loans:
            outstanding = books.loans[loan.id]
            if outstanding <= 0 or month_start < loan.first_payment.replace(day=1):
                continue
            interest = to_cents(outstanding * loan.annual_rate / TWELVE)
            principal = min(outstanding, max(ZERO, loan.payment - interest))
            books.loans[loan.id] = outstanding - principal
            loan_interest += interest
            loan_interests[loan.id] = interest
            regular += interest + principal

        # Transfers due this month: money moves between accounts, taxed if a fund is sold.
        moved: dict[int, Decimal] = {}
        taxes = inflows = ZERO
        for index, step in enumerate(plan.steps):
            if step.kind not in ONE_OFF or index in done or books.problem(step):
                continue
            if step.start is not None and month_start < step.start.replace(day=1):
                continue
            done.add(index)
            if step.kind is StepKind.INFLOW:
                assert step.amount is not None
                delivered, leftover = books.deliver(step, step.amount)
                moved[index] = delivered
                inflows += step.amount
                aside += leftover
                continue
            delivered, tax, leftover, untaxed = books.transfer(step, gains_tax_rate)
            moved[index] = delivered
            taxes += tax
            aside += leftover
            if delivered + tax + leftover == 0:
                warnings.append(f"Step {index + 1} moved nothing: the account was empty.")
            if untaxed:
                warnings.append(
                    f"Step {index + 1} sells a fund with a gain but no tax rate on fund gains "
                    "is set (Projections page), so the sale is untaxed here."
                )

        # The regular loan payments are committed before anything else.
        available = surplus - regular
        shortfall = max(ZERO, -available)
        if shortfall > 0:
            aside -= shortfall
            available = ZERO
        remaining = available

        taken: list[Decimal] = []
        bonuses = ZERO
        for index, step in enumerate(plan.steps):
            if step.kind in ONE_OFF:
                taken.append(moved.get(index, ZERO))
                continue
            take = books.apply(step, remaining)
            taken.append(take)
            remaining -= take
            if (
                step.kind is StepKind.FIXED
                and step.bonus
                and step.amount is not None
                and take >= step.amount
                and books.problem(step) is None
            ):
                books.credit(step.account_id, step.bonus, paid_in=False)
                bonuses += step.bonus
            if (
                step.kind is StepKind.MIN_BALANCE
                and reached.get(index) is None
                and step.amount is not None
                and step.account_id not in books.loans
                and books.balance(step.account_id) >= step.amount
            ):
                reached[index] = day
        aside += remaining

        for loan in universe.loans:
            if books.loans[loan.id] <= 0 and payoff[loan.id] is None:
                payoff[loan.id] = day

        results.append(
            MonthResult(
                month=day,
                balances={**books.cash, **books.funds, **books.loans},
                allocations=tuple(taken),
                unallocated=aside,
                interest_earned=earned,
                loan_interest=loan_interest,
                regular_payments=regular,
                shortfall=shortfall,
                bonuses=bonuses,
                loan_interests=loan_interests,
                taxes=taxes,
                inflows=inflows,
            )
        )
        wealth.append(books.wealth(aside))
        if shortfall > 0:
            warnings.append(
                f"{day:%Y-%m}: the surplus does not cover the regular loan payments "
                f"(short by {to_cents(shortfall)}); taken from the money set aside."
            )
    return Simulation(
        plan=plan,
        universe=universe,
        months=tuple(results),
        wealth=tuple(wealth),
        loan_payoff=payoff,
        target_reached=reached,
        warnings=tuple(dict.fromkeys(warnings)),
        fund_gains=books.fund_gains(),
    )


def compare(simulations: Sequence[Simulation], gains_tax_rate: Decimal = ZERO) -> tuple[int, ...]:
    """Indices of the simulations from the highest final wealth to the lowest.

    With a tax rate on fund gains the ranking is by wealth after that tax, leaving out money
    that arrives from outside (inflows) so plans are judged on what they do with it.
    """
    return tuple(
        sorted(
            range(len(simulations)),
            key=lambda i: simulations[i].net_value(gains_tax_rate),
            reverse=True,
        )
    )
