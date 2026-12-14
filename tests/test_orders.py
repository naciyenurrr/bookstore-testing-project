"""Order and inventory lifecycle tests.

Requirement IDs:
  O1  A new order needs a unique ID, existing SKU, positive quantity, positive
      unit price and sufficient stock; ordering exactly the available stock is
      allowed. Invalid orders raise ValueError and change nothing.
  O2  A successful order decreases stock, stores its total and is PLACED.
  O3  Only PLACED orders can be shipped; shipping sets SHIPPED, stock unchanged.
  O4  Only PLACED orders can be cancelled; cancelling sets CANCELLED and
      restores the reserved stock exactly once.
  O5  SHIPPED and CANCELLED are terminal; invalid transitions raise ValueError
      and change neither state nor inventory.
  O6  Shipping or cancelling an unknown order ID raises KeyError.

Every test builds its own Bookstore through the fixture, so tests are
independent of each other and of execution order.
"""
import pytest

from bookstore.orders import Bookstore


@pytest.fixture
def shop():
    return Bookstore({'A': 5, 'B': 0})


def snapshot(shop):
    """Deep-enough copy of the observable state of the store."""
    return (dict(shop.stock),
            {k: dict(v) for k, v in shop.orders.items()})


# ---------------------------------------------------------------- O2
def test_o2_successful_order_state(shop):
    total = shop.place('O1', 'A', 2, 2000)
    assert total == 5000                       # 4000 + 1000 shipping
    assert shop.stock['A'] == 3
    assert shop.orders['O1'] == {'sku': 'A', 'quantity': 2,
                                 'total': 5000, 'status': 'PLACED'}


def test_o2_total_uses_pricing_flags(shop):
    total = shop.place('O1', 'A', 1, 5000, premium=True, coupon=True,
                       express=True)
    assert total == 5000 - 500 + 500           # 10% discount, premium shipping
    assert shop.orders['O1']['total'] == total


def test_o2_other_skus_untouched(shop):
    shop.place('O1', 'A', 2, 2000)
    assert shop.stock['B'] == 0


def test_o2_two_orders_accumulate(shop):
    shop.place('O1', 'A', 2, 1000)
    shop.place('O2', 'A', 3, 1000)
    assert shop.stock['A'] == 0
    assert set(shop.orders) == {'O1', 'O2'}


# ---------------------------------------------------------------- O1
@pytest.mark.parametrize("quantity", [1, 4, 5], ids=["min", "stock-1", "exact-stock"])
def test_o1_valid_quantities_boundaries(shop, quantity):
    shop.place('O1', 'A', quantity, 1000)
    assert shop.stock['A'] == 5 - quantity
    assert shop.orders['O1']['status'] == 'PLACED'


def test_o1_exact_stock_order_empties_stock(shop):
    shop.place('O1', 'A', 5, 1000)
    assert shop.stock['A'] == 0


@pytest.mark.parametrize("args", [
    ('O1', 'A', 6, 1000),       # stock + 1
    ('O1', 'A', 100, 1000),     # far above stock
    ('O1', 'A', 0, 1000),       # zero quantity
    ('O1', 'A', -1, 1000),      # negative quantity
    ('O1', 'A', 1, 0),          # zero price
    ('O1', 'A', 1, -1),         # negative price
    ('O1', 'Z', 1, 1000),       # unknown SKU
    ('O1', 'B', 1, 1000),       # SKU with zero stock
], ids=["qty-stock+1", "qty-huge", "qty-0", "qty-neg", "price-0", "price-neg",
        "unknown-sku", "zero-stock-sku"])
def test_o1_invalid_order_rejected_without_side_effects(shop, args):
    before = snapshot(shop)
    with pytest.raises(ValueError):
        shop.place(*args)
    assert snapshot(shop) == before


def test_o1_duplicate_order_id_rejected_without_side_effects(shop):
    shop.place('O1', 'A', 1, 1000)
    before = snapshot(shop)
    with pytest.raises(ValueError):
        shop.place('O1', 'A', 1, 1000)
    assert snapshot(shop) == before


def test_o1_duplicate_id_rejected_even_after_cancel(shop):
    shop.place('O1', 'A', 1, 1000)
    shop.cancel('O1')
    with pytest.raises(ValueError):
        shop.place('O1', 'A', 1, 1000)


def test_o1_zero_initial_stock_rejects_any_order():
    shop = Bookstore({'A': 0})
    with pytest.raises(ValueError):
        shop.place('O1', 'A', 1, 1000)
    assert shop.stock['A'] == 0 and shop.orders == {}


def test_o1_constructor_copies_stock():
    original = {'A': 5}
    shop = Bookstore(original)
    shop.place('O1', 'A', 1, 1000)
    assert original == {'A': 5}


# ---------------------------------------------------------------- O3
def test_o3_ship_placed_order(shop):
    shop.place('O1', 'A', 2, 1000)
    shop.ship('O1')
    assert shop.orders['O1']['status'] == 'SHIPPED'
    assert shop.stock['A'] == 3                # stock unchanged by shipping


# ---------------------------------------------------------------- O4
def test_o4_cancel_placed_order_restores_stock(shop):
    shop.place('O1', 'A', 2, 1000)
    shop.cancel('O1')
    assert shop.orders['O1']['status'] == 'CANCELLED'
    assert shop.stock['A'] == 5


def test_o4_cancel_only_restores_its_own_quantity(shop):
    shop.place('O1', 'A', 2, 1000)
    shop.place('O2', 'A', 1, 1000)
    shop.cancel('O1')
    assert shop.stock['A'] == 4                # 5 - 2 - 1 + 2
    assert shop.orders['O2']['status'] == 'PLACED'


# ---------------------------------------------------------------- O5
# State-transition table: (state, event) -> invalid
def test_o5_ship_shipped_is_invalid(shop):
    shop.place('O1', 'A', 2, 1000)
    shop.ship('O1')
    before = snapshot(shop)
    with pytest.raises(ValueError):
        shop.ship('O1')
    assert snapshot(shop) == before


def test_o5_cancel_shipped_is_invalid(shop):
    shop.place('O1', 'A', 2, 1000)
    shop.ship('O1')
    before = snapshot(shop)
    with pytest.raises(ValueError):
        shop.cancel('O1')
    assert snapshot(shop) == before
    assert shop.stock['A'] == 3                # stock not restored


def test_o5_ship_cancelled_is_invalid(shop):
    shop.place('O1', 'A', 2, 1000)
    shop.cancel('O1')
    before = snapshot(shop)
    with pytest.raises(ValueError):
        shop.ship('O1')
    assert snapshot(shop) == before


def test_o5_cancel_cancelled_is_invalid_and_restores_once(shop):
    shop.place('O1', 'A', 2, 1000)
    shop.cancel('O1')
    before = snapshot(shop)
    with pytest.raises(ValueError):
        shop.cancel('O1')
    assert snapshot(shop) == before
    assert shop.stock['A'] == 5                # restored exactly once


# ---------------------------------------------------------------- O6
def test_o6_ship_unknown_order_raises_keyerror(shop):
    with pytest.raises(KeyError):
        shop.ship('NOPE')


def test_o6_cancel_unknown_order_raises_keyerror(shop):
    before = snapshot(shop)
    with pytest.raises(KeyError):
        shop.cancel('NOPE')
    assert snapshot(shop) == before
