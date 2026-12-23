"""
Tests for the owner's order settings: opening hours, closed days, Pause, accept automatically.
They use the real test database, and a pretend clock (Thursday 24 December 2026, noon in Malaysia).

Run only these tests:   pytest tests/test_settings.py -v
"""

from datetime import datetime
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.database import add_menu_item, create_business
from app.hours import MALAYSIA
from app.main import app
from app.rate_limit import order_limiter
from app.security import hash_key

client = TestClient(app)
SHOP = "/businesses/nasi-corner"
OWNER = {"X-Admin-Key": "corner-key"}
NOON = datetime(2026, 12, 24, 12, tzinfo=MALAYSIA)
THURSDAY = {"weekday": 3, "opens_at": "08:00", "closes_at": "18:00"}


@pytest.fixture(autouse=True)
def item_id(clean_db, monkeypatch):
    order_limiter.reset()
    monkeypatch.setattr("app.main.malaysia_now", lambda: NOON)
    shop_id = create_business("nasi-corner", "Nasi Corner", hash_key("corner-key"))["id"]
    return add_menu_item(shop_id, "Nasi lemak", "", "", 850, True)["id"]


def save(**changes):
    return client.patch(f"{SHOP}/settings", json=changes, headers=OWNER)


def place_order(item_id: int):
    return client.post(f"{SHOP}/orders", json={
        "request_id": str(uuid4()), "items": [{"menu_item_id": item_id, "quantity": 1}],
        "customer_name": "Aina", "customer_phone": "0123456789",
        "pickup_at": NOON.isoformat(), "expected_total_sen": 850,
    })


def test_new_shop_has_no_hours_and_takes_no_orders(item_id):
    settings = client.get(f"{SHOP}/settings", headers=OWNER).json()
    assert settings["hours"] == []
    assert settings["order_mode"] == "approve"
    assert settings["taking_orders"] is False
    assert place_order(item_id).status_code == 409


def test_owner_sets_hours_and_orders_start(item_id):
    settings = save(hours=[THURSDAY]).json()
    assert settings["hours"] == [THURSDAY]
    assert settings["taking_orders"] is True
    assert place_order(item_id).status_code == 201


def test_pause_stops_orders_and_keeps_the_hours(item_id):
    save(hours=[THURSDAY])
    settings = save(orders_paused=True).json()
    assert settings["taking_orders"] is False
    assert settings["hours"] == [THURSDAY]
    assert place_order(item_id).status_code == 409


def test_closed_day_stops_orders(item_id):
    save(hours=[THURSDAY])
    holiday = {"day": "2026-12-24", "reason": "Family holiday"}
    assert save(closed_days=[holiday]).json()["closed_days"] == [holiday]
    assert place_order(item_id).status_code == 409
    assert save(closed_days=[]).json()["closed_days"] == []
    assert place_order(item_id).status_code == 201


def test_accept_automatically(item_id):
    save(hours=[THURSDAY])
    assert place_order(item_id).json()["status"] == "waiting"  # the owner decides, by default
    save(order_mode="auto")
    assert place_order(item_id).json()["status"] == "accepted"


def test_strangers_cannot_see_or_change_settings():
    assert client.get(f"{SHOP}/settings").status_code == 401
    assert client.patch(f"{SHOP}/settings", json={"orders_paused": True}).status_code == 401


@pytest.mark.parametrize("change", [
    {"hours": [{**THURSDAY, "weekday": 7}]},
    {"hours": [{**THURSDAY, "opens_at": "25:00"}]},
    {"hours": [THURSDAY, THURSDAY]},              # the same day twice
    {"closed_days": [{"day": "not a date"}]},
    {"last_order_minutes": -5},
    {"order_mode": "free"},
])
def test_bad_settings_are_refused(change):
    assert save(**change).status_code == 422
