"""
Tests for the owner's side of orders: see them, accept, reject, move to the next step.
They use the real test database.

Run only these tests:   pytest tests/test_owner_orders.py -v
"""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from app.database import add_menu_item, create_business, get_connection, list_menu, save_order
from app.main import app
from app.orders import price_lines
from app.security import hash_key

client = TestClient(app)
URL = "/businesses/nasi-corner/orders"
OWNER = {"X-Admin-Key": "corner-key"}
OTHER_OWNER = {"X-Admin-Key": "other-key"}


@pytest.fixture
def order_id(clean_db):
    """Two shops, and one waiting order (2 nasi lemak) in the first shop."""
    corner = create_business("nasi-corner", "Nasi Corner", hash_key("corner-key"))["id"]
    create_business("other-shop", "Other Shop", hash_key("other-key"))
    item_id = add_menu_item(corner, "Nasi lemak", "", "", 850, True)["id"]
    lines = price_lines(list_menu(corner, public_only=True), [{"menu_item_id": item_id, "quantity": 2}])
    return save_order(corner, lines, "Aina", "+60123456789", datetime.now(timezone.utc))["id"]


def move(order_id: int, status: str, reason: str = ""):
    return client.patch(f"{URL}/{order_id}", json={"status": status, "reason": reason}, headers=OWNER)


def make_it_old() -> None:
    """Pretend the 15 minutes are finished."""
    with get_connection() as connection:
        connection.execute("UPDATE orders SET expires_at = now() - interval '1 second'")


def status_now() -> str:
    return client.get(URL, headers=OWNER).json()[0]["status"]


def test_owner_sees_the_order_with_its_items(order_id):
    [order] = client.get(URL, headers=OWNER).json()
    assert order["customer_name"] == "Aina"
    assert order["customer_phone"] == "+60123456789"
    assert order["total_sen"] == 1700
    assert order["items"] == [{"name": "Nasi lemak", "price_sen": 850, "quantity": 2}]


def test_strangers_and_other_owners_see_nothing(order_id):
    assert client.get(URL).status_code == 401
    assert client.get(URL, headers=OTHER_OWNER).status_code == 401
    assert client.patch(f"{URL}/{order_id}", json={"status": "accepted"}).status_code == 401


def test_other_owner_cannot_change_our_order(order_id):
    # IDOR: the other owner uses THEIR shop and THEIR key, but OUR order number
    reply = client.patch(f"/businesses/other-shop/orders/{order_id}", json={"status": "accepted"}, headers=OTHER_OWNER)
    assert reply.status_code == 404
    assert client.get("/businesses/other-shop/orders", headers=OTHER_OWNER).json() == []
    assert status_now() == "waiting"


def test_order_goes_from_waiting_to_done(order_id):
    for status in ("accepted", "preparing", "ready", "done"):
        reply = move(order_id, status)
        assert reply.status_code == 200
        assert reply.json()["status"] == status


@pytest.mark.parametrize("before, status", [
    ([], "preparing"),                                        # jump over Accepted
    (["rejected"], "accepted"),                               # rejected is the end
    (["accepted"], "rejected"),                               # too late to reject
    (["accepted", "preparing", "ready", "done"], "ready"),    # no way back
])
def test_wrong_moves_are_refused(order_id, before, status):
    for step in before:
        assert move(order_id, step).status_code == 200
    assert move(order_id, status).status_code == 409


@pytest.mark.parametrize("status", ["expired", "waiting", "free"])
def test_owner_cannot_choose_these_statuses(order_id, status):
    assert move(order_id, status).status_code == 422


def test_late_order_expires_and_cannot_be_accepted(order_id):
    make_it_old()
    assert move(order_id, "accepted").status_code == 409
    assert status_now() == "expired"


def test_accepted_order_does_not_expire(order_id):
    move(order_id, "accepted")
    make_it_old()
    assert status_now() == "accepted"


def test_owner_cancels_with_a_reason(order_id):
    move(order_id, "accepted")
    assert move(order_id, "cancelled", "  ").status_code == 422
    reply = move(order_id, "cancelled", "Sorry, no more rice")
    assert reply.status_code == 200
    assert reply.json()["status_reason"] == "Sorry, no more rice"


def test_accept_and_reject_at_the_same_moment(order_id):
    with ThreadPoolExecutor(2) as pool:
        codes = sorted(reply.status_code for reply in pool.map(lambda s: move(order_id, s), ["accepted", "rejected"]))
    assert codes == [200, 409]  # exactly one wins


def test_unknown_order_is_404(order_id):
    assert move(999, "accepted").status_code == 404
