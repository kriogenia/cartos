"""Loan use case: infer terms from Bluecoins, amortize, and answer the what-ifs."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from cartos.domain.funds import reference_date
from cartos.domain.ledger import Account, AccountKind, Ledger, Transfer
from cartos.domain.loans import (
    Amortization,
    BreakEven,
    LoanPoint,
    PrepayComparison,
    WhatIf,
    add_months,
    amortize,
    insurance_break_even,
    monthly_payment,
    prepay_vs_invest,
    what_if,
)
from cartos.domain.money import to_cents, to_rate
from cartos.domain.periods import end_of_day, month_end, months_between
from cartos.domain.plans import LoanTerms

ZERO = Decimal(0)
RATE_TOLERANCE = Decimal("0.0005")


@dataclass(frozen=True, slots=True)
class WhatIfRequest:
    extra_monthly: Decimal = ZERO
    lump_amount: Decimal = ZERO
    lump_date: date | None = None
    lump_lowers_payment: bool = False
    invest_return: Decimal | None = None
    """Net annual return for the prepay-versus-invest comparison (default: the projections')."""

    @property
    def active(self) -> bool:
        return self.extra_monthly > 0 or self.lump_amount > 0


@dataclass(frozen=True, slots=True)
class ScheduleCheck:
    """What the Bluecoins scheduled payments say, to compare with the real amortization."""

    payments: int
    last_date: date
    principal_total: Decimal
    unpaid_at_end: Decimal
    """Outstanding now minus the principal the schedule repays (positive = debt left over)."""
    flat_split: bool
    """True when every scheduled payment repeats the same principal/interest split."""


@dataclass(frozen=True, slots=True)
class LoanReport:
    account: Account
    outstanding: Decimal
    rate: Decimal | None
    rate_source: str | None
    """``plan`` (entered by the user) or ``bluecoins`` (inferred from the recorded interest)."""
    payment: Decimal | None
    payment_source: str | None
    """``plan``, ``schedule`` (first scheduled payment), ``history`` (last real payment) or
    ``estimate`` (worked out from the rate and the maturity date)."""
    first_payment: date | None
    baseline: Amortization | None
    what_if: WhatIf | None
    prepay: PrepayComparison | None
    break_even: BreakEven | None
    schedule: ScheduleCheck | None
    terms: LoanTerms | None
    warnings: tuple[str, ...]
    history: tuple[LoanPoint, ...] = ()
    """Month-ends from the first row of the loan until today."""
    principal_paid: Decimal = ZERO
    interest_paid: Decimal = ZERO
    original: Decimal = ZERO
    """Principal at the start: what is owed now plus the principal already repaid."""


def loan_accounts(ledger: Ledger) -> list[Account]:
    """Visible mortgage and loan accounts."""
    return [
        a
        for a in ledger.accounts
        if a.kind in (AccountKind.MORTGAGE, AccountKind.LOAN) and not a.hidden
    ]


def _next_payment_day(today: date, day: int) -> date:
    """The first date after ``today`` that falls on ``day`` of a month (clamped to its length)."""
    for offset in range(3):
        first = add_months(today.replace(day=1), offset)
        candidate = first.replace(day=min(day, month_end(first).day))
        if candidate > today:
            return candidate
    raise AssertionError("a payment day always occurs within three months")


def _payments_until(first: date, maturity: date) -> int:
    """Monthly payments from ``first`` up to and including the one in ``maturity``'s month."""
    return (maturity.year - first.year) * 12 + maturity.month - first.month + 1


def _interest(transfer: Transfer) -> Decimal:
    """Interest booked with a payment: the expenses linked to the transfer."""
    return sum((-e.amount for e in transfer.linked_expenses), ZERO)


def _money(value: Decimal) -> str:
    return f"{to_cents(value):,.2f}"


def _infer_rate(ledger: Ledger, loan: Account, real: list[Transfer]) -> Decimal | None:
    """Annual rate from the last real payment: ``interest x 12 / balance before the payment``."""
    last = next((t for t in reversed(real) if _interest(t) > 0), None)
    if last is None:
        return None
    after = -ledger.balance(loan.id, as_of=end_of_day(last.date.date()))
    before = after + last.amount
    return to_rate(_interest(last) * 12 / before) if before > 0 else None


def loan_history(
    ledger: Ledger, loan: Account, real: list[Transfer], today: date | None
) -> tuple[LoanPoint, ...]:
    """Month-end balances and cumulative principal / interest paid since the loan was opened."""
    rows = ledger.account_transactions(loan.id)
    if not rows or today is None:
        return ()
    points: list[LoanPoint] = []
    for month in months_between(rows[0].date.date(), today):
        day = min(month_end(month), today)
        paid = [t for t in real if t.date.date() <= day]
        points.append(
            LoanPoint(
                date=day,
                balance=to_cents(-ledger.balance(loan.id, as_of=end_of_day(day))),
                principal_paid=to_cents(sum((t.amount for t in paid), ZERO)),
                interest_paid=to_cents(sum((_interest(t) for t in paid), ZERO)),
            )
        )
    return tuple(points)


def build_loans(
    ledger: Ledger,
    terms_by_loan: Mapping[int, LoanTerms],
    request: WhatIfRequest,
    default_invest_return: Decimal,
) -> tuple[LoanReport, ...]:
    today = reference_date(ledger)
    transfers = ledger.transfers()
    reports: list[LoanReport] = []
    for loan in loan_accounts(ledger):
        outstanding = to_cents(-ledger.balance(loan.id))
        into = [t for t in transfers if t.to_account_id == loan.id]
        real = [t for t in into if not t.scheduled]
        scheduled = [t for t in into if t.scheduled]
        terms = terms_by_loan.get(loan.id)
        history = loan_history(ledger, loan, real, today)
        principal_paid = sum((t.amount for t in real), ZERO)
        interest_paid = sum((_interest(t) for t in real), ZERO)
        maturity = terms.maturity_date if terms else None
        warnings: list[str] = []

        inferred = _infer_rate(ledger, loan, real)
        if terms and terms.annual_rate is not None:
            rate, rate_source = terms.annual_rate, "plan"
            if inferred is not None and abs(inferred - rate) > RATE_TOLERANCE:
                warnings.append(
                    f"The rate you entered ({rate:.4%}) differs from the {inferred:.4%} "
                    "implied by the interest recorded in Bluecoins."
                )
        elif inferred is not None:
            rate, rate_source = inferred, "bluecoins"
        else:
            rate, rate_source = None, None

        if scheduled:
            first_payment: date | None = scheduled[0].date.date()
        elif real:
            first_payment = add_months(real[-1].date.date(), 1)
        elif today is not None:
            # A loan that has not been charged yet: payments fall on the maturity date's day.
            first_payment = (
                _next_payment_day(today, maturity.day) if maturity else add_months(today, 1)
            )
        else:
            first_payment = None

        if terms and terms.monthly_payment is not None:
            payment, payment_source = terms.monthly_payment, "plan"
        elif scheduled:
            payment, payment_source = scheduled[0].amount + _interest(scheduled[0]), "schedule"
        elif real:
            payment, payment_source = real[-1].amount + _interest(real[-1]), "history"
        elif (
            maturity is not None
            and rate is not None
            and first_payment is not None
            and outstanding > 0
            and _payments_until(first_payment, maturity) > 0
        ):
            count = _payments_until(first_payment, maturity)
            payment, payment_source = monthly_payment(outstanding, rate, count), "estimate"
            warnings.append(
                f"Estimated monthly payment: {count} payments from {first_payment:%Y-%m-%d} to "
                f"{maturity:%Y-%m-%d} at {rate:.2%}. Enter the real payment, or let the first "
                "charge be recorded in Bluecoins, to replace it."
            )
        else:
            payment, payment_source = None, None

        if not scheduled and not real and payment is not None and payment_source != "estimate":
            warnings.append(
                "No payments are scheduled in Bluecoins: assuming the first one next month."
            )

        check = None
        if scheduled:
            principal_total = sum((t.amount for t in scheduled), ZERO)
            splits = {(t.amount, _interest(t)) for t in scheduled}
            check = ScheduleCheck(
                payments=len(scheduled),
                last_date=scheduled[-1].date.date(),
                principal_total=principal_total,
                unpaid_at_end=outstanding - principal_total,
                flat_split=len(scheduled) > 1 and len(splits) == 1,
            )
            if check.flat_split:
                first = scheduled[0]
                warnings.append(
                    f"The Bluecoins schedule repeats the same split ({_money(first.amount)} "
                    f"principal / {_money(_interest(first))} interest) every month, but the real "
                    "split shifts towards principal as the balance falls. This page recalculates "
                    "it from the rate and the payment."
                )
            if check.unpaid_at_end > 1:
                warnings.append(
                    f"The Bluecoins schedule ends in {check.last_date:%Y-%m} and would repay only "
                    f"{_money(check.principal_total)} of the {_money(outstanding)} outstanding."
                )

        baseline = None
        scenario = None
        prepay = None
        break_even = None
        if outstanding > 0 and rate is not None and payment is not None and first_payment:
            baseline = amortize(
                balance=outstanding, annual_rate=rate, payment=payment, first_date=first_payment
            )
            if not baseline.repaid:
                warnings.append("The payment does not even cover the monthly interest.")
            elif (
                maturity is not None
                and payment_source != "estimate"
                and baseline.payoff_date is not None
                and abs(_payments_until(baseline.payoff_date, maturity) - 1) > 1
            ):
                warnings.append(
                    f"At this payment the loan ends in {baseline.payoff_date:%Y-%m}, but its "
                    f"maturity date is {maturity:%Y-%m-%d}."
                )
            elif request.active:
                lump_date = request.lump_date or first_payment
                scenario = what_if(
                    balance=outstanding,
                    annual_rate=rate,
                    payment=payment,
                    first_date=first_payment,
                    extra_monthly=request.extra_monthly,
                    lump_amount=request.lump_amount,
                    lump_date=lump_date,
                    lump_lowers_payment=request.lump_lowers_payment,
                )
                if request.extra_monthly > 0:
                    prepay = prepay_vs_invest(
                        baseline=baseline,
                        with_extra=amortize(
                            balance=outstanding,
                            annual_rate=rate,
                            payment=payment,
                            first_date=first_payment,
                            extra_monthly=request.extra_monthly,
                        ),
                        payment=payment,
                        extra_monthly=request.extra_monthly,
                        invest_return=request.invest_return
                        if request.invest_return is not None
                        else default_invest_return,
                    )
            if (
                baseline.repaid
                and terms
                and terms.unbonified_rate is not None
                and terms.insurance_monthly is not None
            ):
                break_even = insurance_break_even(
                    baseline.rows,
                    bonified_rate=rate,
                    unbonified_rate=terms.unbonified_rate,
                    monthly_cost=terms.insurance_monthly,
                )
        elif outstanding > 0:
            warnings.append(
                "Needs the annual rate and the monthly payment: enter them below "
                "(Bluecoins has no payments recorded for this loan yet)."
            )

        reports.append(
            LoanReport(
                account=loan,
                outstanding=outstanding,
                rate=rate,
                rate_source=rate_source,
                payment=payment,
                payment_source=payment_source,
                first_payment=first_payment,
                baseline=baseline,
                what_if=scenario,
                prepay=prepay,
                break_even=break_even,
                schedule=check,
                terms=terms,
                warnings=tuple(warnings),
                history=history,
                principal_paid=to_cents(principal_paid),
                interest_paid=to_cents(interest_paid),
                original=to_cents(outstanding + principal_paid),
            )
        )
    return tuple(reports)
