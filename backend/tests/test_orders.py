"""
Tests for orders, piece 1: the total and the two order tables.
The first two tests need no database. The others use "assistant_test" (see conftest.py).

Run only these tests:   pytest tests/test_orders.py -v
"""

from datetime import datetime, timezone

import psycopg
import pytest

from app.database import add_menu_item, create_business, get_connection, list_menu, replace_draft_menu, save_order, update_menu_item
from app.orders import OrderError, order_total, price_lines

PICKUP = datetime(2026, 12, 24, 5, 0, tzinfo=timezone.utc)  # 1pm in Malaysia
MENU = [{"id": 1, "name": "Nasi lemak", "price_sen": 850}, {"id": 2, "name": "Teh tarik", "price_sen": 300}]


# --- Rules (no database) ---

def test_total_is_price_times_quantity_in_sen():
    lines = price_lines(MENU, [{"menu_item_id": 1, "quantity": 2}, {"menu_item_id": 2, "quantity": 1}])
    assert order_total(lines) == 2000  # 2 x 850 + 1 x 300


@pytest.mark.parametrize("wanted", [
    [],                                                                    # empty order
    [{"menu_item_id": 1, "quantity": 0}],
    [{"menu_item_id": 1, "quantity": -5}],
    [{"menu_item_id": 1, "quantity": 51}],
    [{"menu_item_id": 1, "quantity": 30}, {"menu_item_id": 1, "quantity": 30}],  # 60, split in two lines
])
def test_quantity_must_be_1_to_50(wanted):
    with pytest.raises(OrderError):
        price_lines(MENU, wanted)


# --- Database ---

@pytest.fixture
def shops(clean_db):
    """Two shops. Both sell nasi lemak, at different prices."""
    corner = create_business("nasi-corner", "Nasi Corner", "hash-a")["id"]
    other = create_business("other-shop", "Other Shop", "hash-b")["id"]
    corner_item = add_menu_item(corner, "Nasi lemak", "", "", 850, True)["id"]
    other_item = add_menu_item(other, "Nasi lemak", "", "", 100, True)["id"]
    return corner, corner_item, other_item


def saved_rows(table: str) -> int:
    with get_connection() as connection:
        return connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def test_item_from_another_shop_is_refused(shops):
    corner, _, other_item = shops
    with pytest.raises(OrderError):
        price_lines(list_menu(corner, public_only=True), [{"menu_item_id": other_item, "quantity": 1}])


def test_draft_and_sold_out_items_are_refused(shops):
    corner, corner_item, _ = shops
    replace_draft_menu(corner, [{"name": "Laksa", "category": "", "description": "", "price_sen": 900}])
    draft_item = next(item["id"] for item in list_menu(corner) if not item["published"])
    update_menu_item(corner, corner_item, {"available": False})

    for item_id in (draft_item, corner_item):
        with pytest.raises(OrderError):
            price_lines(list_menu(corner, public_only=True), [{"menu_item_id": item_id, "quantity": 1}])


def test_old_order_keeps_its_price_when_menu_changes(shops):
    corner, corner_item, _ = shops
    lines = price_lines(list_menu(corner, public_only=True), [{"menu_item_id": corner_item, "quantity": 2}])
    order = save_order(corner, lines, "Aina", "+60123456789", PICKUP)

    update_menu_item(corner, corner_item, {"price_sen": 9900, "name": "Nasi lemak special"})

    with get_connection() as connection:
        item = connection.execute(
            "SELECT name, price_sen, quantity FROM order_items WHERE order_id = %s", (order["id"],)
        ).fetchone()
    assert item == ("Nasi lemak", 850, 2)
    assert order["total_sen"] == 1700
    assert order["status"] == "waiting"


def test_failed_item_saves_no_order(shops):
    corner, corner_item, _ = shops
    good = {"menu_item_id": corner_item, "name": "Nasi lemak", "price_sen": 850, "quantity": 2}
    bad = {**good, "quantity": 0}  # the database itself refuses this one
    with pytest.raises(psycopg.errors.CheckViolation):
        save_order(corner, [good, bad], "Aina", "+60123456789", PICKUP)

    assert saved_rows("orders") == 0
    assert saved_rows("order_items") == 0
