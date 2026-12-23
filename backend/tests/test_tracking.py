"""
Tests for the customer's tracking page: see an order by its code, and cancel it.
They use the real test database.

Run only these tests:   pytest tests/test_tracking.py -v
"""

from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from app.database import add_menu_item, create_business, get_connection, list_menu, move_order, save_order
from app.main import app
from app.orders import price_lines
from app.rate_limit import wrong_code_limiter

client = TestClient(app)


@pytest.fixture
def order(clean_db):
    """One waiting order (2 nasi lemak)."""
    wrong_code_limiter.reset()
    shop_id = create_business("nasi-corner", "Nasi Corner", "hash-a")["id"]
    item_id = add_menu_item(shop_id, "Nasi lemak", "", "", 850, True)["id"]
    lines = price_lines(list_menu(shop_id, public_only=True), [{"menu_item_id": item_id, "quantity": 2}])
    saved = save_order(shop_id, lines, "Aina", "+60123456789", datetime.now(timezone.utc))
    return {**saved, "shop_id": shop_id}


def test_customer_sees_the_order(order):
    body = client.get(f"/orders/{order['code']}").json()
    assert body["status"] == "waiting"
    assert body["shop_name"] == "Nasi Corner"
    assert body["total_sen"] == 1700
    assert body["items"] == [{"name": "Nasi lemak", "price_sen": 850, "quantity": 2}]


def test_tracking_never_shows_personal_data(order):
    text = client.get(f"/orders/{order['code']}").text
    assert "Aina" not in text
    assert "123456789" not in text


def test_code_works_in_small_letters(order):
    assert client.get(f"/orders/{order['code'].lower()}").status_code == 200


def test_unknown_code_is_404(order):
    assert client.get("/orders/PRL-2222-2222").status_code == 404
    assert client.post("/orders/PRL-2222-2222/cancel").status_code == 404


def test_guessing_codes_gets_blocked(order):
    for _ in range(20):
        assert client.get("/orders/PRL-2222-2222").status_code == 404
    assert client.get("/orders/PRL-2222-2222").status_code == 429
    assert client.get(f"/orders/{order['code']}").status_code == 429  # even a lucky guess shows nothing


def test_refreshing_a_good_code_is_never_blocked(order):
    for _ in range(50):  # the page asks again every 10 seconds
        assert client.get(f"/orders/{order['code']}").status_code == 200


def test_late_order_shows_as_expired(order):
    with get_connection() as connection:
        connection.execute("UPDATE orders SET expires_at = now() - interval '1 second'")
    assert client.get(f"/orders/{order['code']}").json()["status"] == "expired"


@pytest.mark.parametrize("steps, result", [
    ([], 200),
    (["accepted"], 200),
    (["accepted", "preparing"], 409),  # the food is already in the pan
])
def test_customer_can_cancel_only_before_preparing(order, steps, result):
    before = "waiting"
    for step in steps:
        assert move_order(order["shop_id"], order["id"], step, [before])
        before = step
    reply = client.post(f"/orders/{order['code']}/cancel")
    assert reply.status_code == result
    expected = "cancelled" if result == 200 else before
    assert client.get(f"/orders/{order['code']}").json()["status"] == expected
