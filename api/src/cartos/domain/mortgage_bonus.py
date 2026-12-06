"""Mortgage rate bonus: what each combination of linked products does to the cost of a loan.

Banks lower a mortgage's rate ("bonificación") for products held with them: salary paid in,
insurances, investments. The rules (docs/features/mortgage-bonus.md):

* Each product earns ``points`` (a fraction: 0.002 is 0.20 percentage points) while it is kept
  and meets its condition: an insurance premium above ``min_premium`` a year, or a linked
  account worth at least ``min_balance``.
* Points add up within a group (income, insurance, investment), each group is capped, then the
  total is capped. Points over a cap earn nothing, which is why a product can be dropped for free.
* Rate = ``base_rate - points``. The bonified rate starts with the payment due on ``bonus_from``
  (the end of an initial fixed period); from then the payment is recalculated so the loan still
  ends when it would have (the bank keeps the term and changes the payment).
* Cost of a choice = interest still to pay + what the products cost (a kept product's premium; a
  dropped one may still cost something, e.g. the fire insurance the law requires anyway), month by
  month. A premium can follow a schedule by policy year (life premiums rise with age), and kept
  products in a bundle can earn a discount that depends on their combined yearly premiums.

The selection is assumed to stay the same until the loan ends. Pure: no I/O.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import StrEnum
from itertools import combinations

from cartos.domain.loans import Amortization, PaymentRow, add_months, amortize, monthly_payment
from cartos.domain.money import to_cents

ZERO = Decimal(0)
TWELVE = Decimal(12)
MAX_OPTIONAL_FOR_SEARCH = 12
"""The cheapest combination is searched exhaustively (2^n), so n is limited."""


class BonusGroup(StrEnum):
    INCOME = "income"
    INSURANCE = "insurance"
    INVESTMENT = "investment"


@dataclass(frozen=True, slots=True)
class BundleTier:
    """From this combined yearly premium (inclusive), the bundle earns ``discount`` (a fraction)."""

    from_total: Decimal
    discount: Decimal


@dataclass(frozen=True, slots=True)
class BonusTerms:
    base_rate: Decimal
    """Annual rate with no bonus at all (a fraction: 0.032 is 3.20%)."""
    bonus_from: date
    """Date of the first payment charged at the bonified rate."""
    total_cap: Decimal
    group_caps: Mapping[BonusGroup, Decimal] = field(default_factory=dict)
    """Cap per group; a missing group is limited only by ``total_cap``."""
    bundle_tiers: tuple[BundleTier, ...] = ()
    """Discount on the premiums of the kept ``bundled`` products, by their combined yearly total
    (e.g. a bank's insurance payment plan)."""
    bundle_min_policies: int = 2
    """The bundle discount needs at least this many kept bundled products."""

    def bundle_discount(self, total: Decimal, policies: int) -> Decimal:
        """The discount rate for a combined yearly premium ``total`` over ``policies`` products."""
        if policies < self.bundle_min_policies:
            return ZERO
        rate = ZERO
        for tier in sorted(self.bundle_tiers, key=lambda t: t.from_total):
            if total >= tier.from_total:
                rate = tier.discount
        return rate


@dataclass(frozen=True, slots=True)
class BonusProduct:
    name: str
    group: BonusGroup
    points: Decimal
    annual_cost: Decimal = ZERO
    """What the product costs a year while it is kept (0 for a salary or an investment)."""
    cost_if_dropped: Decimal = ZERO
    """What you would still pay a year without it (e.g. cheaper cover elsewhere)."""
    always: bool = False
    """Always kept (e.g. the salary account): not an option."""
    selected: bool = True
    min_premium: Decimal | None = None
    """Earns points only if ``annual_cost`` is above this."""
    account_id: int | None = None
    min_balance: Decimal | None = None
    """Earns points only while ``account_id`` holds at least this."""
    bundled: bool = False
    """Counts towards the bundle discount while kept."""
    renewal: date | None = None
    """When a policy year starts (its month and day); needed to read ``premiums``."""
    premiums: tuple[tuple[int, Decimal], ...] = ()
    """Yearly premium by policy year (the year it starts), e.g. a life policy's price table.
    Before the first year ``annual_cost`` applies; after the last, the last premium."""
    id: int | None = None

    def premium_on(self, day: date) -> Decimal:
        """The yearly premium of the policy year that contains ``day``."""
        if not self.premiums or self.renewal is None:
            return self.annual_cost
        year = day.year
        if (day.month, day.day) < (self.renewal.month, self.renewal.day):
            year -= 1
        table = dict(self.premiums)
        if year in table:
            return table[year]
        last = max(table)
        return table[last] if year > last else self.annual_cost

    def earns(self, balances: Mapping[int, Decimal]) -> bool:
        """Whether the product meets its condition (premium or balance) today."""
        if self.min_premium is not None and self.annual_cost <= self.min_premium:
            return False
        if self.min_balance is not None:
            if self.account_id is None:
                return False
            return balances.get(self.account_id, ZERO) >= self.min_balance
        return True


@dataclass(frozen=True, slots=True)
class BonusConfig:
    """What the user entered for one loan (from its contract): terms and products, in order."""

    account_id: int
    terms: BonusTerms
    products: tuple[BonusProduct, ...]


@dataclass(frozen=True, slots=True)
class LoanState:
    balance: Decimal
    """Outstanding principal now."""
    current_rate: Decimal
    current_payment: Decimal
    first_payment: date
    """Date of the next payment."""
    months: int
    """Payments left, including the next one (the end date never moves)."""


def bonus_points(
    terms: BonusTerms,
    products: Sequence[BonusProduct],
    kept: Collection[int],
    balances: Mapping[int, Decimal],
) -> Decimal:
    """Points earned by the products at positions ``kept`` (plus the ``always`` ones), capped."""
    by_group: dict[BonusGroup, Decimal] = {}
    for i, product in enumerate(products):
        if (i in kept or product.always) and product.earns(balances):
            by_group[product.group] = by_group.get(product.group, ZERO) + product.points
    total = sum(
        (min(points, terms.group_caps.get(group, points)) for group, points in by_group.items()),
        ZERO,
    )
    return min(total, terms.total_cap)


def schedule_with_bonus(state: LoanState, rate: Decimal, bonus_from: date) -> Amortization:
    """The current payment until ``bonus_from``, then a payment recalculated at ``rate`` that
    repays the loan over the payments left (the end date stays)."""
    before = (bonus_from.year - state.first_payment.year) * 12 + (
        bonus_from.month - state.first_payment.month
    )
    before = max(0, min(before, state.months))
    rows: list[PaymentRow] = []
    balance = state.balance
    if before > 0:
        initial = amortize(
            balance=state.balance,
            annual_rate=state.current_rate,
            payment=state.current_payment,
            first_date=state.first_payment,
        )
        rows = list(initial.rows[:before])
        balance = rows[-1].balance if rows else balance
    remaining = state.months - before
    if balance > 0 and remaining > 0:
        payment = monthly_payment(balance, rate, remaining)
        after = amortize(
            balance=balance,
            annual_rate=rate,
            payment=payment,
            first_date=add_months(state.first_payment, before),
        )
        tail = list(after.rows[:remaining])
        last = tail[-1]
        if last.balance > 0:
            # The payment is rounded to cents, so a few cents can be left: the bank folds them
            # into the final payment rather than adding a month.
            tail[-1] = PaymentRow(
                last.number,
                last.date,
                last.interest,
                last.principal + last.balance,
                last.extra,
                ZERO,
            )
        offset = len(rows)
        rows.extend(
            PaymentRow(r.number + offset, r.date, r.interest, r.principal, r.extra, r.balance)
            for r in tail
        )
    repaid = not rows or rows[-1].balance <= 0
    return Amortization(tuple(rows), repaid)


@dataclass(frozen=True, slots=True)
class Outcome:
    kept: tuple[int, ...]
    """Positions of the products kept (``always`` ones included)."""
    points: Decimal
    rate: Decimal
    payment: Decimal
    """Monthly payment once the bonified rate applies."""
    products_monthly: Decimal
    """What the products cost in the next month (kept premiums + what dropped ones still cost,
    minus the bundle discount)."""
    interest_to_end: Decimal
    products_to_end: Decimal
    """Net of the bundle discount."""
    discount_to_end: Decimal
    """Bundle discount included in ``products_to_end``."""
    first_year_interest: Decimal
    """Interest in the first 12 payments at the bonified rate."""
    first_year_products: Decimal
    payoff_date: date | None

    @property
    def total_to_end(self) -> Decimal:
        return self.interest_to_end + self.products_to_end

    @property
    def first_year_total(self) -> Decimal:
        return self.first_year_interest + self.first_year_products


@dataclass(frozen=True, slots=True)
class ProductValue:
    """What keeping one optional product is worth, given the rest of a selection."""

    index: int
    points_added: Decimal
    """Points it adds after the caps (0 when the cap is already reached)."""
    value_first_year: Decimal
    """Cost of dropping it minus cost of keeping it in the first year (positive: keep)."""
    value_to_end: Decimal


@dataclass(frozen=True, slots=True)
class BonusReport:
    selection: Outcome
    everything: Outcome
    minimum: Outcome
    """Only the ``always`` products."""
    cheapest: Outcome | None
    """Lowest total to the end over every combination (None when there are too many options)."""
    values: tuple[ProductValue, ...]


class _Evaluator:
    """Outcomes share one schedule per distinct rate (few: points come in small steps)."""

    def __init__(
        self,
        state: LoanState,
        terms: BonusTerms,
        products: Sequence[BonusProduct],
        balances: Mapping[int, Decimal],
    ) -> None:
        self.state, self.terms, self.products, self.balances = state, terms, products, balances
        self._schedules: dict[Decimal, tuple[Amortization, Decimal, Decimal]] = {}
        # Payment dates are the same at every rate (the end date never moves).
        self.dates = [add_months(state.first_payment, k) for k in range(state.months)]
        first_bonified = next((k for k, d in enumerate(self.dates) if d >= terms.bonus_from), 0)
        self.first_year = range(first_bonified, min(first_bonified + 12, len(self.dates)))
        self._costs: dict[tuple[int, ...], tuple[list[Decimal], Decimal]] = {}

    def _product_costs(self, kept: tuple[int, ...]) -> tuple[list[Decimal], Decimal]:
        """Cost of the products each month (net of the bundle discount) and the total discount."""
        if kept not in self._costs:
            monthly: list[Decimal] = []
            discount_total = ZERO
            for day in self.dates:
                cost = ZERO
                bundle = ZERO
                policies = 0
                for i, p in enumerate(self.products):
                    if i in kept:
                        premium = p.premium_on(day)
                        cost += premium
                        if p.bundled:
                            bundle += premium
                            policies += 1
                    else:
                        cost += p.cost_if_dropped
                discount = bundle * self.terms.bundle_discount(bundle, policies)
                monthly.append((cost - discount) / TWELVE)
                discount_total += discount / TWELVE
            self._costs[kept] = (monthly, discount_total)
        return self._costs[kept]

    def _schedule(self, rate: Decimal) -> tuple[Amortization, Decimal, Decimal]:
        if rate not in self._schedules:
            plan = schedule_with_bonus(self.state, rate, self.terms.bonus_from)
            bonified = [r for r in plan.rows if r.date >= self.terms.bonus_from] or list(plan.rows)
            payment = bonified[0].payment if bonified else ZERO
            first_year = sum((r.interest for r in bonified[:12]), ZERO)
            self._schedules[rate] = (plan, payment, first_year)
        return self._schedules[rate]

    def outcome(self, kept: Collection[int]) -> Outcome:
        kept_all = tuple(sorted(i for i, p in enumerate(self.products) if i in kept or p.always))
        points = bonus_points(self.terms, self.products, kept_all, self.balances)
        rate = max(ZERO, self.terms.base_rate - points)
        plan, payment, first_year_interest = self._schedule(rate)
        monthly, discount = self._product_costs(kept_all)
        return Outcome(
            kept=kept_all,
            points=points,
            rate=rate,
            payment=payment,
            products_monthly=to_cents(monthly[0]) if monthly else ZERO,
            interest_to_end=plan.total_interest,
            products_to_end=to_cents(sum(monthly, ZERO)),
            discount_to_end=to_cents(discount),
            first_year_interest=first_year_interest,
            first_year_products=to_cents(sum((monthly[k] for k in self.first_year), ZERO)),
            payoff_date=plan.payoff_date,
        )


def evaluate(
    state: LoanState,
    terms: BonusTerms,
    products: Sequence[BonusProduct],
    balances: Mapping[int, Decimal],
    kept: Collection[int] | None = None,
) -> BonusReport:
    """Compare the selection (``kept``, default: the products marked ``selected``) with keeping
    everything, keeping only what is always kept, and the cheapest combination."""
    ev = _Evaluator(state, terms, products, balances)
    optional = [i for i, p in enumerate(products) if not p.always]
    chosen = set(kept) if kept is not None else {i for i, p in enumerate(products) if p.selected}
    selection = ev.outcome(chosen)

    cheapest: Outcome | None = None
    if len(optional) <= MAX_OPTIONAL_FOR_SEARCH:
        # Largest combinations first: on a tie, keep the product (a free one costs nothing).
        for size in range(len(optional), -1, -1):
            for combo in combinations(optional, size):
                candidate = ev.outcome(combo)
                if cheapest is None or candidate.total_to_end < cheapest.total_to_end:
                    cheapest = candidate

    values: list[ProductValue] = []
    for i in optional:
        with_it = ev.outcome(chosen | {i})
        without = ev.outcome(chosen - {i})
        values.append(
            ProductValue(
                index=i,
                points_added=with_it.points - without.points,
                value_first_year=without.first_year_total - with_it.first_year_total,
                value_to_end=without.total_to_end - with_it.total_to_end,
            )
        )
    return BonusReport(
        selection=selection,
        everything=ev.outcome(optional),
        minimum=ev.outcome(()),
        cheapest=cheapest,
        values=tuple(values),
    )
