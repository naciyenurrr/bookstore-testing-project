"""DEMO ONLY: order-dependent tests (intentionally unstable).

Cause: all tests share one module-level Bookstore object. Two of them rely on
the order 'O1' that test_place_reduces_stock leaves behind, so they pass only
when that test has already run in the same process.

The file name does not match test_*.py, so the normal 'python -m pytest'
command and the CI workflow never collect it.
"""
from bookstore.orders import Bookstore

SHOP = Bookstore({'A': 5})      # shared mutable state: the root cause


def test_place_reduces_stock():
    SHOP.place('O1', 'A', 2, 1000)
    assert SHOP.stock['A'] == 3


def test_ship_placed_order():
    SHOP.ship('O1')             # needs O1 from the test above
    assert SHOP.orders['O1']['status'] == 'SHIPPED'


def test_second_order_uses_remaining_stock():
    SHOP.place('O2', 'A', 3, 1000)
    assert SHOP.stock['A'] == 0  # true only if O1 already took 2 units
