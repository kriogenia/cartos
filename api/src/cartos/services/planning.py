"""Planning use case: your accounts and rules in, a comparison of allocation plans out."""

from __future__ import annotations

import statistics
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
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
    Universe,
    compare,
    simulate,
    step_problem,
)
from cartos.domain.classification import Classifier, Role
from cartos.domain.funds import reference_date
from cartos.domain.ledger import AccountKind, Ledger, TransactionKind
from cartos.domain.loans import add_months
from cartos.domain.money import to_cents
from cartos.domain.periods import month_start
from cartos.domain.plans import (
    AccountPlan,
    CashTerms,
    LoanTerms,
    PlanningSettings,
    ProjectionSettings,
)
from cartos.services.funds import fund_accounts, fund_summaries
from cartos.services.loans import LoanReport, WhatIfRequest, build_loans, loan_accounts

ZERO = Decimal(0)
CASH_KINDS = (AccountKind.BANK, AccountKind.CASH)
SUGGESTION_MONTHS = 6
MIN_SUGGESTION_MONTHS = 3


@dataclass(frozen=True, slots=True)
class AccountOption:
    """An account a plan step can point at."""

    id: int
    name: str
    kind: str
    """``cash``, ``fund`` or ``loan``."""
    balance: Decimal
    """Cash balance, fund value, or amount still owed."""
    rate: Decimal | None
    """Cash interest, assumed fund return, or loan rate."""
    usable: bool
    note: str | None = None
    suggested_bonus: Decimal | None = None
    """Typical monthly saveback this fund received recently (a bonus a fixed step can claim)."""
    history_return: Decimal | None = None
    """A fund's own time-weighted return per year so far (needs a year of history)."""
    history_months: int = 0


@dataclass(frozen=True, slots=True)
class YieldRow:
    """What a euro earns (or saves) in each place, to compare destinations."""

    option: AccountOption
    rate: Decimal
    next_rate: Decimal | None
    next_date: date | None
    cap: Decimal | None
    certain: bool
    """True for a loan's interest saved or a bank's interest; False for a fund's assumed return."""
    net_rate: Decimal
    """The rate after tax on the interest (equal to ``rate`` where nothing is taxed)."""
    net_next_rate: Decimal | None
    bonus: Decimal | None
    """Typical monthly bonus (saveback) received on top of the return, if any."""


@dataclass(frozen=True, slots=True)
class SurplusSuggestion:
    amount: Decimal | None
    months_used: int


@dataclass(frozen=True, slots=True)
class PlanReport:
    plan: AllocationPlan
    simulation: Simulation
    rank: int
    delta_vs_best: Decimal
    gain_vs_reference: Decimal
    """Ranking value minus keeping the surplus as cash."""
    ranking_value: Decimal
    """What plans are ranked on: final wealth, after tax on fund gains when a rate is set."""


@dataclass(frozen=True, slots=True)
class PlanningReport:
    as_of: date | None
    start: date | None
    horizon_years: int
    settings: PlanningSettings
    suggestion: SurplusSuggestion
    options: tuple[AccountOption, ...]
    cash_terms: tuple[CashTerms, ...]
    regular_payments: tuple[tuple[str, Decimal], ...]
    """Regular monthly loan payments taken from the surplus before any step."""
    yields: tuple[YieldRow, ...]
    plans: tuple[PlanReport, ...]
    reference: Simulation | None
    """Keeping the whole surplus as cash: the baseline each plan is measured against."""
    gains_tax_rate: Decimal
    """Tax rate on fund gains used for the ranking (0 = pre-tax)."""
    warnings: tuple[str, ...]


def suggest_surplus(ledger: Ledger, today: date) -> SurplusSuggestion:
    """Median of the last six full months of income minus spending, before any loan payment.

    Counts bank and cash accounts only. Loan interest is left out of spending (loan payments are
    committed by the planner), and transfers (loan principal, savings, investments) are not
    spending. A median keeps one-off months (a car purchase, a reconciliation) from distorting
    it. ``None`` when there are fewer than three months with income.
    """
    kinds = {a.id: a.kind for a in ledger.accounts}
    this_month = month_start(today)
    months = [add_months(this_month, -n) for n in range(SUGGESTION_MONTHS, 0, -1)]
    net: dict[date, Decimal] = {m: ZERO for m in months}
    earned: set[date] = set()
    loan_interest_ids: set[int] = set()
    for transfer in ledger.transfers():
        if kinds[transfer.to_account_id] in (AccountKind.MORTGAGE, AccountKind.LOAN):
            loan_interest_ids.update(e.id for e in transfer.linked_expenses)
    for t in ledger.transactions:
        if t.scheduled or kinds[t.account_id] not in CASH_KINDS:
            continue
        m = month_start(t.date.date())
        if m not in net:
            continue
        if t.kind is TransactionKind.INCOME:
            net[m] += t.amount
            earned.add(m)
        elif t.kind is TransactionKind.EXPENSE and t.id not in loan_interest_ids:
            net[m] += t.amount
    values = [net[m] for m in months if m in earned]
    if len(values) < MIN_SUGGESTION_MONTHS:
        return SurplusSuggestion(None, len(values))
    return SurplusSuggestion(to_cents(Decimal(statistics.median(values))), len(values))


def validate_steps(
    ledger: Ledger,
    treasury_accounts: Collection[str],
    loan_terms: Mapping[int, LoanTerms],
    steps: Sequence[Step],
) -> list[str]:
    """Problems that make a step unusable (empty when the plan can be saved)."""
    kinds: dict[int, str] = {a.id: "cash" for a in ledger.accounts if a.kind in CASH_KINDS}
    kinds.update({a.id: "fund" for a in fund_accounts(ledger, treasury_accounts)})
    kinds.update({a.id: "loan" for a in loan_accounts(ledger)})
    return [
        f"Step {i + 1}: {problem}."
        for i, step in enumerate(steps)
        if (
            problem := step_problem(
                step,
                kinds.get(step.account_id),
                None if step.source_id is None else kinds.get(step.source_id),
                None if step.backup_id is None else kinds.get(step.backup_id),
            )
        )
        is not None
    ]


def typical_saveback(
    ledger: Ledger, classifier: Classifier, account_id: int, today: date
) -> Decimal | None:
    """Average monthly saveback an account received over the last six full months.

    Averaged over the months that had one; needs at least two of them.
    """
    this_month = month_start(today)
    months = {add_months(this_month, -n) for n in range(1, SUGGESTION_MONTHS + 1)}
    per_month: dict[date, Decimal] = {}
    for t in ledger.account_transactions(account_id):
        m = month_start(t.date.date())
        if m in months and t.amount > 0 and classifier.role(t) is Role.SAVEBACK:
            per_month[m] = per_month.get(m, ZERO) + t.amount
    if len(per_month) < MIN_SUGGESTION_MONTHS - 1:
        return None
    return to_cents(sum(per_month.values(), ZERO) / len(per_month))


def _cash_rate(terms: CashTerms | None) -> CashRate:
    if terms is None:
        return CashRate()
    return CashRate(terms.rate, terms.next_rate, terms.next_rate_date, terms.cap, terms.tax_rate)


def build_planning(
    ledger: Ledger,
    classifier: Classifier,
    *,
    treasury_accounts: Collection[str],
    plans: Sequence[AllocationPlan],
    cash_terms: Mapping[int, CashTerms],
    fund_plans: Mapping[int, AccountPlan],
    loan_terms: Mapping[int, LoanTerms],
    settings: PlanningSettings,
    projection_settings: ProjectionSettings,
    horizon_years: int,
) -> PlanningReport:
    today = reference_date(ledger)
    if today is None:
        empty = SurplusSuggestion(None, 0)
        return PlanningReport(
            None, None, horizon_years, settings, empty, (), (), (), (), (), None, ZERO, ()
        )
    warnings: list[str] = []

    loan_reports = {
        r.account.id: r
        for r in build_loans(
            ledger, loan_terms, WhatIfRequest(), projection_settings.default_annual_return
        )
    }
    options: dict[int, AccountOption] = {}
    for account in ledger.accounts:
        if account.hidden:
            continue
        if account.kind in CASH_KINDS:
            terms = cash_terms.get(account.id)
            options[account.id] = AccountOption(
                account.id,
                account.name,
                "cash",
                to_cents(ledger.balance(account.id)),
                terms.rate if terms else ZERO,
                True,
            )
    summaries = fund_summaries(ledger, classifier, treasury_accounts)
    history = {f.account.id: f for f in summaries}
    for account in fund_accounts(ledger, treasury_accounts):
        fund_plan = fund_plans.get(account.id)
        rate = (
            fund_plan.annual_return
            if fund_plan and fund_plan.annual_return is not None
            else projection_settings.default_annual_return
        )
        options[account.id] = AccountOption(
            account.id,
            account.name,
            "fund",
            to_cents(ledger.balance(account.id)),
            rate,
            True,
            suggested_bonus=typical_saveback(ledger, classifier, account.id, today),
            history_return=history[account.id].annualised_twr if account.id in history else None,
            history_months=history[account.id].months if account.id in history else 0,
        )
    for loan_id, report in loan_reports.items():
        usable = _loan_usable(report)
        options[loan_id] = AccountOption(
            loan_id,
            report.account.name,
            "loan",
            report.outstanding,
            report.rate,
            usable,
            None if usable else "needs its rate and payment (Loans page)",
        )

    # What was paid in so far (own contributions and bonuses): the base for a taxable gain.
    basis = {f.account.id: f.contributions + f.saveback for f in summaries}
    referenced = {step.account_id for plan in plans for step in plan.steps} | {
        extra
        for plan in plans
        for step in plan.steps
        for extra in (step.source_id, step.backup_id)
        if extra is not None
    }
    universe = Universe(
        cash=tuple(
            CashAccount(o.id, o.name, o.balance, _cash_rate(cash_terms.get(o.id)))
            for o in options.values()
            if o.kind == "cash" and o.id in referenced
        ),
        funds=tuple(
            FundAccount(o.id, o.name, o.balance, o.rate or ZERO, basis.get(o.id))
            for o in options.values()
            if o.kind == "fund" and o.id in referenced
        ),
        loans=tuple(
            _loan_account(loan_reports[o.id])
            for o in options.values()
            if o.kind == "loan" and o.usable
        ),
    )
    for option in options.values():
        if option.kind == "loan" and not option.usable and option.balance > 0:
            warnings.append(f"{option.name} is left out of the plans: {option.note}.")

    start = month_start(today)
    months = horizon_years * 12
    gains_tax = projection_settings.tax_rate
    reference = simulate(
        universe=universe,
        plan=AllocationPlan("Keep it as cash", ()),
        surplus=settings.monthly_surplus,
        start=start,
        months=months,
    )
    simulations = [
        simulate(
            universe=universe,
            plan=p,
            surplus=settings.monthly_surplus,
            start=start,
            months=months,
            gains_tax_rate=gains_tax,
        )
        for p in plans
    ]
    order = compare(simulations, gains_tax)
    value = [sim.net_value(gains_tax) for sim in simulations]
    best = value[order[0]] if simulations else ZERO
    reference_value = reference.net_value(gains_tax)
    reports = tuple(
        PlanReport(
            plan=plans[i],
            simulation=simulations[i],
            rank=order.index(i) + 1,
            delta_vs_best=value[i] - best,
            gain_vs_reference=value[i] - reference_value,
            ranking_value=value[i],
        )
        for i in range(len(plans))
    )

    yields = tuple(
        sorted(
            (
                _yield_row(o, cash_terms.get(o.id), loan_reports.get(o.id))
                for o in options.values()
                if o.usable and (o.kind != "loan" or o.balance > 0)
            ),
            key=lambda y: y.net_rate,
            reverse=True,
        )
    )
    return PlanningReport(
        as_of=today,
        start=start,
        horizon_years=horizon_years,
        settings=settings,
        suggestion=suggest_surplus(ledger, today),
        options=tuple(options.values()),
        cash_terms=tuple(cash_terms.values()),
        regular_payments=tuple((loan.name, loan.payment) for loan in universe.loans),
        yields=yields,
        plans=reports,
        reference=reference,
        gains_tax_rate=gains_tax,
        warnings=tuple(warnings),
    )


def _loan_usable(report: LoanReport) -> bool:
    return (
        report.rate is not None
        and report.payment is not None
        and report.first_payment is not None
        and report.outstanding > 0
        and report.baseline is not None
        and report.baseline.repaid
    )


def _loan_account(report: LoanReport) -> LoanAccount:
    assert report.rate is not None and report.payment is not None and report.first_payment
    return LoanAccount(
        report.account.id,
        report.account.name,
        report.outstanding,
        report.rate,
        report.payment,
        report.first_payment,
    )


def _yield_row(option: AccountOption, terms: CashTerms | None, loan: LoanReport | None) -> YieldRow:
    if option.kind == "cash":
        tax = terms.tax_rate if terms else ZERO
        rate = terms.rate if terms else ZERO
        next_rate = terms.next_rate if terms else None
        return YieldRow(
            option,
            rate,
            next_rate,
            terms.next_rate_date if terms else None,
            terms.cap if terms else None,
            certain=True,
            net_rate=rate * (1 - tax),
            net_next_rate=None if next_rate is None else next_rate * (1 - tax),
            bonus=None,
        )
    if option.kind == "loan":
        assert loan is not None and loan.rate is not None
        return YieldRow(option, loan.rate, None, None, None, True, loan.rate, None, None)
    rate = option.rate or ZERO
    return YieldRow(option, rate, None, None, None, False, rate, None, option.suggested_bonus)
