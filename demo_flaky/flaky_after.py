"""DEMO ONLY: the same three checks, repaired by isolation.

Repair: a fixture builds a new Bookstore for every test, and each test creates
the orders it needs. No test depends on another, so order is irrelevant.
"""
import pytest

from bookstore.orders import Bookstore


@pytest.fixture
def shop():
    return Bookstore({'A': 5})


def test_place_reduces_stock(shop):
    shop.place('O1', 'A', 2, 1000)
    assert shop.stock['A'] == 3


def test_ship_placed_order(shop):
    shop.place('O1', 'A', 2, 1000)
    shop.ship('O1')
    assert shop.orders['O1']['status'] == 'SHIPPED'


def test_second_order_uses_remaining_stock(shop):
    shop.place('O1', 'A', 2, 1000)
    shop.place('O2', 'A', 3, 1000)
    assert shop.stock['A'] == 0
