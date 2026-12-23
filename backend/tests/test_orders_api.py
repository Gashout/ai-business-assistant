"""
Tests for placing an order: POST /businesses/{slug}/orders.
They use the real test database, and a pretend clock (Thursday 24 December 2026, noon in Malaysia).

Run only these tests:   pytest tests/test_orders_api.py -v
"""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, time
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.database import add_menu_item, create_business, get_connection, set_opening_hours, update_menu_item
from app.hours import MALAYSIA
from app.main import app
from app.orders import OrderError, clean_phone
from app.rate_limit import order_limiter

client = TestClient(app)
URL = "/businesses/nasi-corner/orders"


def at(hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 12, 24, hour, minute, tzinfo=MALAYSIA)


def set_clock(monkeypatch, moment: datetime) -> None:
    monkeypatch.setattr("app.main.malaysia_now", lambda: moment)


@pytest.fixture
def shop(clean_db, monkeypatch):
    """A shop open 8am to 6pm that sells nasi lemak for RM 8.50. It's noon."""
    order_limiter.reset()
    set_clock(monkeypatch, at(12))
    business_id = create_business("nasi-corner", "Nasi Corner", "hash-a")["id"]
    set_opening_hours(business_id, {3: (time(8), time(18))})  # 3 = Thursday
    item_id = add_menu_item(business_id, "Nasi lemak", "", "", 850, True)["id"]
    return {"id": business_id, "item_id": item_id}


def order(shop: dict, **changes) -> dict:
    """A good order for 2 nasi lemak. Each test changes one thing."""
    return {
        "request_id": str(uuid4()),
        "items": [{"menu_item_id": shop["item_id"], "quantity": 2}],
        "customer_name": "Aina",
        "customer_phone": "012-345 6789",
        "pickup_at": at(13).isoformat(),
        "expected_total_sen": 1700,
        **changes,
    }


def count_orders() -> int:
    with get_connection() as connection:
        return connection.execute("SELECT COUNT(*) FROM orders").fetchone()[0]


def test_customer_places_an_order(shop):
    response = client.post(URL, json=order(shop))
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "waiting"
    assert body["total_sen"] == 1700
    assert body["code"].startswith("PRL-") and len(body["code"]) == 13  # PRL-4K7Q-9XWM
    assert "customer_phone" not in body


def test_fake_price_is_ignored(shop):
    items = [{"menu_item_id": shop["item_id"], "quantity": 2, "price_sen": 1}]
    assert client.post(URL, json=order(shop, items=items)).json()["total_sen"] == 1700


def test_price_changed_while_choosing_asks_again(shop):
    update_menu_item(shop["id"], shop["item_id"], {"price_sen": 900})
    response = client.post(URL, json=order(shop))
    assert response.status_code == 409
    assert "RM 18.00" in response.json()["detail"]
    assert count_orders() == 0


def test_double_click_makes_one_order(shop):
    same = order(shop)
    with ThreadPoolExecutor(5) as pool:  # 5 clicks at the same moment
        codes = {reply.json()["code"] for reply in pool.map(lambda _: client.post(URL, json=same), range(5))}
    assert len(codes) == 1
    assert count_orders() == 1


@pytest.mark.parametrize("hour, minute", [(7, 0), (17, 30), (20, 0)])  # before opening, last order, closed
def test_no_orders_when_closed(shop, monkeypatch, hour, minute):
    set_clock(monkeypatch, at(hour, minute))
    assert client.post(URL, json=order(shop, pickup_at=at(17, 45).isoformat())).status_code == 409


def test_no_orders_when_paused(shop):
    with get_connection() as connection:
        connection.execute("UPDATE businesses SET orders_paused = TRUE")
    assert client.post(URL, json=order(shop)).status_code == 409


@pytest.mark.parametrize("pickup", [at(9), at(18, 30), at(13).replace(day=25)])  # past, after closing, tomorrow
def test_pickup_must_be_today_before_closing(shop, pickup):
    assert client.post(URL, json=order(shop, pickup_at=pickup.isoformat())).status_code == 422


@pytest.mark.parametrize("change", [
    {"items": []},
    {"items": [{"menu_item_id": 1, "quantity": 0}]},
    {"items": [{"menu_item_id": 999, "quantity": 1}]},
    {"customer_name": "   "},
    {"customer_phone": "hello"},
    {"note": "x" * 201},
    {"pickup_at": "2026-12-24T13:00:00"},  # no timezone
])
def test_bad_orders_are_refused(shop, change):
    assert client.post(URL, json=order(shop, **change)).status_code == 422
    assert count_orders() == 0


def test_only_3_waiting_orders_per_phone(shop):
    for _ in range(3):
        assert client.post(URL, json=order(shop)).status_code == 201
    # the same phone, written in another way
    assert client.post(URL, json=order(shop, customer_phone="+60123456789")).status_code == 429
    assert client.post(URL, json=order(shop, customer_phone="019 876 5432")).status_code == 201


def test_only_10_orders_per_hour_per_address(shop):
    for number in range(10):
        assert client.post(URL, json=order(shop, customer_phone=f"01234567{number:02d}")).status_code == 201
    assert client.post(URL, json=order(shop, customer_phone="0198765432")).status_code == 429


def test_unknown_shop_is_404(shop):
    assert client.post("/businesses/no-shop/orders", json=order(shop)).status_code == 404


@pytest.mark.parametrize("text, expected", [
    ("012-345 6789", "+60123456789"),
    ("60123456789", "+60123456789"),
    ("+65 9123 4567", "+6591234567"),  # a visitor from Singapore
])
def test_phone_numbers_are_saved_in_one_format(text, expected):
    assert clean_phone(text) == expected


@pytest.mark.parametrize("text", ["", "123", "call me", "+60" + "1" * 20])
def test_bad_phone_numbers_are_refused(text):
    with pytest.raises(OrderError):
        clean_phone(text)
