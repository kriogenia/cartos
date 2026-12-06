"""Mortgage bonus rules against invented products and loans computed by hand."""

from datetime import date
from decimal import Decimal

from cartos.domain.loans import amortize, monthly_payment
from cartos.domain.mortgage_bonus import (
    BonusGroup,
    BonusProduct,
    BonusTerms,
    BundleTier,
    LoanState,
    bonus_points,
    evaluate,
    schedule_with_bonus,
)

D = Decimal
INCOME, INSURANCE, INVESTMENT = BonusGroup.INCOME, BonusGroup.INSURANCE, BonusGroup.INVESTMENT

TERMS = BonusTerms(
    base_rate=D("0.04"),
    bonus_from=date(2027, 1, 1),
    total_cap=D("0.01"),
    group_caps={INCOME: D("0.005"), INSURANCE: D("0.01"), INVESTMENT: D("0.003")},
)


def product(
    name: str, group: BonusGroup, points: str, cost: str = "0", **kw: object
) -> BonusProduct:
    return BonusProduct(name, group, D(points), D(cost), **kw)  # type: ignore[arg-type]


def test_points_add_up_per_group_then_both_caps_apply() -> None:
    products = [
        product("Salary", INCOME, "0.005", always=True),
        product("Second salary", INCOME, "0.005"),  # the income group is capped at 0.005
        product("Home", INSURANCE, "0.002", "400"),
        product("Life", INSURANCE, "0.001", "450"),
    ]
    assert bonus_points(TERMS, products, {2}, {}) == D("0.007")  # salary is always kept
    assert bonus_points(TERMS, products, {1, 2, 3}, {}) == D("0.008")  # 0.005 (capped) + 0.003
    rich = [*products, product("Loan cover", INSURANCE, "0.003", "350")]
    assert bonus_points(TERMS, rich, {2, 3, 4}, {}) == D("0.01")  # 0.011 capped at 0.01


def test_conditions_premium_above_a_minimum_and_a_balance_of_at_least() -> None:
    cheap = product("Car", INSURANCE, "0.001", "200", min_premium=D(200))  # must be above 200
    fund = product("Fund", INVESTMENT, "0.001", account_id=7, min_balance=D(10_000))
    assert bonus_points(TERMS, [cheap], {0}, {}) == 0
    assert bonus_points(TERMS, [fund], {0}, {7: D("9999.99")}) == 0
    assert bonus_points(TERMS, [fund], {0}, {7: D(10_000)}) == D("0.001")
    unlinked = product("Fund", INVESTMENT, "0.001", min_balance=D(10_000))
    assert bonus_points(TERMS, [unlinked], {0}, {7: D(50_000)}) == 0


def test_the_payment_is_recalculated_when_the_bonified_rate_starts() -> None:
    state = LoanState(
        balance=D(1200),
        current_rate=D("0.12"),
        current_payment=monthly_payment(D(1200), D("0.12"), 12),  # 106.62
        first_payment=date(2026, 11, 1),
        months=12,
    )
    plan = schedule_with_bonus(state, D("0.06"), date(2027, 1, 1))
    first, second, third = plan.rows[:3]
    # Two payments at 12%: interest 12.00 then 11.05 (1105.38 x 1%).
    assert (first.interest, first.principal, first.balance) == (
        D("12.00"),
        D("94.62"),
        D("1105.38"),
    )
    assert (second.interest, second.balance) == (D("11.05"), D("1009.81"))
    # Then 10 payments at 6% that still end in the 12th month.
    assert third.payment == monthly_payment(D("1009.81"), D("0.06"), 10)
    assert third.interest == D("5.05")  # 1009.81 x 0.5%
    assert plan.repaid and plan.months == 12 and plan.payoff_date == date(2027, 10, 1)


def test_a_bonus_that_starts_now_recalculates_from_the_first_payment() -> None:
    state = LoanState(D(1200), D("0.12"), D("106.62"), date(2027, 1, 1), 12)
    plan = schedule_with_bonus(state, D("0.12"), date(2026, 6, 1))
    expected = amortize(
        balance=D(1200), annual_rate=D("0.12"), payment=D("106.62"), first_date=date(2027, 1, 1)
    )
    assert plan.rows == expected.rows


LOAN = LoanState(
    balance=D(100_000),
    current_rate=D("0.03"),
    current_payment=monthly_payment(D(100_000), D("0.03"), 240),
    first_payment=date(2027, 1, 1),
    months=240,
)


def test_a_product_past_the_cap_earns_nothing_and_costs_its_premium() -> None:
    products = [
        product("Salary", INCOME, "0.005", always=True),
        product("Home", INSURANCE, "0.005", "100"),
        product("Health", INSURANCE, "0.005", "1000"),
    ]
    report = evaluate(LOAN, TERMS, products, {})
    assert report.selection.points == D("0.01")  # 0.015 capped
    assert report.selection.rate == D("0.03")
    health = next(v for v in report.values if v.index == 2)
    assert health.points_added == 0
    assert health.value_first_year == D(-1000)
    assert health.value_to_end == D(-1000) * 20  # 240 months of premiums, nothing saved
    # The cheapest choice drops the health insurance and keeps the home one.
    assert report.cheapest is not None and report.cheapest.kept == (0, 1)
    assert report.cheapest.rate == D("0.03")
    assert report.selection.total_to_end - report.cheapest.total_to_end == D(20_000)


def test_keeping_a_product_is_worth_the_interest_it_saves_minus_its_premium() -> None:
    products = [
        product("Salary", INCOME, "0.005", always=True),
        product("Home", INSURANCE, "0.005", "100", cost_if_dropped=D(40)),
    ]
    report = evaluate(LOAN, TERMS, products, {})
    keep, drop = report.selection, report.minimum
    assert (keep.rate, drop.rate) == (D("0.03"), D("0.035"))
    assert drop.payment == monthly_payment(D(100_000), D("0.035"), 240)
    assert (keep.products_monthly, drop.products_monthly) == (D("8.33"), D("3.33"))
    # Dropping still costs the 40 a year of cover bought elsewhere.
    assert drop.products_to_end == D(800) and keep.products_to_end == D(2000)
    (home,) = report.values
    assert home.points_added == D("0.005")
    assert home.value_to_end == drop.total_to_end - keep.total_to_end
    assert home.value_to_end > 0  # half a point on 100,000 is worth far more than 60 a year
    assert report.everything == keep


def test_the_selection_can_be_given_or_taken_from_the_saved_flags() -> None:
    products = [
        product("Salary", INCOME, "0.005", always=True, selected=False),
        product("Home", INSURANCE, "0.002", "100", selected=False),
        product("Life", INSURANCE, "0.001", "300", selected=True),
    ]
    saved = evaluate(LOAN, TERMS, products, {})
    assert saved.selection.kept == (0, 2) and saved.selection.points == D("0.006")
    asked = evaluate(LOAN, TERMS, products, {}, kept={1})
    assert asked.selection.kept == (0, 1) and asked.selection.points == D("0.007")
    assert asked.minimum.kept == (0,) and asked.everything.kept == (0, 1, 2)


def test_cents_left_by_rounding_the_new_payment_go_into_the_last_one() -> None:
    for rate in ("0.031", "0.032", "0.0335", "0.035", "0.04"):
        plan = schedule_with_bonus(LOAN, D(rate), date(2027, 6, 1))
        assert plan.repaid and plan.months == 240, rate
        assert plan.payoff_date == date(2046, 12, 1)
        assert sum((r.principal for r in plan.rows), D(0)) == LOAN.balance


def test_on_a_tie_the_cheapest_combination_keeps_the_free_product() -> None:
    products = [
        product("Salary", INCOME, "0.005", always=True),
        product("Health", INSURANCE, "0.001", "5000"),
        product("Fund", INVESTMENT, "0.001", account_id=7, min_balance=D(10_000)),  # not yet
    ]
    report = evaluate(LOAN, TERMS, products, {7: D(5_000)})
    assert report.cheapest is not None and report.cheapest.kept == (0, 2)


def test_a_premium_follows_its_schedule_by_policy_year() -> None:
    life = BonusProduct(
        "Life",
        INSURANCE,
        D("0.001"),
        D(400),
        renewal=date(2026, 6, 30),
        premiums=((2026, D(400)), (2027, D(410)), (2028, D(430))),
    )
    assert life.premium_on(date(2027, 6, 1)) == D(400)  # still the 2026 policy year
    assert life.premium_on(date(2027, 7, 1)) == D(410)
    assert life.premium_on(date(2031, 1, 1)) == D(430)  # after the table: its last premium
    assert life.premium_on(date(2025, 1, 1)) == D(400)  # before it: the current premium
    flat = BonusProduct("Home", INSURANCE, D("0.002"), D(300), renewal=date(2026, 6, 30))
    assert flat.premium_on(date(2040, 1, 1)) == D(300)


def test_rising_premiums_are_counted_month_by_month() -> None:
    payment = monthly_payment(D(12_000), D("0.03"), 24)
    state = LoanState(D(12_000), D("0.03"), payment, date(2027, 1, 1), 24)
    life = product(
        "Life", INSURANCE, "0.001", "120", renewal=date(2026, 7, 1), premiums=((2027, D(240)),)
    )
    report = evaluate(state, TERMS, [life], {})
    # Jan-Jun 2027 are in policy year 2026 (not in the table: the current 120 a year), then the
    # 2027 premium of 240 a year applies until the end (the table's last year).
    assert report.selection.products_monthly == D(10)
    assert report.selection.products_to_end == D(10) * 6 + D(20) * 18


BUNDLE_TERMS = BonusTerms(
    base_rate=D("0.04"),
    bonus_from=date(2027, 1, 1),
    total_cap=D("0.01"),
    bundle_tiers=(BundleTier(D("500.01"), D("0.03")), BundleTier(D("1000.01"), D("0.04"))),
    bundle_min_policies=2,
)


def test_the_bundle_discount_depends_on_the_tier_and_the_number_of_policies() -> None:
    assert BUNDLE_TERMS.bundle_discount(D(500), 2) == 0
    assert BUNDLE_TERMS.bundle_discount(D("500.01"), 2) == D("0.03")
    assert BUNDLE_TERMS.bundle_discount(D("1452.92"), 3) == D("0.04")
    assert BUNDLE_TERMS.bundle_discount(D(5000), 1) == 0  # one policy is not a bundle


def test_dropping_a_bundled_policy_also_loses_the_discount_on_the_others() -> None:
    products = [
        product("Home", INSURANCE, "0", "300", bundled=True),
        product("Health", INSURANCE, "0", "300", bundled=True),
        product("Car", INSURANCE, "0", "500"),  # not in the bundle
    ]
    report = evaluate(LOAN, BUNDLE_TERMS, products, {})
    both = report.selection
    # 600 bundled earns 3%: 18 a year off; the car is paid in full.
    assert both.products_monthly == D("90.17")  # (600 - 18 + 500) / 12
    assert both.discount_to_end == D(18) * 20
    health = next(v for v in report.values if v.index == 1)
    # Dropping health saves its 300 but loses the 18 of discount on both.
    assert health.value_first_year == D(-282)
