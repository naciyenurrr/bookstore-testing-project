"""Pricing tests derived from the EP/BVA analysis and the decision tables.

Requirement IDs (see the traceability table in the report):
  P1  Negative subtotal raises ValueError; zero is valid.
  P2  Discount rules (premium 15% at >= 10000 else 10%; non-premium 5% with
      coupon else 0%; premium and coupon do not stack).
  P3  Shipping rules (free at >= 15000; premium 500; non-premium express 1500;
      otherwise 1000).
  P4  Order total = subtotal - discount + shipping; discount rounded down;
      shipping eligibility uses the original subtotal.
"""
import pytest

from bookstore.pricing import discount_rate, shipping_fee, order_total


# ---------------------------------------------------------------- P1
@pytest.mark.parametrize("func, args", [
    (discount_rate, (-1, False, False)),
    (discount_rate, (-1, True, True)),
    (shipping_fee, (-1, False, False)),
    (shipping_fee, (-1, True, True)),
    (order_total, (-1, False, False, False)),
    (order_total, (-1, True, True, True)),
], ids=["discount-neg", "discount-neg-flags", "shipping-neg",
        "shipping-neg-flags", "total-neg", "total-neg-flags"])
def test_p1_negative_subtotal_raises(func, args):
    with pytest.raises(ValueError):
        func(*args)


def test_p1_zero_subtotal_is_valid():
    assert discount_rate(0, False, False) == 0
    assert shipping_fee(0, False, False) == 1000
    assert order_total(0, False, False, False) == 1000


# ---------------------------------------------------------------- P2
# Reduced decision table: R1..R4 (+ boundaries 9999 / 10000)
@pytest.mark.parametrize("subtotal, premium, coupon, expected", [
    # R1: T=yes, P=yes, C=don't care -> 15
    (10000, True, False, 15),    # boundary: exactly the threshold
    (10000, True, True, 15),     # coupon does not stack
    (10001, True, False, 15),
    (50000, True, True, 15),
    # R2: T=no, P=yes -> 10
    (9999, True, False, 10),     # boundary: just below the threshold
    (9999, True, True, 10),
    (1, True, False, 10),
    (0, True, False, 10),
    # R3: P=no, C=yes -> 5 (threshold is a don't care)
    (0, False, True, 5),
    (9999, False, True, 5),
    (10000, False, True, 5),
    (20000, False, True, 5),
    # R4: P=no, C=no -> 0
    (0, False, False, 0),
    (9999, False, False, 0),
    (10000, False, False, 0),
    (20000, False, False, 0),
], ids=lambda v: str(v))
def test_p2_discount_rate(subtotal, premium, coupon, expected):
    assert discount_rate(subtotal, premium, coupon) == expected


# ---------------------------------------------------------------- P3
@pytest.mark.parametrize("subtotal, premium, express, expected", [
    # R1: F=yes -> 0 (P, E don't care)
    (15000, False, False, 0),    # boundary: exactly the threshold
    (15000, True, False, 0),
    (15000, False, True, 0),
    (15000, True, True, 0),
    (15001, False, False, 0),
    (100000, True, True, 0),
    # R2: F=no, P=yes -> 500 (E don't care)
    (14999, True, False, 500),   # boundary: just below the threshold
    (14999, True, True, 500),
    (0, True, False, 500),
    # R3: F=no, P=no, E=yes -> 1500
    (14999, False, True, 1500),
    (1, False, True, 1500),
    # R4: F=no, P=no, E=no -> 1000
    (14999, False, False, 1000),
    (5000, False, False, 1000),
    (0, False, False, 1000),
], ids=lambda v: str(v))
def test_p3_shipping_fee(subtotal, premium, express, expected):
    assert shipping_fee(subtotal, premium, express) == expected


# ---------------------------------------------------------------- P4
@pytest.mark.parametrize("subtotal, premium, coupon, express, expected", [
    # plain: no discount, standard shipping
    (5000, False, False, False, 6000),
    # non-premium express
    (5000, False, False, True, 6500),
    # non-premium coupon: 5%, rounds down (3333*5//100 = 166)
    (3333, False, True, False, 3333 - 166 + 1000),
    # premium below threshold: 10% (999*10//100 = 99 rounded down) + 500
    (999, True, False, False, 999 - 99 + 500),
    # premium and coupon do not stack
    (5000, True, True, False, 5000 - 500 + 500),
    # premium at the 10000 boundary: 15% + 500 shipping
    (10000, True, False, False, 10000 - 1500 + 500),
    # premium just below free-shipping threshold: 15% (14999*15//100 = 2249)
    (14999, True, False, False, 14999 - 2249 + 500),
    # shipping eligibility uses the ORIGINAL subtotal, not the discounted one
    # (discounted amount would be 12750 < 15000, which must not add shipping)
    (15000, True, False, False, 15000 - 2250),
    # free shipping boundary for non-premium without discount
    (15000, False, False, False, 15000),
    (14999, False, False, False, 14999 + 1000),
], ids=lambda v: str(v))
def test_p4_order_total(subtotal, premium, coupon, express, expected):
    assert order_total(subtotal, premium, coupon, express) == expected
