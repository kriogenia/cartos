"""Treasury positions (Letras and Bonos del Tesoro) rebuilt from Bluecoins transactions.

How the author records them (docs/plan/01-bluecoins-data-model.md, ADR-0004):

* Buying moves the **nominal** into the treasury account (a transfer); maturing moves it back.
* The discount (nominal - price) is booked as **income on the purchase date** in the cash
  account, so Bluecoins shows the profit up front and the treasury account holds the nominal.
* Reinvesting is one income row (and, for a partial reinvestment, one transfer) whose notes list
  the maturing position first and the new one second.
* Coupons are income on a bond; the settlement difference at maturity is booked as ``Taxes``;
  a price above nominal is booked as ``Fees`` on the purchase.

From that this module derives, per position, its cost, accrued value, profit and yield, and for
the portfolio the value net of the discount that has not been earned yet. Notes carry no dates;
every date is a transaction date, and a maturity comes from a (scheduled) maturity row, never
from purchase date + term (a bond's "3y" is its original term, not the time left).
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from cartos.domain.classification import Classifier, Role
from cartos.domain.ledger import Ledger, Transaction, TransactionKind
from cartos.domain.treasury_notes import PositionRef, PositionType, normalize_id, parse_notes

ZERO = Decimal(0)
DAYS_PER_YEAR = Decimal(365)


@dataclass(frozen=True, slots=True)
class Position:
    id: str
    type: PositionType
    nominal: Decimal
    term_months: int | None
    bought: date | None
    matures: date | None
    matures_is_estimate: bool
    """True when no maturity row exists and the date is purchase + term."""
    matured: bool
    reinvested_into: str | None
    discount: Decimal
    """Income booked for a Letra at purchase or reinvestment (nominal - price)."""
    coupons: Decimal
    """Coupons received so far (bonds)."""
    taxes: Decimal
    """Positive: settlement differences booked as ``Taxes``."""
    premium: Decimal
    """Positive: paid above nominal or purchase fees (booked as ``Fees``)."""
    cost: Decimal
    """nominal - discount + premium."""
    fraction_elapsed: Decimal
    accrued_value: Decimal
    """Cost plus the share of the discount earned so far; zero once matured."""
    accrued_profit: Decimal
    """Discount earned so far + coupons - taxes (economic, not cash)."""
    annual_yield: Decimal | None
    """Simple yield to maturity including scheduled coupons, per year."""


@dataclass(frozen=True, slots=True)
class YearProfit:
    year: int
    realized: Decimal
    scheduled: Decimal


@dataclass(frozen=True, slots=True)
class Upcoming:
    date: date
    kind: str
    """``maturity``, ``coupon``, ``income`` or ``expense``."""
    positions: tuple[str, ...]
    amount: Decimal


@dataclass(frozen=True, slots=True)
class TreasurySummary:
    first_purchase: date | None
    active: int
    matured: int
    outstanding_nominal: Decimal
    accrued_value: Decimal
    unaccrued_discount: Decimal
    """Nominal minus accrued value of open positions: what Bluecoins counts but is not earned."""
    peak_nominal: Decimal
    average_nominal: Decimal
    realized_profit: Decimal
    """Cash-basis income minus expenses booked on positions so far."""
    scheduled_profit: Decimal
    projected_profit: Decimal
    """Realized + scheduled: the profit if everything is held to maturity."""
    accrued_profit: Decimal
    annual_yield: Decimal | None
    """Accrued profit per year on the time-weighted average nominal (needs a year)."""


@dataclass(frozen=True, slots=True)
class Treasury:
    as_of: date | None
    positions: tuple[Position, ...]
    summary: TreasurySummary
    upcoming: tuple[Upcoming, ...]
    by_year: tuple[YearProfit, ...]
    unresolved: tuple[str, ...]
    """Positions mentioned in notes whose nominal is unknown (left out)."""


def _first(dates: list[date] | None) -> date | None:
    return min(dates) if dates else None


def _clamp(value: Decimal) -> Decimal:
    return max(ZERO, min(Decimal(1), value))


Row = tuple[Transaction, tuple[PositionRef, ...]]


def _collect_refs(rows: list[Row]) -> dict[str, PositionRef]:
    """Merge what the notes say about each position (type, nominal and term can be on any row)."""
    merged: dict[str, PositionRef] = {}
    for _, refs in rows:
        for ref in refs:
            old = merged.get(ref.id)
            merged[ref.id] = (
                ref
                if old is None
                else PositionRef(
                    ref.id,
                    ref.type or old.type,
                    ref.nominal if ref.nominal is not None else old.nominal,
                    ref.term_months if ref.term_months is not None else old.term_months,
                )
            )
    return merged


def build_treasury(
    ledger: Ledger,
    treasury_account_ids: set[int],
    classifier: Classifier,
    as_of: date,
) -> Treasury:
    rows: list[Row] = []
    for t in ledger.transactions:
        if t.kind is TransactionKind.OPENING_BALANCE:
            continue
        if t.kind is TransactionKind.TRANSFER and t.account_id not in treasury_account_ids:
            continue  # the cash-side leg duplicates the treasury-side leg
        if not t.scheduled and t.date.date() > as_of:
            continue
        refs = tuple(
            PositionRef(normalize_id(r.id), r.type, r.nominal, r.term_months)
            for r in parse_notes(t.notes)
        )
        if refs:
            rows.append((t, refs))

    attrs = _collect_refs(rows)
    bought: dict[tuple[str, bool], list[date]] = defaultdict(list)
    matured: dict[tuple[str, bool], list[date]] = defaultdict(list)
    reinvested: dict[str, str] = {}
    discount: dict[str, Decimal] = defaultdict(Decimal)
    coupons: dict[str, Decimal] = defaultdict(Decimal)
    coupons_scheduled: dict[str, Decimal] = defaultdict(Decimal)
    taxes: dict[str, Decimal] = defaultdict(Decimal)
    premium: dict[str, Decimal] = defaultdict(Decimal)
    realized: dict[int, Decimal] = defaultdict(Decimal)
    scheduled_profit: dict[int, Decimal] = defaultdict(Decimal)
    upcoming: list[Upcoming] = []

    for t, refs in rows:
        ids = [r.id for r in refs]
        day, sched = t.date.date(), t.scheduled
        role = classifier.role(t)
        if t.kind is TransactionKind.TRANSFER:
            if t.amount > 0:
                bought[(ids[-1], sched)].append(day)
            else:
                matured[(ids[0], sched)].append(day)
                if len(ids) > 1:
                    bought[(ids[-1], sched)].append(day)
                    reinvested[ids[0]] = ids[-1]
        elif t.kind is TransactionKind.INCOME:
            if len(ids) > 1:
                matured[(ids[0], sched)].append(day)
                bought[(ids[-1], sched)].append(day)
                reinvested[ids[0]] = ids[-1]
                if not sched:
                    discount[ids[-1]] += t.amount
            elif attrs[ids[0]].type is PositionType.BONO:
                (coupons_scheduled if sched else coupons)[ids[0]] += t.amount
            elif not sched:
                discount[ids[0]] += t.amount
        elif role is Role.TAX and not sched:
            taxes[ids[0]] += -t.amount
        elif role is Role.FEE and not sched:
            premium[ids[-1]] += -t.amount

        if t.kind in (TransactionKind.INCOME, TransactionKind.EXPENSE):
            (scheduled_profit if sched else realized)[day.year] += t.amount
        if sched and day > as_of:
            kind = {
                TransactionKind.TRANSFER: "maturity",
                TransactionKind.INCOME: "coupon" if len(ids) == 1 else "income",
            }.get(t.kind, "expense")
            amount = -t.amount if t.kind is TransactionKind.TRANSFER else t.amount
            upcoming.append(Upcoming(day, kind, tuple(ids), amount))

    positions: list[Position] = []
    unresolved: list[str] = []
    for pid, ref in attrs.items():
        if ref.nominal is None:
            unresolved.append(pid)
            continue
        ptype = ref.type or PositionType.LETRA
        start = _first(bought.get((pid, False))) or _first(bought.get((pid, True)))
        done = _first(matured.get((pid, False)))
        end = done or _first(matured.get((pid, True)))
        estimated = False
        if end is None and start is not None and ref.term_months:
            end, estimated = start + timedelta(days=int(ref.term_months * 30.4375)), True
        is_matured = done is not None

        cost = ref.nominal - discount[pid] + premium[pid]
        if is_matured:
            fraction = Decimal(1)
        elif start is not None and end is not None and end > start:
            fraction = _clamp(Decimal((as_of - start).days) / Decimal((end - start).days))
        else:
            fraction = ZERO
        earned = (ref.nominal - cost) * fraction
        profit = earned + coupons[pid] - taxes[pid]
        expected = (ref.nominal - cost) + coupons[pid] + coupons_scheduled[pid] - taxes[pid]
        days = (end - start).days if start and end else 0
        annual = expected / cost * DAYS_PER_YEAR / days if cost > 0 and days > 0 else None
        positions.append(
            Position(
                id=pid,
                type=ptype,
                nominal=ref.nominal,
                term_months=ref.term_months,
                bought=start,
                matures=end,
                matures_is_estimate=estimated,
                matured=is_matured,
                reinvested_into=reinvested.get(pid) if is_matured else None,
                discount=discount[pid],
                coupons=coupons[pid],
                taxes=taxes[pid],
                premium=premium[pid],
                cost=cost,
                fraction_elapsed=fraction,
                accrued_value=ZERO if is_matured else cost + earned,
                accrued_profit=profit,
                annual_yield=annual,
            )
        )
    positions.sort(key=lambda p: (p.bought or date.max, p.id))
    return Treasury(
        as_of=as_of,
        positions=tuple(positions),
        summary=_summarize(positions, realized, scheduled_profit, as_of),
        upcoming=tuple(sorted(upcoming, key=lambda u: (u.date, u.kind))),
        by_year=tuple(
            YearProfit(y, realized.get(y, ZERO), scheduled_profit.get(y, ZERO))
            for y in sorted(set(realized) | set(scheduled_profit))
        ),
        unresolved=tuple(sorted(unresolved)),
    )


def _nominal_profile(positions: list[Position], as_of: date) -> tuple[Decimal, Decimal]:
    """Peak and time-weighted average outstanding nominal from the first purchase to ``as_of``."""
    intervals = [
        (p.bought, p.matures if p.matured and p.matures else as_of, p.nominal)
        for p in positions
        if p.bought is not None
    ]
    if not intervals:
        return ZERO, ZERO
    # Process maturities before purchases on the same day, so a reinvestment is not double counted.
    events = sorted(
        [(start, 1, n) for start, _, n in intervals] + [(end, 0, -n) for _, end, n in intervals],
        key=lambda e: (e[0], e[1]),
    )
    level = peak = ZERO
    for _, _, delta in events:
        level += delta
        peak = max(peak, level)
    first = min(start for start, _, _ in intervals)
    span = (as_of - first).days
    if span <= 0:
        return peak, ZERO
    weighted = sum(
        (n * Decimal(max(0, (min(end, as_of) - start).days)) for start, end, n in intervals), ZERO
    )
    return peak, weighted / Decimal(span)


def _summarize(
    positions: list[Position],
    realized: dict[int, Decimal],
    scheduled: dict[int, Decimal],
    as_of: date,
) -> TreasurySummary:
    active = [p for p in positions if not p.matured]
    peak, average = _nominal_profile(positions, as_of)
    first = min((p.bought for p in positions if p.bought), default=None)
    accrued_profit = sum((p.accrued_profit for p in positions), ZERO)
    years = Decimal((as_of - first).days) / DAYS_PER_YEAR if first else ZERO
    annual = accrued_profit / average / years if years >= 1 and average > 0 else None
    outstanding = sum((p.nominal for p in active), ZERO)
    accrued_value = sum((p.accrued_value for p in active), ZERO)
    realized_total = sum(realized.values(), ZERO)
    scheduled_total = sum(scheduled.values(), ZERO)
    return TreasurySummary(
        first_purchase=first,
        active=len(active),
        matured=len(positions) - len(active),
        outstanding_nominal=outstanding,
        accrued_value=accrued_value,
        unaccrued_discount=outstanding - accrued_value,
        peak_nominal=peak,
        average_nominal=average,
        realized_profit=realized_total,
        scheduled_profit=scheduled_total,
        projected_profit=realized_total + scheduled_total,
        accrued_profit=accrued_profit,
        annual_yield=annual,
    )
