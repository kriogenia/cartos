"""Treasury positions from Bluecoins-style rows (synthetic numbers, hand-computed)."""

from datetime import date, datetime
from decimal import Decimal

from cartos.domain.classification import Classifier
from cartos.domain.ledger import (
    Account,
    AccountGroup,
    AccountKind,
    Ledger,
    Transaction,
    TransactionKind,
)
from cartos.domain.treasury import Position, Treasury, build_treasury

D = Decimal
CASH = Account(1, "Bank", AccountKind.BANK, AccountGroup.ASSET, "EUR", False)
TREASURY = Account(2, "Treasury", AccountKind.INVESTMENT, AccountGroup.ASSET, "EUR", False)
TRF, EXP, INC = TransactionKind.TRANSFER, TransactionKind.EXPENSE, TransactionKind.INCOME

L1 = "pos=1.0; type=Letras; nominal=1000; term=6m"
L11 = "pos=1.1; type=Letras; nominal=1000; term=6m"
BOND = "pos=2.0; type=Bonos; nominal=2000; term=3y"
L3 = "pos=3.0; type=Letras; nominal=500; term=6m"

_ids = iter(range(1, 10_000))


def row(
    day: str,
    kind: TransactionKind,
    amount: str,
    notes: str,
    category: str = "",
    *,
    account: int = 1,
    scheduled: bool = False,
) -> Transaction:
    return Transaction(
        id=next(_ids),
        date=datetime.fromisoformat(f"{day} 10:00:00"),
        kind=kind,
        account_id=account,
        amount=D(amount),
        category=category,
        parent_category="",
        item="",
        notes=notes,
        labels=(),
        link_id=None,
        scheduled=scheduled,
    )


def ledger() -> Ledger:
    return Ledger(
        [CASH, TREASURY],
        [
            # 1.0: bought 2025-01-10 for 980 (discount 20), reinvested into 1.1 on 2025-07-10.
            row("2025-01-10", TRF, "1000", L1, account=2),
            row("2025-01-10", TRF, "-1000", L1, account=1),  # cash-side leg: must be ignored
            row("2025-01-10", INC, "20", L1, "Investment Return"),
            row("2025-07-10", INC, "18", f"{L1}\n{L11}", "Investment Return"),
            # 1.1 matures for real on 2026-01-10 with a 2 settlement difference.
            row("2026-01-10", TRF, "-1000", L11, account=2),
            row("2026-01-10", EXP, "-2", L11, "Taxes"),
            # Bond: bought above par (premium 5), coupon 30 paid, one coupon and the maturity ahead.
            row("2025-02-01", TRF, "2000", BOND, account=2),
            row("2025-02-01", EXP, "-5", BOND, "Fees"),
            row("2025-06-30", INC, "30", "pos=2.0", "Investment Return"),
            row("2026-06-30", INC, "30", BOND, "Investment Return", scheduled=True),
            row("2027-06-30", TRF, "-2000", BOND, account=2, scheduled=True),
            # 3.0: bought 2025-12-01 (discount 10), matures 2026-06-01 (scheduled).
            row("2025-12-01", TRF, "500", L3, account=2),
            row("2025-12-01", INC, "10", L3, "Investment Return"),
            row("2026-06-01", TRF, "-500", L3, account=2, scheduled=True),
        ],
    )


AS_OF = date(2026, 2, 1)


def treasury() -> Treasury:
    return build_treasury(ledger(), {2}, Classifier(), AS_OF)


def position(pid: str) -> Position:
    return next(p for p in treasury().positions if p.id == pid)


def test_positions_found_in_purchase_order() -> None:
    assert [p.id for p in treasury().positions] == ["1.0", "2.0", "1.1", "3.0"]
    assert treasury().unresolved == ()


def test_reinvested_letra() -> None:
    p = position("1.0")
    assert (p.bought, p.matures, p.matured) == (date(2025, 1, 10), date(2025, 7, 10), True)
    assert p.reinvested_into == "1.1"
    assert (p.discount, p.cost, p.fraction_elapsed) == (D(20), D(980), D(1))
    assert p.accrued_value == D(0) and p.accrued_profit == D(20)


def test_new_position_gets_the_reinvestment_income_as_its_discount() -> None:
    p = position("1.1")
    assert p.bought == date(2025, 7, 10)
    assert (p.discount, p.cost) == (D(18), D(982))


def test_matured_position_with_settlement_difference() -> None:
    p = position("1.1")
    assert (p.matured, p.matures, p.taxes) == (True, date(2026, 1, 10), D(2))
    assert p.accrued_profit == D(18) - D(2)


def test_bond_bought_above_par_amortises_the_premium() -> None:
    p = position("2.0")
    assert (p.premium, p.cost, p.coupons) == (D(5), D(2005), D(30))
    # Maturity comes from the scheduled row, not from purchase + the 3y original term.
    assert (p.bought, p.matures, p.matures_is_estimate) == (
        date(2025, 2, 1),
        date(2027, 6, 30),
        False,
    )
    fraction = D((AS_OF - date(2025, 2, 1)).days) / D((date(2027, 6, 30) - date(2025, 2, 1)).days)
    assert p.fraction_elapsed == fraction
    assert p.accrued_value == D(2005) - D(5) * fraction
    assert p.accrued_profit == -D(5) * fraction + D(30)


def test_open_letra_accrues_linearly_towards_nominal() -> None:
    p = position("3.0")
    assert (p.cost, p.matured, p.matures) == (D(490), False, date(2026, 6, 1))
    fraction = D(62) / D(182)  # 2025-12-01 -> 2026-02-01 over 2025-12-01 -> 2026-06-01
    assert p.fraction_elapsed == fraction
    assert p.accrued_value == D(490) + D(10) * fraction
    assert p.annual_yield == D(10) / D(490) * D(365) / D(182)


def test_cash_side_transfer_leg_is_ignored() -> None:
    # If the cash leg counted, 1.0 would look matured on its purchase day.
    assert position("1.0").matures == date(2025, 7, 10)


def test_summary_value_and_unaccrued_discount() -> None:
    s = treasury().summary
    bond_fraction = D(365) / D((date(2027, 6, 30) - date(2025, 2, 1)).days)
    accrued = (D(2005) - D(5) * bond_fraction) + (D(490) + D(10) * D(62) / D(182))
    assert (s.active, s.matured) == (2, 2)
    assert s.outstanding_nominal == D(2500)
    assert s.accrued_value == accrued
    assert s.unaccrued_discount == D(2500) - accrued
    assert s.first_purchase == date(2025, 1, 10)


def test_cash_basis_profit_and_projection() -> None:
    s = treasury().summary
    assert s.realized_profit == D(78) - D(7)  # incomes 20+18+30+10, fee 5, tax 2
    assert s.scheduled_profit == D(30)  # the coming coupon
    assert s.projected_profit == D(101)
    by_year = {y.year: (y.realized, y.scheduled) for y in treasury().by_year}
    assert by_year == {2025: (D(73), D(0)), 2026: (D(-2), D(30))}


def test_peak_nominal_does_not_double_count_a_reinvestment() -> None:
    # Jan 10: 1000; Feb 1: +2000 = 3000; Jul 10: 1.0 matures and 1.1 starts the same day;
    # Dec 1: +500 = 3500 (the peak); Jan 10 2026: 1.1 matures.
    assert treasury().summary.peak_nominal == D(3500)
    assert treasury().summary.average_nominal > 0


def test_upcoming_events_are_scheduled_rows_after_today() -> None:
    assert [(u.date, u.kind, u.positions, u.amount) for u in treasury().upcoming] == [
        (date(2026, 6, 1), "maturity", ("3.0",), D(500)),
        (date(2026, 6, 30), "coupon", ("2.0",), D(30)),
        (date(2027, 6, 30), "maturity", ("2.0",), D(2000)),
    ]


def test_position_without_a_maturity_row_gets_an_estimate() -> None:
    lg = Ledger(
        [CASH, TREASURY],
        [row("2025-01-10", TRF, "1000", L1, account=2), row("2025-01-10", INC, "20", L1)],
    )
    p = build_treasury(lg, {2}, Classifier(), date(2025, 2, 1)).positions[0]
    assert p.matures_is_estimate and p.matures is not None and p.matures > date(2025, 7, 1)


def test_position_without_nominal_is_reported() -> None:
    lg = Ledger([CASH, TREASURY], [row("2025-01-10", INC, "1", "pos=9.0")])
    t = build_treasury(lg, {2}, Classifier(), date(2025, 2, 1))
    assert t.positions == () and t.unresolved == ("9.0",)


def test_legacy_notes_work_and_a_bare_reference_takes_its_type_from_other_rows() -> None:
    lg = Ledger(
        [CASH, TREASURY],
        [
            row("2025-02-10", TRF, "2000", "(2.0) 2000€ - 3 años", account=2),
            row("2025-05-31", INC, "13.69", "(2.0)", "Investment Return"),
        ],
    )
    p = build_treasury(lg, {2}, Classifier(), date(2025, 6, 1)).positions[0]
    assert p.id == "2.0" and p.nominal == D(2000)
    assert p.coupons == D("13.69") and p.discount == D(0)  # a bond's income is a coupon


def test_empty_ledger() -> None:
    t = build_treasury(Ledger([CASH, TREASURY], []), {2}, Classifier(), AS_OF)
    assert t.positions == () and t.summary.outstanding_nominal == D(0)
    assert t.summary.annual_yield is None and t.summary.first_purchase is None
