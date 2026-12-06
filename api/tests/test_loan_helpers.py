from datetime import date

from cartos.services.loans import _next_payment_day, _payments_until


def test_next_payment_day_is_always_in_the_future() -> None:
    assert _next_payment_day(date(2026, 12, 4), 12) == date(2026, 12, 12)
    assert _next_payment_day(date(2026, 12, 12), 12) == date(2027, 1, 12)  # today does not count
    assert _next_payment_day(date(2026, 12, 20), 12) == date(2027, 1, 12)


def test_next_payment_day_clamps_to_short_months() -> None:
    assert _next_payment_day(date(2027, 1, 31), 31) == date(2027, 2, 28)
    assert _next_payment_day(date(2027, 1, 15), 31) == date(2027, 1, 31)
    assert _next_payment_day(date(2028, 1, 31), 31) == date(2028, 2, 29)


def test_payments_until_counts_both_ends() -> None:
    assert _payments_until(date(2027, 1, 12), date(2032, 12, 12)) == 72
    assert _payments_until(date(2026, 12, 12), date(2032, 12, 12)) == 73
    assert _payments_until(date(2027, 1, 12), date(2027, 1, 12)) == 1
    assert _payments_until(date(2027, 2, 12), date(2027, 1, 12)) == 0
