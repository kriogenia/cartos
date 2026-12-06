"""User-set plans and assumptions for projections (stored in the app database)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class AccountPlan:
    """What the user intends for one fund. ``None`` means "use the default / the schedule"."""

    account_id: int
    annual_return: Decimal | None = None
    """Expected net annual return (after fees), e.g. 0.04."""
    monthly_contribution: Decimal | None = None
    """Flat monthly contribution; replaces the Bluecoins schedule when set."""
    target_value: Decimal | None = None
    target_date: date | None = None


@dataclass(frozen=True, slots=True)
class ProjectionSettings:
    default_annual_return: Decimal = Decimal("0.03")
    """Used for funds without their own assumption. Deliberately modest: history is short."""
    scenario_spread: Decimal = Decimal("0.02")
    """Pessimistic/optimistic scenarios are the base return minus/plus this."""
    inflation: Decimal = Decimal("0.02")
    """Yearly inflation, to show values in today's money."""
    tax_rate: Decimal = Decimal(0)
    """Rate on the unrealised gain for the optional after-tax view (0 = off)."""


@dataclass(frozen=True, slots=True)
class LoanTerms:
    """What the user knows about a loan. ``None`` means "infer it from Bluecoins"."""

    account_id: int
    annual_rate: Decimal | None = None
    """Nominal annual rate (TIN), e.g. 0.022. Inferred from the recorded interest if unset."""
    monthly_payment: Decimal | None = None
    """Total monthly payment (principal + interest). Taken from the schedule if unset."""
    unbonified_rate: Decimal | None = None
    """The rate without the products tied to the bonus (needed for the insurance break-even)."""
    insurance_monthly: Decimal | None = None
    """Monthly cost of the products required for the bonified rate."""
    maturity_date: date | None = None
    """Date of the last payment. With a rate it lets the app estimate the payment of a new loan."""


@dataclass(frozen=True, slots=True)
class CashTerms:
    """Interest on a cash account (for example a savings-style bank account)."""

    account_id: int
    rate: Decimal
    """Annual rate in force today, e.g. 0.03."""
    next_rate: Decimal | None = None
    """A different rate that takes over on ``next_rate_date``."""
    next_rate_date: date | None = None
    cap: Decimal | None = None
    """Only the first ``cap`` of the balance earns interest."""
    tax_rate: Decimal = Decimal(0)
    """Share of the interest paid as tax (for example 0.19); the interest is credited net."""


@dataclass(frozen=True, slots=True)
class PlanningSettings:
    monthly_surplus: Decimal = Decimal(0)
    """Money left each month to allocate (salary minus everything else), before the regular
    payments of the loans that appear in a plan."""
    active_plan_id: int | None = None
    """The plan you follow: the overview and loans pages use it rather than the best-ranked."""
