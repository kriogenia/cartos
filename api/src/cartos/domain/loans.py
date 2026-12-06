"""Loan amortization and what-if analysis (French system: a constant total payment).

Each month: ``interest = round(balance x annual_rate / 12)`` (to cents, as banks do), the rest of
the payment repays principal, so the split changes every month. This reproduces real payments
exactly (the mortgage's recorded interest equals ``balance x TIN / 12``), unlike a repeated
reminder, which freezes the first month's split.

What-ifs: extra monthly payments (always shorten the term), a lump sum that either shortens the
term or lowers the payment, prepay-versus-invest, and the break-even of keeping the products
(insurance) that earn a bonified rate. Money is exact ``Decimal``.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from cartos.domain.money import to_cents
from cartos.domain.periods import month_end
from cartos.domain.projections import monthly_rate

ZERO = Decimal(0)
TWELVE = Decimal(12)
MAX_MONTHS = 1200
"""Stop simulating after 100 years (a payment that never repays the loan)."""


def add_months(day: date, months: int) -> date:
    """The same day-of-month ``months`` later, clamped to the month's last day."""
    index = day.year * 12 + day.month - 1 + months
    year, month = divmod(index, 12)
    first = date(year, month + 1, 1)
    return first.replace(day=min(day.day, month_end(first).day))


def monthly_payment(principal: Decimal, annual_rate: Decimal, months: int) -> Decimal:
    """Constant payment that repays ``principal`` over ``months`` at a nominal annual rate."""
    if months <= 0:
        raise ValueError("months must be positive")
    r = annual_rate / TWELVE
    if r == 0:
        return to_cents(principal / months)
    return to_cents(principal * r / (1 - (1 + r) ** -months))


@dataclass(frozen=True, slots=True)
class LoanPoint:
    """What the loan looked like at a month-end in the past (cumulative paid amounts)."""

    date: date
    balance: Decimal
    """Outstanding principal."""
    principal_paid: Decimal
    interest_paid: Decimal


@dataclass(frozen=True, slots=True)
class PaymentRow:
    number: int
    date: date
    interest: Decimal
    principal: Decimal
    """Regular principal repayment (payment - interest)."""
    extra: Decimal
    """Extra principal paid this month (monthly extra and/or the lump sum)."""
    balance: Decimal
    """Outstanding principal after this month."""

    @property
    def payment(self) -> Decimal:
        """The regular payment (interest + principal); extra payments are separate."""
        return self.interest + self.principal

    @property
    def opening_balance(self) -> Decimal:
        return self.balance + self.principal + self.extra


@dataclass(frozen=True, slots=True)
class Amortization:
    rows: tuple[PaymentRow, ...]
    repaid: bool
    """False when the payment does not even cover the interest (it never repays the loan)."""
    payment_after_lump: Decimal | None = None
    """The recalculated regular payment, when a lump sum lowered the payment."""

    @property
    def months(self) -> int:
        return len(self.rows)

    @property
    def payoff_date(self) -> date | None:
        return self.rows[-1].date if self.repaid and self.rows else None

    @property
    def total_interest(self) -> Decimal:
        return sum((r.interest for r in self.rows), ZERO)

    @property
    def total_paid(self) -> Decimal:
        return sum((r.payment + r.extra for r in self.rows), ZERO)


def amortize(
    *,
    balance: Decimal,
    annual_rate: Decimal,
    payment: Decimal,
    first_date: date,
    extra_monthly: Decimal = ZERO,
    lump_amount: Decimal = ZERO,
    lump_date: date | None = None,
    lump_lowers_payment: bool = False,
) -> Amortization:
    """Month-by-month schedule from ``balance`` with the first payment on ``first_date``.

    ``lump_amount`` is paid in the month of ``lump_date`` (the first month if it is earlier).
    By default it shortens the term; with ``lump_lowers_payment`` the payment is recalculated so
    the loan still ends when it would have without it.
    """
    baseline_months = (
        amortize(
            balance=balance, annual_rate=annual_rate, payment=payment, first_date=first_date
        ).months
        if lump_lowers_payment and lump_amount > 0
        else 0
    )
    rate = annual_rate / TWELVE
    rows: list[PaymentRow] = []
    outstanding = balance
    current_payment = payment
    lump_pending = lump_amount > 0
    payment_after_lump: Decimal | None = None
    for number in range(1, MAX_MONTHS + 1):
        if outstanding <= 0:
            break
        day = add_months(first_date, number - 1)
        interest = to_cents(outstanding * rate)
        if (
            current_payment <= interest
            and extra_monthly + (lump_amount if lump_pending else 0) == 0
        ):
            return Amortization(tuple(rows), repaid=False)
        principal = min(outstanding, max(ZERO, current_payment - interest))
        remaining = outstanding - principal
        extra = min(remaining, extra_monthly)
        remaining -= extra
        if (
            lump_pending
            and lump_date is not None
            and (day.year, day.month)
            >= (
                lump_date.year,
                lump_date.month,
            )
        ):
            lump = min(remaining, lump_amount)
            extra += lump
            remaining -= lump
            lump_pending = False
            if lump_lowers_payment and remaining > 0 and baseline_months > number:
                current_payment = monthly_payment(remaining, annual_rate, baseline_months - number)
                payment_after_lump = current_payment
        rows.append(PaymentRow(number, day, interest, principal, extra, remaining))
        outstanding = remaining
    return Amortization(tuple(rows), outstanding <= 0, payment_after_lump)


@dataclass(frozen=True, slots=True)
class WhatIf:
    baseline: Amortization
    scenario: Amortization
    months_saved: int
    interest_saved: Decimal
    payment_after: Decimal | None
    """The new regular payment when a lump sum lowers the payment; ``None`` otherwise."""


def what_if(
    *,
    balance: Decimal,
    annual_rate: Decimal,
    payment: Decimal,
    first_date: date,
    extra_monthly: Decimal = ZERO,
    lump_amount: Decimal = ZERO,
    lump_date: date | None = None,
    lump_lowers_payment: bool = False,
) -> WhatIf | None:
    """Compare the plan as it stands with extra payments; ``None`` if the plan never repays."""
    baseline = amortize(
        balance=balance, annual_rate=annual_rate, payment=payment, first_date=first_date
    )
    if not baseline.repaid:
        return None
    scenario = amortize(
        balance=balance,
        annual_rate=annual_rate,
        payment=payment,
        first_date=first_date,
        extra_monthly=extra_monthly,
        lump_amount=lump_amount,
        lump_date=lump_date,
        lump_lowers_payment=lump_lowers_payment,
    )
    return WhatIf(
        baseline=baseline,
        scenario=scenario,
        months_saved=baseline.months - scenario.months,
        interest_saved=baseline.total_interest - scenario.total_interest,
        payment_after=scenario.payment_after_lump,
    )


@dataclass(frozen=True, slots=True)
class PrepayComparison:
    months: int
    """Horizon: the months the unchanged loan would still run."""
    budget: Decimal
    """Spent every month in both paths: the regular payment plus the extra amount."""
    prepay_pot: Decimal
    """Savings at the horizon if the extra goes to the loan (the freed budget is invested)."""
    invest_pot: Decimal
    """Savings at the horizon if the loan runs as planned and the extra is invested."""

    @property
    def advantage_of_investing(self) -> Decimal:
        """Positive: investing the extra ends richer; negative: prepaying does."""
        return self.invest_pot - self.prepay_pot


def prepay_vs_invest(
    *,
    baseline: Amortization,
    with_extra: Amortization,
    payment: Decimal,
    extra_monthly: Decimal,
    invest_return: Decimal,
) -> PrepayComparison | None:
    """Same monthly budget, two uses: pay the loan down faster, or invest the extra.

    Both paths spend ``payment + extra`` every month until the unchanged loan would end; what is
    not paid to the loan is invested at ``invest_return`` (net annual, compounded monthly, a
    deposit earning the month it is made). Taxes, risk and liquidity are not modelled: a loan's
    saving is certain, a market return is not.
    """
    if not baseline.repaid or not with_extra.repaid or extra_monthly <= 0:
        return None
    budget = payment + extra_monthly
    rate = monthly_rate(invest_return)

    def pot(path: Amortization) -> Decimal:
        value = ZERO
        for k in range(baseline.months):
            cash = path.rows[k].payment + path.rows[k].extra if k < path.months else ZERO
            value = (value + max(ZERO, budget - cash)) * (1 + rate)
        return value

    return PrepayComparison(
        months=baseline.months,
        budget=budget,
        prepay_pot=pot(with_extra),
        invest_pot=pot(baseline),
    )


@dataclass(frozen=True, slots=True)
class YearlySaving:
    year: int
    interest_saved: Decimal
    """Interest avoided in the year thanks to the bonified rate."""
    cost: Decimal
    """What the required products cost in the year."""


@dataclass(frozen=True, slots=True)
class BreakEven:
    saving_now: Decimal
    """Monthly interest saved by the bonified rate on the current balance."""
    monthly_cost: Decimal
    first_unprofitable: date | None
    """First month the products cost more than the interest they save; ``None`` if never."""
    total_net_until: Decimal
    """Net benefit (saving - cost) of keeping the products until then (or to the end)."""
    yearly: tuple[YearlySaving, ...]


def insurance_break_even(
    rows: Sequence[PaymentRow],
    *,
    bonified_rate: Decimal,
    unbonified_rate: Decimal,
    monthly_cost: Decimal,
) -> BreakEven | None:
    """When do the products tied to the bonified rate stop paying for themselves?

    Each month the bonus saves ``opening balance x (unbonified - bonified) / 12``, which shrinks
    as the loan is repaid, while the products cost a fixed amount. This counts only the interest
    bonus: the value of the cover itself (life, home, health) is not priced here, and the
    unbonified loan would have a slightly different payment.
    """
    if not rows or unbonified_rate <= bonified_rate:
        return None
    spread = (unbonified_rate - bonified_rate) / TWELVE
    saving = [to_cents(r.opening_balance * spread) for r in rows]
    first_bad = next((i for i, s in enumerate(saving) if s < monthly_cost), None)
    until = first_bad if first_bad is not None else len(rows)
    yearly: dict[int, list[Decimal]] = {}
    for r, s in zip(rows, saving, strict=True):
        yearly.setdefault(r.date.year, []).append(s)
    return BreakEven(
        saving_now=saving[0],
        monthly_cost=monthly_cost,
        first_unprofitable=None if first_bad is None else rows[first_bad].date,
        total_net_until=sum((s - monthly_cost for s in saving[:until]), ZERO),
        yearly=tuple(
            YearlySaving(year, sum(s, ZERO), monthly_cost * len(s)) for year, s in yearly.items()
        ),
    )
